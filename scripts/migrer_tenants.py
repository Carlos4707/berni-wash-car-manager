"""
Migration additive des bases tenant (Lot 3).

Applique les nouvelles tables (clients, véhicules, catégories,
prestations, tarifs, historique) sur TOUTES les bases tenant
enregistrées dans le registre central.

Usage :
    python scripts/migrer_tenants.py

CDC V3 §19 : migrations additives uniquement, aucune suppression,
aucune destruction de données. Idempotent (checkfirst=True).
"""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Importer toutes les définitions de tables tenant
import server.models.tenant_base  # noqa: F401
from server.core.database import CentralSessionLocal
from server.core.tenant_db import (
    dispose_all_tenant_engines,
    get_tenant_engine,
)
from server.models.registre import Tenant
from server.models.tenant_base import TenantBase

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrer_un_tenant(nom_base: str) -> None:
    """Crée les tables manquantes dans une base tenant (additif)."""
    engine = get_tenant_engine(nom_base)
    TenantBase.metadata.create_all(bind=engine, checkfirst=True)
    logger.info("Schéma tenant vérifié : %s", nom_base)


def main() -> None:
    db = CentralSessionLocal()
    try:
        noms = [t.nom_base for t in db.query(Tenant).all()]
    finally:
        db.close()
    for nom in noms:
        migrer_un_tenant(nom)
    dispose_all_tenant_engines()
    logger.info("Migration terminée : %d tenant(s).", len(noms))


if __name__ == "__main__":
    main()
