"""
Lot 10 — tranche 4 : sauvegarde et restauration (D3.4).

Toute restauration cible une base de test explicitement désignée.
Aucun test ne touche à une base contenant des données réelles.
"""

import hashlib
import subprocess
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
SCRIPT_BACKUP = RACINE / "scripts" / "sauvegarder_tenants.py"
SCRIPT_RESTORE = RACINE / "scripts" / "restaurer_tenant.py"


def test_scripts_existent():
    """Les deux scripts de sauvegarde/restauration sont livrés."""
    assert SCRIPT_BACKUP.exists()
    assert SCRIPT_RESTORE.exists()


def test_sha256_fichier():
    """La somme SHA-256 d'une sauvegarde est calculable de façon stable."""
    from scripts.sauvegarder_tenants import sha256_fichier

    fichier = Path("/tmp/opencode/lot10_test_sha.txt")
    fichier.write_text("berni-wash", encoding="utf-8")
    assert sha256_fichier(fichier) == hashlib.sha256(b"berni-wash").hexdigest()


def test_nom_fichier_sans_secret():
    """Le nom de fichier ne contient ni identifiant ni secret."""
    from scripts.sauvegarder_tenants import nom_fichier_sauvegarde

    nom = nom_fichier_sauvegarde("tenant_abcdef1234567890")
    assert "password" not in nom.lower()
    assert "secret" not in nom.lower()
    assert len(nom.split("_")[1]) <= 16  # nom technique tronqué


def test_refus_restauration_base_centrale():
    """La restauration refuse explicitement la base centrale de production."""
    from scripts.restaurer_tenant import verifier_cible

    with pytest.raises(ValueError, match="base centrale"):
        verifier_cible("berniwash_manager")


def test_refus_restauration_tenant_non_autorise():
    """Une base tenant non désignée comme cible de test est refusée."""
    from scripts.restaurer_tenant import verifier_cible

    with pytest.raises(ValueError, match="test"):
        verifier_cible("tenant_abcdef1234567890")


def test_restauration_cible_test_autorisee():
    """Une base explicitement marquée _test est acceptée comme cible."""
    from scripts.restaurer_tenant import verifier_cible

    assert verifier_cible("tenant_restoration_test") == "tenant_restoration_test"


def test_script_backup_sans_secret_dans_code():
    """Aucun secret en dur dans les scripts."""
    for script in (SCRIPT_BACKUP, SCRIPT_RESTORE):
        texte = script.read_text(encoding="utf-8").lower()
        assert "password=" not in texte
        assert "sk-" not in texte
        assert "secret_key=" not in texte


def test_pg_dump_disponible():
    """L'outil PostgreSQL pg_dump est requis pour la sauvegarde."""
    resultat = subprocess.run(
        ["bash", "-lc", "command -v pg_dump"],
        capture_output=True, text=True, check=False,
    )
    assert resultat.returncode == 0, "pg_dump introuvable"
