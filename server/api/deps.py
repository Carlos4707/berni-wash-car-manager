"""
Dépendances FastAPI communes.

Fournit les sessions de base de données et les utilitaires
partagés entre les différents routers.
"""

from collections.abc import Generator

from sqlalchemy.orm import Session

from server.core.database import get_central_db


def get_db() -> Generator[Session, None, None]:
    """Alias pour la session de base centrale (registre).

    Utiliser comme dépendance FastAPI :
        @router.post("/endpoint")
        def endpoint(db: Session = Depends(get_db)):
            ...
    """
    yield from get_central_db()
