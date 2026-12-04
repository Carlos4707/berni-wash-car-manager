"""
Tests — Lot 7 : capacité après expiration et sécurité
(garanties 9 et 12 du PLAN_LOT7).

Écrits AVANT l'implémentation (TDD / RED).
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from server.core.database import CentralSessionLocal, central_engine
from server.main import app
from server.models.base import Base
from server.models.paiement_abonnement import (  # noqa: F401
    EvenementWebhook,
    PaiementAbonnement,
    ReconciliationAbonnement,
)
from server.models.registre import (
    Entreprise,
    Extension,
    Machine,
    Tenant,
)
from shared.enums import StatutAbonnement, StatutMachine

SECRET_TEST = "secret-webhook-de-test-uniquement"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _nettoyer_base(monkeypatch):
    from server.config import settings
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


def _entreprise_avec_machine(client, suffix):
    r = client.post("/api/saas/entreprise", json={
        "nom_commercial": f"Lot7Cap {suffix}",
        "email_proprietaire": f"lot7cap-{suffix}@test.com",
        "telephone_proprietaire": "+257-88888886",
        "forfait": "basic",
    })
    assert r.status_code == 201, r.text
    donnees = r.json()
    a = client.post("/api/saas/activate", json={
        "cle_entreprise": donnees["cle_entreprise"],
        "produit": "berni-wash",
        "identifiant_installation": f"INSTALL-{suffix}",
        "empreinte_materielle": f"empreinte-{suffix}",
    })
    assert a.status_code == 200, a.text
    return donnees


# ── #9 : extension expirée → avertissement, aucune révocation ───────

def test_extension_expiree_avertit_sans_revoquer(client):
    suffix = uuid.uuid4().hex[:8]
    e = _entreprise_avec_machine(client, suffix)
    db = CentralSessionLocal()
    try:
        en = db.query(Entreprise).filter(
            Entreprise.id == uuid.UUID(e["entreprise_id"]),
        ).first()
        db.add(Extension(
            entreprise_id=en.id,
            produit="berni-wash",
            machines_supplementaires=2,
            date_debut=datetime.now(UTC) - timedelta(days=40),
            date_echeance=datetime.now(UTC) - timedelta(days=1),
            statut=StatutAbonnement.EXPIRE,
        ))
        # L'extension expirée n'ajoute plus de capacité (Basic = 1).
        # On simule une 2e machine déjà activée avant l'expiration.
        tenant = db.query(Tenant).filter(
            Tenant.entreprise_id == en.id,
        ).first()
        db.add(Machine(
            entreprise_id=en.id,
            tenant_id=tenant.id,
            identifiant_installation=f"INSTALL-{suffix}-2",
            empreinte_materielle=f"empreinte-{suffix}-2",
            statut=StatutMachine.ACTIVE,
        ))
        db.commit()
    finally:
        db.close()

    r = client.post("/api/saas/verify", json={
        "cle_entreprise": e["cle_entreprise"],
        "produit": "berni-wash",
        "identifiant_installation": f"INSTALL-{suffix}",
        "empreinte_materielle": f"empreinte-{suffix}",
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert "avertissement" in data or "capacite" in str(data).lower()
    db = CentralSessionLocal()
    try:
        machine = db.query(Machine).filter(
            Machine.entreprise_id == uuid.UUID(e["entreprise_id"]),
        ).first()
        assert machine.statut == StatutMachine.ACTIVE
    finally:
        db.close()


# ── #12 : JWT requis sur les routes lot 7 ──────────────────────────

def test_jwt_requis_sur_routes_partage(client):
    for path in ("/api/regles-partage-commission",):
        assert client.get(path).status_code == 401, path
    assert client.post(
        "/api/commissions/" + str(uuid.uuid4()) + "/partager",
        json={"cle_idempotence": str(uuid.uuid4())},
    ).status_code == 401
