"""
Lot 11 — tranche 5 : écrans PySide6 (D4.1/D4.4/D4.6).

Les composants sont testés sans fenêtre affichée : chaînes issues du
catalogue i18n, état de synchronisation visible, aucun secret.
"""

import pytest

pytest.importorskip("PySide6", reason="PySide6 requis pour les tests d'écrans")

from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from client.gui.app import (  # noqa: E402
    creer_application,
    fenetre_login,
    fenetre_principale,
)


@pytest.fixture(scope="module")
def application():
    """Une seule QApplication pour le module (Qt n'en autorise qu'une)."""
    app = QApplication.instance() or QApplication([])
    yield app


def test_fenetre_login_utilise_catalogue(application):
    """Le titre et les libellés viennent du catalogue, pas du code."""
    fenetre = fenetre_login({"login.titre": "Connexion", "login.bouton": "Entrer"})
    labels = [w.text() for w in fenetre.findChildren(QLabel)]
    assert "Connexion" in labels
    assert fenetre.windowTitle() == "Connexion"
    fenetre.close()


def test_fenetre_login_sans_catalogue_repli(application):
    """Sans catalogue, la clé est affichée (repli sûr, aucune exception)."""
    fenetre = fenetre_login({})
    assert fenetre.windowTitle() == "login.titre"
    fenetre.close()


def test_affichage_etat_sync_sans_secret(application):
    """L'écran principal montre l'état et le nombre d'opérations en attente."""
    fenetre = fenetre_principale({
        "statut": "HORS_LIGNE", "operations_en_attente": 3,
        "autorisation_expiree": False, "derniere_sync": None,
    })
    labels = [w.text() for w in fenetre.findChildren(QLabel)]
    assert any("HORS_LIGNE" in texte for texte in labels)
    assert any("3" in texte for texte in labels)
    assert all("mot de passe" not in texte.lower() for texte in labels)
    fenetre.close()


def test_creer_application(application):
    """La création est idempotente : une seule QApplication."""
    app = creer_application([])
    assert app is application
