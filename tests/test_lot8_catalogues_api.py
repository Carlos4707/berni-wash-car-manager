"""
Tests — Correctif lot 8 : catalogues servis via API au client SaaS.

Le client ne doit embarquer aucun fichier de traduction : il récupère
un manifeste public (écran de login) puis le contenu complet sous JWT,
et vérifie un hash de contenu pour son cache local (lot 9).

Écrits AVANT l'implémentation (TDD / RED).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lot6_fixtures import _nettoyer, client, contexte  # noqa: F401, E402


# ── Manifeste public (avant login) ───────────────────────────────────

def test_manifeste_public_sans_jwt(client):
    r = client.get("/api/i18n/manifeste")
    assert r.status_code == 200, r.text
    data = r.json()
    assert set(data["langues"]) == {"fr", "en", "sw", "rn"}


def test_manifeste_contient_un_hash_par_langue(client):
    data = client.get("/api/i18n/manifeste").json()
    for langue, info in data["langues"].items():
        assert len(info["hash"]) == 64, (langue, info)
        assert info["nom"]


# ── Contenu complet sous JWT ────────────────────────────────────────

def test_contenu_catalogue_exige_jwt(client):
    r = client.get("/api/i18n/catalogue/fr/contenu")
    assert r.status_code == 401, r.text


def test_contenu_catalogue_sous_jwt(client, contexte):
    h, *_ = contexte
    r = client.get("/api/i18n/catalogue/fr/contenu", headers=h)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["langue"] == "fr"
    assert "bienvenue" in data["messages"]
    assert len(data["hash"]) == 64


def test_contenu_langue_inconnue_404(client, contexte):
    h, *_ = contexte
    r = client.get("/api/i18n/catalogue/zz/contenu", headers=h)
    assert r.status_code == 404, r.text


def test_hash_manifeste_egale_hash_contenu(client, contexte):
    h, *_ = contexte
    manifeste = client.get("/api/i18n/manifeste").json()
    contenu = client.get("/api/i18n/catalogue/fr/contenu", headers=h).json()
    assert manifeste["langues"]["fr"]["hash"] == contenu["hash"]
