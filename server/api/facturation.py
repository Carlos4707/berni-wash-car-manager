"""
API — Lot 5 : facturation, paiements, avoirs et remboursements (CDC V3 §7.5).

Règles clés :
- un lavage réalisé n'est pas une recette encaissée (facture BROUILLON) ;
- une facture validée n'est jamais modifiée silencieusement (avoir uniquement) ;
- toutes les opérations financières sont idempotentes et journalisées ;
- aucune devise différente n'est additionnée sans conversion explicite.

Le calcul des commissions est exclu (CDC V3 §7.4).
"""

import json
import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from server.api.deps import exiger_permission, get_current_employe
from server.models.finance import (
    Avoir,
    EtatFacture,
    Facture,
    HistoriqueFacture,
    LigneFacture,
    MouvementCaisse,
    NatureMouvement,
    Paiement,
    Recu,
    Remboursement,
    SessionCaisse,
    StatutSessionCaisse,
)
from server.models.registre import Tenant
from server.models.tenant_base import Client, Employe
from server.schemas.facturation import (
    AnnulationFacture,
    AvoirCreate,
    AvoirResponse,
    FactureCreate,
    FactureResponse,
    HistoriqueFactureResponse,
    PaiementCreate,
    PaiementResponse,
    RecuResponse,
    RemboursementCreate,
    RemboursementResponse,
    SoldeResponse,
    ValidationFacture,
)
from server.services.finance import (
    a_float,
    calculer_ligne,
    calculer_totaux,
    charger_facture,
    empreinte_payload,
    exiger_meme_devise,
    exiger_montant_paiement,
    exiger_remboursement,
    exiger_transition,
    generer_numero,
    journaliser,
    recalculer_solde,
    transaction,
    verifier_idempotence,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Lot 5 — Facturation"])

Auth = tuple[Employe, Session, Tenant]


def _exiger(tdb: Session, emp: Employe, code: str) -> None:
    exiger_permission(tdb, emp, code)


def _journaliser_facture(
    tdb: Session, facture: Facture, emp: Employe,
    avant: str | None, apres: str, motif: str | None,
) -> None:
    tdb.add(HistoriqueFacture(
        facture_id=facture.id,
        etat_avant=avant,
        etat_apres=apres,
        employe_id=emp.id,
        motif=motif,
    ))


def _reponse_idempotente(donnees: BaseModel) -> JSONResponse:
    """Renvoie l'objet existant avec 200 (et non 201) en cas de doublon."""
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=json.loads(donnees.model_dump_json()),
    )


def _transaction(tdb: Session, action: str) -> None:
    """Alias de compatibilité — la logique est centralisée dans le service."""
    transaction(tdb, action)


# ── Factures ───────────────────────────────────────────────────────


