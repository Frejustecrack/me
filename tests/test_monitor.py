"""Tests du module de surveillance Facebook (sections 2, 3.1, 4)."""

from __future__ import annotations

import pytest
import requests

from src.config import Config, ConfigError
from src.database import Database
from src.facebook_monitor import FacebookAPIError, FacebookMonitor
from src.post_detector import PostDetector


class FakeResponse:
    """Réponse HTTP factice pour simuler l'API Graph / Telegram."""

    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class FakeSession:
    """Session requests factice : route les URLs vers des réponses."""

    def __init__(self, routes=None, default=None):
        self.routes = routes or {}
        self.default = default
        self.calls: list[dict] = []

    def get(self, url, params=None, timeout=None):
        self.calls.append({"method": "GET", "url": url, "params": params or {}})
        for prefix, response in self.routes.items():
            if url.startswith(prefix):
                if isinstance(response, Exception):
                    raise response
                return response
        return self._fallback("GET", url)

    def _fallback(self, method, url):
        if self.default is None:
            raise AssertionError(f"Route {method} inconnue : {url}")
        if isinstance(self.default, Exception):
            raise self.default
        return self.default

    def post(self, url, json=None, data=None, timeout=None):
        self.calls.append({"method": "POST", "url": url, "json": json, "data": data})
        for prefix, response in self.routes.items():
            if url.startswith(prefix):
                if isinstance(response, Exception):
                    raise response
                return response
        return self._fallback("POST", url)


@pytest.fixture
def monitor(tmp_db, basic_config, sample_post):
    basic_config.database_path = ":memory:"
    session = FakeSession(
        default=FakeResponse({"data": [sample_post]})
    )
    return FacebookMonitor(basic_config, db=tmp_db, session=session)


# --------------------------------------------------------------------------- #
# Accès à la Page (section 2 : vérifier l'accès avant développement)
# --------------------------------------------------------------------------- #
def test_check_access_success(monitor, sample_post):
    info_route = FakeResponse(
        {"id": "100093998385846", "name": "Ma Page", "link": "https://facebook.com/x"}
    )
    # Route la plus longue d'abord : le préfixe racine ne doit pas intercepter
    # l'URL des publications (…/posts).
    monitor.session.routes[monitor.config.graph_page_posts_url] = FakeResponse(
        {"data": [sample_post]}
    )
    monitor.session.routes[monitor.config.graph_base_url] = info_route

    result = monitor.check_access()
    assert result["accessible"] is True
    assert result["page"]["name"] == "Ma Page"
    assert result["sample_post_count"] == 1


def test_fetch_posts_uses_posts_endpoint(monitor, sample_post):
    posts = monitor.fetch_posts(limit=3)
    assert len(posts) == 1
    assert posts[0]["id"] == sample_post["id"]
    call = monitor.session.calls[-1]
    assert call["url"].endswith("/posts")
    assert call["params"]["limit"] == 3
    assert "access_token" in call["params"]


def test_fetch_posts_falls_back_to_feed(basic_config, tmp_db, sample_post):
    """Si /posts échoue, on tente /feed (couvre photos/vidéos)."""
    posts_url = basic_config.graph_page_posts_url
    feed_url = basic_config.graph_page_feed_url
    session = FakeSession(
        routes={
            posts_url: FakeResponse({"error": {"message": "unsupported", "code": 100}},
                                    status_code=400),
            feed_url: FakeResponse({"data": [sample_post]}),
        }
    )
    monitor = FacebookMonitor(basic_config, db=tmp_db, session=session)
    posts = monitor.fetch_posts()
    assert len(posts) == 1
    assert posts[0]["id"] == sample_post["id"]


def test_fetch_posts_raises_when_all_fail(basic_config, tmp_db):
    session = FakeSession(
        default=FakeResponse({"error": {"message": "nope", "code": 10}}, status_code=400)
    )
    monitor = FacebookMonitor(basic_config, db=tmp_db, session=session)
    with pytest.raises(FacebookAPIError):
        monitor.fetch_posts()


def test_missing_token_raises_config_error(tmp_db):
    cfg = Config(meta_access_token="", page_id="1")
    monitor = FacebookMonitor(cfg, db=tmp_db, session=FakeSession())
    with pytest.raises(ConfigError):
        monitor.fetch_posts()


def test_non_json_response_raises(basic_config, tmp_db):
    # Comportement identique à requests : response.json() lève ValueError
    # sur une réponse non-JSON, et non la session elle-même.
    class NonJsonResponse:
        status_code = 200

        def json(self):
            raise ValueError("not json")

    session = FakeSession(default=NonJsonResponse())
    monitor = FacebookMonitor(basic_config, db=tmp_db, session=session)
    with pytest.raises(FacebookAPIError, match="non-JSON"):
        monitor.fetch_posts()


