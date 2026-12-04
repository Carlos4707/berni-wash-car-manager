"""
Tests — Lot 7 : partage des commissions par rôle/tâche
(garanties 6, 7 et 8 du PLAN_LOT7).

Écrits AVANT l'implémentation (TDD / RED) :
les routes /api/regles-partage-commission n'existent pas encore -> 404.
"""

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lot6_fixtures import _nettoyer, client, contexte  # noqa: F401
from test_lot6_cycle import (
    _commission_prete,
    _regle_generale,
)


def _payload(role: str, pourcentage: float) -> dict:
    return {
        "role": role,
        "pourcentage": pourcentage,
        "cle_idempotence": str(uuid.uuid4()),
    }


# ── #6 : somme des parts ≠ 100 refusée ───────────────────────────────

def test_somme_parts_invalide_refusee(client, contexte):
    """Une configuration dont la somme ≠ 100 est refusée au partage."""
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h, taux=10)
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin, regle_deja=True)
    r = client.post("/api/regles-partage-commission", headers=h,
                    json=_payload("Laveur", 70))
    assert r.status_code == 201, r.text
    r = client.post(f"/api/commissions/{c['id']}/partager", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code == 422, r.text
    assert "100" in r.json()["detail"]


def test_somme_parts_egale_100_acceptee(client, contexte):
    h, *_ = contexte
    r1 = client.post("/api/regles-partage-commission", headers=h,
                     json=_payload("Laveur principal", 70))
    assert r1.status_code == 201, r1.text
    r2 = client.post("/api/regles-partage-commission", headers=h,
                     json=_payload("Assistant", 30))
    assert r2.status_code == 201, r2.text


# ── #7 : le partage conserve montant et devise ──────────────────────

def test_partage_conserve_montant_et_devise(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h, taux=10)
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin, regle_deja=True)
    client.post("/api/regles-partage-commission", headers=h,
                json=_payload("Laveur principal", 70))
    client.post("/api/regles-partage-commission", headers=h,
                json=_payload("Assistant", 30))
    r = client.post(f"/api/commissions/{c['id']}/partager", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code in (200, 201), r.text
    parts = r.json()["parts"]
    assert sum(p["montant"] for p in parts) == c["montant"]
    assert all(p["devise"] == c["devise"] for p in parts)


# ── #8 : sans règle, comportement lot 6 inchangé ────────────────────

def test_sans_regle_partage_inchange(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h, taux=10)
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin, regle_deja=True)
    r = client.post(f"/api/commissions/{c['id']}/partager", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code in (200, 201), r.text
    parts = r.json()["parts"]
    assert len(parts) == 1
    assert parts[0]["montant"] == c["montant"]
    assert parts[0]["role"] == "Laveur"
