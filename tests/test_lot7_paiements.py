"""
Tests — Lot 7 : paiements, renouvellement et réconciliation
(garanties 3, 4, 5 et 10 du PLAN_LOT7).

Écrits AVANT l'implémentation (TDD / RED) :
les services /api/saas/paiements, /api/saas/renouvellement-auto et
/api/saas/reconciliation n'existent pas encore -> 404 attendu.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from server.core.database import CentralSessionLocal, central_engine
from server.main import app
from server.models.base import Base
from server.models.paiement_abonnement import (  # noqa: F401 — tables lot 7
    EvenementWebhook,
    PaiementAbonnement,
    ReconciliationAbonnement,
)
from server.models.registre import (  # noqa: F401 — tables centrales
    Abonnement,
    CleEntreprise,
    Entreprise,
    Extension,
    JournalActivation,
    Machine,
    Tenant,
)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _nettoyer_base():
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
def entreprise(client):
    r = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Lot7 Pay",
        "email_proprietaire": "lot7pay@test.com",
        "telephone_proprietaire": "+257-88888885",
        "forfait": "standard",
    })
    assert r.status_code == 201, r.text
    return r.json()


def _abonnement(entreprise):
    db = CentralSessionLocal()
    try:
        return db.query(Abonnement).filter(
            Abonnement.entreprise_id == uuid.UUID(entreprise["entreprise_id"]),
        ).first()
    finally:
        db.close()


def _extensions(entreprise):
    db = CentralSessionLocal()
    try:
        return db.query(Extension).filter(
            Extension.entreprise_id == uuid.UUID(entreprise["entreprise_id"]),
        ).all()
    finally:
        db.close()


# ── #3 : paiement non confirmé ne renouvelle pas ───────────────────

def test_paiement_en_attente_ne_renouvelle_pas(client, entreprise):
    abo = _abonnement(entreprise)
    avant = abo.date_echeance
    r = client.post("/api/saas/paiements", json={
        "entreprise_id": entreprise["entreprise_id"],
        "achat_type": "abonnement",
        "achat_id": str(abo.id),
        "montant": 15000,
        "devise": "BIF",
        "moyen": "ESPECES",
        "statut": "en_attente",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code in (200, 201), r.text
    db = CentralSessionLocal()
    try:
        db.expire_all()
        apres = db.get(Abonnement, abo.id).date_echeance
    finally:
        db.close()
    assert apres == avant


# ── #4 : renouvellement n'affecte pas une autre extension ──────────

def test_renouvellement_independant_des_extensions(client, entreprise):
    abo = _abonnement(entreprise)
    db = CentralSessionLocal()
    try:
        ext = Extension(
            entreprise_id=uuid.UUID(entreprise["entreprise_id"]),
            produit=abo.produit,
            machines_supplementaires=2,
            date_debut=datetime.now(UTC),
            date_echeance=datetime.now(UTC) + timedelta(days=30),
        )
        db.add(ext)
        db.commit()
        echeance_ext_avant = ext.date_echeance
        ext_id = ext.id
    finally:
        db.close()

    r = client.post("/api/saas/paiements", json={
        "entreprise_id": entreprise["entreprise_id"],
        "achat_type": "abonnement",
        "achat_id": str(abo.id),
        "montant": 15000,
        "devise": "BIF",
        "moyen": "ESPECES",
        "statut": "confirme",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code in (200, 201), r.text

    db = CentralSessionLocal()
    try:
        db.expire_all()
        apres_abo = db.get(Abonnement, abo.id).date_echeance
        apres_ext = db.get(Extension, ext_id).date_echeance
    finally:
        db.close()
    assert apres_abo > abo.date_echeance
    assert apres_ext == echeance_ext_avant


# ── #5 : réconciliation sépare les devises ─────────────────────────

def test_reconciliation_separe_les_devises(client, entreprise):
    r = client.get(
        "/api/saas/reconciliation",
        params={"entreprise_id": entreprise["entreprise_id"]},
    )
    assert r.status_code == 200, r.text
    devises = [ligne["devise"] for ligne in r.json()]
    assert len(devises) == len(set(devises))


# ── #10 : consentement explicite pour le renouvellement auto ──────

def test_renouvellement_auto_exige_consentement(client, entreprise):
    abo = _abonnement(entreprise)
    r = client.post("/api/saas/renouvellement-auto", json={
        "achat_type": "abonnement",
        "achat_id": str(abo.id),
        "automatique": True,
        "consentement": False,
    })
    assert r.status_code == 422, r.text
    db = CentralSessionLocal()
    try:
        db.expire_all()
        assert db.get(Abonnement, abo.id).renouvellement_auto is False
    finally:
        db.close()

    r = client.post("/api/saas/renouvellement-auto", json={
        "achat_type": "abonnement",
        "achat_id": str(abo.id),
        "automatique": True,
        "consentement": True,
    })
    assert r.status_code in (200, 201), r.text
    db = CentralSessionLocal()
    try:
        db.expire_all()
        assert db.get(Abonnement, abo.id).renouvellement_auto is True
    finally:
        db.close()
