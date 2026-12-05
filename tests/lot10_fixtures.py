"""
Fixtures partagées pour les tests Lot 10.

Réutilise les fixtures robustes du lot 6 (client TestClient sans lifespan,
nettoyage TRUNCATE ... CASCADE) et ajoute un contexte support exposant la
clé entreprise de test pour les scénarios de permissions.
"""

import uuid

import pytest

from server.core.database import central_engine
from server.models.base import Base
from tests.lot6_fixtures import client, contexte  # noqa: F401


@pytest.fixture(autouse=True)
def _tables_support():
    """Crée les tables support du registre (TestClient sans lifespan)."""
    import server.models.registre  # tables FK cibles d'abord
    import server.models.support  # noqa: F401 — enregistre les tables
    Base.metadata.create_all(bind=central_engine, checkfirst=True)


@pytest.fixture
def contexte_support(client):
    """Retourne (headers_admin, cle_entreprise, tenant_id).

    La clé est nécessaire aux scénarios de connexion d'un employé sans
   .permission (test 403). Elle reste une donnée de test, jamais journalisée.
    """
    suffixe = uuid.uuid4().hex[:8]
    entreprise = client.post("/api/saas/entreprise", json={
        "nom_commercial": f"Lot10 Support {suffixe}",
        "email_proprietaire": f"lot10-{suffixe}@test.com",
        "telephone_proprietaire": "+257-88888885",
    })
    assert entreprise.status_code == 201, entreprise.text
    cle = entreprise.json()["cle_entreprise"]

    admin = client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Lot10",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    assert admin.status_code == 201, admin.text

    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "ADMIN",
        "mot_de_passe": "secret123",
    })
    assert token.status_code == 200, token.text
    headers = {"Authorization": f"Bearer {token.json()['access_token']}"}
    return headers, cle, entreprise.json()["tenant_id"]
