"""
API Endpoints — Employés, Rôles et Authentification Métier (Lot 2).

Sécurité (CDC V3 §2.3, §4.3, §13) :
- la clé entreprise identifie le tenant mais ne remplace PAS l'authentification ;
- la création d'employé exige un JWT avec permission ``employes:create`` ;
- le login vérifie Argon2id et journalise TOUS les échecs, y compris les codes inconnus ;
- aucune exception interne n'est exposée au client.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from server.api.deps import exiger_permission, get_current_employe
from server.core.database import get_central_db
from server.core.security import create_access_token, hash_password, verify_password
from server.core.tenant_db import get_tenant_session
from server.models.registre import CleEntreprise, StatutCle, Tenant
from server.models.tenant_base import Employe, JournalAudit, Role
from server.schemas.employe import (
    EmployeCreationRequest,
    EmployeLoginRequest,
    EmployeResponse,
    TokenResponse,
)
from shared.enums import EtatProvisionnement

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tenant", tags=["Employés & Authentification"])


def _resoudre_tenant_par_cle(db: Session, cle_entreprise: str) -> Tenant:
    """Résout le tenant associé à une clé entreprise active."""
    cle = db.query(CleEntreprise).filter(
        CleEntreprise.cle == cle_entreprise,
        CleEntreprise.statut == StatutCle.ACTIVE,
    ).first()
    if not cle:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clé entreprise invalide ou inactive.",
        )
    tenant = db.query(Tenant).filter(
        Tenant.entreprise_id == cle.entreprise_id,
        Tenant.produit == cle.produit,
    ).first()
    if not tenant or tenant.etat_provisionnement != EtatProvisionnement.PRET:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant non provisionné ou introuvable.",
        )
    return tenant


@router.post(
    "/bootstrap/admin",
    response_model=EmployeResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=True,
)
def bootstrap_administrateur(
    payload: EmployeCreationRequest,
    central_db: Session = Depends(get_central_db),
):
    """
    Crée le PREMIER employé (Administrateur) d'un tenant.

    Cet endpoint n'est autorisé que si la base tenant ne contient aucun
    employé. Il utilise la clé entreprise comme secret d'enrôlement
    initial (CDC V3 §2.3) : une fois l'admin créé, toutes les autres
    opérations exigent un JWT.
    """
    tenant = _resoudre_tenant_par_cle(central_db, payload.cle_entreprise)
    tenant_gen = get_tenant_session(tenant.nom_base)
    tenant_db = next(tenant_gen)
    try:
        deja = tenant_db.query(Employe).count()
        if deja > 0:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Le bootstrap n'est plus autorisé : un employé existe déjà.",
            )
        if payload.employe.role_nom != "Administrateur":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Le bootstrap doit créer un Administrateur.",
            )
        admin = Employe(
            code_employe=payload.employe.code_employe,
            nom=payload.employe.nom,
            postnom=payload.employe.postnom,
            email=str(payload.employe.email) if payload.employe.email else None,
            telephone=payload.employe.telephone,
            adresse=payload.employe.adresse,
            password_hash=hash_password(payload.employe.mot_de_passe),
            actif=True,
        )
        role = tenant_db.query(Role).filter(Role.nom == "Administrateur").first()
        if not role:
            role = Role(
                nom="Administrateur",
                description="Administrateur du tenant — tous droits",
            )
            tenant_db.add(role)
            tenant_db.flush()
        admin.role_id = role.id
        tenant_db.add(admin)
        audit = JournalAudit(
            employe_id=admin.id,
            action="CREATION_EMPLOYE",
            objet="employes",
            valeur_apres="bootstrap administrateur",
            resultat="SUCCES",
        )
        tenant_db.add(audit)
        tenant_db.commit()
        tenant_db.refresh(admin)
        return EmployeResponse.model_validate(admin)
    except HTTPException:
        tenant_db.rollback()
        raise
    except Exception:
        tenant_db.rollback()
        logger.exception("Erreur bootstrap administrateur")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur interne lors du bootstrap.",
        )
    finally:
        tenant_db.close()


@router.post(
    "/employes",
    response_model=EmployeResponse,
    status_code=status.HTTP_201_CREATED,
)
def creer_employe(
    payload: EmployeCreationRequest,
    auth: tuple[Employe, Session, Tenant] = Depends(get_current_employe),
    central_db: Session = Depends(get_central_db),
):
    """
    Crée un employé dans la base de son entreprise.

    Exige un JWT avec la permission ``employes:create`` (ou un rôle
    Administrateur / Gérant). La clé entreprise dans le body sert
    uniquement à vérifier la cohérence du tenant cible.
    """
    _caller, _tdb, _tenant = auth
    # Le rôle du caller est vérifié via exiger_permission
    exiger_permission(_tdb, _caller, "employes:create")

    # La clé fournie doit correspondre au tenant du jeton
    cle_tenant = _resoudre_tenant_par_cle(central_db, payload.cle_entreprise)
    if cle_tenant.id != _tenant.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La clé ne correspond pas au tenant du jeton.",
        )

    tenant_gen = get_tenant_session(_tenant.nom_base)
    tenant_db = next(tenant_gen)
    try:
        existant = tenant_db.query(Employe).filter(
            Employe.code_employe == payload.employe.code_employe,
        ).first()
        if existant:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Un employé avec ce code existe déjà.",
            )

        role = tenant_db.query(Role).filter(
            Role.nom == payload.employe.role_nom
        ).first()
        if not role:
            role = Role(
                nom=payload.employe.role_nom,
                description=f"Rôle {payload.employe.role_nom}",
            )
            tenant_db.add(role)
            tenant_db.flush()

        employe = Employe(
            code_employe=payload.employe.code_employe,
            nom=payload.employe.nom,
            postnom=payload.employe.postnom,
            email=str(payload.employe.email) if payload.employe.email else None,
            telephone=payload.employe.telephone,
            adresse=payload.employe.adresse,
            password_hash=hash_password(payload.employe.mot_de_passe),
            role_id=role.id,
            actif=True,
        )
        tenant_db.add(employe)
        tenant_db.flush()

        audit = JournalAudit(
            employe_id=employe.id,
            action="CREATION_EMPLOYE",
            objet="employes",
            valeur_apres=f"code={employe.code_employe}, nom={employe.nom}",
            resultat="SUCCES",
        )
        tenant_db.add(audit)
        tenant_db.commit()
        tenant_db.refresh(employe)

        return EmployeResponse.model_validate(employe)
    except HTTPException:
        tenant_db.rollback()
        raise
    except Exception:
        tenant_db.rollback()
        logger.exception("Erreur création employé")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur interne lors de la création de l'employé.",
        )
    finally:
        tenant_db.close()


@router.post("/login", response_model=TokenResponse)
def login_employe(
    payload: EmployeLoginRequest,
    central_db: Session = Depends(get_central_db),
):
    """Authentifie un employé et retourne un jeton JWT signé."""
    tenant = _resoudre_tenant_par_cle(central_db, payload.cle_entreprise)

    tenant_gen = get_tenant_session(tenant.nom_base)
    tenant_db = next(tenant_gen)
    try:
        employe = tenant_db.query(Employe).filter(
            Employe.code_employe == payload.code_employe,
            Employe.actif.is_(True),
        ).first()

        if not employe or not verify_password(
            payload.mot_de_passe, employe.password_hash
        ):
            # Journaliser TOUS les échecs, y compris les codes inconnus (anti-fraude)
            audit = JournalAudit(
                employe_id=employe.id if employe else None,
                identifiant_installation=payload.identifiant_installation,
                action="LOGIN_ECHOUE",
                objet="authentification",
                valeur_apres=f"code={payload.code_employe}",
                resultat="ECHEC",
            )
            tenant_db.add(audit)
            tenant_db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Code employé ou mot de passe incorrect.",
            )

        access_token = create_access_token({
            "sub": str(employe.id),
            "code": employe.code_employe,
            "tenant_id": str(tenant.id),
        })

        audit = JournalAudit(
            employe_id=employe.id,
            identifiant_installation=payload.identifiant_installation,
            action="LOGIN_SUCCES",
            objet="authentification",
            resultat="SUCCES",
        )
        tenant_db.add(audit)
        tenant_db.commit()

        return {
            "succes": True,
            "access_token": access_token,
            "token_type": "bearer",
            "employe": EmployeResponse.model_validate(employe),
        }
    finally:
        tenant_db.close()
