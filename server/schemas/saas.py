"""
Schémas Pydantic pour les endpoints SaaS (activation / vérification).

Compatibles avec les API du portail V2 :
- POST /api/saas/activate
- POST /api/saas/verify
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from shared.enums import (
    EtatProvisionnement,
    Produit,
    StatutAbonnement,
    StatutMachine,
    TypeForfait,
)

# ══════════════════════════════════════════════════════════════════
#  ACTIVATION — Enrôlement d'une machine
# ══════════════════════════════════════════════════════════════════

class ActivationRequest(BaseModel):
    """Requête d'activation d'une machine (POST /api/saas/activate)."""
    cle_entreprise: str = Field(
        ...,
        min_length=8,
        description="Clé entreprise fournie par BERNIWEGI TECHNOLOGY",
    )
    produit: Produit = Field(
        default=Produit.BERNI_WASH,
        description="Produit à activer",
    )
    identifiant_installation: str = Field(
        ...,
        min_length=4,
        description="Identifiant unique de l'installation sur ce poste",
    )
    empreinte_materielle: str = Field(
        ...,
        min_length=4,
        description="UUID/empreinte matérielle robuste du poste",
    )
    nom_poste: str | None = Field(
        default=None,
        description="Nom facultatif du poste (affiché pour l'administrateur)",
    )


class ActivationResponse(BaseModel):
    """Réponse à une activation réussie."""
    succes: bool
    message: str
    machine_id: uuid.UUID | None = None
    tenant_id: uuid.UUID | None = None
    nom_base: str | None = Field(
        default=None,
        exclude=True,  # Ne jamais exposer le nom de base au client
    )
    entreprise_nom: str | None = None
    forfait: TypeForfait | None = None
    machines_autorisees: int | None = None
    machines_actives: int | None = None


# ══════════════════════════════════════════════════════════════════
#  VÉRIFICATION — Vérification d'une machine active
# ══════════════════════════════════════════════════════════════════

class VerificationRequest(BaseModel):
    """Requête de vérification d'une machine (POST /api/saas/verify)."""
    cle_entreprise: str = Field(
        ...,
        min_length=8,
        description="Clé entreprise",
    )
    produit: Produit = Field(
        default=Produit.BERNI_WASH,
    )
    identifiant_installation: str = Field(
        ...,
        min_length=4,
        description="Identifiant unique de l'installation",
    )
    empreinte_materielle: str = Field(
        ...,
        min_length=4,
        description="Empreinte matérielle du poste",
    )


class VerificationResponse(BaseModel):
    """Réponse à une vérification."""
    valide: bool
    message: str
    avertissement: str | None = None
    capacite_autorisee: int | None = None
    machines_actives: int | None = None
    statut_machine: StatutMachine | None = None
    statut_abonnement: StatutAbonnement | None = None
    tenant_id: uuid.UUID | None = None
    jours_restants: int | None = None


# ══════════════════════════════════════════════════════════════════
#  CRÉATION D'ENTREPRISE — Provisioning complet
# ══════════════════════════════════════════════════════════════════

class CreationEntrepriseRequest(BaseModel):
    """Requête de création d'une entreprise et provisionnement."""
    nom_commercial: str = Field(..., min_length=2, max_length=255)
    raison_sociale: str | None = Field(default=None, max_length=255)
    email_proprietaire: EmailStr = Field(..., max_length=255)
    telephone_proprietaire: str = Field(..., min_length=4, max_length=50)
    forfait: TypeForfait = Field(default=TypeForfait.BASIC)
    produit: Produit = Field(default=Produit.BERNI_WASH)


class CreationEntrepriseResponse(BaseModel):
    """Réponse à la création d'une entreprise."""
    succes: bool
    message: str
    entreprise_id: uuid.UUID | None = None
    cle_entreprise: str | None = None
    tenant_id: uuid.UUID | None = None
    etat_provisionnement: EtatProvisionnement | None = None
    forfait: TypeForfait | None = None
    machines_autorisees: int | None = None


# ══════════════════════════════════════════════════════════════════
#  INFORMATIONS D'ÉTAT
# ══════════════════════════════════════════════════════════════════

class InfoEntreprise(BaseModel):
    """Informations publiques sur une entreprise (pour l'admin)."""
    id: uuid.UUID
    nom_commercial: str
    raison_sociale: str | None
    statut: str
    forfait: TypeForfait | None
    machines_autorisees: int | None
    machines_actives: int
    date_creation: datetime
