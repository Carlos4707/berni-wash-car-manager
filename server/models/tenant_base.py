"""
Modèles tenant de base — Schéma minimal initial (Lot 1).

Ces tables sont créées dans CHAQUE base tenant lors du provisioning.
Les tables métier complètes (employés, clients, véhicules, etc.)
seront ajoutées progressivement aux Lots 2-6.

Ce module utilise sa propre Base déclarative pour isoler
les métadonnées tenant des métadonnées du registre central.
"""

import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utcnow() -> datetime:
    return datetime.now(UTC)


class TenantBase(DeclarativeBase):
    """Base déclarative pour les modèles tenant (séparée du registre)."""


class ParametresEntreprise(TenantBase):
    """
    Paramètres configurables de l'entreprise dans sa base tenant.

    Ces paramètres sont propres à Berni-Wash et distincts du
    profil central partagé entre produits BERNIWEGI (CDC V3 §6).
    """
    __tablename__ = "parametres_entreprise"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    cle: Mapped[str] = mapped_column(
        String(128), nullable=False, unique=True,
    )
    valeur: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    date_modification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<Parametre {self.cle}={self.valeur!r}>"


class InfoTenantVersion(TenantBase):
    """
    Table technique pour tracer la version du schéma tenant.
    Utilisée par les migrations et le diagnostic.
    """
    __tablename__ = "_schema_version"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    date_application: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<SchemaVersion {self.version}>"


class Role(TenantBase):
    """Rôle métier (Administrateur, Gérant, Caissier, Laveur, etc.)."""
    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    nom: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)

    def __repr__(self) -> str:
        return f"<Role {self.nom}>"


class Permission(TenantBase):
    """Permission granulaire vérifiée par le serveur."""
    __tablename__ = "permissions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)

    def __repr__(self) -> str:
        return f"<Permission {self.code}>"


class RolePermission(TenantBase):
    """Association rôles <-> permissions."""
    __tablename__ = "role_permissions"

    role_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
    )
    permission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
    )


class Employe(TenantBase):
    """
    Employé Berni-Wash (CDC V3 §4.3).
    Distingue homonymes via un code employé unique, nom, post-nom,
    coordonnées et mot de passe haché (Argon2id).
    """
    __tablename__ = "employes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    code_employe: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True,
    )
    nom: Mapped[str] = mapped_column(String(64), nullable=False)
    postnom: Mapped[str] = mapped_column(String(64), nullable=False)
    email: Mapped[str | None] = mapped_column(String(128))
    telephone: Mapped[str | None] = mapped_column(String(32))
    adresse: Mapped[str | None] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    actif: Mapped[bool] = mapped_column(default=True, nullable=False)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_modification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<Employe {self.code_employe} - {self.nom} {self.postnom}>"


class JournalAudit(TenantBase):
    """Journal d'audit anti-fraude (CDC V3 §13)."""
    __tablename__ = "journal_audit"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    employe_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    identifiant_installation: Mapped[str | None] = mapped_column(String(128))
    date_heure: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    objet: Mapped[str] = mapped_column(String(128), nullable=False)
    valeur_avant: Mapped[str | None] = mapped_column(Text)
    valeur_apres: Mapped[str | None] = mapped_column(Text)
    motif: Mapped[str | None] = mapped_column(Text)
    resultat: Mapped[str] = mapped_column(String(32), nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(64))

    def __repr__(self) -> str:
        return f"<Audit {self.action} sur {self.objet} par {self.employe_id}>"


# ══════════════════════════════════════════════════════════════════
#  LOT 3 — Clients, véhicules, catégories, prestations, tarifs
#  Référence : CDC V3 §7.1 et §7.2
# ══════════════════════════════════════════════════════════════════


class TypeClient(str, enum.Enum):
    """Type de client (CDC V3 §7.1)."""

    PARTICULIER = "particulier"
    PROFESSIONNEL = "professionnel"
    OCCASIONNEL = "occasionnel"


class CategorieVehicule(TenantBase):
    """Catégorie de véhicule utilisée pour les tarifs (CDC V3 §7.2)."""

    __tablename__ = "categories_vehicules"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    nom: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)

    def __repr__(self) -> str:
        return f"<CategorieVehicule {self.nom}>"


class Client(TenantBase):
    """Client de l'entreprise — particulier, professionnel ou occasionnel."""

    __tablename__ = "clients"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    type_client: Mapped[TypeClient] = mapped_column(
        Enum(TypeClient, name="type_client"), nullable=False,
        default=TypeClient.PARTICULIER,
    )
    nom: Mapped[str] = mapped_column(String(128), nullable=False)
    postnom: Mapped[str | None] = mapped_column(String(128))
    raison_sociale: Mapped[str | None] = mapped_column(String(255))
    telephone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(128))
    adresse: Mapped[str | None] = mapped_column(Text)
    actif: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<Client {self.nom} [{self.type_client.value}]>"


class Vehicule(TenantBase):
    """Véhicule d'un client (plusieurs véhicules par propriétaire)."""

    __tablename__ = "vehicules"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clients.id"), nullable=False,
    )
    plaque: Mapped[str] = mapped_column(String(32), nullable=False)
    marque: Mapped[str | None] = mapped_column(String(64))
    modele: Mapped[str | None] = mapped_column(String(64))
    categorie_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("categories_vehicules.id"),
    )
    couleur: Mapped[str | None] = mapped_column(String(64))
    observations: Mapped[str | None] = mapped_column(Text)
    actif: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

    def __repr__(self) -> str:
        return f"<Vehicule {self.plaque}>"


