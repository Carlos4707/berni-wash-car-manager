"""
Utilitaires de sécurité — hashage de mots de passe et JWT.

Les mots de passe sont hachés avec Argon2id (CDC V3 §4.3, Audit §6).
Les JWT servent à authentifier les sessions employé.
"""

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

from server.config import settings

# ── Hashage Argon2id ──────────────────────────────────────────────
_ph = PasswordHasher()


def hash_password(password: str) -> str:
    """Hache un mot de passe avec Argon2id."""
    return _ph.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """Vérifie un mot de passe contre son hash Argon2id."""
    try:
        return _ph.verify(hashed, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


# ── JWT ───────────────────────────────────────────────────────────

def create_access_token(
    data: dict,
    expires_delta: timedelta | None = None,
) -> str:
    """Crée un token JWT signé."""
    to_encode = data.copy()
    expire = datetime.now(UTC) + (
        expires_delta or timedelta(minutes=settings.jwt_expiration_minutes)
    )
    to_encode["exp"] = expire
    return jwt.encode(
        to_encode,
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> dict:
    """Décode et valide un token JWT. Lève une exception si invalide."""
    return jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
    )
