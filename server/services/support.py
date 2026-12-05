"""
Service d'assistance (Lot 10) — logique métier des tickets.

Écritures uniquement dans le registre central ; aucune donnée métier tenant
n'est modifiée. Chaque action est journalisée de façon insert-only.
"""

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.models.support import JournalActionSupport, TicketSupport
from server.schemas.support import CreerTicketRequest, TicketResponse
from shared.enums import TRANSITIONS_TICKET, EtatTicket, RoleSupport


def _correlation_id() -> str:
    return uuid.uuid4().hex


def _journaliser(
    db: Session,
    ticket: TicketSupport,
    acteur_id: uuid.UUID,
    action: str,
    detail: str,
) -> None:
    """Ajoute une ligne de journal immuable (jamais de UPDATE)."""
    db.add(JournalActionSupport(
        ticket_id=ticket.id,
        acteur_id=acteur_id,
        role_support=RoleSupport.AGENT_SUPPORT,
        action=action,
        detail_expurge=detail[:500],
        correlation_id=ticket.correlation_id,
    ))


def _vers_response(ticket: TicketSupport) -> TicketResponse:
    """Convertit un ticket en réponse en liste blanche."""
    return TicketResponse(
        id=ticket.id,
        entreprise_id=ticket.entreprise_id,
        tenant_id=ticket.tenant_id,
        canal=ticket.canal,
        etat=ticket.etat,
        objet=ticket.objet,
        resume=ticket.resume,
        resume_appel=ticket.resume_appel,
        correlation_id=ticket.correlation_id,
        date_creation=ticket.date_creation.isoformat(),
        date_modification=ticket.date_modification.isoformat(),
    )


def creer_ticket(
    db: Session,
    *,
    request: CreerTicketRequest,
    entreprise_id: uuid.UUID,
    tenant_id: uuid.UUID,
    acteur_id: uuid.UUID,
) -> TicketResponse:
    """Crée un ticket et journalise l'action dans la même transaction."""
    correlation = _correlation_id()
    ticket = TicketSupport(
        entreprise_id=entreprise_id,
        tenant_id=tenant_id,
        machine_id=request.machine_id,
        canal=request.canal,
        etat=EtatTicket.NOUVELLE,
        objet=request.objet,
        resume=request.resume,
        resume_appel=request.resume_appel,
        correlation_id=correlation,
        date_creation=datetime.now(UTC),
        date_modification=datetime.now(UTC),
    )
    db.add(ticket)
    db.flush()
    _journaliser(db, ticket, acteur_id, "CREATION", f"Canal {request.canal.value}")
    db.commit()
    db.refresh(ticket)
    return _vers_response(ticket)


def lister_tickets(
    db: Session, *, tenant_id: uuid.UUID,
) -> list[TicketResponse]:
    """Renvoie les tickets du seul tenant authentifié."""
    tickets = db.query(TicketSupport).filter(
        TicketSupport.tenant_id == tenant_id,
    ).order_by(TicketSupport.date_creation).all()
    return [_vers_response(t) for t in tickets]


def get_ticket(
    db: Session, *, ticket_id: uuid.UUID, tenant_id: uuid.UUID,
) -> TicketSupport:
    """Récupère un ticket du tenant ou lève 404 (isolation stricte)."""
    ticket = db.query(TicketSupport).filter(
        TicketSupport.id == ticket_id,
        TicketSupport.tenant_id == tenant_id,
    ).first()
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket introuvable.",
        )
    return ticket


def lire_ticket(
    db: Session, *, ticket_id: uuid.UUID, tenant_id: uuid.UUID,
) -> TicketResponse:
    """Vue publique d'un ticket ou 404 si appartient à un autre tenant."""
    return _vers_response(get_ticket(db, ticket_id=ticket_id, tenant_id=tenant_id))


def changer_etat(
    db: Session,
    *,
    ticket: TicketSupport,
    nouvel_etat: EtatTicket,
    motif: str,
    acteur_id: uuid.UUID,
) -> TicketResponse:
    """Applique une transition autorisée, sinon 409 sans mutation."""
    if nouvel_etat not in TRANSITIONS_TICKET[ticket.etat]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Transition {ticket.etat.value} → {nouvel_etat.value} non autorisée."
            ),
        )
    ticket.etat = nouvel_etat
    ticket.date_modification = datetime.now(UTC)
    _journaliser(db, ticket, acteur_id, "CHANGEMENT_ETAT", motif)
    db.commit()
    db.refresh(ticket)
    return _vers_response(ticket)


def escalader(
    db: Session,
    *,
    ticket: TicketSupport,
    motif: str,
    acteur_id: uuid.UUID,
) -> TicketResponse:
    """Escalade vers un technicien avec motif tracé."""
    return changer_etat(
        db,
        ticket=ticket,
        nouvel_etat=EtatTicket.ESCALADEE,
        motif=motif,
        acteur_id=acteur_id,
    )