def test_network_error_propagates(basic_config, tmp_db):
    session = FakeSession(default=requests.ConnectionError("down"))
    monitor = FacebookMonitor(basic_config, db=tmp_db, session=session)
    with pytest.raises(requests.RequestException):
        monitor.fetch_posts()


# --------------------------------------------------------------------------- #
# Polling + détection
# --------------------------------------------------------------------------- #
def test_poll_detects_new_post(monitor, sample_post):
    new = monitor.poll()
    assert len(new) == 1
    assert new[0].post_id == sample_post["id"]
    assert monitor.poll_count == 1
    assert monitor.last_poll_at is not None
    assert monitor.db.has_post(sample_post["id"])


def test_poll_second_time_no_duplicates(monitor, sample_post):
    monitor.poll()
    assert monitor.poll() == []
    assert monitor.db.count_posts() == 1


def test_run_cycle_with_notify(monitor, sample_post):
    notified = []

    def notify(posts, error=None):
        # Comme TelegramNotifier : journalise l'alerte envoyée
        for p in posts:
            monitor.db.record_alert(p.post_id, status="sent", latency_ms=10)
        notified.extend(posts)

    new = monitor.run_cycle(notify=notify)
    assert len(new) == 1
    assert len(notified) == 1
    alerts = monitor.db.list_alerts()
    assert alerts and alerts[0]["status"] == "sent"


def test_run_cycle_records_api_error(basic_config, tmp_db, sample_post):
    """Erreurs de surveillance signalées (section 3.2)."""
    session = FakeSession(
        default=FakeResponse({"error": {"message": "boom", "code": 1}},
                             status_code=500)
    )
    monitor = FacebookMonitor(basic_config, db=tmp_db, session=session)

    errors_notified = []

    def notify(posts, error=None):
        if error:
            errors_notified.append(error)

    result = monitor.run_cycle(notify=notify)
    assert result == []
    assert monitor.last_error is not None
    assert tmp_db.count_errors() >= 1
    assert errors_notified  # l'erreur a été transmise


def test_run_cycle_swallows_error_without_notify(basic_config, tmp_db):
    session = FakeSession(
        default=FakeResponse({"error": {"message": "x"}}, status_code=500)
    )
    monitor = FacebookMonitor(basic_config, db=tmp_db, session=session)
    assert monitor.run_cycle() == []  # ne lève pas


# --------------------------------------------------------------------------- #
# Webhooks officiels (section 6)
# --------------------------------------------------------------------------- #
def test_handle_webhook_detects_post(monitor):
    payload = {
        "entry": [
            {
                "id": "100093998385846",
                "changes": [
                    {
                        "field": "feed",
                        "value": {
                            "post_id": "100093998385846_555",
                            "message": "Via webhook",
                            "created_time": "2026-12-22T12:00:00+0000",
                        },
                    }
                ],
            }
        ]
    }
    new = monitor.handle_webhook(payload)
    assert len(new) == 1
    assert new[0].post_id == "100093998385846_555"
    assert new[0].source == "webhook"


def test_handle_webhook_duplicate_ignored(monitor):
    payload = {
        "entry": [
            {
                "id": "x",
                "changes": [{"field": "feed", "value": {"post_id": "p1"}}],
            }
        ]
    }
    assert len(monitor.handle_webhook(payload)) == 1
    assert monitor.handle_webhook(payload) == []


def test_handle_webhook_ignores_malformed(monitor):
    assert monitor.handle_webhook({}) == []
    assert monitor.handle_webhook({"entry": ["bad", None]}) == []
    assert monitor.handle_webhook({"entry": [{"changes": [{"field": "x"}]}]}) == []


# --------------------------------------------------------------------------- #
# Démarrage / arrêt / état (section 3.4)
# --------------------------------------------------------------------------- #
def test_start_stop_persists_state(monitor):
    monitor.start()
    assert monitor.running is True
    assert monitor.db.get_meta("monitor_state") == "active"

    monitor.stop()
    assert monitor.running is False
    assert monitor.db.get_meta("monitor_state") == "stopped"


def test_status_shape(monitor, sample_post):
    monitor.poll()
    status = monitor.status()
    assert set(status) >= {
        "running", "page_id", "page_url", "interval_seconds",
        "last_poll_at", "last_error", "poll_count",
        "posts_detected", "alerts_sent", "errors", "average_latency_ms",
    }
    assert status["posts_detected"] == 1
    assert status["page_id"] == monitor.config.page_id
