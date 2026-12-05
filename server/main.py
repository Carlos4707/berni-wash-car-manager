"""
Point d'entrée de l'API Berni-Wash Manager.

Lancement :
    uvicorn server.main:app --reload

Depuis la racine du projet :
    python -m uvicorn server.main:app --reload
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from server.api.caisse import router as caisse_router
from server.api.catalogue import router as catalogue_router
from server.api.clients import router as clients_router
from server.api.commissions import router as commissions_router
from server.api.employes import router as employes_router
from server.api.facturation import router as facturation_router
from server.api.i18n import router as i18n_router
from server.api.mises_a_jour import router as mises_a_jour_router
from server.api.ordres import router as ordres_router
from server.api.paiements import router as paiements_router
from server.api.partage import router as partage_router
from server.api.saas import router as saas_router
from server.api.supervision import router as supervision_router
from server.api.support import router as support_router
from server.api.sync import router as sync_router
from server.config import settings
from server.core.database import central_engine
from server.models.base import Base
from server.models.localisation import (  # noqa: F401 — tables lot 8 tenant
    DeviseEntreprise,
    PreferenceLangue,
)
from server.models.mise_a_jour import (  # noqa: F401 — tables lot 8 registre
    ApprobationMiseAJour,
    VersionLogiciel,
)
from server.models.paiement_abonnement import (  # noqa: F401 — tables lot 7
    EvenementWebhook,
    PaiementAbonnement,
    ReconciliationAbonnement,
)
from server.models.partage_commission import (  # noqa: F401 — tables lot 7 tenant
    PartCommission,
    ReglePartageCommission,
)
from server.models.registre import (  # noqa: F401 — import pour create_all
    Abonnement,
    CleEntreprise,
    Entreprise,
    Extension,
    JournalActivation,
    Machine,
    Tenant,
)
from server.models.support import (  # noqa: F401 — tables lot 10 registre
    JournalActionSupport,
    TicketSupport,
)

# ── Logging ───────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG if settings.is_development else logging.INFO,
    format="%(asctime)s │ %(levelname)-8s │ %(name)s │ %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Cycle de vie de l'application FastAPI.

    Au démarrage : crée les tables du registre central si elles
    n'existent pas (utile en développement).
    À l'arrêt : libère les connexions.
    """
    logger.info(
        "Démarrage de %s (env=%s)", settings.app_name, settings.app_env,
    )
    # Créer les tables du registre central
    Base.metadata.create_all(bind=central_engine)
    logger.info("Tables du registre central vérifiées/créées.")

    yield

    # Nettoyage
    from server.core.tenant_db import dispose_all_tenant_engines
    dispose_all_tenant_engines()
    central_engine.dispose()
    logger.info("Connexions libérées. Arrêt terminé.")


# ── Application FastAPI ───────────────────────────────────────────

app = FastAPI(
    title=settings.app_name,
    description=(
        "API métier pour la gestion des entreprises de lavage automobile. "
        "Éditeur : BERNIWEGI TECHNOLOGY."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# ── Routers ───────────────────────────────────────────────────────
app.include_router(saas_router)
app.include_router(employes_router)
app.include_router(catalogue_router)
app.include_router(clients_router)
app.include_router(ordres_router)
app.include_router(facturation_router)
app.include_router(caisse_router)
app.include_router(commissions_router)
app.include_router(paiements_router)
app.include_router(partage_router)
app.include_router(i18n_router)
app.include_router(mises_a_jour_router)
app.include_router(sync_router)
app.include_router(support_router)
app.include_router(supervision_router)


# ── Endpoint de santé ─────────────────────────────────────────────

@app.get("/health", tags=["Système"])
def health_check():
    """Vérification que l'API est opérationnelle."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
    }
