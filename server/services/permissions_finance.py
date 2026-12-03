"""
Seeding idempotent des permissions Lot 5 (CDC V3 §4.3, §7.5, §7.6).

Les lots 2-4 utilisaient uniquement l'Administrateur (court-circuité
par ``exiger_permission``). Le lot 5 introduit Caissier et Comptable,
qui ont besoin de permissions explicites dans chaque base tenant.
"""

import logging

from sqlalchemy.orm import Session

from server.models.tenant_base import Permission, Role, RolePermission

logger = logging.getLogger(__name__)

PERMISSIONS_LOT5: frozenset[str] = frozenset({
    "factures:create", "factures:read", "factures:update",
    "paiements:create", "paiements:read",
    "avoirs:create", "avoirs:read",
    "remboursements:create", "remboursements:read",
    "recus:read",
    "caisse:open", "caisse:close", "caisse:read",
    "mouvements:create", "mouvements:read",
    "depenses:create", "depenses:read",
    "finances:read",
})

ROLES_PERMISSIONS: dict[str, frozenset[str]] = {
    "Caissier": frozenset({
        "factures:read", "paiements:create", "paiements:read",
        "recus:read", "caisse:open", "caisse:close", "caisse:read",
        "mouvements:create", "mouvements:read",
        "depenses:create", "depenses:read",
    }),
    "Comptable": frozenset({
        "factures:create", "factures:read", "factures:update",
        "avoirs:create", "avoirs:read",
        "remboursements:create", "remboursements:read",
        "depenses:create", "depenses:read",
        "finances:read", "caisse:read", "recus:read",
    }),
    "Superviseur": frozenset({
        "factures:read", "paiements:read", "caisse:read",
        "finances:read", "recus:read",
    }),
}


def assurer_permissions_finance(tdb: Session) -> None:
    """Insère les rôles, permissions et liens manquants — jamais de suppression."""
    modifie = False
    permissions = {
        p.code: p for p in tdb.query(Permission).all()
    }
    for code in sorted(PERMISSIONS_LOT5):
        if code not in permissions:
            objet = Permission(code=code, description=f"Permission Lot 5 : {code}")
            tdb.add(objet)
            permissions[code] = objet
            modifie = True

    roles = {r.nom: r for r in tdb.query(Role).all()}
    for nom in ROLES_PERMISSIONS:
        if nom not in roles:
            objet = Role(nom=nom, description=f"Rôle {nom} — droits financiers")
            tdb.add(objet)
            roles[nom] = objet
            modifie = True

    tdb.flush()
    liens = {
        (lp.role_id, lp.permission_id)
        for lp in tdb.query(RolePermission).all()
    }
    for nom, codes in ROLES_PERMISSIONS.items():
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
        logger.info("Permissions financières Lot 5 vérifiées/insérées.")
