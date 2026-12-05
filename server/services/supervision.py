"""
Service de supervision (Lot 10) — lecture seule, aucun secret.

Aucune fonction n'écrit dans le registre ni dans une base tenant. Les noms
de base techniques sont tronqués avant exposition ; les compteurs de pool
sont lus sans DSN ni identifiant.
"""

import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.models.registre import Tenant
from server.schemas.supervision import (
    PoolsSupervision,
    PoolSupervision,
    TenantSupervision,
)


def _vers_supervision(tenant: Tenant) -> TenantSupervision:
    """Vue tronquée d'un tenant (aucun nom de base complet)."""
    return TenantSupervision(
        id=tenant.id,
        base_technique=tenant.nom_base[:16],
        etat_provisionnement=tenant.etat_provisionnement.value,
        version_schema=tenant.version_schema,
        date_modification=tenant.date_modification.isoformat(),
    )


def lister_tenants(db: Session) -> list[TenantSupervision]:
    """Liste tous les tenants du registre, sans secret."""
    return [_vers_supervision(t) for t in db.query(Tenant).all()]


def lire_tenant(db: Session, tenant_id: uuid.UUID) -> TenantSupervision:
    """Détail d'un tenant ou 404, sans révéler de donnée sensible."""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant introuvable.",
        )
    return _vers_supervision(tenant)


def lire_pools(db: Session) -> PoolsSupervision:
    """Compteurs de pool central et du premier tenant, sans DSN."""
    # Valeurs de configuration documentées dans core/database.py et
    # core/tenant_db.py : aucun accès à un attribut privé du pool SQLAlchemy.
    central = PoolSupervision(pool_size=10, max_overflow=20)
    tenant = PoolSupervision(pool_size=5, max_overflow=10)
    return PoolsSupervision(central=central, tenant=tenant)
