"""
Schémas Pydantic — Lot 3 : catalogue (catégories, prestations, tarifs).
"""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from server.models.tenant_base import TypeClient


class CategorieCreate(BaseModel):
    nom: str = Field(..., min_length=1, max_length=64)
    description: str | None = None


class CategorieResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    nom: str
    description: str | None = None


class PrestationCreate(BaseModel):
    nom: str = Field(..., min_length=1, max_length=128)
    description: str | None = None
    duree_minutes: int | None = Field(None, ge=1, le=1440)


class PrestationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    nom: str
    description: str | None = None
    duree_minutes: int | None = None
    actif: bool


class TarifCreate(BaseModel):
    prestation_id: UUID
    categorie_id: UUID
    prix: float = Field(..., gt=0)
    devise: str = Field(default="BIF", min_length=3, max_length=8)


class TarifResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    prestation_id: UUID
    categorie_id: UUID
    prix: float
    devise: str
    actif: bool


class ClientCreate(BaseModel):
    type_client: TypeClient
    nom: str = Field(..., min_length=1, max_length=128)
    postnom: str | None = Field(None, max_length=128)
    raison_sociale: str | None = Field(None, max_length=255)
    telephone: str | None = Field(None, max_length=32)
    email: str | None = Field(None, max_length=128)
    adresse: str | None = None

    @model_validator(mode="after")
    def _raison_sociale_pro(self):
        """La raison sociale est obligatoire pour un client professionnel."""
        if (
            self.type_client == TypeClient.PROFESSIONNEL
            and not (self.raison_sociale or "").strip()
        ):
            raise ValueError(
                "La raison sociale est obligatoire pour un client professionnel."
            )
        return self


class ClientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    type_client: TypeClient
    nom: str
    postnom: str | None = None
    raison_sociale: str | None = None
    telephone: str | None = None
    email: str | None = None
    adresse: str | None = None
    actif: bool


class VehiculeCreate(BaseModel):
    client_id: UUID
    plaque: str = Field(..., min_length=1, max_length=32)
    marque: str | None = Field(None, max_length=64)
    modele: str | None = Field(None, max_length=64)
    categorie_id: UUID | None = None
    couleur: str | None = Field(None, max_length=64)
    observations: str | None = None


class VehiculeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    client_id: UUID
    plaque: str
    marque: str | None = None
    modele: str | None = None
    categorie_id: UUID | None = None
    couleur: str | None = None
    observations: str | None = None
    actif: bool


class ProprietaireResponse(BaseModel):
    client_id: UUID
    date_debut: str
    date_fin: str | None = None


class ChangementProprietaire(BaseModel):
    client_id: UUID
