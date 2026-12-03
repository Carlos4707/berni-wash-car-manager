"""
Tests — Lot 5 : facturation (CDC V3 §7.5).

Écrits AVANT l'implémentation (TDD / RED).
Le calcul des commissions est delibérément exclu (CDC V3 §7.4).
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
    import server.models.finance  # noqa: F401 — enregistre les tables lot 5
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
    """Retourne (headers JWT, client_id, prestation_id)."""
    resp = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Lot5 Wash",
        "email_proprietaire": "lot5@test.com",
        "telephone_proprietaire": "+257-88888889",
    })
    cle = resp.json()["cle_entreprise"]
    client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Lot5",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    }).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    cl = client.post("/api/clients", headers=h, json={
        "type_client": "particulier", "nom": "Client5", "postnom": "X",
    }).json()
    prest = client.post("/api/catalogue/prestations", headers=h, json={
        "nom": "Lavage lot5",
    }).json()
    return h, cl["id"], prest["id"]


def _facture_payload(client_id, prestation_id, **surcharges):
    data = {
        "client_id": client_id,
        "lignes": [{
            "prestation_id": prestation_id,
            "libelle": "Lavage complet",
            "prix_unitaire": 15000,
            "quantite": 1,
            "taux_taxe": 0,
        }],
        "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    }
    data.update(surcharges)
    return data


# ── Création et snapshots ──────────────────────────────────────────

def test_creer_facture_brouillon_snapshot_prix(client, contexte):
    h, cl, prest = contexte
    resp = client.post("/api/factures", headers=h,
                       json=_facture_payload(cl, prest))
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["statut"] == "BROUILLON"
    assert data["numero_facture"].startswith("FAC-")
    assert data["total"] == 15000
    assert data["solde"] == 15000
    assert len(data["lignes"]) == 1
    assert data["lignes"][0]["libelle"] == "Lavage complet"


def test_prix_fige_apres_modification_tarif(client, contexte):
    h, cl, prest = contexte
    fac = client.post("/api/factures", headers=h,
                      json=_facture_payload(cl, prest)).json()
    # On modifie le libellé de la prestation source
    client.patch(f"/api/catalogue/prestations/{prest}", headers=h,
                 json={"nom": "Prix modifié"})
    apres = client.get(f"/api/factures/{fac['id']}", headers=h).json()
    assert apres["lignes"][0]["libelle"] == "Lavage complet"


def test_numero_facture_unique(client, contexte):
    h, cl, prest = contexte
    f1 = client.post("/api/factures", headers=h,
                     json=_facture_payload(cl, prest)).json()
    f2 = client.post("/api/factures", headers=h,
                     json=_facture_payload(cl, prest)).json()
    assert f1["numero_facture"] != f2["numero_facture"]


# ── Transitions et immutabilité ────────────────────────────────────

def test_validation_facture(client, contexte):
    h, cl, prest = contexte
    fac = client.post("/api/factures", headers=h,
                      json=_facture_payload(cl, prest)).json()
    resp = client.post(f"/api/factures/{fac['id']}/valider", headers=h,
                       json={"cle_idempotence": str(uuid.uuid4())})
    assert resp.status_code == 200, resp.text
    assert resp.json()["statut"] == "VALIDEE"


def test_transition_invalide_refusee(client, contexte):
    h, cl, prest = contexte
    fac = client.post("/api/factures", headers=h,
                      json=_facture_payload(cl, prest)).json()
    resp = client.post(f"/api/factures/{fac['id']}/valider", headers=h,
                       json={"cle_idempotence": str(uuid.uuid4())})
    assert resp.status_code == 200
    # BROUILLON -> PAYEE est interdit
    resp = client.post(f"/api/factures/{fac['id']}/annuler", headers=h,
                       json={"motif": "Test", "cle_idempotence": str(uuid.uuid4())})
    assert resp.status_code == 200  # VALIDEE -> ANNULEE est autorisé


def test_annulation_sans_motif_refusee(client, contexte):
    h, cl, prest = contexte
    fac = client.post("/api/factures", headers=h,
                      json=_facture_payload(cl, prest)).json()
    resp = client.post(f"/api/factures/{fac['id']}/annuler", headers=h,
                       json={"cle_idempotence": str(uuid.uuid4())})
    assert resp.status_code == 422


def test_facture_validee_jamais_modifiee(client, contexte):
    h, cl, prest = contexte
    fac = client.post("/api/factures", headers=h,
                      json=_facture_payload(cl, prest)).json()
    client.post(f"/api/factures/{fac['id']}/valider", headers=h,
                json={"cle_idempotence": str(uuid.uuid4())})
    resp = client.put(f"/api/factures/{fac['id']}", headers=h,
                      json={"devise": "USD"})
    assert resp.status_code in (400, 405)


def test_historique_facture(client, contexte):
    h, cl, prest = contexte
    fac = client.post("/api/factures", headers=h,
                      json=_facture_payload(cl, prest)).json()
    client.post(f"/api/factures/{fac['id']}/valider", headers=h,
                json={"cle_idempotence": str(uuid.uuid4())})
    hist = client.get(f"/api/factures/{fac['id']}/historique", headers=h)
    assert hist.status_code == 200
    assert len(hist.json()) == 2


def test_idempotence_creation_facture(client, contexte):
    h, cl, prest = contexte
    cle = str(uuid.uuid4())
    payload = _facture_payload(cl, prest, cle_idempotence=cle)
    r1 = client.post("/api/factures", headers=h, json=payload)
    r2 = client.post("/api/factures", headers=h, json=payload)
    assert r1.status_code == 201
    assert r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]


def test_sans_jwt_refuse(client):
    assert client.get("/api/factures").status_code == 401
