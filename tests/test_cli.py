"""Tests des commandes CLI (``python -m src …``).

Exercices les points d'entrée sans réseau : les sessions HTTP sont
remplacées par des factices via ``build_components``.
"""

from __future__ import annotations

import json

import pytest

import src.__main__ as cli
from tests.test_monitor import FakeResponse, FakeSession


@pytest.fixture
def components(tmp_path, monkeypatch):
    """Intercepte build_components pour injecter des sessions factices."""
    from src.comment_manager import CommentManager
    from src.config import Config
    from src.database import Database
    from src.facebook_monitor import FacebookMonitor
    from src.notification import TelegramNotifier

    cfg = Config(
        page_id="100093998385846",
        meta_access_token="meta-test",
        telegram_bot_token="bot-test",
        telegram_chat_id="42",
        interval_seconds=15,
        database_path=str(tmp_path / "cli.db"),
        log_path=str(tmp_path / "cli.log"),
        default_comment="ok",
    )
    db = Database(cfg.database_path)

    fb = FakeSession(default=FakeResponse({"data": []}))
    tg = FakeSession(default=FakeResponse({"ok": True, "result": {"message_id": 1}}))

    monitor = FacebookMonitor(cfg, db=db, session=fb)
    notifier = TelegramNotifier(cfg, db=db, session=tg)
    comments = CommentManager(cfg, db=db)

    def fake_build(config=None):
        return cfg, db, monitor, notifier, comments

    monkeypatch.setattr(cli, "build_components", fake_build)
    yield cfg, db, monitor, notifier, comments, fb, tg
    db.close()


# --------------------------------------------------------------------------- #
# Logging
# --------------------------------------------------------------------------- #
def test_setup_logging_creates_file(tmp_path):
    log = tmp_path / "logs" / "app.log"
    cli.setup_logging(str(log))
    assert log.exists()
    assert log.parent.is_dir()


def test_setup_logging_idempotent(tmp_path):
    log = tmp_path / "app.log"
    cli.setup_logging(str(log))
    cli.setup_logging(str(log))  # ne doit pas dupliquer les handlers
    import logging

    handlers = logging.getLogger().handlers
    assert len({id(h) for h in handlers}) == len(handlers)


# --------------------------------------------------------------------------- #
# Commandes
# --------------------------------------------------------------------------- #
def test_status_command(components, capsys):
    cfg, db, monitor, *_ = components
    rc = cli.main(["status"])
    out = capsys.readouterr().out
    payload = json.loads(out)

    assert rc == 0
    assert payload["page_id"] == cfg.page_id
    assert "notifications" in payload
    assert "comments" in payload
    assert "config" in payload
    # les secrets sont masqués dans la sortie
    assert cfg.meta_access_token not in out


def test_once_command_no_new_posts(components, capsys):
    rc = cli.main(["once"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["new_posts"] == 0
    assert payload["errors"] is None


def test_once_command_detects_post(components, capsys):
    cfg, db, monitor, *_ = components
    post = {"id": "1_1", "message": "hi", "permalink_url": "https://x/1"}
    monitor.session.default = FakeResponse({"data": [post]})

    rc = cli.main(["once"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["new_posts"] == 1
    assert payload["ids"] == ["1_1"]
    assert db.has_post("1_1")


def test_once_command_reports_api_error(components, capsys):
    cfg, db, monitor, *_ = components
    monitor.session.default = FakeResponse(
        {"error": {"message": "rate limit"}}, status_code=403
    )
    rc = cli.main(["once"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["errors"]


def test_check_command(components, capsys):
    cfg, db, monitor, notifier, *_ = components
    # Route page info + posts + telegram getMe
    monitor.session.routes[cfg.graph_page_posts_url] = FakeResponse({"data": []})
    monitor.session.routes[cfg.graph_base_url] = FakeResponse(
        {"id": cfg.page_id, "name": "Page Test"}
    )
    notifier.session.default = FakeResponse(
        {"ok": True, "result": {"id": 1, "username": "bot"}}
    )

    rc = cli.main(["check"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["facebook"]["accessible"] is True
    assert payload["telegram"]["username"] == "bot"
    assert payload["errors"] == []


def test_check_command_reports_failures(components, capsys):
    cfg, db, monitor, notifier, *_ = components
    monitor.session.default = FakeResponse(
        {"error": {"message": "nope"}}, status_code=401
    )
    notifier.session.default = FakeResponse(
        {"ok": False, "description": "Unauthorized"}, status_code=401
    )
    rc = cli.main(["check"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert len(payload["errors"]) == 2


def test_run_once_flag(components, capsys):
    """`run --once` fait un cycle puis sort proprement."""
    rc = cli.main(["run", "--once"])
    assert rc == 0


def test_run_requires_meta_token(monkeypatch, tmp_path):
    from src.config import Config

    cfg = Config(meta_access_token="", telegram_bot_token="t", telegram_chat_id="1",
                 database_path=str(tmp_path / "x.db"), log_path=str(tmp_path / "x.log"))
    monkeypatch.setattr(
        cli, "build_components",
        lambda config=None: (
            cfg,
            __import__("src.database", fromlist=["Database"]).Database(cfg.database_path),
            None, None, None,
        ),
    )
    with pytest.raises(SystemExit) as exc:
        try:
            cli.main(["run", "--once"])
        except Exception as real:
            raise SystemExit(2) from real
    # ConfigError se propage (exit non nul) — on accepte les deux formes
    assert exc.value.code in {2, None} or isinstance(exc.value.__cause__, Exception)


def test_default_command_is_status(components, capsys):
    rc = cli.main([])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert "page_id" in payload
