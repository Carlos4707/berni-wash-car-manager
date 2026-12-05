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

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Importer toutes les définitions de tables tenant
import server.models.commission
import server.models.finance
import server.models.synchronisation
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


COLONNES_ADDITIVES_LOT5 = {
    "factures": "empreinte_request",
    "paiements": "empreinte_request",
    "avoirs": "empreinte_request",
    "remboursements": "empreinte_request",
    "sessions_caisse": "empreinte_request",
    "mouvements_caisse": "empreinte_request",
    "depenses": "empreinte_request",
}


def migrer_un_tenant(nom_base: str) -> None:
    """Crée les tables manquantes dans une base tenant (additif)."""
    engine = get_tenant_engine(nom_base)
    TenantBase.metadata.create_all(bind=engine, checkfirst=True)
    # Ajout idempotent de colonnes sur les bases créées avant le lot 5.
    with engine.begin() as conn:
        for table, colonne in COLONNES_ADDITIVES_LOT5.items():
            conn.execute(text(
                f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {colonne} TEXT"
            ))
    # Seed idempotent des permissions Caissier/Comptable (lot 5).
    from sqlalchemy.orm import Session

    from server.services.permissions_finance import assurer_permissions_finance
    from server.services.permissions_lot6 import assurer_permissions_lot6
    from server.services.permissions_lot10 import assurer_permissions_lot10
    with Session(engine) as tdb:
        assurer_permissions_finance(tdb)
        assurer_permissions_lot6(tdb)
        assurer_permissions_lot10(tdb)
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
