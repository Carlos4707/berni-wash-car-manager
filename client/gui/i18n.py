"""Cache i18n du GUI (Lot 11, D4.4).

Le client n'embarque aucun catalogue : il interroge ``/api/i18n/manifeste``
(public), puis ``/api/i18n/catalogue/{langue}/contenu`` (JWT), vérifie le
hash SHA-256 des messages et remplit la table locale ``cache_i18n``.
Repli systématique sur ``fr`` si le hash est invalide ou la langue inconnue.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from client.protocole.transport import Transport

LANGUE_REFERENCE = "fr"


def _hash_messages(messages: dict[str, str]) -> str:
    """Même calcul que ``server.i18n.catalogues.hash_catalogue``."""
    contenu = json.dumps(messages, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(contenu.encode("utf-8")).hexdigest()


def _langue_valide(manifeste: dict[str, Any], langue: str) -> bool:
    """Vérifie que la langue figure dans le manifeste serveur."""
    return langue in manifeste.get("langues", [])


def _ecrire_cache(base: Any, langue: str, hash_valeur: str, messages: dict) -> None:
    """Écrit le catalogue dans ``cache_i18n`` de façon idempotente."""
    base.connexion.execute(
        "INSERT OR REPLACE INTO cache_i18n (langue, hash, messages, updated_at_utc) "
        "VALUES (?, ?, ?, datetime('now'))",
        (langue, hash_valeur, json.dumps(messages, sort_keys=True, ensure_ascii=False)),
    )
    base.connexion.commit()


def charger_catalogue(
    transport: Transport, base: Any, *, langue: str,
) -> bool:
    """Remplit le cache local ; ``False`` si hash invalide ou langue inconnue."""
    manifeste = transport.appeler("GET", "/api/i18n/manifeste")
    cible = langue if _langue_valide(manifeste, langue) else LANGUE_REFERENCE
    reponse = transport.appeler(
        "GET", f"/api/i18n/catalogue/{cible}/contenu",
    )
    messages = reponse.get("messages", {})
    if _hash_messages(messages) != reponse.get("hash"):
        return False
    _ecrire_cache(base, cible, reponse["hash"], messages)
    return True


def traduire(base: Any, cle: str, *, langue: str = LANGUE_REFERENCE) -> str:
    """Résout une clé depuis le cache, avec repli ``fr`` puis sur la clé."""
    for langue_courante in (langue, LANGUE_REFERENCE):
        ligne = base.connexion.execute(
            "SELECT messages FROM cache_i18n WHERE langue=?", (langue_courante,),
        ).fetchone()
        if ligne is None:
            continue
        message = json.loads(ligne["messages"]).get(cle)
        if message is not None:
            return message
    return cle
