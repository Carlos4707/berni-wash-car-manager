"""
Tests — Lot 7 : webhook AvadaPay (garanties 1, 2 et 11 du PLAN_LOT7).

Écrits AVANT l'implémentation (TDD / RED) :
la route /api/saas/webhooks/avadapay n'existe pas encore -> 404 attendu.

La signature est calculée avec un secret de test injecté par monkeypatch.
Aucun secret n'est codé en dur dans le code livré.
"""

import hashlib
import hmac
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from server.config import settings
from server.core.database import CentralSessionLocal, central_engine
from server.main import app
from server.models.base import Base
from server.models.registre import (  # noqa: F401 — tables centrales
    Abonnement,
    CleEntreprise,
    Entreprise,
    Extension,
    JournalActivation,
    Machine,
    Tenant,
)

SECRET_TEST = "secret-webhook-de-test-uniquement"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _nettoyer_base(monkeypatch):
    """Isole chaque test et injecte le secret de test."""
    monkeypatch.setattr(settings, "avadapay_webhook_secret", SECRET_TEST, raising=False)
    Base.metadata.create_all(bind=central_engine)
    yield
    db = CentralSessionLocal()
    try:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.commit()
    finally:
        db.close()


@pytest.fixture
def reference_entreprise(client):
    """Crée une entreprise et retourne son id comme référence AvadaPay."""
    r = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Lot7 Wash",
        "email_proprietaire": "lot7@test.com",
        "telephone_proprietaire": "+257-88888884",
    })
    assert r.status_code == 201, r.text
    return r.json()["entreprise_id"]


def _signer(charge: dict, secret: str = SECRET_TEST) -> str:
    """Calcule la signature HMAC-SHA256 d'une charge JSON."""
    corps = json.dumps(charge, separators=(",", ":"), sort_keys=True).encode()
    return hmac.new(secret.encode(), corps, hashlib.sha256).hexdigest()


def _charge(evenement_id: str | None = None, reference: str = "REF-TEST-001") -> dict:
    return {
        "evenement_id": evenement_id or str(uuid.uuid4()),
        "type": "paiement.confirme",
        "reference": reference,
        "montant": 15000,
        "devise": "BIF",
        "statut": "CONFIRME",
    }


def _envoyer(client, charge: dict, signature: str | None = None, secret: str = SECRET_TEST):
    sig = signature if signature is not None else _signer(charge, secret)
    return client.post(
        "/api/saas/webhooks/avadapay",
        content=json.dumps(charge, separators=(",", ":"), sort_keys=True),
        headers={
            "Content-Type": "application/json",
            "X-AvadaPay-Signature": sig,
        },
    )


# ── #1 : signature invalide rejetée ─────────────────────────────────

def test_signature_invalide_refusee(client, reference_entreprise):
    """Un webhook signé avec un mauvais secret doit être rejeté."""
    charge = _charge(reference=reference_entreprise)
    r = _envoyer(client, charge, secret="mauvais-secret")
    assert r.status_code in (400, 401), r.text


# ── #2 : idempotence par identifiant d'événement ────────────────────

def test_double_webhook_idempotent(client, reference_entreprise):
    """Deux réceptions du même événement ne créent qu'un seul paiement."""
    charge = _charge(reference=reference_entreprise)
    r1 = _envoyer(client, charge)
    assert r1.status_code in (200, 201), r1.text
    r2 = _envoyer(client, charge)
    assert r2.status_code in (200, 201), r2.text
    # Le second appel est une réponse idempotente, pas une seconde création.
    assert r1.json().get("idempotent") is False
    assert r2.json().get("idempotent") is True


# ── #11 : aucun secret dans les réponses ────────────────────────────

def test_secret_jamais_expose(client, reference_entreprise):
    """Ni le secret ni la référence ne doivent apparaître dans la réponse."""
    charge = _charge(reference=reference_entreprise)
    r = _envoyer(client, charge)
    corps = r.text
    assert SECRET_TEST not in corps
    assert charge["reference"] not in corps
