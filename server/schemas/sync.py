"""Schémas Pydantic de la synchronisation (Lot 9).

Le client n'est jamais cru sur le tenant, le rôle ou la permission :
ces valeurs sont dérivées côté serveur du JWT et du registre central.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class OperationSyncEntree(BaseModel):
    """Une opération telle que poussée par le poste (contrat versionné)."""

    operation_id: uuid.UUID
    tenant_id: uuid.UUID
    machine_id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    entity_type: str = Field(min_length=1, max_length=64)
    entity_id: uuid.UUID
    operation_type: str = Field(min_length=1, max_length=64)
    payload: dict
    empreinte_request: str = Field(min_length=64, max_length=64)
    base_version: int = Field(default=1, ge=1)
    version_payload: int = Field(default=1, ge=1)
    horodatage_client: datetime


class PushEntree(BaseModel):
    """Lot d'opérations, taille limitée pour éviter les abus."""

    operations: list[OperationSyncEntree] = Field(min_length=1, max_length=100)


class ResultatOperation(BaseModel):
    """Résultat explicite par opération, sans détail interne."""

    operation_id: uuid.UUID
    etat: str
    resultat: dict | None = None
    motif: str | None = None


class PushReponse(BaseModel):
    resultats: list[ResultatOperation]


class PullItem(BaseModel):
    """Changement distant renvoyé au poste, lié à son tenant."""

    sequence: int
    tenant_id: uuid.UUID
    operation_id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    operation_type: str
    payload: dict
    horodatage_serveur: datetime


class PullReponse(BaseModel):
    items: list[PullItem]
    next_cursor: int
    has_more: bool
    server_time: datetime


class CheckpointEntree(BaseModel):
    machine_id: uuid.UUID
    curseur: int = Field(ge=0)
    nombre_operations: int = Field(default=0, ge=0)


class DecisionConflitEntree(BaseModel):
    """Décision utilisateur sur un conflit (D2.1, jamais de fusion silencieuse)."""

    decision: str = Field(pattern="^(ACCEPTER_REJOUER|ABANDONNER)$")
    motif: str = Field(min_length=3, max_length=500)


class EtatReponse(BaseModel):
    machine_id: uuid.UUID
    statut: str
    derniere_sync: datetime | None
    operations_en_attente: int
    operations_en_conflit: int
    version_client: str | None = None
    date_expiration_autorisation: datetime | None = None
    avertissement: str | None = None
