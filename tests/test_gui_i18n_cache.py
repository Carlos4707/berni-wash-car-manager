"""
Lot 11 — tranche 3 : cache i18n du GUI (D4.4).

Le client n'embarque aucun catalogue : manifeste public, hash vérifié,
contenu sous JWT, remplissage de `cache_i18n`, repli `fr`.
"""

import hashlib
import json

from client.protocole.transport import TransportFactice


def _messages(texte):
    return {"meta": {"langue": "fr"}, "messages": {"login.titre": texte}}


def _entree_catalogue(texte):
    """Entrée de réponse conforme au contrat `/contenu` (hash des messages)."""
    messages = _messages(texte)["messages"]
    contenu = json.dumps(messages, sort_keys=True, ensure_ascii=False)
    return {
        "langue": "fr",
        "hash": hashlib.sha256(contenu.encode("utf-8")).hexdigest(),
        "messages": messages,
    }


def _precharger_fr(transport, base):
    """Charge le catalogue de référence dans le cache local."""
    transport.reponses["/api/i18n/manifeste"] = {
        "langues": ["fr", "en", "sw", "rn"], "langue_referene": "fr",
    }
    transport.reponses["/api/i18n/catalogue/fr/contenu"] = _entree_catalogue("Connexion")
    from client.gui.i18n import charger_catalogue
    assert charger_catalogue(transport, base, langue="fr") is True


def test_remplit_cache_depuis_api(tmp_path):
    """Le manifeste et le contenu remplissent `cache_i18n` avec le hash."""
    from client.gui.i18n import charger_catalogue
    from client.local.base import BaseLocale

    base = BaseLocale(tmp_path / "local.sqlite")
    base.initialiser()
    messages = _messages("Connexion")
    # Contrat serveur : hash des seuls messages triés (server/i18n/catalogues.py).
    contenu = json.dumps(messages["messages"], sort_keys=True, ensure_ascii=False)
    hash_attendu = hashlib.sha256(contenu.encode("utf-8")).hexdigest()
    transport = TransportFactice({
        "/api/i18n/manifeste": {"langues": ["fr", "en", "sw", "rn"], "langue_referene": "fr"},
        "/api/i18n/catalogue/fr/contenu": {"langue": "fr", "hash": hash_attendu, "messages": messages["messages"]},
    })
    charger_catalogue(transport, base, langue="fr")
    ligne = base.connexion.execute(
        "SELECT langue, hash, messages FROM cache_i18n WHERE langue='fr'"
    ).fetchone()
    assert ligne is not None
    assert ligne["hash"] == hash_attendu
    assert "login.titre" in ligne["messages"]
    base.fermer()


def test_hash_invalide_repli_fr(tmp_path):
    """Un hash divergent ne remplit pas le cache et replie sur `fr`."""
    from client.gui.i18n import charger_catalogue, traduire
    from client.local.base import BaseLocale

    base = BaseLocale(tmp_path / "local.sqlite")
    base.initialiser()
    transport = TransportFactice({
        "/api/i18n/manifeste": {"langues": ["fr", "en"], "langue_referene": "fr"},
        "/api/i18n/catalogue/en/contenu": {
            "langue": "en", "hash": "faux",
            "messages": {"login.titre": "Login"},
        },
    })
    _precharger_fr(transport, base)
    assert charger_catalogue(transport, base, langue="en") is False
    assert traduire(base, "login.titre", langue="en") == "Connexion"
    base.fermer()


def test_langue_inconnue_repli_fr(tmp_path):
    """Une langue absente du manifeste replie sur `fr` sans exception."""
    from client.gui.i18n import charger_catalogue, traduire
    from client.local.base import BaseLocale

    base = BaseLocale(tmp_path / "local.sqlite")
    base.initialiser()
    transport = TransportFactice({
        "/api/i18n/manifeste": {"langues": ["fr", "en"], "langue_referene": "fr"},
    })
    _precharger_fr(transport, base)
    assert charger_catalogue(transport, base, langue="zz") is True
    assert traduire(base, "login.titre", langue="zz") == "Connexion"
    base.fermer()


def test_aucun_fichier_traduction_dans_client():
    """Aucun catalogue JSON n'est embarqué dans le client."""
    from pathlib import Path

    racine = Path(__file__).resolve().parent.parent / "client"
    assert not list(racine.rglob("*.json"))
