"""
Schémas du diagnostic support (D3.5) — liste blanche stricte.

Aucun secret, hash, clé, nom de base technique complet, empreinte brute,
payload financier ou donnée métier complète ne peut sortir de ce schéma.
"""

from pydantic import BaseModel, Field


class PosteDiagnostic(BaseModel):
    """Identifiant de poste tronqué, jamais l'empreinte matérielle brute."""

    identifiant: str = Field(max_length=8)
    statut: str


class LicenceDiagnostic(BaseModel):
    """État d'abonnement sans donnée de paiement."""

    statut: str
    date_echeance: str | None = None


class JournauxDiagnostic(BaseModel):
    """Extraits expurgés d'activations et d'actions support."""

    derniere_verification: str | None = None
    dernier_contact: str | None = None
    nombre_actions_support: int = 0


class DiagnosticReponse(BaseModel):
    """Diagnostic complet — uniquement des champs explicitement autorisés."""

    version_schema: str
    dernier_contact: str | None = None
    etat_sync: str
    licence: LicenceDiagnostic
    poste: PosteDiagnostic
    journaux: JournauxDiagnostic
