"""
Routes de supervision (Lot 10, D3.1) — lecture seule, admin uniquement.

Aucune route n'écrit dans le registre ou dans une base tenant. Les tenants
sont listés depuis la session centrale du jeton ; aucune clé ni secret
n'apparaît dans les réponses.
"""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe, get_db
from server.schemas.supervision import (
    PoolsSupervision,
    TenantSupervision,
)
from server.services import supervision as service

router = APIRouter(prefix="/api/supervision", tags=["Supervision"])


@router.get("/tenants", response_model=list[TenantSupervision])
def lister_tenants(
    contexte: tuple = Depends(get_current_employe),
    db: Session = Depends(get_db),
) -> list[TenantSupervision]:
    """Liste des tenants avec noms techniques tronqués."""
    employe, tdb, _ = contexte
    exiger_permission(tdb, employe, "supervision:read")
    return service.lister_tenants(db)


@router.get("/tenants/{tenant_id}", response_model=TenantSupervision)
def lire_tenant(
    tenant_id: uuid.UUID,
    contexte: tuple = Depends(get_current_employe),
    db: Session = Depends(get_db),
) -> TenantSupervision:
    """Détail d'un tenant (UUID typé → 422 si malformé)."""
    employe, tdb, _ = contexte
    exiger_permission(tdb, employe, "supervision:read")
    return service.lire_tenant(db, tenant_id)


@router.get("/pool", response_model=PoolsSupervision)
def lire_pools(
    contexte: tuple = Depends(get_current_employe),
    db: Session = Depends(get_db),
) -> PoolsSupervision:
    """Compteurs de pool, sans DSN ni secret."""
    employe, tdb, _ = contexte
    exiger_permission(tdb, employe, "supervision:read")
    return service.lire_pools(db)
