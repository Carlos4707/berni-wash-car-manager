"""
Lot 11 — tranche 4b : support et diagnostic dans le GUI.

Le GUI n'affiche que le schéma expurgé `DiagnosticReponse` du lot 10 :
aucun secret, aucun champ brut, aucune stack trace.
"""

from datetime import datetime

from client.protocole.transport import TransportFactice

CHAMPS_INTERDITS = (
    "password_hash", "mot_de_passe", "cle_entreprise", "secret",
    "nom_base", "empreinte_materielle", "empreinte_request", "payload",
)


def test_creer_ticket_depuis_gui():
    """Le GUI crée un ticket via l'API, jamais en écriture locale."""
    from client.gui.support import creer_ticket

    transport = TransportFactice({
        "/api/support/tickets": {
            "id": "00000000-0000-0000-0000-000000000001",
            "entreprise_id": "00000000-0000-0000-0000-000000000002",
            "tenant_id": "00000000-0000-0000-0000-000000000003",
            "canal": "ESPACE_CLIENT", "etat": "NOUVELLE",
            "objet": "Test", "resume": "Résumé",
            "date_creation": datetime.now().isoformat(),
            "date_modification": datetime.now().isoformat(),
        },
    })
    ticket = creer_ticket(
        transport, canal="ESPACE_CLIENT", objet="Test", resume="Résumé",
    )
    assert ticket["etat"] == "NOUVELLE"
    assert transport.appels[-1][0] == "POST"


def test_diagnostic_expurge_affichable():
    """Le diagnostic est converti en lignes lisibles, sans champ interdit."""
    from client.gui.support import formater_diagnostic

    diagnostic = {
        "version_schema": "1.0.0",
        "dernier_contact": "2026-12-05T10:00:00Z",
        "etat_sync": "EN_LIGNE",
        "licence": {"statut": "actif", "date_echeance": "2027-01-04T00:00:00Z"},
        "poste": {"identifiant": "POSTE-11", "statut": "active"},
        "journaux": {
            "derniere_verification": "2026-12-05T10:00:00Z",
            "dernier_contact": "2026-12-05T10:00:00Z",
            "nombre_actions_support": 2,
        },
    }
    lignes = formater_diagnostic(diagnostic)
    texte = repr(lignes).lower()
    for champ in CHAMPS_INTERDITS:
        assert champ not in texte, f"Champ interdit affiché : {champ}"
    assert any("1.0.0" in ligne for ligne in lignes)


def test_diagnostic_sans_stacktrace():
    """Une erreur serveur n'est jamais affichée brute dans le GUI."""
    from client.gui.support import message_erreur

    message = message_erreur(RuntimeError("Traceback internes secrets"))
    assert "Traceback" not in message
    assert "secrets" not in message
