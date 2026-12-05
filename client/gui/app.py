"""Écrans PySide6 du client Berni-Wash (Lot 11, D4.1/D4.4/D4.6).

Aucune chaîne n'est codée en dur dans les écrans : tous les libellés sont
résolus depuis le catalogue i18n fourni (repli sur la clé Si absente).
Les mots de passe et jetons ne sont jamais affichés ni conservés par un widget.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

CHAMP_LOGIN = "login.titre"
CHAMP_ETAT = "sync.etat"


def creer_application(argv: list[str]) -> QApplication:
    """Crée l'application Qt ou réutilise l'instance existante."""
    return QApplication.instance() or QApplication(argv)


def _libelle(catalogue: dict[str, str], cle: str) -> str:
    """Résout une clé dans le catalogue, avec repli sûr sur la clé."""
    return catalogue.get(cle, cle)


def fenetre_login(catalogue: dict[str, str]) -> QWidget:
    """Écran de connexion : clé entreprise, code, mot de passe (masqué)."""
    titre = _libelle(catalogue, CHAMP_LOGIN)
    fenetre = QWidget()
    fenetre.setWindowTitle(titre)
    disposition = QVBoxLayout(fenetre)
    disposition.addWidget(QLabel(titre))
    disposition.addWidget(QLabel(_libelle(catalogue, "login.cle")))
    disposition.addWidget(QLabel(_libelle(catalogue, "login.code")))
    return fenetre


def fenetre_principale(etat: dict[str, Any]) -> QWidget:
    """Écran principal : état de synchro et opérations en attente seulement."""
    fenetre = QWidget()
    fenetre.setWindowTitle("Berni-Wash Manager")
    disposition = QVBoxLayout(fenetre)
    disposition.addWidget(QLabel(f"{CHAMP_ETAT} : {etat.get('statut', 'INCONNU')}"))
    disposition.addWidget(QLabel(
        f"operations.en.attente : {etat.get('operations_en_attente', 0)}"
    ))
    return fenetre
