"""Schémas Pydantic — Lot 5 : facturation et paiements (CDC V3 §7.5)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from server.models.finance import EtatFacture, MoyenPaiement


def _devise_valide(v: str) -> str:
    d = v.strip().upper()
    if len(d) != 3 or not d.isalpha():
        raise ValueError("La devise doit être un code ISO à 3 lettres.")
    return d


class LigneFactureCreate(BaseModel):
    ordre_ligne_id: UUID | None = None
    prestation_id: UUID | None = None
    libelle: str = Field(..., min_length=1, max_length=255)
    prix_unitaire: float = Field(..., ge=0)
    quantite: int = Field(default=1, ge=1)
    taux_taxe: float = Field(default=0, ge=0, le=100)


class LigneFactureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    libelle: str
    prix_unitaire: float
    quantite: int
    taux_taxe: float
    montant_ligne: float
    devise: str


class FactureCreate(BaseModel):
    ordre_id: UUID | None = None
    client_id: UUID
    lignes: list[LigneFactureCreate] = Field(..., min_length=1)
    devise: str = Field(default="BIF", min_length=3, max_length=8)
    taux_taxe: float = Field(default=0, ge=0, le=100)
    date_echeance: datetime | None = None
    cle_idempotence: UUID
    note: str | None = None

    @field_validator("devise")
    @classmethod
    def normaliser_devise(cls, v: str) -> str:
        return _devise_valide(v)


class FactureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    numero_facture: str
    client_id: UUID
    statut: EtatFacture
    sous_total: float
    montant_taxe: float
    total: float
    montant_paye: float
    montant_avoirs: float
    solde: float
    solde_credit_client: bool = False
    devise: str
    taux_taxe: float
    motif_annulation: str | None = None
    date_creation: datetime
    date_validation: datetime | None = None
    lignes: list[LigneFactureResponse] = Field(default_factory=list)


class HistoriqueFactureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    etat_avant: str | None = None
    etat_apres: str
    motif: str | None = None
    date_heure: datetime


class ValidationFacture(BaseModel):
    cle_idempotence: UUID


class AnnulationFacture(BaseModel):
    motif: str = Field(..., min_length=3)
    cle_idempotence: UUID


class SoldeResponse(BaseModel):
    facture_id: UUID
    total: float
    montant_paye: float
    montant_avoirs: float
    solde: float
    solde_credit_client: bool = False
    devise: str


class PaiementCreate(BaseModel):
    facture_id: UUID
    montant: float = Field(..., gt=0)
    devise: str = Field(default="BIF", min_length=3, max_length=8)
    moyen: MoyenPaiement
    reference_externe: str | None = Field(default=None, max_length=64)
    est_acompte: bool = False
    session_caisse_id: UUID | None = None
    cle_idempotence: UUID

    @field_validator("devise")
    @classmethod
    def normaliser_devise(cls, v: str) -> str:
        return _devise_valide(v)


class PaiementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    numero_paiement: str
    facture_id: UUID
    montant: float
    devise: str
    moyen: MoyenPaiement
    est_acompte: bool
    date_paiement: datetime


class RecuResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    numero_recu: str
    paiement_id: UUID
    contenu_snapshot: str
    date_edition: datetime


class AvoirCreate(BaseModel):
    facture_id: UUID
    montant: float = Field(..., gt=0)
    devise: str = Field(default="BIF", min_length=3, max_length=8)
    motif: str = Field(..., min_length=3)
    cle_idempotence: UUID

    @field_validator("devise")
    @classmethod
    def normaliser_devise(cls, v: str) -> str:
        return _devise_valide(v)


class AvoirResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    numero_avoir: str
    facture_id: UUID
    montant: float
    devise: str
    motif: str
    date_creation: datetime


class RemboursementCreate(BaseModel):
    paiement_id: UUID
    montant: float = Field(..., gt=0)
    devise: str = Field(default="BIF", min_length=3, max_length=8)
    motif: str = Field(..., min_length=3)
    cle_idempotence: UUID

    @field_validator("devise")
    @classmethod
    def normaliser_devise(cls, v: str) -> str:
        return _devise_valide(v)


class RemboursementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    numero_remboursement: str
    paiement_id: UUID
    montant: float
    devise: str
    motif: str
    date_creation: datetime
