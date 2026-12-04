"""
Modèle Lot 7 — règles de partage des commissions par rôle/tâche.

Décision gelée : DECISION_LOT7.md §3. Les parts sont configurables par
entreprise, dans la base tenant, et ne modifient jamais la commission
figée du lot 6.
"""

import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, Enum, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from server.models.tenant_base import TenantBase


def _utcnow() -> datetime:
    return datetime.now(UTC)


class StatutPartage(str, enum.Enum):
    ACTIF = "ACTIF"
    INACTIF = "INACTIF"


class PartCommission(TenantBase):
    """Part attribuée à un rôle/tâche dans le partage d'une commission."""

    __tablename__ = "parts_commission"
    __table_args__ = (
        CheckConstraint("pourcentage >= 0 AND pourcentage <= 100", name="ck_part_pourcentage"),
        UniqueConstraint("commission_id", "role", name="uq_part_commission_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    commission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True,
    )
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    employe_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    pourcentage: Mapped[float] = mapped_column(nullable=False)
    montant: Mapped[float] = mapped_column(nullable=False)
    devise: Mapped[str] = mapped_column(String(3), nullable=False)
    cle_idempotence: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<PartCommission {self.role} {self.pourcentage}%>"


class ReglePartageCommission(TenantBase):
    """Règle de partage configurée par rôle/tâche pour l'entreprise."""

    __tablename__ = "regles_partage_commission"
    __table_args__ = (
        CheckConstraint("pourcentage >= 0 AND pourcentage <= 100", name="ck_regle_partage_pourcentage"),
        UniqueConstraint("role", name="uq_regle_partage_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    pourcentage: Mapped[float] = mapped_column(nullable=False)
    statut: Mapped[StatutPartage] = mapped_column(
        Enum(StatutPartage, name="statut_partage"),
        nullable=False,
        default=StatutPartage.ACTIF,
    )
    cle_idempotence: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<ReglePartageCommission {self.role} {self.pourcentage}%>"
