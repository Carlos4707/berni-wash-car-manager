"""
Logique métier Lot 6 — calcul et cycle de vie des commissions.

Décisions gelées (docs/DECISION_COMMISSION.md) :
- base = TTC / après remise / prestation effectuée (ordre REMIS).
- La base « après remise » est ``LigneFacture.montant_ligne`` : le lot 5
  fige déjà un montant TTC dont la remise est déduite du prix unitaire.
- Commission pleine par laveur affecté (partage à arbitrer avant lot 7).
- Calcul déclenché par endpoint explicite, jamais à la remise de l'ordre.

Aucune fonction ne relit ``RegleCommission.taux`` après le calcul.
"""

import logging
import uuid
from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.models.commission import (
    TRANSITIONS_COMMISSION,
    AjustementCommission,
    Commission,
    EtatCommission,
    HistoriqueCommission,
    PorteeRegle,
    RegleCommission,
    TypeAjustement,
)
from server.models.finance import EtatFacture, Facture, LigneFacture
from server.services.finance import (
    a_float,
    empreinte_payload,
    exiger_ordre_remis,
    generer_numero,
    journaliser,
    transaction,
    verifier_idempotence,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ResolutionTaux:
    taux: float
    portee: PorteeRegle
    regle_id: uuid.UUID | None


def calculer_montant_commission(base: float, taux: float) -> float:
    """Arrondi ligne par ligne : une seule règle, aucun total implicite."""
    return round(round(float(base), 2) * float(taux) / 100, 2)


def extraire_base_ligne(ligne: LigneFacture) -> float:
    """Base TTC après remise = montant_ligne figé par le lot 5."""
    return a_float(ligne.montant_ligne)


def resoudre_taux(
    regles: list[RegleCommission],
    prestation_id: uuid.UUID | None,
    employe_id: uuid.UUID,
) -> ResolutionTaux:
    """Hiérarchie : service+laveur > individuel > général."""
    par_portee: dict[PorteeRegle, list[RegleCommission]] = {
        p: [r for r in regles if r.portee == p] for p in PorteeRegle
    }
    specifices = [
        r for r in par_portee[PorteeRegle.SERVICE_LAVEUR]
        if r.prestation_id == prestation_id and r.employe_id == employe_id
    ]
    if specifices:
        r = specifices[0]
        return ResolutionTaux(float(r.taux), r.portee, r.id)
    individuelles = [
        r for r in par_portee[PorteeRegle.INDIVIDUELLE]
        if r.employe_id == employe_id
    ]
    if individuelles:
        r = individuelles[0]
        return ResolutionTaux(float(r.taux), r.portee, r.id)
    generales = par_portee[PorteeRegle.GENERALE]
    if generales:
        r = generales[0]
        return ResolutionTaux(float(r.taux), r.portee, r.id)
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Aucune règle de commission active pour ce service et ce laveur.",
    )


def verifier_transition(commission: Commission, nouvel_etat: EtatCommission) -> None:
    """Vérifie la transition via la table ``TRANSITIONS_COMMISSION``."""
    if nouvel_etat not in TRANSITIONS_COMMISSION[commission.etat]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Transition {commission.etat.value} -> {nouvel_etat.value} "
                "non autorisée."
            ),
        )


def verifier_motif(motif: str | None) -> None:
    """Motif obligatoire pour annulation et ajustement."""
    if motif is None or len(motif.strip()) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Un motif d'au moins 3 caractères est obligatoire.",
        )


def _facture_de_l_ordre(tdb: Session, ordre_id: uuid.UUID) -> Facture:
    facture = (
        tdb.query(Facture)
        .filter(
            Facture.ordre_id == ordre_id,
            Facture.statut.in_([
                EtatFacture.VALIDEE,
                EtatFacture.PARTIELLEMENT_PAYEE,
                EtatFacture.PAYEE,
            ]),
        )
        .order_by(Facture.date_creation.desc())
        .first()
    )
    if facture is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aucune facture valide liée à cet ordre.",
        )
    return facture


