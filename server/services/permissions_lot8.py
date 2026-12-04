"""Seeding idempotent des permissions Lot 8 — langues et devises."""

import logging

from sqlalchemy.orm import Session

from server.models.tenant_base import Permission, Role, RolePermission

logger = logging.getLogger(__name__)

PERMISSIONS_LOT8: frozenset[str] = frozenset({
    "langues:read", "langues:configure",
    "devise:read", "devise:configure",
})

ROLES_PERMISSIONS_LOT8: dict[str, frozenset[str]] = {
    "Administrateur": PERMISSIONS_LOT8,
    "Gérant": PERMISSIONS_LOT8,
}


def assurer_permissions_lot8(tdb: Session) -> None:
    """Insère les permissions et liens manquants — jamais de suppression."""
    modifie = False
    permissions = {p.code: p for p in tdb.query(Permission).all()}
    for code in sorted(PERMISSIONS_LOT8):
        if code not in permissions:
            objet = Permission(code=code, description=f"Permission Lot 8 : {code}")
            tdb.add(objet)
            permissions[code] = objet
            modifie = True

    roles = {r.nom: r for r in tdb.query(Role).all()}
    for nom in ROLES_PERMISSIONS_LOT8:
        if nom not in roles:
            objet = Role(nom=nom, description=f"Rôle {nom} — droits internationalisation")
            tdb.add(objet)
            roles[nom] = objet
            modifie = True

    tdb.flush()
    liens = {
        (lp.role_id, lp.permission_id) for lp in tdb.query(RolePermission).all()
    }
    for nom, codes in ROLES_PERMISSIONS_LOT8.items():
        role = roles[nom]
        for code in codes:
            paire = (role.id, permissions[code].id)
            if paire not in liens:
                tdb.add(RolePermission(role_id=role.id, permission_id=permissions[code].id))
                modifie = True

    if modifie:
        tdb.commit()
        logger.info("Permissions internationalisation Lot 8 vérifiées/insérées.")
