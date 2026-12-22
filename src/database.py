"""Base de données SQLite de FB FastWatch.

Rôle : conserver l'historique des publications détectées et des alertes
envoyées, afin d'éviter les doublons et de permettre la reprise après
interruption (section 5 — limites de Google Colab).

Schéma :

- ``posts``       : publications détectées (une ligne par post, contrainte
                    unique sur ``post_id`` → pas de doublons).
- ``alerts``      : alertes envoyées (avec le délai détection → notification).
- ``errors``      : erreurs de surveillance signalées.
- ``meta``        : paires clé/valeur (état du système, dernière surveillance…).
"""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id       TEXT NOT NULL UNIQUE,
    message       TEXT,
    permalink     TEXT,
    created_time  TEXT,
    detected_at   TEXT NOT NULL,
    source        TEXT,
    raw           TEXT
);

CREATE TABLE IF NOT EXISTS alerts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id       TEXT NOT NULL,
    sent_at       TEXT NOT NULL,
    channel       TEXT NOT NULL DEFAULT 'telegram',
    status        TEXT NOT NULL DEFAULT 'sent',
    latency_ms    INTEGER,
    message       TEXT
);

CREATE TABLE IF NOT EXISTS errors (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at   TEXT NOT NULL,
    scope         TEXT,
    message       TEXT NOT NULL,
    details       TEXT
);

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE INDEX IF NOT EXISTS idx_posts_detected_at ON posts(detected_at);
CREATE INDEX IF NOT EXISTS idx_alerts_post_id    ON alerts(post_id);
CREATE INDEX IF NOT EXISTS idx_errors_occurred_at ON errors(occurred_at);
"""


def utcnow() -> str:
    """Horodatage UTC ISO-8601 (sans dépendance externe)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class PostRecord:
    """Représentation d'une publication détectée."""

    post_id: str
    message: str | None = None
    permalink: str | None = None
    created_time: str | None = None
    detected_at: str | None = None
    source: str | None = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "PostRecord":
        return cls(
            post_id=row["post_id"],
            message=row["message"],
            permalink=row["permalink"],
            created_time=row["created_time"],
            detected_at=row["detected_at"],
            source=row["source"],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "post_id": self.post_id,
            "message": self.message,
            "permalink": self.permalink,
            "created_time": self.created_time,
            "detected_at": self.detected_at,
            "source": self.source,
        }