def _historiser(
    tdb: Session, commission: Commission, avant: str | None, apres: str,
    employe_id: uuid.UUID | None, motif: str | None,
) -> None:
    tdb.add(HistoriqueCommission(
        commission_id=commission.id,
        etat_avant=avant,
        etat_apres=apres,
        employe_id=employe_id,
        motif=motif,
    ))


def calculer_commission(
    tdb: Session,
    *,
    ordre_id: uuid.UUID,
    employe_id: uuid.UUID,
    cle_idempotence: uuid.UUID,
    employe_calcul_id: uuid.UUID,
) -> list[Commission]:
    """
    Calcule une commission par ligne facturée de l'ordre, pour un laveur.

    Idempotent par (ordre, ligne, employe). Aucun calcul si l'ordre n'est
    pas REMIS ; aucune relecture de règle après le calcul.
    """
    cle = str(cle_idempotence)
    empreinte = empreinte_payload({
        "ordre_id": str(ordre_id), "employe_id": str(employe_id),
    })
    # Idempotence standard : une même clé + même empreinte renvoie les
    # commissions existantes ; clé + empreinte différente -> 409.
    deja = verifier_idempotence(tdb, Commission, cle, empreinte)
    if deja is not None:
        return (
            tdb.query(Commission)
            .filter(Commission.cle_idempotence == cle)
            .order_by(Commission.date_calcul)
            .all()
        )

    exiger_ordre_remis(tdb, ordre_id)
    facture = _facture_de_l_ordre(tdb, ordre_id)
    regles = tdb.query(RegleCommission).filter(
        RegleCommission.active.is_(True)
    ).all()
    if not regles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Aucune règle de commission active configurée.",
        )

    lignes = (
        tdb.query(LigneFacture)
        .filter(LigneFacture.facture_id == facture.id)
        .all()
    )
    resultats: list[Commission] = []
    for ligne in lignes:
        if tdb.query(Commission).filter(
            Commission.ordre_id == ordre_id,
            Commission.ligne_facture_id == ligne.id,
            Commission.employe_id == employe_id,
        ).first():
            continue
        resolution = resoudre_taux(regles, ligne.prestation_id, employe_id)
        base = extraire_base_ligne(ligne)
        commission = Commission(
            numero_commission=generer_numero(
                tdb, "COM", Commission, "numero_commission",
            ),
            ordre_id=ordre_id,
            facture_id=facture.id,
            ligne_facture_id=ligne.id,
            employe_id=employe_id,
            regle_id=resolution.regle_id,
            portee_regle=resolution.portee,
            taux_applique=resolution.taux,
            base_calcul=base,
            montant=calculer_montant_commission(base, resolution.taux),
            devise=facture.devise,
            etat=EtatCommission.CALCULEE,
            employe_calcul_id=employe_calcul_id,
            cle_idempotence=cle,
            empreinte_request=empreinte,
        )
        tdb.add(commission)
        tdb.flush()
        _historiser(tdb, commission, None, "CALCULEE", employe_calcul_id, None)
        resultats.append(commission)

    journaliser(
        tdb, employe_id=employe_calcul_id, action="CALCUL_COMMISSION",
        objet="commissions", valeur_apres=facture.numero_facture,
        correlation_id=cle,
    )
    transaction(tdb, "le calcul des commissions")
    for commission in resultats:
        tdb.refresh(commission)
    return resultats


def montant_effectif(tdb: Session, commission: Commission) -> float:
    """Dernier montant figuré (ajusté si besoin), ordre garanti en SQL."""
    dernier = (
        tdb.query(AjustementCommission)
        .filter(AjustementCommission.commission_id == commission.id)
        .order_by(AjustementCommission.date_creation.desc(), AjustementCommission.id.desc())
        .first()
    )
    return a_float(dernier.montant_apres) if dernier else a_float(commission.montant)


