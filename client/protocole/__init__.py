"""Protocole de synchronisation côté client (Lot 9).

Aucun GUI, aucun appel réseau réel : le transport est injecté.
L'ordre de reconnexion est une décision gelée (D2.2 / CDC §238) :
on vérifie d'abord la machine, puis on pousse la file locale, puis on tire
les changements du serveur.
"""

from client.protocole.sync import ORDRE_RECONNEXION

__all__ = ["ORDRE_RECONNEXION"]
