"""Lot 5 — Facturation, caisse et finances (traçabilité de version)

Revision ID: 7f3a91c2d405
Revises: 46ace11ee075
Create Date: 2026-12-03

Migration additive : les tables métier du lot 5 vivent dans les bases
tenant et sont créées par ``appliquer_schema_tenant`` /
``scripts/migrer_tenants.py`` (create_all checkfirst=True). Cette
revision centrale ne fait que tracer la version du schéma ; elle ne
supprime jamais de données (CDC V3 §19).

Le calcul des commissions est exclu (CDC V3 §7.4).
"""

from collections.abc import Sequence

revision: str = "7f3a91c2d405"
down_revision: str | None = "46ace11ee075"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Aucune opération centrale : les tables lot 5 sont dans les tenants."""
    # Les versions de schéma tenant sont suivies dans _schema_version et
    # appliquées de façon additive par scripts/migrer_tenants.py.
    return


def downgrade() -> None:
    """Aucune suppression automatique (CDC V3 §19)."""
    return
