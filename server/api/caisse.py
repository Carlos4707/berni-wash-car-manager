"""
API — Lot 5 : caisse et finances (CDC V3 §7.6).

Ouverture/fermeture de session, fonds initial, encaissements, dépenses
justifiées, comptage réel, solde théorique et écarts. Les rapports sont
toujours groupés par devise (aucune addition de devises différentes).

Le calcul des commissions est exclu (CDC V3 §7.4).
"""

import json
import logging
import uuid
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe
from server.models.finance import (
    Depense,
    MouvementCaisse,
    NatureMouvement,
    SessionCaisse,
    StatutSessionCaisse,
)
from server.models.registre import Tenant
from server.models.tenant_base import Employe
from server.schemas.caisse import (
    DepenseCreate,
    DepenseResponse,
    FermetureCaisse,
    MouvementCreate,
    MouvementResponse,
    OuvertureCaisse,
    SessionCaisseResponse,
)
from server.services.finance import (
    a_float,
    empreinte_payload,
    generer_numero,
    journaliser,
    solde_theorique_session,
    verifier_idempotence,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Lot 5 — Caisse"])

Auth = tuple[Employe, Session, Tenant]


def _exiger(tdb: Session, emp: Employe, code: str) -> None:
    exiger_permission(tdb, emp, code)


def _reponse_idempotente(donnees: BaseModel) -> JSONResponse:
    """Renvoie l'objet existant avec 200 (et non 201) en cas de doublon."""
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=json.loads(donnees.model_dump_json()),
    )


def _transaction(tdb: Session, action: str) -> None:
    try:
        tdb.commit()
    except HTTPException:
        tdb.rollback()
        raise
    except Exception:
        tdb.rollback()
        logger.exception("Erreur lors de %s", action)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur interne lors de l'opération financière.",
        )


def _session_ouverte(tdb: Session, employe_id: UUID) -> SessionCaisse | None:
    return tdb.query(SessionCaisse).filter(
        SessionCaisse.employe_id == employe_id,
        SessionCaisse.statut == StatutSessionCaisse.OUVERTE,
    ).first()


@router.post(
    "/caisse/sessions", response_model=SessionCaisseResponse,
    status_code=status.HTTP_201_CREATED,
)
def ouvrir_caisse(payload: OuvertureCaisse, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "caisse:open")
    cle = str(payload.cle_idempotence)
    empreinte = empreinte_payload(payload.model_dump(mode="json"))
    existante = verifier_idempotence(tdb, SessionCaisse, cle, empreinte)
    if existante is not None:
        return _reponse_idempotente(
            SessionCaisseResponse.model_validate(existante)
        )

    if _session_ouverte(tdb, emp.id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Une session de caisse est déjà ouverte pour cet employé.",
        )
    session = SessionCaisse(
        numero_session=generer_numero(
            tdb, "CAI", SessionCaisse, "numero_session",
        ),
        employe_id=emp.id,
        statut=StatutSessionCaisse.OUVERTE,
        fonds_initial=payload.fonds_initial,
        devise=payload.devise,
        cle_idempotence=cle,
        empreinte_request=empreinte,
    )
    tdb.add(session)
    tdb.flush()
    tdb.add(MouvementCaisse(
        session_id=session.id,
        nature=NatureMouvement.FONDS_INITIAL,
        montant=payload.fonds_initial,
        devise=payload.devise,
        libelle="Fonds initial d'ouverture",
        cle_idempotence=str(uuid.uuid4()),
        empreinte_request=empreinte_payload({"fonds_initial": payload.fonds_initial}),
    ))
    journaliser(
        tdb, employe_id=emp.id, action="OUVERTURE_CAISSE",
        objet="sessions_caisse", valeur_apres=session.numero_session,
        correlation_id=cle,
    )
    _transaction(tdb, "l'ouverture de caisse")
    tdb.refresh(session)
    return SessionCaisseResponse.model_validate(session)


@router.get("/caisse/sessions", response_model=list[SessionCaisseResponse])
def lire_sessions(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "caisse:read")
    sessions = tdb.query(SessionCaisse).order_by(
        SessionCaisse.date_ouverture.desc()
    ).all()
    return [SessionCaisseResponse.model_validate(s) for s in sessions]


