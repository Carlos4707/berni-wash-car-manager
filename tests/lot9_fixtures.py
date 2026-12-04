"""Fixtures partagées du Lot 9 — base SQLite locale isolée par test.

Aucune base PostgreSQL n'est touchée ici : ces tests n'utilisent que le
module stdlib `sqlite3` dans des fichiers temporaires (`tmp_path`).
Le nettoyage est assuré par pytest, aucune donnée réelle n'est impliquée.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest


@pytest.fixture
def base_factory() -> Callable[[Path], object]:
    """Fabrique de bases locales ; chaque test crée ses propres fichiers."""
    from client.local.base import BaseLocale

    return BaseLocale


@pytest.fixture
def base_locale(tmp_path: Path, base_factory: Callable[[Path], object]) -> object:
    """Une base locale initialisée, fermée automatiquement après le test."""
    base = base_factory(tmp_path / "poste_test.sqlite3")
    base.initialiser()
    yield base
    base.fermer()
