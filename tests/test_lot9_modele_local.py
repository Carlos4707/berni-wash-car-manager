"""Lot 9, tranche 1 — schéma SQLite local réduit et base par poste.

Garanties 1-2 du plan : schéma réduit, une base indépendante par poste,
aucun fichier SQLite partagé sur le réseau. Tests unitaires (sqlite3 stdlib).

RED attendu : ModuleNotFoundError sur client.local.schema / client.local.base.
"""

from __future__ import annotations

import sqlite3

import pytest

DUREE_HORS_LIGNE_HEURES = 120


def test_schema_local_contient_tables_reduites(tmp_path):
    """Le schéma réduit contient métier + outbox + checkpoints + device_state."""
    from client.local.schema import TABLES_LOCALES

    attendu = {
        "clients",
        "vehicules",
        "categories_vehicules",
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
    }
    assert attendu.issubset(set(TABLES_LOCALES))


def test_schema_local_exclut_donnees_financieres_sensibles():
    """Décision D2.5 : aucun paiement/commission/remboursement en clair côté client."""
    from client.local.schema import TABLES_LOCALES

    interdites = {"paiements", "commissions", "remboursements", "avoirs", "mouvements_caisse"}
    assert interdites.isdisjoint(set(TABLES_LOCALES))


def test_employes_local_sans_mot_de_passe(tmp_path):
    """Décision D2.3 : aucune colonne mot de passe/hash dans la table locale employes."""
    from client.local.base import BaseLocale

    chemin = tmp_path / "poste_a.sqlite3"
    base = BaseLocale(chemin)
    base.initialiser()
    colonnes = {
        ligne[1]
        for ligne in base.connexion.execute("PRAGMA table_info(employes)").fetchall()
    }
    assert "password_hash" not in colonnes
    assert "mot_de_passe" not in colonnes


def test_deux_postes_ont_deux_fichiers_distincts(tmp_path):
    """Chaque ordinateur possède sa propre base ; aucun fichier partagé."""
    from client.local.base import BaseLocale

    poste_a = BaseLocale(tmp_path / "poste_a.sqlite3")
    poste_b = BaseLocale(tmp_path / "poste_b.sqlite3")
    poste_a.initialiser()
    poste_b.initialiser()

    assert poste_a.chemin != poste_b.chemin
    assert poste_a.chemin.exists() and poste_b.chemin.exists()
    assert poste_a.chemin.stat().st_size > 0


def test_pragma_wal_foreign_keys_et_busy_timeout(tmp_path):
    """Configuration SQLite recommandée (§4.2 du README lot 9)."""
    from client.local.base import BaseLocale

    base = BaseLocale(tmp_path / "poste_a.sqlite3")
    base.initialiser()
    connexion = base.connexion

    assert connexion.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert connexion.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert connexion.execute("PRAGMA busy_timeout").fetchone()[0] > 0


def test_device_state_local_duree_120h():
    """Décision D2.2 : la durée maximale hors ligne est 120 heures, pas 24 ni 72."""
    from client.local.schema import DUREE_HORS_LIGNE_HEURES as duree

    assert duree == 120
    assert duree != 24 and duree != 72


def test_fermeture_propre_connexion(tmp_path):
    """Les connexions sont fermées explicitement, jamais laissées ouvertes."""
    from client.local.base import BaseLocale

    base = BaseLocale(tmp_path / "poste_a.sqlite3")
    base.initialiser()
    connexion = base.connexion
    base.fermer()
    with pytest.raises(sqlite3.ProgrammingError):
        connexion.execute("SELECT 1")
