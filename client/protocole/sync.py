"""Orchestration de la synchronisation côté client (Lot 9).

Décisions gelées :
- D2.1 : serveur fait autorité sur les opérations financières, jamais
  « dernier enregistrement gagne » ;
- D2.2 : 120 h hors ligne maximum, vérification via /api/saas/verify ;
- D2.4 : aucun GUI, transport injecté.

La reconnexion suit toujours verify → push → pull : on ne pousse jamais
d'opérations tant que la machine n'a pas été revérifiée (CDC §238).
"""

from __future__ import annotations

from typing import Any

from client.protocole.transport import Transport

ORDRE_RECONNEXION: tuple[str, ...] = ("verify", "push", "pull")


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


def pousser(
    transport: Transport, operations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Pousse la file locale dans l'ordre chronologique."""
    ordonnees = sorted(operations, key=lambda op: op["created_at_utc"])
    return transport.appeler("POST", "/api/sync/push", {"operations": ordonnees})


def tirer(
    transport: Transport, *, depuis: int | None = None,
) -> dict[str, Any]:
    """Tire les changements serveur depuis le dernier checkpoint."""
    chemin = "/api/sync/pull"
    if depuis is not None:
        chemin = f"{chemin}?depuis={depuis}"
    return transport.appeler("GET", chemin)


def reconnecter(
    transport: Transport,
    *,
    operations: list[dict[str, Any]],
    cle_entreprise: str,
    identifiant_installation: str,
    empreinte_materielle: str,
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
    if verification.get("machine_active") is False:
        return {"statut": "REVOQUE", "verification": verification}

    poussement = pousser(transport, operations)
    changements = tirer(transport)
    return {
        "statut": "EN_LIGNE",
        "verification": verification,
        "push": poussement,
        "pull": changements,
    }
