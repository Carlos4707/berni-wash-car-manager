"""
Dépendances FastAPI communes.

Fournit les sessions de base de données et l'authentification employé
(JWT) partagée entre les routers métier (CDC V3 §4.3, §13).
"""

from collections.abc import Generator

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from server.core.database import get_central_db
from server.core.security import decode_access_token
from server.core.tenant_db import get_tenant_session
from server.models.registre import Tenant
from server.models.tenant_base import Employe

bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session, None, None]:
    """Alias pour la session de base centrale (registre)."""
    yield from get_central_db()


def get_current_employe(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    central_db: Session = Depends(get_central_db),
) -> Generator[tuple[Employe, Session, Tenant], None, None]:
    """
    Dépendance d'authentification employé.

    Vérifie le JWT (et non la clé entreprise), résout le tenant via
    ``tenant_id`` du token et fournit (employé, session tenant, tenant).

    Générateur FastAPI : la session tenant est fermée dans le ``finally``
    après la réponse, ce qui évite d'épuiser le pool de connexions.

    Lève 401 si le token est absent, invalide, expiré, ou si l'employé
    n'existe plus / est inactif dans la base tenant.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton d'authentification requis.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton invalide ou expiré.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    tenant_id = payload.get("tenant_id")
    employe_id = payload.get("sub")
    if not tenant_id or not employe_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton mal formé.",
        )

    tenant = central_db.query(Tenant).filter(
        Tenant.id == tenant_id
    ).first()
    if tenant is None or tenant.etat_provisionnement.value != "pret":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tenant invalide ou non provisionné.",
        )

    tenant_gen = get_tenant_session(tenant.nom_base)
    try:
        tenant_db = next(tenant_gen)
    except Exception:
        tenant_gen.close()
        raise
    try:
        employe = tenant_db.query(Employe).filter(
            Employe.id == employe_id,
            Employe.actif.is_(True),
        ).first()
        if employe is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Employé inactif ou introuvable.",
            )
        yield employe, tenant_db, tenant
    finally:
        tenant_db.close()
        tenant_gen.close()


def exiger_permission(db: Session, employe: Employe, code: str) -> None:
    """
    Vérifie qu'un employé possède une permission via son rôle.

    À utiliser dans les endpoints métier :
        ``exiger_permission(tdb, emp, "clients:create")``
    Lève 403 sinon. Les rôles Administrateur / Gérant ont tous les droits.
    """
    from server.models.tenant_base import Permission, Role, RolePermission

    role = db.query(Role).filter(Role.id == employe.role_id).first()
    if role and role.nom in ("Administrateur", "Gérant"):
        return
    if not role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Aucun rôle assigné.",
        )
    permission = db.query(Permission).filter(Permission.code == code).first()
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permission {code} inconnue.",
        )
    lien = db.query(RolePermission).filter(
        RolePermission.role_id == role.id,
        RolePermission.permission_id == permission.id,
    ).first()
    if not lien:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permission {code} requise.",
        )
