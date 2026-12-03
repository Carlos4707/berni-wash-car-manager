"""
API — Lot 4 : Ordres de lavage, affectations, états, historique,
ticket de dépôt et code à usage unique (CDC V3 §7.3).

Le calcul des commissions (§7.4) est volontairement exclu : la base
de calcul n'est pas encore validée.
"""

import logging
import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe
from server.models.registre import Tenant
from server.models.tenant_base import (
    TRANSITIONS_ORDRE,
    AffectationOrdre,
    Client,
    Employe,
    EtatOrdre,
    HistoriqueOrdre,
    LigneOrdre,
    Ordre,
    Prestation,
    Vehicule,
)
from server.schemas.ordre import (
    AffectationRequest,
    AffectationResponse,
    AffectationsResponse,
    ChangementEtat,
    HistoriqueResponse,
    LigneOrdreResponse,
    OrdreCreate,
    OrdreResponse,
    RemiseRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ordres", tags=["Lot 4 — Ordres de lavage"])

Auth = tuple[Employe, Session, Tenant]


def _exiger(tdb: Session, emp: Employe, code: str) -> None:
    exiger_permission(tdb, emp, code)


def _generer_numero(tdb: Session) -> str:
    """Numéro unique par entreprise (CDC V3 §7.5, réutilisé ici)."""
    prefixe = f"ORD-{datetime.now(UTC):%Y%m%d}-"
    count = tdb.query(Ordre).filter(
        Ordre.numero_ordre.like(f"{prefixe}%")
    ).count() + 1
    while True:
        numero = f"{prefixe}{count:04d}"
        if not tdb.query(Ordre).filter(Ordre.numero_ordre == numero).first():
            return numero
        count += 1


def _journaliser(
    tdb: Session, ordre_id, etat: EtatOrdre, employe_id, motif: str | None,
) -> None:
    tdb.add(HistoriqueOrdre(
        ordre_id=ordre_id, etat=etat, employe_id=employe_id, motif=motif,
    ))


def _charger_reponse(tdb: Session, ordre: Ordre) -> OrdreResponse:
    """Construit la réponse avec les lignes (évite le lazy-loading après fermeture)."""
    lignes = tdb.query(LigneOrdre).filter(
        LigneOrdre.ordre_id == ordre.id
    ).all()
    data = OrdreResponse.model_validate(ordre)
    data.lignes = [LigneOrdreResponse.model_validate(l) for l in lignes]
    return data


@router.post("", response_model=OrdreResponse, status_code=status.HTTP_201_CREATED)
def creer_ordre(
    payload: OrdreCreate,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "ordres:create")
    if not tdb.get(Client, payload.client_id):
        raise HTTPException(status_code=404, detail="Client introuvable.")
    if not tdb.get(Vehicule, payload.vehicule_id):
        raise HTTPException(status_code=404, detail="Véhicule introuvable.")

    lignes = []
    total = 0.0
    for ligne in payload.services:
        if not tdb.get(Prestation, ligne.prestation_id):
            raise HTTPException(status_code=404, detail="Prestation introuvable.")
        montant = ligne.prix_unitaire * ligne.quantite
        total += montant
        lignes.append(LigneOrdre(
            prestation_id=ligne.prestation_id,
            prix_unitaire=ligne.prix_unitaire,
            quantite=ligne.quantite,
        ))

    ordre = Ordre(
        numero_ordre=_generer_numero(tdb),
        client_id=payload.client_id,
        vehicule_id=payload.vehicule_id,
        etat=EtatOrdre.ARRIVE,
        total=total,
        devise=payload.devise,
        observations=payload.observations,
        ticket_depot=secrets.token_urlsafe(12),
        code_remise=secrets.token_urlsafe(12),
    )
    tdb.add(ordre)
    tdb.flush()
    for ligne in lignes:
        ligne.ordre_id = ordre.id
        tdb.add(ligne)
    _journaliser(tdb, ordre.id, EtatOrdre.ARRIVE, emp.id, None)
    tdb.commit()
    tdb.refresh(ordre)
    return _charger_reponse(tdb, ordre)


@router.get("", response_model=list[OrdreResponse])
def lire_ordres(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "ordres:read")
    ordres = tdb.query(Ordre).order_by(Ordre.date_creation.desc()).all()
    return [_charger_reponse(tdb, o) for o in ordres]


@router.get("/{ordre_id}", response_model=OrdreResponse)
def lire_ordre(ordre_id, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "ordres:read")
    ordre = tdb.get(Ordre, ordre_id)
    if not ordre:
        raise HTTPException(status_code=404, detail="Ordre introuvable.")
    return _charger_reponse(tdb, ordre)


@router.patch("/{ordre_id}/etat", response_model=OrdreResponse)
def changer_etat(
    ordre_id,
    payload: ChangementEtat,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "ordres:update")
    ordre = tdb.get(Ordre, ordre_id)
    if not ordre:
        raise HTTPException(status_code=404, detail="Ordre introuvable.")
    if payload.etat not in TRANSITIONS_ORDRE[ordre.etat]:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Transition {ordre.etat.value} -> {payload.etat.value} "
                "non autorisée."
            ),
        )
    if payload.etat == EtatOrdre.ANNULE and not payload.motif:
        raise HTTPException(
            status_code=400, detail="Un motif est requis pour annuler un ordre."
        )
    ordre.etat = payload.etat
    if payload.etat == EtatOrdre.ANNULE:
        ordre.motif_annulation = payload.motif
    _journaliser(tdb, ordre.id, payload.etat, emp.id, payload.motif)
    tdb.commit()
    tdb.refresh(ordre)
    # Lot 6 : trace l'ajustement de commission lié (best-effort).
    if payload.etat == EtatOrdre.ANNULE:
        from server.models.commission import TypeAjustement
        from server.services.commission import ajuster_depuis_evenement
        ajuster_depuis_evenement(
            tdb, ordre_id=ordre.id,
            type_ajustement=TypeAjustement.ANNULATION_ORDRE,
            motif=f"Annulation d'ordre : {payload.motif}",
            origine_id=ordre.id, employe_id=emp.id, montant_apres=0.0,
        )
    return _charger_reponse(tdb, ordre)


