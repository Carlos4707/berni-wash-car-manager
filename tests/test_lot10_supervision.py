"""
Lot 10 — tranche 3 : supervision lecture seule des tenants et des pools.

Aucune mutation d'état : aucun endpoint n'écrit dans le registre ni dans
une base tenant. Aucun secret (mot de passe, nom de base complet, clé) ne
doit apparaître dans les réponses.
"""

from tests.lot6_fixtures import client, contexte  # noqa: F401
from tests.lot10_fixtures import contexte_support  # noqa: F401

CHAMPS_INTERDITS = ("db_password", "password", "secret", "cle_entreprise", "dsn")


def test_liste_tenants_sans_secret(client, contexte_support):
    """La liste des tenants masque les noms de base techniques complets."""
    headers = contexte_support[0]
    rep = client.get("/api/supervision/tenants", headers=headers)
    assert rep.status_code == 200, rep.text
    tenants = rep.json()
    assert len(tenants) >= 1
    for tenant in tenants:
        texte = str(tenant).lower()
        for champ in CHAMPS_INTERDITS:
            assert champ not in texte, f"Champ interdit : {champ}"
        assert "etat_provisionnement" in tenant
        assert "version_schema" in tenant
        assert len(tenant["base_technique"]) <= 16


def test_detail_tenant_uuid_malforme_422(client, contexte_support):
    """Un identifiant malformé donne 422, pas 500."""
    headers = contexte_support[0]
    rep = client.get("/api/supervision/tenants/pas-un-uuid", headers=headers)
    assert rep.status_code == 422, rep.text


def test_detail_tenant_inconnu_404(client, contexte_support):
    """Un tenant inexistant donne 404 sans révéler d'information."""
    import uuid
    headers = contexte_support[0]
    rep = client.get(
        f"/api/supervision/tenants/{uuid.uuid4()}", headers=headers,
    )
    assert rep.status_code == 404, rep.text


def test_compteurs_pool_sans_secret(client, contexte_support):
    """Les compteurs de pool n'exposent aucun identifiant ni secret."""
    headers = contexte_support[0]
    rep = client.get("/api/supervision/pool", headers=headers)
    assert rep.status_code == 200, rep.text
    data = rep.json()
    assert "central" in data
    assert data["central"]["pool_size"] >= 1
    for champ in CHAMPS_INTERDITS:
        assert champ not in rep.text.lower(), f"Champ interdit : {champ}"


def test_supervision_refusee_sans_permission(client, contexte_support):
    """Un employé sans supervision:read reçoit 403."""
    headers, cle, _ = contexte_support
    client.post("/api/tenant/employes", headers=headers, json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "CAISSSUP", "nom": "Caissier", "postnom": "Sup",
            "mot_de_passe": "secret123", "role_nom": "Caissier",
        },
    })
    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "CAISSSUP",
        "mot_de_passe": "secret123",
    })
    h = {"Authorization": f"Bearer {token.json()['access_token']}"}
    assert client.get("/api/supervision/tenants", headers=h).status_code == 403


def test_supervision_refusee_sans_jwt(client):
    """Aucun endpoint de supervision n'est public."""
    assert client.get("/api/supervision/tenants").status_code == 401
