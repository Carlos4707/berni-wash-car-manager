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
from threading import Lock

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from server.config import settings

# Cache des engines tenant (clé = nom de la base) — accès thread-safe
_tenant_engines: dict[str, Engine] = {}
_engines_lock = Lock()


def get_tenant_engine(db_name: str) -> Engine:
    """Retourne un engine pour la base tenant, avec cache thread-safe."""
    with _engines_lock:
        engine = _tenant_engines.get(db_name)
        if engine is None:
            engine = create_engine(
                settings.tenant_database_url(db_name),
                echo=settings.debug,
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
            )
            _tenant_engines[db_name] = engine
        return engine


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
    with _engines_lock:
        engine = _tenant_engines.pop(db_name, None)
    if engine is not None:
        engine.dispose()


def dispose_all_tenant_engines() -> None:
    """Libère tous les engines tenant."""
    with _engines_lock:
        engines = list(_tenant_engines.values())
        _tenant_engines.clear()
    for engine in engines:
        engine.dispose()
