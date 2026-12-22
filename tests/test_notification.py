"""Tests du module de notification Telegram (section 3.2)."""

from __future__ import annotations

import pytest

from src.config import Config, ConfigError
from src.database import Database
from src.notification import (
    TelegramNotifier,
    format_error_alert,
    format_post_alert,
)
from src.post_detector import NewPost
from tests.test_monitor import FakeResponse, FakeSession


@pytest.fixture
def post():
    return NewPost(
        post_id="100093998385846_123",
        permalink="https://www.facebook.com/100093998385846/posts/123",
        message="Nouveau concours !",
        created_time="2026-12-22T10:00:00+0000",
        detected_at="2026-12-22T10:00:05+0000",
    )


@pytest.fixture
def notifier(tmp_db, basic_config):
    session = FakeSession(default=FakeResponse({"ok": True, "result": {"message_id": 1}}))
    return TelegramNotifier(basic_config, db=tmp_db, session=session)


# --------------------------------------------------------------------------- #
# Formatage des alertes
# --------------------------------------------------------------------------- #
def test_format_post_alert_contains_key_info(post):
    text = format_post_alert(post, page_name="Ma Page")
    assert "Nouvelle publication détectée" in text
    assert "Ma Page" in text
    assert post.permalink in text           # lien direct
    assert post.detected_at in text         # heure de détection
    assert "Nouveau concours" in text


def test_format_post_alert_escapes_html():
    post = NewPost(
        post_id="1_1",
        permalink="https://x/1",
        message="<script>alert(1)</script>",
    )
    text = format_post_alert(post)
    assert "<script>" not in text
    assert "&lt;script&gt;" in text


def test_format_post_alert_without_message():
    post = NewPost(post_id="1_1", permalink="")
    text = format_post_alert(post)
    assert "Ouvrir la publication" not in text


def test_format_error_alert():
    text = format_error_alert("API 500", page_id="999")
    assert "Erreur de surveillance" in text
    assert "API 500" in text
    assert "999" in text


# --------------------------------------------------------------------------- #
# Envoi
# --------------------------------------------------------------------------- #
def test_send_message_success(notifier):
    data = notifier.send_message("hello")
    assert data["ok"] is True
    assert notifier.sent_count == 1


def test_send_message_payload(notifier):
    notifier.send_message("hello")
    call = notifier.session.calls[-1]
    assert call["method"] == "POST"
    assert call["json"]["chat_id"] == notifier.config.telegram_chat_id
    assert call["json"]["text"] == "hello"
    assert "/sendMessage" in call["url"]


def test_notify_new_post_records_alert(notifier, post):
    assert notifier.notify_new_post(post, latency_ms=150) is True
    alerts = notifier.db.list_alerts()
    assert len(alerts) == 1
    assert alerts[0]["status"] == "sent"
    assert alerts[0]["latency_ms"] == 150
    assert alerts[0]["post_id"] == post.post_id


def test_notify_without_chat_id_raises(tmp_db):
    cfg = Config(telegram_bot_token="t", telegram_chat_id="")
    n = TelegramNotifier(cfg, db=tmp_db, session=FakeSession())
    with pytest.raises(ConfigError):
        n.send_message("x")


def test_notify_without_token_raises(tmp_db):
    cfg = Config(telegram_bot_token="", telegram_chat_id="1")
    n = TelegramNotifier(cfg, db=tmp_db, session=FakeSession())
    with pytest.raises(ConfigError):
        n.send_message("x")


def test_telegram_refusal_raises_and_records(tmp_db, basic_config, post):
    session = FakeSession(
        default=FakeResponse(
            {"ok": False, "description": "chat not found"}, status_code=400
        )
    )
    n = TelegramNotifier(basic_config, db=tmp_db, session=session)
    with pytest.raises(RuntimeError, match="chat not found"):
        n.notify_new_post(post)

    alerts = tmp_db.list_alerts()
    assert alerts[0]["status"] == "failed"
    assert tmp_db.count_errors() == 1


def test_network_error_raises(tmp_db, basic_config, post):
    import requests as req

    session = FakeSession(default=req.ConnectionError("offline"))
    n = TelegramNotifier(basic_config, db=tmp_db, session=session)
    with pytest.raises(RuntimeError, match="injoignable"):
        n.notify_new_post(post)


def test_notify_many_counts_sent(notifier, post):
    other = NewPost(post_id="9_9", permalink="https://x/9")
    sent = notifier.notify_many([post, other])
    assert sent == 2
    assert notifier.sent_count == 2


def test_notify_many_continues_after_failure(tmp_db, basic_config, post):
    """Une erreur sur un post ne bloque pas les suivants."""
    calls = {"n": 0}

    class FlakySession(FakeSession):
        def post(self, url, json=None, data=None, timeout=None):
            calls["n"] += 1
            if calls["n"] == 1:
                raise __import__("requests").ConnectionError("x")
            return super().post(url, json=json, data=data, timeout=timeout)

    n = TelegramNotifier(
        basic_config, db=tmp_db, session=FlakySession(default=FakeResponse({"ok": True}))
    )
    other = NewPost(post_id="9_9", permalink="https://x/9")
    sent = n.notify_many([post, other])
    assert sent == 1
    assert n.failed_count == 1


# --------------------------------------------------------------------------- #
# Signalement d'erreurs (section 3.2)
# --------------------------------------------------------------------------- #
def test_notify_error_sends_when_enabled(notifier):
    assert notifier.notify_error("boom", page_id="1") is True
    call = notifier.session.calls[-1]
    assert "Erreur de surveillance" in call["json"]["text"]


def test_notify_error_skipped_when_disabled(tmp_db, basic_config):
    basic_config.send_errors = False
    n = TelegramNotifier(basic_config, db=tmp_db, session=FakeSession())
    assert n.notify_error("boom") is False
    assert n.session.calls == []


# --------------------------------------------------------------------------- #
# Test de connexion
# --------------------------------------------------------------------------- #
def test_test_connection_ok(notifier):
    notifier.session.routes = {}
    notifier.session.default = FakeResponse(
        {"ok": True, "result": {"id": 1, "is_bot": True, "username": "fastwatch_bot"}}
    )
    result = notifier.test_connection()
    assert result["username"] == "fastwatch_bot"


def test_test_connection_invalid_token(tmp_db, basic_config):
    session = FakeSession(
        default=FakeResponse({"ok": False, "description": "Unauthorized"},
                             status_code=401)
    )
    n = TelegramNotifier(basic_config, db=tmp_db, session=session)
    with pytest.raises(RuntimeError, match="invalide"):
        n.test_connection()


def test_status(notifier):
    notifier.sent_count = 3
    status = notifier.status()
    assert status["configured"] is True
    assert status["sent_count"] == 3
    assert status["chat_id"] == notifier.config.telegram_chat_id
