"""
Tests — Lot 5 : paiements, reçus, avoirs et remboursements (CDC V3 §7.5).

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
        "nom_commercial": "Lot5 Pay",
        "email_proprietaire": "lot5pay@test.com",
        "telephone_proprietaire": "+257-88888890",
    })
    cle = resp.json()["cle_entreprise"]
    client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Pay",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    }).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    cl = client.post("/api/clients", headers=h, json={
        "type_client": "particulier", "nom": "ClientPay", "postnom": "X",
    }).json()
    prest = client.post("/api/catalogue/prestations", headers=h, json={
        "nom": "Lavage pay",
    }).json()
    fac = client.post("/api/factures", headers=h, json={
        "client_id": cl["id"],
        "lignes": [{
            "prestation_id": prest["id"], "libelle": "Lavage complet",
            "prix_unitaire": 15000, "quantite": 1, "taux_taxe": 0,
        }],
        "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    }).json()
    client.post(f"/api/factures/{fac['id']}/valider", headers=h,
                json={"cle_idempotence": str(uuid.uuid4())})
    return h, fac["id"]


def _paiement(facture_id, montant=15000, **extra):
    data = {
        "facture_id": facture_id,
        "montant": montant,
        "devise": "BIF",
        "moyen": "ESPECES",
        "cle_idempotence": str(uuid.uuid4()),
    }
    data.update(extra)
    return data


def test_paiement_partiel_puis_complet(client, contexte):
    h, fid = contexte
    p1 = client.post("/api/paiements", headers=h,
                     json=_paiement(fid, 5000, est_acompte=True))
    assert p1.status_code == 201, p1.text
    assert p1.json()["est_acompte"] is True
    solde = client.get(f"/api/factures/{fid}/solde", headers=h).json()
    assert solde["solde"] == 10000
    fac = client.get(f"/api/factures/{fid}", headers=h).json()
    assert fac["statut"] == "PARTIELLEMENT_PAYEE"
    client.post("/api/paiements", headers=h, json=_paiement(fid, 10000))
    fac = client.get(f"/api/factures/{fid}", headers=h).json()
    assert fac["statut"] == "PAYEE"
    assert fac["solde"] == 0


def test_paiement_excedentaire_refuse(client, contexte):
    h, fid = contexte
    resp = client.post("/api/paiements", headers=h,
                       json=_paiement(fid, 20000))
    assert resp.status_code == 400
    paiements = client.get("/api/paiements", headers=h).json()
    assert len(paiements) == 0


def test_idempotence_paiement(client, contexte):
    h, fid = contexte
    cle = str(uuid.uuid4())
    payload = _paiement(fid, 15000, cle_idempotence=cle)
    r1 = client.post("/api/paiements", headers=h, json=payload)
    r2 = client.post("/api/paiements", headers=h, json=payload)
    assert r1.status_code == 201
    assert r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]
    assert len(client.get("/api/paiements", headers=h).json()) == 1


def test_conflit_idempotence_409(client, contexte):
    h, fid = contexte
    cle = str(uuid.uuid4())
    client.post("/api/paiements", headers=h,
                json=_paiement(fid, 15000, cle_idempotence=cle))
    # Le solde est maintenant 0 ; montant différent avec la même clé
    r = client.post("/api/paiements", headers=h,
                    json=_paiement(fid, 5000, cle_idempotence=cle))
    assert r.status_code == 409


def test_recu_genere(client, contexte):
    h, fid = contexte
    p = client.post("/api/paiements", headers=h,
                    json=_paiement(fid, 15000)).json()
    recu = client.get(f"/api/paiements/{p['id']}/recu", headers=h)
    assert recu.status_code == 200
    assert recu.json()["numero_recu"].startswith("REC-")
    assert "15000" in recu.json()["contenu_snapshot"]


def test_avoir_diminue_solde(client, contexte):
    h, fid = contexte
    client.post("/api/paiements", headers=h, json=_paiement(fid, 15000))
    avoir = client.post("/api/avoirs", headers=h, json={
        "facture_id": fid, "montant": 3000, "devise": "BIF",
        "motif": "Prestation non conforme",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert avoir.status_code == 201, avoir.text
    solde = client.get(f"/api/factures/{fid}/solde", headers=h).json()
    assert solde["montant_avoirs"] == 3000
    assert solde["solde"] == 3000
    # Un avoir seul ne marque pas la facture REMBOURSEE
    fac = client.get(f"/api/factures/{fid}", headers=h).json()
    assert fac["statut"] == "PAYEE"


def test_remboursement_met_a_jour_facture(client, contexte):
    h, fid = contexte
    p = client.post("/api/paiements", headers=h,
                    json=_paiement(fid, 15000)).json()
    client.post("/api/remboursements", headers=h, json={
        "paiement_id": p["id"], "montant": 15000, "devise": "BIF",
        "motif": "Annulation de la prestation",
        "cle_idempotence": str(uuid.uuid4()),
    })
    fac = client.get(f"/api/factures/{fid}", headers=h).json()
    assert fac["statut"] == "REMBOURSEE"
    assert fac["montant_paye"] == 0


def test_identifiant_malforme_refuse(client, contexte):
    h, _fid = contexte
    assert client.get("/api/factures/pas-un-uuid", headers=h).status_code == 422


def test_remboursement_ne_depasse_pas_paiement(client, contexte):
    h, fid = contexte
    p = client.post("/api/paiements", headers=h,
                    json=_paiement(fid, 15000)).json()
    r = client.post("/api/remboursements", headers=h, json={
        "paiement_id": p["id"], "montant": 20000, "devise": "BIF",
        "motif": "Erreur de saisie",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 400
    r = client.post("/api/remboursements", headers=h, json={
        "paiement_id": p["id"], "montant": 5000, "devise": "BIF",
        "motif": "Erreur de saisie",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 201, r.text


def test_paiement_refuse_si_solde_credit_client(client, contexte):
    h, fid = contexte
    client.post("/api/paiements", headers=h, json=_paiement(fid, 15000))
    client.post("/api/avoirs", headers=h, json={
        "facture_id": fid, "montant": 3000, "devise": "BIF",
        "motif": "Prestation non conforme",
        "cle_idempotence": str(uuid.uuid4()),
    })
    fac = client.get(f"/api/factures/{fid}", headers=h).json()
    assert fac["solde_credit_client"] is True
    r = client.post("/api/paiements", headers=h,
                    json=_paiement(fid, 1000))
    assert r.status_code == 400


def test_devise_differente_refusee(client, contexte):
    h, fid = contexte
    r = client.post("/api/paiements", headers=h,
                    json=_paiement(fid, 15000, devise="USD"))
    assert r.status_code == 400
