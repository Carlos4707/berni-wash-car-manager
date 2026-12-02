"""
Routes SaaS — Activation et vérification de machines.

Endpoints compatibles avec le portail BERNIWEGI TECHNOLOGY V2 :
- POST /api/saas/activate
- POST /api/saas/verify
- POST /api/saas/entreprise  (provisioning — Lot 1)

CDC V3 §15 : préserver la compatibilité avec les API déjà publiées.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from server.api.deps import get_db
from server.schemas.saas import (
    ActivationRequest,
    ActivationResponse,
    CreationEntrepriseRequest,
    CreationEntrepriseResponse,
    VerificationRequest,
    VerificationResponse,
)
from server.services.activation import activer_machine, verifier_machine
from server.services.provisioning import provisionner_entreprise

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/saas", tags=["SaaS"])


# ══════════════════════════════════════════════════════════════════
#  POST /api/saas/entreprise — Création et provisionnement
# ══════════════════════════════════════════════════════════════════

@router.post(
    "/entreprise",
    response_model=CreationEntrepriseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer une entreprise et provisionner sa base",
    description=(
        "Crée le compte entreprise, génère la clé, crée la base "
        "PostgreSQL dédiée et l'abonnement initial. Idempotent."
    ),
)
def creer_entreprise(
    request: CreationEntrepriseRequest,
    db: Session = Depends(get_db),
) -> CreationEntrepriseResponse:
    """Provisionnement complet d'une entreprise (CDC V3 §3.1)."""
    try:
        resultat = provisionner_entreprise(
            db,
            nom_commercial=request.nom_commercial,
            raison_sociale=request.raison_sociale,
            email_proprietaire=request.email_proprietaire,
            telephone_proprietaire=request.telephone_proprietaire,
            forfait=request.forfait,
            produit=request.produit,
        )
    except Exception as exc:
        logger.exception("Erreur provisioning")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur lors du provisionnement.",
        ) from exc

    reponse = CreationEntrepriseResponse(**resultat)
    if not reponse.succes:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=reponse.model_dump(mode="json"),
        )
    return reponse


# ══════════════════════════════════════════════════════════════════
#  POST /api/saas/activate — Activation de machine
# ══════════════════════════════════════════════════════════════════

@router.post(
    "/activate",
    response_model=ActivationResponse,
    summary="Activer une machine pour une entreprise",
    description=(
        "Enrôle un poste client. Vérifie la clé, le produit, "
        "l'abonnement et le quota de machines."
    ),
)
def activate(
    request: ActivationRequest,
    db: Session = Depends(get_db),
) -> ActivationResponse:
    """Activation d'une machine (CDC V3 §2.2, §3.3)."""
    resultat = activer_machine(
        db,
        cle_entreprise=request.cle_entreprise,
        produit=request.produit,
        identifiant_installation=request.identifiant_installation,
        empreinte_materielle=request.empreinte_materielle,
        nom_poste=request.nom_poste,
    )
    return ActivationResponse(**resultat)


# ══════════════════════════════════════════════════════════════════
#  POST /api/saas/verify — Vérification de machine
# ══════════════════════════════════════════════════════════════════

@router.post(
    "/verify",
    response_model=VerificationResponse,
    summary="Vérifier qu'une machine est toujours autorisée",
    description=(
        "Contrôle la validité de la clé, de l'abonnement et "
        "de l'empreinte matérielle. Met à jour la date de vérification."
    ),
)
def verify(
    request: VerificationRequest,
    db: Session = Depends(get_db),
) -> VerificationResponse:
    """Vérification périodique d'une machine (CDC V3 §3.2)."""
    resultat = verifier_machine(
        db,
        cle_entreprise=request.cle_entreprise,
        produit=request.produit,
        identifiant_installation=request.identifiant_installation,
        empreinte_materielle=request.empreinte_materielle,
    )
    return VerificationResponse(**resultat)
