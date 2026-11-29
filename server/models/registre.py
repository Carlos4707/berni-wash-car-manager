"""
Modèles du registre central — Base de données centrale.

Ces tables vivent dans la base centrale (berniwash_manager) et non
dans les bases tenant. Elles gèrent :
- les entreprises clientes de BERNIWEGI TECHNOLOGY
- les clés entreprise
- le registre des tenants (association entreprise ↔ base dédiée)
- les machines enregistrées
- les abonnements (forfait principal)
- les extensions (capacité supplémentaire)
- le journal des activations

CDC V3 références : §3, §4.1, §4.2, §5, §8
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.models.base import Base
from shared.enums import (
    ActionJournalActivation,
    EtatProvisionnement,
    Produit,
    ResultatAction,
    StatutAbonnement,
    StatutCle,
    StatutEntreprise,
    StatutMachine,
    TypeForfait,
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


# ══════════════════════════════════════════════════════════════════
#  ENTREPRISE — Compte commercial BERNIWEGI TECHNOLOGY
# ══════════════════════════════════════════════════════════════════

class Entreprise(Base):
    """
    Compte entreprise chez BERNIWEGI TECHNOLOGY.

    Le propriétaire principal est identifié par son e-mail et
    son téléphone vérifiés (CDC V3 §4.1). Ce n'est PAS un
    compte employé Berni-Wash.
    """
    __tablename__ = "entreprises"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    nom_commercial: Mapped[str] = mapped_column(String(255), nullable=False)
    raison_sociale: Mapped[str | None] = mapped_column(String(255))
    email_proprietaire: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True,
    )
    telephone_proprietaire: Mapped[str] = mapped_column(
        String(50), nullable=False,
    )
    statut: Mapped[StatutEntreprise] = mapped_column(
        Enum(StatutEntreprise, name="statut_entreprise"),
        nullable=False,
        default=StatutEntreprise.ACTIVE,
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_modification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow,
    )

    # Relations
    cles: Mapped[list["CleEntreprise"]] = relationship(
        back_populates="entreprise", cascade="all, delete-orphan",
    )
    tenants: Mapped[list["Tenant"]] = relationship(
        back_populates="entreprise", cascade="all, delete-orphan",
    )
    abonnements: Mapped[list["Abonnement"]] = relationship(
        back_populates="entreprise", cascade="all, delete-orphan",
    )
    extensions: Mapped[list["Extension"]] = relationship(
        back_populates="entreprise", cascade="all, delete-orphan",
    )
    machines: Mapped[list["Machine"]] = relationship(
        back_populates="entreprise", cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Entreprise {self.nom_commercial!r} [{self.statut.value}]>"


# ══════════════════════════════════════════════════════════════════
#  CLÉ ENTREPRISE
# ══════════════════════════════════════════════════════════════════

class CleEntreprise(Base):
    """
    Clé permettant l'enrôlement d'une installation (CDC V3 §3.2).

    La clé identifie l'entreprise et le produit. Elle ne constitue
    PAS une preuve permanente d'abonnement actif et ne remplace
    jamais le mot de passe employé.
    """
    __tablename__ = "cles_entreprise"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entreprises.id"), nullable=False,
    )
    cle: Mapped[str] = mapped_column(
        String(128), nullable=False, unique=True, index=True,
    )
    produit: Mapped[Produit] = mapped_column(
        Enum(Produit, name="produit"), nullable=False, default=Produit.BERNI_WASH,
    )
    statut: Mapped[StatutCle] = mapped_column(
        Enum(StatutCle, name="statut_cle"),
        nullable=False,
        default=StatutCle.ACTIVE,
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    # Relations
    entreprise: Mapped["Entreprise"] = relationship(back_populates="cles")

    def __repr__(self) -> str:
        # Ne jamais afficher la clé complète dans les logs (CDC V3 §2.3)
        masked = self.cle[:4] + "****" if self.cle else "????"
        return f"<CleEntreprise {masked} [{self.statut.value}]>"


# ══════════════════════════════════════════════════════════════════
#  TENANT — Registre entreprise ↔ base dédiée
# ══════════════════════════════════════════════════════════════════

class Tenant(Base):
    """
    Association entre une entreprise, un produit et sa base
    PostgreSQL dédiée (CDC V3 §8).

    Le nom de la base est technique et aléatoire (ex. tenant_8f31a92c),
    jamais le nom commercial. Les secrets de connexion ne sont
    jamais transmis au client.
    """
    __tablename__ = "tenants"
    __table_args__ = (
        UniqueConstraint("entreprise_id", "produit", name="uq_tenant_entreprise_produit"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entreprises.id"), nullable=False,
    )
    produit: Mapped[Produit] = mapped_column(
        Enum(Produit, name="produit", create_type=False), nullable=False,
    )
    nom_base: Mapped[str] = mapped_column(
        String(128), nullable=False, unique=True,
    )
    etat_provisionnement: Mapped[EtatProvisionnement] = mapped_column(
        Enum(EtatProvisionnement, name="etat_provisionnement"),
        nullable=False,
        default=EtatProvisionnement.EN_ATTENTE,
    )
    version_schema: Mapped[str | None] = mapped_column(String(50))
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_modification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow,
    )

    # Relations
    entreprise: Mapped["Entreprise"] = relationship(back_populates="tenants")
    machines: Mapped[list["Machine"]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Tenant {self.nom_base} [{self.etat_provisionnement.value}]>"


# ══════════════════════════════════════════════════════════════════
#  ABONNEMENT — Forfait principal
# ══════════════════════════════════════════════════════════════════

class Abonnement(Base):
    """
    Forfait principal d'une entreprise pour un produit (CDC V3 §5).

    Quotas initiaux : Basic 1, Standard 3, Pro 5, Enterprise contrat.
    Chaque forfait possède sa propre période, échéance et statut.
    """
    __tablename__ = "abonnements"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entreprises.id"), nullable=False,
    )
    produit: Mapped[Produit] = mapped_column(
        Enum(Produit, name="produit", create_type=False), nullable=False,
    )
    forfait: Mapped[TypeForfait] = mapped_column(
        Enum(TypeForfait, name="type_forfait"), nullable=False,
    )
    machines_autorisees: Mapped[int] = mapped_column(
        Integer, nullable=False,
    )
    date_debut: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    date_echeance: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    statut: Mapped[StatutAbonnement] = mapped_column(
        Enum(StatutAbonnement, name="statut_abonnement"),
        nullable=False,
        default=StatutAbonnement.ACTIF,
    )
    renouvellement_auto: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    # Relations
    entreprise: Mapped["Entreprise"] = relationship(back_populates="abonnements")

    def __repr__(self) -> str:
        return f"<Abonnement {self.forfait.value} [{self.statut.value}]>"


# ══════════════════════════════════════════════════════════════════
#  EXTENSION — Capacité supplémentaire
# ══════════════════════════════════════════════════════════════════

class Extension(Base):
    """
    Extension ajoutant de la capacité machine (CDC V3 §5.2).

    Une extension ajoute uniquement de la capacité, sauf décision
    commerciale contraire. Chaque extension possède sa propre
    échéance et son propre statut, indépendants du forfait principal.
    """
    __tablename__ = "extensions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entreprises.id"), nullable=False,
    )
    produit: Mapped[Produit] = mapped_column(
        Enum(Produit, name="produit", create_type=False), nullable=False,
    )
    machines_supplementaires: Mapped[int] = mapped_column(
        Integer, nullable=False,
    )
    date_debut: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    date_echeance: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    statut: Mapped[StatutAbonnement] = mapped_column(
        Enum(StatutAbonnement, name="statut_abonnement", create_type=False),
        nullable=False,
        default=StatutAbonnement.ACTIF,
    )
    renouvellement_auto: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    # Relations
    entreprise: Mapped["Entreprise"] = relationship(back_populates="extensions")

    def __repr__(self) -> str:
        return f"<Extension +{self.machines_supplementaires} [{self.statut.value}]>"


# ══════════════════════════════════════════════════════════════════
#  MACHINE — Poste enregistré
# ══════════════════════════════════════════════════════════════════

class Machine(Base):
    """
    Poste/installation enregistré pour une entreprise (CDC V3 §3.3).

    Chaque poste possède un identifiant d'installation et une
    empreinte matérielle robuste. Le système permet l'enregistrement,
    la révocation et le remplacement contrôlés.
    """
    __tablename__ = "machines"
    __table_args__ = (
        UniqueConstraint(
            "identifiant_installation", "entreprise_id",
            name="uq_machine_installation_entreprise",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entreprises.id"), nullable=False,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False,
    )
    identifiant_installation: Mapped[str] = mapped_column(
        String(255), nullable=False,
    )
    empreinte_materielle: Mapped[str] = mapped_column(
        String(255), nullable=False,
    )
    nom_poste: Mapped[str | None] = mapped_column(String(255))
    statut: Mapped[StatutMachine] = mapped_column(
        Enum(StatutMachine, name="statut_machine"),
        nullable=False,
        default=StatutMachine.ACTIVE,
    )
    date_activation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_derniere_verification: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )
    date_revocation: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    # Relations
    entreprise: Mapped["Entreprise"] = relationship(back_populates="machines")
    tenant: Mapped["Tenant"] = relationship(back_populates="machines")
    journal: Mapped[list["JournalActivation"]] = relationship(
        back_populates="machine", cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Machine {self.nom_poste or self.identifiant_installation[:8]} [{self.statut.value}]>"


# ══════════════════════════════════════════════════════════════════
#  JOURNAL D'ACTIVATION — Historique des activations
# ══════════════════════════════════════════════════════════════════

class JournalActivation(Base):
    """
    Historique des actions sur les machines (CDC V3 §3.3).

    Chaque activation, vérification, révocation ou remplacement
    est journalisé avec le résultat et les détails.
    """
    __tablename__ = "journal_activations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    machine_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("machines.id"),
    )
    entreprise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entreprises.id"), nullable=False,
    )
    action: Mapped[ActionJournalActivation] = mapped_column(
        Enum(ActionJournalActivation, name="action_journal_activation"),
        nullable=False,
    )
    resultat: Mapped[ResultatAction] = mapped_column(
        Enum(ResultatAction, name="resultat_action"),
        nullable=False,
    )
    details: Mapped[str | None] = mapped_column(Text)
    identifiant_installation: Mapped[str | None] = mapped_column(String(255))
    empreinte_materielle: Mapped[str | None] = mapped_column(String(255))
    date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    # Relations
    machine: Mapped["Machine | None"] = relationship(back_populates="journal")

    def __repr__(self) -> str:
        return f"<JournalActivation {self.action.value} [{self.resultat.value}]>"
