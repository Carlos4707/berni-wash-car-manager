"""
Service des paiements d'abonnement — Lot 7 (CDC V3 §5, DECISION_LOT7).

Règles :
- signature HMAC vérifiée en temps constant avant tout traitement ;
- idempotence par identifiant d'événement ;
- aucune référence de paiement brute stockée (hash SHA-256) ;
- aucun renouvellement validé sans confirmation fiable.
"""

import hashlib
import hmac
import logging
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.config import settings
from server.models.paiement_abonnement import (
    EvenementWebhook,
    PaiementAbonnement,
    StatutPaiement,
    TraitementWebhook,
)
from server.models.registre import Abonnement, Extension
from shared.enums import StatutAbonnement

logger = logging.getLogger(__name__)


def verifier_signature_hmac(charge: bytes, signature: str, secret: str) -> bool:
    """Vérifie la signature HMAC-SHA256 en temps constant."""
    if not secret or not signature:
        return False
    attendue = hmac.new(secret.encode("utf-8"), charge, hashlib.sha256).hexdigest()
    return hmac.compare_digest(attendue, signature)


def empreinte(charge: bytes) -> str:
    """Hash de la charge brute — jamais stockée en clair."""
    return hashlib.sha256(charge).hexdigest()


def _reference_hash(reference: str | None) -> str | None:
    if not reference:
        return None
    return hashlib.sha256(reference.encode("utf-8")).hexdigest()


def enregistrer_evenement(
    db: Session,
    *,
    evenement_id: str,
    type_evenement: str,
    signature_verifiee: bool,
    charge: bytes,
    detail: str | None = None,
) -> tuple[EvenementWebhook, bool]:
    """Enregistre un événement. Retourne (evenement, est_nouveau)."""
    existant = db.query(EvenementWebhook).filter(
        EvenementWebhook.evenement_id == evenement_id,
    ).first()
    if existant is not None:
        return existant, False

    evenement = EvenementWebhook(
        evenement_id=evenement_id,
        type_evenement=type_evenement,
        signature_verifiee=signature_verifiee,
        charge_hash=empreinte(charge),
        statut_traitement=(
            TraitementWebhook.RECU if signature_verifiee
            else TraitementWebhook.ECARTE
        ),
        detail=detail,
    )
    db.add(evenement)
    db.flush()
    return evenement, True


def enregistrer_paiement(
    db: Session,
    *,
    numero_paiement: str,
    entreprise_id: uuid.UUID,
    achat_type: str,
    achat_id: uuid.UUID,
    montant: float,
    devise: str,
    moyen: str,
    reference: str | None,
    evenement_id: str,
    cle_idempotence: str,
    confirme: bool,
) -> tuple[PaiementAbonnement, bool]:
    """Crée un paiement de façon idempotente. Retourne (paiement, est_nouveau)."""
    existant = db.query(PaiementAbonnement).filter(
        PaiementAbonnement.cle_idempotence == cle_idempotence,
    ).first()
    if existant is not None:
        return existant, False

    paiement = PaiementAbonnement(
        numero_paiement=numero_paiement,
        entreprise_id=entreprise_id,
        achat_type=achat_type,
        achat_id=achat_id,
        montant=float(montant),
        devise=devise,
        moyen=moyen,
        statut=(
            StatutPaiement.CONFIRME if confirme else StatutPaiement.EN_ATTENTE
        ),
        reference_hash=_reference_hash(reference),
        evenement_id=evenement_id,
        cle_idempotence=cle_idempotence,
        date_confirmation=datetime.now(UTC) if confirme else None,
    )
    db.add(paiement)
    db.flush()
    return paiement, True


def exiger_secret_configure() -> str:
    """Le secret webhook doit être configuré dans l'environnement."""
    secret = settings.avadapay_webhook_secret
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Paiement automatique non configuré.",
        )
    return secret


def marquer_traite(db: Session, evenement: EvenementWebhook) -> None:
    evenement.statut_traitement = TraitementWebhook.TRAITE
    evenement.date_traitement = datetime.now(UTC)
    db.flush()


def _achat(db: Session, achat_type: str, achat_id: uuid.UUID):
    """Retourne l'achat (abonnement ou extension) ou None."""
    if achat_type == "abonnement":
        return db.get(Abonnement, achat_id)
    if achat_type == "extension":
        return db.get(Extension, achat_id)
    return None


def renouveler_achat(
    db: Session,
    *,
    achat_type: str,
    achat_id: uuid.UUID,
    duree_jours: int = 30,
) -> datetime:
    """
    Prolonge l'échéance d'un seul achat, sans toucher aux autres
    (CDC V3 §5.3). Ne doit être appelé qu'après confirmation fiable.
    """
    achat = _achat(db, achat_type, achat_id)
    if achat is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Achat introuvable.",
        )
    maintenant = datetime.now(UTC)
    base = max(achat.date_echeance, maintenant)
    achat.date_echeance = base + timedelta(days=duree_jours)
    achat.statut = StatutAbonnement.ACTIF
    db.flush()
    return achat.date_echeance


def configurer_renouvellement_auto(
    db: Session,
    *,
    achat_type: str,
    achat_id: uuid.UUID,
    automatique: bool,
    consentement: bool,
) -> bool:
    """Active/désactive le renouvellement automatique avec consentement explicite."""
    if automatique and not consentement:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Le consentement explicite est requis pour le renouvellement automatique.",
        )
    achat = _achat(db, achat_type, achat_id)
    if achat is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Achat introuvable.",
        )
    achat.renouvellement_auto = automatique
    db.flush()
    return automatique
