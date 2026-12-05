"""
Restauration PostgreSQL sur base de TEST uniquement (Lot 10, D3.4).

Aucune restauration n'est possible sur la base centrale ni sur une base
tenant non explicitement désignée comme cible de test. Le hash SHA-256 est
vérifié avant toute restauration. Les identifiants passent par l'environnement
du sous-processus et ne sont jamais journalisés.

Usage :
    python scripts/restaurer_tenant.py \
        --fichier /chemin/sauvegarde_tenant_x.sql \
        --cible tenant_restoration_test
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.config import settings

BASE_CENTRALE = settings.db_name
SUFFIXE_CIBLE_TEST = "_test"


def verifier_cible(nom_cible: str) -> str:
    """Refuse toute cible qui n'est pas explicitement une base de test."""
    if nom_cible == BASE_CENTRALE:
        raise ValueError("restauration interdite sur la base centrale")
    if SUFFIXE_CIBLE_TEST not in nom_cible:
        raise ValueError("cible de restauration de test non désignée")
    return nom_cible


def verifier_hash(fichier: Path) -> str:
    """Vérifie le SHA-256 avant restauration."""
    from scripts.sauvegarder_tenants import sha256_fichier

    chemin_hash = fichier.with_suffix(fichier.suffix + ".sha256")
    if not chemin_hash.exists():
        raise ValueError("fichier de somme SHA-256 absent")
    attendu = chemin_hash.read_text(encoding="utf-8").strip()
    calcule = sha256_fichier(fichier)
    if attendu != calcule:
        raise ValueError("somme SHA-256 incohérente")
    return calcule


def restaurer(fichier: Path, nom_cible: str) -> None:
    """Restaure une sauvegarde dans la base de test désignée."""
    cible = verifier_cible(nom_cible)
    verifier_hash(fichier)
    environ = os.environ.copy()
    environ["PGPASSWORD"] = settings.db_password
    subprocess.run(
        [
            "psql",
            "-h", settings.db_host,
            "-p", str(settings.db_port),
            "-U", settings.db_user,
            "-d", "postgres",
            "-v", "ON_ERROR_STOP=1",
            "-c", f'DROP DATABASE IF EXISTS "{cible}" WITH (FORCE)',
            "-c", f'CREATE DATABASE "{cible}"',
        ],
        env=environ,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "psql",
            "-h", settings.db_host,
            "-p", str(settings.db_port),
            "-U", settings.db_user,
            "-d", cible,
            "-v", "ON_ERROR_STOP=1",
            "-f", str(fichier),
        ],
        env=environ,
        check=True,
        capture_output=True,
    )


def main() -> None:
    """Point d'entrée CLI."""
    parser = argparse.ArgumentParser(description="Restauration sur base de test")
    parser.add_argument("--fichier", type=Path, required=True)
    parser.add_argument("--cible", required=True)
    args = parser.parse_args()
    restaurer(args.fichier, args.cible)


if __name__ == "__main__":
    main()
