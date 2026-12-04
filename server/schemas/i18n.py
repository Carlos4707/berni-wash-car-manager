"""Schémas Pydantic — Lot 8 : internationalisation."""

import uuid

from pydantic import BaseModel, ConfigDict, Field

from server.models.localisation import Langue


class PreferenceLangueCreate(BaseModel):
    employe_id: uuid.UUID
    langue_interface: Langue
    langue_notifications: Langue
    langue_documents: Langue


class PreferenceLangueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    employe_id: uuid.UUID
    langue_interface: Langue
    langue_notifications: Langue
    langue_documents: Langue


class CatalogueResponse(BaseModel):
    langue: str
    nom: str
    revue: bool
    cles: list[str] = Field(default_factory=list)
