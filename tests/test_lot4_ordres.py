"""
Tests — Lot 4 : Ordres de lavage, affectations, états, historique,
ticket de dépôt et code à usage unique (CDC V3 §7.3).

Écrits AVANT l'implémentation (TDD / RED).
NOTE : le calcul financier des commissions est delibérément exclu
(CDC V3 §7.4 — décision encore ouverte).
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
def contexte(client):
    """Retourne (headers JWT, client_id, vehicule_id, prestation_id, categorie_id)."""
    resp = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Lot4 Wash",
        "email_proprietaire": "lot4@test.com",
        "telephone_proprietaire": "+257-88888888",
    })
    cle = resp.json()["cle_entreprise"]
    client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Lot4",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    }).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    cl = client.post("/api/clients", headers=h, json={
        "type_client": "particulier", "nom": "Client4", "postnom": "X",
    }).json()
    cat = client.post("/api/catalogue/categories", headers=h, json={
        "nom": "Berline",
    }).json()
    veh = client.post("/api/clients/vehicules", headers=h, json={
        "client_id": cl["id"], "plaque": "LOT4-01", "categorie_id": cat["id"],
    }).json()
    prest = client.post("/api/catalogue/prestations", headers=h, json={
        "nom": "Lavage complet",
    }).json()
    client.post("/api/catalogue/tarifs", headers=h, json={
        "prestation_id": prest["id"], "categorie_id": cat["id"],
        "prix": 15000, "devise": "BIF",
    })
    return h, cl["id"], veh["id"], prest["id"], cat["id"]


# ── Création d'ordre ───────────────────────────────────────────────

def test_creer_ordre_avec_services_et_prix_fige(client, contexte):
    h, cl, veh, prest, _cat = contexte
    resp = client.post("/api/ordres", headers=h, json={
        "client_id": cl, "vehicule_id": veh,
        "services": [{"prestation_id": prest, "prix_unitaire": 15000, "quantite": 1}],
        "observations": "Lavage complet",
    })
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["etat"] == "ARRIVE"
    assert data["numero_ordre"].startswith("ORD-")
    assert len(data["lignes"]) == 1
    assert data["lignes"][0]["prix_unitaire"] == 15000
    # Le prix est figé dans l'historique, pas relu depuis le tarif courant
    assert data["total"] == 15000


def test_ordre_genere_ticket_et_code_unique(client, contexte):
    h, cl, veh, prest, _cat = contexte
    r1 = client.post("/api/ordres", headers=h, json={
        "client_id": cl, "vehicule_id": veh,
        "services": [{"prestation_id": prest, "prix_unitaire": 15000}],
    }).json()
    r2 = client.post("/api/ordres", headers=h, json={
        "client_id": cl, "vehicule_id": veh,
        "services": [{"prestation_id": prest, "prix_unitaire": 15000}],
    }).json()
    assert r1["code_remise"] != r2["code_remise"]
    assert len(r1["code_remise"]) >= 8
    assert r1["ticket_depot"] is not None


# ── Transitions d'état ─────────────────────────────────────────────

def test_transition_etats_valide(client, contexte):
    h, cl, veh, prest, _cat = contexte
    ordre = client.post("/api/ordres", headers=h, json={
        "client_id": cl, "vehicule_id": veh,
        "services": [{"prestation_id": prest, "prix_unitaire": 15000}],
    }).json()
    oid = ordre["id"]
    sequence = [
        "EN_ATTENTE", "EN_COURS", "CONTROLE_QUALITE",
        "PRET_A_RECUPERER", "REMIS",
    ]
    for etat in sequence:
        resp = client.patch(f"/api/ordres/{oid}/etat", headers=h, json={"etat": etat})
        assert resp.status_code == 200, f"{etat}: {resp.text}"
        assert resp.json()["etat"] == etat


def test_transition_etat_invalide_refusee(client, contexte):
    h, cl, veh, prest, _cat = contexte
    ordre = client.post("/api/ordres", headers=h, json={
        "client_id": cl, "vehicule_id": veh,
        "services": [{"prestation_id": prest, "prix_unitaire": 15000}],
    }).json()
    # ARRIVE -> REMIS n'est pas autorisé directement
    resp = client.patch(f"/api/ordres/{ordre['id']}/etat", headers=h,
                        json={"etat": "REMIS"})
    assert resp.status_code == 400


def test_remise_necessite_code_unique(client, contexte):
    h, cl, veh, prest, _cat = contexte
    ordre = client.post("/api/ordres", headers=h, json={
        "client_id": cl, "vehicule_id": veh,
        "services": [{"prestation_id": prest, "prix_unitaire": 15000}],
    }).json()
    for etat in ("EN_ATTENTE", "EN_COURS", "CONTROLE_QUALITE", "PRET_A_RECUPERER"):
        client.patch(f"/api/ordres/{ordre['id']}/etat", headers=h, json={"etat": etat})
    resp = client.post(f"/api/ordres/{ordre['id']}/remise", headers=h,
                       json={"code_remise": "MAUVAIS"})
    assert resp.status_code == 400
    resp = client.post(f"/api/ordres/{ordre['id']}/remise", headers=h,
                       json={"code_remise": ordre["code_remise"]})
    assert resp.status_code == 200
    assert resp.json()["etat"] == "REMIS"
    # Le code à usage unique ne peut pas être réutilisé
    resp = client.post(f"/api/ordres/{ordre['id']}/remise", headers=h,
                       json={"code_remise": ordre["code_remise"]})
    assert resp.status_code == 400


def test_annulation_ordre(client, contexte):
    h, cl, veh, prest, _cat = contexte
    ordre = client.post("/api/ordres", headers=h, json={
        "client_id": cl, "vehicule_id": veh,
        "services": [{"prestation_id": prest, "prix_unitaire": 15000}],
    }).json()
    resp = client.patch(f"/api/ordres/{ordre['id']}/etat", headers=h,
                        json={"etat": "ANNULE", "motif": "Client parti"})
    assert resp.status_code == 200
    assert resp.json()["etat"] == "ANNULE"


# ── Affectations & historique ──────────────────────────────────────

def test_affecter_plusieurs_employes(client, contexte):
    h, cl, veh, prest, _cat = contexte
    from server.core.tenant_db import get_tenant_session
    db = CentralSessionLocal()
    t = db.query(Tenant).first()
    nom_base = t.nom_base
    db.close()
    tdb = next(get_tenant_session(nom_base))
    from server.models.tenant_base import Employe
    e1 = Employe(code_employe="LAV1", nom="Laveur", postnom="Un",
                 password_hash="x", actif=True)
    e2 = Employe(code_employe="LAV2", nom="Laveur", postnom="Deux",
                 password_hash="x", actif=True)
    tdb.add_all([e1, e2])
    tdb.commit()
    ids = [str(e1.id), str(e2.id)]
    tdb.close()

    ordre = client.post("/api/ordres", headers=h, json={
        "client_id": cl, "vehicule_id": veh,
        "services": [{"prestation_id": prest, "prix_unitaire": 15000}],
    }).json()
    resp = client.post(f"/api/ordres/{ordre['id']}/affectations", headers=h,
                       json={"employe_ids": ids})
    assert resp.status_code == 201, resp.text
    assert len(resp.json()["affectations"]) == 2


def test_historique_ordre_trace_transitions(client, contexte):
    h, cl, veh, prest, _cat = contexte
    ordre = client.post("/api/ordres", headers=h, json={
        "client_id": cl, "vehicule_id": veh,
        "services": [{"prestation_id": prest, "prix_unitaire": 15000}],
    }).json()
    client.patch(f"/api/ordres/{ordre['id']}/etat", headers=h,
                 json={"etat": "EN_ATTENTE"})
    client.patch(f"/api/ordres/{ordre['id']}/etat", headers=h,
                 json={"etat": "EN_COURS"})
    hist = client.get(f"/api/ordres/{ordre['id']}/historique", headers=h)
    assert hist.status_code == 200
    etats = [e["etat"] for e in hist.json()]
    assert etats == ["ARRIVE", "EN_ATTENTE", "EN_COURS"]


def test_sans_jwt_refuse(client, contexte):
    assert client.get("/api/ordres").status_code == 401
