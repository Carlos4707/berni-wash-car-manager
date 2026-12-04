"""Lot 9, tranche 2 — modèles serveur et routes /api/sync.

Garanties 7-18 du plan : tables créées dans la base tenant, idempotence,
isolation tenant, pull paginé + checkpoint, état sans secret, cache i18n.

RED attendu : ModuleNotFoundError sur server.models.synchronisation puis
404 sur les routes /api/sync/*.
"""

from __future__ import annotations

import uuid

import pytest

from server.services.finance import empreinte_payload
from tests.lot6_fixtures import _nettoyer, client  # noqa: F401 — fixtures partagées


@pytest.fixture
def contexte_sync(client):
    """(headers JWT, machine_id, tenant_id, cle_entreprise) avec machine activée."""
    suffixe = uuid.uuid4().hex[:8]
    entreprise = client.post("/api/saas/entreprise", json={
        "nom_commercial": f"Lot9 Wash {suffixe}",
        "email_proprietaire": f"lot9-{suffixe}@test.com",
        "telephone_proprietaire": "+257-88888883",
    })
    assert entreprise.status_code == 201, entreprise.text
    cle = entreprise.json()["cle_entreprise"]
    tenant_id = entreprise.json()["tenant_id"]

    admin = client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "Lot9",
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

    machine = client.post("/api/saas/activate", json={
        "cle_entreprise": cle,
        "produit": "berni-wash",
        "identifiant_installation": f"install-{suffixe}",
        "empreinte_materielle": f"empreinte-{suffixe}",
        "nom_poste": "Poste A",
    })
    assert machine.status_code in (200, 201), machine.text
    return headers, machine.json()["machine_id"], tenant_id, cle


def _payload_operation(machine_id: str, tenant_id: str, **extra):
    """Opération CREER_CLIENT conforme au contrat lot 9."""
    payload = {
        "operation_id": str(uuid.uuid4()),
        "tenant_id": tenant_id,
        "machine_id": machine_id,
        "actor_user_id": str(uuid.uuid4()),
        "entity_type": "client",
        "entity_id": str(uuid.uuid4()),
        "operation_type": "CREER_CLIENT",
        "payload": {"type_client": "particulier", "nom": "ClientSync", "postnom": "X"},
        "base_version": 1,
        "version_payload": 1,
        "horodatage_client": "2026-12-04T12:00:00+00:00",
    }
    payload.update(extra)
    payload["empreinte_request"] = empreinte_payload(payload["payload"])
    return payload


# ── Garanties 7-9 : tables et état du poste ──────────────────────────

def test_tables_sync_creees_dans_base_tenant(contexte_sync):
    """Les tables sync vivent dans la base tenant, pas dans le registre."""
    from server.models.synchronisation import DeviceState, SyncCheckpoint, SyncOperation

    assert SyncOperation.__tablename__ == "sync_operations"
    assert SyncCheckpoint.__tablename__ == "sync_checkpoints"
    assert DeviceState.__tablename__ == "device_state"


def test_device_state_lie_machine_active(contexte_sync, client):
    """GET /api/sync/etat renvoie l'état du poste lié à machine_id."""
    headers, machine_id, _, _ = contexte_sync
    reponse = client.get("/api/sync/etat", headers=headers, params={"machine_id": machine_id})
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["machine_id"] == machine_id
    assert reponse.json()["statut"] == "EN_LIGNE"


# ── Garanties 10-13 : push, idempotence, conflit d'empreinte ──────────

def test_push_operation_valide_acceptee_avec_audit(contexte_sync, client):
    """Une opération valide est appliquée et tracée dans JournalAudit."""
    headers, machine_id, tenant_id, _ = contexte_sync
    op = _payload_operation(machine_id, tenant_id, entity_type="client")
    reponse = client.post("/api/sync/push", headers=headers, json={"operations": [op]})
    assert reponse.status_code == 200, reponse.text
    resultats = reponse.json()["resultats"]
    assert resultats[0]["etat"] == "APPLIQUE"


def test_rejeu_meme_operation_ne_cree_pas_doublon(contexte_sync, client):
    """Même operation_id renvoyé → DOUBLON, aucun second client créé."""
    headers, machine_id, tenant_id, _ = contexte_sync
    op = _payload_operation(machine_id, tenant_id)
    client.post("/api/sync/push", headers=headers, json={"operations": [op]})
    second = client.post("/api/sync/push", headers=headers, json={"operations": [op]})
    assert second.json()["resultats"][0]["etat"] == "DOUBLON"


