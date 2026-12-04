"""
Modèles Lot 8 — versions et approbations de mise à jour (CDC V3 §10).

La signature et la somme de contrôle sont stockées pour vérification,
mais le secret de signature ne l'est jamais : il vient de .env.
"""

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from server.models.base import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class DecisionMiseAJour(StrEnum):
    ACCEPTEE = "ACCEPTEE"
    REFUSEE = "REFUSEE"
    DIFFEREE = "DIFFEREE"


class VersionLogiciel(Base):
    """Version publiée, avec signature et somme de contrôle."""

    __tablename__ = "versions_logiciel"
    __table_args__ = (
        UniqueConstraint("version", name="uq_version_logiciel_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    version: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False)
    prerequis: Mapped[str | None] = mapped_column(Text)
    signature: Mapped[str] = mapped_column(String(128), nullable=False)
    somme_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    critique: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    urgence: Mapped[str | None] = mapped_column(Text)
    version_minimale: Mapped[str | None] = mapped_column(String(50))
    date_publication: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<VersionLogiciel {self.version} critique={self.critique}>"


class ApprobationMiseAJour(Base):
    """Décision de l'utilisateur : accepter, refuser ou différer."""

    __tablename__ = "approbations_mise_a_jour"
    __table_args__ = (
        UniqueConstraint("cle_idempotence", name="uq_approbation_maj_idempotence"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True,
    )
    decision: Mapped[DecisionMiseAJour] = mapped_column(
        Enum(DecisionMiseAJour, name="decision_mise_a_jour"), nullable=False,
    )
    cle_idempotence: Mapped[str] = mapped_column(String(64), nullable=False)
    date_decision: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<ApprobationMiseAJour {self.decision.value}>"
