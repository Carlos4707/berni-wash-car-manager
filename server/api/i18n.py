"""
Routes — Lot 8 : langues et catalogue de traduction (CDC V3 §11).

Aucun secret n'est exposé : les catalogues ne contiennent que des messages
et des métadonnées publiques.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe
from server.i18n.catalogues import (
    LANGUES,
    hash_catalogue,
    keys,
    messages,
    meta,
)
from server.models.localisation import DeviseEntreprise, PreferenceLangue
from server.models.registre import Tenant
from server.models.tenant_base import Employe
from server.schemas.i18n import (
    CatalogueContenuResponse,
    CatalogueResponse,
    LangueManifeste,
    ManifesteResponse,
    PreferenceLangueCreate,
    PreferenceLangueResponse,
)

router = APIRouter(prefix="/api", tags=["Lot 8 — Internationalisation"])
Auth = tuple[Employe, Session, Tenant]


class DeviseUpdate(BaseModel):
    devise: str

    @field_validator("devise")
    @classmethod
    def _iso(cls, valeur: str) -> str:
        code = valeur.strip().upper()
        if len(code) != 3 or not code.isalpha():
            raise ValueError("La devise doit être un code ISO à 3 lettres.")
        return code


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


@router.get("/i18n/manifeste", response_model=ManifesteResponse)
def manifeste_catalogues():
    """
    Manifeste public : langues disponibles et hash de contenu.

    Aucun JWT requis : le client doit pouvoir afficher l'écran de
    connexion dans la langue de l'utilisateur avant authentification.
    Le client n'embarque aucun fichier de traduction.
    """
    langues = {}
    for langue in LANGUES:
        donnees = meta(langue)
        langues[langue] = LangueManifeste(
            nom=donnees.get("nom", langue),
            revue=bool(donnees.get("revue", False)),
            hash=hash_catalogue(langue),
        )
    return ManifesteResponse(langues=langues)


@router.get("/i18n/catalogue/{langue}/contenu", response_model=CatalogueContenuResponse)
def contenu_catalogue(langue: str, auth: Auth = Depends(get_current_employe)):
    """Contenu complet d'un catalogue, sous JWT, pour le cache local du client."""
    _emp, _tdb, _tenant = auth
    if langue not in LANGUES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Langue non disponible.",
        )
    donnees = meta(langue)
    return CatalogueContenuResponse(
        langue=langue,
        nom=donnees.get("nom", langue),
        revue=bool(donnees.get("revue", False)),
        hash=hash_catalogue(langue),
        messages=messages(langue),
    )


@router.post(
    "/preferences-langue",
    response_model=PreferenceLangueResponse,
    status_code=status.HTTP_201_CREATED,
)
def enregistrer_preferences(payload: PreferenceLangueCreate, auth: Auth = Depends(get_current_employe)):
    """Enregistre les trois langues d'un employé (interface, notifications, documents)."""
    emp, tdb, _ = auth
    exiger_permission(tdb, emp, "langues:configure")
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
    exiger_permission(tdb, emp, "langues:read")
    return [
        PreferenceLangueResponse.model_validate(p)
        for p in tdb.query(PreferenceLangue).all()
    ]


@router.get("/devise-entreprise")
def lire_devise(auth: Auth = Depends(get_current_employe)):
    """Devise principale de l'entreprise (BIF par défaut)."""
    emp, tdb, _ = auth
    exiger_permission(tdb, emp, "devise:read")
    ligne = tdb.query(DeviseEntreprise).first()
    return {"devise": ligne.devise if ligne else "BIF"}


@router.put("/devise-entreprise")
def configurer_devise(payload: DeviseUpdate, auth: Auth = Depends(get_current_employe)):
    """
    Configure la devise de l'entreprise. Aucune opération existante
    n'est convertie ni réécrite (CDC V3 §7.6).
    """
    emp, tdb, _ = auth
    exiger_permission(tdb, emp, "devise:configure")
    ligne = tdb.query(DeviseEntreprise).first()
    if ligne is None:
        ligne = DeviseEntreprise(devise=payload.devise)
        tdb.add(ligne)
    else:
        ligne.devise = payload.devise
    tdb.flush()
    return {"devise": ligne.devise}
