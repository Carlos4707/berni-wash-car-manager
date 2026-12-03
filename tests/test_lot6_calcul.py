"""
Tests — Lot 6 : calcul des commissions (CDC V3 §7.4).

Écrits AVANT l'implémentation (TDD / RED).
Décisions gelées : base = LigneFacture.montant_ligne (TTC après remise),
commission pleine par laveur affecté, déclenchement par endpoint explicite.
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
    try:
        import server.models.commission  # noqa: F401 — tables lot 6
    except ModuleNotFoundError:
        pass  # RED : le module n'existe pas encore
    import server.models.finance  # noqa: F401 — tables lot 5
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
    """Retourne (headers JWT, client_id, prestation_id, admin_id, vehicule_id)."""
    resp = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Lot6 Wash",
        "email_proprietaire": "lot6@test.com",
        "telephone_proprietaire": "+257-88888882",
    })
    cle = resp.json()["cle_entreprise"]
    admin = client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Lot6",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    }).json()
    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    }).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    cli = client.post("/api/clients", headers=h, json={
        "type_client": "particulier", "nom": "Client6", "postnom": "X",
    }).json()
    cat = client.post("/api/catalogue/categories", headers=h, json={
        "nom": "Berline",
    }).json()
    veh = client.post("/api/clients/vehicules", headers=h, json={
        "client_id": cli["id"], "plaque": "LOT6-01", "categorie_id": cat["id"],
    }).json()
    prest = client.post("/api/catalogue/prestations", headers=h, json={
        "nom": "Lavage lot6",
    }).json()
    return h, cli["id"], prest["id"], admin["id"], veh["id"]


def _ordre(client, h, cli, prest, veh):
    o = client.post("/api/ordres", headers=h, json={
        "client_id": cli, "vehicule_id": veh,
        "services": [{
            "prestation_id": prest, "prix_unitaire": 15000, "quantite": 1,
        }],
    })
    assert o.status_code == 201, o.text
    return o.json()


def test_calcul_ordre_non_remis_refuse(client, contexte):
    """Aucun calcul ne doit être possible tant que l'ordre n'est pas REMIS."""
    h, cli, prest, _admin, veh = contexte
    ordre = _ordre(client, h, cli, prest, veh)
    r = client.post("/api/commissions/calculer", headers=h, json={
        "ordre_id": ordre["id"],
        "employe_id": _admin,
        "cle_idempotence": str(uuid.uuid4()),
    })
    # La route n'existe pas encore : RED attendu (404).
    # Une fois implémentée, un ordre non REMIS doit donner 400.
    assert r.status_code == 400, r.text
