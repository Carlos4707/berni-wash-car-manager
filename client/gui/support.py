"""Support et diagnostic du GUI (Lot 11, D4.6).

Les tickets passent par l'API ; le diagnostic n'est affiché que via le
schéma expurgé ``DiagnosticReponse`` du lot 10. Aucun champ brut ni stack
trace n'atteint l'interface.
"""

from __future__ import annotations

from typing import Any

from client.protocole.transport import Transport

MESSAGE_ERREUR_GENERIQUE = "Une erreur est survenue. Contactez le support."


def creer_ticket(
    transport: Transport, *, canal: str, objet: str, resume: str,
) -> dict[str, Any]:
    """Crée un ticket via l'API, sans écriture locale."""
    return transport.appeler("POST", "/api/support/tickets", {
        "canal": canal, "objet": objet, "resume": resume,
    })


def formater_diagnostic(diagnostic: dict[str, Any]) -> list[str]:
    """Convertit le diagnostic expurgé en lignes lisibles (liste blanche)."""
    licence = diagnostic.get("licence", {})
    poste = diagnostic.get("poste", {})
    journaux = diagnostic.get("journaux", {})
    return [
        f"Schéma : {diagnostic.get('version_schema', 'INCONNU')}",
        f"Dernier contact : {diagnostic.get('dernier_contact', 'INCONNU')}",
        f"Synchronisation : {diagnostic.get('etat_sync', 'INCONNU')}",
        f"Licence : {licence.get('statut', 'INCONNU')}",
        f"Poste : {poste.get('identifiant', '')[:8]} ({poste.get('statut', 'INCONNU')})",
        f"Actions support : {journaux.get('nombre_actions_support', 0)}",
    ]


def message_erreur(exception: Exception) -> str:
    """Remplace toute erreur interne par un message générique sûr."""
    _ = exception  # jamais exposé : ni log ni interface
    return MESSAGE_ERREUR_GENERIQUE
