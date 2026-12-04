"""File d'attente durable des opérations locales (outbox).

Une action métier et son insertion dans sync_operations doivent être
effectuées dans la même transaction SQLite (§4.4 du README lot 9).
Les erreurs techniques sont expurgées : aucun secret n'est journalisé.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from server.services.finance import empreinte_payload

VERSION_PAYLOAD = 1
ETAT_PENDING = "pending"


def _utcnow() -> str:
    """Horodatage UTC ISO-8601, suffixé par +00:00."""
    return datetime.now(UTC).isoformat()


def creer_operation(
    base: Any,
    *,
    tenant_id: uuid.UUID,
    device_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    entity_type: str,
    entity_id: uuid.UUID,
    operation_type: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Construit une opération locale immuable (sans l'insérer)."""
    operation_id = uuid.uuid4()
    return {
        "operation_id": str(operation_id),
        "cle_idempotence": str(operation_id),
        "tenant_id": str(tenant_id),
        "device_id": str(device_id),
        "actor_user_id": str(actor_user_id),
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "operation_type": operation_type,
        "payload": dict(payload),
        "empreinte_request": empreinte_payload(payload),
        "base_version": 1,
        "version_payload": VERSION_PAYLOAD,
        "created_at_utc": _utcnow(),
        "etat": ETAT_PENDING,
    }


def inscrire_operation(base: Any, operation: dict[str, Any]) -> None:
    """Insère l'opération dans la file d'attente (UNIQUE sur la clé)."""
    base.connexion.execute(
        """
        INSERT INTO sync_operations (
            operation_id, cle_idempotence, tenant_id, device_id,
            actor_user_id, entity_type, entity_id, operation_type,
            payload_json, empreinte_request, base_version, version_payload,
            created_at_utc, etat
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            operation["operation_id"],
            operation["cle_idempotence"],
            operation["tenant_id"],
            operation["device_id"],
            operation["actor_user_id"],
            operation["entity_type"],
            operation["entity_id"],
            operation["operation_type"],
            json.dumps(operation["payload"], sort_keys=True),
            operation["empreinte_request"],
            operation["base_version"],
            operation["version_payload"],
            operation["created_at_utc"],
            operation["etat"],
        ),
    )
    base.connexion.commit()


def enregistrer_action(
    base: Any,
    operation: dict[str, Any],
    action_metier: Callable[[sqlite3.Connection], None],
) -> None:
    """Atomicité : action métier + outbox dans la MÊME transaction."""
    connexion = base.connexion
    try:
        action_metier(connexion)
        # INSERT sans commit : le commit global recouvre les deux opérations.
        connexion.execute(
            """
            INSERT INTO sync_operations (
                operation_id, cle_idempotence, tenant_id, device_id,
                actor_user_id, entity_type, entity_id, operation_type,
                payload_json, empreinte_request, base_version, version_payload,
                created_at_utc, etat
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                operation["operation_id"],
                operation["cle_idempotence"],
                operation["tenant_id"],
                operation["device_id"],
                operation["actor_user_id"],
                operation["entity_type"],
                operation["entity_id"],
                operation["operation_type"],
                json.dumps(operation["payload"], sort_keys=True),
                operation["empreinte_request"],
                operation["base_version"],
                operation["version_payload"],
                operation["created_at_utc"],
                operation["etat"],
            ),
        )
        connexion.commit()
    except Exception:
        connexion.rollback()
        raise


def _decoder(ligne: sqlite3.Row) -> dict[str, Any]:
    """Convertit une ligne SQLite en dict, payload_json décodé."""
    donnees = dict(ligne)
    donnees["payload"] = json.loads(donnees.pop("payload_json"))
    return donnees


def lire_operations(base: Any, etat: str | None = None) -> list[dict[str, Any]]:
    """Lit les opérations dans un ordre stable, chargées en une seule fois."""
    if etat is None:
        curseur = base.connexion.execute(
            "SELECT * FROM sync_operations ORDER BY created_at_utc, id"
        )
    else:
        curseur = base.connexion.execute(
            "SELECT * FROM sync_operations WHERE etat = ? ORDER BY created_at_utc, id",
            (etat,),
        )
    return [_decoder(ligne) for ligne in curseur.fetchall()]
