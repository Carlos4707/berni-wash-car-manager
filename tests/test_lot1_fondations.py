"""
Tests d'isolation et d'intégrité — Lot 1.

Ces tests vérifient :
1. Le provisionnement idempotent d'une entreprise
2. L'activation de machine avec contrôle de quota
3. La vérification de machine
4. L'isolation entre deux entreprises (tenants distincts)
5. Les cas d'erreur (clé invalide, quota dépassé, etc.)

IMPORTANT : Ces tests nécessitent une base PostgreSQL locale.
Ils utilisent l'API FastAPI via TestClient (pas de réseau).
"""


import pytest
from fastapi.testclient import TestClient

from server.config import settings
from server.core.database import CentralSessionLocal, central_engine
from server.main import app
from server.models.base import Base
from server.models.registre import (  # noqa: F401
    Abonnement,
    CleEntreprise,
    Entreprise,
    Extension,
    JournalActivation,
    Machine,
    Tenant,
)

# ══════════════════════════════════════════════════════════════════
#  Fixtures
# ══════════════════════════════════════════════════════════════════

@pytest.fixture(scope="module")
def client():
    """Client de test FastAPI."""
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _nettoyer_base():
    """Nettoie les tables du registre entre chaque test.

    Les tables sont recréées à chaque test pour garantir l'isolation.
    """
    Base.metadata.create_all(bind=central_engine)
    yield
    # Nettoyage dans l'ordre inverse des dépendances FK
    db = CentralSessionLocal()
    try:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.commit()
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════

def _creer_entreprise(client, nom: str, email: str, forfait: str = "basic"):
    """Helper : crée une entreprise via l'API."""
    return client.post("/api/saas/entreprise", json={
        "nom_commercial": nom,
        "email_proprietaire": email,
        "telephone_proprietaire": "+257-12345678",
        "forfait": forfait,
        "produit": "berni-wash",
    })


def _activer_machine(client, cle: str, install_id: str, empreinte: str, nom: str | None = None):
    """Helper : active une machine via l'API."""
    payload = {
        "cle_entreprise": cle,
        "produit": "berni-wash",
        "identifiant_installation": install_id,
        "empreinte_materielle": empreinte,
    }
    if nom:
        payload["nom_poste"] = nom
    return client.post("/api/saas/activate", json=payload)


def _verifier_machine(client, cle: str, install_id: str, empreinte: str):
    """Helper : vérifie une machine via l'API."""
    return client.post("/api/saas/verify", json={
        "cle_entreprise": cle,
        "produit": "berni-wash",
        "identifiant_installation": install_id,
        "empreinte_materielle": empreinte,
    })


# ══════════════════════════════════════════════════════════════════
#  Tests de santé
# ══════════════════════════════════════════════════════════════════

