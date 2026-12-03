"""
API — Lot 6 : commissions des laveurs (CDC V3 §7.4).

Décisions gelées : base = LigneFacture.montant_ligne (TTC après remise),
commission pleine par laveur affecté, calcul par endpoint explicite.
Aucune modification directe d'une commission calculée : ajustements uniquement.
"""

import json
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe
from server.models.commission import (
    AjustementCommission,
    Commission,
    EtatCommission,
    HistoriqueCommission,
    PaiementCommission,
    RegleCommission,
)
from server.models.registre import Tenant
from server.models.tenant_base import Employe, JournalAudit
from server.schemas.commission import (
    ActionCommission,
    AjustementCommissionCreate,
    AjustementCommissionResponse,
    AnnulationCommission,
    ApprobationCommission,
    CommissionCalculCreate,
    CommissionResponse,
    HistoriqueCommissionResponse,
    PaiementCommissionCreate,
    RegleCommissionCreate,
    RegleCommissionResponse,
)
from server.services.commission import (
    _historiser,
    ajuster_commission,
    calculer_commission,
    montant_effectif,
    verifier_motif,
    verifier_transition,
)
from server.services.finance import (
    a_float,
    empreinte_payload,
    exiger_meme_devise,
    generer_numero,
    journaliser,
    transaction,
    verifier_idempotence,
)

router = APIRouter(prefix="/api", tags=["Lot 6 — Commissions"])

Auth = tuple[Employe, Session, Tenant]


def _exiger(tdb: Session, emp: Employe, code: str) -> None:
    exiger_permission(tdb, emp, code)


def _reponse_idempotente(donnees: BaseModel) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=json.loads(donnees.model_dump_json()),
    )


def _verifier_portee(payload: RegleCommissionCreate) -> None:
    if payload.portee.value == "SERVICE_LAVEUR" and payload.prestation_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Une règle SERVICE_LAVEUR exige une prestation.",
        )
    if (
        payload.portee.value in ("INDIVIDUELLE", "SERVICE_LAVEUR")
        and payload.employe_id is None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cette portée exige un employé.",
        )


def _regle(tdb: Session, regle_id: uuid.UUID) -> RegleCommission:
    regle = tdb.get(RegleCommission, regle_id)
    if regle is None:
        raise HTTPException(status_code=404, detail="Règle introuvable.")
    return regle


def _commission(tdb: Session, commission_id: uuid.UUID) -> Commission:
    commission = tdb.get(Commission, commission_id)
    if commission is None:
        raise HTTPException(status_code=404, detail="Commission introuvable.")
    return commission


# ── Règles ─────────────────────────────────────────────────────────


@router.post(
    "/regles-commission", response_model=RegleCommissionResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_regle(payload: RegleCommissionCreate, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "regles_commission:create")
    _verifier_portee(payload)
    cle = str(payload.cle_idempotence)
    empreinte = empreinte_payload(payload.model_dump(mode="json"))
    existante = verifier_idempotence(tdb, RegleCommission, cle, empreinte)
    if existante is not None:
        return _reponse_idempotente(RegleCommissionResponse.model_validate(existante))

    doublon = tdb.query(RegleCommission).filter(
        RegleCommission.portee == payload.portee,
        RegleCommission.prestation_id == payload.prestation_id,
        RegleCommission.employe_id == payload.employe_id,
        RegleCommission.active.is_(True),
    ).first()
    if doublon:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Une règle active identique existe déjà.",
        )
    regle = RegleCommission(
        portee=payload.portee,
        prestation_id=payload.prestation_id,
        employe_id=payload.employe_id,
        taux=payload.taux,
        libelle=payload.libelle,
        cle_idempotence=cle,
        empreinte_request=empreinte,
    )
    tdb.add(regle)
    journaliser(
        tdb, employe_id=emp.id, action="CREATION_REGLE_COMMISSION",
        objet="regles_commission", valeur_apres=str(payload.taux),
        correlation_id=cle,
    )
    transaction(tdb, "la création de règle de commission")
    tdb.refresh(regle)
    return RegleCommissionResponse.model_validate(regle)


@router.get("/regles-commission", response_model=list[RegleCommissionResponse])
def lire_regles(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "regles_commission:read")
    regles = tdb.query(RegleCommission).order_by(
        RegleCommission.date_creation.desc()
    ).all()
    return [RegleCommissionResponse.model_validate(r) for r in regles]


