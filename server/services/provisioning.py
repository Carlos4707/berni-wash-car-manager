"""
Service de provisioning — Création des bases tenant.

Responsable de :
1. Générer un nom de base technique aléatoire (CDC V3 §2.2 point 3)
2. Créer la base PostgreSQL dédiée
3. Appliquer le schéma initial (migrations)
4. Mettre à jour l'état de provisionnement dans le registre

Le provisioning est idempotent et récupérable en cas d'échec
(CDC V3 §3.1).
"""

import logging
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from server.config import settings
from server.core.database import central_engine
from server.models.registre import (
    Abonnement,
    CleEntreprise,
    Entreprise,
    Tenant,
)
from shared.enums import (
    QUOTAS_FORFAIT,
    EtatProvisionnement,
    Produit,
    StatutAbonnement,
    StatutCle,
    StatutEntreprise,
    TypeForfait,
)

logger = logging.getLogger(__name__)


def _generer_nom_base() -> str:
    """Génère un nom de base technique aléatoire (jamais le nom commercial)."""
    suffix = secrets.token_hex(8)  # 16 caractères hex
    return f"{settings.tenant_db_prefix}{suffix}"


def _generer_cle_entreprise() -> str:
    """Génère une clé entreprise unique et robuste."""
    return secrets.token_urlsafe(32)


def creer_base_tenant(nom_base: str) -> None:
    """
    Crée une base PostgreSQL vide pour le tenant.

    Utilise une connexion avec AUTOCOMMIT car CREATE DATABASE
    ne peut pas s'exécuter dans une transaction.
    """
    logger.info("Création de la base tenant : %s", nom_base)
    with central_engine.connect().execution_options(
        isolation_level="AUTOCOMMIT",
    ) as conn:
        # Vérifier si la base existe déjà (idempotence)
        result = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": nom_base},
        )
        if result.scalar():
            logger.info("La base %s existe déjà (idempotent).", nom_base)
            return
        # Création (nom sanitisé via identifiant SQL)
        conn.execute(text(f'CREATE DATABASE "{nom_base}"'))
        logger.info("Base %s créée avec succès.", nom_base)


def appliquer_schema_tenant(nom_base: str) -> None:
    """
    Applique le schéma initial sur la base tenant.

    Pour le Lot 1, on crée une table minimale de test.
    Les tables métier complètes (employés, clients, etc.)
    seront ajoutées aux Lots 2-6.
    """
    from server.core.tenant_db import get_tenant_engine

    logger.info("Application du schéma initial sur %s", nom_base)
    engine = get_tenant_engine(nom_base)

    # Import des modèles tenant pour create_all (y compris Lots 3, 4, 5 et 6)
    import server.models.commission
    import server.models.finance
    import server.models.synchronisation
    import server.models.tenant_base  # noqa: F401 — enregistre toutes les tables
    from server.models.tenant_base import TenantBase

    TenantBase.metadata.create_all(bind=engine)

    # Lot 5 : les rôles Caissier/Comptable et leurs permissions sont
    # seedés une fois au provisioning, jamais pendant les requêtes.
    from server.services.permissions_finance import assurer_permissions_finance
    from server.services.permissions_lot6 import assurer_permissions_lot6
    from server.services.permissions_lot8 import assurer_permissions_lot8
    from server.services.permissions_lot10 import assurer_permissions_lot10
    with Session(engine) as tdb:
        assurer_permissions_finance(tdb)
        assurer_permissions_lot6(tdb)
        assurer_permissions_lot8(tdb)
        assurer_permissions_lot10(tdb)

    logger.info("Schéma initial appliqué sur %s.", nom_base)


