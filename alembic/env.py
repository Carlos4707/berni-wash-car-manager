"""
Configuration Alembic pour les migrations de la base centrale.

Charge automatiquement l'URL de la base depuis la configuration
de l'application (server.config.settings).
"""

import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import engine_from_config, pool

from alembic import context

# Permettre l'exécution de `alembic` depuis la racine du projet
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.config import settings
from server.models.base import Base

# Importer tous les modèles pour que metadata les connaisse
from server.models.registre import (  # noqa: F401
    Abonnement,
    CleEntreprise,
    Entreprise,
    Extension,
    JournalActivation,
    Machine,
    Tenant,
)

# Configuration Alembic
config = context.config

# Configurer le logging depuis alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Injecter l'URL de la base depuis la config applicative
config.set_main_option(
    "sqlalchemy.url", settings.central_database_url.replace("%", "%%")
)

# Metadata cible pour l'autogénération
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Génère le SQL sans connexion à la base."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Exécute les migrations avec une connexion active."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
