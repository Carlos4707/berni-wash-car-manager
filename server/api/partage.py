"""
Routes — Lot 7 : règles de partage des commissions (DECISION_LOT7 §3).

Les règles et les parts vivent dans la base tenant. Aucune commission
calculée au lot 6 n'est modifiée : le partage est une couche additive.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe
from server.models.commission import Commission
from server.models.partage_commission import ReglePartageCommission
from server.models.registre import Tenant
from server.models.tenant_base import Employe
from server.services.finance import journaliser, transaction
from server.services.partage_commission import calculer_parts

router = APIRouter(prefix="/api", tags=["Lot 7 — Partage commissions"])
Auth = tuple[Employe, Session, Tenant]


class ReglePartageCreate(BaseModel):
    role: str
    pourcentage: float
    cle_idempotence: uuid.UUID


class PartageCreate(BaseModel):
    cle_idempotence: uuid.UUID


class PartResponse(BaseModel):
    role: str
    montant: float
    devise: str
    pourcentage: float


def _regles_actives(tdb: Session) -> list[ReglePartageCommission]:
    return tdb.query(ReglePartageCommission).all()


@router.post(
    "/regles-partage-commission",
    status_code=status.HTTP_201_CREATED,
)
def creer_regle(payload: ReglePartageCreate, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    exiger_permission(tdb, emp, "commissions:configure")
    cle = str(payload.cle_idempotence)
    existante = tdb.query(ReglePartageCommission).filter(
        ReglePartageCommission.cle_idempotence == cle,
    ).first()
    if existante is not None:
        return {"id": str(existante.id), "idempotent": True}

    if tdb.query(ReglePartageCommission).filter(
        ReglePartageCommission.role == payload.role,
    ).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Une règle existe déjà pour ce rôle.",
        )
    tdb.add(ReglePartageCommission(
        role=payload.role,
        pourcentage=float(payload.pourcentage),
        cle_idempotence=cle,
    ))
    journaliser(
        tdb, employe_id=emp.id, action="CREATION_REGLE_PARTAGE",
        objet="regles_partage_commission",
        valeur_apres=f"{payload.role}:{payload.pourcentage}%",
        correlation_id=cle,
    )
    transaction(tdb, "la création de règle de partage")
    tdb.flush()
    return {"role": payload.role, "pourcentage": payload.pourcentage, "idempotent": False}


@router.get("/regles-partage-commission")
def lire_regles(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    exiger_permission(tdb, emp, "commissions:read")
    return [
        {"role": r.role, "pourcentage": r.pourcentage}
        for r in _regles_actives(tdb)
    ]


@router.post("/commissions/{commission_id}/partager")
def partager(
    commission_id: uuid.UUID,
    payload: PartageCreate,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    exiger_permission(tdb, emp, "commissions:configure")
    commission = tdb.get(Commission, commission_id)
    if commission is None:
        raise HTTPException(status_code=404, detail="Commission introuvable.")
    parts = calculer_parts(
        tdb, commission, _regles_actives(tdb), str(payload.cle_idempotence),
    )
    journaliser(
        tdb, employe_id=emp.id, action="PARTAGE_COMMISSION",
        objet="commissions", valeur_avant=str(commission_id),
        correlation_id=str(payload.cle_idempotence),
    )
    transaction(tdb, "le partage de commission")
    return {
        "parts": [
            PartResponse(
                role=p.role, montant=p.montant, devise=p.devise,
                pourcentage=p.pourcentage,
            ).model_dump()
            for p in parts
        ]
    }
