"""
Modèles Lot 5 — Facturation, caisse et finances (CDC V3 §7.5, §7.6).

Ces tables dérivent de la même ``TenantBase`` que les lots précédents :
elles sont créées automatiquement dans chaque base entreprise par
``appliquer_schema_tenant`` et ``scripts/migrer_tenants.py``.

EXCLUSION EXPLICITE (CDC V3 §7.4) : aucun modèle de commission n'est
défini ici. La base de calcul (HT/TTC, avant/après remise, prestation
effectuée ou paiement encaissé) n'est pas encore validée ; le calcul
financier des commissions ne doit pas être codé.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.models.tenant_base import TenantBase


def _utcnow() -> datetime:
    from datetime import UTC
    return datetime.now(UTC)


# ── Enums métier ───────────────────────────────────────────────────


class EtatFacture(str, enum.Enum):
    """États d'une facture (CDC V3 §7.5)."""

    BROUILLON = "BROUILLON"
    VALIDEE = "VALIDEE"
    PARTIELLEMENT_PAYEE = "PARTIELLEMENT_PAYEE"
    PAYEE = "PAYEE"
    ANNULEE = "ANNULEE"
    REMBOURSEE = "REMBOURSEE"


class MoyenPaiement(str, enum.Enum):
    """Moyens de paiement configurables (CDC V3 §7.5)."""

    ESPECES = "ESPECES"
    MOBILE_MONEY = "MOBILE_MONEY"
    CARTE = "CARTE"
    VIREMENT = "VIREMENT"


class StatutSessionCaisse(str, enum.Enum):
    """État d'une session de caisse (CDC V3 §7.6)."""

    OUVERTE = "OUVERTE"
    FERMEE = "FERMEE"


class NatureMouvement(str, enum.Enum):
    """Nature d'un mouvement de caisse."""

    ENCAISSEMENT = "ENCAISSEMENT"
    DEPENSE = "DEPENSE"
    REMBOURSEMENT = "REMBOURSEMENT"
    FONDS_INITIAL = "FONDS_INITIAL"


TRANSITIONS_FACTURE: dict[EtatFacture, frozenset[EtatFacture]] = {
    EtatFacture.BROUILLON: frozenset({
        EtatFacture.VALIDEE, EtatFacture.ANNULEE,
    }),
    EtatFacture.VALIDEE: frozenset({
        EtatFacture.PARTIELLEMENT_PAYEE, EtatFacture.PAYEE,
        EtatFacture.ANNULEE,
    }),
    EtatFacture.PARTIELLEMENT_PAYEE: frozenset({
        EtatFacture.PAYEE, EtatFacture.REMBOURSEE,
    }),
    EtatFacture.PAYEE: frozenset({EtatFacture.REMBOURSEE}),
    EtatFacture.ANNULEE: frozenset(),
    EtatFacture.REMBOURSEE: frozenset(),
}


# ── Facturation ────────────────────────────────────────────────────


class Facture(TenantBase):
    """Facture / ticket — un lavage réalisé n'est pas une recette encaissée."""

    __tablename__ = "factures"
    __table_args__ = (
        Index("ix_factures_statut_date", "statut", "date_creation"),
        Index("ix_factures_client", "client_id"),
        CheckConstraint(
            "total >= 0 AND montant_paye >= 0 AND solde >= 0",
            name="ck_facture_montants",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_facture: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    ordre_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ordres.id"),
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clients.id"), nullable=False,
    )
    statut: Mapped[EtatFacture] = mapped_column(
        Enum(EtatFacture, name="etat_facture"), nullable=False,
        default=EtatFacture.BROUILLON,
    )
    sous_total: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    montant_taxe: Mapped[float] = mapped_column(
        Numeric(14, 2), nullable=False, default=0,
    )
    total: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    montant_paye: Mapped[float] = mapped_column(
        Numeric(14, 2), nullable=False, default=0,
    )
    montant_avoirs: Mapped[float] = mapped_column(
        Numeric(14, 2), nullable=False, default=0,
    )
    solde: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    solde_credit_client: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
    )
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")
    taux_taxe: Mapped[float] = mapped_column(
        Numeric(5, 2), nullable=False, default=0,
    )
    date_echeance: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motif_annulation: Mapped[str | None] = mapped_column(Text)
    employe_creation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    cle_idempotence: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    empreinte_request: Mapped[str | None] = mapped_column(Text)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_validation: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    lignes: Mapped[list["LigneFacture"]] = relationship(
        back_populates="facture", cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Facture {self.numero_facture} [{self.statut.value}]>"


class LigneFacture(TenantBase):
    """Ligne figée — copie du libellé, prix et taxes au moment de la facture."""

    __tablename__ = "lignes_facture"
    __table_args__ = (
        Index("ix_lignes_facture_facture", "facture_id"),
        CheckConstraint("quantite > 0", name="ck_ligne_facture_quantite"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    facture_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("factures.id"), nullable=False,
    )
    ordre_ligne_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lignes_ordre.id"),
    )
    prestation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prestations.id"),
    )
    libelle: Mapped[str] = mapped_column(String(255), nullable=False)
    prix_unitaire: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    quantite: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    taux_taxe: Mapped[float] = mapped_column(
        Numeric(5, 2), nullable=False, default=0,
    )
    montant_ligne: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")

    facture: Mapped["Facture"] = relationship(back_populates="lignes")


