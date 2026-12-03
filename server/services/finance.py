"""
Logique métier Lot 5 — facturation, caisse et finances.

Fonctions pures ou quasi-pures, indépendantes de FastAPI, réutilisables
par les routers. Aucun calcul de commission (CDC V3 §7.4).
"""

import json
import logging
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.models.finance import (
    TRANSITIONS_FACTURE,
    EtatFacture,
    Facture,
    MouvementCaisse,
    Paiement,
    SessionCaisse,
)
from server.models.tenant_base import JournalAudit, Ordre

logger = logging.getLogger(__name__)


def a_float(valeur: Any) -> float:
    """Convertit un Decimal SQLAlchemy en float pour les réponses API."""
    if valeur is None:
        return 0.0
    return float(valeur)


def generer_numero(tdb: Session, prefixe: str, modele: Any, champ: str) -> str:
    """Numéro unique par entreprise, avec boucle anti-collision."""
    prefix = f"{prefixe}-{datetime.now(UTC):%Y%m%d}-"
    count = tdb.query(modele).filter(
        getattr(modele, champ).like(f"{prefix}%")
    ).count() + 1
    while True:
        numero = f"{prefix}{count:04d}"
        if not tdb.query(modele).filter(getattr(modele, champ) == numero).first():
            return numero
        count += 1


def verifier_idempotence(
    tdb: Session, modele: Any, cle: str, empreinte: str,
) -> Any | None:
    """
    Renvoie l'objet existant si la clé est déjà utilisée.

    - empreinte identique -> objet existant (réponse 200, pas de doublon)
    - empreinte différente -> 409 Conflict
    - clé inexistante -> None
    """
    objet = tdb.query(modele).filter(modele.cle_idempotence == cle).first()
    if objet is None:
        return None
    empreinte_existante = getattr(objet, "empreinte_request", None)
    if empreinte_existante is None:
        empreinte_existante = empreinte_de(objet)
    if empreinte_existante != empreinte:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Clé d'idempotence déjà utilisée pour une opération différente.",
        )
    return objet


def empreinte_de(objet: Any) -> str:
    """Empreinte stable des champs métier d'une opération financière."""
    champs = {
        "Facture": ["client_id", "total", "devise"],
        "Paiement": ["facture_id", "montant", "devise", "moyen"],
        "Avoir": ["facture_id", "montant", "devise", "motif"],
        "Remboursement": ["paiement_id", "montant", "devise", "motif"],
        "SessionCaisse": ["employe_id", "fonds_initial", "devise"],
        "Depense": ["session_id", "montant", "devise", "justificatif_ref"],
        "MouvementCaisse": ["session_id", "nature", "montant", "devise"],
    }
    nom = type(objet).__name__
    valeurs = []
    for champ in champs.get(nom, []):
        valeur = getattr(objet, champ, None)
        if isinstance(valeur, (Decimal, float)):
            valeur = float(valeur)
        valeurs.append(str(valeur))
    return json.dumps(valeurs, ensure_ascii=False)


def empreinte_payload(donnees: dict) -> str:
    """Empreinte stable d'un corps de requête (avant création de l'objet)."""
    return json.dumps(
        [str(donnees.get(k, "")) for k in sorted(donnees)],
        ensure_ascii=False, sort_keys=True,
    )


def exiger_meme_devise(devise_facture: str, devise_operation: str) -> None:
    """Refuse toute opération dans une devise différente (CDC V3 §7.6)."""
    if devise_facture.upper() != devise_operation.upper():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Devises différentes : la conversion explicite et datée "
                "n'est pas prise en charge."
            ),
        )


def exiger_ordre_remis(tdb: Session, ordre_id: Any) -> Ordre:
    """Un ordre doit être REMIS avant de pouvoir être facturé."""
    from server.models.tenant_base import EtatOrdre
    ordre = tdb.get(Ordre, ordre_id)
    if not ordre:
        raise HTTPException(status_code=404, detail="Ordre introuvable.")
    if ordre.etat != EtatOrdre.REMIS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Un lavage réalisé n'est pas une recette encaissée : "
                "l'ordre doit être REMIS pour être facturé."
            ),
        )
    return ordre


def exiger_transition(facture: Facture, nouvel_etat: EtatFacture) -> None:
    """Vérifie que la transition de statut est autorisée."""
    if nouvel_etat not in TRANSITIONS_FACTURE[facture.statut]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Transition {facture.statut.value} -> {nouvel_etat.value} "
                "non autorisée."
            ),
        )