class HistoriqueProprietaire(TenantBase):
    """Historique des changements de propriétaire d'un véhicule."""

    __tablename__ = "historique_proprietaires"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    vehicule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("vehicules.id"), nullable=False,
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clients.id"), nullable=False,
    )
    date_debut: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Prestation(TenantBase):
    """Service de lavage proposé par l'entreprise (CDC V3 §7.2)."""

    __tablename__ = "prestations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    nom: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    duree_minutes: Mapped[int | None] = mapped_column(Integer)
    actif: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def __repr__(self) -> str:
        return f"<Prestation {self.nom}>"


class Tarif(TenantBase):
    """
    Tarif d'une prestation pour une catégorie de véhicule.

    CDC V3 §7.2 : les prix utilisés dans une vente sont figés dans
    l'historique (le Lot 4/5 figera le prix dans l'ordre de lavage).
    """

    __tablename__ = "tarifs"
    __table_args__ = (
        UniqueConstraint(
            "prestation_id", "categorie_id", name="uq_tarif_prestation_categorie",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    prestation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prestations.id"), nullable=False,
    )
    categorie_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("categories_vehicules.id"), nullable=False,
    )
    prix: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")
    actif: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    date_modification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow,
    )


# ══════════════════════════════════════════════════════════════════
#  LOT 4 — Ordres de lavage (CDC V3 §7.3)
#  NOTE : le calcul des commissions (§7.4) est volontairement exclu,
#  la base de calcul n'ayant pas encore été validée.
# ══════════════════════════════════════════════════════════════════


class EtatOrdre(str, enum.Enum):
    """Les sept états d'un ordre de lavage (CDC V3 §7.3)."""

    ARRIVE = "ARRIVE"
    EN_ATTENTE = "EN_ATTENTE"
    EN_COURS = "EN_COURS"
    CONTROLE_QUALITE = "CONTROLE_QUALITE"
    PRET_A_RECUPERER = "PRET_A_RECUPERER"
    REMIS = "REMIS"
    ANNULE = "ANNULE"


TRANSITIONS_ORDRE: dict[EtatOrdre, frozenset[EtatOrdre]] = {
    EtatOrdre.ARRIVE: frozenset({EtatOrdre.EN_ATTENTE, EtatOrdre.ANNULE}),
    EtatOrdre.EN_ATTENTE: frozenset({EtatOrdre.EN_COURS, EtatOrdre.ANNULE}),
    EtatOrdre.EN_COURS: frozenset({
        EtatOrdre.CONTROLE_QUALITE, EtatOrdre.ANNULE,
    }),
    EtatOrdre.CONTROLE_QUALITE: frozenset({
        EtatOrdre.PRET_A_RECUPERER, EtatOrdre.EN_COURS, EtatOrdre.ANNULE,
    }),
    EtatOrdre.PRET_A_RECUPERER: frozenset({
        EtatOrdre.REMIS, EtatOrdre.ANNULE,
    }),
    EtatOrdre.REMIS: frozenset(),
    EtatOrdre.ANNULE: frozenset(),
}


class Ordre(TenantBase):
    """Ordre de lavage : client, véhicule, services, prix figé, état."""

    __tablename__ = "ordres"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    numero_ordre: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clients.id"), nullable=False,
    )
    vehicule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("vehicules.id"), nullable=False,
    )
    etat: Mapped[EtatOrdre] = mapped_column(
        Enum(EtatOrdre, name="etat_ordre"), nullable=False,
        default=EtatOrdre.ARRIVE,
    )
    total: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    devise: Mapped[str] = mapped_column(String(8), nullable=False, default="BIF")
    observations: Mapped[str | None] = mapped_column(Text)
    ticket_depot: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    code_remise: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True,
    )
    code_remise_utilise: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
    )
    motif_annulation: Mapped[str | None] = mapped_column(Text)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )
    date_modification: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow,
    )
    date_remise: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    def __repr__(self) -> str:
        return f"<Ordre {self.numero_ordre} [{self.etat.value}]>"


class LigneOrdre(TenantBase):
    """Ligne de service d'un ordre — le prix est FIGÉ à la création."""

    __tablename__ = "lignes_ordre"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    ordre_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ordres.id"), nullable=False,
    )
    prestation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prestations.id"), nullable=False,
    )
    prix_unitaire: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    quantite: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class AffectationOrdre(TenantBase):
    """Affectation d'un ou plusieurs employés à un ordre."""

    __tablename__ = "affectations_ordre"
    __table_args__ = (
        UniqueConstraint("ordre_id", "employe_id", name="uq_affectation"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    ordre_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ordres.id"), nullable=False,
    )
    employe_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employes.id"), nullable=False,
    )
    date_affectation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )


class HistoriqueOrdre(TenantBase):
    """Historique des transitions d'état d'un ordre (audit)."""

    __tablename__ = "historique_ordres"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    ordre_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ordres.id"), nullable=False,
    )
    etat: Mapped[EtatOrdre] = mapped_column(
        Enum(EtatOrdre, name="etat_ordre"), nullable=False,
    )
    employe_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    motif: Mapped[str | None] = mapped_column(Text)
    date_heure: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow,
    )