@router.post("/{ordre_id}/remise", response_model=OrdreResponse)
def remettre_vehicule(
    ordre_id,
    payload: RemiseRequest,
    auth: Auth = Depends(get_current_employe),
):
    """Remise du véhicule — exige le code à usage unique."""
    emp, tdb, _ = auth
    _exiger(tdb, emp, "ordres:update")
    ordre = tdb.get(Ordre, ordre_id)
    if not ordre:
        raise HTTPException(status_code=404, detail="Ordre introuvable.")
    if ordre.code_remise_utilise or ordre.code_remise != payload.code_remise:
        raise HTTPException(status_code=400, detail="Code de remise invalide.")
    if ordre.etat != EtatOrdre.PRET_A_RECUPERER:
        raise HTTPException(
            status_code=400,
            detail="L'ordre doit être PRÊT_À_RÉCUPÉRER avant la remise.",
        )
    ordre.etat = EtatOrdre.REMIS
    ordre.code_remise_utilise = True
    ordre.date_remise = datetime.now(UTC)
    _journaliser(tdb, ordre.id, EtatOrdre.REMIS, emp.id, None)
    tdb.commit()
    tdb.refresh(ordre)
    return _charger_reponse(tdb, ordre)


@router.post(
    "/{ordre_id}/affectations",
    response_model=AffectationsResponse,
    status_code=status.HTTP_201_CREATED,
)
def affecter_employes(
    ordre_id,
    payload: AffectationRequest,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "ordres:update")
    ordre = tdb.get(Ordre, ordre_id)
    if not ordre:
        raise HTTPException(status_code=404, detail="Ordre introuvable.")
    affectations = []
    for eid in payload.employe_ids:
        if not tdb.get(Employe, eid):
            raise HTTPException(
                status_code=404, detail=f"Employé {eid} introuvable."
            )
        existe = tdb.query(AffectationOrdre).filter(
            AffectationOrdre.ordre_id == ordre_id,
            AffectationOrdre.employe_id == eid,
        ).first()
        if not existe:
            objet = AffectationOrdre(ordre_id=ordre_id, employe_id=eid)
            tdb.add(objet)
            affectations.append(objet)
    tdb.commit()
    for objet in affectations:
        tdb.refresh(objet)
    return AffectationsResponse(
        ordre_id=ordre_id,
        affectations=[AffectationResponse.model_validate(a) for a in affectations],
    )


@router.get("/{ordre_id}/affectations", response_model=AffectationsResponse)
def lire_affectations(ordre_id, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "ordres:read")
    lignes = tdb.query(AffectationOrdre).filter(
        AffectationOrdre.ordre_id == ordre_id
    ).all()
    return AffectationsResponse(
        ordre_id=ordre_id,
        affectations=[AffectationResponse.model_validate(a) for a in lignes],
    )


@router.get("/{ordre_id}/historique", response_model=list[HistoriqueResponse])
def lire_historique(ordre_id, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "ordres:read")
    entrees = tdb.query(HistoriqueOrdre).filter(
        HistoriqueOrdre.ordre_id == ordre_id
    ).order_by(HistoriqueOrdre.date_heure).all()
    return [HistoriqueResponse.model_validate(e) for e in entrees]