class TestHealth:
    """Tests du endpoint de santé."""

    def test_health_check(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["app"] == settings.app_name


# ══════════════════════════════════════════════════════════════════
#  Tests de provisionnement
# ══════════════════════════════════════════════════════════════════

class TestProvisionnement:
    """Tests du provisionnement d'entreprise (CDC V3 §3.1)."""

    def test_creer_entreprise_basic(self, client):
        """Création d'une entreprise avec forfait Basic."""
        response = _creer_entreprise(
            client, "Car Wash Buja", "carwash@test.com",
        )
        assert response.status_code == 201
        data = response.json()
        assert data["succes"] is True
        assert data["entreprise_id"] is not None
        assert data["cle_entreprise"] is not None
        assert data["tenant_id"] is not None
        assert data["etat_provisionnement"] == "pret"
        assert data["forfait"] == "basic"
        assert data["machines_autorisees"] == 1

    def test_creer_entreprise_standard(self, client):
        """Création avec forfait Standard (3 machines)."""
        response = _creer_entreprise(
            client, "Wash Pro", "washpro@test.com", "standard",
        )
        assert response.status_code == 201
        data = response.json()
        assert data["machines_autorisees"] == 3

    def test_provisionnement_idempotent(self, client):
        """Le provisionnement avec le même email est idempotent."""
        resp1 = _creer_entreprise(client, "Test Co", "test@test.com")
        resp2 = _creer_entreprise(client, "Test Co", "test@test.com")

        data1 = resp1.json()
        data2 = resp2.json()

        assert data1["entreprise_id"] == data2["entreprise_id"]
        assert data1["cle_entreprise"] == data2["cle_entreprise"]


# ══════════════════════════════════════════════════════════════════
#  Tests d'activation de machine
# ══════════════════════════════════════════════════════════════════

class TestActivation:
    """Tests d'activation de machine (CDC V3 §3.3)."""

    def test_activation_reussie(self, client):
        """Activation normale d'une machine."""
        # Créer l'entreprise
        resp = _creer_entreprise(client, "Active Co", "active@test.com")
        cle = resp.json()["cle_entreprise"]

        # Activer une machine
        resp = _activer_machine(
            client, cle, "install-001", "empreinte-hw-001", "Poste Accueil",
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["succes"] is True
        assert data["machine_id"] is not None
        assert data["entreprise_nom"] == "Active Co"
        assert data["machines_actives"] == 1

    def test_activation_idempotente(self, client):
        """Réactiver la même machine est idempotent."""
        resp = _creer_entreprise(client, "Idemp Co", "idemp@test.com")
        cle = resp.json()["cle_entreprise"]

        resp1 = _activer_machine(client, cle, "install-X", "empreinte-X")
        resp2 = _activer_machine(client, cle, "install-X", "empreinte-X")

        assert resp1.json()["machine_id"] == resp2.json()["machine_id"]

    def test_quota_basic_depasse(self, client):
        """Un forfait Basic ne permet qu'une seule machine."""
        resp = _creer_entreprise(client, "Quota Co", "quota@test.com")
        cle = resp.json()["cle_entreprise"]

        # Première machine OK
        resp1 = _activer_machine(client, cle, "install-A", "empreinte-A")
        assert resp1.json()["succes"] is True

        # Deuxième machine refusée
        resp2 = _activer_machine(client, cle, "install-B", "empreinte-B")
        assert resp2.json()["succes"] is False
        assert "quota" in resp2.json()["message"].lower()

    def test_cle_invalide(self, client):
        """Une clé inexistante est rejetée."""
        resp = _activer_machine(
            client, "cle-bidon-inexistante-12345678", "install-Z", "empreinte-Z",
        )
        assert resp.json()["succes"] is False

    def test_empreinte_differente(self, client):
        """Même installation, empreinte différente → refusé."""
        resp = _creer_entreprise(client, "HW Co", "hw@test.com")
        cle = resp.json()["cle_entreprise"]

        _activer_machine(client, cle, "install-HW", "empreinte-orig")
        resp2 = _activer_machine(client, cle, "install-HW", "empreinte-autre")
        assert resp2.json()["succes"] is False


# ══════════════════════════════════════════════════════════════════
#  Tests de vérification de machine
# ══════════════════════════════════════════════════════════════════

class TestVerification:
    """Tests de vérification de machine (CDC V3 §3.2)."""

    def test_verification_reussie(self, client):
        """Vérification d'une machine active."""
        resp = _creer_entreprise(client, "Verif Co", "verif@test.com")
        cle = resp.json()["cle_entreprise"]
        _activer_machine(client, cle, "install-V", "empreinte-V")

        resp = _verifier_machine(client, cle, "install-V", "empreinte-V")
        data = resp.json()
        assert data["valide"] is True
        assert data["jours_restants"] is not None

    def test_verification_machine_inconnue(self, client):
        """Machine non enregistrée → invalide."""
        resp = _creer_entreprise(client, "Unknown Co", "unknown@test.com")
        cle = resp.json()["cle_entreprise"]

        resp = _verifier_machine(client, cle, "install-fantome", "empreinte-X")
        assert resp.json()["valide"] is False

    def test_verification_empreinte_incorrecte(self, client):
        """Empreinte matérielle incohérente → refusé."""
        resp = _creer_entreprise(client, "Bad HW", "badhw@test.com")
        cle = resp.json()["cle_entreprise"]
        _activer_machine(client, cle, "install-BH", "empreinte-correcte")

        resp = _verifier_machine(client, cle, "install-BH", "empreinte-fausse")
        assert resp.json()["valide"] is False


# ══════════════════════════════════════════════════════════════════
#  Tests d'isolation entre entreprises
# ══════════════════════════════════════════════════════════════════

class TestIsolation:
    """
    Tests d'isolation multi-tenant (CDC V3 §2.3).

    Vérifie que deux entreprises ne partagent aucune donnée
    et ne peuvent pas interagir entre elles.
    """

    def test_deux_entreprises_independantes(self, client):
        """Deux entreprises ont des tenants et clés distincts."""
        resp_a = _creer_entreprise(client, "Entreprise A", "a@test.com")
        resp_b = _creer_entreprise(client, "Entreprise B", "b@test.com")

        data_a = resp_a.json()
        data_b = resp_b.json()

        # IDs différents
        assert data_a["entreprise_id"] != data_b["entreprise_id"]
        assert data_a["tenant_id"] != data_b["tenant_id"]
        assert data_a["cle_entreprise"] != data_b["cle_entreprise"]

    def test_cle_a_ne_active_pas_chez_b(self, client):
        """La clé de l'entreprise A ne peut pas activer chez B."""
        resp_a = _creer_entreprise(client, "Iso A", "iso_a@test.com")
        _creer_entreprise(client, "Iso B", "iso_b@test.com")

        cle_a = resp_a.json()["cle_entreprise"]

        # Activer une machine avec la clé de A
        resp = _activer_machine(client, cle_a, "install-iso", "empreinte-iso")
        assert resp.json()["succes"] is True

        # La machine est liée à A, pas à B
        assert resp.json()["entreprise_nom"] == "Iso A"

    def test_quota_independant_par_entreprise(self, client):
        """Les quotas sont indépendants entre entreprises."""
        resp_a = _creer_entreprise(
            client, "Quota A", "qa@test.com", "basic",
        )
        resp_b = _creer_entreprise(
            client, "Quota B", "qb@test.com", "standard",
        )

        cle_a = resp_a.json()["cle_entreprise"]
        cle_b = resp_b.json()["cle_entreprise"]

        # A peut activer 1 machine (basic)
        resp1 = _activer_machine(client, cle_a, "a-inst-1", "a-hw-1")
        assert resp1.json()["succes"] is True
        resp2 = _activer_machine(client, cle_a, "a-inst-2", "a-hw-2")
        assert resp2.json()["succes"] is False  # Quota A atteint

        # B peut activer 3 machines (standard) indépendamment de A
        for i in range(3):
            resp = _activer_machine(
                client, cle_b, f"b-inst-{i}", f"b-hw-{i}",
            )
            assert resp.json()["succes"] is True

        # 4ème machine de B refusée
        resp4 = _activer_machine(client, cle_b, "b-inst-3", "b-hw-3")
        assert resp4.json()["succes"] is False
