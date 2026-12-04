"""Lot 9, tranche 1 — file d'attente durable (outbox local).

Garanties 3-6 du plan : clé UUID stable, empreinte identique au serveur,
durabilité après réouverture, unicité de la clé d'idempotence.

RED attendu : ModuleNotFoundError sur client.local.operations.
"""

from __future__ import annotations

import sqlite3
import uuid

import pytest

from server.services.finance import empreinte_payload
from tests.lot9_fixtures import base_factory, base_locale  # noqa: F401 — fixtures partagées


def test_creation_operation_genere_uuid_valide(base_locale):
    """Une opération locale porte un operation_id UUID global unique."""
    from client.local.operations import creer_operation

    op = creer_operation(
        base_locale,
        tenant_id=uuid.uuid4(),
        device_id=uuid.uuid4(),
        actor_user_id=uuid.uuid4(),
        entity_type="ordre",
        entity_id=uuid.uuid4(),
        operation_type="CREER_ORDRE",
        payload={"numero_ordre": "ORD-1"},
    )
    assert uuid.UUID(str(op["operation_id"]))


def test_cle_idempotence_egale_operation_id(base_locale):
    """La clé d'idempotence client est l'operation_id, stable sur rejeu."""
    from client.local.operations import creer_operation

    op = creer_operation(
        base_locale,
        tenant_id=uuid.uuid4(),
        device_id=uuid.uuid4(),
        actor_user_id=uuid.uuid4(),
        entity_type="client",
        entity_id=uuid.uuid4(),
        operation_type="CREER_CLIENT",
        payload={"nom": "Test"},
    )
    assert op["cle_idempotence"] == str(op["operation_id"])


def test_empreinte_client_identique_au_serveur(base_locale):
    """L'empreinte SHA-256 calculée côté client suit la convention lot 5."""
    from client.local.operations import creer_operation

    payload = {"nom": "Client", "reference_externe": "doit-etre-exclue"}
    op = creer_operation(
        base_locale,
        tenant_id=uuid.uuid4(),
        device_id=uuid.uuid4(),
        actor_user_id=uuid.uuid4(),
        entity_type="client",
        entity_id=uuid.uuid4(),
        operation_type="CREER_CLIENT",
        payload=payload,
    )
    assert op["empreinte_request"] == empreinte_payload(payload)
    assert "doit-etre-exclue" not in op["empreinte_request"]


def test_operation_durable_apres_reouverture(tmp_path, base_factory):
    """Une opération en attente survit à la fermeture et réouverture de la base."""
    from client.local.operations import (
        creer_operation,
        inscrire_operation,
        lire_operations,
    )

    base = base_factory(tmp_path / "poste_a.sqlite3")
    base.initialiser()
    op = creer_operation(
        base,
        tenant_id=uuid.uuid4(),
        device_id=uuid.uuid4(),
        actor_user_id=uuid.uuid4(),
        entity_type="ordre",
        entity_id=uuid.uuid4(),
        operation_type="CREER_ORDRE",
        payload={"numero_ordre": "ORD-PERSISTANT"},
    )
    inscrire_operation(base, op)
    base.fermer()

    base2 = base_factory(tmp_path / "poste_a.sqlite3")
    base2.ouvrir()
    operations = lire_operations(base2, etat="pending")
    base2.fermer()

    assert any(o["operation_id"] == op["operation_id"] for o in operations)
    assert any(o["payload"].get("numero_ordre") == "ORD-PERSISTANT" for o in operations)


def test_unicite_cle_idempotence_locale(base_locale):
    """Deux opérations avec la même clé sont refusées (UNIQUE local)."""
    from client.local.operations import creer_operation, inscrire_operation

    op = creer_operation(
        base_locale,
        tenant_id=uuid.uuid4(),
        device_id=uuid.uuid4(),
        actor_user_id=uuid.uuid4(),
        entity_type="ordre",
        entity_id=uuid.uuid4(),
        operation_type="CREER_ORDRE",
        payload={"numero_ordre": "ORD-DOUBLON"},
    )
    inscrire_operation(base_locale, op)
    with pytest.raises(sqlite3.IntegrityError):
        inscrire_operation(base_locale, op)


def test_atomicite_action_metier_et_outbox_sur_crash(base_locale):
    """§4.4 : si l'action métier échoue, aucune ligne outbox n'est laissée."""
    from client.local.operations import (
        creer_operation,
        enregistrer_action,
        lire_operations,
    )

    op = creer_operation(
        base_locale,
        tenant_id=uuid.uuid4(),
        device_id=uuid.uuid4(),
        actor_user_id=uuid.uuid4(),
        entity_type="ordre",
        entity_id=uuid.uuid4(),
        operation_type="CREER_ORDRE",
        payload={"numero_ordre": "ORD-ATOMIQUE"},
    )

    def action_qui_echoue(connexion):
        connexion.execute(
            "INSERT INTO ordres (id, horodatage, numero_ordre, etat, donnees) "
            "VALUES (?, ?, ?, ?, ?)",
            (str(op["entity_id"]), op["created_at_utc"], "ORD-ATOMIQUE", "ARRIVE", "{}"),
        )
        msg = "panne simulée avant commit"
        raise RuntimeError(msg)

    with pytest.raises(RuntimeError, match="panne simulée"):
        enregistrer_action(base_locale, op, action_qui_echoue)

    assert lire_operations(base_locale, etat="pending") == []
    lignes = base_locale.connexion.execute(
        "SELECT * FROM ordres WHERE numero_ordre = ?", ("ORD-ATOMIQUE",)
    ).fetchall()
    assert lignes == []


def test_etat_initial_pending_et_horodatage_utc(base_locale):
    """Nouvelle opération = pending, horodatage UTC et version de payload 1."""
    from client.local.operations import creer_operation

    op = creer_operation(
        base_locale,
        tenant_id=uuid.uuid4(),
        device_id=uuid.uuid4(),
        actor_user_id=uuid.uuid4(),
        entity_type="client",
        entity_id=uuid.uuid4(),
        operation_type="CREER_CLIENT",
        payload={"nom": "UTC"},
    )
    assert op["etat"] == "pending"
    assert op["version_payload"] == 1
    assert op["created_at_utc"].endswith("+00:00") or op["created_at_utc"].endswith("Z")
