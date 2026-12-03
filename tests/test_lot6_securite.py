"""
Tests — Lot 6 : sécurité des commissions (garanties #31 à #35 du
PLAN_LOT6_COMMISSIONS) : permissions, JWT, isolation tenant, journal
d'audit et validation des identifiants.

Réutilise les fixtures ``client``, ``_nettoyer`` et ``contexte`` de
``test_lot6_calcul``.
"""

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lot6_fixtures import _nettoyer, client, contexte  # noqa: F401
from test_lot6_cycle import (
    _calculer,
    _facture,
    _ordre_remis,
    _regle_generale,
)


def _nom_base_depuis_contexte(contexte):
    """Retrouve le nom de base du tenant du JWT courant."""
    import jwt as pyjwt

    from server.config import settings
    from server.core.database import CentralSessionLocal
    from server.models.registre import Tenant

    h, *_ = contexte
    token = h["Authorization"].split(" ", 1)[1]
    decoded = pyjwt.decode(token, settings.secret_key, algorithms=["HS256"])
    db = CentralSessionLocal()
    try:
        tenant = db.query(Tenant).filter(Tenant.id == decoded["tenant_id"]).first()
        assert tenant is not None
        return tenant.nom_base
    finally:
        db.close()


def _creer_employe(client, h, cle, code, role_nom):
    """Crée un employé via /api/tenant/employes et retourne (id, headers)."""
    r = client.post("/api/tenant/employes", headers=h, json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": code, "nom": role_nom, "postnom": "Test",
            "mot_de_passe": "secret123", "role_nom": role_nom,
        },
    })
    assert r.status_code == 201, r.text
    eid = r.json()["id"]
    tok = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": code,
        "mot_de_passe": "secret123",
    }).json()["access_token"]
    return eid, {"Authorization": f"Bearer {tok}"}


def _cle_depuis_contexte(client, contexte):
    """Retrouve la clé entreprise du tenant du JWT courant."""
    import jwt as pyjwt

    from server.config import settings
    from server.core.database import CentralSessionLocal
    from server.models.registre import CleEntreprise, StatutCle, Tenant

    h, *_ = contexte
    token = h["Authorization"].split(" ", 1)[1]
    decoded = pyjwt.decode(token, settings.secret_key, algorithms=["HS256"])
    db = CentralSessionLocal()
    try:
        tenant = db.query(Tenant).filter(Tenant.id == decoded["tenant_id"]).first()
        assert tenant is not None, "Tenant du jeton introuvable"
        cle = db.query(CleEntreprise).filter(
            CleEntreprise.entreprise_id == tenant.entreprise_id,
            CleEntreprise.statut == StatutCle.ACTIVE,
        ).first()
        assert cle is not None, "Aucune clé entreprise active trouvée"
        return cle.cle
    finally:
        db.close()


# ── #31 : Comptable peut tout faire ──────────────────────────────────

