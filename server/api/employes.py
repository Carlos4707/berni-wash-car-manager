"""
API Endpoints — Employés, Rôles et Authentification Métier (Lot 2).
"""

import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from server.core.database import get_central_db
from server.core.security import hash_password, verify_password, create_access_token
from server.core.tenant_db import get_tenant_session
from server.models.registre import CleEntreprise, Tenant, StatutCle
from server.models.tenant_base import Employe, Role, JournalAudit
from server.schemas.employe import EmployeCreate, EmployeLoginRequest, EmployeResponse, TokenResponse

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
    if not tenant or tenant.etat_provisionnement != "pret":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant non provisionné ou introuvable.",
        )
    return tenant


@router.post("/employes", response_model=EmployeResponse, status_code=status.HTTP_201_CREATED)
def creer_employe(
    cle_entreprise: str,
    payload: EmployeCreate,
    central_db: Session = Depends(get_central_db),
):
    """Crée un nouvel employé dans la base de l'entreprise."""
    tenant = _resoudre_tenant_par_cle(central_db, cle_entreprise)
    
    tenant_gen = get_tenant_session(tenant.nom_base)
    tenant_db = next(tenant_gen)
    try:
        existant = tenant_db.query(Employe).filter(
            Employe.code_employe == payload.code_employe,
        ).first()
        if existant:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Un employé avec ce code existe déjà.",
            )

        role = tenant_db.query(Role).filter(Role.nom == payload.role_nom).first()
        if not role:
            role = Role(nom=payload.role_nom, description=f"Rôle {payload.role_nom}")
            tenant_db.add(role)
            tenant_db.flush()

        employe = Employe(
            code_employe=payload.code_employe,
            nom=payload.nom,
            postnom=payload.postnom,
            email=payload.email,
            telephone=payload.telephone,
            adresse=payload.adresse,
            password_hash=hash_password(payload.mot_de_passe),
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
    except Exception as exc:
        tenant_db.rollback()
        logger.error("Erreur création employé : %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        )
    finally:
        tenant_db.close()


@router.post("/login", response_model=TokenResponse)
def login_employe(
    payload: EmployeLoginRequest,
    central_db: Session = Depends(get_central_db),
):
    """Authentifie un employé et retourne un jeton JWT (CDC V3 §4.3)."""
    tenant = _resoudre_tenant_par_cle(central_db, payload.cle_entreprise)

    tenant_gen = get_tenant_session(tenant.nom_base)
    tenant_db = next(tenant_gen)
    try:
        employe = tenant_db.query(Employe).filter(
            Employe.code_employe == payload.code_employe,
            Employe.actif.is_(True),
        ).first()

        if not employe or not verify_password(payload.mot_de_passe, employe.password_hash):
            if employe:
                audit = JournalAudit(
                    employe_id=employe.id,
                    action="LOGIN_ECHOUE",
                    objet="authentification",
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
            action="LOGIN_SUCCES",
            objet="authentification",
            resultat="SUCCES",
        )
        tenant_db.add(audit)
        tenant_db.commit()

        emp_resp = EmployeResponse.model_validate(employe)

        return {
            "succes": True,
            "access_token": access_token,
            "token_type": "bearer",
            "employe": emp_resp,
        }
    finally:
        tenant_db.close()
