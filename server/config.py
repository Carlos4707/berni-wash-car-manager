"""
Configuration centralisée — Berni-Wash Manager.

Charge les variables depuis le fichier .env à la racine du projet
via pydantic-settings. Aucun secret n'est codé en dur.
"""

from pathlib import Path
from urllib.parse import quote_plus

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Racine du projet (deux niveaux au-dessus de ce fichier)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Paramètres globaux de l'application."""

    model_config = SettingsConfigDict(
        env_file=str(_PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Application ──────────────────────────────────────────────
    app_name: str = "Berni-Wash Manager"
    app_env: str = "development"
    debug: bool = False

    # ── Base de données centrale (registre) ──────────────────────
    db_host: str = "127.0.0.1"
    db_port: int = 5432
    db_name: str = "berniwash_manager"
    db_user: str = "berniwash_app"
    db_password: str = ""

    # ── JWT ───────────────────────────────────────────────────────
    secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 480  # 8 heures

    # ── Provisioning tenant ──────────────────────────────────────
    tenant_db_prefix: str = "tenant_"

    # ── AvadaPay (lot 7) ─────────────────────────────────────────
    # Vide par défaut : les tests l'injectent, la production le lit dans .env.
    avadapay_webhook_secret: str = ""

    # ── Mises à jour (lot 8) ───────────────────────────────────────
    version_signature_secret: str = ""

    # ── Sauvegardes (lot 10, D3.4) ─────────────────────────────────
    sauvegarde_dir: str = "/tmp/opencode/berniwash_sauvegardes"
    sauvegarde_retention_jours: int = 7

    # ── Propriétés dérivées ──────────────────────────────────────

    @property
    def central_database_url(self) -> str:
        """URL de connexion à la base centrale (registre des tenants)."""
        pw = quote_plus(self.db_password)
        return (
            f"postgresql+psycopg://{self.db_user}:{pw}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    def tenant_database_url(self, tenant_db_name: str) -> str:
        """URL de connexion à une base tenant spécifique."""
        pw = quote_plus(self.db_password)
        return (
            f"postgresql+psycopg://{self.db_user}:{pw}"
            f"@{self.db_host}:{self.db_port}/{tenant_db_name}"
        )

    @field_validator("secret_key", "db_password")
    @classmethod
    def _secrets_non_vides(cls, valeur: str, info) -> str:
        """Refuse les secrets vides (sécurité JWT / DB)."""
        if not valeur or not valeur.strip():
            raise ValueError(
                f"{info.field_name} ne peut pas être vide — définissez-le dans .env"
            )
        return valeur

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    def __repr__(self) -> str:
        """Masque les secrets : une traceback ne doit jamais les exposer."""
        champs = (
            "app_name", "app_env", "db_host", "db_port", "db_name", "db_user",
            "jwt_algorithm", "tenant_db_prefix",
        )
        valeurs = ", ".join(f"{c}={getattr(self, c)!r}" for c in champs)
        return f"Settings({valeurs}, secrets=<masqués>)"


settings = Settings()
