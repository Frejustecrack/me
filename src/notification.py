"""Module de notification Telegram (section 3.2).

Envoyé dès la détection d'une nouvelle publication :

- lien direct vers la publication ;
- heure de détection ;
- extrait du message ;
- erreurs de surveillance (si ``config.send_errors``).

La classe principale, :class:`TelegramNotifier`, repose sur l'API HTTP
officielle de Telegram (``sendMessage``) via ``requests`` : pas de
dépendance lourde, compatible Colab et VPS.
"""

from __future__ import annotations

import html
import logging
from datetime import datetime
from typing import Any, Iterable

import requests

from .config import Config, ConfigError
from .database import Database
from .post_detector import NewPost

logger = logging.getLogger("fastwatch.notify")

TELEGRAM_API = "https://api.telegram.org"


def format_post_alert(post: NewPost, page_name: str | None = None) -> str:
    """Formate l'alerte Telegram pour une nouvelle publication."""
    title = page_name or "Page Facebook"
    lines = [
        "🔔 <b>Nouvelle publication détectée</b>",
        f"📄 Page : {html.escape(title)}",
    ]
    if post.created_time:
        lines.append(f"🗓 Publié le : {html.escape(str(post.created_time))}")
    lines.append(f"🕐 Détectée le : {html.escape(post.detected_at)}")
    if post.message:
        excerpt = post.message if len(post.message) <= 300 else post.message[:299] + "…"
        lines.append(f"\n💬 {html.escape(excerpt)}")
    if post.permalink:
        lines.append(f"\n🔗 <a href=\"{html.escape(post.permalink)}\">Ouvrir la publication</a>")
    lines.append(f"<code>{html.escape(post.post_id)}</code>")
    return "\n".join(lines)


def format_error_alert(error: str, page_id: str | None = None) -> str:
    return (
        "⚠️ <b>Erreur de surveillance FB FastWatch</b>\n"
        f"📄 Page : {html.escape(page_id or '-')}\n"
        f"🕐 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        f"<code>{html.escape(error)}</code>"
    )


class TelegramNotifier:
    """Envoie des alertes via le Bot API Telegram."""

    def __init__(
        self,
        config: Config,
        db: Database | None = None,
        session: requests.Session | None = None,
    ) -> None:
        self.config = config
        self.db = db
        self.session = session or requests.Session()
        self.sent_count = 0
        self.failed_count = 0
        self.last_error: str | None = None

    # ------------------------------------------------------------------ #
    # État / validation
    # ------------------------------------------------------------------ #
    @property
    def configured(self) -> bool:
        return self.config.is_configured_for_notifications

    def _require(self) -> None:
        if not self.config.telegram_bot_token:
            raise ConfigError(
                "TELEGRAM_BOT_TOKEN manquant — notification impossible."
            )
        if not self.config.telegram_chat_id:
            raise ConfigError(
                "TELEGRAM_CHAT_ID manquant — destinataire inconnu."
            )

    @property
    def api_url(self) -> str:
        return f"{TELEGRAM_API}/bot{self.config.telegram_bot_token}/sendMessage"

    @property
    def test_url(self) -> str:
        return f"{TELEGRAM_API}/bot{self.config.telegram_bot_token}/getMe"

    # ------------------------------------------------------------------ #
    # Envoi
    # ------------------------------------------------------------------ #
    def send_message(self, text: str, parse_mode: str = "HTML") -> dict[str, Any]:
        """Envoie un message brut. Lève :class:`ConfigError` / :class:`RuntimeError`."""
        self._require()
        payload = {
            "chat_id": self.config.telegram_chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": False,
        }
        try:
            response = self.session.post(self.api_url, json=payload, timeout=30)
        except requests.RequestException as exc:
            self.failed_count += 1
            self.last_error = str(exc)
            raise RuntimeError(f"Telegram injoignable : {exc}") from exc

        try:
            data = response.json()
        except ValueError:
            self.failed_count += 1
            self.last_error = f"HTTP {response.status_code}"
            raise RuntimeError(f"Réponse Telegram illisible (HTTP {response.status_code})") from None

        if not data.get("ok"):
            self.failed_count += 1
            description = data.get("description", "erreur inconnue")
            self.last_error = description
            raise RuntimeError(f"Telegram a refusé le message : {description}")

        self.sent_count += 1
        self.last_error = None
        return data

    def notify_new_post(
        self,
        post: NewPost,
        page_name: str | None = None,
        record: bool = True,
        latency_ms: int | None = None,
    ) -> bool:
        """Notifie une nouvelle publication. Retourne ``True`` si envoyé."""
        text = format_post_alert(post, page_name=page_name)
        try:
            self.send_message(text)
        except (ConfigError, RuntimeError) as exc:
            logger.error("Échec de notification : %s", exc)
            if record and self.db is not None:
                self.db.record_alert(post.post_id, status="failed", message=str(exc))
                self.db.record_error(str(exc), scope="telegram")
            raise
        if record and self.db is not None:
            self.db.record_alert(post.post_id, status="sent", latency_ms=latency_ms)
        return True

    def notify_error(self, error: str, page_id: str | None = None) -> bool:
        """Signale une erreur de surveillance (section 3.2)."""
        if not self.config.send_errors:
            return False
        try:
            self.send_message(format_error_alert(error, page_id))
            return True
        except (ConfigError, RuntimeError) as exc:
            logger.warning("Impossible de signaler l'erreur : %s", exc)
            return False

    def notify_many(
        self,
        posts: Iterable[NewPost],
        page_name: str | None = None,
        record: bool = True,
    ) -> int:
        """Notifie plusieurs publications. Retourne le nombre envoyé."""
        sent = 0
        for post in posts:
            try:
                if self.notify_new_post(post, page_name=page_name, record=record):
                    sent += 1
            except (ConfigError, RuntimeError):
                continue  # déjà journalisé
        return sent

    # ------------------------------------------------------------------ #
    # Vérification
    # ------------------------------------------------------------------ #
    def test_connection(self) -> dict[str, Any]:
        """Vérifie le jeton du bot (``getMe``)."""
        self._require()
        response = self.session.get(self.test_url, timeout=30)
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError(
                f"Jeton Telegram invalide : {data.get('description', 'erreur')}"
            )
        return data.get("result", {})

    def status(self) -> dict[str, Any]:
        return {
            "configured": self.configured,
            "chat_id": self.config.telegram_chat_id or None,
            "sent_count": self.sent_count,
            "failed_count": self.failed_count,
            "last_error": self.last_error,
        }
