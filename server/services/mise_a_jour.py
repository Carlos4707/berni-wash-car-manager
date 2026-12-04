"""
Service des mises à jour — Lot 8 (CDC V3 §10).

Vérifie signature et somme de contrôle avant toute installation.
Le secret vient de la configuration (.env), jamais du code ni de la base.
La décision finale appartient toujours à l'utilisateur, même pour une
faille critique (DECISION_LOT8 §4).
"""

import hashlib
import hmac

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.config import settings
from server.models.mise_a_jour import ApprobationMiseAJour, VersionLogiciel


def verifier(
    version: VersionLogiciel,
    signature_fournie: str,
    somme_fournie: str,
) -> bool:
    """Signature HMAC et somme SHA-256 doivent correspondre."""
    secret = settings.version_signature_secret
    if not secret or not signature_fournie or not somme_fournie:
        return False
    charge = f"version-{version.version}-payload".encode()
    attendue = hmac.new(secret.encode("utf-8"), charge, hashlib.sha256).hexdigest()
    signature_ok = hmac.compare_digest(attendue, signature_fournie)
    somme_ok = hmac.compare_digest(
        hashlib.sha256(charge).hexdigest(), somme_fournie,
    )
    return signature_ok and somme_ok


def enregistrer_approbation(
    db: Session,
    version: VersionLogiciel,
    decision: str,
    cle_idempotence: str,
) -> tuple[ApprobationMiseAJour, bool]:
    """Enregistre la décision, de façon idempotente."""
    existante = db.query(ApprobationMiseAJour).filter(
        ApprobationMiseAJour.cle_idempotence == cle_idempotence,
    ).first()
    if existante is not None:
        return existante, False
    objet = ApprobationMiseAJour(
        version_id=version.id,
        decision=decision,
        cle_idempotence=cle_idempotence,
    )
    db.add(objet)
    db.flush()
    return objet, True


def exiger_version(db: Session, numero: str) -> VersionLogiciel:
    version = db.query(VersionLogiciel).filter(
        VersionLogiciel.version == numero,
    ).first()
    if version is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version introuvable.",
        )
    return version
