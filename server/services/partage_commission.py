"""
Service de partage des commissions — Lot 7 (DECISION_LOT7 §3).

Le partage ne réécrit jamais une commission calculée au lot 6 :
il crée des parts figées, dans la devise d'origine, avec arrondi
ligne par ligne et somme exacte des parts = montant de la commission.
"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.models.commission import Commission
from server.models.partage_commission import (
    PartCommission,
    ReglePartageCommission,
)


def verifier_regles(regles: list[ReglePartageCommission]) -> None:
    """La somme des parts configurées doit être exactement 100."""
    if not regles:
        return
    total = round(sum(float(r.pourcentage) for r in regles), 2)
    if total != 100.0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"La somme des parts doit être 100 (actuellement {total}).",
        )


def calculer_parts(
    db: Session,
    commission: Commission,
    regles: list[ReglePartageCommission],
    cle_idempotence: str,
) -> list[PartCommission]:
    """Calcule les parts d'une commission sans muter la commission."""
    verifier_regles(regles)
    existantes = db.query(PartCommission).filter(
        PartCommission.commission_id == commission.id,
    ).all()
    if existantes:
        return existantes

    montant = round(float(commission.montant), 2)
    if not regles:
        parts = [PartCommission(
            commission_id=commission.id,
            role="Laveur",
            employe_id=commission.employe_id,
            pourcentage=100.0,
            montant=montant,
            devise=commission.devise,
            cle_idempotence=cle_idempotence + "-defaut",
        )]
    else:
        parts = []
        cumule = 0.0
        for regle in regles:
            part = round(montant * float(regle.pourcentage) / 100, 2)
            cumule = round(cumule + part, 2)
            parts.append(PartCommission(
                commission_id=commission.id,
                role=regle.role,
                employe_id=commission.employe_id,
                pourcentage=float(regle.pourcentage),
                montant=part,
                devise=commission.devise,
                cle_idempotence=f"{cle_idempotence}-{regle.role}",
            ))
        # L'arrondi ligne par ligne peut laisser un centime : on l'absorbe
        # dans la dernière part pour garantir somme = montant figé.
        if parts and cumule != montant:
            parts[-1].montant = round(parts[-1].montant + (montant - cumule), 2)

    for part in parts:
        db.add(part)
    db.flush()
    return parts
