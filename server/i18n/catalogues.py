"""
Chargement et résolution des catalogues de traduction (CDC V3 §11).

Aucune chaîne n'est codée en dur dans les écrans : toutes les clés sont
résolues depuis un catalogue JSON. Une clé ou une langue manquante
retombe sur le français, puis sur la clé elle-même.
"""

import hashlib
import json
from functools import lru_cache
from pathlib import Path

_REPERTOIRE = Path(__file__).resolve().parent
_LANGUE_REFERENCE = "fr"
LANGUES = ("fr", "en", "sw", "rn")


@lru_cache(maxsize=len(LANGUES))
def _charger(langue: str) -> dict:
    """Charge un catalogue. Une langue inconnue donne un catalogue vide."""
    chemin = _REPERTOIRE / f"{langue}.json"
    if not chemin.exists():
        return {}
    with chemin.open(encoding="utf-8") as fichier:
        return json.load(fichier)


def meta(langue: str) -> dict:
    """Métadonnées du catalogue (jamais de secret)."""
    return _charger(langue).get("meta", {})


def keys(langue: str) -> list[str]:
    """Clés disponibles dans un catalogue."""
    return sorted(_charger(langue).get("messages", {}).keys())


def messages(langue: str) -> dict[str, str]:
    """Copie des messages d'un catalogue (jamais la structure interne)."""
    return dict(_charger(langue).get("messages", {}))


def hash_catalogue(langue: str) -> str:
    """
    Hash stable du contenu traduit : le client compare ce hash au sien
    pour décider de rafraîchir son cache local (lot 9).
    """
    contenu = json.dumps(messages(langue), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(contenu.encode("utf-8")).hexdigest()


def traduire(langue: str, cle: str, **params) -> str:
    """
    Résout clé dans la langue demandée, avec repli sur le français
    puis sur la clé. Aucune exception sur une entrée manquante.
    """
    messages = _charger(langue).get("messages", {})
    texte = messages.get(cle)
    if texte is None and langue != _LANGUE_REFERENCE:
        texte = _charger(_LANGUE_REFERENCE).get("messages", {}).get(cle)
    if texte is None:
        return cle
    if params:
        try:
            return texte.format(**params)
        except (KeyError, ValueError, IndexError):
            return texte
    return texte
