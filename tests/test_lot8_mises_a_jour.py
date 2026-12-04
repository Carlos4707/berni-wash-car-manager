"""
Tests — Lot 8 : mises à jour vérifiées avec approbation
(garanties 9 à 12 du PLAN_LOT8_I18N).

Écrits AVANT l'implémentation (TDD / RED).
"""

import hashlib
import hmac
import uuid

import pytest
from fastapi.testclient import TestClient

from server.config import settings
from server.core.database import CentralSessionLocal, central_engine
from server.main import app
from server.models.base import Base
from server.models.mise_a_jour import (  # noqa: F401 — import attendu (RED)
    ApprobationMiseAJour,
    VersionLogiciel,
)

SECRET_TEST = "secret-version-de-test-uniquement"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _nettoyer_base(monkeypatch):
    monkeypatch.setattr(settings, "version_signature_secret", SECRET_TEST, raising=False)
    Base.metadata.create_all(bind=central_engine)
    yield
    db = CentralSessionLocal()
    try:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.commit()
    finally:
        db.close()


def _creer_version(client, *, critique=False):
    charge = b"version-1.2.0-payload"
    signature = hmac.new(SECRET_TEST.encode(), charge, hashlib.sha256).hexdigest()
    somme = hashlib.sha256(charge).hexdigest()
    r = client.post("/api/mises-a-jour", json={
        "version": "1.2.0",
        "notes": "Corrections de sécurité",
        "prerequis": "Python 3.15+",
        "signature": signature,
        "somme_checksum": somme,
        "critique": critique,
    })
    assert r.status_code in (200, 201), r.text
    return r.json()


def _verifier(client, version, signature=None, somme=None):
    return client.post("/api/mises-a-jour/verifier", json={
        "version": version,
        "signature": signature or "mauvaise-signature",
        "somme_checksum": somme or "mauvaise-somme",
    })


# ── #9 : signature ou checksum invalide -> refus ───────────────────

def test_signature_invalide_refusee(client):
    v = _creer_version(client)
    r = _verifier(client, v["version"])
    assert r.status_code in (400, 401), r.text
    assert "invalide" in r.json()["detail"].lower()


def test_signature_et_somme_valides_acceptees(client):
    v = _creer_version(client)
    charge = b"version-1.2.0-payload"
    sig = hmac.new(SECRET_TEST.encode(), charge, hashlib.sha256).hexdigest()
    somme = hashlib.sha256(charge).hexdigest()
    r = _verifier(client, v["version"], signature=sig, somme=somme)
    assert r.status_code == 200, r.text
    assert r.json()["verifie"] is True


# ── #10 : décision tracée avec idempotence ─────────────────────────

def test_decision_idempotente(client):
    v = _creer_version(client)
    cle = str(uuid.uuid4())
    payload = {
        "version": v["version"],
        "decision": "ACCEPTEE",
        "cle_idempotence": cle,
    }
    r1 = client.post("/api/mises-a-jour/decision", json=payload)
    assert r1.status_code in (200, 201), r1.text
    r2 = client.post("/api/mises-a-jour/decision", json=payload)
    assert r2.status_code in (200, 201), r2.text
    assert r2.json()["idempotent"] is True


# ── #11 : critique = signal clair, pas d'installation forcée ───────

def test_version_critique_ne_force_pas(client):
    v = _creer_version(client, critique=True)
    r = client.get("/api/mises-a-jour")
    lignes = [l for l in r.json() if l["version"] == v["version"]]
    assert lignes
    assert lignes[0]["critique"] is True
    assert "urgence" in str(lignes[0]).lower() or "critique" in str(lignes[0]).lower()


# ── #12 : secret et signature bruts jamais exposés ─────────────────

def test_secret_jamais_expose(client):
    v = _creer_version(client)
    charge = b"version-1.2.0-payload"
    signature = hmac.new(SECRET_TEST.encode(), charge, hashlib.sha256).hexdigest()
    corps = client.get("/api/mises-a-jour").text
    assert SECRET_TEST not in corps
    assert signature not in corps
    assert v["version"] in corps
