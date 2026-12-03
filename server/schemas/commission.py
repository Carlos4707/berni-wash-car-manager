"""Schémas Pydantic — Lot 6 : commissions (CDC V3 §7.4)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from server.models.commission import (
    EtatCommission,
    PorteeRegle,
    TypeAjustement,
)
from server.models.finance import MoyenPaiement


class _Modele(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _devise_valide(devise: str) -> str:
    """Devise ISO courte (3 lettres majuscules), BIF par défaut ailleurs."""
    d = devise.strip().upper()
    if len(d) != 3 or not d.isalpha():
        raise ValueError("La devise doit être un code ISO à 3 lettres.")
    return d


class RegleCommissionCreate(BaseModel):
    portee: PorteeRegle
    prestation_id: uuid.UUID | None = None
    employe_id: uuid.UUID | None = None
    taux: float = Field(ge=0, le=100)
    libelle: str | None = None
    cle_idempotence: uuid.UUID


class RegleCommissionResponse(_Modele):
    id: uuid.UUID
    portee: PorteeRegle
    prestation_id: uuid.UUID | None = None
    employe_id: uuid.UUID | None = None
    taux: float
    libelle: str | None = None
    active: bool
    date_creation: datetime


class CommissionCalculCreate(BaseModel):
    ordre_id: uuid.UUID
    employe_id: uuid.UUID
    cle_idempotence: uuid.UUID


class LigneCommissionResponse(_Modele):
    id: uuid.UUID
    numero_commission: str
    ordre_id: uuid.UUID
    facture_id: uuid.UUID | None = None
    ligne_facture_id: uuid.UUID | None = None
    employe_id: uuid.UUID
    regle_id: uuid.UUID | None = None
    portee_regle: PorteeRegle | None = None
    taux_applique: float
    base_calcul: float
    montant: float
    devise: str
    etat: EtatCommission
    motif: str | None = None
    date_calcul: datetime
    date_approbation: datetime | None = None
    date_paiement: datetime | None = None


class CommissionResponse(_Modele):
    id: uuid.UUID
    numero_commission: str
    ordre_id: uuid.UUID
    facture_id: uuid.UUID | None = None
    ligne_facture_id: uuid.UUID | None = None
    employe_id: uuid.UUID
    regle_id: uuid.UUID | None = None
    portee_regle: PorteeRegle | None = None
    taux_applique: float
    base_calcul: float
    montant: float
    devise: str
    etat: EtatCommission
    motif: str | None = None
    date_calcul: datetime
    date_approbation: datetime | None = None
    date_paiement: datetime | None = None
    historique: list["HistoriqueCommissionResponse"] = Field(default_factory=list)
    ajustements: list["AjustementCommissionResponse"] = Field(default_factory=list)
    paiements: list["PaiementCommissionResponse"] = Field(default_factory=list)


class HistoriqueCommissionResponse(_Modele):
    etat_avant: str | None = None
    etat_apres: str
    motif: str | None = None
    date_heure: datetime


class ActionCommission(BaseModel):
    cle_idempotence: uuid.UUID


class AnnulationCommission(BaseModel):
    motif: str = Field(min_length=3)
    cle_idempotence: uuid.UUID


class ApprobationCommission(BaseModel):
    cle_idempotence: uuid.UUID


class AjustementCommissionCreate(BaseModel):
    type_ajustement: TypeAjustement
    montant_apres: float = Field(ge=0)
    motif: str = Field(min_length=3)
    avoir_id: uuid.UUID | None = None
    remboursement_id: uuid.UUID | None = None
    ordre_id: uuid.UUID | None = None
    cle_idempotence: uuid.UUID


class AjustementCommissionResponse(_Modele):
    id: uuid.UUID
    numero_ajustement: str
    commission_id: uuid.UUID
    type_ajustement: TypeAjustement
    montant_avant: float
    montant_apres: float
    delta: float
    devise: str
    motif: str
    date_creation: datetime


class PaiementCommissionCreate(BaseModel):
    montant: float = Field(gt=0)
    devise: str
    moyen: MoyenPaiement
    cle_idempotence: uuid.UUID


class PaiementCommissionResponse(_Modele):
    id: uuid.UUID
    numero_paiement_commission: str
    commission_id: uuid.UUID
    montant: float
    devise: str
    moyen: MoyenPaiement
    date_paiement: datetime


CommissionResponse.model_rebuild()
