"""Connexion à la base SQLite locale d'un poste (Lot 9).

Configuration : WAL, foreign_keys=ON, busy_timeout. Un seul fichier par
poste, jamais partagé sur le réseau. Fermeture explicite obligatoire.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from client.local.schema import DDL, INDEXES, TABLES_LOCALES

BUSY_TIMEOUT_MS = 5000


class BaseLocale:
    """Base SQLite locale, initialisée de façon idempotente."""

    def __init__(self, chemin: str | Path) -> None:
        self.chemin = Path(chemin)
        self._connexion: sqlite3.Connection | None = None

    @property
    def connexion(self) -> sqlite3.Connection:
        """Connexion courante ; lève si la base a été fermée."""
        if self._connexion is None:
            msg = "Base locale fermée — rouvrir via initialiser()"
            raise sqlite3.ProgrammingError(msg)
        return self._connexion

    def ouvrir(self) -> None:
        """Rouvre une base existante sans écraser les données (crash/reprise)."""
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        connexion = sqlite3.connect(self.chemin)
        self._connexion = connexion
        connexion.row_factory = sqlite3.Row
        connexion.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        connexion.execute("PRAGMA journal_mode = WAL")
        connexion.execute("PRAGMA foreign_keys = ON")

    def initialiser(self) -> None:
        """Crée le répertoire, configure SQLite et le schéma réduit."""
        self.ouvrir()
        connexion = self.connexion
        with connexion:
            for table in sorted(TABLES_LOCALES):
                connexion.execute(DDL[table])
            for index in INDEXES:
                connexion.execute(index)

    def fermer(self) -> None:
        """Ferme proprement la connexion (jamais de destructeur implicite)."""
        if self._connexion is not None:
            self._connexion.close()
            self._connexion = None
