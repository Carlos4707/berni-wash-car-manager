"""
Tests — Lot 8 : devise configurable par entreprise (garanties 6 à 8).

Écrits AVANT l'implémentation (TDD / RED).
"""

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lot6_fixtures import _nettoyer, client, contexte  # noqa: F401, E402
from test_lot6_cycle import (  # noqa: E402
    _facture,
    _ordre_remis,
    _regle_generale,
)
from test_lot6_cycle import _calculer  # noqa: E402


def test_devise_par_defaut_bif(client, contexte):
    h, *_ = contexte
    r = client.get("/api/devise-entreprise", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["devise"] == "BIF"


def test_devise_configurable_iso(client, contexte):
    h, *_ = contexte
    r = client.put("/api/devise-entreprise", headers=h, json={"devise": "usd"})
    assert r.status_code in (200, 201), r.text
    assert r.json()["devise"] == "USD"


def test_devise_invalide_refusee(client, contexte):
    h, *_ = contexte
    r = client.put("/api/devise-entreprise", headers=h, json={"devise": "EU"})
    assert r.status_code == 422, r.text


def test_changement_devise_ne_reecrit_pas_les_montants(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h, taux=10)
    ordre = _ordre_remis(client, h, cli, prest, veh)
    fac = _facture(client, h, cli, prest, ordre)
    r = _calculer(client, h, ordre, admin)
    assert r.status_code == 201, r.text
    avant = r.json()[0]

    client.put("/api/devise-entreprise", headers=h, json={"devise": "USD"})

    apres = client.get(f"/api/commissions/{avant['id']}", headers=h).json()
    assert apres["montant"] == avant["montant"]
    assert apres["devise"] == avant["devise"] == "BIF"
    assert fac["devise"] == "BIF"


def test_rapport_ne_melange_pas_les_devises(client, contexte):
    h, *_ = contexte
    client.put("/api/devise-entreprise", headers=h, json={"devise": "USD"})
    r = client.get("/api/finances/commissions", headers=h)
    assert r.status_code == 200, r.text
    for ligne in r.json():
        assert len(ligne["devise"]) == 3