# ── Calcul ─────────────────────────────────────────────────────────


@router.post(
    "/commissions/calculer", response_model=list[CommissionResponse],
    status_code=status.HTTP_201_CREATED,
)
def calculer(payload: CommissionCalculCreate, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "commissions:calculate")
    resultats = calculer_commission(
        tdb,
        ordre_id=payload.ordre_id,
        employe_id=payload.employe_id,
        cle_idempotence=payload.cle_idempotence,
        employe_calcul_id=emp.id,
    )
    if not resultats:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Une commission existe déjà pour cet ordre et ce laveur.",
        )
    return [CommissionResponse.model_validate(c) for c in resultats]


# ── Lecture ────────────────────────────────────────────────────────


@router.get("/commissions", response_model=list[CommissionResponse])
def lire_commissions(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "commissions:read")
    commissions = tdb.query(Commission).order_by(
        Commission.date_calcul.desc()
    ).all()
    return [CommissionResponse.model_validate(c) for c in commissions]


@router.get("/commissions/{commission_id}", response_model=CommissionResponse)
def lire_commission(commission_id: uuid.UUID, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "commissions:read")
    return CommissionResponse.model_validate(_commission(tdb, commission_id))


@router.get(
    "/commissions/{commission_id}/historique",
    response_model=list[HistoriqueCommissionResponse],
)
def lire_historique(
    commission_id: uuid.UUID, auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "commissions:read")
    _commission(tdb, commission_id)
    entrees = tdb.query(HistoriqueCommission).filter(
        HistoriqueCommission.commission_id == commission_id
    ).order_by(HistoriqueCommission.date_heure).all()
    return [HistoriqueCommissionResponse.model_validate(e) for e in entrees]


# ── Cycle de vie ──────────────────────────────────────────────────


def _transition(
    tdb: Session, emp: Employe, commission: Commission,
    nouvel_etat: EtatCommission, motif: str | None,
    cle: uuid.UUID, action: str,
) -> Commission:
    # Idempotence : un double-clic avec la même clé ne doit pas créer
    # une seconde entrée d'historique ni écraser les dates de transition.
    deja = tdb.query(JournalAudit).filter(
        JournalAudit.correlation_id == str(cle),
        JournalAudit.action == action,
    ).first()
    if deja is not None:
        return commission
    verifier_transition(commission, nouvel_etat)
    if nouvel_etat == EtatCommission.ANNULEE:
        verifier_motif(motif)
    avant = commission.etat.value
    commission.etat = nouvel_etat
    if nouvel_etat == EtatCommission.A_APPROUVER:
        pass
    elif nouvel_etat == EtatCommission.APPROUVEE:
        commission.date_approbation = datetime.now(UTC)
        commission.employe_approbation_id = emp.id
    elif nouvel_etat == EtatCommission.PAYEE:
        commission.date_paiement = datetime.now(UTC)
        commission.employe_paiement_id = emp.id
    elif nouvel_etat == EtatCommission.ANNULEE:
        commission.motif = motif
    _historiser(tdb, commission, avant, nouvel_etat.value, emp.id, motif)
    journaliser(
        tdb, employe_id=emp.id, action=action, objet="commissions",
        valeur_avant=avant, valeur_apres=nouvel_etat.value,
        motif=motif, correlation_id=str(cle),
    )
    transaction(tdb, "la transition de commission")
    tdb.refresh(commission)
    return commission


@router.post("/commissions/{commission_id}/soumettre", response_model=CommissionResponse)
def soumettre(
    commission_id: uuid.UUID, payload: ActionCommission,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "commissions:submit")
    c = _commission(tdb, commission_id)
    return CommissionResponse.model_validate(_transition(
        tdb, emp, c, EtatCommission.A_APPROUVER, None,
        payload.cle_idempotence, "SOUMISSION_COMMISSION",
    ))


@router.post("/commissions/{commission_id}/approuver", response_model=CommissionResponse)
def approuver(
    commission_id: uuid.UUID, payload: ApprobationCommission,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "commissions:approve")
    c = _commission(tdb, commission_id)
    return CommissionResponse.model_validate(_transition(
        tdb, emp, c, EtatCommission.APPROUVEE, None,
        payload.cle_idempotence, "APPROBATION_COMMISSION",
    ))


