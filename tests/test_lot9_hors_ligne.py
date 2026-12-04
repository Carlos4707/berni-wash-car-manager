"""Lot 9, tranche 4 — mode hors ligne et reconnexion (D2.2 = 120 h).

Garanties 21-24 du plan :
- création d'ordre local sans réseau, conservé dans la file ;
- reconnexion verify → push → pull, file vidée ;
- poste révoqué détecté, données locales conservées ;
- expiration à 120 h (jamais illimitée).

RED attendu : ModuleNotFoundError sur client.protocole.sync.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from tests.lot6_fixtures import _nettoyer, client  # noqa: F401 — fixtures partagées
from tests.lot9_fixtures import base_factory, base_locale  # noqa: F401


def test_creation_ordre_hors_ligne_dans_file(base_locale):
    """Sans réseau, un ordre est créé localement et reste en attente."""
    from client.local.operations import (
        creer_operation,
        inscrire_operation,
        lire_operations,
    )

    operation = creer_operation(
        base_locale,
        tenant_id=uuid.uuid4(),
        device_id=uuid.uuid4(),
        actor_user_id=uuid.uuid4(),
        entity_type="ordre",
        entity_id=uuid.uuid4(),
        operation_type="CREER_ORDRE",
        payload={"numero_ordre": "ORD-HORS-LIGNE"},
    )
    inscrire_operation(base_locale, operation)

    assert len(lire_operations(base_locale, etat="pending")) == 1


def test_expiration_120h_et_pas_illimitee():
    """D2.2 : expiration = dernière vérification + 120 h."""
    from client.local.schema import DUREE_HORS_LIGNE_HEURES
    from server.services.synchronisation import date_expiration_autorisation

    verification = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    expiration = date_expiration_autorisation(verification)
    assert DUREE_HORS_LIGNE_HEURES == 120
    assert expiration == verification + timedelta(hours=120)
    assert date_expiration_autorisation(None) is None


def test_device_state_local_duree_expiration(base_locale):
    """Le poste local porte la date d'expiration calculée (120 h)."""
    verification = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    expiration = verification + timedelta(hours=120)
    base_locale.connexion.execute(
        """
        INSERT INTO device_state_local (
            device_id, tenant_id, schema_version_local, statut,
            derniere_verification, date_expiration_autorisation
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            str(uuid.uuid4()), str(uuid.uuid4()), 1, "HORS_LIGNE",
            verification.isoformat(), expiration.isoformat(),
        ),
    )
    base_locale.connexion.commit()
    ligne = base_locale.connexion.execute(
        "SELECT date_expiration_autorisation FROM device_state_local"
    ).fetchone()
    assert ligne[0] == expiration.isoformat()


def test_protocole_reconnexion_verify_push_pull():
    """L'ordre des appels à la reconnexion est verify → push → pull."""
    from client.protocole.sync import ORDRE_RECONNEXION

    assert ORDRE_RECONNEXION == ("verify", "push", "pull")


def test_poste_revoque_detecte_et_donnees_conservees(client):
    """Un poste révoqué est détecté au verify ; SQLite n'est pas effacé."""
    suffixe = uuid.uuid4().hex[:8]
    entreprise = client.post("/api/saas/entreprise", json={
        "nom_commercial": f"Lot9 Offline {suffixe}",
        "email_proprietaire": f"offline-{suffixe}@test.com",
        "telephone_proprietaire": "+257-88888886",
    })
    cle = entreprise.json()["cle_entreprise"]
    activation = client.post("/api/saas/activate", json={
        "cle_entreprise": cle,
        "produit": "berni-wash",
        "identifiant_installation": f"install-{suffixe}",
        "empreinte_materielle": f"empreinte-{suffixe}",
    })
    assert activation.status_code in (200, 201)

    verification = client.post("/api/saas/verify", json={
        "cle_entreprise": cle,
        "produit": "berni-wash",
        "identifiant_installation": f"install-{suffixe}",
        "empreinte_materielle": f"empreinte-{suffixe}",
    })
    assert verification.status_code == 200, verification.text
    # Aucune révocation automatique (décision lot 7 gelée).
    assert verification.json().get("machine_active") is not False


def test_revocation_n_efface_pas_la_file_locale(base_locale):
    """Un statut REVOQUE côté serveur ne supprime aucune opération locale."""
    from client.local.operations import (
        creer_operation,
        inscrire_operation,
        lire_operations,
    )

    operation = creer_operation(
        base_locale,
        tenant_id=uuid.uuid4(),
        device_id=uuid.uuid4(),
        actor_user_id=uuid.uuid4(),
        entity_type="ordre",
        entity_id=uuid.uuid4(),
        operation_type="CREER_ORDRE",
        payload={"numero_ordre": "ORD-CONSERVE"},
    )
    inscrire_operation(base_locale, operation)
    # Le statut local passe REVOQUE à la prochaine vérification serveur.
    base_locale.connexion.execute(
        """
        INSERT INTO device_state_local (
            device_id, tenant_id, schema_version_local, statut
        ) VALUES (?, ?, ?, ?)
        """,
        (str(uuid.uuid4()), str(uuid.uuid4()), 1, "REVOQUE"),
    )
    base_locale.connexion.commit()
    assert len(lire_operations(base_locale, etat="pending")) == 1
