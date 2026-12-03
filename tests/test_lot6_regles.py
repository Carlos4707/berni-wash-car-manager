"""
Tests — Lot 6 : règles de commission (garanties #2 à #6 du PLAN_LOT6_COMMISSIONS).

Réutilise les fixtures ``client``, ``_nettoyer`` et ``contexte`` de
``test_lot6_calcul`` (aucune duplication de fixtures).
"""

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lot6_fixtures import _nettoyer, client, contexte  # noqa: F401 — fixtures partagées


def _payload(portee, *, taux=10, prestation_id=None, employe_id=None, libelle=None):
    """Construit un payload conforme à ``RegleCommissionCreate``."""
    data = {
        "portee": portee,
        "taux": taux,
        "cle_idempotence": str(uuid.uuid4()),
    }
    if prestation_id is not None:
        data["prestation_id"] = prestation_id
    if employe_id is not None:
        data["employe_id"] = employe_id
    if libelle is not None:
        data["libelle"] = libelle
    return data


# ── #2 : création des trois portées ──────────────────────────────────

def test_creer_regle_generale(client, contexte):
    h, _cli, _prest, _admin, _veh = contexte
    r = client.post("/api/regles-commission", headers=h,
                    json=_payload("GENERALE", taux=5, libelle="Taux général"))
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["portee"] == "GENERALE"
    assert data["taux"] == 5
    assert data["libelle"] == "Taux général"
    assert data["active"] is True
    assert data["prestation_id"] is None
    assert data["employe_id"] is None


def test_creer_regle_individuelle(client, contexte):
    h, _cli, _prest, admin, _veh = contexte
    r = client.post("/api/regles-commission", headers=h,
                    json=_payload("INDIVIDUELLE", taux=12, employe_id=admin))
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["portee"] == "INDIVIDUELLE"
    assert data["employe_id"] == admin
    assert data["taux"] == 12


def test_creer_regle_specifique(client, contexte):
    h, _cli, prest, admin, _veh = contexte
    r = client.post("/api/regles-commission", headers=h, json=_payload(
        "SERVICE_LAVEUR", taux=15, prestation_id=prest, employe_id=admin,
    ))
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["portee"] == "SERVICE_LAVEUR"
    assert data["prestation_id"] == prest
    assert data["employe_id"] == admin
    assert data["taux"] == 15


# ── #3 : cohérence de portée ─────────────────────────────────────────

def test_regle_sans_prestation_refusee(client, contexte):
    """Une règle SERVICE_LAVEUR sans prestation est refusée (422)."""
    h, _cli, _prest, admin, _veh = contexte
    r = client.post("/api/regles-commission", headers=h, json=_payload(
        "SERVICE_LAVEUR", employe_id=admin,
    ))
    assert r.status_code == 422, r.text


def test_regle_individuelle_sans_employe_refusee(client, contexte):
    """Une règle INDIVIDUELLE sans employé est refusée (422)."""
    h, _cli, _prest, _admin, _veh = contexte
    r = client.post("/api/regles-commission", headers=h,
                    json=_payload("INDIVIDUELLE", taux=7))
    assert r.status_code == 422, r.text


# ── #4 : bornes du taux ──────────────────────────────────────────────

def test_taux_hors_borne_refuse(client, contexte):
    """Un taux négatif ou supérieur à 100 est refusé (422)."""
    h, _cli, _prest, _admin, _veh = contexte
    assert client.post("/api/regles-commission", headers=h,
                       json=_payload("GENERALE", taux=-1)).status_code == 422
    assert client.post("/api/regles-commission", headers=h,
                       json=_payload("GENERALE", taux=101)).status_code == 422


# ── #5 : doublon actif ───────────────────────────────────────────────

def test_regle_active_dupliquee_refusee(client, contexte):
    """Deux règles actives de même portée/cible sont refusées (409)."""
    h, _cli, _prest, _admin, _veh = contexte
    r1 = client.post("/api/regles-commission", headers=h,
                     json=_payload("GENERALE", taux=5))
    assert r1.status_code == 201, r1.text
    r2 = client.post("/api/regles-commission", headers=h,
                     json=_payload("GENERALE", taux=6))
    assert r2.status_code == 409, r2.text


# ── #6 : idempotence ─────────────────────────────────────────────────

def test_idempotence_regle(client, contexte):
    """Un 2ᵉ appel avec la même clé retourne 200 et le même identifiant."""
    h, _cli, _prest, _admin, _veh = contexte
    payload = _payload("GENERALE", taux=8)
    r1 = client.post("/api/regles-commission", headers=h, json=payload)
    r2 = client.post("/api/regles-commission", headers=h, json=payload)
    assert r1.status_code == 201, r1.text
    assert r2.status_code == 200, r2.text
    assert r1.json()["id"] == r2.json()["id"]


# ── Lecture des règles ───────────────────────────────────────────────

def test_lecture_regles(client, contexte):
    h, _cli, _prest, _admin, _veh = contexte
    client.post("/api/regles-commission", headers=h,
                json=_payload("GENERALE", taux=5))
    r = client.get("/api/regles-commission", headers=h)
    assert r.status_code == 200, r.text
    assert len(r.json()) == 1
    assert r.json()[0]["taux"] == 5
