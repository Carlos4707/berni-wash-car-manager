"""
Routes d'assistance (Lot 10, D3.1/D3.2/D3.3).

Toutes les routes exigent un JWT employé et une permission dédiée.
Le tenant est dérivé du contexte authentifié (jamais du corps JSON).
"""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe, get_db
from server.schemas.diagnostic import DiagnosticReponse
from server.schemas.support import (
    ChangerEtatTicketRequest,
    CreerTicketRequest,
    EscaladeTicketRequest,
    TicketResponse,
)
from server.services import diagnostic
from server.services import support as service

router = APIRouter(prefix="/api/support", tags=["Assistance"])


@router.post(
    "/tickets",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_ticket(
    request: CreerTicketRequest,
    contexte: tuple = Depends(get_current_employe),
    db: Session = Depends(get_db),
) -> TicketResponse:
    """Crée un ticket pour le tenant du jeton."""
    employe, tdb, tenant = contexte
    exiger_permission(tdb, employe, "support:write")
    return service.creer_ticket(
        db,
        request=request,
        entreprise_id=tenant.entreprise_id,
        tenant_id=tenant.id,
        acteur_id=employe.id,
    )


@router.get("/tickets", response_model=list[TicketResponse])
def lister_tickets(
    contexte: tuple = Depends(get_current_employe),
    db: Session = Depends(get_db),
) -> list[TicketResponse]:
    """Tableau de bord unique des tickets du tenant."""
    employe, tdb, tenant = contexte
    exiger_permission(tdb, employe, "support:read")
    return service.lister_tickets(db, tenant_id=tenant.id)


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
def lire_ticket(
    ticket_id: uuid.UUID,
    contexte: tuple = Depends(get_current_employe),
    db: Session = Depends(get_db),
) -> TicketResponse:
    """Détail d'un ticket (UUID typé → 422 si malformé)."""
    employe, tdb, tenant = contexte
    exiger_permission(tdb, employe, "support:read")
    return service.lire_ticket(db, ticket_id=ticket_id, tenant_id=tenant.id)


@router.patch("/tickets/{ticket_id}/etat", response_model=TicketResponse)
def changer_etat(
    ticket_id: uuid.UUID,
    request: ChangerEtatTicketRequest,
    contexte: tuple = Depends(get_current_employe),
    db: Session = Depends(get_db),
) -> TicketResponse:
    """Transition d'état validée et journalisée."""
    employe, tdb, tenant = contexte
    exiger_permission(tdb, employe, "support:write")
    ticket = service.get_ticket(db, ticket_id=ticket_id, tenant_id=tenant.id)
    return service.changer_etat(
        db,
        ticket=ticket,
        nouvel_etat=request.etat,
        motif=request.motif,
        acteur_id=employe.id,
    )


@router.post("/tickets/{ticket_id}/escalade", response_model=TicketResponse)
def escalader(
    ticket_id: uuid.UUID,
    request: EscaladeTicketRequest,
    contexte: tuple = Depends(get_current_employe),
    db: Session = Depends(get_db),
) -> TicketResponse:
    """Escalade vers un technicien."""
    employe, tdb, tenant = contexte
    exiger_permission(tdb, employe, "support:escalade")
    ticket = service.get_ticket(db, ticket_id=ticket_id, tenant_id=tenant.id)
    return service.escalader(
        db, ticket=ticket, motif=request.motif, acteur_id=employe.id,
    )


@router.get("/tickets/{ticket_id}/diagnostic", response_model=DiagnosticReponse)
def diagnostic_ticket(
    ticket_id: uuid.UUID,
    contexte: tuple = Depends(get_current_employe),
    db: Session = Depends(get_db),
) -> DiagnosticReponse:
    """Diagnostic limité et expurgé (D3.5), sans donnée métier complète."""
    employe, tdb, tenant = contexte
    exiger_permission(tdb, employe, "support:read")
    ticket = service.get_ticket(db, ticket_id=ticket_id, tenant_id=tenant.id)
    return diagnostic.construire_diagnostic(db, ticket=ticket, tenant=tenant)
