"""
Routes — Lot 8 : langues et catalogue de traduction (CDC V3 §11).

Aucun secret n'est exposé : les catalogues ne contiennent que des messages
et des métadonnées publiques.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe
from server.i18n.catalogues import LANGUES, keys, meta
from server.models.localisation import PreferenceLangue
from server.models.registre import Tenant
from server.models.tenant_base import Employe
from server.schemas.i18n import (
    CatalogueResponse,
    PreferenceLangueCreate,
    PreferenceLangueResponse,
)

router = APIRouter(prefix="/api", tags=["Lot 8 — Internationalisation"])
Auth = tuple[Employe, Session, Tenant]


@router.get("/i18n/catalogue/{langue}", response_model=CatalogueResponse)
def lire_catalogue(langue: str, auth: Auth = Depends(get_current_employe)):
    """Métadonnées et clés d'un catalogue, sans contenu sensible."""
    _emp, _tdb, _tenant = auth
    if langue not in LANGUES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Langue non disponible.",
        )
    donnees = meta(langue)
    return CatalogueResponse(
        langue=langue,
        nom=donnees.get("nom", langue),
        revue=bool(donnees.get("revue", False)),
        cles=keys(langue),
    )


@router.post(
    "/preferences-langue",
    response_model=PreferenceLangueResponse,
    status_code=status.HTTP_201_CREATED,
)
def enregistrer_preferences(payload: PreferenceLangueCreate, auth: Auth = Depends(get_current_employe)):
    """Enregistre les trois langues d'un employé (interface, notifications, documents)."""
    emp, tdb, _ = auth
    exiger_permission(tdb, emp, "employes:update")
    existante = tdb.query(PreferenceLangue).filter(
        PreferenceLangue.employe_id == payload.employe_id,
    ).first()
    if existante is not None:
        existante.langue_interface = payload.langue_interface
        existante.langue_notifications = payload.langue_notifications
        existante.langue_documents = payload.langue_documents
        tdb.flush()
        return PreferenceLangueResponse.model_validate(existante)
    pref = PreferenceLangue(**payload.model_dump())
    tdb.add(pref)
    tdb.flush()
    return PreferenceLangueResponse.model_validate(pref)


@router.get("/preferences-langue", response_model=list[PreferenceLangueResponse])
def lire_preferences(auth: Auth = Depends(get_current_employe)):
    """Liste des préférences du tenant courant (isolation garantie par la session)."""
    emp, tdb, _ = auth
    exiger_permission(tdb, emp, "employes:read")
    return [
        PreferenceLangueResponse.model_validate(p)
        for p in tdb.query(PreferenceLangue).all()
    ]
