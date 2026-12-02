"""
Tests de régression — Corrections Phase A (sécurité, provisioning, quota).

Ces tests reproduisent les bugs identifiés dans l'analyse du 02/12/2026.
Ils doivent être RED avant implémentation des correctifs.
"""

import pytest
from fastapi.testclient import TestClient

from server.core.database import CentralSessionLocal, central_engine
from server.core.tenant_db import get_tenant_engine
from server.main import app
from server.models.base import Base
from server.models.registre import Tenant


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _nettoyer():
    """Nettoie le registre et les bases tenant entre chaque test."""
    Base.metadata.create_all(bind=central_engine)
    yield
    from server.core.tenant_db import dispose_all_tenant_engines
    db = CentralSessionLocal()
    try:
        tenants = db.query(Tenant).all()
        noms = [t.nom_base for t in tenants]
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.commit()
        for nom in noms:
            engine = get_tenant_engine(nom)
            with engine.begin() as conn:
                for table in reversed(
                    __import__("server.models.tenant_base", fromlist=["TenantBase"])
                    .TenantBase.metadata.sorted_tables
                ):
                    conn.execute(table.delete())
        dispose_all_tenant_engines()
    finally:
        db.close()


def _creer_entreprise(client, email="sec@test.com", forfait="standard"):
    resp = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Sec Wash",
        "email_proprietaire": email,
        "telephone_proprietaire": "+257-88888888",
        "forfait": forfait,
        "produit": "berni-wash",
    })
    assert resp.status_code == 201
    return resp.json()


def test_creation_employe_sans_jwt_est_refusee(client):
    """La clé seule ne doit pas permettre de créer un employé (CDC §2.3)."""
    data = _creer_entreprise(client)
    cle = data["cle_entreprise"]
    resp = client.post(
        f"/api/tenant/employes?cle_entreprise={cle}",
        json={
            "code_employe": "EMP001", "nom": "Test", "postnom": "User",
            "mot_de_passe": "secret123", "role_nom": "Laveur",
        },
    )
    assert resp.status_code in (401, 403), (
        "La création d'employé doit exiger un JWT, pas seulement la clé"
    )


def test_role_arbitraire_refuse(client):
    """Un rôle hors liste blanche doit être rejeté (anti élévation de privilèges)."""
    data = _creer_entreprise(client, "roles@test.com")
    cle = data["cle_entreprise"]
    # Bootstrap admis uniquement avec le rôle Administrateur
    resp = client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "A", "postnom": "B",
            "mot_de_passe": "secret123", "role_nom": "SuperAdminSecret",
        },
    })
    assert resp.status_code in (400, 422), "Un rôle inconnu doit être rejeté"


def test_login_inconnu_est_audite(client):
    """Un échec de login avec code inconnu doit être journalisé (anti-fraude)."""
    data = _creer_entreprise(client, "audit@test.com")
    from server.core.tenant_db import get_tenant_session
    from server.models.tenant_base import JournalAudit
    tenant = None
    db = CentralSessionLocal()
    try:
        tenant = db.query(Tenant).filter(
            Tenant.entreprise_id == data["entreprise_id"]
        ).first()
        nom_base = tenant.nom_base
    finally:
        db.close()
    client.post("/api/tenant/login", json={
        "cle_entreprise": data["cle_entreprise"],
        "code_employe": "INCONNU",
        "mot_de_passe": "nimportequoi",
    })
    tdb = next(get_tenant_session(nom_base))
    try:
        audits = tdb.query(JournalAudit).filter(
            JournalAudit.action == "LOGIN_ECHOUE"
        ).all()
        assert len(audits) >= 1, "L'échec de login inconnu doit être audité"
    finally:
        tdb.close()


def test_erreur_interne_pas_exposee(client):
    """Les exceptions internes ne doivent pas fuir dans detail (CDC §13)."""
    _creer_entreprise(client, "detail@test.com")
    resp = client.post("/api/tenant/login", json={
        "cle_entreprise": "cle-inexistante",
        "code_employe": "X", "mot_de_passe": "y",
    })
    assert resp.status_code == 401
    detail = resp.json().get("detail", "")
    assert "Traceback" not in detail and "File \"" not in detail


def test_secret_key_vide_refusee():
    """La config doit refuser une SECRET_KEY vide au démarrage."""
    from pydantic import ValidationError

    from server.config import Settings
    with pytest.raises(ValidationError):
        Settings(_env_file=None, secret_key="", db_password="test")
