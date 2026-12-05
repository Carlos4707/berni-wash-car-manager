"""
Lot 10 — tranche 2 : diagnostic support expurgé (D3.5).

Le diagnostic est une liste blanche : jamais de secret, hash, clé,
nom de base technique complet, empreinte matérielle, payload financier
ni donnée métier complète d'un autre tenant.
"""

import pytest

from tests.lot6_fixtures import client, contexte  # noqa: F401
from tests.lot10_fixtures import contexte_support  # noqa: F401

CHAMPS_INTERDITS = (
    "password_hash", "mot_de_passe", "cle_entreprise", "cle", "secret",
    "access_token", "refresh_token", "nom_base", "empreinte_materielle",
    "empreinte_request", "payload", "details", "signature", "db_password",
)


def test_diagnostic_contient_champs_autorises(client, contexte_support):
    """Le diagnostic agrège version, dernier contact, sync, licence et poste."""
    headers = contexte_support[0]
    ticket = client.post("/api/support/tickets", headers=headers, json={
        "canal": "ESPACE_CLIENT", "objet": "Diagnostic test",
        "resume": "Vérification du diagnostic support.",
    })
    assert ticket.status_code == 201, ticket.text
    tid = ticket.json()["id"]

    rep = client.get(f"/api/support/tickets/{tid}/diagnostic", headers=headers)
    assert rep.status_code == 200, rep.text
    data = rep.json()
    assert "version_schema" in data
    assert "dernier_contact" in data
    assert "etat_sync" in data
    assert "abonnement" in data
    assert "poste" in data
    assert "journaux" in data


def test_diagnostic_sans_secret_ni_donnee_metier(client, contexte_support):
    """Aucun champ interdit n'apparaît, même imbriqué dans la réponse."""
    headers = contexte_support[0]
    ticket = client.post("/api/support/tickets", headers=headers, json={
        "canal": "EMAIL", "objet": "Fuite diagnostic",
        "resume": "Contrôle d'expurgation.",
    })
    tid = ticket.json()["id"]
    texte = client.get(
        f"/api/support/tickets/{tid}/diagnostic", headers=headers,
    ).text.lower()
    for champ in CHAMPS_INTERDITS:
        assert champ.lower() not in texte, f"Champ interdit présent : {champ}"


def test_diagnostic_poste_identifiant_tronque(client, contexte_support):
    """L'identifiant d'installation est tronqué dans le diagnostic."""
    headers = contexte_support[0]
    ticket = client.post("/api/support/tickets", headers=headers, json={
        "canal": "TELEPHONE", "objet": "Poste tronqué",
        "resume": "Vérification de la troncature.",
    })
    tid = ticket.json()["id"]
    data = client.get(
        f"/api/support/tickets/{tid}/diagnostic", headers=headers,
    ).json()
    identifiant = data["poste"].get("identifiant", "")
    assert len(identifiant) <= 8


def test_diagnostic_refuse_sans_permission(client, contexte_support):
    """Un employé sans support:read ne peut pas lire le diagnostic."""
    headers, cle, _ = contexte_support
    client.post("/api/tenant/employes", headers=headers, json={
        "cle_entreprise": cle,
        "employe": {
            "code_employe": "LAVEURDIAG", "nom": "Laveur", "postnom": "Diag",
            "mot_de_passe": "secret123", "role_nom": "Laveur",
        },
    })
    token = client.post("/api/tenant/login", json={
        "cle_entreprise": cle, "code_employe": "LAVEURDIAG",
        "mot_de_passe": "secret123",
    })
    h = {"Authorization": f"Bearer {token.json()['access_token']}"}
    ticket = client.post("/api/support/tickets", headers=headers, json={
        "canal": "ESPACE_CLIENT", "objet": "Diagnostic permissions",
        "resume": "Vérification 403.",
    })
    tid = ticket.json()["id"]
    assert client.get(
        f"/api/support/tickets/{tid}/diagnostic", headers=h,
    ).status_code == 403
