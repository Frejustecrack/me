"""Tests de la base de données SQLite (critères de réussite 4 et 5)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src.database import Database, PostRecord, utcnow


# --------------------------------------------------------------------------- #
# Schéma / ouverture
# --------------------------------------------------------------------------- #
def test_database_creates_file(tmp_path):
    path = tmp_path / "sub" / "history.db"
    db = Database(path)
    assert path.exists()
    db.close()


def test_schema_tables_exist(tmp_db):
    tables = {
        r[0]
        for r in tmp_db.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert {"posts", "alerts", "errors", "meta"} <= tables


def test_context_manager(tmp_path):
    with Database(tmp_path / "x.db") as db:
        db.set_meta("k", "v")
    # Réouverture : les données sont là
    with Database(tmp_path / "x.db") as db2:
        assert db2.get_meta("k") == "v"


# --------------------------------------------------------------------------- #
# Publications : insert / doublons / historique
# --------------------------------------------------------------------------- #
def test_insert_and_get_post(tmp_db):
    assert tmp_db.insert_post(
        post_id="1_1",
        message="Bonjour",
        permalink="https://facebook.com/1_1",
        created_time="2026-12-22T10:00:00+0000",
        source="graph_api",
    ) is True

    record = tmp_db.get_post("1_1")
    assert isinstance(record, PostRecord)
    assert record.message == "Bonjour"
    assert record.permalink == "https://facebook.com/1_1"
    assert record.created_time == "2026-12-22T10:00:00+0000"
    assert record.detected_at


def test_duplicate_insert_returns_false(tmp_db):
    """Critère de réussite 4 : contrainte UNIQUE sur post_id."""
    assert tmp_db.insert_post(post_id="1_1") is True
    assert tmp_db.insert_post(post_id="1_1") is False
    assert tmp_db.count_posts() == 1


def test_has_post(tmp_db):
    assert tmp_db.has_post("x") is False
    tmp_db.insert_post(post_id="x")
    assert tmp_db.has_post("x") is True


def test_insert_requires_post_id(tmp_db):
    with pytest.raises(ValueError):
        tmp_db.insert_post(post_id="")


def test_count_list_latest(tmp_db):
    assert tmp_db.count_posts() == 0
    assert tmp_db.latest_post() is None

    tmp_db.insert_post(post_id="a", message="premier")
    tmp_db.insert_post(post_id="b", message="second")

    assert tmp_db.count_posts() == 2
    posts = tmp_db.list_posts(limit=10)
    assert {p.post_id for p in posts} == {"a", "b"}
    assert tmp_db.list_posts(limit=1)[0].post_id in {"a", "b"}
    assert tmp_db.latest_post().post_id in {"a", "b"}


def test_known_post_ids(tmp_db):
    tmp_db.insert_post(post_id="a")
    tmp_db.insert_post(post_id="b")
    assert tmp_db.known_post_ids() == {"a", "b"}


def test_post_record_roundtrip(tmp_db, sample_post):
    tmp_db.insert_post(
        post_id=sample_post["id"],
        message=sample_post["message"],
        permalink=sample_post["permalink_url"],
        raw=sample_post,
    )
    d = tmp_db.get_post(sample_post["id"]).to_dict()
    assert d["post_id"] == sample_post["id"]
    assert d["message"] == sample_post["message"]


# --------------------------------------------------------------------------- #
# Alertes + latence (critère de réussite 3)
# --------------------------------------------------------------------------- #
def test_record_alert_and_list(tmp_db):
    tmp_db.record_alert("1_1", status="sent", latency_ms=120)
    tmp_db.record_alert("1_2", status="failed", message="boom")

    alerts = tmp_db.list_alerts()
    assert len(alerts) == 2
    assert tmp_db.count_alerts("sent") == 1
    assert tmp_db.count_alerts("failed") == 1


def test_average_latency(tmp_db):
    assert tmp_db.average_latency_ms() is None

    tmp_db.record_alert("a", status="sent", latency_ms=100)
    tmp_db.record_alert("b", status="sent", latency_ms=300)
    tmp_db.record_alert("c", status="failed", latency_ms=999)  # exclue

    assert tmp_db.average_latency_ms() == pytest.approx(200.0)


# --------------------------------------------------------------------------- #
# Erreurs
# --------------------------------------------------------------------------- #
def test_record_and_list_errors(tmp_db):
    tmp_db.record_error("API 500", scope="monitor", details={"status": 500})
    tmp_db.record_error("timeout", scope="telegram")

    errors = tmp_db.list_errors()
    assert len(errors) == 2
    assert tmp_db.count_errors() == 2
    assert errors[0]["scope"] in {"monitor", "telegram"}


def test_error_details_dict_is_json(tmp_db):
    tmp_db.record_error("e", details={"k": "v"})
    row = tmp_db.list_errors()[0]
    assert '"k"' in row["details"]


# ------------------------------------------------------------------ #
# Métadonnées
# ------------------------------------------------------------------ #
def test_set_get_meta(tmp_db):
    tmp_db.set_meta("state", "active")
    tmp_db.set_meta("count", 3)
    tmp_db.set_meta("count", 4)  # mise à jour

    assert tmp_db.get_meta("state") == "active"
    assert tmp_db.get_meta("count") == 4
    assert tmp_db.get_meta("missing", "default") == "default"


def test_meta_items(tmp_db):
    tmp_db.set_meta("a", 1)
    tmp_db.set_meta("b", {"x": True})
    items = tmp_db.meta_items()
    assert items["a"] == 1
    assert items["b"] == {"x": True}


# ------------------------------------------------------------------ #
# Import / export (restauration Colab — section 5)
# ------------------------------------------------------------------ #
def test_export_import_posts(tmp_path):
    with Database(tmp_path / "a.db") as db1:
        db1.insert_post(post_id="a", message="A", permalink="https://x/a")
        db1.insert_post(post_id="b", message="B")
        exported = db1.export_posts()

    with Database(tmp_path / "b.db") as db2:
        added = db2.import_posts(exported)
        assert added == 2
        # Ré-import : doublons ignorés
        assert db2.import_posts(exported) == 0
        assert db2.count_posts() == 2


def test_reprise_apres_interruption(tmp_path):
    """Critère de réussite : conservation de l'historique et reprise."""
    path = tmp_path / "history.db"
    with Database(path) as db:
        db.insert_post(post_id="old_1", message="avant interruption")
        db.set_meta("monitor_state", "active")

    # « Interruption » puis redémarrage
    with Database(path) as db2:
        assert db2.count_posts() == 1
        assert db2.get_meta("monitor_state") == "active"
        # Un post déjà connu n'est pas réintroduit
        assert db2.insert_post(post_id="old_1") is False


def test_wal_mode_enabled(tmp_path):
    with Database(tmp_path / "w.db") as db:
        row = db.execute("PRAGMA journal_mode")
    assert str(row[0][0]).lower() == "wal"


def test_utcnow_format():
    stamp = utcnow()
    assert "T" in stamp
    # ISO-8601 avec fuseau
    assert "+" in stamp or stamp.endswith("Z")
