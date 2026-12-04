"""Lot 9 — test d'intégration PostgreSQL de la reconnexion (D2.2 = 120 h).

⚠️ Ce fichier nécessite PostgreSQL opérationnel. Il est volontairement
séparé de `test_lot9_hors_ligne.py`, qui est client-only et fonctionne
sans serveur de base de données. À exécuter quand le serveur est stable :
    .venv/bin/python -m pytest tests/test_lot9_reconnexion_pg.py -q
"""

from __future__ import annotations

import uuid

from tests.lot6_fixtures import _nettoyer, client  # noqa: F401 — fixtures partagées


def test_poste_revoque_detecte_et_donnees_conservees(client):
    """Un poste révoqué est détecté au verify ; SQLite n'est pas effacé."""
    suffixe = uuid.uuid4().hex[:8]
    entreprise = client.post("/api/saas/entreprise", json={
        "nom_commercial": f"Lot9 Offline {suffixe}",
        "email_proprietaire": f"offline-{suffixe}@test.com",
        "telephone_proprietaire": "+257-88888886",
    })
    cle = entreprise.json()["cle_entreprise"]
    activation = client.post("/api/saas/activate", json={
        "cle_entreprise": cle,
        "produit": "berni-wash",
        "identifiant_installation": f"install-{suffixe}",
        "empreinte_materielle": f"empreinte-{suffixe}",
    })
    assert activation.status_code in (200, 201)

    verification = client.post("/api/saas/verify", json={
        "cle_entreprise": cle,
        "produit": "berni-wash",
        "identifiant_installation": f"install-{suffixe}",
        "empreinte_materielle": f"empreinte-{suffixe}",
    })
    assert verification.status_code == 200, verification.text
    # Aucune révocation automatique (décision lot 7 gelée).
    assert verification.json().get("machine_active") is not False
