"""
Routes — Lot 8 : versions et mises à jour avec approbation (CDC V3 §10).

Le serveur publie des métadonnées vérifiables ; l'installation effective
est décidée par l'utilisateur. Aucune installation n'est forcée, même
en cas de faille critique (DECISION_LOT8 §4).
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from server.api.deps import get_db
from server.models.mise_a_jour import VersionLogiciel
from server.schemas.mise_a_jour import (
    DecisionCreate,
    DecisionResponse,
    VerificationCreate,
    VersionCreate,
    VersionResponse,
)
from server.services.mise_a_jour import (
    enregistrer_approbation,
    exiger_version,
    verifier,
)

router = APIRouter(prefix="/api/mises-a-jour", tags=["Lot 8 — Mises à jour"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=VersionResponse)
def publier_version(payload: VersionCreate, db: Session = Depends(get_db)):
    """Publie une version avec ses éléments de vérification."""
    if db.query(VersionLogiciel).filter(
        VersionLogiciel.version == payload.version,
    ).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette version existe déjà.",
        )
    version = VersionLogiciel(
        version=payload.version,
        notes=payload.notes,
        prerequis=payload.prerequis,
        signature=payload.signature,
        somme_checksum=payload.somme_checksum,
        critique=payload.critique,
        urgence=(
            "Mise à jour de sécurité critique — approbation requise."
            if payload.critique else None
        ),
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return VersionResponse.model_validate(version)


@router.get("", response_model=list[VersionResponse])
def lire_versions(db: Session = Depends(get_db)):
    """Liste des versions publiées (métadonnées publiques uniquement)."""
    return [
        VersionResponse.model_validate(v)
        for v in db.query(VersionLogiciel).order_by(
            VersionLogiciel.date_publication.desc()
        ).all()
    ]


@router.post("/verifier")
def verifier_version(payload: VerificationCreate, db: Session = Depends(get_db)):
    """Vérifie signature et somme ; ne déclenche aucune installation."""
    version = exiger_version(db, payload.version)
    valide = verifier(version, payload.signature, payload.somme_checksum)
    if not valide:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Signature ou somme de contrôle invalide.",
        )
    return {
        "verifie": True,
        "version": version.version,
        "installe": False,
        "message": "Vérification réussie ; approbation de l'utilisateur requise.",
    }


@router.post("/decision", response_model=DecisionResponse)
def decider(payload: DecisionCreate, db: Session = Depends(get_db)):
    """Enregistre ACCEPTEE, REFUSEE ou DIFFEREE, de façon idempotente."""
    version = exiger_version(db, payload.version)
    _objet, nouveau = enregistrer_approbation(
        db, version, payload.decision.value, str(payload.cle_idempotence),
    )
    db.commit()
    return DecisionResponse(decision=payload.decision, idempotent=not nouveau)
