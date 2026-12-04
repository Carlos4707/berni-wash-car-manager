"""
Modèles Lot 9 — synchronisation multiposte dans chaque base tenant.

Ces tables dérivent de ``TenantBase`` : chaque entreprise possède ses propres
opérations, checkpoints et états de poste, strictement isolés des autres
tenants. Le registre central reste la source de vérité pour ``Machine``.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from server.models.tenant_base import TenantBase


def _utcnow() -> datetime:
    return datetime.now(UTC)


class EtatOperationSync(StrEnum):
    """Cycle de vie d'une opération reçue par le serveur."""

    RECU = "RECU"
    APPLIQUE = "APPLIQUE"
    DOUBLON = "DOUBLON"
    CONFLIT = "CONFLIT"
    REJETE = "REJETE"
    EN_ATTENTE = "EN_ATTENTE"


class StatutDevice(StrEnum):
    """État affichable d'un poste dans le tenant."""

    EN_LIGNE = "EN_LIGNE"
    HORS_LIGNE = "HORS_LIGNE"
    CONFLIT = "CONFLIT"
    REVOQUE = "REVOQUE"


class SyncOperation(TenantBase):
    """Registre d'idempotence et résultat d'une opération poussée par un poste."""

    __tablename__ = "sync_operations"
    __table_args__ = (
        UniqueConstraint("cle_idempotence", name="uq_sync_operation_idempotence"),
        Index("ix_sync_operations_machine_etat", "machine_id", "etat"),
        Index("ix_sync_operations_horodatage", "horodatage_serveur"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    cle_idempotence: Mapped[str] = mapped_column(String(64), nullable=False)
    empreinte_request: Mapped[str] = mapped_column(Text, nullable=False)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    machine_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    employe_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=True,
    )
    type_operation: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    horodatage_client: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    horodatage_serveur: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    etat: Mapped[EtatOperationSync] = mapped_column(
        Enum(EtatOperationSync, name="etat_operation_sync"),
        nullable=False, default=EtatOperationSync.RECU,
    )
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    resultat: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    motif_conflit: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision_conflit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    date_decision: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    def __repr__(self) -> str:
        return f"<SyncOperation {self.type_operation} {self.etat.value}>"


class SyncCheckpoint(TenantBase):
    """Watermark serveur par poste ; n'avance qu'après application locale."""

    __tablename__ = "sync_checkpoints"
    __table_args__ = (
        UniqueConstraint("machine_id", name="uq_sync_checkpoint_machine"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    machine_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    dernier_horodatage_serveur: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    derniere_version_schema: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1,
    )
    date_checkpoint: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    nombre_operations_pull: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
    )

    def __repr__(self) -> str:
        return f"<SyncCheckpoint machine={self.machine_id}>"


class DeviceState(TenantBase):
    """État local d'un poste tel que vu par le serveur (D2.2 : 120 h)."""

    __tablename__ = "device_state"
    __table_args__ = (
        UniqueConstraint("machine_id", name="uq_device_state_machine"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    machine_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    employe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True,
    )
    derniere_sync: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    derniere_verification: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    statut: Mapped[StatutDevice] = mapped_column(
        Enum(StatutDevice, name="statut_device"),
        nullable=False, default=StatutDevice.EN_LIGNE,
    )
    operations_en_attente: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
    )
    version_client: Mapped[str | None] = mapped_column(String(32), nullable=True)
    date_expiration_autorisation: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    avertissement: Mapped[str | None] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:
        return f"<DeviceState {self.machine_id} {self.statut.value}>"