def test_comptable_peut_approuver(client, contexte):
    h, cli, prest, admin, veh = contexte
    cle = _cle_depuis_contexte(client, contexte)
    _comptable_id, hc = _creer_employe(client, h, cle, "COMPTA", "Comptable")
    _regle_generale(client, h)
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    c = _calculer(client, h, ordre, admin).json()[0]
    # Création règle et calcul avec le Comptable
    r = client.post("/api/regles-commission", headers=hc, json={
        "portee": "INDIVIDUELLE", "employe_id": admin, "taux": 5,
        "cle_idempotence": str(uuid.uuid4()),
    })
    # Une règle générale active existe déjà : portée différente → 201 attendu
    assert r.status_code in (201, 200), r.text
    # Cycle complet avec le Comptable
    assert client.post(f"/api/commissions/{c['id']}/soumettre", headers=hc,
                       json={"cle_idempotence": str(uuid.uuid4())}).status_code == 200
    r = client.post(f"/api/commissions/{c['id']}/approuver", headers=hc,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code == 200, r.text
    assert r.json()["etat"] == "APPROUVEE"
    r = client.post(f"/api/commissions/{c['id']}/payer", headers=hc, json={
        "montant": 1500, "devise": "BIF", "moyen": "ESPECES",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 200, r.text


# ── #32 : Caissier lit seulement, Laveur sans accès ──────────────────

def test_caissier_lecture_seule(client, contexte):
    h, cli, prest, admin, veh = contexte
    cle = _cle_depuis_contexte(client, contexte)
    _, hc = _creer_employe(client, h, cle, "CAISSE", "Caissier")
    _regle_generale(client, h)
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    c = _calculer(client, h, ordre, admin).json()[0]

    # Lecture autorisée
    assert client.get("/api/commissions", headers=hc).status_code == 200
    assert client.get(f"/api/commissions/{c['id']}", headers=hc).status_code == 200

    # Écriture interdite
    r = client.post("/api/regles-commission", headers=hc, json={
        "portee": "GENERALE", "taux": 3,
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 403, r.text
    r = client.post(f"/api/commissions/{c['id']}/soumettre", headers=hc,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code == 403, r.text


def test_laveur_sans_acces(client, contexte):
    h, cli, prest, admin, veh = contexte
    cle = _cle_depuis_contexte(client, contexte)
    _, hl = _creer_employe(client, h, cle, "LAVEUR", "Laveur")
    _regle_generale(client, h)
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    c = _calculer(client, h, ordre, admin).json()[0]

    assert client.get("/api/commissions", headers=hl).status_code == 403
    assert client.get(f"/api/commissions/{c['id']}", headers=hl).status_code == 403
    assert client.post(f"/api/commissions/{c['id']}/soumettre", headers=hl,
                       json={"cle_idempotence": str(uuid.uuid4())}).status_code == 403


# ── #33 : JWT requis ─────────────────────────────────────────────────

def test_sans_jwt_refuse(client, contexte):
    for path in (
        "/api/regles-commission", "/api/commissions",
        "/api/finances/commissions",
    ):
        assert client.get(path).status_code == 401, path
    assert client.post("/api/commissions/calculer", json={}).status_code == 401


# ── #34 : isolation entre deux tenants ───────────────────────────────

def test_isolation_deux_tenants(client, contexte):
    """Un employé du tenant A ne voit pas les commissions du tenant B."""
    h1, cli1, prest1, admin1, veh1 = contexte
    _regle_generale(client, h1)
    ordre1 = _ordre_remis(client, h1, cli1, prest1, veh1)
    _facture(client, h1, cli1, prest1, ordre1)
    c1 = _calculer(client, h1, ordre1, admin1).json()[0]

    # Deuxième entreprise (tenant B)
    r = client.post("/api/saas/entreprise", json={
        "nom_commercial": "Lot6 Other",
        "email_proprietaire": "lot6b@test.com",
        "telephone_proprietaire": "+257-88888883",
    })
    cle2 = r.json()["cle_entreprise"]
    client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle2,
        "employe": {
            "code_employe": "ADMIN2", "nom": "Admin2", "postnom": "B",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    tok2 = client.post("/api/tenant/login", json={
        "cle_entreprise": cle2, "code_employe": "ADMIN2",
        "mot_de_passe": "secret123",
    }).json()["access_token"]
    h2 = {"Authorization": f"Bearer {tok2}"}

    # Aucune commission visible depuis le tenant B
    assert client.get("/api/commissions", headers=h2).json() == []
    assert client.get(f"/api/commissions/{c1['id']}", headers=h2).status_code == 404


# ── #35 : journal d'audit avec correlation_id ────────────────────────

def test_journal_audit_commission(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h)
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    cle = str(uuid.uuid4())
    r = client.post("/api/commissions/calculer", headers=h, json={
        "ordre_id": ordre["id"], "employe_id": admin, "cle_idempotence": cle,
    })
    assert r.status_code == 201, r.text

    from server.core.tenant_db import get_tenant_session
    from server.models.tenant_base import JournalAudit
    nom = _nom_base_depuis_contexte(contexte)
    tdb = next(get_tenant_session(nom))
    try:
        audit = tdb.query(JournalAudit).filter(
            JournalAudit.action == "CALCUL_COMMISSION",
        ).order_by(JournalAudit.date_heure.desc()).first()
        assert audit is not None
        assert audit.correlation_id == cle
        assert audit.objet == "commissions"
        assert audit.resultat == "SUCCES"
    finally:
        tdb.close()


# ── #37 : path params malformés ──────────────────────────────────────

def test_uuid_malforme_422(client, contexte):
    h, *_ = contexte
    for path in (
        "/api/commissions/pas-un-uuid",
        "/api/commissions/pas-un-uuid/historique",
    ):
        r = client.get(path, headers=h)
        assert r.status_code == 422, (path, r.text)
    r = client.post("/api/commissions/pas-un-uuid/soumettre", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code == 422, r.text
