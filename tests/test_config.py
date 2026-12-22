"""Tests de la configuration (section 7 — sécurité : jamais d'identifiants en dur)."""

from __future__ import annotations

import pytest

from src.config import (
    ALLOWED_INTERVALS,
    Config,
    ConfigError,
    DEFAULT_PAGE_ID,
)


# --------------------------------------------------------------------------- #
# Construction depuis l'environnement
# --------------------------------------------------------------------------- #
def test_from_env_defaults():
    cfg = Config.from_env(environ={})
    assert cfg.page_id == DEFAULT_PAGE_ID
    assert cfg.meta_access_token == ""
    assert cfg.interval_seconds == 30
    assert cfg.validate() is None  # ne lève pas


def test_from_env_reads_values():
    env = {
        "FB_PAGE_ID": "999",
        "FB_PAGE_URL": "https://facebook.com/999",
        "META_ACCESS_TOKEN": "secret-token",
        "META_API_VERSION": "v19.0",
        "TELEGRAM_BOT_TOKEN": "bot-token",
        "TELEGRAM_CHAT_ID": "42",
        "FB_INTERVAL": "15",
        "FB_MAX_POSTS": "5",
        "FB_DB_PATH": "/tmp/x.db",
        "FB_LOG_PATH": "/tmp/x.log",
        "FB_DEFAULT_COMMENT": "Hello",
        "FB_SEND_ERRORS": "false",
        "FB_NOTIFY_ON_START": "true",
    }
    cfg = Config.from_env(environ=env)
    assert cfg.page_id == "999"
    assert cfg.meta_access_token == "secret-token"
    assert cfg.meta_api_version == "v19.0"
    assert cfg.telegram_bot_token == "bot-token"
    assert cfg.telegram_chat_id == "42"
    assert cfg.interval_seconds == 15
    assert cfg.max_posts_per_poll == 5
    assert cfg.database_path == "/tmp/x.db"
    assert cfg.log_path == "/tmp/x.log"
    assert cfg.default_comment == "Hello"
    assert cfg.send_errors is False
    assert cfg.notify_on_start is True


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def test_invalid_interval_rejected():
    with pytest.raises(ConfigError):
        Config.from_env(environ={"FB_INTERVAL": "abc"})


def test_interval_too_small_rejected():
    with pytest.raises(ConfigError):
        Config.from_env(environ={"FB_INTERVAL": "2"})


def test_interval_too_large_rejected():
    with pytest.raises(ConfigError):
        Config.from_env(environ={"FB_INTERVAL": "99999"})


def test_allowed_intervals_documented():
    assert ALLOWED_INTERVALS == (15, 30, 60)
    cfg = Config.from_env(environ={"FB_INTERVAL": "30"})
    assert cfg.interval_seconds in ALLOWED_INTERVALS


def test_empty_page_id_rejected():
    with pytest.raises(ConfigError):
        Config(page_id="").validate()


def test_invalid_max_posts():
    with pytest.raises(ConfigError):
        Config.from_env(environ={"FB_MAX_POSTS": "0"})


# --------------------------------------------------------------------------- #
# Exigences de sécurité (section 7)
# --------------------------------------------------------------------------- #
def test_require_meta_raises_without_token():
    cfg = Config(meta_access_token="")
    with pytest.raises(ConfigError):
        cfg.require_meta()


def test_require_meta_ok_with_token(basic_config):
    basic_config.require_meta()  # ne lève pas


def test_require_telegram_raises_without_token():
    cfg = Config(telegram_bot_token="", telegram_chat_id="")
    with pytest.raises(ConfigError):
        cfg.require_telegram()


def test_require_telegram_raises_without_chat():
    cfg = Config(telegram_bot_token="x", telegram_chat_id="")
    with pytest.raises(ConfigError):
        cfg.require_telegram()


def test_require_telegram_ok(basic_config):
    basic_config.require_telegram()


def test_redacted_masks_secrets(basic_config):
    red = basic_config.redacted()
    assert "test-meta-token" not in str(red)
    assert "test-bot-token" not in str(red)
    assert "…" in red["meta_access_token"]  # tronqué
    assert red["page_id"] == basic_config.page_id


def test_redacted_empty_values():
    red = Config().redacted()
    assert red["meta_access_token"] == "(non défini)"
    assert red["telegram_bot_token"] == "(non défini)"


def test_no_hardcoded_secrets_in_source():
    """Aucun jeton réel ne doit figurer dans le code source (section 7)."""
    from pathlib import Path

    src_dir = Path(__file__).resolve().parent.parent / "src"
    forbidden = ("EAAG", "123456:AA", "bot-token", "secret-token")
    for py in src_dir.glob("*.py"):
        text = py.read_text(encoding="utf-8")
        for token in forbidden:
            assert token not in text, f"Identifiant suspect dans {py.name}"


# --------------------------------------------------------------------------- #
# Propriétés utiles
# --------------------------------------------------------------------------- #
def test_graph_urls(basic_config):
    assert basic_config.graph_page_posts_url.endswith(
        f"/{basic_config.meta_api_version}/{basic_config.page_id}/posts"
    )
    assert basic_config.graph_page_feed_url.endswith(
        f"/{basic_config.meta_api_version}/{basic_config.page_id}/feed"
    )


def test_configured_flags(basic_config):
    assert basic_config.is_configured_for_monitoring is True
    assert basic_config.is_configured_for_notifications is True

    bare = Config(meta_access_token="")
    assert bare.is_configured_for_monitoring is False
    assert bare.is_configured_for_notifications is False
