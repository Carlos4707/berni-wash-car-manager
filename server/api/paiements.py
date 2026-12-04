"""
Routes — Lot 7 : webhooks AvadaPay et paiements d'abonnement.

Le corps brut de la requête est utilisé pour vérifier la signature HMAC.
Aucun secret, aucune référence brute et aucune charge brute ne sont exposés.
"""

import hashlib
import json
import logging
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.api.deps import get_db
from server.models.paiement_abonnement import PaiementAbonnement
from server.models.registre import Entreprise
from server.services.paiement_abonnement import (
    configurer_renouvellement_auto,
    enregistrer_evenement,
    enregistrer_paiement,
    exiger_secret_configure,
    marquer_traite,
    renouveler_achat,
    verifier_signature_hmac,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/saas", tags=["Lot 7 — Paiements"])


class WebhookResponse(BaseModel):
    succes: bool
    evenement_id: str
    idempotent: bool
    message: str


class PaiementManuelCreate(BaseModel):
    entreprise_id: uuid.UUID
    achat_type: str
    achat_id: uuid.UUID
    montant: float
    devise: str
    moyen: str
    statut: str
    cle_idempotence: uuid.UUID


class RenouvellementAutoCreate(BaseModel):
    achat_type: str
    achat_id: uuid.UUID
    automatique: bool
    consentement: bool


def _numero_paiement(db: Session) -> str:
    """Numéro unique simple, arbitré par la contrainte d'unicité en base."""
    return "PAB-" + uuid.uuid4().hex[:16].upper()


def _entreprise_par_reference(db: Session, reference: str) -> Entreprise | None:
    """
    Retrouve l'entreprise à partir de la référence transmise à AvadaPay.

    La référence contient l'identifiant entreprise. En l'absence de
    correspondance, le paiement est enregistré avec un achat générique :
    aucun renouvellement n'est alors validé.
    """
    try:
        entreprise_id = uuid.UUID(reference)
    except (ValueError, AttributeError):
        return None
    return db.get(Entreprise, entreprise_id)


@router.post("/webhooks/avadapay", response_model=WebhookResponse)
async def webhook_avadapay(
    request: Request,
    db: Session = Depends(get_db),
    x_avada_signature: str | None = Header(default=None, alias="X-AvadaPay-Signature"),
):
    """Reçoit un événement AvadaPay signé (HMAC-SHA256)."""
    secret = exiger_secret_configure()
    corps = await request.body()

    if not verifier_signature_hmac(corps, x_avada_signature or "", secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Signature webhook invalide.",
        )

    try:
        charge = json.loads(corps)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Charge webhook invalide.",
        ) from exc

    evenement_id = str(charge.get("evenement_id") or "")
    if not evenement_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Identifiant d'événement absent.",
        )

    evenement, est_nouveau = enregistrer_evenement(
        db,
        evenement_id=evenement_id,
        type_evenement=str(charge.get("type", "")),
        signature_verifiee=True,
        charge=corps,
    )
    if not est_nouveau:
        return WebhookResponse(
            succes=True,
            evenement_id=evenement_id,
            idempotent=True,
            message="Événement déjà traité.",
        )

    entreprise = _entreprise_par_reference(db, str(charge.get("reference", "")))
    if entreprise is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Référence entreprise inconnue.",
        )
    confirme = str(charge.get("statut", "")).upper() == "CONFIRME"

    paiement, paiement_nouveau = enregistrer_paiement(
        db,
        numero_paiement=_numero_paiement(db),
        entreprise_id=entreprise.id,
        achat_type="abonnement",
        achat_id=entreprise.id,
        montant=float(charge.get("montant", 0)),
        devise=str(charge.get("devise", "")).upper(),
        moyen=str(charge.get("moyen", "CARTE")),
        reference=str(charge.get("reference", "")),
        evenement_id=evenement_id,
        cle_idempotence=hashlib.sha256(evenement_id.encode()).hexdigest()[:64],
        confirme=confirme,
    )
    marquer_traite(db, evenement)
    db.commit()

    logger.info(
        "Webhook AvadaPay traité : %s (paiement %s)",
        evenement_id[:8], paiement.numero_paiement,
    )
    return WebhookResponse(
        succes=True,
        evenement_id=evenement_id,
        idempotent=not paiement_nouveau,
        message="Événement enregistré.",
    )


@router.post("/paiements", status_code=status.HTTP_201_CREATED)
def declarer_paiement(payload: PaiementManuelCreate, db: Session = Depends(get_db)):
    """Déclare un paiement manuel ; ne renouvelle que si confirmé."""
    if payload.achat_type not in ("abonnement", "extension"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="achat_type doit être 'abonnement' ou 'extension'.",
        )
    confirme = payload.statut.lower() == "confirme"
    paiement, nouveau = enregistrer_paiement(
        db,
        numero_paiement=_numero_paiement(db),
        entreprise_id=payload.entreprise_id,
        achat_type=payload.achat_type,
        achat_id=payload.achat_id,
        montant=payload.montant,
        devise=payload.devise.upper(),
        moyen=payload.moyen,
        reference=None,
        evenement_id="manuel-" + str(payload.cle_idempotence),
        cle_idempotence=str(payload.cle_idempotence),
        confirme=confirme,
    )
    if confirme and nouveau:
        renouveler_achat(
            db, achat_type=payload.achat_type, achat_id=payload.achat_id,
        )
    db.commit()
    return {
        "numero_paiement": paiement.numero_paiement,
        "statut": paiement.statut.value,
        "idempotent": not nouveau,
    }


@router.post("/renouvellement-auto")
def renouvellement_auto(payload: RenouvellementAutoCreate, db: Session = Depends(get_db)):
    """Active/désactive le renouvellement automatique d'un achat."""
    actif = configurer_renouvellement_auto(
        db,
        achat_type=payload.achat_type,
        achat_id=payload.achat_id,
        automatique=payload.automatique,
        consentement=payload.consentement,
    )
    db.commit()
    return {"renouvellement_auto": actif}


@router.get("/reconciliation")
def reconciliation(entreprise_id: uuid.UUID, db: Session = Depends(get_db)):
    """Rapport d'écart par devise : aucune somme multi-devises."""
    lignes = db.query(
        PaiementAbonnement.devise,
        PaiementAbonnement.statut,
        PaiementAbonnement.montant,
    ).filter(PaiementAbonnement.entreprise_id == entreprise_id).all()
    totaux: dict[tuple[str, str], float] = {}
    for devise, statut, montant in lignes:
        cle = (devise, statut.value)
        totaux[cle] = totaux.get(cle, 0.0) + float(montant)
    return [
        {"devise": devise, "statut": statut, "total": round(total, 2)}
        for (devise, statut), total in sorted(totaux.items())
    ]
