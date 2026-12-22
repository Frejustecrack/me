"""Détection des nouvelles publications (section 3.1).

Le détecteur compare la liste des publications reçues du module de
surveillance à l'historique SQLite : toute publication inconnue est
considérée comme **nouvelle**, enregistrée, et remontée au module de
notification. Les doublons (déjà traités) sont ignorés.

Le détecteur est volontairement indépendant de l'API : on peut lui
injecter n'importe quelle liste de publications (utile pour les tests).
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from .database import Database, utcnow

logger = logging.getLogger("fastwatch.detector")


def normalize_post_id(raw: Any) -> str:
    """Normalise l'identifiant d'une publication (entier Facebook → str)."""
    if raw is None:
        return ""
    text = str(raw).strip()
    # Les identifiants Graph sont souvent de la forme "pageid_postid" ou
    # un entier ; on garde tel quel une fois trimé.
    return text


def extract_post_id(item: Mapping[str, Any]) -> str:
    """Récupère l'identifiant d'un post renvoyé par l'API Graph.

    Formats acceptés : ``story_fbid`` + ``id`` (webhooks), ``id``
    (« pageid_postid »), ``object_id``.
    """
    if not isinstance(item, Mapping):
        return normalize_post_id(item)
    # Webhooks : l'identifiant complet est dans story_fbid (l'id est la page).
    story = item.get("story_fbid")
    if story:
        return normalize_post_id(story)
    for key in ("id", "object_id"):
        value = item.get(key)
        if value:
            return normalize_post_id(value)
    return ""


def extract_permalink(item: Mapping[str, Any], page_id: str | None = None) -> str:
    """Récupère le lien direct de la publication.

    Priorité : ``permalink_url`` renvoyé par l'API, puis reconstruction
    à partir de ``id`` (format ``page_post``).
    """
    if not isinstance(item, Mapping):
        return ""
    permalink = item.get("permalink_url") or item.get("permalink") or ""
    if permalink:
        return str(permalink)

    post_id = extract_post_id(item)
    if not post_id:
        return ""
    # Reconstruction possible quand l'API ne renvoie pas permalink_url.
    if "_" in post_id:
        return f"https://www.facebook.com/{post_id.replace('_', '/posts/')}"
    if page_id:
        return f"https://www.facebook.com/{page_id}/posts/{post_id}"
    return f"https://www.facebook.com/{post_id}"


def extract_message(item: Mapping[str, Any], limit: int = 500) -> str | None:
    if not isinstance(item, Mapping):
        return None
    message = item.get("message") or item.get("story") or item.get("name")
    if not message:
        return None
    text = str(message).strip()
    if not text:
        return None
    if len(text) > limit:
        return text[: limit - 1] + "…"
    return text


def extract_created_time(item: Mapping[str, Any]) -> str | None:
    if not isinstance(item, Mapping):
        return None
    value = item.get("created_time") or item.get("created_time_") or item.get("date")
    return str(value) if value else None


@dataclass
class NewPost:
    """Publication fraîchement détectée, prête à être notifiée."""

    post_id: str
    permalink: str
    message: str | None = None
    created_time: str | None = None
    detected_at: str = field(default_factory=utcnow)
    source: str | None = None
    raw: dict[str, Any] | None = None

    @property
    def link(self) -> str:
        return self.permalink or ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "post_id": self.post_id,
            "permalink": self.permalink,
            "message": self.message,
            "created_time": self.created_time,
            "detected_at": self.detected_at,
            "source": self.source,
        }


class PostDetector:
    """Détecte les publications nouvelles et enregistre l'historique."""

    def __init__(self, db: Database, page_id: str | None = None) -> None:
        self.db = db
        self.page_id = page_id
        self._processed: set[str] | None = None  # cache en mémoire

    # ------------------------------------------------------------------ #
    # État
    # ------------------------------------------------------------------ #
    @property
    def processed_ids(self) -> set[str]:
        """Identifiants déjà traités (cache mémoire, resynchronisé avec SQLite)."""
        if self._processed is None:
            self._processed = self.db.known_post_ids()
        return self._processed

    def resync(self) -> int:
        """Recharge l'historique depuis la base (reprise après interruption)."""
        self._processed = self.db.known_post_ids()
        return len(self._processed)

    def is_duplicate(self, post_id: str) -> bool:
        pid = normalize_post_id(post_id)
        if not pid:
            return True  # sans identifiant, on ne peut pas dédoubler → on ignore
        return pid in self.processed_ids

    # ------------------------------------------------------------------ #
    # Détection
    # ------------------------------------------------------------------ #
    def detect(
        self,
        items: Iterable[Mapping[str, Any]],
        source: str | None = None,
        persist: bool = True,
    ) -> list[NewPost]:
        """Filtre les publications déjà traitées et enregistre les nouvelles.

        Retourne la liste des publications **nouvelles** (dans l'ordre reçu).
        Une publication déjà en base n'est jamais renvoyée deux fois.
        """
        new_posts: list[NewPost] = []
        seen_in_batch: set[str] = set()

        for item in items or []:
            if not isinstance(item, Mapping):
                logger.debug("Élément non-dict ignoré : %r", item)
                continue

            post_id = extract_post_id(item)
            if not post_id:
                logger.warning("Publication sans identifiant ignorée : %r", item)
                continue

            # Doublon dans le même lot (l'API peut répéter un post).
            if post_id in seen_in_batch:
                continue
            seen_in_batch.add(post_id)

            if self.is_duplicate(post_id):
                logger.debug("Doublon ignoré : %s", post_id)
                continue

            record = NewPost(
                post_id=post_id,
                permalink=extract_permalink(item, self.page_id),
                message=extract_message(item),
                created_time=extract_created_time(item),
                detected_at=utcnow(),
                source=source,
                raw=dict(item),
            )
            new_posts.append(record)

            if persist:
                inserted = self.db.insert_post(
                    post_id=record.post_id,
                    message=record.message,
                    permalink=record.permalink,
                    created_time=record.created_time,
                    source=record.source,
                    detected_at=record.detected_at,
                    raw=dict(item),
                )
                if inserted:
                    self.processed_ids.add(post_id)

        if new_posts:
            logger.info("%d nouvelle(s) publication(s) détectée(s)", len(new_posts))
        return new_posts

    def mark_processed(self, post_id: str) -> None:
        """Marque un post comme traité sans le persister (usage interne)."""
        pid = normalize_post_id(post_id)
        if pid:
            self.processed_ids.add(pid)

    def stats(self) -> dict[str, Any]:
        return {
            "known_ids": len(self.processed_ids),
            "total_in_db": self.db.count_posts(),
            "page_id": self.page_id,
        }


