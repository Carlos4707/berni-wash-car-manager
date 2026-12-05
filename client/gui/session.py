"""Session employé en mémoire uniquement (Lot 11, D4.2/D2.3).

Le JWT n'est jamais persisté : ni dans SQLite, ni dans un fichier de
configuration, ni dans un log. ``__repr__`` le masque et ``effacer()``
le retire de la mémoire à la déconnexion.
"""

from __future__ import annotations

import uuid


class SessionMemoire:
    """Identité et jeton d'un employé, conservés en mémoire seulement."""

    __slots__ = (
        "_access_token",
        "employe_id",
        "identifiant_installation",
        "machine_id",
        "tenant_id",
    )

    def __init__(
        self,
        *,
        access_token: str,
        tenant_id: uuid.UUID,
        employe_id: uuid.UUID,
        machine_id: uuid.UUID,
        identifiant_installation: str,
    ) -> None:
        self._access_token = access_token
        self.tenant_id = tenant_id
        self.employe_id = employe_id
        self.machine_id = machine_id
        self.identifiant_installation = identifiant_installation

    @property
    def access_token(self) -> str | None:
        """Jeton courant, ou ``None`` après effacement."""
        return self._access_token

    def effacer(self) -> None:
        """Oublie le jeton ; les opérations en attente ne sont pas touchées."""
        self._access_token = None

    def __repr__(self) -> str:
        """Ne jamais exposer le jeton dans une traceback ou un log."""
        return f"<SessionMemoire employe={self.employe_id} token=<masqué>>"
