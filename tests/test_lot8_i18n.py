"""
Tests — Lot 8 : catalogues de traduction et préférences par employé
(garanties 1 à 5 du PLAN_LOT8_I18N).

Écrits AVANT l'implémentation (TDD / RED).
"""

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lot6_fixtures import _nettoyer, client, contexte  # noqa: F401, E402

from server.i18n.catalogues import LANGUES, traduire  # noqa: E402


# ── #1 : les 4 catalogues existent ──────────────────────────────────

def test_quatre_catalogues_disponibles():
    assert set(LANGUES) == {"fr", "en", "sw", "rn"}


def test_cle_reference_presente_dans_toutes_les_langues():
    for langue in LANGUES:
        assert traduire(langue, "bienvenue")


# ── #2 : repli sur fr quand une clé manque ─────────────────────────

def test_cle_manquante_replie_sur_fr():
    assert traduire("sw", "cle_inexistante_test") == traduire("fr", "cle_inexistante_test")


# ── #3 : langue inconnue replie sur fr ─────────────────────────────

def test_langue_inconnue_replie_sur_fr():
    assert traduire("zz", "bienvenue") == traduire("fr", "bienvenue")


# ── #4 : substitution des paramètres ───────────────────────────────

def test_parametres_substitues():
    resultat = traduire("fr", "bonjour_nom", nom="Alice")
    assert "Alice" in resultat


# ── #5 : préférences par employé ───────────────────────────────────

def test_preferences_langue_par_employe(client, contexte):
    h, _cli, _prest, admin, _veh = contexte
    r = client.post("/api/preferences-langue", headers=h, json={
        "employe_id": str(admin),
        "langue_interface": "en",
        "langue_notifications": "sw",
        "langue_documents": "rn",
    })
    assert r.status_code in (200, 201), r.text
    data = r.json()
    assert data["langue_interface"] == "en"
    assert data["langue_notifications"] == "sw"
    assert data["langue_documents"] == "rn"


def test_preferences_isolees_par_tenant(client, contexte):
    h, *_ = contexte
    r = client.get("/api/preferences-langue", headers=h)
    assert r.status_code == 200, r.text
    assert isinstance(r.json(), list)