def ajuster_commission(
    tdb: Session,
    commission: Commission,
    *,
    type_ajustement: TypeAjustement,
    motif: str,
    montant_apres: float,
    origine_id: uuid.UUID | None,
    employe_id: uuid.UUID,
    cle_idempotence: uuid.UUID,
) -> AjustementCommission:
    """Crée un ajustement + historique ; ne mute jamais ``Commission.montant``."""
    verifier_motif(motif)
    verifier_transition(commission, EtatCommission.AJUSTEE)
    cle = str(cle_idempotence)
    empreinte = empreinte_payload({
        "commission_id": str(commission.id),
        "montant_apres": montant_apres,
        "type": type_ajustement.value,
    })
    existant = verifier_idempotence(tdb, AjustementCommission, cle, empreinte)
    if existant is not None:
        return existant

    avant = montant_effectif(tdb, commission)
    delta = round(float(montant_apres) - avant, 2)
    ajustement = AjustementCommission(
        numero_ajustement=generer_numero(
            tdb, "AJC", AjustementCommission, "numero_ajustement",
        ),
        commission_id=commission.id,
        type_ajustement=type_ajustement,
        montant_avant=avant,
        montant_apres=float(montant_apres),
        delta=delta,
        devise=commission.devise,
        motif=motif,
        avoir_id=origine_id if type_ajustement == TypeAjustement.AVOIR else None,
        remboursement_id=(
            origine_id if type_ajustement == TypeAjustement.REMBOURSEMENT else None
        ),
        ordre_id=(
            origine_id
            if type_ajustement == TypeAjustement.ANNULATION_ORDRE else None
        ),
        employe_id=employe_id,
        cle_idempotence=cle,
        empreinte_request=empreinte,
    )
    tdb.add(ajustement)
    _historiser(tdb, commission, commission.etat.value, "AJUSTEE", employe_id, motif)
    commission.etat = EtatCommission.AJUSTEE
    commission.motif = motif
    journaliser(
        tdb, employe_id=employe_id, action="AJUSTEMENT_COMMISSION",
        objet="commissions", valeur_avant=str(avant),
        valeur_apres=str(montant_apres), motif=motif, correlation_id=cle,
    )
    transaction(tdb, "l'ajustement de commission")
    tdb.refresh(ajustement)
    return ajustement


def ajuster_depuis_evenement(
    tdb: Session,
    *,
    ordre_id: uuid.UUID,
    type_ajustement: TypeAjustement,
    motif: str,
    employe_id: uuid.UUID,
    origine_id: uuid.UUID | None = None,
    montant_apres: float | None = None,
) -> list[AjustementCommission]:
    """
    Hook best-effort appelé depuis l'annulation d'ordre, l'avoir et le
    remboursement (lots 4 et 5). Trace un ajustement par commission non
    payée liée à l'ordre. Aucune mutation de facture, aucun retour d'erreur
    si aucune commission n'existe.
    """
    commissions = (
        tdb.query(Commission)
        .filter(
            Commission.ordre_id == ordre_id,
            Commission.etat.notin_([
                EtatCommission.PAYEE, EtatCommission.ANNULEE,
            ]),
        )
        .all()
    )
    resultats: list[AjustementCommission] = []
    for commission in commissions:
        cle = uuid.uuid4()
        # Montant conservateur : on ne réduit la commission que si
        # l'événement le demande explicitement (annulation d'ordre).
        # Un avoir partiel est tracé sans changer le montant tant que la
        # règle de pro-rata n'est pas validée par l'éditeur.
        cible = (
            montant_apres
            if montant_apres is not None
            else montant_effectif(tdb, commission)
        )
        try:
            resultats.append(ajuster_commission(
                tdb, commission,
                type_ajustement=type_ajustement,
                motif=motif,
                montant_apres=cible,
                origine_id=origine_id,
                employe_id=employe_id,
                cle_idempotence=cle,
            ))
        except HTTPException:
            logger.warning(
                "Ajustement automatique ignoré pour la commission %s",
                commission.numero_commission,
            )
            tdb.rollback()
    return resultats
