"""Interface de transport HTTP pour la synchronisation (Lot 9).

Aucune dépendance à httpx n'est requise pour les tests : un transport
factice implémentant ``appeler`` suffit. Cela garde le protocole testable
sans réseau et sans GUI (décision D2.4).
"""

from __future__ import annotations

from typing import Any, Protocol


class Transport(Protocol):
    """Transport minimal : une requête JSON, un chemin, un corps."""

    def appeler(
        self, methode: str, chemin: str, corps: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Renvoie la réponse JSON du serveur."""


class TransportFactice:
    """Transport en mémoire pour les tests — jamais utilisé en production."""

    def __init__(self, reponses: dict[str, dict[str, Any]] | None = None) -> None:
        self.reponses = reponses or {}
        self.appels: list[tuple[str, str, dict[str, Any] | None]] = []

    def appeler(
        self, methode: str, chemin: str, corps: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.appels.append((methode, chemin, corps))
        return self.reponses.get(chemin, {})
