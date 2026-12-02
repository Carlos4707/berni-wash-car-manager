"""Initial schema - Lots 1 and 2

Revision ID: 46ace11ee075
Revises:
Create Date: 2026-12-02 03:22:19.389680

Migration additive : crée les tables du registre central si elles
n'existent pas encore (checkfirst=True). Compatible avec une base
développement déjà initialisée par ``Base.metadata.create_all``.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = '46ace11ee075'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    # Le schéma est appliqué de manière additive et idempotente.
    # Les bases de développement créées par create_all sont déjà à jour.
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existantes = set(inspector.get_table_names())
    if {'entreprises', 'tenants', 'machines'}.issubset(existantes):
        return

    from server.models.base import Base
    from server.models.registre import (  # noqa: F401
        Abonnement,
        CleEntreprise,
        Entreprise,
        Extension,
        JournalActivation,
        Machine,
        Tenant,
    )
    Base.metadata.create_all(bind=bind, checkfirst=True, tables=[
        Base.metadata.tables[n]
        for n in Base.metadata.tables
        if n not in existantes
    ])


def downgrade() -> None:
    """Destruction jamais automatique (CDC V3 §19) — aucune suppression."""
