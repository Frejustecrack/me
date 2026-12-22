"""Module de surveillance de la Page Facebook via l'API Meta Graph.

Rôle (section 4) : interroger Graph API pour récupérer les publications
les plus récentes d'une Page publique, et les passer au :class:`PostDetector`.

Deux modes d'accès sont tentés, dans l'ordre :

1. ``/{page-id}/posts``    → publications de type statut (le plus courant) ;
2. ``/{page-id}/feed``     → fil complet (photos, vidéos, liens…).

Les Webhooks officiels restent privilégiés lorsqu'ils sont accessibles
(section 6) : si un webhook est configuré, le moniteur peut s'y brancher
(:meth:`FacebookMonitor.handle_webhook`).

Le module ne fait **aucune** requête si le jeton Meta est absent : il lève
une :class:`~src.config.ConfigError` explicite (section 7 — sécurité).
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Mapping

import requests

from .config import Config, ConfigError
from .database import Database
from .post_detector import NewPost, PostDetector, extract_post_id

logger = logging.getLogger("fastwatch.monitor")

# Champs demandés à l'API (limite le volume, garde l'essentiel).
DEFAULT_FIELDS = "id,message,created_time,permalink_url,from,type,link"


class FacebookAPIError(RuntimeError):
    """Erreur renvoyée par l'API Graph (HTTP != 200 ou payload en erreur)."""

    def __init__(self, message: str, status_code: int | None = None,
                 error_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code


class FacebookMonitor:
    """Surveille une Page Facebook et détecte les nouvelles publications."""

    def __init__(
        self,
        config: Config,
        db: Database | None = None,
        detector: PostDetector | None = None,
        session: requests.Session | None = None,
    ) -> None:
        self.config = config
        self.db = db if db is not None else Database(config.database_path)
        self.detector = detector if detector is not None else PostDetector(self.db, config.page_id)
        self.session = session or requests.Session()
        self._running = False
        self.last_poll_at: str | None = None
        self.last_error: str | None = None
        self.poll_count = 0

    # ------------------------------------------------------------------ #
    # Propriétés d'état
    # ------------------------------------------------------------------ #
    @property
    def running(self) -> bool:
        return self._running

    @property
    def page_id(self) -> str:
        return self.config.page_id

    # ------------------------------------------------------------------ #
    # Appels API
    # ------------------------------------------------------------------ #
    def _get(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Requête GET Graph API avec gestion d'erreur normalisée."""
        self.config.require_meta()
        query = dict(params or {})
        query.setdefault("access_token", self.config.meta_access_token)

        response = self.session.get(url, params=query, timeout=30)
        try:
            payload = response.json()
        except ValueError:
            raise FacebookAPIError(
                f"Réponse non-JSON (HTTP {response.status_code})",
                status_code=response.status_code,
            ) from None

        if response.status_code >= 400 or (isinstance(payload, dict) and "error" in payload):
            error = payload.get("error", {}) if isinstance(payload, dict) else {}
            message = error.get("message", f"HTTP {response.status_code}")
            raise FacebookAPIError(
                f"Graph API : {message}",
                status_code=response.status_code,
                error_code=error.get("code"),
            )
        if not isinstance(payload, dict):
            raise FacebookAPIError("Payload inattendu (liste au lieu d'objet)")
        return payload

    def fetch_posts(self, limit: int | None = None) -> list[dict[str, Any]]:
        """Récupère les publications récentes de la Page.

        Tente ``/posts`` puis ``/feed`` si le premier renvoie une erreur
        (page sans droits sur l'un des deux chemins).
        """
        limit = int(limit or self.config.max_posts_per_poll)
        attempts: list[tuple[str, dict[str, Any]]] = [
            (self.config.graph_page_posts_url, {}),
            (self.config.graph_page_feed_url, {}),
        ]
        last_error: Exception | None = None

        for url, extra in attempts:
            params: dict[str, Any] = {
                "fields": DEFAULT_FIELDS,
                "limit": limit,
                **extra,
            }
            try:
                payload = self._get(url, params)
            except (FacebookAPIError, ConfigError, requests.RequestException) as exc:
                logger.warning("Échec sur %s : %s", url, exc)
                last_error = exc
                continue

            data = payload.get("data", [])
            if isinstance(data, list):
                return data
            last_error = FacebookAPIError("Champ 'data' absent de la réponse")
        raise last_error or FacebookAPIError("Aucune source de publications accessible")

    def fetch_page_info(self) -> dict[str, Any]:
        """Informations de base sur la Page (nom, id) — vérification d'accès."""
        url = f"{self.config.graph_base_url.rstrip('/')}/{self.config.meta_api_version}/{self.page_id}"
        return self._get(url, {"fields": "id,name,link,category"})

    def check_access(self) -> dict[str, Any]:
        """Vérifie que l'accès aux publications est possible (section 2)."""
        info = self.fetch_page_info()
        posts = self.fetch_posts(limit=1)
        return {
            "page": info,
            "sample_post_count": len(posts),
            "accessible": True,
        }

    # ------------------------------------------------------------------ #
    # Surveillance
    # ------------------------------------------------------------------ #
    def poll(self) -> list[NewPost]:
        """Une interrogation : récupère → détecte → enregistre. Retourne les nouveaux posts."""
        from .database import utcnow

        items = self.fetch_posts()
        new_posts = self.detector.detect(items, source="graph_api")
        self.poll_count += 1
        self.last_poll_at = utcnow()
        self.last_error = None
        self.db.set_meta("last_poll_at", self.last_poll_at)
        self.db.set_meta("poll_count", self.poll_count)
        return new_posts

    def start(self) -> None:
        """Marque la surveillance comme active (état pour le dashboard)."""
        self._running = True
        self.db.set_meta("monitor_state", "active")
        self.db.set_meta("monitor_started_at", self.last_poll_at)
        logger.info("Surveillance démarrée — Page %s", self.page_id)

    def stop(self) -> None:
        self._running = False
        self.db.set_meta("monitor_state", "stopped")
        logger.info("Surveillance arrêtée — Page %s", self.page_id)

    def handle_webhook(self, payload: Mapping[str, Any]) -> list[NewPost]:
        """Traite une notification webhook officielle Meta (section 6).

        Le payload attendu est celui des Webhooks Page :
        ``{"entry": [{"id": page_id, "changes": [{"field": "feed", "value": {...}}]}]}``
        """
        new_posts: list[NewPost] = []
        entries = payload.get("entry") or []
        for entry in entries:
            if not isinstance(entry, Mapping):
                continue
            for change in entry.get("changes") or []:
                if not isinstance(change, Mapping):
                    continue
                value = change.get("value") if isinstance(change.get("value"), Mapping) else {}
                item = dict(value)
                # Les webhooks renvoient l'id du post dans 'post_id' (jamais 'id').
                if "post_id" in item:
                    item.setdefault("story_fbid", item.pop("post_id"))
                if not extract_post_id(item):
                    continue
                found = self.detector.detect([item], source="webhook")
                new_posts.extend(found)
        if new_posts:
            self.db.set_meta("last_webhook_at", self.last_poll_at)
        return new_posts

    # ------------------------------------------------------------------ #
    # Cycle complet (surveillance + notification)
    # ------------------------------------------------------------------ #
    def run_cycle(
        self,
        notify: Callable[[list[NewPost]], Any] | None = None,
    ) -> list[NewPost]:
        """Exécute un cycle complet : détection → notification → journalisation.

        Retourne les nouvelles publications ; les erreurs sont journalisées
        en base (section 3.2 — signaler les erreurs de surveillance) et
        remontées au callback ``notify`` si fourni.
        """
        try:
            new_posts = self.poll()
        except (FacebookAPIError, ConfigError, requests.RequestException) as exc:
            self.last_error = str(exc)
            self.db.record_error(str(exc), scope="monitor")
            logger.error("Erreur de surveillance : %s", exc)
            if notify is not None and self.config.send_errors:
                notify([], error=str(exc))
            return []

        if new_posts and notify is not None:
            for post in new_posts:
                try:
                    notify([post])
                    # La journalisation de l'alerte est déléguée au notifier
                    # (TelegramNotifier.record=True) : une seule ligne par
                    # publication → pas de doublon dans l'historique.
                except Exception as exc:  # noqa: BLE001
                    self.db.record_alert(post.post_id, status="failed",
                                         message=str(exc))
                    self.db.record_error(str(exc), scope="notification")
                    logger.exception("Échec de notification pour %s", post.post_id)
        return new_posts

    # ------------------------------------------------------------------ #
    # Utilitaires
    # ------------------------------------------------------------------ #
    def status(self) -> dict[str, Any]:
        """État courant pour le tableau de bord (section 3.4)."""
        return {
            "running": self._running,
            "page_id": self.page_id,
            "page_url": self.config.page_url,
            "interval_seconds": self.config.interval_seconds,
            "last_poll_at": self.last_poll_at,
            "last_error": self.last_error,
            "poll_count": self.poll_count,
            "posts_detected": self.db.count_posts(),
            "alerts_sent": self.db.count_alerts("sent"),
            "errors": self.db.count_errors(),
            "average_latency_ms": self.db.average_latency_ms(),
        }