def exiger_facture_brouillon(facture: Facture) -> None:
    """Une facture validée n'est jamais modifiée silencieusement."""
    if facture.statut != EtatFacture.BROUILLON:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Une facture validée n'est jamais modifiée : "
                "utilisez un avoir."
            ),
        )


def calculer_totaux(lignes: list[dict]) -> tuple[float, float, float]:
    """Retourne (sous_total, montant_taxe, total) arrondis à 2 décimales."""
    sous_total = 0.0
    montant_taxe = 0.0
    for ligne in lignes:
        base = float(ligne["prix_unitaire"]) * int(ligne["quantite"])
        sous_total += base
        montant_taxe += base * float(ligne["taux_taxe"]) / 100
    total = sous_total + montant_taxe
    return (
        round(sous_total, 2),
        round(montant_taxe, 2),
        round(total, 2),
    )


def recalculer_solde(facture: Facture) -> None:
    """Recalcule le solde et le statut après paiement/avoir."""
    paye = a_float(facture.montant_paye)
    total = a_float(facture.total)
    avoirs = a_float(facture.montant_avoirs)
    # Le solde est toujours positif : il représente soit le montant dû
    # par le client, soit (après un avoir sur facture payée) le montant
    # dû au client. Le sens est porté par ``solde_credit_client``.
    brut = round(total - paye - avoirs, 2)
    facture.solde = abs(brut)
    facture.solde_credit_client = brut < 0
    if facture.statut in (EtatFacture.ANNULEE, EtatFacture.REMBOURSEE):
        return
    if avoirs > 0 and paye >= total - avoirs:
        facture.statut = EtatFacture.REMBOURSEE
    elif paye >= total:
        facture.statut = EtatFacture.PAYEE
    elif paye > 0:
        facture.statut = EtatFacture.PARTIELLEMENT_PAYEE
    else:
        facture.statut = EtatFacture.VALIDEE


def exiger_montant_paiement(facture: Facture, montant: float) -> None:
    """Un paiement ne peut pas dépasser le solde dû (acomptes inclus)."""
    if montant > a_float(facture.solde):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le paiement dépasse le solde dû.",
        )


def exiger_remboursement(
    paiement: Paiement, montant: float, deja_rembourse: float = 0.0,
) -> None:
    """Un remboursement ne peut pas dépasser le paiement non remboursé."""
    if montant > float(paiement.montant) - deja_rembourse:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le remboursement dépasse le montant du paiement.",
        )


def journaliser(
    tdb: Session,
    *,
    employe_id: Any,
    action: str,
    objet: str,
    valeur_avant: str | None = None,
    valeur_apres: str | None = None,
    motif: str | None = None,
    resultat: str = "SUCCES",
    correlation_id: str | None = None,
) -> None:
    """Ajoute une entrée au journal d'audit (CDC V3 §13)."""
    tdb.add(JournalAudit(
        employe_id=employe_id,
        action=action,
        objet=objet,
        valeur_avant=valeur_avant,
        valeur_apres=valeur_apres,
        motif=motif,
        resultat=resultat,
        correlation_id=correlation_id,
    ))


def charger_facture(tdb: Session, facture: Facture) -> Any:
    """Construit la réponse avec lignes chargées explicitement."""
    from server.models.finance import LigneFacture
    from server.schemas.facturation import (
        FactureResponse,
        LigneFactureResponse,
    )
    lignes = tdb.query(LigneFacture).filter(
        LigneFacture.facture_id == facture.id
    ).all()
    data = FactureResponse.model_validate(facture)
    data.lignes = [LigneFactureResponse.model_validate(lg) for lg in lignes]
    return data


def solde_theorique_session(tdb: Session, session: SessionCaisse) -> float:
    """Calcule le solde théorique d'une session de caisse."""
    from sqlalchemy import func
    Mouvement = MouvementCaisse
    depenses = tdb.query(func.coalesce(func.sum(Mouvement.montant), 0)).filter(
        Mouvement.session_id == session.id,
        Mouvement.nature.in_(
            ["DEPENSE", "REMBOURSEMENT"]
        ),
    ).scalar()
    encaissements = tdb.query(func.coalesce(func.sum(Mouvement.montant), 0)).filter(
        Mouvement.session_id == session.id,
        Mouvement.nature == "ENCAISSEMENT",
    ).scalar()
    resultat = (
        float(session.fonds_initial) + float(encaissements) - float(depenses)
    )
    return round(resultat, 2)
