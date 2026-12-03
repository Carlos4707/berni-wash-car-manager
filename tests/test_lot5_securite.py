"""
Tests — Lot 5 : sécurité, permissions, isolation et audit.

Écrits AVANT l'implémentation (TDD / RED).
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from server.core.database import CentralSessionLocal, central_engine
from server.core.tenant_db import (
    dispose_all_tenant_engines,
    get_tenant_engine,
    get_tenant_session,
)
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


def _tenant(client, email, code="ADMIN", role="Administrateur"):
    resp = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Lot5 Sécurité",
        "email_proprietaire": email,
        "telephone_proprietaire": "+257-88888892",
    })
    cle = resp.json()["cle_entreprise"]
    client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Sec",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    }).json()["access_token"]
    return cle, {"Authorization": f"Bearer {token}"}


def _creer_employe(client, h, cle, code, role):
    r = client.post("/api/tenant/employes", headers=h, json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": code, "nom": role, "postnom": "Test",
            "mot_de_passe": "secret123", "role_nom": role,
        },
    })
    assert r.status_code == 201, r.text


def _token(client, cle, code):
    return client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": code,
        "mot_de_passe": "secret123",
    }).json()["access_token"]


def test_caissier_peut_payer_mais_pas_valider(client):
    cle, h_admin = _tenant(client, "sec1@test.com")
    _creer_employe(client, h_admin, cle, "CAISS1", "Caissier")
    h = {"Authorization": f"Bearer {_token(client, cle, 'CAISS1')}"}
    cl = client.post("/api/clients", headers=h_admin, json={
        "type_client": "particulier", "nom": "C", "postnom": "X",
    }).json()
    prest = client.post("/api/catalogue/prestations", headers=h_admin, json={
        "nom": "Prestation secu",
    }).json()
    fac = client.post("/api/factures", headers=h_admin, json={
        "client_id": cl["id"],
        "lignes": [{"prestation_id": prest["id"], "libelle": "Lavage",
                    "prix_unitaire": 10000, "quantite": 1, "taux_taxe": 0}],
        "devise": "BIF", "cle_idempotence": str(uuid.uuid4()),
    }).json()
    assert client.post(f"/api/factures/{fac['id']}/valider", headers=h,
                       json={"cle_idempotence": str(uuid.uuid4())}).status_code == 403
    # Validation par l'admin, puis paiement par le caissier
    client.post(f"/api/factures/{fac['id']}/valider", headers=h_admin,
                json={"cle_idempotence": str(uuid.uuid4())})
    r = client.post("/api/paiements", headers=h, json={
        "facture_id": fac["id"], "montant": 10000, "devise": "BIF",
        "moyen": "ESPECES", "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 201, r.text


def test_comptable_peut_valider_mais_pas_ouvrir_caisse(client):
    cle, h_admin = _tenant(client, "sec2@test.com")
    _creer_employe(client, h_admin, cle, "COMPT1", "Comptable")
    h = {"Authorization": f"Bearer {_token(client, cle, 'COMPT1')}"}
    r = client.post("/api/caisse/sessions", headers=h, json={
        "fonds_initial": 10000, "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 403
    cl = client.post("/api/clients", headers=h_admin, json={
        "type_client": "particulier", "nom": "C", "postnom": "X",
    }).json()
    fac = client.post("/api/factures", headers=h, json={
        "client_id": cl["id"],
        "lignes": [{"libelle": "Lavage", "prix_unitaire": 10000,
                    "quantite": 1, "taux_taxe": 0}],
        "devise": "BIF", "cle_idempotence": str(uuid.uuid4()),
    }).json()
    r = client.post(f"/api/factures/{fac['id']}/valider", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code == 200, r.text


def test_laveur_sans_acces_financier(client):
    cle, h_admin = _tenant(client, "sec3@test.com")
    _creer_employe(client, h_admin, cle, "LAV1", "Laveur")
    h = {"Authorization": f"Bearer {_token(client, cle, 'LAV1')}"}
    assert client.get("/api/factures", headers=h).status_code == 403
    assert client.get("/api/paiements", headers=h).status_code == 403
    assert client.get("/api/caisse/sessions", headers=h).status_code == 403


def test_caissier_ne_peut_pas_utiliser_caisse_dun_collegue(client):
    cle, h_admin = _tenant(client, "sec7@test.com")
    _creer_employe(client, h_admin, cle, "CAISS1", "Caissier")
    _creer_employe(client, h_admin, cle, "CAISS2", "Caissier")
    h1 = {"Authorization": f"Bearer {_token(client, cle, 'CAISS1')}"}
    h2 = {"Authorization": f"Bearer {_token(client, cle, 'CAISS2')}"}
    session = client.post("/api/caisse/sessions", headers=h1, json={
        "fonds_initial": 10000, "devise": "BIF",
        "cle_idempotence": str(uuid.uuid4()),
    }).json()
    r = client.post(f"/api/caisse/sessions/{session['id']}/depenses",
                    headers=h2, json={
                        "montant": 1000, "devise": "BIF",
                        "categorie": "Fournitures", "libelle": "Achat",
                        "justificatif_ref": "F-1",
                        "cle_idempotence": str(uuid.uuid4()),
                    })
    assert r.status_code == 403
    r = client.post(f"/api/caisse/sessions/{session['id']}/fermer",
                    headers=h2, json={
                        "solde_reel": 10000,
                        "cle_idempotence": str(uuid.uuid4()),
                    })
    assert r.status_code == 403


def test_isolation_deux_tenants(client):
    _, h_a = _tenant(client, "sec4a@test.com")
    _, h_b = _tenant(client, "sec4b@test.com")
    cl = client.post("/api/clients", headers=h_a, json={
        "type_client": "particulier", "nom": "A", "postnom": "X",
    }).json()
    fac = client.post("/api/factures", headers=h_a, json={
        "client_id": cl["id"],
        "lignes": [{"libelle": "Lavage", "prix_unitaire": 10000,
                    "quantite": 1, "taux_taxe": 0}],
        "devise": "BIF", "cle_idempotence": str(uuid.uuid4()),
    }).json()
    assert client.get(f"/api/factures/{fac['id']}", headers=h_b).status_code == 404


def test_journal_audit_opeation_financiere(client):
    _, h = _tenant(client, "sec5@test.com")
    cl = client.post("/api/clients", headers=h, json={
        "type_client": "particulier", "nom": "C", "postnom": "X",
    }).json()
    cle = str(uuid.uuid4())
    client.post("/api/factures", headers=h, json={
        "client_id": cl["id"],
        "lignes": [{"libelle": "Lavage", "prix_unitaire": 10000,
                    "quantite": 1, "taux_taxe": 0}],
        "devise": "BIF", "cle_idempotence": cle,
    })
    db = CentralSessionLocal()
    nom = db.query(Tenant).first().nom_base
    db.close()
    tdb = next(get_tenant_session(nom))
    from server.models.tenant_base import JournalAudit
    entrees = tdb.query(JournalAudit).filter(
        JournalAudit.correlation_id == cle
    ).all()
    assert len(entrees) == 1
    assert entrees[0].action == "CREATION_FACTURE"
    tdb.close()


def test_tables_commission_presentes_au_lot6(client):
    """Lot 5 : aucune table de commission n'était créée. Lot 6 : elles
    existent (décision validée) et aucune suppression n'est exposée."""
    _, _h = _tenant(client, "sec6@test.com")
    db = CentralSessionLocal()
    nom = db.query(Tenant).first().nom_base
    db.close()
    engine = get_tenant_engine(nom)
    from sqlalchemy import inspect
    tables = inspect(engine).get_table_names()
    attentes = {
        "regles_commission", "commissions", "historique_commissions",
        "ajustements_commission", "paiements_commission",
    }
    assert attentes <= set(tables)
    # Aucune route de suppression directe d'une commission calculée.
    assert not [
        r for r in client.app.routes
        if "commission" in getattr(r, "path", "")
        and "DELETE" in getattr(r, "methods", set())
    ]


def test_sans_jwt_refuse(client):
    for chemin in ("/api/factures", "/api/paiements", "/api/avoirs",
                   "/api/caisse/sessions", "/api/finances/rapport-caisse"):
        assert client.get(chemin).status_code == 401
