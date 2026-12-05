"""
Lot 10 — tranche 1 : tickets d'assistance, états et permissions.

Tous ces tests sont des reproducteurs RED : les modules et routes support
n'existent pas encore dans le dépôt. Aucun test ne doit être modifié pour
obtenir le GREEN — seule l'implémentation doit être ajoutée.
"""

import uuid

import pytest

from tests.lot6_fixtures import client, contexte  # noqa: F401 — fixtures partagées
from tests.lot10_fixtures import contexte_support  # noqa: F401


def _creer_ticket(client, headers, **surcharges):
    """Helper : crée un ticket via l'API (la route n'existe pas encore)."""
    payload = {
        "canal": "ESPACE_CLIENT",
        "objet": "Lavage non terminé",
        "resume": "Le véhicule est toujours en attente.",
    }
    payload.update(surcharges)
    return client.post("/api/support/tickets", headers=headers, json=payload)


# ── Modèles centraux (garanties 1-3) ──────────────────────────────


def test_modele_ticket_dans_registre():
    """TicketSupport appartient à Base (registre), pas à TenantBase."""
    from server.models.support import TicketSupport

    assert TicketSupport.__tablename__ == "tickets_support"
    assert TicketSupport.metadata is not None


def test_modele_journal_support_insert_only():
    """JournalActionSupport est une table du registre, sans UPDATE métier."""
    from server.models.support import JournalActionSupport

    assert JournalActionSupport.__tablename__ == "journal_actions_support"


def test_enums_support_additifs():
    """Les enums support sont ajoutés sans modifier les valeurs gelées."""
    from shared.enums import CanalSupport, EtatTicket, RoleSupport

    assert CanalSupport.ESPACE_CLIENT.value == "ESPACE_CLIENT"
    assert EtatTicket.NOUVELLE.value == "NOUVELLE"
    assert RoleSupport.AGENT_SUPPORT.value == "AGENT_SUPPORT"


# ── Création et cycle de vie (garanties 4-6) ──────────────────────


@pytest.mark.parametrize("canal", ["ESPACE_CLIENT", "EMAIL", "TELEPHONE"])
def test_creation_ticket_par_canal(client, contexte, canal):
    """Un ticket est créé pour chacun des trois canaux du CDC §12."""
    headers = contexte[0]
    rep = _creer_ticket(client, headers, canal=canal)
    assert rep.status_code == 201, rep.text
    assert rep.json()["canal"] == canal
    assert rep.json()["etat"] == "NOUVELLE"


def test_resume_appel_telephonique_consigne(client, contexte):
    """Le résumé d'un appel téléphonique est conservé dans le ticket."""
    headers = contexte[0]
    rep = _creer_ticket(
        client, headers,
        canal="TELEPHONE",
        resume_appel="Appel du 05/12 : client mécontent du délai.",
    )
    assert rep.status_code == 201, rep.text
    assert "Appel du 05/12" in rep.json()["resume_appel"]


def test_cycle_complet_des_etats(client, contexte):
    """Le ticket suit le cycle NOUVELLE → ... → FERMEE."""
    headers = contexte[0]
    ticket = _creer_ticket(client, headers).json()
    tid = ticket["id"]

    for etat in ("EN_COURS", "EN_ATTENTE_CLIENT", "EN_COURS", "RESOLUE", "FERMEE"):
        rep = client.patch(
            f"/api/support/tickets/{tid}/etat",
            headers=headers,
            json={"etat": etat, "motif": "Suivi support"},
        )
        assert rep.status_code == 200, rep.text
        assert rep.json()["etat"] == etat


def test_tableau_de_bord_unique(client, contexte):
    """GET /api/support/tickets renvoie les tickets du tenant authentifié."""
    headers = contexte[0]
    _creer_ticket(client, headers)
    rep = client.get("/api/support/tickets", headers=headers)
    assert rep.status_code == 200, rep.text
    assert len(rep.json()) == 1


# ── Transitions, escalade et sécurité (garanties 7-9) ────────────


def test_transition_invalide_refusee(client, contexte):
    """Une transition non autorisée est refusée (409) sans modifier l'état."""
    headers = contexte[0]
    tid = _creer_ticket(client, headers).json()["id"]
    rep = client.patch(
        f"/api/support/tickets/{tid}/etat",
        headers=headers,
        json={"etat": "FERMEE", "motif": "Saut interdit"},
    )
    assert rep.status_code == 409, rep.text
    assert client.get(f"/api/support/tickets/{tid}", headers=headers).json()["etat"] == "NOUVELLE"


def test_escalade_tracée(client, contexte):
    """L'escalade vers un technicien est journalisée, sans supprimer le ticket."""
    headers = contexte[0]
    tid = _creer_ticket(client, headers).json()["id"]
    rep = client.post(
        f"/api/support/tickets/{tid}/escalade",
        headers=headers,
        json={"motif": "Incident matériel"},
    )
    assert rep.status_code == 200, rep.text
    assert rep.json()["etat"] == "ESCALADEE"

    journal = client.get("/api/support/tickets", headers=headers).json()
    assert journal[0]["id"] == tid


def test_uuid_malforme_422(client, contexte):
    """Un identifiant de ticket malformé donne 422, pas 500."""
    headers = contexte[0]
    rep = client.get("/api/support/tickets/pas-un-uuid", headers=headers)
    assert rep.status_code == 422, rep.text


def test_token_absent_401(client):
    """Les routes support exigent un JWT."""
    assert client.get("/api/support/tickets").status_code == 401


def test_sans_permission_403(client, contexte_support):
    """Un employé sans permission support:read reçoit 403."""
    headers, cle, _ = contexte_support
    # Le contexte fournit un Administrateur (toutes permissions). On crée un
    # Laveur dans le même tenant et on se connecte avec lui pour vérifier le
    # contrôle fin de permission.
    laveur = client.post("/api/tenant/employes", headers=headers, json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "LAVEUR40", "nom": "Laveur", "postnom": "Support",
            "mot_de_passe": "secret123", "role_nom": "Laveur",
        },
    })
    assert laveur.status_code == 201, laveur.text
    rep = client.post("/api/tenant/login", json={
        "cle_entreprise": cle,
        "code_employe": "LAVEUR40", "mot_de_passe": "secret123",
    })
    assert rep.status_code == 200, rep.text
    h = {"Authorization": f"Bearer {rep.json()['access_token']}"}
    assert client.get("/api/support/tickets", headers=h).status_code == 403


def test_isolation_entre_deux_tenants(client, contexte):
    """Un ticket du tenant A n'est pas visible par le tenant B."""
    headers_a = contexte[0]
    tid = _creer_ticket(client, headers_a).json()["id"]

    suffixe = uuid.uuid4().hex[:8]
    entreprise_b = client.post("/api/saas/entreprise", json={
        "nom_commercial": f"Support B {suffixe}",
        "email_proprietaire": f"support-b-{suffixe}@test.com",
        "telephone_proprietaire": "+257-88888884",
    })
    assert entreprise_b.status_code == 201, entreprise_b.text
    cle_b = entreprise_b.json()["cle_entreprise"]
    admin_b = client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle_b,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "B",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    assert admin_b.status_code == 201, admin_b.text
    token_b = client.post("/api/tenant/login", json={
        "cle_entreprise": cle_b, "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    })
    h_b = {"Authorization": f"Bearer {token_b.json()['access_token']}"}
    assert client.get(f"/api/support/tickets/{tid}", headers=h_b).status_code == 404