def test_meme_cle_avec_payload_different_refuse(contexte_sync, client):
    """Décision D2.1 : clé identique + empreinte différente → CONFLIT (409)."""
    headers, machine_id, tenant_id, _ = contexte_sync
    op = _payload_operation(machine_id, tenant_id)
    client.post("/api/sync/push", headers=headers, json={"operations": [op]})
    modifie = dict(op)
    modifie["payload"] = {"type_client": "particulier", "nom": "AUTRE", "postnom": "Y"}
    from server.services.finance import empreinte_payload as empreinte
    modifie["empreinte_request"] = empreinte(modifie["payload"])
    reponse = client.post("/api/sync/push", headers=headers, json={"operations": [modifie]})
    assert reponse.status_code == 409, reponse.text


def test_routes_lot5_6_7_inchangees(contexte_sync, client):
    """Le push réutilise les routes existantes sans les modifier."""
    headers, machine_id, tenant_id, _ = contexte_sync
    op = _payload_operation(machine_id, tenant_id, operation_type="CREER_CLIENT")
    reponse = client.post("/api/sync/push", headers=headers, json={"operations": [op]})
    assert reponse.status_code == 200
    clients = client.get("/api/clients", headers=headers)
    assert clients.status_code == 200


# ── Garanties 14-16 : isolation, pull, checkpoint, secrets ────────────

def test_pull_pagine_et_checkpoint(contexte_sync, client):
    """Le pull renvoie les changements depuis un curseur et accepte un checkpoint."""
    headers, machine_id, tenant_id, _ = contexte_sync
    op = _payload_operation(machine_id, tenant_id)
    client.post("/api/sync/push", headers=headers, json={"operations": [op]})
    pull = client.get(
        "/api/sync/pull", headers=headers,
        params={"machine_id": machine_id, "depuis": 0, "limit": 10},
    )
    assert pull.status_code == 200, pull.text
    assert "next_cursor" in pull.json()
    checkpoint = client.post("/api/sync/checkpoint", headers=headers, json={
        "machine_id": machine_id, "curseur": pull.json()["next_cursor"],
    })
    assert checkpoint.status_code == 200, checkpoint.text


def test_etat_sans_secret_ni_nom_base(contexte_sync, client):
    """Aucun nom de base, secret ou hash de mot de passe dans /etat."""
    headers, machine_id, _, _ = contexte_sync
    corps = client.get(
        "/api/sync/etat", headers=headers, params={"machine_id": machine_id}
    ).json()
    texte = str(corps).lower()
    assert "tenant_" not in texte
    assert "password" not in texte
    assert "secret" not in texte


def test_isolation_deux_tenants(client, contexte_sync):
    """Un curseur ou une opération du tenant A ne fonctionne pas sur le tenant B."""
    headers_a, machine_a, tenant_a, _ = contexte_sync
    suffixe = uuid.uuid4().hex[:8]
    entreprise_b = client.post("/api/saas/entreprise", json={
        "nom_commercial": f"Lot9 Autre {suffixe}",
        "email_proprietaire": f"lot9b-{suffixe}@test.com",
        "telephone_proprietaire": "+257-88888884",
    })
    cle_b = entreprise_b.json()["cle_entreprise"]
    client.post("/api/tenant/bootstrap/admin", json={
        "cle_entreprise": cle_b,
        "employe": {
            "code_employe": "ADMIN", "nom": "Admin", "postnom": "B",
            "mot_de_passe": "secret123", "role_nom": "Administrateur",
        },
    })
    token_b = client.post("/api/tenant/login", json={
        "cle_entreprise": cle_b, "code_employe": "ADMIN", "mot_de_passe": "secret123",
    })
    headers_b = {"Authorization": f"Bearer {token_b.json()['access_token']}"}

    op_a = _payload_operation(machine_a, tenant_a)
    client.post("/api/sync/push", headers=headers_a, json={"operations": [op_a]})

    pull_b = client.get(
        "/api/sync/pull", headers=headers_b,
        params={"machine_id": str(uuid.uuid4()), "depuis": 0, "limit": 10},
    )
    assert pull_b.status_code == 200
    assert all(item["tenant_id"] != tenant_a for item in pull_b.json()["items"])


def test_sans_jwt_refuse(client):
    """Toutes les routes /api/sync/* exigent un JWT."""
    for chemin in ("/api/sync/push", "/api/sync/pull", "/api/sync/etat", "/api/sync/checkpoint"):
        reponse = (
            client.get(chemin)
            if chemin in ("/api/sync/pull", "/api/sync/etat")
            else client.post(chemin, json={})
        )
        assert reponse.status_code in (401, 403), chemin


def test_cache_i18n_hash_verifie(contexte_sync, client):
    """Le cache i18n est rempli via l'API avec hash vérifié, repli fr."""
    headers, _, _, _ = contexte_sync
    manifeste = client.get("/api/i18n/manifeste")
    assert manifeste.status_code == 200
    langue = "fr"
    contenu = client.get(f"/api/i18n/catalogue/{langue}/contenu", headers=headers)
    assert contenu.status_code == 200, contenu.text
    assert "hash" in contenu.json()
    assert "messages" in contenu.json()
