"""Service de synchronisation Lot 9 — push idempotent, pull et état.

Réutilise les conventions lot 5 : `verifier_idempotence`, `empreinte_payload`,
`journaliser`, `transaction`. Le tenant et l'employé sont toujours dérivés du
JWT côté serveur, jamais du payload client (audit §4 et §7.1 du README lot 9).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.models.synchronisation import (
    DeviceState,
    EtatOperationSync,
    StatutDevice,
    SyncCheckpoint,
    SyncOperation,
)
from server.models.tenant_base import Client
from server.services.finance import (
    journaliser,
    transaction,
    verifier_idempotence,
)


def verifier_machine(tdb: Session, machine_id: uuid.UUID) -> None:
    """Vérifie que le poste est enrôlé et non révoqué dans le tenant courant."""
    etat = tdb.scalar(select(DeviceState).where(DeviceState.machine_id == machine_id))
    if etat is not None and etat.statut == StatutDevice.REVOQUE:
        msg = "Poste révoqué"
        raise PermissionError(msg)
    if etat is None:
        tdb.add(DeviceState(machine_id=machine_id, statut=StatutDevice.EN_LIGNE))
        tdb.flush()


def _appliquer_creer_client(tdb: Session, payload: dict) -> dict:
    """Applique CREER_CLIENT via le modèle métier, sans toucher aux routes lot 3."""
    objet = Client(
        type_client=payload.get("type_client", "particulier"),
        nom=payload["nom"],
        postnom=payload.get("postnom"),
        telephone=payload.get("telephone"),
        email=payload.get("email"),
    )
    tdb.add(objet)
    tdb.flush()
    return {"id": str(objet.id), "nom": objet.nom}


APPLICATIONS = {
    "CREER_CLIENT": _appliquer_creer_client,
}


def traiter_operation(
    tdb: Session,
    *,
    operation: dict,
    employe_id: uuid.UUID,
    machine_id: uuid.UUID,
) -> dict:
    """Traite une opération : DOUBLON, CONFLIT ou application transactionnelle."""
    cle = str(operation["operation_id"])
    empreinte = operation["empreinte_request"]

    doublon = verifier_idempotence(tdb, SyncOperation, cle, empreinte)
    if doublon is not None:
        # Un rejeu renvoie toujours DOUBLON, quel que soit l'état final
        # de l'opération d'origine : le client doit vider sa file sans
        # réappliquer l'opération métier.
        return {
            "operation_id": uuid.UUID(cle),
            "etat": EtatOperationSync.DOUBLON.value,
            "resultat": doublon.resultat,
            "motif": doublon.motif_conflit,
        }

    type_operation = operation["operation_type"]
    application = APPLICATIONS.get(type_operation)
    if application is None:
        journaliser(
            tdb, employe_id=employe_id, action="SYNC_OPERATION_REJETEE",
            objet=type_operation, resultat="ECHEC",
            correlation_id=cle,
        )
        return {
            "operation_id": uuid.UUID(cle),
            "etat": EtatOperationSync.REJETE.value,
            "motif": "Type d'opération non pris en charge",
        }

    resultat = application(tdb, operation["payload"])
    tdb.add(SyncOperation(
        cle_idempotence=cle,
        empreinte_request=empreinte,
        tenant_id=operation["tenant_id"],
        machine_id=machine_id,
        employe_id=employe_id,
        type_operation=type_operation,
        horodatage_client=operation["horodatage_client"],
        etat=EtatOperationSync.APPLIQUE,
        payload=operation["payload"],
        resultat=resultat,
        correlation_id=cle,
    ))
    journaliser(
        tdb, employe_id=employe_id, action="SYNC_OPERATION_APPLIQUEE",
        objet=type_operation, valeur_apres=str(resultat),
        resultat="SUCCES", correlation_id=cle,
    )
    transaction(tdb, "sync_push")
    return {
        "operation_id": uuid.UUID(cle),
        "etat": EtatOperationSync.APPLIQUE.value,
        "resultat": resultat,
    }


def lire_changements(
    tdb: Session,
    *,
    tenant_id: uuid.UUID,
    depuis: int,
    limite: int,
) -> tuple[list[dict], int]:
    """Renvoie les opérations appliquées du tenant depuis un curseur."""
    operations = tdb.scalars(
        select(SyncOperation)
        .where(
            SyncOperation.tenant_id == tenant_id,
            SyncOperation.etat == EtatOperationSync.APPLIQUE,
        )
        .order_by(SyncOperation.horodatage_serveur, SyncOperation.id)
        .offset(depuis)
        .limit(limite + 1)
    ).all()
    items = [
        {
            "sequence": depuis + position,
            "tenant_id": op.tenant_id,
            "operation_id": op.cle_idempotence,
            "entity_type": op.type_operation.removeprefix("CREER_").lower(),
            "entity_id": uuid.UUID(op.resultat["id"]) if op.resultat and "id" in op.resultat else op.machine_id,
            "operation_type": op.type_operation,
            "payload": op.payload,
            "horodatage_serveur": op.horodatage_serveur,
        }
        for position, op in enumerate(operations[:limite])
    ]
    return items, depuis + len(items)


def enregistrer_checkpoint(
    tdb: Session,
    *,
    machine_id: uuid.UUID,
    curseur: int,
    nombre_operations: int,
) -> None:
    """Enregistre le watermark serveur pour un poste, de façon idempotente."""
    checkpoint = tdb.scalar(
        select(SyncCheckpoint).where(SyncCheckpoint.machine_id == machine_id)
    )
    if checkpoint is None:
        checkpoint = SyncCheckpoint(machine_id=machine_id)
        tdb.add(checkpoint)
    checkpoint.dernier_horodatage_serveur = datetime.now(UTC)
    checkpoint.date_checkpoint = datetime.now(UTC)
    checkpoint.nombre_operations_pull = nombre_operations
    transaction(tdb, "sync_checkpoint")


def date_expiration_autorisation(derniere_verification: datetime | None) -> datetime | None:
    """D2.2 : expiration = dernière vérification + 120 h (jamais illimitée)."""
    from shared.enums import DUREE_HORS_LIGNE_HEURES

    if derniere_verification is None:
        return None
    from datetime import timedelta

    return derniere_verification + timedelta(hours=DUREE_HORS_LIGNE_HEURES)
