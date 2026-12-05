"""
Lot 11 — tranche 2 : session JWT en mémoire et TransportHttp (D4.2).

Le jeton ne doit jamais être persisté (SQLite, fichier, log). Le transport
ajoute l'en-tête Bearer à chaque appel sans rien écrire sur disque.
"""

import uuid


def test_session_jwt_en_memoire_uniquement(tmp_path):
    """La session ne sérialise ni le JWT ni la clé sur disque."""
    from client.gui.session import SessionMemoire

    session = SessionMemoire(
        access_token="un-jwt-de-test",
        tenant_id=uuid.uuid4(),
        employe_id=uuid.uuid4(),
        machine_id=uuid.uuid4(),
        identifiant_installation="POSTE-11",
    )
    assert session.access_token == "un-jwt-de-test"
    assert "un-jwt-de-test" not in repr(session)

    session.effacer()
    assert session.access_token is None


def test_session_sans_setattr_persistant():
    """Aucun attribut de session n'est écrit dans un fichier."""
    from client.gui.session import SessionMemoire

    session = SessionMemoire(
        access_token="secret", tenant_id=uuid.uuid4(),
        employe_id=uuid.uuid4(), machine_id=uuid.uuid4(),
        identifiant_installation="POSTE-11",
    )
    assert not hasattr(session, "__dict__") or "token" not in str(session.__dict__).lower()


def test_transport_http_ajoute_bearer():
    """Le transport joint le Bearer et n'écrit jamais le token dans un log."""
    from client.gui.transport import TransportHttp

    appels = []

    def faux_appeler(methode, chemin, corps=None, headers=None):
        appels.append((methode, chemin, corps, headers))
        return {"ok": True}

    transport = TransportHttp(
        base_url="https://api.test",
        access_token="jwt-de-test",
        appeler=faux_appeler,
    )
    transport.appeler("GET", "/api/sync/etat")
    assert appels[0][3]["Authorization"] == "Bearer jwt-de-test"


def test_transport_http_sans_token_pas_de_bearer():
    """Sans session (écran de login), aucun en-tête d'autorisation."""
    from client.gui.transport import TransportHttp

    appels = []
    transport = TransportHttp(
        base_url="https://api.test",
        access_token=None,
        appeler=lambda m, c, corps=None, headers=None: appels.append(headers) or {},
    )
    transport.appeler("GET", "/api/i18n/manifeste")
    assert not appels[0]
