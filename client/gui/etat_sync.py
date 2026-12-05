"""État de synchronisation affichable par le GUI (Lot 11, D2.2/D2.3).

Lecture seule de ``device_state_local`` et comptage des opérations en
attente dans la file locale. Aucun mot de passe ni secret n'est lu ou rendu.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

STATUT_PAR_DEFAUT = "HORS_LIGNE"


def _expire(date_iso: str | None) -> bool:
    """Vrai si l'autorisation hors ligne est dépassée (120 h, D2.2)."""
    if not date_iso:
        return True
    try:
        expiration = datetime.fromisoformat(date_iso)
    except ValueError:
        return True
    if expiration.tzinfo is None:
        expiration = expiration.replace(tzinfo=UTC)
    return datetime.now(UTC) > expiration


def lire_etat(base: Any) -> dict[str, Any]:
    """Construit l'état affiché, sans secret ni donnée financière."""
    ligne = base.connexion.execute(
        "SELECT statut, derniere_sync_at, date_expiration_autorisation "
        "FROM device_state_local LIMIT 1"
    ).fetchone()
    if ligne is None:
        return {
            "statut": STATUT_PAR_DEFAUT, "operations_en_attente": 0,
            "derniere_sync": None, "autorisation_expiree": True,
        }
    nombre = base.connexion.execute(
        "SELECT COUNT(*) FROM sync_operations WHERE etat='pending'"
    ).fetchone()[0]
    return {
        "statut": ligne["statut"],
        "operations_en_attente": nombre,
        "derniere_sync": ligne["derniere_sync_at"],
        "autorisation_expiree": _expire(ligne["date_expiration_autorisation"]),
    }


def peut_ecrire(base: Any) -> bool:
    """Fail-closed : écriture permise seulement si état valide non expiré."""
    etat = lire_etat(base)
    if etat["autorisation_expiree"]:
        return False
    return etat["statut"] not in ("REVOQUE", "CONFLIT")
