"""Seeding idempotent des permissions Lot 6 — commissions (CDC V3 §7.4)."""

import logging

from sqlalchemy.orm import Session

from server.models.tenant_base import Permission, Role, RolePermission

logger = logging.getLogger(__name__)

PERMISSIONS_LOT6: frozenset[str] = frozenset({
    "regles_commission:create", "regles_commission:read",
    "commissions:calculate", "commissions:read",
    "commissions:submit", "commissions:approve",
    "commissions:pay", "commissions:cancel", "commissions:adjust",
})

ROLES_PERMISSIONS_LOT6: dict[str, frozenset[str]] = {
    "Comptable": PERMISSIONS_LOT6,
    "Caissier": frozenset({"commissions:read"}),
    "Superviseur": frozenset({"commissions:read"}),
}


def assurer_permissions_lot6(tdb: Session) -> None:
    """Insère les permissions et liens manquants — jamais de suppression."""
    modifie = False
    permissions = {p.code: p for p in tdb.query(Permission).all()}
    for code in sorted(PERMISSIONS_LOT6):
        if code not in permissions:
            objet = Permission(code=code, description=f"Permission Lot 6 : {code}")
            tdb.add(objet)
            permissions[code] = objet
            modifie = True

    roles = {r.nom: r for r in tdb.query(Role).all()}
    for nom in ROLES_PERMISSIONS_LOT6:
        if nom not in roles:
            objet = Role(nom=nom, description=f"Rôle {nom} — droits commissions")
            tdb.add(objet)
            roles[nom] = objet
            modifie = True

    tdb.flush()
    liens = {
        (lp.role_id, lp.permission_id) for lp in tdb.query(RolePermission).all()
    }
    for nom, codes in ROLES_PERMISSIONS_LOT6.items():
        role = roles[nom]
        for code in codes:
            paire = (role.id, permissions[code].id)
            if paire not in liens:
                tdb.add(RolePermission(
                    role_id=role.id, permission_id=permissions[code].id,
                ))
                modifie = True

    if modifie:
        tdb.commit()
        logger.info("Permissions commissions Lot 6 vérifiées/insérées.")
