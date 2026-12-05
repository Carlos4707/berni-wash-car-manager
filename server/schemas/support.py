"""
Schémas d'assistance (Lot 10) — validation stricte côté serveur.

Les réponses sont des listes blanches : aucun secret, hash, clé entreprise,
nom de base technique complet ou payload métier n'est exposé.
"""

import uuid

from pydantic import BaseModel, ConfigDict, Field

from shared.enums import CanalSupport, EtatTicket


class CreerTicketRequest(BaseModel):
    """Création d'un ticket par un canal du CDC V3 §12."""

    canal: CanalSupport
    objet: str = Field(min_length=3, max_length=255)
    resume: str = Field(min_length=3, max_length=4000)
    resume_appel: str | None = Field(default=None, max_length=4000)
    machine_id: uuid.UUID | None = None


class TicketResponse(BaseModel):
    """Vue publique d'un ticket (aucun secret)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    entreprise_id: uuid.UUID
    tenant_id: uuid.UUID
    canal: CanalSupport
    etat: EtatTicket
    objet: str
    resume: str
    resume_appel: str | None = None
    correlation_id: str | None = None
    date_creation: str
    date_modification: str


class ChangerEtatTicketRequest(BaseModel):
    """Transition d'état validée et journalisée."""

    etat: EtatTicket
    motif: str = Field(min_length=3, max_length=1000)


class EscaladeTicketRequest(BaseModel):
    """Escalade vers un technicien, avec motif obligatoire."""

    motif: str = Field(min_length=3, max_length=1000)
