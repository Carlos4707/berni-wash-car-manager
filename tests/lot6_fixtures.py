"""
Fixtures partagées pour les tests Lot 6 (regles / cycle / securite).

Variante robuste des fixtures de ``test_lot6_calcul`` : les engines tenant
sont libérés et les tables vidées en fin de test afin d'éviter les sessions
périmées (``ObjectDeletedError``) et les tenants orphelins entre deux tests.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from server.core.database import CentralSessionLocal, central_engine
from server.core.tenant_db import dispose_all_tenant_engines, get_tenant_engine
from server.main import app
from server.models.base import Base
from server.models.registre import Tenant


@pytest.fixture(scope="module")
def client():
    """Client sans lifespan : évite le ``central_engine.dispose()`` de
    ``shutdown`` qui rend le registre central inconsistent entre tests."""
    c = TestClient(app)
    yield c
    c.close()


def _nettoyer_registre_et_tenants():
    import server.models.commission
    import server.models.finance  # noqa: F401 — tables lot 5
    from server.models.tenant_base import TenantBase

    Base.metadata.create_all(bind=central_engine)

    db = CentralSessionLocal()
    noms = []
    try:
        noms = [t.nom_base for t in db.query(Tenant).all()]
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.commit()
    finally:
        db.close()

    for nom in noms:
        engine = get_tenant_engine(nom)
        with engine.begin() as conn:
            # Les tables finance/commission ajoutent des FK vers les tables
            # métier : TRUNCATE ... CASCADE garantit un nettoyage complet
            # quel que soit l'ordre des dépendances.
            noms_tables = ", ".join(
                f'"{t.name}"' for t in TenantBase.metadata.sorted_tables
            )
            conn.execute(
                text(f"TRUNCATE TABLE {noms_tables} RESTART IDENTITY CASCADE")
            )

    dispose_all_tenant_engines()


@pytest.fixture(autouse=True)
def _nettoyer():
    # Nettoyage en fin de test uniquement (pattern lot 5) ; les engines
    # sont libérés AVANT la suppression des lignes pour éviter les sessions
    # périmées (ObjectDeletedError).
    yield
    dispose_all_tenant_engines()
    _nettoyer_registre_et_tenants()
    dispose_all_tenant_engines()


@pytest.fixture
def contexte(client):
    """Retourne (headers JWT, client_id, prestation_id, admin_id, vehicule_id)."""
    suffixe = uuid.uuid4().hex[:8]
    resp = client.post("/api/saas/entreprise", json={
        "nom_commercial": f"Lot6 Wash {suffixe}",
        "email_proprietaire": f"lot6-{suffixe}@test.com",
        "telephone_proprietaire": "+257-88888882",
    })
    assert resp.status_code == 201, resp.text
    cle = resp.json()["cle_entreprise"]
    admin = client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Lot6",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    assert admin.status_code == 201, admin.text
    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    })
    assert token.status_code == 200, token.text
    h = {"Authorization": f"Bearer {token.json()['access_token']}"}
    cli = client.post("/api/clients", headers=h, json={
        "type_client": "particulier", "nom": "Client6", "postnom": "X",
    })
    assert cli.status_code == 201, cli.text
    cat = client.post("/api/catalogue/categories", headers=h, json={
        "nom": "Berline",
    })
    assert cat.status_code == 201, cat.text
    veh = client.post("/api/clients/vehicules", headers=h, json={
        "client_id": cli.json()["id"], "plaque": "LOT6-01",
        "categorie_id": cat.json()["id"],
    })
    assert veh.status_code == 201, veh.text
    prest = client.post("/api/catalogue/prestations", headers=h, json={
        "nom": "Lavage lot6",
    })
    assert prest.status_code == 201, prest.text
    return h, cli.json()["id"], prest.json()["id"], admin.json()["id"], veh.json()["id"]
