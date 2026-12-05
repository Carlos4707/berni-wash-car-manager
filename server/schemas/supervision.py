"""
Schémas de supervision (Lot 10) — liste blanche, aucun secret.
"""

from uuid import UUID

from pydantic import BaseModel, Field


class TenantSupervision(BaseModel):
    """Vue superviseur d'un tenant : nom technique tronqué, sans secret."""

    id: UUID
    base_technique: str = Field(max_length=16)  # tronquée, jamais complète
    etat_provisionnement: str
    version_schema: str | None = None
    date_modification: str


class PoolSupervision(BaseModel):
    """Compteurs de pool, sans DSN ni identifiant."""

    pool_size: int
    max_overflow: int


class PoolsSupervision(BaseModel):
    """Vue des pools central et tenant (compteurs uniquement)."""

    central: PoolSupervision
    tenant: PoolSupervision
