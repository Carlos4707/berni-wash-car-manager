"""
API — Lot 3 : Catalogue (catégories de véhicules, prestations, tarifs).

Toutes les routes exigent un JWT employé (CDC V3 §2.3, §13).
"""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe
from server.models.tenant_base import (
    CategorieVehicule,
    Employe,
    Prestation,
    Tarif,
)
from server.schemas.catalogue import (
    CategorieCreate,
    CategorieResponse,
    PrestationCreate,
    PrestationResponse,
    TarifCreate,
    TarifResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/catalogue", tags=["Lot 3 — Catalogue"])

Auth = tuple[Employe, Session, object]


def _exiger(tdb: Session, emp: Employe, code: str) -> None:
    exiger_permission(tdb, emp, code)


# ── Catégories de véhicules ────────────────────────────────────────

@router.post(
    "/categories", response_model=CategorieResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_categorie(
    payload: CategorieCreate,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "catalogue:create")
    if tdb.query(CategorieVehicule).filter(
        CategorieVehicule.nom == payload.nom
    ).first():
        raise HTTPException(status_code=400, detail="Catégorie déjà existante.")
    objet = CategorieVehicule(nom=payload.nom, description=payload.description)
    tdb.add(objet)
    tdb.commit()
    tdb.refresh(objet)
    return objet


@router.get("/categories", response_model=list[CategorieResponse])
def lire_categories(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "catalogue:read")
    return tdb.query(CategorieVehicule).order_by(CategorieVehicule.nom).all()


# ── Prestations ────────────────────────────────────────────────────

@router.post(
    "/prestations", response_model=PrestationResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_prestation(
    payload: PrestationCreate,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "catalogue:create")
    if tdb.query(Prestation).filter(Prestation.nom == payload.nom).first():
        raise HTTPException(status_code=400, detail="Prestation déjà existante.")
    objet = Prestation(**payload.model_dump())
    tdb.add(objet)
    tdb.commit()
    tdb.refresh(objet)
    return objet


@router.get("/prestations", response_model=list[PrestationResponse])
def lire_prestations(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "catalogue:read")
    return tdb.query(Prestation).order_by(Prestation.nom).all()


# ── Tarifs ─────────────────────────────────────────────────────────

@router.post(
    "/tarifs", response_model=TarifResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_tarif(
    payload: TarifCreate,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "catalogue:create")
    if not tdb.get(Prestation, payload.prestation_id):
        raise HTTPException(status_code=404, detail="Prestation introuvable.")
    if not tdb.get(CategorieVehicule, payload.categorie_id):
        raise HTTPException(status_code=404, detail="Catégorie introuvable.")
    existant = tdb.query(Tarif).filter(
        Tarif.prestation_id == payload.prestation_id,
        Tarif.categorie_id == payload.categorie_id,
    ).first()
    if existant:
        raise HTTPException(status_code=400, detail="Tarif déjà défini.")
    objet = Tarif(**payload.model_dump())
    tdb.add(objet)
    tdb.commit()
    tdb.refresh(objet)
    return objet


@router.get("/tarifs", response_model=list[TarifResponse])
def lire_tarifs(
    prestation_id: UUID | None = None,
    categorie_id: UUID | None = None,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "catalogue:read")
    query = tdb.query(Tarif)
    if prestation_id is not None:
        query = query.filter(Tarif.prestation_id == prestation_id)
    if categorie_id is not None:
        query = query.filter(Tarif.categorie_id == categorie_id)
    return query.all()
