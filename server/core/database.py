"""
Gestion de la connexion à la base de données centrale (registre).

La base centrale contient le registre des entreprises, tenants,
clés, machines et abonnements. Elle ne contient PAS les données
métier des entreprises (celles-ci sont dans les bases tenant).
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from server.config import settings

# ── Engine central ────────────────────────────────────────────────
central_engine = create_engine(
    settings.central_database_url,
    echo=settings.debug,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

CentralSessionLocal = sessionmaker(
    bind=central_engine,
    autocommit=False,
    autoflush=False,
)


def get_central_db() -> Generator[Session, None, None]:
    """Fournit une session vers la base centrale (registre).

    Utilisée comme dépendance FastAPI :
        db: Session = Depends(get_central_db)
    """
    db = CentralSessionLocal()
    try:
        yield db
    finally:
        db.close()
