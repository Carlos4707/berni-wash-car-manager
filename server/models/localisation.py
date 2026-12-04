"""
Modèles Lot 8 — préférences de langue et devise par entreprise.

Ces tables dérivent de ``TenantBase`` : chaque entreprise a ses propres
préférences, strictement isolées des autres tenants.
"""

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from server.models.tenant_base import TenantBase


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Langue(StrEnum):
    FR = "fr"
    EN = "en"
    SW = "sw"
    RN = "rn"


class PreferenceLangue(TenantBase):
    """Langues choisies par un employé, indépendamment des autres."""

    __tablename__ = "preferences_langue"
    __table_args__ = (
        UniqueConstraint("employe_id", name="uq_preference_langue_employe"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    employe_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True,
    )
    langue_interface: Mapped[Langue] = mapped_column(
        Enum(Langue, name="langue_interface"), nullable=False, default=Langue.FR,
    )
    langue_notifications: Mapped[Langue] = mapped_column(
        Enum(Langue, name="langue_notifications"), nullable=False, default=Langue.FR,
    )
    langue_documents: Mapped[Langue] = mapped_column(
        Enum(Langue, name="langue_documents"), nullable=False, default=Langue.FR,
    )
    date_modification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<PreferenceLangue {self.langue_interface.value}>"


class DeviseEntreprise(TenantBase):
    """Devise principale d'une entreprise (BIF par défaut, CDC §7.6)."""

    __tablename__ = "devises_entreprise"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    devise: Mapped[str] = mapped_column(String(3), nullable=False, default="BIF")
    date_modification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<DeviseEntreprise {self.devise}>"
