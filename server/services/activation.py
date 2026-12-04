"""
Service d'activation et de vérification des machines.

Gère l'enrôlement des postes (activation) et la vérification
périodique de leur droit d'accès (CDC V3 §3.2, §3.3).

Règles clés :
- La clé seule ne donne pas accès aux données métier (§2.3)
- Le serveur vérifie toujours produit, abonnement, quota et statut (§2.2)
- Un UUID matériel seul n'est pas une protection inviolable (§3.3)
- Les secrets ne doivent pas apparaître dans les journaux (§2.3)
"""

import logging
from datetime import UTC, datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from server.models.registre import (
    Abonnement,
    CleEntreprise,
    Entreprise,
    Extension,
    JournalActivation,
    Machine,
    Tenant,
)
from shared.enums import (
    ActionJournalActivation,
    EtatProvisionnement,
    Produit,
    ResultatAction,
    StatutAbonnement,
    StatutCle,
    StatutEntreprise,
    StatutMachine,
)

logger = logging.getLogger(__name__)


def _calculer_capacite_totale(
    db: Session,
    entreprise_id,
    produit: Produit,
) -> int:
    """
    Calcule la capacité totale en machines pour une entreprise.

    Capacité = machines du forfait principal actif
              + somme des machines des extensions actives/en grâce.

    CDC V3 §5.2 : Standard 3 + ext 2 + ext 2 = 7 machines.
    """
    # Forfait principal actif
    abonnement = db.query(Abonnement).filter(
        Abonnement.entreprise_id == entreprise_id,
        Abonnement.produit == produit,
        Abonnement.statut.in_([StatutAbonnement.ACTIF, StatutAbonnement.GRACE]),
    ).first()

    capacite = abonnement.machines_autorisees if abonnement else 0

    # Extensions actives
    extensions = db.query(Extension).filter(
        Extension.entreprise_id == entreprise_id,
        Extension.produit == produit,
        Extension.statut.in_([StatutAbonnement.ACTIF, StatutAbonnement.GRACE]),
    ).all()

    for ext in extensions:
        capacite += ext.machines_supplementaires

    return capacite


def _compter_machines_actives(
    db: Session,
    entreprise_id,
    produit: Produit | None = None,
) -> int:
    """
    Compte les machines actives de l'entreprise POUR UN PRODUIT donné.

    Le quota d'un produit ne doit pas être consommé par les machines
    d'un autre produit (CDC V3 §5.1).
    """
    query = db.query(func.count(Machine.id)).filter(
        Machine.entreprise_id == entreprise_id,
        Machine.statut == StatutMachine.ACTIVE,
    )
    if produit is not None:
        query = query.join(Tenant, Machine.tenant_id == Tenant.id).filter(
            Tenant.produit == produit,
        )
    return query.scalar() or 0


def _journaliser(
    db: Session,
    *,
    machine_id=None,
    entreprise_id,
    action: ActionJournalActivation,
    resultat: ResultatAction,
    details: str | None = None,
    identifiant_installation: str | None = None,
    empreinte_materielle: str | None = None,
) -> None:
    """Enregistre une entrée dans le journal d'activation."""
    # Ne jamais stocker l'empreinte matérielle en clair (CDC V3 §2.3)
    if empreinte_materielle is not None:
        import hashlib
        empreinte_materielle = hashlib.sha256(
            empreinte_materielle.encode("utf-8")
        ).hexdigest()
    entree = JournalActivation(
        machine_id=machine_id,
        entreprise_id=entreprise_id,
        action=action,
        resultat=resultat,
        details=details,
        identifiant_installation=identifiant_installation,
        empreinte_materielle=empreinte_materielle,
    )
    db.add(entree)


