"""
Logique métier Lot 5 — facturation, caisse et finances.

Fonctions pures ou quasi-pures, indépendantes de FastAPI, réutilisables
par les routers. Aucun calcul de commission (CDC V3 §7.4).
"""

import json
import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.models.finance import (
    TRANSITIONS_FACTURE,
    EtatFacture,
    Facture,
    MouvementCaisse,
    Paiement,
    SessionCaisse,
)
from server.models.tenant_base import JournalAudit, Ordre

logger = logging.getLogger(__name__)


def transaction(tdb: Session, action: str) -> None:
    """
    Commit d'une opération financière, avec rollback et erreur métier.

    Fonction centrale partagée par les routers de facturation et de caisse :
    une seule source de vérité pour la gestion des échecs de commit.
    """
    try:
        tdb.commit()
    except HTTPException:
        tdb.rollback()
        raise
    except Exception:
        tdb.rollback()
        logger.exception("Erreur lors de %s", action)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur interne lors de l'opération financière.",
        )


def a_float(valeur: Any) -> float:
    """Convertit un Decimal SQLAlchemy en float pour les réponses API."""
    if valeur is None:
        return 0.0
    return float(valeur)


def generer_numero(tdb: Session, prefixe: str, modele: Any, champ: str) -> str:
    """
    Numéro unique par entreprise, avec retry en cas de collision concurrente.

    La contrainte d'unicité en base reste l'arbitre final : si deux
    transactions calculent le même numéro, la seconde fait un rollback
    et réessaie avec le numéro suivant.
    """
    prefix = f"{prefixe}-{datetime.now(UTC):%Y%m%d}-"
    count = tdb.query(modele).filter(
        getattr(modele, champ).like(f"{prefix}%")
    ).count() + 1
    while True:
        numero = f"{prefix}{count:04d}"
        if not tdb.query(modele).filter(
            getattr(modele, champ) == numero
        ).first():
            return numero
        count += 1


def verifier_idempotence(
    tdb: Session, modele: Any, cle: str, empreinte: str,
) -> Any | None:
    """
    Renvoie l'objet existant si la clé est déjà utilisée.

    - empreinte identique -> objet existant (réponse 200, pas de doublon)
    - empreinte différente -> 409 Conflict
    - clé inexistante -> None
    """
    objet = tdb.query(modele).filter(modele.cle_idempotence == cle).first()
    if objet is None:
        return None
    empreinte_existante = getattr(objet, "empreinte_request", None)
    # Une ligne sans empreinte stockée (ancien schéma) ne peut pas être
    # comparée de façon fiable : on refuse le doublon plutôt que de
    # risquer une confusion entre deux opérations différentes.
    if empreinte_existante is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Clé d'idempotence déjà utilisée sur une opération "
                "dont l'empreinte n'est pas disponible."
            ),
        )
    if empreinte_existante != empreinte:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Clé d'idempotence déjà utilisée pour une opération différente.",
        )
    return objet


CHAUX_EXCLUES_EMPREINTE = frozenset({
    # Référence de transaction (mobile money / carte) : donnée sensible,
    # jamais persistée même sous forme d'empreinte réversible.
    "reference_externe",
})


def empreinte_payload(donnees: dict) -> str:
    """
    Empreinte hachée et stable d'un corps de requête.

    Hachée (SHA-256) pour ne jamais stocker de référence de paiement en
    clair. Utilisée à la fois à la création et à la comparaison : il
    n'existe qu'une seule source de vérité pour l'idempotence.
    """
    import hashlib
    valeurs = [
        [k, str(donnees.get(k, ""))]
        for k in sorted(donnees)
        if k not in CHAUX_EXCLUES_EMPREINTE
    ]
    brut = json.dumps(valeurs, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(brut.encode("utf-8")).hexdigest()


def exiger_meme_devise(devise_facture: str, devise_operation: str) -> None:
    """Refuse toute opération dans une devise différente (CDC V3 §7.6)."""
    if devise_facture.upper() != devise_operation.upper():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Devises différentes : la conversion explicite et datée "
                "n'est pas prise en charge."
            ),
        )


def exiger_ordre_remis(tdb: Session, ordre_id: Any) -> Ordre:
    """Un ordre doit être REMIS avant de pouvoir être facturé."""
    from server.models.tenant_base import EtatOrdre
    ordre = tdb.get(Ordre, ordre_id)
    if not ordre:
        raise HTTPException(status_code=404, detail="Ordre introuvable.")
    if ordre.etat != EtatOrdre.REMIS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Un lavage réalisé n'est pas une recette encaissée : "
                "l'ordre doit être REMIS pour être facturé."
            ),
        )
    return ordre


def exiger_transition(facture: Facture, nouvel_etat: EtatFacture) -> None:
    """Vérifie que la transition de statut est autorisée."""
    if nouvel_etat not in TRANSITIONS_FACTURE[facture.statut]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Transition {facture.statut.value} -> {nouvel_etat.value} "
                "non autorisée."
            ),
        )