@router.get("/caisse/session-active", response_model=SessionCaisseResponse)
def lire_session_active(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "caisse:read")
    session = _session_ouverte(tdb, emp.id)
    if session is None:
        raise HTTPException(status_code=404, detail="Aucune session ouverte.")
    return SessionCaisseResponse.model_validate(session)


@router.get("/caisse/sessions/{session_id}", response_model=SessionCaisseResponse)
def lire_session(session_id: UUID, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "caisse:read")
    session = tdb.get(SessionCaisse, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session introuvable.")
    return SessionCaisseResponse.model_validate(session)


@router.post(
    "/caisse/sessions/{session_id}/depenses",
    response_model=DepenseResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_depense(
    session_id: UUID, payload: DepenseCreate,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "depenses:create")
    cle = str(payload.cle_idempotence)
    empreinte = empreinte_payload(payload.model_dump(mode="json"))
    existante = verifier_idempotence(tdb, Depense, cle, empreinte)
    if existante is not None:
        return _reponse_idempotente(DepenseResponse.model_validate(existante))

    session = tdb.get(SessionCaisse, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session introuvable.")
    if session.statut != StatutSessionCaisse.OUVERTE:
        raise HTTPException(status_code=400, detail="La session est fermée.")
    if session.employe_id != emp.id:
        raise HTTPException(
            status_code=403,
            detail="Cette session de caisse appartient à un autre employé.",
        )
    if session.devise.upper() != payload.devise.upper():
        raise HTTPException(
            status_code=400,
            detail=(
                "Devises différentes : la conversion explicite et datée "
                "n'est pas prise en charge."
            ),
        )
    depense = Depense(
        numero_depense=generer_numero(tdb, "DEP", Depense, "numero_depense"),
        session_id=session.id,
        montant=payload.montant,
        devise=payload.devise,
        categorie=payload.categorie,
        libelle=payload.libelle,
        justificatif_ref=payload.justificatif_ref,
        justificatif_type=payload.justificatif_type,
        cle_idempotence=cle,
        empreinte_request=empreinte,
        employe_id=emp.id,
    )
    tdb.add(depense)
    tdb.flush()
    tdb.add(MouvementCaisse(
        session_id=session.id,
        nature=NatureMouvement.DEPENSE,
        montant=payload.montant,
        devise=payload.devise,
        libelle=f"Dépense : {payload.libelle}",
        depense_id=depense.id,
        cle_idempotence=str(uuid.uuid4()),
        empreinte_request=empreinte_payload({
            "depense_id": str(depense.id), "montant": payload.montant,
        }),
    ))
    journaliser(
        tdb, employe_id=emp.id, action="DEPENSE_CAISSE",
        objet="depenses", valeur_apres=depense.numero_depense,
        correlation_id=cle,
    )
    _transaction(tdb, "l'enregistrement de la dépense")
    tdb.refresh(depense)
    return DepenseResponse.model_validate(depense)


@router.post(
    "/caisse/mouvements", response_model=MouvementResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_mouvement(
    payload: MouvementCreate, auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "mouvements:create")
    cle = str(payload.cle_idempotence)
    empreinte = empreinte_payload(payload.model_dump(mode="json"))
    existant = verifier_idempotence(tdb, MouvementCaisse, cle, empreinte)
    if existant is not None:
        return _reponse_idempotente(MouvementResponse.model_validate(existant))

    session = _session_ouverte(tdb, emp.id)
    if session is None:
        raise HTTPException(
            status_code=400, detail="Aucune session de caisse ouverte."
        )
    if session.devise.upper() != payload.devise.upper():
        raise HTTPException(
            status_code=400,
            detail="La devise du mouvement doit être celle de la session.",
        )
    mouvement = MouvementCaisse(
        session_id=session.id,
        nature=NatureMouvement(payload.nature.value),
        montant=payload.montant,
        devise=payload.devise,
        libelle=payload.libelle,
        paiement_id=payload.paiement_id,
        cle_idempotence=cle,
        empreinte_request=empreinte,
    )
    tdb.add(mouvement)
    journaliser(
        tdb, employe_id=emp.id, action="MOUVEMENT_CAISSE",
        objet="mouvements_caisse", valeur_apres=payload.nature.value,
        correlation_id=cle,
    )
    _transaction(tdb, "l'enregistrement du mouvement")
    tdb.refresh(mouvement)
    return MouvementResponse.model_validate(mouvement)


@router.get(
    "/caisse/sessions/{session_id}/mouvements",
    response_model=list[MouvementResponse],
)
def lire_mouvements(session_id: UUID, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "mouvements:read")
    return [
        MouvementResponse.model_validate(m)
        for m in tdb.query(MouvementCaisse).filter(
            MouvementCaisse.session_id == session_id
        ).order_by(MouvementCaisse.date_heure).all()
    ]


@router.post(
    "/caisse/sessions/{session_id}/fermer",
    response_model=SessionCaisseResponse,
)
def fermer_caisse(
    session_id: UUID, payload: FermetureCaisse,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "caisse:close")
    cle = str(payload.cle_idempotence)
    session = tdb.get(SessionCaisse, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session introuvable.")
    if session.statut != StatutSessionCaisse.OUVERTE:
        raise HTTPException(status_code=400, detail="La session est déjà fermée.")
    if session.employe_id != emp.id:
        raise HTTPException(
            status_code=403,
            detail="Cette session de caisse appartient à un autre employé.",
        )
    theorique = solde_theorique_session(tdb, session)
    ecart = round(payload.solde_reel - theorique, 2)
    if ecart != 0 and not payload.motif_ecart:
        raise HTTPException(
            status_code=400,
            detail="Un motif est requis lorsqu'il y a un écart de caisse.",
        )
    avant = session.statut.value
    session.statut = StatutSessionCaisse.FERMEE
    session.date_fermeture = datetime.now(UTC)
    session.solde_theorique = theorique
    session.solde_reel = payload.solde_reel
    session.ecart = ecart
    session.motif_ecart = payload.motif_ecart
    journaliser(
        tdb, employe_id=emp.id, action="FERMETURE_CAISSE",
        objet="sessions_caisse", valeur_avant=avant, valeur_apres="FERMEE",
        motif=payload.motif_ecart, correlation_id=cle,
    )
    _transaction(tdb, "la fermeture de caisse")
    tdb.refresh(session)
    return SessionCaisseResponse.model_validate(session)


# ── Rapports financiers (groupés par devise) ───────────────────────


@router.get("/finances/rapport-caisse")
def rapport_caisse(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "finances:read")
    # GROUP BY devise : jamais de somme de devises différentes
    lignes = tdb.query(
        SessionCaisse.devise,
        func.sum(SessionCaisse.fonds_initial).label("fonds_initial"),
        func.sum(SessionCaisse.solde_theorique).label("solde_theorique"),
        func.sum(SessionCaisse.solde_reel).label("solde_reel"),
        func.sum(SessionCaisse.ecart).label("ecart"),
    ).group_by(SessionCaisse.devise).all()
    resultats = []
    for devise, fonds, theorique, reel, ecart in lignes:
        mouvements = tdb.query(
            MouvementCaisse.nature,
            func.coalesce(func.sum(MouvementCaisse.montant), 0),
        ).join(
            SessionCaisse, MouvementCaisse.session_id == SessionCaisse.id
        ).filter(SessionCaisse.devise == devise).group_by(
            MouvementCaisse.nature
        ).all()
        nature = {n: a_float(v) for n, v in mouvements}
        resultats.append({
            "devise": devise,
            "fonds_initial": a_float(fonds),
            "encaissements": nature.get("ENCAISSEMENT", 0.0),
            "depenses": nature.get("DEPENSE", 0.0),
            "remboursements": nature.get("REMBOURSEMENT", 0.0),
            "solde_theorique": a_float(theorique),
            "solde_reel": a_float(reel),
            "ecart": a_float(ecart),
        })
    return resultats
