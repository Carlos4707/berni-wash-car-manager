"""
Modèles du lot 7 — paiements d'abonnement et webhooks AvadaPay.

Ces tables vivent dans la base centrale (registre) : elles concernent
les comptes entreprise BERNIWEGI TECHNOLOGY, pas les bases tenant.

Aucune référence de paiement brute n'est stockée : seule une empreinte
SHA-256 est conservée (convention du lot 5).
"""

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from server.models.base import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class TypeAchat(StrEnum):
    ABONNEMENT = "abonnement"
    EXTENSION = "extension"


class StatutPaiement(StrEnum):
    EN_ATTENTE = "en_attente"
    CONFIRME = "confirme"
    ECHEC = "echec"
    REMBOURSE = "rembourse"


class TraitementWebhook(StrEnum):
    RECU = "recu"
    TRAITE = "traite"
    ECARTE = "ecarte"
    ERREUR = "erreur"


class PaiementAbonnement(Base):
    """Paiement d'un forfait principal ou d'une extension."""

    __tablename__ = "paiements_abonnement"
    __table_args__ = (
        UniqueConstraint("cle_idempotence", name="uq_paiement_abonnement_idempotence"),
        UniqueConstraint("evenement_id", name="uq_paiement_abonnement_evenement"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_paiement: Mapped[str] = mapped_column(
        String(50), nullable=False, unique=True, index=True,
    )
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entreprises.id"), nullable=False,
    )
    achat_type: Mapped[TypeAchat] = mapped_column(
        Enum(TypeAchat, name="type_achat"), nullable=False,
    )
    achat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False,
    )
    montant: Mapped[float] = mapped_column(nullable=False)
    devise: Mapped[str] = mapped_column(String(3), nullable=False)
    moyen: Mapped[str] = mapped_column(String(30), nullable=False)
    statut: Mapped[StatutPaiement] = mapped_column(
        Enum(StatutPaiement, name="statut_paiement_abonnement"),
        nullable=False,
        default=StatutPaiement.EN_ATTENTE,
    )
    reference_hash: Mapped[str | None] = mapped_column(String(64))
    evenement_id: Mapped[str | None] = mapped_column(String(128))
    cle_idempotence: Mapped[str] = mapped_column(String(64), nullable=False)
    empreinte_request: Mapped[str | None] = mapped_column(Text)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_confirmation: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    def __repr__(self) -> str:
        return f"<PaiementAbonnement {self.numero_paiement} [{self.statut.value}]>"


class EvenementWebhook(Base):
    """Événement AvadaPay reçu, idempotent par identifiant d'événement."""

    __tablename__ = "evenements_webhook"
    __table_args__ = (
        UniqueConstraint("evenement_id", name="uq_evenement_webhook_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    evenement_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    type_evenement: Mapped[str] = mapped_column(String(100), nullable=False)
    signature_verifiee: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    charge_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    statut_traitement: Mapped[TraitementWebhook] = mapped_column(
        Enum(TraitementWebhook, name="traitement_webhook"),
        nullable=False,
        default=TraitementWebhook.RECU,
    )
    detail: Mapped[str | None] = mapped_column(Text)
    date_reception: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_traitement: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    def __repr__(self) -> str:
        return f"<EvenementWebhook {self.evenement_id[:8]} [{self.statut_traitement.value}]>"


class ReconciliationAbonnement(Base):
    """Écart de réconciliation par devise (jamais de somme multi-devises)."""

    __tablename__ = "reconciliations_abonnement"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entreprises.id"), nullable=False,
    )
    periode_debut: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    periode_fin: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    devise: Mapped[str] = mapped_column(String(3), nullable=False)
    enregistre: Mapped[float] = mapped_column(nullable=False, default=0)
    prestataire: Mapped[float] = mapped_column(nullable=False, default=0)
    ecart: Mapped[float] = mapped_column(nullable=False, default=0)
    detail: Mapped[str | None] = mapped_column(Text)
    date_calcul: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<ReconciliationAbonnement {self.devise} écart={self.ecart}>"