def provisionner_entreprise(
    db: Session,
    *,
    nom_commercial: str,
    raison_sociale: str | None,
    email_proprietaire: str,
    telephone_proprietaire: str,
    forfait: TypeForfait = TypeForfait.BASIC,
    produit: Produit = Produit.BERNI_WASH,
) -> dict:
    """
    Parcours complet de provisionnement (CDC V3 §3.1) :

    1. Créer l'entité entreprise
    2. Générer la clé entreprise
    3. Créer l'enregistrement tenant
    4. Créer la base PostgreSQL dédiée
    5. Appliquer le schéma initial
    6. Créer l'abonnement initial
    7. Associer entreprise ↔ tenant ↔ base ↔ produit
    8. Journaliser le résultat

    Idempotent : si l'entreprise existe déjà (par email), retourne
    les informations existantes sans doublon.
    """
    # ── 0. Vérifier l'unicité (idempotence) ───────────────────
    existante = db.query(Entreprise).filter(
        Entreprise.email_proprietaire == email_proprietaire,
    ).first()
    if existante:
        tenant = db.query(Tenant).filter(
            Tenant.entreprise_id == existante.id,
            Tenant.produit == produit,
        ).first()
        cle = db.query(CleEntreprise).filter(
            CleEntreprise.entreprise_id == existante.id,
            CleEntreprise.produit == produit,
            CleEntreprise.statut == StatutCle.ACTIVE,
        ).first()

        # Récupération : un provisioning en échec doit pouvoir être relancé
        # (CDC V3 §3.1). On reprend exactement aux étapes manquantes.
        if tenant and tenant.etat_provisionnement == EtatProvisionnement.ECHEC:
            logger.info(
                "Reprise du provisioning pour %s (état ECHEC).", email_proprietaire,
            )
            nom_base = tenant.nom_base
            try:
                creer_base_tenant(nom_base)
                appliquer_schema_tenant(nom_base)
                abonnement = db.query(Abonnement).filter(
                    Abonnement.entreprise_id == existante.id,
                    Abonnement.produit == produit,
                ).first()
                if not abonnement:
                    machines = QUOTAS_FORFAIT.get(forfait) or 0
                    maintenant = datetime.now(UTC)
                    db.add(Abonnement(
                        entreprise_id=existante.id,
                        produit=produit,
                        forfait=forfait,
                        machines_autorisees=machines,
                        date_debut=maintenant,
                        date_echeance=maintenant + timedelta(days=30),
                        statut=StatutAbonnement.ACTIF,
                        renouvellement_auto=False,
                    ))
                tenant.etat_provisionnement = EtatProvisionnement.PRET
                db.commit()
            except Exception:
                logger.exception("Échec reprise provisioning %s", nom_base)
                tenant.etat_provisionnement = EtatProvisionnement.ECHEC
                db.commit()
                return {
                    "succes": False,
                    "message": "Reprise du provisioning impossible.",
                    "entreprise_id": existante.id,
                    "cle_entreprise": cle.cle if cle else None,
                    "tenant_id": tenant.id,
                    "etat_provisionnement": EtatProvisionnement.ECHEC,
                    "forfait": forfait,
                    "machines_autorisees": QUOTAS_FORFAIT.get(forfait, 0),
                }
        else:
            logger.info(
                "Entreprise %s existe déjà (idempotent).", email_proprietaire,
            )

        return {
            "succes": True,
            "message": "Entreprise déjà provisionnée.",
            "entreprise_id": existante.id,
            "cle_entreprise": cle.cle if cle else None,
            "tenant_id": tenant.id if tenant else None,
            "etat_provisionnement": (
                tenant.etat_provisionnement if tenant else None
            ),
            "forfait": forfait,
            "machines_autorisees": QUOTAS_FORFAIT.get(forfait, 0),
        }

    # ── 1. Créer l'entreprise ─────────────────────────────────
    entreprise = Entreprise(
        nom_commercial=nom_commercial,
        raison_sociale=raison_sociale,
        email_proprietaire=email_proprietaire,
        telephone_proprietaire=telephone_proprietaire,
        statut=StatutEntreprise.ACTIVE,
    )
    db.add(entreprise)
    db.flush()  # Obtenir l'id sans commit

    # ── 2. Générer la clé ─────────────────────────────────────
    cle = CleEntreprise(
        entreprise_id=entreprise.id,
        cle=_generer_cle_entreprise(),
        produit=produit,
        statut=StatutCle.ACTIVE,
    )
    db.add(cle)

    # ── 3. Créer le tenant (registre) ─────────────────────────
    nom_base = _generer_nom_base()
    tenant = Tenant(
        entreprise_id=entreprise.id,
        produit=produit,
        nom_base=nom_base,
        etat_provisionnement=EtatProvisionnement.EN_COURS,
        version_schema="1.0.0",
    )
    db.add(tenant)
    db.flush()

    # ── 4. Créer la base PostgreSQL ───────────────────────────
    try:
        creer_base_tenant(nom_base)
    except Exception as exc:  # noqa: BLE001 — provisioning doit capturer toute erreur DDL
        logger.error("Échec création base %s : %s", nom_base, exc)
        tenant.etat_provisionnement = EtatProvisionnement.ECHEC
        db.commit()
        return {
            "succes": False,
            "message": f"Échec de la création de la base : {exc}",
            "entreprise_id": entreprise.id,
            "cle_entreprise": cle.cle,
            "tenant_id": tenant.id,
            "etat_provisionnement": EtatProvisionnement.ECHEC,
            "forfait": forfait,
            "machines_autorisees": QUOTAS_FORFAIT.get(forfait, 0),
        }

    # ── 5. Appliquer le schéma initial ────────────────────────
    try:
        appliquer_schema_tenant(nom_base)
    except Exception as exc:  # noqa: BLE001 — provisioning doit capturer toute erreur DDL
        logger.error("Échec schéma sur %s : %s", nom_base, exc)
        tenant.etat_provisionnement = EtatProvisionnement.ECHEC
        db.commit()
        return {
            "succes": False,
            "message": f"Échec de l'application du schéma : {exc}",
            "entreprise_id": entreprise.id,
            "cle_entreprise": cle.cle,
            "tenant_id": tenant.id,
            "etat_provisionnement": EtatProvisionnement.ECHEC,
            "forfait": forfait,
            "machines_autorisees": QUOTAS_FORFAIT.get(forfait, 0),
        }

    # ── 6. Créer l'abonnement initial ─────────────────────────
    machines_autorisees = QUOTAS_FORFAIT.get(forfait) or 0
    maintenant = datetime.now(UTC)
    abonnement = Abonnement(
        entreprise_id=entreprise.id,
        produit=produit,
        forfait=forfait,
        machines_autorisees=machines_autorisees,
        date_debut=maintenant,
        date_echeance=maintenant + timedelta(days=30),  # 1 mois initial
        statut=StatutAbonnement.ACTIF,
        renouvellement_auto=False,  # Manuel par défaut (CDC V3 §5.4)
    )
    db.add(abonnement)

    # ── 7. Finaliser ──────────────────────────────────────────
    tenant.etat_provisionnement = EtatProvisionnement.PRET
    db.commit()

    logger.info(
        "Entreprise %s provisionnée avec succès — base %s prête.",
        nom_commercial, nom_base,
    )

    return {
        "succes": True,
        "message": "Entreprise créée et base provisionnée avec succès.",
        "entreprise_id": entreprise.id,
        "cle_entreprise": cle.cle,
        "tenant_id": tenant.id,
        "etat_provisionnement": EtatProvisionnement.PRET,
        "forfait": forfait,
        "machines_autorisees": machines_autorisees,
    }
