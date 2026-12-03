"""
Tests de régression — corrections avant le lot 6.

Ces tests reproduisent des défauts identifiés lors de la revue du lot 5
(voir docs/PLAN_LOT5_FINANCES.md, « Limites connues après revue »).
Ils sont écrits AVANT les correctifs (TDD / RED).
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
        "nom_commercial": "Correctifs Wash",
        "email_proprietaire": "corr@test.com",
        "telephone_proprietaire": "+257-88888880",
    })
    cle = resp.json()["cle_entreprise"]
    client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Corr",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    }).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    prest = client.post("/api/catalogue/prestations", headers=h, json={
        "nom": "Lavage Correction",
    }).json()
    cli = client.post("/api/clients", headers=h, json={
        "type_client": "particulier", "nom": "Client", "postnom": "Test",
    }).json()
    return h, cli["id"], prest["id"]


def _facture(client, h, cli, prest, montant=15000):
    r = client.post("/api/factures", headers=h, json={
        "client_id": cli,
        "devise": "BIF",
        "lignes": [{
            "prestation_id": prest, "libelle": "Lavage complet",
            "prix_unitaire": montant, "quantite": 1, "taux_taxe": 0,
        }],
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 201, r.text
    fid = r.json()["id"]
    client.post(f"/api/factures/{fid}/valider", headers=h, json={
        "cle_idempotence": str(uuid.uuid4()),
    })
    return fid


def _paiement(client, h, fid, montant):
    return client.post("/api/paiements", headers=h, json={
        "facture_id": fid, "montant": montant, "devise": "BIF",
        "moyen": "ESPECES",
        "cle_idempotence": str(uuid.uuid4()),
    })


# ── Correctif 1 : remboursement ne doit pas effacer un solde créditeur ──


def test_remboursement_preserve_solde_credit_client(client, contexte):
    """Un avoir puis un remboursement total ne doivent pas effacer le crédit dû."""
    h, cli, prest = contexte
    fid = _facture(client, h, cli, prest)
    p = _paiement(client, h, fid, 15000).json()
    # Un avoir de 3000 crée un solde créditeur de 3000.
    client.post("/api/avoirs", headers=h, json={
        "facture_id": fid, "montant": 3000, "devise": "BIF",
        "motif": "Prestation non conforme",
        "cle_idempotence": str(uuid.uuid4()),
    })
    avant = client.get(f"/api/factures/{fid}", headers=h).json()
    assert avant["solde_credit_client"] is True
    assert avant["solde"] == 3000

    # Remboursement total du paiement : la facture passe REMBOURSEE mais le
    # crédit de 3000 dû au client doit rester tracé.
    client.post("/api/remboursements", headers=h, json={
        "paiement_id": p["id"], "montant": 15000, "devise": "BIF",
        "motif": "Annulation",
        "cle_idempotence": str(uuid.uuid4()),
    })
    apres = client.get(f"/api/factures/{fid}", headers=h).json()
    assert apres["statut"] == "REMBOURSEE"
    assert apres["montant_avoirs"] == 3000
    assert apres["solde_credit_client"] is True, (
        "Le remboursement a effacé le solde créditeur créé par l'avoir"
    )
    assert apres["solde"] == 3000


# ── Correctif 2 : journaliser le vrai état précédent lors d'un paiement ──


def test_historique_paiement_etat_avant_reel(client, contexte):
    """L'historique doit enregistrer l'état réel avant paiement, pas 'PAIEMENT'."""
    h, cli, prest = contexte
    fid = _facture(client, h, cli, prest)
    _paiement(client, h, fid, 5000)
    hist = client.get(f"/api/factures/{fid}/historique", headers=h).json()
    etats_avant = [e["etat_avant"] for e in hist]
    assert "PAIEMENT" not in etats_avant
    assert "VALIDEE" in etats_avant


# ── Correctif 3 : GET /factures charge les lignes sans N+1 ──


def test_factures_liste_contient_les_lignes(client, contexte):
    """La liste des factures doit inclure les lignes (chargement groupé)."""
    h, cli, prest = contexte
    fid = _facture(client, h, cli, prest)
    liste = client.get("/api/factures", headers=h).json()
    fac = next(f for f in liste if f["id"] == fid)
    assert len(fac["lignes"]) == 1
    assert fac["lignes"][0]["libelle"] == "Lavage complet"


# ── Correctif 4 : service centralisé de transaction ──


def test_transaction_centralisee_est_importable():
    """La logique de transaction ne doit plus être dupliquée dans les routers."""
    from server.services.finance import transaction
    assert callable(transaction)
