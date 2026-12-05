"""Orchestration de la synchronisation côté client (Lot 9, corrigé lot 11).

Décisions gelées :
- D2.1 : serveur fait autorité sur les opérations financières, jamais
  « dernier enregistrement gagne » ;
- D2.2 : 120 h hors ligne maximum, vérification via /api/saas/verify ;
- D2.4 : aucun GUI au lot 9, transport injecté.

La reconnexion suit toujours verify → push → pull : on ne pousse jamais
d'opérations tant que la machine n'a pas été revérifiée (CDC §238).

Correctifs lot 11 (D4.3) : mapping vers le contrat réel `OperationSyncEntree`
(machine_id + horodatage_client), `machine_id` au pull, révocation détectée
via `valide` / `statut_machine` (et non `machine_active`, inexistant).
"""

from __future__ import annotations

import uuid
from typing import Any

from client.protocole.transport import Transport

ORDRE_RECONNEXION: tuple[str, ...] = ("verify", "push", "pull")
STATUTS_REVOQUES = frozenset({"revoquee", "revoked"})


def verifier_machine(
    transport: Transport, *, cle_entreprise: str, identifiant_installation: str,
    empreinte_materielle: str,
) -> dict[str, Any]:
    """Vérifie la machine auprès du serveur avant toute opération."""
    return transport.appeler("POST", "/api/saas/verify", {
        "cle_entreprise": cle_entreprise,
        "identifiant_installation": identifiant_installation,
        "empreinte_materielle": empreinte_materielle,
    })


def _est_revoquee(verification: dict[str, Any]) -> bool:
    """Détecte la révocation via les champs réels de VerificationResponse."""
    if verification.get("valide") is False:
        return True
    statut = str(verification.get("statut_machine", "")).lower()
    return statut in STATUTS_REVOQUES


def _vers_entree(operation: dict[str, Any], machine_id: uuid.UUID) -> dict[str, Any]:
    """Mappe une opération locale vers `OperationSyncEntree` (contrat serveur)."""
    return {
        "operation_id": operation["operation_id"],
        "tenant_id": operation["tenant_id"],
        "machine_id": str(machine_id),
        "actor_user_id": operation.get("actor_user_id"),
        "entity_type": operation["entity_type"],
        "entity_id": operation["entity_id"],
        "operation_type": operation["operation_type"],
        "payload": operation["payload"],
        "empreinte_request": operation["empreinte_request"],
        "base_version": operation.get("base_version", 1),
        "version_payload": operation.get("version_payload", 1),
        "horodatage_client": operation.get("created_at_utc"),
    }


def pousser(
    transport: Transport,
    operations: list[dict[str, Any]],
    *,
    machine_id: uuid.UUID,
) -> dict[str, Any]:
    """Pousse la file locale dans l'ordre chronologique, au contrat serveur."""
    ordonnees = sorted(operations, key=lambda op: op["created_at_utc"])
    entrees = [_vers_entree(op, machine_id) for op in ordonnees]
    return transport.appeler("POST", "/api/sync/push", {"operations": entrees})


def tirer(
    transport: Transport, *, machine_id: uuid.UUID,
    depuis: int | None = None,
) -> dict[str, Any]:
    """Tire les changements serveur depuis le dernier checkpoint."""
    chemin = f"/api/sync/pull?machine_id={machine_id}"
    if depuis is not None:
        chemin = f"{chemin}&depuis={depuis}"
    return transport.appeler("GET", chemin)


def reconnecter(
    transport: Transport,
    *,
    operations: list[dict[str, Any]],
    cle_entreprise: str,
    identifiant_installation: str,
    empreinte_materielle: str,
    machine_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """Séquence complète : verify → push → pull.

    Une machine révoquée interrompt la séquence avant le push : les
    opérations locales ne sont pas envoyées, mais jamais effacées.
    """
    verification = verifier_machine(
        transport,
        cle_entreprise=cle_entreprise,
        identifiant_installation=identifiant_installation,
        empreinte_materielle=empreinte_materielle,
    )
    if _est_revoquee(verification):
        return {"statut": "REVOQUE", "verification": verification}

    identifiant = machine_id or uuid.uuid4()
    poussement = pousser(transport, operations, machine_id=identifiant)
    changements = tirer(transport, machine_id=identifiant)
    return {
        "statut": "EN_LIGNE",
        "verification": verification,
        "push": poussement,
        "pull": changements,
    }
