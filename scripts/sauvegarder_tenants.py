"""
Sauvegarde PostgreSQL des bases tenant (Lot 10, D3.4).

Calqué sur ``migrer_tenants.py`` : lit les noms de base dans le registre
central, exécute ``pg_dump`` par base et calcule un SHA-256. Les identifiants
sont transmis au sous-processus par variables d'environnement : ils ne
sont jamais journalisés ni écrits dans un nom de fichier.

Usage :
    python scripts/sauvegarder_tenants.py [--dir /chemin/backups] [--retention 7]

CDC V3 §8/§16 : sauvegardes indépendantes par tenant, rotation, aucun secret.
"""

import argparse
import hashlib
import logging
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.config import settings
from server.core.database import CentralSessionLocal
from server.core.tenant_db import dispose_all_tenant_engines
from server.models.registre import Tenant

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def sha256_fichier(chemin: Path) -> str:
    """Somme SHA-256 d'un fichier, calculée par blocs."""
    digest = hashlib.sha256()
    with chemin.open("rb") as flux:
        for bloc in iter(lambda: flux.read(65536), b""):
            digest.update(bloc)
    return digest.hexdigest()


def nom_fichier_sauvegarde(nom_base: str) -> str:
    """Nom daté ne contenant ni secret ni nom technique complet."""
    court = nom_base[:16]
    horodatage = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"sauvegarde_{court}_{horodatage}.sql"


def _environnement_pgdump() -> dict[str, str]:
    """Environnement du sous-processus, sans aucune valeur journalisée."""
    environ = os.environ.copy()
    environ["PGPASSWORD"] = settings.db_password
    return environ


def sauvegarder_un_tenant(nom_base: str, dossier: Path) -> Path:
    """pg_dump d'un tenant dans un fichier daté, puis SHA-256."""
    chemin = dossier / nom_fichier_sauvegarde(nom_base)
    commande = [
        "pg_dump",
        "-h", settings.db_host,
        "-p", str(settings.db_port),
        "-U", settings.db_user,
        "-d", nom_base,
        "-f", str(chemin),
    ]
    subprocess.run(
        commande,
        env=_environnement_pgdump(),
        check=True,
        capture_output=True,
    )
    somme = sha256_fichier(chemin)
    chemin.with_suffix(chemin.suffix + ".sha256").write_text(somme, encoding="utf-8")
    logger.info("Sauvegarde terminée : %s (sha256=%s)", chemin.name, somme[:12])
    return chemin


def appliquer_retention(dossier: Path, jours: int) -> None:
    """Supprime les sauvegardes plus anciennes que la rétention."""
    limite = datetime.now(UTC) - timedelta(days=jours)
    for chemin in dossier.glob("sauvegarde_*.sql*"):
        date_fichier = datetime.fromtimestamp(chemin.stat().st_mtime, UTC)
        if date_fichier < limite:
            chemin.unlink()
            logger.info("Sauvegarde expirée supprimée : %s", chemin.name)


def main(dossier: Path | None = None, retention: int = 7) -> None:
    """Parcourt tous les tenants enregistrés dans le registre central."""
    dossier = dossier or Path(settings.sauvegarde_dir)
    dossier.mkdir(parents=True, exist_ok=True)
    db = CentralSessionLocal()
    try:
        noms = [t.nom_base for t in db.query(Tenant).all()]
    finally:
        db.close()
    for nom in noms:
        sauvegarder_un_tenant(nom, dossier)
    appliquer_retention(dossier, retention)
    dispose_all_tenant_engines()
    logger.info("Sauvegarde terminée : %d tenant(s).", len(noms))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sauvegarde des bases tenant")
    parser.add_argument("--dir", type=Path, default=None)
    parser.add_argument("--retention", type=int, default=7)
    args = parser.parse_args()
    main(args.dir, args.retention)
