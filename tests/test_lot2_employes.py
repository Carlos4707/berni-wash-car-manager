"""
Tests unitaires — Lot 2 : Employés, rôles, authentification et audit.
"""

import pytest
from fastapi.testclient import TestClient

from server.core.database import CentralSessionLocal, central_engine
from server.core.tenant_db import dispose_all_tenant_engines, get_tenant_engine
from server.main import app
from server.models.base import Base
from server.models.registre import Tenant


@pytest.fixture(scope="module")
def client():
    """Client de test FastAPI."""
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _nettoyer_base():
    """Nettoie le registre et les bases tenant entre chaque test."""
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


def _bootstrap_admin(client, cle, code="ADMIN", mdp="secret123"):
    """Crée l'administrateur initial via le bootstrap (clé entreprise)."""
    resp = client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": code,
            "nom": "Admin",
            "postnom": "Principal",
            "mot_de_passe": mdp,
            "role_nom": "Administrateur",
        },
    })
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_creation_et_authentification_employe(client):
    """Teste le parcours complet : bootstrap → login → création employé (JWT)."""
    # 1. Créer une entreprise
    resp_ent = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Wash Employes",
        "email_proprietaire": "emp@test.com",
        "telephone_proprietaire": "+257-88888888",
        "forfait": "basic",
        "produit": "berni-wash",
    })
    assert resp_ent.status_code == 201
    cle = resp_ent.json()["cle_entreprise"]

    # 2. Bootstrap de l'administrateur
    admin = _bootstrap_admin(client, cle)
    assert admin["code_employe"] == "ADMIN"

    # 3. Connexion administrateur → JWT
    resp_login = client.post("/api/tenant/login", json={
        "cle_entreprise": cle,
        "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    })
    assert resp_login.status_code == 200
    token = resp_login.json()["access_token"]
    assert token

    # 4. Créer un employé avec le JWT
    headers = {"Authorization": f"Bearer {token}"}
    resp_emp = client.post("/api/tenant/employes", headers=headers, json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "EMP001",
            "nom": "Ndayishimiye",
            "postnom": "Jean",
            "mot_de_passe": "secret123",
            "email": "jean@wash.com",
            "telephone": "+257-79000000",
            "role_nom": "Caissier",
        },
    })
    assert resp_emp.status_code == 201, resp_emp.text
    assert resp_emp.json()["code_employe"] == "EMP001"

    # 5. Connexion échouée (mauvais mot de passe)
    resp_fail = client.post("/api/tenant/login", json={
        "cle_entreprise": cle,
        "code_employe": "EMP001",
        "mot_de_passe": "mauvais_mdp",
    })
    assert resp_fail.status_code == 401
