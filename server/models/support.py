"""
Modèles d'assistance — base centrale du registre (Lot 10, D3.2).

Ces tables vivent dans la base centrale aux côtés de ``Machine`` et
``JournalActivation`` : un agent support intervient sur plusieurs
entreprises. Aucune table support n'est ajoutée aux bases tenant.

CDC V3 références : §12 (assistance centralisée), §13 (audit des agents).
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from server.models.base import Base
from shared.enums import CanalSupport, EtatTicket, RoleSupport


def _utcnow() -> datetime:
    return datetime.now(UTC)


class TicketSupport(Base):
    """Demande d'assistance centralisée (CDC V3 §12)."""

    __tablename__ = "tickets_support"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entreprises.id"), nullable=False, index=True,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False,
    )
    machine_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("machines.id"),
    )
    canal: Mapped[CanalSupport] = mapped_column(
        Enum(CanalSupport, name="canal_support"), nullable=False,
    )
    etat: Mapped[EtatTicket] = mapped_column(
        Enum(EtatTicket, name="etat_ticket"),
        nullable=False, default=EtatTicket.NOUVELLE,
    )
    objet: Mapped[str] = mapped_column(String(255), nullable=False)
    resume: Mapped[str] = mapped_column(Text, nullable=False)
    resume_appel: Mapped[str | None] = mapped_column(Text)
    assigne_a: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    correlation_id: Mapped[str | None] = mapped_column(String(64))
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_modification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<TicketSupport {self.canal.value} [{self.etat.value}]>"


class JournalActionSupport(Base):
    """Journal insert-only des actions des agents/admin (CDC V3 §13).

    Aucune ligne n'est modifiée ni supprimée : les employés ne peuvent pas
    effacer leurs traces, y compris les administrateurs et agents support.
    """

    __tablename__ = "journal_actions_support"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tickets_support.id"), nullable=False, index=True,
    )
    acteur_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    role_support: Mapped[RoleSupport] = mapped_column(
        Enum(RoleSupport, name="role_support"), nullable=False,
    )
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    detail_expurge: Mapped[str | None] = mapped_column(Text)
    date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    correlation_id: Mapped[str | None] = mapped_column(String(64))

    def __repr__(self) -> str:
        return f"<JournalActionSupport {self.action} par {self.acteur_id}>"
