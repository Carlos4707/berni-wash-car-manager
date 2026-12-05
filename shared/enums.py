"""
Enums et constantes partagées entre client et serveur.

Ces valeurs sont utilisées dans les modèles, les schémas Pydantic
et l'interface client. Les centraliser ici évite les divergences.
"""

import enum

# ── Statuts ───────────────────────────────────────────────────────

class StatutEntreprise(str, enum.Enum):
    """Statut du compte entreprise chez BERNIWEGI TECHNOLOGY."""
    ACTIVE = "active"
    SUSPENDUE = "suspendue"
    SUPPRIMEE = "supprimee"


class StatutCle(str, enum.Enum):
    """Statut d'une clé entreprise."""
    ACTIVE = "active"
    REVOQUEE = "revoquee"


class EtatProvisionnement(str, enum.Enum):
    """État du provisionnement de la base tenant."""
    EN_ATTENTE = "en_attente"
    EN_COURS = "en_cours"
    PRET = "pret"
    ECHEC = "echec"


class StatutMachine(str, enum.Enum):
    """Statut d'une machine/installation."""
    ACTIVE = "active"
    REVOQUEE = "revoquee"
    REMPLACEE = "remplacee"


class TypeForfait(str, enum.Enum):
    """Types de forfaits disponibles."""
    BASIC = "basic"
    STANDARD = "standard"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class StatutAbonnement(str, enum.Enum):
    """Statut d'un abonnement ou d'une extension."""
    ACTIF = "actif"
    GRACE = "grace"          # Période de grâce (5 jours après échéance)
    SUSPENDU = "suspendu"    # Suspendu après grâce
    EXPIRE = "expire"
    ANNULE = "annule"


class ActionJournalActivation(str, enum.Enum):
    """Actions journalisées pour les machines."""
    ACTIVATION = "activation"
    VERIFICATION = "verification"
    REVOCATION = "revocation"
    REMPLACEMENT = "remplacement"
    TRANSFERT = "transfert"


class ResultatAction(str, enum.Enum):
    """Résultat d'une action journalisée."""
    SUCCES = "succes"
    ECHEC = "echec"
    REFUSE = "refuse"


# ── Rôles métier autorisés (Lot 2) ───────────────────────────────

ROLES_AUTORISES: frozenset[str] = frozenset({
    "Administrateur",
    "Gérant",
    "Caissier",
    "Comptable",
    "Laveur",
    "Responsable qualité",
    "Superviseur",
})


# ── Quotas par forfait (CDC V3 §5.1) ─────────────────────────────

QUOTAS_FORFAIT: dict[TypeForfait, int | None] = {
    TypeForfait.BASIC: 1,
    TypeForfait.STANDARD: 3,
    TypeForfait.PRO: 5,
    TypeForfait.ENTERPRISE: None,  # Selon contrat
}


# ── Produits BERNIWEGI TECHNOLOGY ─────────────────────────────────

class Produit(str, enum.Enum):
    """Produits logiciels édités par BERNIWEGI TECHNOLOGY."""
    BERNI_WASH = "berni-wash"


# ── Synchronisation (Lot 9) ────────────────────────────────────────

class EtatOperationSync(str, enum.Enum):
    """Résultat du traitement d'une opération poussée par un poste."""

    RECU = "RECU"
    APPLIQUE = "APPLIQUE"
    DOUBLON = "DOUBLON"
    CONFLIT = "CONFLIT"
    REJETE = "REJETE"
    EN_ATTENTE = "EN_ATTENTE"


class StatutDevice(str, enum.Enum):
    """État de synchronisation affiché pour un poste."""

    EN_LIGNE = "EN_LIGNE"
    HORS_LIGNE = "HORS_LIGNE"
    CONFLIT = "CONFLIT"
    REVOQUE = "REVOQUE"


# Décision D2.2 (éditeur, 2026-12-04) : durée maximale hors ligne.
DUREE_HORS_LIGNE_HEURES = 120


# ── Assistance et supervision (Lot 10) ─────────────────────────────

class CanalSupport(str, enum.Enum):
    """Canaux d'entrée des demandes d'assistance (CDC V3 §12)."""

    ESPACE_CLIENT = "ESPACE_CLIENT"
    EMAIL = "EMAIL"
    TELEPHONE = "TELEPHONE"


class EtatTicket(str, enum.Enum):
    """Cycle de vie d'un ticket d'assistance (CDC V3 §12)."""

    NOUVELLE = "NOUVELLE"
    EN_COURS = "EN_COURS"
    EN_ATTENTE_CLIENT = "EN_ATTENTE_CLIENT"
    ESCALADEE = "ESCALADEE"
    RESOLUE = "RESOLUE"
    FERMEE = "FERMEE"


class RoleSupport(str, enum.Enum):
    """Rôle fonctionnel d'un intervenant support (D3.3)."""

    ADMINISTRATEUR_PRINCIPAL = "ADMINISTRATEUR_PRINCIPAL"
    AGENT_SUPPORT = "AGENT_SUPPORT"
    TECHNICIEN = "TECHNICIEN"


# Transitions autorisées : aucune fusion silencieuse, aucun saut d'état.
TRANSITIONS_TICKET: dict[EtatTicket, frozenset[EtatTicket]] = {
    EtatTicket.NOUVELLE: frozenset({EtatTicket.EN_COURS, EtatTicket.ESCALADEE}),
    EtatTicket.EN_COURS: frozenset({
        EtatTicket.EN_ATTENTE_CLIENT,
        EtatTicket.RESOLUE,
        EtatTicket.ESCALADEE,
    }),
    EtatTicket.EN_ATTENTE_CLIENT: frozenset({EtatTicket.EN_COURS}),
    EtatTicket.ESCALADEE: frozenset({EtatTicket.EN_COURS, EtatTicket.RESOLUE}),
    EtatTicket.RESOLUE: frozenset({EtatTicket.FERMEE, EtatTicket.EN_COURS}),
    EtatTicket.FERMEE: frozenset(),
}
