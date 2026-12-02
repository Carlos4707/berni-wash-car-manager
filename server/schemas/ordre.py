"""Schémas Pydantic — Lot 4 : ordres de lavage (CDC V3 §7.3)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from server.models.tenant_base import EtatOrdre


class LigneOrdreCreate(BaseModel):
    prestation_id: UUID
    prix_unitaire: float = Field(..., ge=0)
    quantite: int = Field(default=1, ge=1)


class LigneOrdreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    prestation_id: UUID
    prix_unitaire: float
    quantite: int


class OrdreCreate(BaseModel):
    client_id: UUID
    vehicule_id: UUID
    services: list[LigneOrdreCreate] = Field(..., min_length=1)
    observations: str | None = None
    devise: str = Field(default="BIF", min_length=3, max_length=8)


class OrdreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    numero_ordre: str
    client_id: UUID
    vehicule_id: UUID
    etat: EtatOrdre
    total: float
    devise: str
    observations: str | None = None
    ticket_depot: str
    code_remise: str
    code_remise_utilise: bool
    motif_annulation: str | None = None
    date_creation: datetime
    lignes: list[LigneOrdreResponse] = Field(default_factory=list)


class ChangementEtat(BaseModel):
    etat: EtatOrdre
    motif: str | None = None


class RemiseRequest(BaseModel):
    code_remise: str = Field(..., min_length=4)


class AffectationRequest(BaseModel):
    employe_ids: list[UUID] = Field(..., min_length=1)


class AffectationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    ordre_id: UUID
    employe_id: UUID
    date_affectation: datetime


class AffectationsResponse(BaseModel):
    ordre_id: UUID
    affectations: list[AffectationResponse]


class HistoriqueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    etat: EtatOrdre
    motif: str | None = None
    date_heure: datetime
