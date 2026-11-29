"""
Schémas Pydantic pour la gestion des employés et l'authentification métier (Lot 2).
"""

from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class EmployeCreate(BaseModel):
    """Schéma de création d'un employé."""
    code_employe: str = Field(..., min_length=2, max_length=32)
    nom: str = Field(..., min_length=1, max_length=64)
    postnom: str = Field(..., min_length=1, max_length=64)
    mot_de_passe: str = Field(..., min_length=6)
    email: str | None = None
    telephone: str | None = Field(None, max_length=32)
    adresse: str | None = None
    role_nom: str = Field(default="Laveur")


class EmployeLoginRequest(BaseModel):
    """Requête de connexion d'un employé."""
    cle_entreprise: str
    code_employe: str
    mot_de_passe: str


class EmployeResponse(BaseModel):
    """Réponse d'information sur un employé."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code_employe: str
    nom: str
    postnom: str
    email: str | None = None
    telephone: str | None = None
    actif: bool


class TokenResponse(BaseModel):
    """Réponse contenant le JWT d'authentification employé."""
    succes: bool
    access_token: str
    token_type: str = "bearer"
    employe: EmployeResponse
