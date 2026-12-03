"""
Tests — Lot 5 : caisse et finances (CDC V3 §7.6).

Écrits AVANT l'implémentation (TDD / RED).
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from server.core.database import CentralSessionLocal, central_engine
from server.core.tenant_db import dispose_all_tenant_engines, get_tenant_engine
from server.main import app
from server.models.base import Base
from server.models.registre import Tenant


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _nettoyer():
    import server.models.finance  # noqa: F401
    Base.metadata.create_all(bind=central_engine)
    yield
    db = CentralSessionLocal()
    noms = []
    try:
        noms = [t.nom_base for t in db.query(Tenant).all()]
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.commit()
    finally:
        db.close()
    if noms:
        from server.models.tenant_base import TenantBase
        for nom in noms:
            engine = get_tenant_engine(nom)
            with engine.begin() as conn:
                for table in reversed(TenantBase.metadata.sorted_tables):
                    conn.execute(table.delete())
    dispose_all_tenant_engines()


@pytest.fixture
def contexte(client):
    resp = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Lot5 Caisse",
        "email_proprietaire": "lot5caisse@test.com",
        "telephone_proprietaire": "+257-88888891",
    })
    cle = resp.json()["cle_entreprise"]
    client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Caisse",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    }).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_ouverture_session_fonds_initial(client, contexte):
    h = contexte
    r = client.post("/api/caisse/sessions", headers=h, json={
        "fonds_initial": 50000, "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 201, r.text
    assert r.json()["statut"] == "OUVERTE"
    assert r.json()["numero_session"].startswith("CAI-")
    active = client.get("/api/caisse/session-active", headers=h)
    assert active.status_code == 200
    assert active.json()["fonds_initial"] == 50000


def test_deux_sessions_ouvertes_refusees(client, contexte):
    h = contexte
    payload = {"fonds_initial": 10000, "devise": "BIF",
               "cle_idempotence": str(uuid.uuid4())}
    assert client.post("/api/caisse/sessions", headers=h, json=payload).status_code == 201
    payload["cle_idempotence"] = str(uuid.uuid4())
    r = client.post("/api/caisse/sessions", headers=h, json=payload)
    assert r.status_code == 409


def test_depense_avec_justificatif(client, contexte):
    h = contexte
    session = client.post("/api/caisse/sessions", headers=h, json={
        "fonds_initial": 50000, "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    }).json()
    dep = client.post(f"/api/caisse/sessions/{session['id']}/depenses", headers=h, json={
        "montant": 5000, "devise": "BIF", "categorie": "Fournitures",
        "libelle": "Achat savon", "justificatif_ref": "FACT-123",
        "justificatif_type": "FACTURE",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert dep.status_code == 201, dep.text
    assert dep.json()["justificatif_ref"] == "FACT-123"


def test_depense_sans_justificatif_refusee(client, contexte):
    h = contexte
    session = client.post("/api/caisse/sessions", headers=h, json={
        "fonds_initial": 50000, "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    }).json()
    r = client.post(f"/api/caisse/sessions/{session['id']}/depenses", headers=h, json={
        "montant": 5000, "devise": "BIF", "categorie": "Fournitures",
        "libelle": "Achat savon", "justificatif_ref": "",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 422


def test_fermeture_avec_ecart(client, contexte):
    h = contexte
    session = client.post("/api/caisse/sessions", headers=h, json={
        "fonds_initial": 50000, "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    }).json()
    r = client.post(f"/api/caisse/sessions/{session['id']}/fermer", headers=h, json={
        "solde_reel": 49500, "motif_ecart": "Petite monnaie manquante",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["statut"] == "FERMEE"
    assert data["solde_theorique"] == 50000
    assert data["solde_reel"] == 49500
    assert data["ecart"] == -500


def test_fermeture_ecart_sans_motif_refusee(client, contexte):
    h = contexte
    session = client.post("/api/caisse/sessions", headers=h, json={
        "fonds_initial": 50000, "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    }).json()
    r = client.post(f"/api/caisse/sessions/{session['id']}/fermer", headers=h, json={
        "solde_reel": 49000,
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 400


def test_solde_theorique_apres_depense(client, contexte):
    h = contexte
    session = client.post("/api/caisse/sessions", headers=h, json={
        "fonds_initial": 50000, "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    }).json()
    client.post(f"/api/caisse/sessions/{session['id']}/depenses", headers=h, json={
        "montant": 5000, "devise": "BIF", "categorie": "Fournitures",
        "libelle": "Achat savon", "justificatif_ref": "FACT-1",
        "cle_idempotence": str(uuid.uuid4()),
    })
    fermee = client.post(f"/api/caisse/sessions/{session['id']}/fermer", headers=h, json={
        "solde_reel": 45000, "cle_idempotence": str(uuid.uuid4()),
    }).json()
    assert fermee["solde_theorique"] == 45000


def test_rapport_groupe_par_devise(client, contexte):
    h = contexte
    client.post("/api/caisse/sessions", headers=h, json={
        "fonds_initial": 50000, "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    })
    rapport = client.get("/api/finances/rapport-caisse", headers=h)
    assert rapport.status_code == 200, rapport.text
    lignes = rapport.json()
    assert len(lignes) == 1
    assert lignes[0]["devise"] == "BIF"
    assert lignes[0]["fonds_initial"] == 50000


def test_idempotence_ouverture(client, contexte):
    h = contexte
    cle = str(uuid.uuid4())
    payload = {"fonds_initial": 10000, "devise": "BIF",
               "cle_idempotence": cle}
    r1 = client.post("/api/caisse/sessions", headers=h, json=payload)
    r2 = client.post("/api/caisse/sessions", headers=h, json=payload)
    assert r1.status_code == 201
    assert r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]


def test_sans_jwt_refuse(client):
    assert client.get("/api/caisse/sessions").status_code == 401