@router.post(
    "/factures", response_model=FactureResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_facture(payload: FactureCreate, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "factures:create")
    cle = str(payload.cle_idempotence)
    empreinte = empreinte_payload(payload.model_dump(mode="json"))
    existante = verifier_idempotence(tdb, Facture, cle, empreinte)
    if existante is not None:
        return _reponse_idempotente(charger_facture(tdb, existante))

    if not tdb.get(Client, payload.client_id):
        raise HTTPException(status_code=404, detail="Client introuvable.")
    if payload.ordre_id is not None:
        from server.services.finance import exiger_ordre_remis
        exiger_ordre_remis(tdb, payload.ordre_id)

    lignes_data = [l.model_dump() for l in payload.lignes]
    sous_total, montant_taxe, total = calculer_totaux(lignes_data)
    facture = Facture(
        numero_facture=generer_numero(tdb, "FAC", Facture, "numero_facture"),
        ordre_id=payload.ordre_id,
        client_id=payload.client_id,
        statut=EtatFacture.BROUILLON,
        sous_total=sous_total,
        montant_taxe=montant_taxe,
        total=total,
        solde=total,
        devise=payload.devise,
        taux_taxe=payload.taux_taxe,
        date_echeance=payload.date_echeance,
        employe_creation_id=emp.id,
        cle_idempotence=cle,
        empreinte_request=empreinte,
    )
    tdb.add(facture)
    tdb.flush()
    for ligne in payload.lignes:
        _base, _taxe, montant_ligne = calculer_ligne(ligne.model_dump())
        tdb.add(LigneFacture(
            facture_id=facture.id,
            ordre_ligne_id=ligne.ordre_ligne_id,
            prestation_id=ligne.prestation_id,
            libelle=ligne.libelle,
            prix_unitaire=ligne.prix_unitaire,
            quantite=ligne.quantite,
            taux_taxe=ligne.taux_taxe,
            montant_ligne=montant_ligne,
            devise=payload.devise,
        ))
    _journaliser_facture(tdb, facture, emp, None, "BROUILLON", payload.note)
    journaliser(
        tdb, employe_id=emp.id, action="CREATION_FACTURE",
        objet="factures", valeur_apres=facture.numero_facture,
        correlation_id=cle,
    )
    _transaction(tdb, "la création de facture")
    tdb.refresh(facture)
    return charger_facture(tdb, facture)


@router.get("/factures", response_model=list[FactureResponse])
def lire_factures(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "factures:read")
    # Chargement groupé des lignes : évite une requête par facture (N+1).
    factures = (
        tdb.query(Facture)
        .options(selectinload(Facture.lignes))
        .order_by(Facture.date_creation.desc())
        .all()
    )
    return [FactureResponse.model_validate(f) for f in factures]


@router.get("/factures/{facture_id}", response_model=FactureResponse)
def lire_facture(facture_id: uuid.UUID, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "factures:read")
    facture = tdb.get(Facture, facture_id)
    if not facture:
        raise HTTPException(status_code=404, detail="Facture introuvable.")
    return charger_facture(tdb, facture)


@router.post("/factures/{facture_id}/valider", response_model=FactureResponse)
def valider_facture(
    facture_id: uuid.UUID, payload: ValidationFacture,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "factures:update")
    cle = str(payload.cle_idempotence)
    facture = tdb.get(Facture, facture_id)
    if not facture:
        raise HTTPException(status_code=404, detail="Facture introuvable.")
    exiger_transition(facture, EtatFacture.VALIDEE)
    avant = facture.statut.value
    facture.statut = EtatFacture.VALIDEE
    facture.date_validation = datetime.now(UTC)
    _journaliser_facture(tdb, facture, emp, avant, "VALIDEE", None)
    journaliser(
        tdb, employe_id=emp.id, action="VALIDATION_FACTURE",
        objet="factures", valeur_avant=avant, valeur_apres="VALIDEE",
        correlation_id=cle,
    )
    _transaction(tdb, "la validation de facture")
    tdb.refresh(facture)
    return charger_facture(tdb, facture)


@router.post("/factures/{facture_id}/annuler", response_model=FactureResponse)
def annuler_facture(
    facture_id: uuid.UUID, payload: AnnulationFacture,
    auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "factures:update")
    facture = tdb.get(Facture, facture_id)
    if not facture:
        raise HTTPException(status_code=404, detail="Facture introuvable.")
    exiger_transition(facture, EtatFacture.ANNULEE)
    avant = facture.statut.value
    facture.statut = EtatFacture.ANNULEE
    facture.motif_annulation = payload.motif
    _journaliser_facture(tdb, facture, emp, avant, "ANNULEE", payload.motif)
    journaliser(
        tdb, employe_id=emp.id, action="ANNULATION_FACTURE",
        objet="factures", valeur_avant=avant, valeur_apres="ANNULEE",
        motif=payload.motif, correlation_id=str(payload.cle_idempotence),
    )
    _transaction(tdb, "l'annulation de facture")
    tdb.refresh(facture)
    return charger_facture(tdb, facture)


@router.get(
    "/factures/{facture_id}/historique",
    response_model=list[HistoriqueFactureResponse],
)
def lire_historique_facture(
    facture_id: uuid.UUID, auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "factures:read")
    entrees = tdb.query(HistoriqueFacture).filter(
        HistoriqueFacture.facture_id == facture_id
    ).order_by(HistoriqueFacture.date_heure).all()
    return [HistoriqueFactureResponse.model_validate(e) for e in entrees]


@router.get("/factures/{facture_id}/solde", response_model=SoldeResponse)
def lire_solde_facture(
    facture_id: uuid.UUID, auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "factures:read")
    facture = tdb.get(Facture, facture_id)
    if not facture:
        raise HTTPException(status_code=404, detail="Facture introuvable.")
    return SoldeResponse(
        facture_id=facture.id,
        total=a_float(facture.total),
        montant_paye=a_float(facture.montant_paye),
        montant_avoirs=a_float(facture.montant_avoirs),
        solde=a_float(facture.solde),
        solde_credit_client=bool(facture.solde_credit_client),
        devise=facture.devise,
    )


# ── Paiements et reçus ─────────────────────────────────────────────


@router.post(
    "/paiements", response_model=PaiementResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_paiement(payload: PaiementCreate, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "paiements:create")
    cle = str(payload.cle_idempotence)
    empreinte = empreinte_payload(payload.model_dump(mode="json"))
    existant = verifier_idempotence(tdb, Paiement, cle, empreinte)
    if existant is not None:
        return _reponse_idempotente(PaiementResponse.model_validate(existant))

    facture = tdb.get(Facture, payload.facture_id)
    if not facture:
        raise HTTPException(status_code=404, detail="Facture introuvable.")
    exiger_meme_devise(facture.devise, payload.devise)
    if facture.solde_credit_client:
        raise HTTPException(
            status_code=400,
            detail=(
                "La facture présente un solde créditeur : un remboursement "
                "est requis avant tout nouveau paiement."
            ),
        )
    if facture.statut in (EtatFacture.BROUILLON, EtatFacture.ANNULEE):
        raise HTTPException(
            status_code=400,
            detail="La facture doit être validée avant tout paiement.",
        )
    exiger_montant_paiement(facture, payload.montant)

    session = None
    if payload.session_caisse_id is not None:
        session = tdb.get(SessionCaisse, payload.session_caisse_id)
        if session is None:
            raise HTTPException(
                status_code=404, detail="Session de caisse introuvable."
            )
        if session.statut != StatutSessionCaisse.OUVERTE:
            raise HTTPException(
                status_code=400, detail="La session de caisse est fermée."
            )
        if session.employe_id != emp.id:
            raise HTTPException(
                status_code=403,
                detail="Cette session de caisse appartient à un autre employé.",
            )
        exiger_meme_devise(session.devise, payload.devise)

    paiement = Paiement(
        numero_paiement=generer_numero(tdb, "PAY", Paiement, "numero_paiement"),
        facture_id=facture.id,
        montant=payload.montant,
        devise=payload.devise,
        moyen=payload.moyen,
        reference_externe=payload.reference_externe,
        cle_idempotence=cle,
        empreinte_request=empreinte,
        employe_id=emp.id,
        session_caisse_id=payload.session_caisse_id,
        est_acompte=payload.est_acompte,
    )
    tdb.add(paiement)
    tdb.flush()
    if session is not None:
        tdb.add(MouvementCaisse(
            session_id=session.id,
            nature=NatureMouvement.ENCAISSEMENT,
            montant=payload.montant,
            devise=payload.devise,
            libelle=f"Encaissement facture {facture.numero_facture}",
            paiement_id=paiement.id,
            cle_idempotence=str(uuid.uuid4()),
            empreinte_request=empreinte_payload({
                "paiement_id": str(paiement.id), "montant": payload.montant,
            }),
        ))
    etat_avant_paiement = facture.statut.value
    facture.montant_paye = round(a_float(facture.montant_paye) + payload.montant, 2)
    recalculer_solde(facture)
    _journaliser_facture(
        tdb, facture, emp, etat_avant_paiement, facture.statut.value, None,
    )
    snapshot = (
        f"Facture {facture.numero_facture} | Total {facture.total} {facture.devise}"
        f" | Paiement {paiement.montant} {paiement.devise}"
    )
    tdb.add(Recu(
        numero_recu=generer_numero(tdb, "REC", Recu, "numero_recu"),
        paiement_id=paiement.id,
        contenu_snapshot=snapshot,
    ))
    journaliser(
        tdb, employe_id=emp.id, action="PAIEMENT_FACTURE",
        objet="paiements", valeur_apres=paiement.numero_paiement,
        correlation_id=cle,
    )
    _transaction(tdb, "l'enregistrement du paiement")
    tdb.refresh(paiement)
    return PaiementResponse.model_validate(paiement)


@router.get("/paiements", response_model=list[PaiementResponse])
def lire_paiements(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "paiements:read")
    paiements = tdb.query(Paiement).order_by(Paiement.date_paiement.desc()).all()
    return [PaiementResponse.model_validate(p) for p in paiements]


@router.get("/paiements/{paiement_id}/recu", response_model=RecuResponse)
def lire_recu(paiement_id: uuid.UUID, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "recus:read")
    recu = tdb.query(Recu).filter(Recu.paiement_id == paiement_id).first()
    if not recu:
        raise HTTPException(status_code=404, detail="Reçu introuvable.")
    return RecuResponse.model_validate(recu)


# ── Avoirs et remboursements ───────────────────────────────────────


@router.post(
    "/avoirs", response_model=AvoirResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_avoir(payload: AvoirCreate, auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "avoirs:create")
    cle = str(payload.cle_idempotence)
    empreinte = empreinte_payload(payload.model_dump(mode="json"))
    existant = verifier_idempotence(tdb, Avoir, cle, empreinte)
    if existant is not None:
        return _reponse_idempotente(AvoirResponse.model_validate(existant))

    facture = tdb.get(Facture, payload.facture_id)
    if not facture:
        raise HTTPException(status_code=404, detail="Facture introuvable.")
    if facture.statut not in (
        EtatFacture.VALIDEE,
        EtatFacture.PARTIELLEMENT_PAYEE,
        EtatFacture.PAYEE,
    ):
        raise HTTPException(
            status_code=400,
            detail="Un avoir ne peut être créé que sur une facture validée.",
        )
    exiger_meme_devise(facture.devise, payload.devise)
    avoir = Avoir(
        numero_avoir=generer_numero(tdb, "AVO", Avoir, "numero_avoir"),
        facture_id=facture.id,
        montant=payload.montant,
        devise=payload.devise,
        motif=payload.motif,
        cle_idempotence=cle,
        empreinte_request=empreinte,
        employe_id=emp.id,
    )
    tdb.add(avoir)
    tdb.flush()
    facture.montant_avoirs = round(a_float(facture.montant_avoirs) + payload.montant, 2)
    recalculer_solde(facture)
    journaliser(
        tdb, employe_id=emp.id, action="CREATION_AVOIR",
        objet="avoirs", valeur_apres=avoir.numero_avoir,
        motif=payload.motif, correlation_id=cle,
    )
    _transaction(tdb, "la création d'avoir")
    tdb.refresh(avoir)
    # Lot 6 : trace l'ajustement de commission lié (best-effort).
    if facture.ordre_id is not None:
        from server.models.commission import TypeAjustement
        from server.services.commission import ajuster_depuis_evenement
        ajuster_depuis_evenement(
            tdb, ordre_id=facture.ordre_id,
            type_ajustement=TypeAjustement.AVOIR,
            motif=f"Avoir {avoir.numero_avoir} : {avoir.motif}",
            origine_id=avoir.id, employe_id=emp.id,
        )
    return AvoirResponse.model_validate(avoir)


@router.get("/avoirs", response_model=list[AvoirResponse])
def lire_avoirs(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "avoirs:read")
    return [
        AvoirResponse.model_validate(a)
        for a in tdb.query(Avoir).order_by(Avoir.date_creation.desc()).all()
    ]


@router.post(
    "/remboursements", response_model=RemboursementResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_remboursement(
    payload: RemboursementCreate, auth: Auth = Depends(get_current_employe),
):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "remboursements:create")
    cle = str(payload.cle_idempotence)
    empreinte = empreinte_payload(payload.model_dump(mode="json"))
    existant = verifier_idempotence(tdb, Remboursement, cle, empreinte)
    if existant is not None:
        return _reponse_idempotente(
            RemboursementResponse.model_validate(existant)
        )

    paiement = tdb.get(Paiement, payload.paiement_id)
    if not paiement:
        raise HTTPException(status_code=404, detail="Paiement introuvable.")
    exiger_meme_devise(paiement.devise, payload.devise)
    deja = float(tdb.query(
        func.coalesce(func.sum(Remboursement.montant), 0),
    ).filter(Remboursement.paiement_id == paiement.id).scalar() or 0)
    exiger_remboursement(paiement, payload.montant, deja)
    remboursement = Remboursement(
        numero_remboursement=generer_numero(
            tdb, "REM", Remboursement, "numero_remboursement",
        ),
        paiement_id=paiement.id,
        montant=payload.montant,
        devise=payload.devise,
        motif=payload.motif,
        cle_idempotence=cle,
        empreinte_request=empreinte,
        employe_id=emp.id,
    )
    tdb.add(remboursement)
    tdb.flush()

    # Le remboursement réduit effectivement l'encaissement de la facture.
    facture = tdb.get(Facture, paiement.facture_id)
    if facture is not None:
        avant = facture.statut.value
        facture.montant_paye = max(
            0.0, round(a_float(facture.montant_paye) - payload.montant, 2),
        )
        deja_rembourse_total = float(tdb.query(
            func.coalesce(func.sum(Remboursement.montant), 0),
        ).filter(Remboursement.paiement_id == paiement.id).scalar() or 0)
        if deja_rembourse_total >= float(paiement.montant):
            paiement.annule = True
            facture.statut = EtatFacture.REMBOURSEE
            # Un remboursement total ne doit pas effacer un solde créditeur
            # déjà créé par un avoir : le montant reste dû au client.
            avoirs = a_float(facture.montant_avoirs)
            solde_credit = bool(facture.solde_credit_client)
            if avoirs > 0 or solde_credit:
                facture.solde_credit_client = True
                facture.solde = round(
                    max(avoirs, a_float(facture.solde)), 2,
                )
            else:
                facture.solde = 0.0
                facture.solde_credit_client = False
        else:
            recalculer_solde(facture)
        _journaliser_facture(
            tdb, facture, emp, avant, facture.statut.value, payload.motif,
        )

    # Mouvement de caisse négatif si une session est ouverte.
    session = tdb.query(SessionCaisse).filter(
        SessionCaisse.employe_id == emp.id,
        SessionCaisse.statut == StatutSessionCaisse.OUVERTE,
    ).first()
    if session is not None and session.devise.upper() == payload.devise.upper():
        tdb.add(MouvementCaisse(
            session_id=session.id,
            nature=NatureMouvement.REMBOURSEMENT,
            montant=payload.montant,
            devise=payload.devise,
            libelle=f"Remboursement : {payload.motif}",
            remboursement_id=remboursement.id,
            cle_idempotence=str(uuid.uuid4()),
        ))

    journaliser(
        tdb, employe_id=emp.id, action="REMBOURSEMENT",
        objet="remboursements", valeur_apres=remboursement.numero_remboursement,
        motif=payload.motif, correlation_id=cle,
    )
    _transaction(tdb, "le remboursement")
    tdb.refresh(remboursement)
    # Lot 6 : trace l'ajustement de commission lié (best-effort).
    if facture is not None and facture.ordre_id is not None:
        from server.models.commission import TypeAjustement
        from server.services.commission import ajuster_depuis_evenement
        ajuster_depuis_evenement(
            tdb, ordre_id=facture.ordre_id,
            type_ajustement=TypeAjustement.REMBOURSEMENT,
            motif=f"Remboursement {remboursement.numero_remboursement} : {payload.motif}",
            origine_id=remboursement.id, employe_id=emp.id,
        )
    return RemboursementResponse.model_validate(remboursement)


@router.get("/remboursements", response_model=list[RemboursementResponse])
def lire_remboursements(auth: Auth = Depends(get_current_employe)):
    emp, tdb, _ = auth
    _exiger(tdb, emp, "remboursements:read")
    return [
        RemboursementResponse.model_validate(r)
        for r in tdb.query(Remboursement).order_by(
            Remboursement.date_creation.desc()
        ).all()
    ]
