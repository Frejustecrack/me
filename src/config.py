"""Configuration de FB FastWatch.

Les identifiants (jeton Meta, jeton Telegram) ne sont **jamais** écrits dans
le code : ils sont lus depuis les variables d'environnement, ou depuis les
« secrets » de Google Colab via ``google.colab.userdata``.

Exemple d'usage :

    from src.config import Config
    cfg = Config.from_env()          # variables d'environnement
    cfg = Config.from_colab()        # secrets Colab (si disponible)
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Mapping

# Fréquence de surveillance (section 6 du cahier des charges)
ALLOWED_INTERVALS = (15, 30, 60)
DEFAULT_INTERVAL = 30

DEFAULT_PAGE_ID = "100093998385846"
DEFAULT_PAGE_URL = "https://web.facebook.com/profile.php?id=100093998385846"

# Limites de sécurité : valeurs minimales acceptées
MIN_INTERVAL = 5
MAX_INTERVAL = 3600


class ConfigError(ValueError):
    """Erreur de configuration (paramètre manquant ou invalide)."""


def _as_int(value: Any, name: str) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        raise ConfigError(f"Le paramètre {name} doit être un entier, reçu : {value!r}") from None


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on", "vrai", "oui"}


@dataclass
class Config:
    """Configuration complète de l'agent de surveillance."""

    page_id: str = DEFAULT_PAGE_ID
    page_url: str = DEFAULT_PAGE_URL

    # Meta Graph API
    meta_access_token: str = ""
    meta_api_version: str = "v21.0"
    # Le token peut être un token d'accès utilisateur (avec droits Page)
    # ou un token de Page ; le module de surveillance tente l'un puis l'autre.
    graph_base_url: str = "https://graph.facebook.com"

    # Telegram
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Surveillance
    interval_seconds: int = DEFAULT_INTERVAL
    max_posts_per_poll: int = 10

    # Base de données / logs
    database_path: str = "database/history.db"
    log_path: str = "logs/application.log"

    # Commentaire prédéfini (module de réaction)
    default_comment: str = ""

    # Options
    send_errors: bool = True          # signaler les erreurs de surveillance (3.2)
    notify_on_start: bool = False
    extra: Mapping[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------------ #
    # Construction
    # ------------------------------------------------------------------ #
    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "Config":
        """Construit la configuration depuis les variables d'environnement.

        Variables lues (voir .env.example) :

        - FB_PAGE_ID, FB_PAGE_URL
        - META_ACCESS_TOKEN, META_API_VERSION
        - TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
        - FB_INTERVAL, FB_DB_PATH, FB_LOG_PATH, FB_DEFAULT_COMMENT
        """
        env = os.environ if environ is None else environ

        cfg = cls(
            page_id=env.get("FB_PAGE_ID", DEFAULT_PAGE_ID) or DEFAULT_PAGE_ID,
            page_url=env.get("FB_PAGE_URL", DEFAULT_PAGE_URL) or DEFAULT_PAGE_URL,
            meta_access_token=env.get("META_ACCESS_TOKEN", "").strip(),
            meta_api_version=env.get("META_API_VERSION", "v21.0").strip() or "v21.0",
            telegram_bot_token=env.get("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_chat_id=env.get("TELEGRAM_CHAT_ID", "").strip(),
            database_path=env.get("FB_DB_PATH", "database/history.db"),
            log_path=env.get("FB_LOG_PATH", "logs/application.log"),
            default_comment=env.get("FB_DEFAULT_COMMENT", ""),
            send_errors=_as_bool(env.get("FB_SEND_ERRORS"), True),
            notify_on_start=_as_bool(env.get("FB_NOTIFY_ON_START"), False),
            graph_base_url=env.get("META_GRAPH_URL", "https://graph.facebook.com"),
        )

        interval_raw = env.get("FB_INTERVAL", "")
        if str(interval_raw).strip():
            cfg.interval_seconds = _as_int(interval_raw, "FB_INTERVAL")
        cfg.max_posts_per_poll = _as_int(env.get("FB_MAX_POSTS", cfg.max_posts_per_poll), "FB_MAX_POSTS")

        cfg.validate()
        return cfg

    @classmethod
    def from_colab(cls, environ: Mapping[str, str] | None = None) -> "Config":
        """Construit la configuration depuis les secrets Google Colab.

        Si l'environnement ``google.colab`` n'est pas disponible, bascule
        silencieusement sur :env:func:`from_env` (utile en local / VPS).
        """
        cfg = cls.from_env(environ)
        try:  # pragma: no cover - dépend de l'environnement Colab
            from google.colab import userdata  # type: ignore
        except Exception:
            return cfg

        def _secret(name: str, current: str) -> str:
            try:
                value = userdata.get(name)
            except Exception:
                return current
            return (value or current or "").strip()

        cfg.meta_access_token = _secret("META_ACCESS_TOKEN", cfg.meta_access_token)
        cfg.telegram_bot_token = _secret("TELEGRAM_BOT_TOKEN", cfg.telegram_bot_token)
        cfg.telegram_chat_id = _secret("TELEGRAM_CHAT_ID", cfg.telegram_chat_id)
        cfg.default_comment = _secret("FB_DEFAULT_COMMENT", cfg.default_comment)
        cfg.validate()
        return cfg

    # ------------------------------------------------------------------ #
    # Validation
    # ------------------------------------------------------------------ #
    def validate(self) -> None:
        """Vérifie la cohérence de la configuration.

        Lève :class:`ConfigError` si un paramètre est invalide. Les jetons
        sont vérifiés séparément (:meth:`require_meta`, :meth:`require_telegram`)
        pour permettre un démarrage partiel (par ex. tester la détection sans
        Telegram).
        """
        if not str(self.page_id).strip():
            raise ConfigError("L'identifiant de la Page Facebook est obligatoire (FB_PAGE_ID).")

        interval = _as_int(self.interval_seconds, "FB_INTERVAL")
        if interval < MIN_INTERVAL or interval > MAX_INTERVAL:
            raise ConfigError(
                f"L'intervalle de surveillance doit être compris entre "
                f"{MIN_INTERVAL} et {MAX_INTERVAL} secondes (reçu : {interval})."
            )
        if interval not in ALLOWED_INTERVALS and interval < MIN_INTERVAL:
            raise ConfigError(
                f"Intervalle non autorisé : {interval}s. Valeurs conseillées : "
                f"{', '.join(str(v) for v in ALLOWED_INTERVALS)}s."
            )
        self.interval_seconds = interval

        if self.max_posts_per_poll < 1 or self.max_posts_per_poll > 100:
            raise ConfigError("FB_MAX_POSTS doit être compris entre 1 et 100.")

        if not str(self.database_path).strip():
            raise ConfigError("Le chemin de la base de données est obligatoire (FB_DB_PATH).")

    def require_meta(self) -> None:
        """Vérifie la présence du jeton Meta (section 7 — sécurité)."""
        if not self.meta_access_token:
            raise ConfigError(
                "Jeton Meta manquant. Définissez META_ACCESS_TOKEN "
                "(variable d'environnement ou secret Colab)."
            )

    def require_telegram(self) -> None:
        """Vérifie la présence du jeton et du chat Telegram."""
        if not self.telegram_bot_token or not self.telegram_chat_id:
            raise ConfigError(
                "Telegram non configuré. Définissez TELEGRAM_BOT_TOKEN et "
                "TELEGRAM_CHAT_ID (variables d'environnement ou secrets Colab)."
            )

    # ------------------------------------------------------------------ #
    # Utilitaires
    # ------------------------------------------------------------------ #
    @property
    def graph_page_posts_url(self) -> str:
        """URL Graph API des publications de la Page surveillée."""
        base = self.graph_base_url.rstrip("/")
        return f"{base}/{self.meta_api_version}/{self.page_id}/posts"

    @property
    def graph_page_feed_url(self) -> str:
        """URL Graph API du fil de la Page (couvre aussi les photos/vidéos)."""
        base = self.graph_base_url.rstrip("/")
        return f"{base}/{self.meta_api_version}/{self.page_id}/feed"

    @property
    def is_configured_for_monitoring(self) -> bool:
        return bool(self.meta_access_token and str(self.page_id).strip())

    @property
    def is_configured_for_notifications(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    def redacted(self) -> dict[str, Any]:
        """Version sans secrets, affichable dans les journaux / le dashboard."""

        def mask(value: str) -> str:
            if not value:
                return "(non défini)"
            if len(value) <= 8:
                return "***"
            return value[:4] + "…" + value[-4:]

        return {
            "page_id": self.page_id,
            "page_url": self.page_url,
            "meta_api_version": self.meta_api_version,
            "meta_access_token": mask(self.meta_access_token),
            "telegram_bot_token": mask(self.telegram_bot_token),
            "telegram_chat_id": mask(self.telegram_chat_id),
            "interval_seconds": self.interval_seconds,
            "database_path": self.database_path,
            "log_path": self.log_path,
            "send_errors": self.send_errors,
        }
