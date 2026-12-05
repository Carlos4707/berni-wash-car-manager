"""
Lot 11 — tranche 1 : alignement du contrat client/serveur (D4.3).

Reproducteurs RED : le client lot 9 parle un contrat différent de l'API
(révocation non détectée, champs manquants au push et au pull).
"""

import uuid

from client.protocole.transport import TransportFactice


def _operation():
    """Opération locale telle que produite par `creer_operation`."""
    return {
        "operation_id": str(uuid.uuid4()),
        "tenant_id": str(uuid.uuid4()),
        "device_id": str(uuid.uuid4()),
        "actor_user_id": str(uuid.uuid4()),
        "entity_type": "ordre",
        "entity_id": str(uuid.uuid4()),
        "operation_type": "CREER_ORDRE",
        "payload": {"numero": "LOT11-1"},
        "empreinte_request": "a" * 64,
        "base_version": 1,
        "version_payload": 1,
        "created_at_utc": "2026-12-05T10:00:00+00:00",
        "etat": "pending",
    }


def test_revocation_detectee_via_valide_faux():
    """`valide: false` interrompt la séquence avant le push."""
    from client.protocole.sync import reconnecter

    transport = TransportFactice({
        "/api/saas/verify": {"valide": False, "statut_machine": "revoquee"},
    })
    resultat = reconnecter(
        transport,
        operations=[_operation()],
        cle_entreprise="cle-de-test",
        identifiant_installation="POSTE-11",
        empreinte_materielle="empreinte-test",
    )
    assert resultat["statut"] == "REVOQUE"
    assert all(chemin != "/api/sync/push" for _, chemin, _ in transport.appels)


def test_revocation_detectee_via_statut_machine():
    """`statut_machine: revoquee` interrompt aussi la séquence."""
    from client.protocole.sync import reconnecter

    transport = TransportFactice({
        "/api/saas/verify": {"valide": True, "statut_machine": "revoquee"},
    })
    resultat = reconnecter(
        transport,
        operations=[_operation()],
        cle_entreprise="cle-de-test",
        identifiant_installation="POSTE-11",
        empreinte_materielle="empreinte-test",
    )
    assert resultat["statut"] == "REVOQUE"


def test_push_envoie_machine_id_et_horodatage_client():
    """Chaque opération poussée respecte `OperationSyncEntree`."""
    from client.protocole.sync import pousser

    transport = TransportFactice({"/api/sync/push": {"resultats": []}})
    machine_id = uuid.uuid4()
    pousser(transport, [_operation()], machine_id=machine_id)
    corps = transport.appels[-1][2]
    assert corps is not None
    operation = corps["operations"][0]
    assert str(operation["machine_id"]) == str(machine_id)
    assert "horodatage_client" in operation


def test_pull_envoie_machine_id():
    """Le pull transmet le `machine_id` exigé par `GET /api/sync/pull`."""
    from client.protocole.sync import tirer

    transport = TransportFactice({"/api/sync/pull": {"items": []}})
    machine_id = uuid.uuid4()
    tirer(transport, machine_id=machine_id)
    chemin = transport.appels[-1][1]
    assert f"machine_id={machine_id}" in chemin
