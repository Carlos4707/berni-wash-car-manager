"""Schéma SQLite local réduit (décision D2.5).

Aucune donnée financière sensible n'est stockée en clair côté client :
paiements, commissions, remboursements et mouvements de caisse restent
accessibles via l'API en ligne uniquement.
"""

from __future__ import annotations

# Décision D2.2 (éditeur, 2026-12-04) : 120 heures hors ligne.
DUREE_HORS_LIGNE_HEURES = 120

TABLES_LOCALES: frozenset[str] = frozenset({
    "categories_vehicules",
    "clients",
    "vehicules",
    "prestations",
    "tarifs",
    "employes",
    "ordres",
    "lignes_ordre",
    "affectations_ordre",
    "historique_statuts",
    "parametres",
    "cache_i18n",
    "sync_operations",
    "sync_checkpoints",
    "device_state_local",
})

# Schéma indépendant : les modèles SQLAlchemy du serveur utilisent des
# types PostgreSQL non portables (UUID, Enum, postgresql_where).
DDL: dict[str, str] = {
    "categories_vehicules": """
        CREATE TABLE IF NOT EXISTS categories_vehicules (
            id TEXT PRIMARY KEY, version INTEGER NOT NULL DEFAULT 1,
            horodatage TEXT NOT NULL, donnees TEXT NOT NULL
        )
    """,
    "clients": """
        CREATE TABLE IF NOT EXISTS clients (
            id TEXT PRIMARY KEY, version INTEGER NOT NULL DEFAULT 1,
            horodatage TEXT NOT NULL, donnees TEXT NOT NULL
        )
    """,
    "vehicules": """
        CREATE TABLE IF NOT EXISTS vehicules (
            id TEXT PRIMARY KEY, version INTEGER NOT NULL DEFAULT 1,
            horodatage TEXT NOT NULL, donnees TEXT NOT NULL,
            client_id TEXT REFERENCES clients(id)
        )
    """,
    "prestations": """
        CREATE TABLE IF NOT EXISTS prestations (
            id TEXT PRIMARY KEY, version INTEGER NOT NULL DEFAULT 1,
            horodatage TEXT NOT NULL, donnees TEXT NOT NULL
        )
    """,
    "tarifs": """
        CREATE TABLE IF NOT EXISTS tarifs (
            id TEXT PRIMARY KEY, version INTEGER NOT NULL DEFAULT 1,
            horodatage TEXT NOT NULL, donnees TEXT NOT NULL
        )
    """,
    "employes": """
        CREATE TABLE IF NOT EXISTS employes (
            id TEXT PRIMARY KEY, version INTEGER NOT NULL DEFAULT 1,
            horodatage TEXT NOT NULL, code TEXT NOT NULL,
            nom TEXT NOT NULL, role TEXT NOT NULL, actif INTEGER NOT NULL DEFAULT 1
        )
    """,
    "ordres": """
        CREATE TABLE IF NOT EXISTS ordres (
            id TEXT PRIMARY KEY, version INTEGER NOT NULL DEFAULT 1,
            horodatage TEXT NOT NULL, numero_ordre TEXT NOT NULL,
            etat TEXT NOT NULL, donnees TEXT NOT NULL
        )
    """,
    "lignes_ordre": """
        CREATE TABLE IF NOT EXISTS lignes_ordre (
            id TEXT PRIMARY KEY, ordre_id TEXT NOT NULL REFERENCES ordres(id),
            version INTEGER NOT NULL DEFAULT 1, horodatage TEXT NOT NULL,
            donnees TEXT NOT NULL
        )
    """,
    "affectations_ordre": """
        CREATE TABLE IF NOT EXISTS affectations_ordre (
            id TEXT PRIMARY KEY, ordre_id TEXT NOT NULL REFERENCES ordres(id),
            employe_id TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
            horodatage TEXT NOT NULL
        )
    """,
    "historique_statuts": """
        CREATE TABLE IF NOT EXISTS historique_statuts (
            id TEXT PRIMARY KEY, ordre_id TEXT NOT NULL REFERENCES ordres(id),
            etat_avant TEXT, etat_apres TEXT NOT NULL,
            horodatage TEXT NOT NULL, motif TEXT
        )
    """,
    "parametres": """
        CREATE TABLE IF NOT EXISTS parametres (
            cle TEXT PRIMARY KEY, valeur TEXT NOT NULL,
            updated_at_utc TEXT NOT NULL
        )
    """,
    "cache_i18n": """
        CREATE TABLE IF NOT EXISTS cache_i18n (
            langue TEXT PRIMARY KEY, hash TEXT NOT NULL,
            messages TEXT NOT NULL, updated_at_utc TEXT NOT NULL
        )
    """,
    "sync_operations": """
        CREATE TABLE IF NOT EXISTS sync_operations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            operation_id TEXT NOT NULL UNIQUE,
            cle_idempotence TEXT NOT NULL UNIQUE,
            tenant_id TEXT NOT NULL, device_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL, entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL, operation_type TEXT NOT NULL,
            payload_json TEXT NOT NULL, empreinte_request TEXT NOT NULL,
            base_version INTEGER NOT NULL DEFAULT 1,
            version_payload INTEGER NOT NULL DEFAULT 1,
            created_at_utc TEXT NOT NULL, etat TEXT NOT NULL DEFAULT 'pending',
            tentatives INTEGER NOT NULL DEFAULT 0,
            prochaine_tentative_at TEXT,
            dernier_code_erreur TEXT, version_serveur_resultat INTEGER,
            reconnu_at_utc TEXT
        )
    """,
    "sync_checkpoints": """
        CREATE TABLE IF NOT EXISTS sync_checkpoints (
            flux TEXT PRIMARY KEY, dernier_curateur_serveur TEXT,
            derniere_reussite_at TEXT, updated_at_utc TEXT NOT NULL
        )
    """,
    "device_state_local": """
        CREATE TABLE IF NOT EXISTS device_state_local (
            device_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL,
            installation_id TEXT, derniere_sync_at TEXT,
            dernier_contact_serveur_at TEXT,
            -- D2.2 : date de la dernière vérification serveur réussie,
            -- base du calcul d'expiration (120 h).
            derniere_verification TEXT, schema_version_local INTEGER NOT NULL,
            compatibilite_schema_serveur TEXT, statut TEXT NOT NULL,
            date_expiration_autorisation TEXT
        )
    """,
}

INDEXES: tuple[str, ...] = (
    "CREATE INDEX IF NOT EXISTS ix_sync_operations_created ON sync_operations(created_at_utc)",
    "CREATE INDEX IF NOT EXISTS ix_sync_operations_etat ON sync_operations(etat, created_at_utc)",
    "CREATE INDEX IF NOT EXISTS ix_ordres_etat ON ordres(etat)",
)
