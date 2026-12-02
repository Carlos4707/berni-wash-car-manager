"""
API — Lot 3 : Clients et véhicules (CDC V3 §7.1).

Toutes les routes exigent un JWT employé.
"""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe
from server.models.tenant_base import (
    Client,
    Employe,
    HistoriqueProprietaire,
    Vehicule,
)
from server.schemas.catalogue import (
    ChangementProprietaire,
    ClientCreate,
    ClientResponse,
    ProprietaireResponse,
    VehiculeCreate,
    VehiculeResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/clients", tags=["Lot 3 — Clients & Véhicules"])

Auth = tuple[Employe, Session, object]


def _exiger(tdb: Session, emp: Employe, code: str) -> None:
    exiger_permission(tdb, emp, code)


# ── Clients ────────────────────────────────────────────────────────

@router.post(
    "", response_model=ClientResponse, status_code=status.HTTP_201_CREATED,
)
def creer_client(
    payload: ClientCreate,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "clients:create")
    objet = Client(**payload.model_dump())
    tdb.add(objet)
    tdb.commit()
    tdb.refresh(objet)
    return objet


@router.get("", response_model=list[ClientResponse])
def lire_clients(
    recherche: str | None = None,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "clients:read")
    query = tdb.query(Client).filter(Client.actif.is_(True))
    if recherche:
        motif = f"%{recherche}%"
        query = query.filter(
            Client.nom.ilike(motif) | Client.postnom.ilike(motif)
        )
    return query.order_by(Client.nom).all()


# ── Véhicules ──────────────────────────────────────────────────────

@router.post(
    "/vehicules", response_model=VehiculeResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_vehicule(
    payload: VehiculeCreate,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "clients:create")
    client = tdb.get(Client, payload.client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client introuvable.")
    objet = Vehicule(**payload.model_dump())
    tdb.add(objet)
    tdb.flush()
    # Historique initial du propriétaire (CDC V3 §7.1)
    tdb.add(HistoriqueProprietaire(
        vehicule_id=objet.id, client_id=payload.client_id,
    ))
    tdb.commit()
    tdb.refresh(objet)
    return objet


@router.get("/{client_id}/vehicules", response_model=list[VehiculeResponse])
def lire_vehicules_client(
    client_id: UUID,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "clients:read")
    return tdb.query(Vehicule).filter(
        Vehicule.client_id == client_id,
        Vehicule.actif.is_(True),
    ).all()


@router.patch("/vehicules/{vehicule_id}/proprietaire")
def changer_proprietaire(
    vehicule_id: UUID,
    payload: ChangementProprietaire,
    auth: Auth = Depends(get_current_employe),
):
    """Transfère un véhicule à un autre client et trace le changement."""
    emp, tdb, _ = auth
    _exiger(tdb, emp, "clients:update")
    vehicule = tdb.get(Vehicule, vehicule_id)
    if not vehicule:
        raise HTTPException(status_code=404, detail="Véhicule introuvable.")
    if not tdb.get(Client, payload.client_id):
        raise HTTPException(status_code=404, detail="Nouveau client introuvable.")

    # Clôture de l'entrée d'historique courante
    courante = tdb.query(HistoriqueProprietaire).filter(
        HistoriqueProprietaire.vehicule_id == vehicule_id,
        HistoriqueProprietaire.date_fin.is_(None),
    ).first()
    from datetime import UTC, datetime
    if courante:
        courante.date_fin = datetime.now(UTC)
    tdb.add(HistoriqueProprietaire(
        vehicule_id=vehicule_id, client_id=payload.client_id,
    ))
    vehicule.client_id = payload.client_id
    tdb.commit()
    return {"succes": True, "client_id": str(payload.client_id)}


@router.get(
    "/vehicules/{vehicule_id}/proprietaires",
    response_model=list[ProprietaireResponse],
)
def lire_historique_proprietaires(
    vehicule_id: UUID,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "clients:read")
    entrees = tdb.query(HistoriqueProprietaire).filter(
        HistoriqueProprietaire.vehicule_id == vehicule_id,
    ).order_by(HistoriqueProprietaire.date_debut).all()
    return [
        ProprietaireResponse(
            client_id=e.client_id,
            date_debut=e.date_debut.isoformat(),
            date_fin=e.date_fin.isoformat() if e.date_fin else None,
        )
        for e in entrees
    ]
