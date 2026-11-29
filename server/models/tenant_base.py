"""
Modèles tenant de base — Schéma minimal initial (Lot 1).

Ces tables sont créées dans CHAQUE base tenant lors du provisioning.
Les tables métier complètes (employés, clients, véhicules, etc.)
seront ajoutées progressivement aux Lots 2-6.

Ce module utilise sa propre Base déclarative pour isoler
les métadonnées tenant des métadonnées du registre central.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, String, Text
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
