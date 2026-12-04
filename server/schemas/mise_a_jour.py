"""Schémas Pydantic — Lot 8 : mises à jour."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from server.models.mise_a_jour import DecisionMiseAJour


class VersionCreate(BaseModel):
    version: str
    notes: str
    prerequis: str | None = None
    signature: str
    somme_checksum: str
    critique: bool = False


class VersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: str
    notes: str
    prerequis: str | None = None
    critique: bool
    urgence: str | None = None
    version_minimale: str | None = None
    date_publication: datetime


class VerificationCreate(BaseModel):
    version: str
    signature: str
    somme_checksum: str


class DecisionCreate(BaseModel):
    version: str
    decision: DecisionMiseAJour
    cle_idempotence: uuid.UUID


class DecisionResponse(BaseModel):
    decision: DecisionMiseAJour
    idempotent: bool
