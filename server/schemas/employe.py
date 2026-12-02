"""
Schémas Pydantic pour la gestion des employés et l'authentification métier (Lot 2).
"""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from shared.enums import ROLES_AUTORISES


class EmployeCreate(BaseModel):
    """Schéma de création d'un employé."""

    code_employe: str = Field(..., min_length=2, max_length=32)
    nom: str = Field(..., min_length=1, max_length=64)
    postnom: str = Field(..., min_length=1, max_length=64)
    mot_de_passe: str = Field(..., min_length=6)
    email: EmailStr | None = None
    telephone: str | None = Field(None, max_length=32)
    adresse: str | None = None
    role_nom: str = Field(default="Laveur")

    @field_validator("role_nom")
    @classmethod
    def _role_autorise(cls, valeur: str) -> str:
        if valeur not in ROLES_AUTORISES:
            raise ValueError(
                f"Rôle inconnu : {valeur}. Roles autorisés : {sorted(ROLES_AUTORISES)}"
            )
        return valeur


class EmployeLoginRequest(BaseModel):
    """Requête de connexion d'un employé."""

    cle_entreprise: str = Field(..., min_length=8)
    code_employe: str
    mot_de_passe: str
    identifiant_installation: str | None = None


class EmployeCreationRequest(BaseModel):
    """Création d'employé via API — clé dans le body (jamais en query string)."""

    cle_entreprise: str = Field(..., min_length=8)
    employe: EmployeCreate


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
