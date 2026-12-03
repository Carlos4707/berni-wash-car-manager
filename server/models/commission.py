"""
Modèles Lot 6 — Commissions des laveurs (CDC V3 §7.4, §7.6).

Décisions gelées par l'éditeur (2026-12-03) :
- base = TTC / après remise / prestation effectuée (ordre REMIS) ;
- la base « après remise » est ``LigneFacture.montant_ligne`` (déjà TTC,
  remise fondue dans le prix figé du lot 5) ;
- commission pleine par laveur affecté à l'ordre ;
- calcul déclenché par endpoint explicite, jamais à la remise de l'ordre.

Ces tables dérivent de la même ``TenantBase`` que les lots précédents.
EXCLUSION : aucune modification directe d'une commission calculée.
Les corrections passent par ``AjustementCommission`` + historique.
"""

import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.models.finance import MoyenPaiement
from server.models.tenant_base import TenantBase


def _utcnow() -> datetime:
    return datetime.now(UTC)


class EtatCommission(str, enum.Enum):
    """Cycle de vie d'une commission (CDC V3 §7.4)."""

    CALCULEE = "CALCULEE"
    A_APPROUVER = "A_APPROUVER"
    APPROUVEE = "APPROUVEE"
    PAYEE = "PAYEE"
    ANNULEE = "ANNULEE"
    AJUSTEE = "AJUSTEE"


class PorteeRegle(str, enum.Enum):
    """Portée d'une règle de taux."""

    GENERALE = "GENERALE"
    INDIVIDUELLE = "INDIVIDUELLE"
    SERVICE_LAVEUR = "SERVICE_LAVEUR"


class TypeAjustement(str, enum.Enum):
    """Origine d'un ajustement de commission."""

    ANNULATION_ORDRE = "ANNULATION_ORDRE"
    AVOIR = "AVOIR"
    REMBOURSEMENT = "REMBOURSEMENT"
    CORRECTION = "CORRECTION"


TRANSITIONS_COMMISSION: dict[EtatCommission, frozenset[EtatCommission]] = {
    EtatCommission.CALCULEE: frozenset({
        EtatCommission.A_APPROUVER, EtatCommission.ANNULEE,
    }),
    EtatCommission.A_APPROUVER: frozenset({
        EtatCommission.APPROUVEE, EtatCommission.ANNULEE,
    }),
    EtatCommission.APPROUVEE: frozenset({
        EtatCommission.PAYEE, EtatCommission.AJUSTEE,
    }),
    EtatCommission.PAYEE: frozenset({EtatCommission.AJUSTEE}),
    EtatCommission.ANNULEE: frozenset(),
    EtatCommission.AJUSTEE: frozenset({
        EtatCommission.APPROUVEE, EtatCommission.ANNULEE,
    }),
}


