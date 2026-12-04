"""Stockage local SQLite du poste Berni-Wash (Lot 9).

Un fichier par poste, jamais partagé sur le réseau. Le client n'embarque
aucun fichier de traduction : le cache i18n est rempli via l'API (lot 8).
"""

from client.local.base import BaseLocale
from client.local.schema import DUREE_HORS_LIGNE_HEURES, TABLES_LOCALES

__all__ = ["DUREE_HORS_LIGNE_HEURES", "TABLES_LOCALES", "BaseLocale"]