class DetectionLoop:
    """Boucle de détection paramétrable (fréquence configurable — section 6)."""

    def __init__(
        self,
        detector: PostDetector,
        fetch_page,
        on_new_posts=None,
        interval_seconds: int = 30,
        max_iterations: int | None = None,
        sleep_fn=time.sleep,
        clock_fn=time.monotonic,
    ) -> None:
        """
        Parameters
        ----------
        detector : détecteur branché sur la base SQLite.
        fetch_page : callable sans argument → liste de publications brutes.
        on_new_posts : callback(liste[NewPost]) appelé pour chaque nouveau lot.
        interval_seconds : délai entre deux interrogations.
        max_iterations : nombre max d'itérations (None = illimité).
        """
        self.detector = detector
        self.fetch_page = fetch_page
        self.on_new_posts = on_new_posts
        self.interval_seconds = max(1, int(interval_seconds))
        self.max_iterations = max_iterations
        self.sleep_fn = sleep_fn
        self.clock_fn = clock_fn
        self.iterations = 0
        self.last_error: str | None = None
        self.last_latency_ms: float | None = None

    def run_once(self) -> list[NewPost]:
        """Une seule interrogation + détection. Retourne les nouveaux posts."""
        started = self.clock_fn()
        try:
            items = self.fetch_page() or []
        except Exception as exc:  # noqa: BLE001 - on veut journaliser et continuer
            self.last_error = f"{type(exc).__name__}: {exc}"
            logger.exception("Échec de récupération des publications")
            raise
        new_posts = self.detector.detect(items, source="graph_api")
        self.last_error = None
        elapsed_ms = (self.clock_fn() - started) * 1000
        self.last_latency_ms = elapsed_ms
        if new_posts and self.on_new_posts:
            self.on_new_posts(new_posts)
        return new_posts

    def run(self, stop_fn=None) -> None:
        """Boucle infinie (ou bornée) — s'arrête si ``stop_fn()`` est vrai."""
        while True:
            try:
                self.run_once()
            except Exception:  # noqa: BLE001 - la boucle ne doit pas mourir
                pass
            self.iterations += 1
            if stop_fn is not None and stop_fn():
                break
            if self.max_iterations is not None and self.iterations >= self.max_iterations:
                break
            self.sleep_fn(self.interval_seconds)
