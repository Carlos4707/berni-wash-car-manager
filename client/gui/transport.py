"""Transport HTTP du client graphique (Lot 11, D4.2).

Respecte l'interface ``Transport`` du lot 9 (``appeler(methode, chemin,
corps)``) et ajoute l'en-tête Bearer quand une session est présente.
Le jeton n'est jamais écrit sur disque ni journalisé.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from client.protocole.transport import Transport


class TransportHttp:
    """Transport HTTP avec session en mémoire, sans persistance du jeton."""

    def __init__(
        self,
        *,
        base_url: str,
        access_token: str | None,
        appeler: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._access_token = access_token
        self._appeler = appeler

    def _entetes(self) -> dict[str, str]:
        """Construit les en-têtes sans jamais journaliser le jeton."""
        if not self._access_token:
            return {}
        return {"Authorization": f"Bearer {self._access_token}"}

    def appeler(
        self, methode: str, chemin: str, corps: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Appelle l'API avec le Bearer de la session courante."""
        if self._appeler is None:
            raise RuntimeError("Transport HTTP non configuré (injecter appeler).")
        return self._appeler(
            methode, f"{self.base_url}{chemin}", corps,
            headers=self._entetes(),
        )


def transporter_avec_session(
    base_url: str, session: Any,
) -> Transport:
    """Fabrique un transport lié à une ``SessionMemoire`` (ou sans session)."""
    return TransportHttp(
        base_url=base_url,
        access_token=session.access_token if session else None,
    )
