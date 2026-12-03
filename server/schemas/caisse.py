"""Schémas Pydantic — Lot 5 : caisse et finances (CDC V3 §7.6)."""

import enum
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from server.models.finance import MoyenPaiement, NatureMouvement, StatutSessionCaisse


def _devise_valide(v: str) -> str:
    d = v.strip().upper()
    if len(d) != 3 or not d.isalpha():
        raise ValueError("La devise doit être un code ISO à 3 lettres.")
    return d


class OuvertureCaisse(BaseModel):
    fonds_initial: float = Field(..., ge=0)
    devise: str = Field(default="BIF", min_length=3, max_length=8)
    cle_idempotence: UUID

    @field_validator("devise")
    @classmethod
    def normaliser_devise(cls, v: str) -> str:
        return _devise_valide(v)


class SessionCaisseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    numero_session: str
    employe_id: UUID
    statut: StatutSessionCaisse
    fonds_initial: float
    devise: str
    date_ouverture: datetime
    date_fermeture: datetime | None = None
    solde_theorique: float | None = None
    solde_reel: float | None = None
    ecart: float | None = None
    motif_ecart: str | None = None


class DepenseCreate(BaseModel):
    montant: float = Field(..., gt=0)
    devise: str = Field(default="BIF", min_length=3, max_length=8)
    categorie: str = Field(..., min_length=2, max_length=64)
    libelle: str = Field(..., min_length=2, max_length=255)
    justificatif_ref: str = Field(..., min_length=1, max_length=255)
    justificatif_type: str = Field(
        default="FACTURE", pattern="^(FACTURE|RECU|AUTRE)$",
    )
    cle_idempotence: UUID

    @field_validator("devise")
    @classmethod
    def normaliser_devise(cls, v: str) -> str:
        return _devise_valide(v)


class DepenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    numero_depense: str
    session_id: UUID
    montant: float
    devise: str
    categorie: str
    libelle: str
    justificatif_ref: str
    justificatif_type: str
    date_depense: datetime


class MouvementInitialExclu(str, enum.Enum):
    """Nature autorisées pour un mouvement saisi manuellement."""

    ENCAISSEMENT = "ENCAISSEMENT"
    DEPENSE = "DEPENSE"
    REMBOURSEMENT = "REMBOURSEMENT"


class MouvementCreate(BaseModel):
    nature: MouvementInitialExclu
    montant: float = Field(..., gt=0)
    devise: str = Field(default="BIF", min_length=3, max_length=8)
    libelle: str = Field(..., min_length=2, max_length=255)
    paiement_id: UUID | None = None
    cle_idempotence: UUID

    @field_validator("devise")
    @classmethod
    def normaliser_devise(cls, v: str) -> str:
        return _devise_valide(v)


class MouvementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    session_id: UUID
    nature: NatureMouvement
    montant: float
    devise: str
    libelle: str
    date_heure: datetime


class FermetureCaisse(BaseModel):
    solde_reel: float = Field(..., ge=0)
    motif_ecart: str | None = None
    cle_idempotence: UUID


class RapportCaisseResponse(BaseModel):
    devise: str
    fonds_initial: float
    encaissements: float
    depenses: float
    remboursements: float
    solde_theorique: float
    solde_reel: float | None = None
    ecart: float | None = None


class MoyenPaiementInfo(BaseModel):
    """Information de moyen de paiement (aucune donnée sensible)."""

    moyen: MoyenPaiement
    reference_masquee: str | None = None
