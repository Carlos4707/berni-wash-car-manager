"""
Gestion dynamique des bases de données tenant.

Chaque entreprise possède sa propre base PostgreSQL. Ce module gère
la création d'engines et de sessions à la demande, avec un cache
pour éviter de recréer un engine à chaque requête.

RÈGLE IMPÉRATIVE (CDC V3 §2.3) : les identifiants PostgreSQL
ne sont jamais exposés au client. Le client passe toujours par
l'API HTTPS.
"""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from server.config import settings

# Cache des engines tenant (clé = nom de la base)
_tenant_engines: dict[str, Engine] = {}


def get_tenant_engine(db_name: str) -> Engine:
    """Retourne un engine pour la base tenant, avec cache."""
    if db_name not in _tenant_engines:
        _tenant_engines[db_name] = create_engine(
            settings.tenant_database_url(db_name),
            echo=settings.debug,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )
    return _tenant_engines[db_name]


def get_tenant_session(db_name: str) -> Generator[Session, None, None]:
    """Crée une session pour la base tenant.

    Utilisée comme dépendance FastAPI avec le nom de base
    résolu depuis le registre central.
    """
    engine = get_tenant_engine(db_name)
    session_factory = sessionmaker(
        bind=engine, autocommit=False, autoflush=False,
    )
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def dispose_tenant_engine(db_name: str) -> None:
    """Libère les connexions d'un engine tenant (utile pour les tests)."""
    engine = _tenant_engines.pop(db_name, None)
    if engine is not None:
        engine.dispose()


def dispose_all_tenant_engines() -> None:
    """Libère tous les engines tenant."""
    for engine in _tenant_engines.values():
        engine.dispose()
    _tenant_engines.clear()
