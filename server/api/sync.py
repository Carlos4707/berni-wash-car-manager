"""Routes — Lot 9 : synchronisation bidirectionnelle des postes.

Toutes les routes exigent un JWT. Le tenant est dérivé du JWT via
`get_current_employe` ; le `tenant_id` envoyé par le client est comparé au
contexte authentifié, jamais cru aveuglément (audit §4 et §7.1).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe
from server.models.registre import Tenant
from server.models.synchronisation import (
    DeviceState,
    EtatOperationSync,
    StatutDevice,
    SyncOperation,
)
from server.models.tenant_base import Employe
from server.schemas.sync import (
    CheckpointEntree,
    DecisionConflitEntree,
    EtatReponse,
    PullReponse,
    PushEntree,
    PushReponse,
    ResultatOperation,
)
from server.services.finance import journaliser, transaction
from server.services.synchronisation import (
    date_expiration_autorisation,
    enregistrer_checkpoint,
    lire_changements,
    traiter_operation,
    verifier_machine,
)

router = APIRouter(prefix="/api/sync", tags=["Lot 9 — Synchronisation"])
Auth = tuple[Employe, Session, Tenant]


def _employe_id(auth: Auth) -> uuid.UUID:
    """Extrait l'identifiant employé authentifié du contexte JWT."""
    return auth[0].id


def _tenant_id(auth: Auth) -> uuid.UUID:
    """Extrait le tenant authentifié du registre central."""
    return auth[2].id


def _verifier_machine(tdb: Session, machine_id: uuid.UUID) -> None:
    """Revérifie le poste dans la base tenant ; 403 si révoqué."""
    try:
        verifier_machine(tdb, machine_id)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc),
        ) from exc


@router.post("/push", response_model=PushReponse)
def push(entree: PushEntree, auth: Auth = Depends(get_current_employe)) -> PushReponse:
    """Reçoit un lot d'opérations et renvoie un résultat explicite par clé."""
    _, tdb, _ = auth
    resultats: list[ResultatOperation] = []
    for operation in entree.operations:
        machine_id = operation.machine_id
        _verifier_machine(tdb, machine_id)
        if operation.tenant_id != _tenant_id(auth):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant incohérent avec la session",
            )
        resultats.append(ResultatOperation.model_validate(traiter_operation(
            tdb,
            operation=operation.model_dump(mode="python"),
            employe_id=_employe_id(auth),
            machine_id=machine_id,
        )))
    return PushReponse(resultats=resultats)


@router.get("/pull", response_model=PullReponse)
def pull(
    machine_id: uuid.UUID,
    depuis: int = 0,
    limit: int = 50,
    auth: Auth = Depends(get_current_employe),
) -> PullReponse:
    """Renvoie les changements du tenant authentifié, paginés."""
    _, tdb, _ = auth
    _verifier_machine(tdb, machine_id)
    items, curseur = lire_changements(
        tdb, tenant_id=_tenant_id(auth), depuis=depuis, limite=min(limit, 100),
    )
    return PullReponse(
        items=items,
        next_cursor=curseur,
        has_more=len(items) >= min(limit, 100),
        server_time=datetime.now(UTC),
    )


@router.post("/checkpoint", status_code=status.HTTP_200_OK)
def checkpoint(
    entree: CheckpointEntree,
    auth: Auth = Depends(get_current_employe),
) -> dict:
    """Enregistre le watermark après application locale réussie."""
    _, tdb, _ = auth
    _verifier_machine(tdb, entree.machine_id)
    enregistrer_checkpoint(
        tdb,
        machine_id=entree.machine_id,
        curseur=entree.curseur,
        nombre_operations=entree.nombre_operations,
    )
    return {"machine_id": str(entree.machine_id), "curseur": entree.curseur}


@router.get("/etat", response_model=EtatReponse)
def etat(
    machine_id: uuid.UUID,
    auth: Auth = Depends(get_current_employe),
) -> EtatReponse:
    """État visible du poste, sans secret ni nom de base technique."""
    _, tdb, _ = auth
    _verifier_machine(tdb, machine_id)
    device = tdb.scalar(select(DeviceState).where(DeviceState.machine_id == machine_id))
    en_attente = tdb.scalar(
        select(DeviceState.operations_en_attente).where(
            DeviceState.machine_id == machine_id
        )
    ) or 0
    en_conflit = tdb.scalar(
        select(func.count())
        .select_from(SyncOperation)
        .where(
            SyncOperation.machine_id == machine_id,
            SyncOperation.etat == EtatOperationSync.CONFLIT,
        )
    ) or 0
    return EtatReponse(
        machine_id=machine_id,
        statut=device.statut.value if device else StatutDevice.EN_LIGNE.value,
        derniere_sync=device.derniere_sync if device else None,
        operations_en_attente=en_attente,
        operations_en_conflit=en_conflit,
        version_client=device.version_client if device else None,
        date_expiration_autorisation=date_expiration_autorisation(
            device.derniere_verification if device else None
        ),
        avertissement=device.avertissement if device else None,
    )


@router.post("/conflit/{operation_id}", status_code=status.HTTP_200_OK)
def decider_conflit(
    operation_id: uuid.UUID,
    entree: DecisionConflitEntree,
    auth: Auth = Depends(get_current_employe),
) -> dict:
    """Trace une décision de résolution sans jamais écraser une valeur locale."""
    employe, tdb, _ = auth
    exiger_permission(tdb, employe, "sync:conflict")
    operation = tdb.scalar(
        select(SyncOperation).where(
            SyncOperation.cle_idempotence == str(operation_id),
        )
    )
    if operation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Conflit introuvable",
        )
    operation.etat = EtatOperationSync.REJETE if entree.decision == "ABANDONNER" else EtatOperationSync.EN_ATTENTE
    operation.decision_conflit = entree.decision
    operation.date_decision = datetime.now(UTC)
    operation.motif_conflit = entree.motif
    journaliser(
        tdb,
        employe_id=employe.id,
        action="SYNC_CONFLIT_DECISION",
        objet=str(operation_id),
        valeur_apres=entree.decision,
        motif=entree.motif,
        resultat="SUCCES",
        correlation_id=str(operation_id),
    )
    transaction(tdb, "sync_conflit_decision")
    return {"operation_id": str(operation_id), "decision": entree.decision}