class HistoriqueFacture(TenantBase):
    """Traçabilité des transitions de statut d'une facture."""

    __tablename__ = "historique_factures"
    __table_args__ = (
        Index("ix_hist_facture", "facture_id", "date_heure"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    facture_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("factures.id"), nullable=False,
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


class Paiement(TenantBase):
    """Paiement complet, partiel ou acompte sur une facture."""

    __tablename__ = "paiements"
    __table_args__ = (
        Index("ix_paiements_facture", "facture_id"),
        CheckConstraint("montant > 0", name="ck_paiement_montant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_paiement: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    facture_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("factures.id"), nullable=False,
    )
    montant: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")
    moyen: Mapped[MoyenPaiement] = mapped_column(
        Enum(MoyenPaiement, name="moyen_paiement"), nullable=False,
    )
    reference_externe: Mapped[str | None] = mapped_column(String(64))
    cle_idempotence: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    empreinte_request: Mapped[str | None] = mapped_column(Text)
    employe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    session_caisse_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions_caisse.id"),
    )
    est_acompte: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    annule: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    date_paiement: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )


class Recu(TenantBase):
    """Reçu figé généré pour un paiement."""

    __tablename__ = "recus"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_recu: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    paiement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("paiements.id"),
        nullable=False, unique=True,
    )
    contenu_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    date_edition: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )


class Avoir(TenantBase):
    """Avoir / note de crédit — seul moyen de corriger une facture validée."""

    __tablename__ = "avoirs"
    __table_args__ = (
        Index("ix_avoirs_facture", "facture_id"),
        CheckConstraint("montant > 0", name="ck_avoir_montant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_avoir: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    facture_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("factures.id"), nullable=False,
    )
    montant: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")
    motif: Mapped[str] = mapped_column(Text, nullable=False)
    cle_idempotence: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    empreinte_request: Mapped[str | None] = mapped_column(Text)
    employe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )


class Remboursement(TenantBase):
    """Remboursement d'un paiement — ne peut pas dépasser le paiement."""

    __tablename__ = "remboursements"
    __table_args__ = (
        CheckConstraint("montant > 0", name="ck_remboursement_montant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_remboursement: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    paiement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("paiements.id"), nullable=False,
    )
    montant: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")
    motif: Mapped[str] = mapped_column(Text, nullable=False)
    cle_idempotence: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    empreinte_request: Mapped[str | None] = mapped_column(Text)
    employe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )


# ── Caisse ─────────────────────────────────────────────────────────


class SessionCaisse(TenantBase):
    """Session de caisse — une seule session OUVERTE par employé."""

    __tablename__ = "sessions_caisse"
    __table_args__ = (
        Index("ix_session_employe_statut", "employe_id", "statut"),
        Index(
            "ix_session_unique_ouverte", "employe_id",
            unique=True, postgresql_where="statut = 'OUVERTE'",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_session: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    employe_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"), nullable=False,
    )
    statut: Mapped[StatutSessionCaisse] = mapped_column(
        Enum(StatutSessionCaisse, name="statut_session_caisse"),
        nullable=False, default=StatutSessionCaisse.OUVERTE,
    )
    fonds_initial: Mapped[float] = mapped_column(
        Numeric(14, 2), nullable=False,
    )
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")
    date_ouverture: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_fermeture: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    solde_theorique: Mapped[float | None] = mapped_column(Numeric(14, 2))
    solde_reel: Mapped[float | None] = mapped_column(Numeric(14, 2))
    ecart: Mapped[float | None] = mapped_column(Numeric(14, 2))
    motif_ecart: Mapped[str | None] = mapped_column(Text)
    cle_idempotence: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    empreinte_request: Mapped[str | None] = mapped_column(Text)


class MouvementCaisse(TenantBase):
    """Mouvement de caisse (encaissement, dépense, remboursement, fonds)."""

    __tablename__ = "mouvements_caisse"
    __table_args__ = (
        Index("ix_mvt_session", "session_id", "date_heure"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions_caisse.id"), nullable=False,
    )
    nature: Mapped[NatureMouvement] = mapped_column(
        Enum(NatureMouvement, name="nature_mouvement"), nullable=False,
    )
    montant: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")
    paiement_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("paiements.id"),
    )
    depense_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("depenses.id"),
    )
    remboursement_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("remboursements.id"),
    )
    libelle: Mapped[str] = mapped_column(String(255), nullable=False)
    cle_idempotence: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    empreinte_request: Mapped[str | None] = mapped_column(Text)
    date_heure: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )


class Depense(TenantBase):
    """Dépense de caisse avec justificatif obligatoire."""

    __tablename__ = "depenses"
    __table_args__ = (
        CheckConstraint("justificatif_ref <> ''", name="ck_depense_justificatif"),
        CheckConstraint("montant > 0", name="ck_depense_montant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_depense: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions_caisse.id"), nullable=False,
    )
    montant: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")
    categorie: Mapped[str] = mapped_column(String(64), nullable=False)
    libelle: Mapped[str] = mapped_column(String(255), nullable=False)
    justificatif_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    justificatif_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="FACTURE",
    )
    cle_idempotence: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    empreinte_request: Mapped[str | None] = mapped_column(Text)
    employe_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"),
    )
    date_depense: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