def activer_machine(
    db: Session,
    *,
    cle_entreprise: str,
    produit: Produit,
    identifiant_installation: str,
    empreinte_materielle: str,
    nom_poste: str | None = None,
) -> dict:
    """
    Active une machine pour une entreprise (POST /api/saas/activate).

    Parcours (CDC V3 §2.2 points 5-6) :
    1. Valider la clé et son statut
    2. Vérifier le produit et l'abonnement
    3. Vérifier le quota de machines
    4. Vérifier que le tenant est provisionné
    5. Enregistrer la machine
    6. Journaliser l'activation
    """
    # ── 1. Valider la clé ─────────────────────────────────────
    cle = db.query(CleEntreprise).filter(
        CleEntreprise.cle == cle_entreprise,
        CleEntreprise.produit == produit,
    ).first()

    if not cle:
        logger.warning("Tentative d'activation avec clé inconnue.")
        return {
            "succes": False,
            "message": "Clé entreprise invalide ou produit incorrect.",
        }

    if cle.statut != StatutCle.ACTIVE:
        _journaliser(
            db,
            entreprise_id=cle.entreprise_id,
            action=ActionJournalActivation.ACTIVATION,
            resultat=ResultatAction.REFUSE,
            details="Clé révoquée.",
            identifiant_installation=identifiant_installation,
            empreinte_materielle=empreinte_materielle,
        )
        db.commit()
        return {
            "succes": False,
            "message": "Clé entreprise révoquée.",
        }

    # ── 2. Vérifier l'entreprise et l'abonnement ─────────────
    entreprise = db.get(Entreprise, cle.entreprise_id)
    if not entreprise or entreprise.statut != StatutEntreprise.ACTIVE:
        _journaliser(
            db,
            entreprise_id=cle.entreprise_id,
            action=ActionJournalActivation.ACTIVATION,
            resultat=ResultatAction.REFUSE,
            details="Entreprise inactive ou suspendue.",
            identifiant_installation=identifiant_installation,
            empreinte_materielle=empreinte_materielle,
        )
        db.commit()
        return {
            "succes": False,
            "message": "Compte entreprise inactif.",
        }

    # Vérifier qu'un abonnement actif ou en grâce existe
    abonnement = db.query(Abonnement).filter(
        Abonnement.entreprise_id == entreprise.id,
        Abonnement.produit == produit,
        Abonnement.statut.in_([StatutAbonnement.ACTIF, StatutAbonnement.GRACE]),
    ).first()

    if not abonnement:
        _journaliser(
            db,
            entreprise_id=entreprise.id,
            action=ActionJournalActivation.ACTIVATION,
            resultat=ResultatAction.REFUSE,
            details="Aucun abonnement actif.",
            identifiant_installation=identifiant_installation,
            empreinte_materielle=empreinte_materielle,
        )
        db.commit()
        return {
            "succes": False,
            "message": "Aucun abonnement actif pour ce produit.",
        }

    # Pendant la grâce : pas de nouvelle activation (CDC V3 §5.5)
    if abonnement.statut == StatutAbonnement.GRACE:
        # Vérifier si cette machine est déjà activée (réactivation permise)
        machine_existante = db.query(Machine).filter(
            Machine.entreprise_id == entreprise.id,
            Machine.identifiant_installation == identifiant_installation,
            Machine.statut == StatutMachine.ACTIVE,
        ).first()
        if not machine_existante:
            _journaliser(
                db,
                entreprise_id=entreprise.id,
                action=ActionJournalActivation.ACTIVATION,
                resultat=ResultatAction.REFUSE,
                details="Période de grâce : nouvelles activations interdites.",
                identifiant_installation=identifiant_installation,
                empreinte_materielle=empreinte_materielle,
            )
            db.commit()
            return {
                "succes": False,
                "message": "Période de grâce : les nouvelles activations "
                           "ne sont pas autorisées. Renouvelez l'abonnement.",
            }

    # ── 3. Vérifier le quota ──────────────────────────────────
    capacite = _calculer_capacite_totale(db, entreprise.id, produit)
    machines_actives = _compter_machines_actives(db, entreprise.id, produit)

    # Vérifier si la machine est déjà enregistrée (réactivation idempotente)
    machine_existante = db.query(Machine).filter(
        Machine.entreprise_id == entreprise.id,
        Machine.identifiant_installation == identifiant_installation,
    ).first()

    if machine_existante and machine_existante.statut == StatutMachine.ACTIVE:
        # Machine déjà active — vérifier l'empreinte
        if machine_existante.empreinte_materielle != empreinte_materielle:
            _journaliser(
                db,
                machine_id=machine_existante.id,
                entreprise_id=entreprise.id,
                action=ActionJournalActivation.ACTIVATION,
                resultat=ResultatAction.REFUSE,
                details="Empreinte matérielle différente pour installation existante.",
                identifiant_installation=identifiant_installation,
                empreinte_materielle=empreinte_materielle,
            )
            db.commit()
            return {
                "succes": False,
                "message": "Cette installation est déjà activée sur un "
                           "autre matériel. Contactez le support.",
            }

        # Même machine, même empreinte — réponse idempotente
        tenant = db.get(Tenant, machine_existante.tenant_id)
        _journaliser(
            db,
            machine_id=machine_existante.id,
            entreprise_id=entreprise.id,
            action=ActionJournalActivation.ACTIVATION,
            resultat=ResultatAction.SUCCES,
            details="Réactivation idempotente.",
            identifiant_installation=identifiant_installation,
            empreinte_materielle=empreinte_materielle,
        )
        db.commit()
        return {
            "succes": True,
            "message": "Machine déjà activée.",
            "machine_id": machine_existante.id,
            "tenant_id": tenant.id if tenant else None,
            "entreprise_nom": entreprise.nom_commercial,
            "forfait": abonnement.forfait,
            "machines_autorisees": capacite,
            "machines_actives": machines_actives,
        }

    # Nouvelle machine — vérifier la capacité
    if capacite > 0 and machines_actives >= capacite:
        _journaliser(
            db,
            entreprise_id=entreprise.id,
            action=ActionJournalActivation.ACTIVATION,
            resultat=ResultatAction.REFUSE,
            details=f"Quota atteint : {machines_actives}/{capacite}.",
            identifiant_installation=identifiant_installation,
            empreinte_materielle=empreinte_materielle,
        )
        db.commit()
        return {
            "succes": False,
            "message": f"Quota de machines atteint ({machines_actives}/{capacite}). "
                       f"Révoquez un poste ou ajoutez une extension.",
        }

    # ── 4. Vérifier le tenant ─────────────────────────────────
    tenant = db.query(Tenant).filter(
        Tenant.entreprise_id == entreprise.id,
        Tenant.produit == produit,
        Tenant.etat_provisionnement == EtatProvisionnement.PRET,
    ).first()

    if not tenant:
        _journaliser(
            db,
            entreprise_id=entreprise.id,
            action=ActionJournalActivation.ACTIVATION,
            resultat=ResultatAction.ECHEC,
            details="Tenant non provisionné.",
            identifiant_installation=identifiant_installation,
            empreinte_materielle=empreinte_materielle,
        )
        db.commit()
        return {
            "succes": False,
            "message": "Environnement non prêt. Contactez le support.",
        }

    # ── 5. Enregistrer la machine ─────────────────────────────
    nouvelle_machine = Machine(
        entreprise_id=entreprise.id,
        tenant_id=tenant.id,
        identifiant_installation=identifiant_installation,
        empreinte_materielle=empreinte_materielle,
        nom_poste=nom_poste,
        statut=StatutMachine.ACTIVE,
    )
    db.add(nouvelle_machine)
    db.flush()

    # ── 6. Journaliser ───────────────────────────────────────
    _journaliser(
        db,
        machine_id=nouvelle_machine.id,
        entreprise_id=entreprise.id,
        action=ActionJournalActivation.ACTIVATION,
        resultat=ResultatAction.SUCCES,
        details="Activation réussie.",
        identifiant_installation=identifiant_installation,
        empreinte_materielle=empreinte_materielle,
    )
    db.commit()

    logger.info(
        "Machine activée pour %s — %d/%d",
        entreprise.nom_commercial,
        machines_actives + 1,
        capacite,
    )

    return {
        "succes": True,
        "message": "Machine activée avec succès.",
        "machine_id": nouvelle_machine.id,
        "tenant_id": tenant.id,
        "entreprise_nom": entreprise.nom_commercial,
        "forfait": abonnement.forfait,
        "machines_autorisees": capacite,
        "machines_actives": machines_actives + 1,
    }


