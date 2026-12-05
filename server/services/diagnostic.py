"""
Diagnostic support expurgé (Lot 10, D3.5).

Lecture seule. Le registre est lu avec la session centrale du jeton ; les
données de synchronisation sont lues dans la base tenant via une session
explicitement fermée dans un ``finally``. Aucune écriture, aucun secret,
aucune donnée métier complète ne sort de ce service.
"""


from sqlalchemy.orm import Session

from server.core.tenant_db import get_tenant_session
from server.models.registre import Abonnement, Machine, Tenant
from server.models.support import JournalActionSupport, TicketSupport
from server.schemas.diagnostic import (
    DiagnosticReponse,
    JournauxDiagnostic,
    LicenceDiagnostic,
    PosteDiagnostic,
)


def _licence(db: Session, tenant: Tenant) -> LicenceDiagnostic:
    """Statut d'abonnement sans information de paiement."""
    abonnement = db.query(Abonnement).filter(
        Abonnement.entreprise_id == tenant.entreprise_id,
    ).first()
    if abonnement is None:
        return LicenceDiagnostic(statut="INCONNU", date_echeance=None)
    return LicenceDiagnostic(
        statut=abonnement.statut.value,
        date_echeance=abonnement.date_echeance.isoformat(),
    )


def _poste(db: Session, ticket: TicketSupport) -> PosteDiagnostic:
    """Poste tronqué : identifiant court, statut, jamais d'empreinte brute."""
    if ticket.machine_id is None:
        return PosteDiagnostic(identifiant="", statut="INCONNU")
    machine = db.query(Machine).filter(Machine.id == ticket.machine_id).first()
    if machine is None:
        return PosteDiagnostic(identifiant="", statut="INCONNU")
    return PosteDiagnostic(
        identifiant=machine.identifiant_installation[:8],
        statut=machine.statut.value,
    )


def _journaux(db: Session, ticket: TicketSupport) -> JournauxDiagnostic:
    """Extraits expurgés : dates et compteur, jamais de contenu brut."""
    machine = db.query(Machine).filter(Machine.id == ticket.machine_id).first() \
        if ticket.machine_id else None
    nb_actions = db.query(JournalActionSupport).filter(
        JournalActionSupport.ticket_id == ticket.id,
    ).count()
    return JournauxDiagnostic(
        derniere_verification=(
            machine.date_derniere_verification.isoformat()
            if machine and machine.date_derniere_verification else None
        ),
        dernier_contact=ticket.date_creation.isoformat(),
        nombre_actions_support=nb_actions,
    )


def _etat_sync(nom_base: str) -> str:
    """Lit DeviceState dans la base tenant, session fermée dans un finally."""
    from server.models.synchronisation import DeviceState

    gen = get_tenant_session(nom_base)
    try:
        tdb = next(gen)
    except Exception:  # noqa: BLE001 — diagnostic : jamais de stack trace exposing le tenant
        gen.close()
        return "INCONNU"
    try:
        etat = tdb.query(DeviceState.statut).first()
        return etat[0].value if etat else "INCONNU"
    finally:
        tdb.close()
        gen.close()


def construire_diagnostic(
    db: Session,
    *,
    ticket: TicketSupport,
    tenant: Tenant,
) -> DiagnosticReponse:
    """Agrège les seules données autorisées par D3.5."""
    return DiagnosticReponse(
        version_schema=tenant.version_schema or "INCONNU",
        dernier_contact=ticket.date_modification.isoformat(),
        etat_sync=_etat_sync(tenant.nom_base),
        licence=_licence(db, tenant),
        poste=_poste(db, ticket),
        journaux=_journaux(db, ticket),
    )
