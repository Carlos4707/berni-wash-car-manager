"""
Lot 11 — tranche 4a : état de synchronisation affichable par le GUI.

Données lues depuis `device_state_local`, expiration 120 h (D2.2),
aucun mot de passe stocké en clair localement (D2.3/D2.5).
"""

from datetime import UTC, datetime, timedelta

from client.local.base import BaseLocale


def test_etat_sync_depuis_device_state_local(tmp_path):
    """Le statut affiché vient de `device_state_local`, sans secret."""
    from client.gui.etat_sync import lire_etat

    base = BaseLocale(tmp_path / "local.sqlite")
    base.initialiser()
    base.connexion.execute(
        "INSERT INTO device_state_local "
        "(device_id, tenant_id, installation_id, statut, derniere_sync_at, "
        " schema_version_local, date_expiration_autorisation) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("device-11", "tenant-11", "POSTE-11", "HORS_LIGNE",
         "2026-12-05T10:00:00+00:00", 1, "2026-12-10T10:00:00+00:00"),
    )
    base.connexion.commit()
    etat = lire_etat(base)
    assert etat["statut"] == "HORS_LIGNE"
    assert etat["operations_en_attente"] >= 0
    assert "password" not in repr(etat).lower()
    base.fermer()


def test_expiration_120h_bloque_ecritures(tmp_path):
    """Au-delà de 120 h sans contact serveur, les écritures sont bloquées."""
    from client.gui.etat_sync import peut_ecrire

    base = BaseLocale(tmp_path / "local.sqlite")
    base.initialiser()
    expire = (datetime.now(UTC) - timedelta(hours=121)).isoformat()
    base.connexion.execute(
        "INSERT INTO device_state_local "
        "(device_id, tenant_id, installation_id, statut, "
        " schema_version_local, date_expiration_autorisation) VALUES (?, ?, ?, ?, ?, ?)",
        ("device-11", "tenant-11", "POSTE-11", "HORS_LIGNE", 1, expire),
    )
    base.connexion.commit()
    assert peut_ecrire(base) is False
    base.fermer()


def test_sans_device_state_pas_ecriture(tmp_path):
    """Sans état local, aucune écriture n'est autorisée (fail-closed)."""
    from client.gui.etat_sync import peut_ecrire

    base = BaseLocale(tmp_path / "local.sqlite")
    base.initialiser()
    assert peut_ecrire(base) is False
    base.fermer()