class RegleCommission(TenantBase):
    """Règle de taux — générale, individuelle ou service+laveur."""

    __tablename__ = "regles_commission"
    __table_args__ = (
        Index(
            "ix_regles_commission_selection",
            "portee", "prestation_id", "employe_id", "active",
        ),
        Index(
            "ix_regles_commission_active",
            "portee", "prestation_id", "employe_id",
            unique=True, postgresql_where="active = true",
        ),
        CheckConstraint("taux >= 0 AND taux <= 100", name="ck_regle_commission_taux"),
        CheckConstraint(
            "(portee = 'SERVICE_LAVEUR') = (prestation_id IS NOT NULL)",
            name="ck_regle_portee_prestation",
        ),
        CheckConstraint(
            "portee <> 'INDIVIDUELLE' OR employe_id IS NOT NULL",
            name="ck_regle_portee_employe",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    portee: Mapped[PorteeRegle] = mapped_column(
        Enum(PorteeRegle, name="portee_regle_comm"), nullable=False,
    )
    prestation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prestations.id"),
    )
    employe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    taux: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    libelle: Mapped[str | None] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    cle_idempotence: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    empreinte_request: Mapped[str | None] = mapped_column(Text)


class Commission(TenantBase):
    """Commission calculée et FIGÉE — aucune modification directe."""

    __tablename__ = "commissions"
    __table_args__ = (
        UniqueConstraint(
            "ordre_id", "ligne_facture_id", "employe_id",
            name="uq_commission_ligne_laveur",
        ),
        Index("ix_commission_employe_etat", "employe_id", "etat"),
        Index("ix_commission_ordre", "ordre_id"),
        Index("ix_commission_devise_etat", "devise", "etat"),
        CheckConstraint(
            "base_calcul >= 0 AND montant >= 0 AND taux_applique >= 0",
            name="ck_commission_montants",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_commission: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    ordre_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ordres.id"), nullable=False,
    )
    facture_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("factures.id"),
    )
    ligne_facture_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lignes_facture.id"),
    )
    employe_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"), nullable=False,
    )
    regle_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("regles_commission.id"),
    )
    portee_regle: Mapped[PorteeRegle | None] = mapped_column(
        Enum(PorteeRegle, name="portee_regle_comm"),
    )
    taux_applique: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    base_calcul: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    montant: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")
    etat: Mapped[EtatCommission] = mapped_column(
        Enum(EtatCommission, name="etat_commission"), nullable=False,
        default=EtatCommission.CALCULEE,
    )
    motif: Mapped[str | None] = mapped_column(Text)
    employe_calcul_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    employe_approbation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    employe_paiement_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    date_calcul: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_approbation: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    date_paiement: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Une même clé de calcul peut couvrir plusieurs lignes : pas d'unicité
    # sur la colonne, l'unicité métier est portée par
    # uq_commission_ligne_laveur. L'idempotence est vérifiée via
    # (cle_idempotence, empreinte_request) comme dans le lot 5.
    cle_idempotence: Mapped[str] = mapped_column(String(64), nullable=False)
    empreinte_request: Mapped[str | None] = mapped_column(Text)

    historique: Mapped[list["HistoriqueCommission"]] = relationship(
        back_populates="commission", lazy="selectin",
    )
    ajustements: Mapped[list["AjustementCommission"]] = relationship(
        back_populates="commission", lazy="selectin",
    )
    paiements: Mapped[list["PaiementCommission"]] = relationship(
        back_populates="commission", lazy="selectin",
    )


class HistoriqueCommission(TenantBase):
    """Traçabilité des transitions d'état d'une commission."""

    __tablename__ = "historique_commissions"
    __table_args__ = (
        Index("ix_hist_commission", "commission_id", "date_heure"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    commission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("commissions.id"), nullable=False,
    )
    etat_avant: Mapped[str | None] = mapped_column(String(32))
    etat_apres: Mapped[str] = mapped_column(String(32), nullable=False)
    employe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    motif: Mapped[str | None] = mapped_column(Text)
    date_heure: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    commission: Mapped["Commission"] = relationship(back_populates="historique")


class AjustementCommission(TenantBase):
    """Ajustement tracé — ne mute jamais ``Commission.montant``."""

    __tablename__ = "ajustements_commission"
    __table_args__ = (
        Index("ix_ajustements_commission", "commission_id", "date_creation"),
        CheckConstraint("motif <> ''", name="ck_ajustement_motif"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_ajustement: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    commission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("commissions.id"), nullable=False,
    )
    type_ajustement: Mapped[TypeAjustement] = mapped_column(
        Enum(TypeAjustement, name="type_ajustement_comm"), nullable=False,
    )
    montant_avant: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    montant_apres: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    delta: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    devise: Mapped[str] = mapped_column(String(8), nullable=False)
    motif: Mapped[str] = mapped_column(Text, nullable=False)
    avoir_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("avoirs.id"),
    )
    remboursement_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("remboursements.id"),
    )
    ordre_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ordres.id"),
    )
    employe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    cle_idempotence: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    empreinte_request: Mapped[str | None] = mapped_column(Text)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    commission: Mapped["Commission"] = relationship(back_populates="ajustements")


class PaiementCommission(TenantBase):
    """Paiement d'une commission au laveur."""

    __tablename__ = "paiements_commission"
    __table_args__ = (
        Index("ix_paiements_commission_commission", "commission_id"),
        CheckConstraint("montant > 0", name="ck_paiement_commission_montant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_paiement_commission: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    commission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("commissions.id"), nullable=False,
    )
    montant: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    devise: Mapped[str] = mapped_column(String(8), nullable=False)
    moyen: Mapped[MoyenPaiement] = mapped_column(
        Enum(MoyenPaiement, name="moyen_paiement"), nullable=False,
    )
    employe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    cle_idempotence: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    empreinte_request: Mapped[str | None] = mapped_column(Text)
    date_paiement: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    commission: Mapped["Commission"] = relationship(back_populates="paiements")
