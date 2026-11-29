"""
Tests unitaires — Lot 2 : Employés, rôles, authentification et audit.
"""

import pytest
from fastapi.testclient import TestClient

from server.core.database import CentralSessionLocal, central_engine
from server.main import app
from server.models.base import Base


@pytest.fixture(scope="module")
def client():
    """Client de test FastAPI."""
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _nettoyer_base():
    """Nettoie les tables du registre entre chaque test."""
    Base.metadata.create_all(bind=central_engine)
    yield
    db = CentralSessionLocal()
    try:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.commit()
    finally:
        db.close()


def test_creation_et_authentification_employe(client):
    """Teste la création d'un employé et sa connexion (JWT + audit)."""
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

    # 2. Créer un employé
    resp_emp = client.post(f"/api/tenant/employes?cle_entreprise={cle}", json={
        "code_employe": "EMP001",
        "nom": "Ndayishimiye",
        "postnom": "Jean",
        "mot_de_passe": "secret123",
        "email": "jean@wash.com",
        "telephone": "+257-79000000",
        "role_nom": "Caissier",
    })
    assert resp_emp.status_code == 201
    emp_data = resp_emp.json()
    assert emp_data["code_employe"] == "EMP001"
    assert emp_data["nom"] == "Ndayishimiye"

    # 3. Connexion réussie
    resp_login = client.post("/api/tenant/login", json={
        "cle_entreprise": cle,
        "code_employe": "EMP001",
        "mot_de_passe": "secret123",
    })
    assert resp_login.status_code == 200
    login_data = resp_login.json()
    assert login_data["succes"] is True
    assert login_data["access_token"] is not None
    assert login_data["employe"]["code_employe"] == "EMP001"

    # 4. Connexion échouée (mauvais mot de passe)
    resp_fail = client.post("/api/tenant/login", json={
        "cle_entreprise": cle,
        "code_employe": "EMP001",
        "mot_de_passe": "mauvais_mdp",
    })
    assert resp_fail.status_code == 401