def verifier_machine(
    db: Session,
    *,
    cle_entreprise: str,
    produit: Produit,
    identifiant_installation: str,
    empreinte_materielle: str,
) -> dict:
    """
    Vérifie qu'une machine est toujours autorisée (POST /api/saas/verify).

    Contrôle : clé, entreprise, abonnement, machine et empreinte.
    Met à jour la date de dernière vérification.
    """
    # ── Valider la clé ────────────────────────────────────────
    cle = db.query(CleEntreprise).filter(
        CleEntreprise.cle == cle_entreprise,
        CleEntreprise.produit == produit,
    ).first()

    if not cle or cle.statut != StatutCle.ACTIVE:
        return {
            "valide": False,
            "message": "Clé entreprise invalide ou révoquée.",
        }

    # ── Vérifier l'entreprise ─────────────────────────────────
    entreprise = db.get(Entreprise, cle.entreprise_id)
    if not entreprise or entreprise.statut != StatutEntreprise.ACTIVE:
        return {
            "valide": False,
            "message": "Compte entreprise inactif.",
        }

    # ── Vérifier l'abonnement ─────────────────────────────────
    abonnement = db.query(Abonnement).filter(
        Abonnement.entreprise_id == entreprise.id,
        Abonnement.produit == produit,
        Abonnement.statut.in_([
            StatutAbonnement.ACTIF,
            StatutAbonnement.GRACE,
        ]),
    ).first()

    if not abonnement:
        return {
            "valide": False,
            "message": "Aucun abonnement actif.",
            "statut_abonnement": StatutAbonnement.EXPIRE,
        }

    # Calculer les jours restants
    maintenant = datetime.now(UTC)
    delta = abonnement.date_echeance - maintenant
    jours_restants = max(0, delta.days)

    # ── Vérifier la machine ───────────────────────────────────
    machine = db.query(Machine).filter(
        Machine.entreprise_id == entreprise.id,
        Machine.identifiant_installation == identifiant_installation,
    ).first()

    if not machine:
        return {
            "valide": False,
            "message": "Machine non enregistrée.",
        }

    if machine.statut != StatutMachine.ACTIVE:
        return {
            "valide": False,
            "message": f"Machine {machine.statut.value}.",
            "statut_machine": machine.statut,
        }

    if machine.empreinte_materielle != empreinte_materielle:
        _journaliser(
            db,
            machine_id=machine.id,
            entreprise_id=entreprise.id,
            action=ActionJournalActivation.VERIFICATION,
            resultat=ResultatAction.REFUSE,
            details="Empreinte matérielle incohérente.",
            identifiant_installation=identifiant_installation,
            empreinte_materielle=empreinte_materielle,
        )
        db.commit()
        return {
            "valide": False,
            "message": "Empreinte matérielle incohérente. Contactez le support.",
        }

    # ── Vérifier le tenant ────────────────────────────────────
    tenant = db.get(Tenant, machine.tenant_id)

    # ── Mise à jour et journalisation ─────────────────────────
    machine.date_derniere_verification = maintenant
    _journaliser(
        db,
        machine_id=machine.id,
        entreprise_id=entreprise.id,
        action=ActionJournalActivation.VERIFICATION,
        resultat=ResultatAction.SUCCES,
        details=f"Vérification OK — {jours_restants}j restants.",
        identifiant_installation=identifiant_installation,
        empreinte_materielle=empreinte_materielle,
    )
    db.commit()

    # Avertissement de capacité (DECISION_LOT7 §2) : une extension expirée
    # peut laisser trop de machines actives. On avertit, sans jamais
    # révoquer un poste déjà activé ni bloquer sa vérification.
    capacite = _calculer_capacite_totale(db, entreprise.id, produit)
    actives = _compter_machines_actives(db, entreprise.id, produit)
    avertissement = None
    if capacite > 0 and actives > capacite:
        avertissement = (
            f"Capacité dépassée : {actives} machines actives pour {capacite} "
            "autorisées. Régularisez votre abonnement."
        )

    return {
        "valide": True,
        "message": "Machine vérifiée avec succès.",
        "avertissement": avertissement,
        "capacite_autorisee": capacite,
        "machines_actives": actives,
        "statut_machine": machine.statut,
        "statut_abonnement": abonnement.statut,
        "tenant_id": tenant.id if tenant else None,
        "jours_restants": jours_restants,
    }