@router.post("/commissions/{commission_id}/annuler", response_model=CommissionResponse)
def annuler(
    commission_id: uuid.UUID, payload: AnnulationCommission,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "commissions:cancel")
    c = _commission(tdb, commission_id)
    return CommissionResponse.model_validate(_transition(
        tdb, emp, c, EtatCommission.ANNULEE, payload.motif,
        payload.cle_idempotence, "ANNULATION_COMMISSION",
    ))


@router.post("/commissions/{commission_id}/payer", response_model=CommissionResponse)
def payer(
    commission_id: uuid.UUID, payload: PaiementCommissionCreate,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "commissions:pay")
    c = _commission(tdb, commission_id)
    cle = str(payload.cle_idempotence)
    empreinte = empreinte_payload(payload.model_dump(mode="json"))
    existant = verifier_idempotence(tdb, PaiementCommission, cle, empreinte)
    if existant is not None:
        return _reponse_idempotente(
            CommissionResponse.model_validate(_commission(tdb, commission_id))
        )

    exiger_meme_devise(c.devise, payload.devise)
    montant_attendu = montant_effectif(tdb, c)
    deja = float(tdb.query(
        func.coalesce(func.sum(PaiementCommission.montant), 0),
    ).filter(PaiementCommission.commission_id == c.id).scalar() or 0)
    if deja > montant_attendu or round(deja + payload.montant, 2) > montant_attendu:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le paiement dépasse le montant de la commission.",
        )

    paiement = PaiementCommission(
        numero_paiement_commission=generer_numero(
            tdb, "PAC", PaiementCommission, "numero_paiement_commission",
        ),
        commission_id=c.id,
        montant=payload.montant,
        devise=payload.devise,
        moyen=payload.moyen,
        employe_id=emp.id,
        cle_idempotence=cle,
        empreinte_request=empreinte,
    )
    tdb.add(paiement)
    if round(deja + payload.montant, 2) >= montant_attendu:
        _transition(tdb, emp, c, EtatCommission.PAYEE, None,
                    payload.cle_idempotence, "PAIEMENT_COMMISSION")
    else:
        journaliser(
            tdb, employe_id=emp.id, action="PAIEMENT_COMMISSION",
            objet="paiements_commission", valeur_apres=paiement.numero_paiement_commission,
            correlation_id=cle,
        )
        transaction(tdb, "le paiement de commission")
    tdb.refresh(c)
    return CommissionResponse.model_validate(c)


@router.post("/commissions/{commission_id}/ajuster", response_model=AjustementCommissionResponse)
def ajuster(
    commission_id: uuid.UUID, payload: AjustementCommissionCreate,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "commissions:adjust")
    c = _commission(tdb, commission_id)
    ajustement = ajuster_commission(
        tdb, c,
        type_ajustement=payload.type_ajustement,
        motif=payload.motif,
        montant_apres=payload.montant_apres,
        origine_id=payload.avoir_id or payload.remboursement_id or payload.ordre_id,
        employe_id=emp.id,
        cle_idempotence=payload.cle_idempotence,
    )
    return AjustementCommissionResponse.model_validate(ajustement)


# ── Rapport minimal ───────────────────────────────────────────────


@router.get("/finances/commissions")
def rapport_commissions(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "finances:read")
    # Dernier montant figuré par commission (ajusté si besoin) — jamais le
    # montant initial figé, sinon le rapport sur-déclare la dette.
    dernier_ajust = (
        tdb.query(
            AjustementCommission.commission_id.label("cid"),
            func.max(AjustementCommission.date_creation).label("dt"),
        )
        .group_by(AjustementCommission.commission_id)
        .subquery()
    )
    effectif = func.coalesce(AjustementCommission.montant_apres, Commission.montant)
    lignes = (
        tdb.query(
            Commission.devise,
            Commission.employe_id,
            Commission.etat,
            func.sum(effectif),
        )
        .outerjoin(
            dernier_ajust, dernier_ajust.c.cid == Commission.id
        )
        .outerjoin(
            AjustementCommission,
            (AjustementCommission.commission_id == Commission.id)
            & (AjustementCommission.date_creation == dernier_ajust.c.dt),
        )
        .group_by(Commission.devise, Commission.employe_id, Commission.etat)
        .all()
    )
    return [
        {
            "devise": devise,
            "employe_id": str(employe_id),
            "etat": etat.value,
            "total": a_float(total),
        }
        for devise, employe_id, etat, total in lignes
    ]