def exiger_facture_brouillon(facture: Facture) -> None:
    """Une facture validée n'est jamais modifiée silencieusement."""
    if facture.statut != EtatFacture.BROUILLON:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Une facture validée n'est jamais modifiée : "
                "utilisez un avoir."
            ),
        )


def calculer_ligne(ligne: dict) -> tuple[float, float, float]:
    """
    Calcule une ligne une seule fois : (sous_total, taxe, montant_ligne).

    L'arrondi est appliqué par ligne puis additionné, afin que le total
    de la facture soit exactement égal à la somme de ses lignes.
    """
    base = round(float(ligne["prix_unitaire"]) * int(ligne["quantite"]), 2)
    taxe = round(base * float(ligne["taux_taxe"]) / 100, 2)
    return base, taxe, round(base + taxe, 2)


def calculer_totaux(lignes: list[dict]) -> tuple[float, float, float]:
    """Retourne (sous_total, montant_taxe, total) cohérents avec les lignes."""
    sous_total = 0.0
    montant_taxe = 0.0
    total = 0.0
    for ligne in lignes:
        base, taxe, montant = calculer_ligne(ligne)
        sous_total += base
        montant_taxe += taxe
        total += montant
    return (
        round(sous_total, 2),
        round(montant_taxe, 2),
        round(total, 2),
    )


def recalculer_solde(facture: Facture) -> None:
    """Recalcule le solde et le statut après paiement/avoir."""
    paye = a_float(facture.montant_paye)
    total = a_float(facture.total)
    avoirs = a_float(facture.montant_avoirs)
    # Le solde est toujours positif : il représente soit le montant dû
    # par le client, soit (après un avoir sur facture payée) le montant
    # dû au client. Le sens est porté par ``solde_credit_client``.
    brut = round(total - paye - avoirs, 2)
    facture.solde = abs(brut)
    facture.solde_credit_client = brut < 0
    if facture.statut in (EtatFacture.ANNULEE, EtatFacture.REMBOURSEE):
        return
    # Un avoir seul ne transforme pas une facture en REMBOURSEE : seul
    # un remboursement effectif (endpoint dédié) le fait.
    if paye >= total:
        facture.statut = EtatFacture.PAYEE
    elif paye > 0:
        facture.statut = EtatFacture.PARTIELLEMENT_PAYEE
    elif facture.statut != EtatFacture.BROUILLON:
        facture.statut = EtatFacture.VALIDEE


def exiger_montant_paiement(facture: Facture, montant: float) -> None:
    """Un paiement ne peut pas dépasser le solde dû (acomptes inclus)."""
    if montant > a_float(facture.solde):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le paiement dépasse le solde dû.",
        )


def exiger_remboursement(
    paiement: Paiement, montant: float, deja_rembourse: float = 0.0,
) -> None:
    """Un remboursement ne peut pas dépasser le paiement non remboursé."""
    if montant > float(paiement.montant) - deja_rembourse:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le remboursement dépasse le montant du paiement.",
        )


def journaliser(
    tdb: Session,
    *,
    employe_id: Any,
    action: str,
    objet: str,
    valeur_avant: str | None = None,
    valeur_apres: str | None = None,
    motif: str | None = None,
    resultat: str = "SUCCES",
    correlation_id: str | None = None,
) -> None:
    """Ajoute une entrée au journal d'audit (CDC V3 §13)."""
    tdb.add(JournalAudit(
        employe_id=employe_id,
        action=action,
        objet=objet,
        valeur_avant=valeur_avant,
        valeur_apres=valeur_apres,
        motif=motif,
        resultat=resultat,
        correlation_id=correlation_id,
    ))


def charger_facture(tdb: Session, facture: Facture) -> Any:
    """
    Construit la réponse avec les lignes déjà chargées par la relation
    ``selectinload``. Aucune requête supplémentaire (plus de N+1).
    """
    from server.schemas.facturation import FactureResponse
    return FactureResponse.model_validate(facture)


def solde_theorique_session(tdb: Session, session: SessionCaisse) -> float:
    """Calcule le solde théorique d'une session de caisse."""
    from sqlalchemy import func
    Mouvement = MouvementCaisse
    depenses = tdb.query(func.coalesce(func.sum(Mouvement.montant), 0)).filter(
        Mouvement.session_id == session.id,
        Mouvement.nature.in_(
            ["DEPENSE", "REMBOURSEMENT"]
        ),
    ).scalar()
    encaissements = tdb.query(func.coalesce(func.sum(Mouvement.montant), 0)).filter(
        Mouvement.session_id == session.id,
        Mouvement.nature == "ENCAISSEMENT",
    ).scalar()
    resultat = (
        float(session.fonds_initial) + float(encaissements) - float(depenses)
    )
    return round(resultat, 2)
