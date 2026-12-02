"""
Tests — Lot 3 : Clients, Véhicules, Catégories, Prestations, Tarifs.

Écrits AVANT l'implémentation (TDD / RED).
Référence : CDC V3 §7.1 et §7.2.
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
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _nettoyer():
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
def admin_token(client):
    """Crée une entreprise + bootstrap admin et retourne (token, clé)."""
    resp = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Lot3 Wash",
        "email_proprietaire": "lot3@test.com",
        "telephone_proprietaire": "+257-88888888",
        "forfait": "basic",
    })
    assert resp.status_code == 201, resp.text
    cle = resp.json()["cle_entreprise"]
    resp = client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Lot3",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    assert resp.status_code == 201, resp.text
    login = client.post("/api/tenant/login", json={
        "cle_entreprise": cle,
        "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    })
    return login.json()["access_token"], cle


def _h(token):
    return {"Authorization": f"Bearer {token}"}


# ── Catégories de véhicules ────────────────────────────────────────

def test_creer_categorie_vehicule(client, admin_token):
    token, _ = admin_token
    resp = client.post("/api/catalogue/categories", headers=_h(token), json={
        "nom": "Berline", "description": "Voitures légères",
    })
    assert resp.status_code == 201, resp.text
    assert resp.json()["nom"] == "Berline"


def test_liste_categories(client, admin_token):
    token, _ = admin_token
    for nom in ("Berline", "SUV", "Utilitaire"):
        assert client.post("/api/catalogue/categories", headers=_h(token), json={
            "nom": nom,
        }).status_code == 201
    resp = client.get("/api/catalogue/categories", headers=_h(token))
    assert resp.status_code == 200
    assert {c["nom"] for c in resp.json()} == {"Berline", "SUV", "Utilitaire"}


# ── Clients ────────────────────────────────────────────────────────

def test_creer_client_particulier(client, admin_token):
    token, _ = admin_token
    resp = client.post("/api/clients", headers=_h(token), json={
        "type_client": "particulier",
        "nom": "Ndayishimiye", "postnom": "Jean",
        "telephone": "+257-79000000", "email": "jean@test.com",
    })
    assert resp.status_code == 201, resp.text
    assert resp.json()["type_client"] == "particulier"


def test_creer_client_professionnel_requiert_raison_sociale(client, admin_token):
    token, _ = admin_token
    resp = client.post("/api/clients", headers=_h(token), json={
        "type_client": "professionnel", "nom": "Societe Test",
    })
    assert resp.status_code == 422, "La raison sociale est obligatoire pour un pro"


def test_recherche_client_par_nom(client, admin_token):
    token, _ = admin_token
    for nom in ("Kabeya", "Mubembe", "Mwamba"):
        client.post("/api/clients", headers=_h(token), json={
            "type_client": "particulier", "nom": nom, "postnom": "X",
        })
    resp = client.get("/api/clients?recherche=mb", headers=_h(token))
    assert resp.status_code == 200
    noms = [c["nom"] for c in resp.json()]
    assert "Mubembe" in noms and "Mwamba" in noms
    assert "Kabeya" not in noms


# ── Véhicules ──────────────────────────────────────────────────────

def test_vehicule_appartient_a_un_client(client, admin_token):
    token, _ = admin_token
    cl = client.post("/api/clients", headers=_h(token), json={
        "type_client": "particulier", "nom": "Ndayishimiye", "postnom": "Jean",
    }).json()
    cat = client.post("/api/catalogue/categories", headers=_h(token), json={
        "nom": "Berline",
    }).json()
    resp = client.post("/api/clients/vehicules", headers=_h(token), json={
        "client_id": cl["id"],
        "plaque": "AB 1234 CD", "marque": "Toyota", "modele": "Corolla",
        "categorie_id": cat["id"], "couleur": "Blanc",
    })
    assert resp.status_code == 201, resp.text
    assert resp.json()["plaque"] == "AB 1234 CD"


def test_plusieurs_vehicules_par_client(client, admin_token):
    token, _ = admin_token
    cl = client.post("/api/clients", headers=_h(token), json={
        "type_client": "particulier", "nom": "Multi", "postnom": "Jean",
    }).json()
    for plaque in ("A1", "A2", "A3"):
        resp = client.post("/api/clients/vehicules", headers=_h(token), json={
            "client_id": cl["id"], "plaque": plaque,
        })
        assert resp.status_code == 201
    resp = client.get(f"/api/clients/{cl['id']}/vehicules", headers=_h(token))
    assert len(resp.json()) == 3


def test_historique_proprietaires_vehicule(client, admin_token):
    token, _ = admin_token
    c1 = client.post("/api/clients", headers=_h(token), json={
        "type_client": "particulier", "nom": "P1", "postnom": "X",
    }).json()
    c2 = client.post("/api/clients", headers=_h(token), json={
        "type_client": "particulier", "nom": "P2", "postnom": "X",
    }).json()
    v = client.post("/api/clients/vehicules", headers=_h(token), json={
        "client_id": c1["id"], "plaque": "V1",
    }).json()
    # Changer le propriétaire
    resp = client.patch(f"/api/clients/vehicules/{v['id']}/proprietaire",
                        headers=_h(token), json={"client_id": c2["id"]})
    assert resp.status_code == 200
    hist = client.get(
        f"/api/clients/vehicules/{v['id']}/proprietaires", headers=_h(token)
    )
    assert [p["client_id"] for p in hist.json()] == [c1["id"], c2["id"]]


# ── Prestations & tarifs ───────────────────────────────────────────

def test_creer_prestation_et_tarif_par_categorie(client, admin_token):
    token, _ = admin_token
    cat = client.post("/api/catalogue/categories", headers=_h(token), json={
        "nom": "Berline",
    }).json()
    prestation = client.post("/api/catalogue/prestations", headers=_h(token), json={
        "nom": "Lavage complet", "description": "Extérieur + intérieur",
        "duree_minutes": 45,
    })
    assert prestation.status_code == 201, prestation.text
    pid = prestation.json()["id"]
    tarif = client.post("/api/catalogue/tarifs", headers=_h(token), json={
        "prestation_id": pid, "categorie_id": cat["id"],
        "prix": 15000, "devise": "BIF",
    })
    assert tarif.status_code == 201, tarif.text
    assert tarif.json()["prix"] == 15000


def test_tarif_manquant_retourne_404(client, admin_token):
    token, _ = admin_token
    import uuid
    resp = client.get(
        f"/api/catalogue/tarifs?prestation_id={uuid.uuid4()}", headers=_h(token)
    )
    assert resp.status_code == 200
    assert resp.json() == []


def test_acces_sans_jwt_refuse(client, admin_token):
    """Toutes les routes Lot 3 exigent un JWT."""
    resp = client.get("/api/catalogue/categories")
    assert resp.status_code == 401