class Database:
    """Accès SQLite thread-safe (un verrou par instance)."""

    def __init__(self, path: str | Path = "database/history.db") -> None:
        self.path = Path(path)
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        # check_same_thread=False : le moniteur tourne dans un thread séparé
        # du thread Streamlit qui lit les mêmes données.
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self.init_schema()

    # ------------------------------------------------------------------ #
    # Schéma / fermeture
    # ------------------------------------------------------------------ #
    def init_schema(self) -> None:
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except sqlite3.Error:  # pragma: no cover - déjà fermé
                pass

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    # ------------------------------------------------------------------ #
    # Publications
    # ------------------------------------------------------------------ #
    def insert_post(
        self,
        post_id: str,
        message: str | None = None,
        permalink: str | None = None,
        created_time: str | None = None,
        source: str | None = None,
        detected_at: str | None = None,
        raw: dict[str, Any] | None = None,
    ) -> bool:
        """Insère une publication. ``False`` si elle existe déjà (doublon)."""
        if not post_id:
            raise ValueError("post_id est obligatoire.")
        with self._lock:
            try:
                self._conn.execute(
                    """
                    INSERT INTO posts (post_id, message, permalink, created_time,
                                       detected_at, source, raw)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        post_id,
                        message,
                        permalink,
                        created_time,
                        detected_at or utcnow(),
                        source,
                        json.dumps(raw, ensure_ascii=False) if raw else None,
                    ),
                )
            except sqlite3.IntegrityError:
                # Contrainte UNIQUE(post_id) → doublon, on ignore silencieusement.
                return False
            self._conn.commit()
            return True

    def has_post(self, post_id: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM posts WHERE post_id = ?", (post_id,)
            ).fetchone()
        return row is not None

    def get_post(self, post_id: str) -> PostRecord | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM posts WHERE post_id = ?", (post_id,)
            ).fetchone()
        return PostRecord.from_row(row) if row else None

    def count_posts(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM posts").fetchone()
        return int(row["n"])

    def list_posts(self, limit: int = 50) -> list[PostRecord]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM posts ORDER BY detected_at DESC, id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        return [PostRecord.from_row(r) for r in rows]

    def latest_post(self) -> PostRecord | None:
        posts = self.list_posts(limit=1)
        return posts[0] if posts else None

    # ------------------------------------------------------------------ #
    # Alertes
    # ------------------------------------------------------------------ #
    def record_alert(
        self,
        post_id: str,
        status: str = "sent",
        channel: str = "telegram",
        latency_ms: int | None = None,
        message: str | None = None,
        sent_at: str | None = None,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO alerts (post_id, sent_at, channel, status, latency_ms, message)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (post_id, sent_at or utcnow(), channel, status, latency_ms, message),
            )
            self._conn.commit()

    def list_alerts(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (int(limit),)
            ).fetchall()
        return [dict(r) for r in rows]

    def count_alerts(self, status: str | None = None) -> int:
        with self._lock:
            if status:
                row = self._conn.execute(
                    "SELECT COUNT(*) AS n FROM alerts WHERE status = ?", (status,)
                ).fetchone()
            else:
                row = self._conn.execute("SELECT COUNT(*) AS n FROM alerts").fetchone()
        return int(row["n"])

    def average_latency_ms(self) -> float | None:
        """Délai moyen détection → notification (en millisecondes)."""
        with self._lock:
            row = self._conn.execute(
                "SELECT AVG(latency_ms) AS v FROM alerts "
                "WHERE latency_ms IS NOT NULL AND status = 'sent'"
            ).fetchone()
        value = row["v"] if row else None
        return float(value) if value is not None else None

    # ------------------------------------------------------------------ #
    # Erreurs
    # ------------------------------------------------------------------ #
    def record_error(
        self,
        message: str,
        scope: str | None = None,
        details: str | dict[str, Any] | None = None,
        occurred_at: str | None = None,
    ) -> None:
        if isinstance(details, dict):
            details = json.dumps(details, ensure_ascii=False)
        with self._lock:
            self._conn.execute(
                "INSERT INTO errors (occurred_at, scope, message, details) VALUES (?, ?, ?, ?)",
                (occurred_at or utcnow(), scope, message, details),
            )
            self._conn.commit()

    def list_errors(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM errors ORDER BY id DESC LIMIT ?", (int(limit),)
            ).fetchall()
        return [dict(r) for r in rows]

    def count_errors(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM errors").fetchone()
        return int(row["n"])

    # ------------------------------------------------------------------ #
    # Métadonnées (état du système, reprise)
    # ------------------------------------------------------------------ #
    def set_meta(self, key: str, value: Any) -> None:
        payload = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO meta (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, payload),
            )
            self._conn.commit()

    def get_meta(self, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        raw = row["value"]
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            return raw

    def meta_items(self) -> dict[str, Any]:
        with self._lock:
            rows = self._conn.execute("SELECT key, value FROM meta").fetchall()
        out: dict[str, Any] = {}
        for row in rows:
            try:
                out[row["key"]] = json.loads(row["value"])
            except (TypeError, ValueError):
                out[row["key"]] = row["value"]
        return out

    # ------------------------------------------------------------------ #
    # Import / export (restauration de l'historique — section 5)
    # ------------------------------------------------------------------ #
    def export_posts(self) -> list[dict[str, Any]]:
        return [p.to_dict() for p in self.list_posts(limit=1_000_000)]

    def import_posts(self, records: Iterable[dict[str, Any]]) -> int:
        """Importe des publications (ignore les doublons). Retourne le nombre ajouté."""
        added = 0
        for rec in records:
            if self.insert_post(
                post_id=rec.get("post_id", ""),
                message=rec.get("message"),
                permalink=rec.get("permalink"),
                created_time=rec.get("created_time"),
                source=rec.get("source"),
                detected_at=rec.get("detected_at"),
            ):
                added += 1
        return added

    def known_post_ids(self) -> set[str]:
        with self._lock:
            rows = self._conn.execute("SELECT post_id FROM posts").fetchall()
        return {r["post_id"] for r in rows}

    def execute(self, sql: str, params: Sequence[Any] = ()) -> list[sqlite3.Row]:
        """Exécution utilitaire (tests, migrations, PRAGMA).

        Retourne les lignes pour les requêtes en retour (SELECT, PRAGMA…),
        sinon une liste vide après commit.
        """
        with self._lock:
            cur = self._conn.execute(sql, params)
            upper = sql.strip().upper()
            if upper.startswith("SELECT") or upper.startswith("PRAGMA") or cur.description:
                rows = cur.fetchall()
                return list(rows)
            self._conn.commit()
            return []
