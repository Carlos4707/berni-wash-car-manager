"""
Seed idempotent des permissions Lot 10 (D3.3).

Les permissions vivent dans chaque base tenant (modèles TenantBase), comme
les codes lot 5/6/8. Aucun nouveau rôle n'est ajouté à ROLES_AUTORISES.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.models.tenant_base import Permission, Role, RolePermission

CODES_LOT10 = (
    "support:read",
    "support:write",
    "support:escalade",
    "supervision:read",
    "sauvegarde:read",
)

ROLES_LOT10 = ("Administrateur", "Gérant", "Superviseur")


def assurer_permissions_lot10(tdb: Session) -> None:
    """Crée les permissions et les attache idempotemment aux rôles autorisés."""
    for code in CODES_LOT10:
        permission = tdb.scalar(select(Permission).where(Permission.code == code))
        if permission is None:
            permission = Permission(code=code, description=f"Lot 10 — {code}")
            tdb.add(permission)
            tdb.flush()
        for nom_role in ROLES_LOT10:
            role = tdb.scalar(select(Role).where(Role.nom == nom_role))
            if role is None:
                continue
            lien = tdb.scalar(
                select(RolePermission).where(
                    RolePermission.role_id == role.id,
                    RolePermission.permission_id == permission.id,
                )
            )
            if lien is None:
                tdb.add(RolePermission(role_id=role.id, permission_id=permission.id))
    tdb.commit()
