"""Tests d'intégration de bout en bout (critères de réussite §10).

Chaîne complète sans réseau réel :

    Facebook API (factice) → surveillance → détection → SQLite → Telegram (factice)
"""

from __future__ import annotations

import json

import pytest

from src.comment_manager import CommentManager
from src.config import Config
from src.database import Database
from src.facebook_monitor import FacebookMonitor
from src.notification import TelegramNotifier
from src.post_detector import DetectionLoop
from tests.test_monitor import FakeResponse, FakeSession


@pytest.fixture
def env(tmp_path):
    """Environnement complet : config, db, monitor, notifier, comment manager."""
    cfg = Config(
        page_id="100093998385846",
        page_url="https://web.facebook.com/profile.php?id=100093998385846",
        meta_access_token="meta-token-test",
        telegram_bot_token="bot-token-test",
        telegram_chat_id="4242",
        interval_seconds=30,
        database_path=str(tmp_path / "history.db"),
        default_comment="Je participe !",
        log_path=str(tmp_path / "app.log"),
    )
    db = Database(cfg.database_path)
    yield cfg, db
    db.close()


def make_post(post_id: str, message: str = "Concours !") -> dict:
    return {
        "id": post_id,
        "message": message,
        "created_time": "2026-12-22T10:00:00+0000",
        "permalink_url": f"https://www.facebook.com/{post_id.replace('_', '/posts/')}",
    }


class Pipeline:
    """Chaîne moniteur → notification, avec sessions factices."""

    def __init__(self, cfg, db, posts: list[dict]):
        self.fb_session = FakeSession(default=FakeResponse({"data": posts}))
        self.tg_session = FakeSession(
            default=FakeResponse({"ok": True, "result": {"message_id": 1}})
        )
        self.monitor = FacebookMonitor(cfg, db=db, session=self.fb_session)
        self.notifier = TelegramNotifier(cfg, db=db, session=self.tg_session)
        self.errors: list[str] = []

        def notify(posts, error=None):
            if error:
                self.errors.append(error)
                self.notifier.notify_error(error, page_id=cfg.page_id)
                return
            for p in posts:
                self.notifier.notify_new_post(p, latency_ms=42)

        self.notify = notify

    @property
    def telegram_texts(self) -> list[str]:
        return [
            c["json"]["text"]
            for c in self.tg_session.calls
            if c["method"] == "POST"
        ]


# --------------------------------------------------------------------------- #
# Critère 1 : surveillance avec accès autorisé
# --------------------------------------------------------------------------- #
def test_full_cycle_detects_and_notifies(env):
    cfg, db = env
    post = make_post("100093998385846_111")
    pipe = Pipeline(cfg, db, [post])

    new = pipe.monitor.run_cycle(notify=pipe.notify)

    assert len(new) == 1
    assert db.has_post(post["id"])
    assert len(pipe.telegram_texts) == 1
    assert post["permalink_url"] in pipe.telegram_texts[0]


# --------------------------------------------------------------------------- #
# Critère 3 : notification contient le lien + heure
# --------------------------------------------------------------------------- #
def test_notification_contains_link_and_time(env):
    cfg, db = env
    post = make_post("100093998385846_222")
    pipe = Pipeline(cfg, db, [post])

    pipe.monitor.run_cycle(notify=pipe.notify)
    text = pipe.telegram_texts[0]

    assert post["permalink_url"] in text
    assert "Détectée le" in text
    assert "Nouvelle publication détectée" in text


# --------------------------------------------------------------------------- #
# Critère 4 : pas de notifications répétées
# --------------------------------------------------------------------------- #
def test_no_duplicate_notifications_across_cycles(env):
    cfg, db = env
    post = make_post("100093998385846_333")
    pipe = Pipeline(cfg, db, [post])

    for _ in range(5):
        pipe.monitor.run_cycle(notify=pipe.notify)

    assert len(pipe.telegram_texts) == 1
    assert db.count_posts() == 1
    assert db.count_alerts("sent") == 1


# --------------------------------------------------------------------------- #
# Critère 5 : historique conservé
# --------------------------------------------------------------------------- #
def test_history_survives_restart(env, tmp_path):
    cfg, db = env
    post = make_post("100093998385846_444")
    pipe = Pipeline(cfg, db, [post])
    pipe.monitor.run_cycle(notify=pipe.notify)
    db.close()

    # « Redémarrage » : nouvelle base sur le même fichier
    db2 = Database(cfg.database_path)
    try:
        assert db2.count_posts() == 1
        pipe2 = Pipeline(cfg, db2, [post])
        # Reprise : pas de re-détection, pas de re-notification
        new = pipe2.monitor.run_cycle(notify=pipe2.notify)
        assert new == []
        assert pipe2.telegram_texts == []
    finally:
        db2.close()


# --------------------------------------------------------------------------- #
# Critère 6 : exécution « Colab » — boucle bornée, reprise, journaux
# --------------------------------------------------------------------------- #
def test_colab_style_bounded_loop(env):
    """Simule une session Colab : 3 cycles puis interruption."""
    cfg, db = env
    post = make_post("100093998385846_555")
    pipe = Pipeline(cfg, db, [post])

    loop = DetectionLoop(
        detector=pipe.monitor.detector,
        fetch_page=pipe.monitor.fetch_posts,
        on_new_posts=pipe.notify,
        interval_seconds=cfg.interval_seconds,
        max_iterations=3,
        sleep_fn=lambda _s: None,
    )
    loop.run()

    assert loop.iterations == 3
    assert len(pipe.telegram_texts) == 1  # une seule alerte sur 3 cycles


def test_colab_state_persisted_for_resume(env):
    cfg, db = env
    post = make_post("100093998385846_666")
    pipe = Pipeline(cfg, db, [post])
    pipe.monitor.start()
    pipe.monitor.run_cycle(notify=pipe.notify)
    pipe.monitor.stop()

    assert db.get_meta("monitor_state") == "stopped"
    assert db.get_meta("last_poll_at") is not None
    assert db.count_posts() == 1


# --------------------------------------------------------------------------- #
# Critère 8 : protection des informations sensibles
# --------------------------------------------------------------------------- #
def test_secrets_never_in_alerts_or_logs(env, tmp_path):
    cfg, db = env
    post = make_post("100093998385846_777")
    pipe = Pipeline(cfg, db, [post])
    pipe.monitor.run_cycle(notify=pipe.notify)

    for text in pipe.telegram_texts:
        assert cfg.meta_access_token not in text
        assert cfg.telegram_bot_token not in text
        assert cfg.telegram_chat_id not in text

    redacted = json.dumps(cfg.redacted(), ensure_ascii=False)
    assert cfg.meta_access_token not in redacted
    assert cfg.telegram_bot_token not in redacted


def test_error_alert_does_not_leak_tokens(env):
    cfg, db = env
    # Session Telegram OK, mais Facebook en erreur → alerte d'erreur
    fb = FakeSession(
        default=FakeResponse({"error": {"message": "boom"}}, status_code=500)
    )
    tg = FakeSession(default=FakeResponse({"ok": True}))
    monitor = FacebookMonitor(cfg, db=db, session=fb)
    notifier = TelegramNotifier(cfg, db=db, session=tg)

    monitor.run_cycle(notify=lambda p, error=None: notifier.notify_error(error, page_id=cfg.page_id))

    assert tg.calls, "une alerte d'erreur doit être envoyée"
    text = tg.calls[0]["json"]["text"]
    assert "Erreur de surveillance" in text
    assert cfg.meta_access_token not in text


# --------------------------------------------------------------------------- #
# Réaction : chaîne détection → commentaire préparé (validation humaine)
# --------------------------------------------------------------------------- #
def test_comment_flow_after_detection(env):
    cfg, db = env
    post = make_post("100093998385846_888")
    pipe = Pipeline(cfg, db, [post])
    new = pipe.monitor.run_cycle(notify=pipe.notify)
    assert new

    comments = CommentManager(cfg, db=db)
    draft = comments.prepare(
        {"post_id": new[0].post_id, "permalink": new[0].permalink},
        custom_text="Participe !",
    )
    assert draft.status == "draft"
    comments.approve(draft)

    # Publication manuelle : le navigateur peut être absent (Colab) → pas d'erreur
    comments.publish(draft)
    assert draft.status == "posted"
    assert draft.method == "manual"


# --------------------------------------------------------------------------- #
# Webhook → détection → notification (section 6)
# --------------------------------------------------------------------------- #
def test_webhook_to_notification(env):
    cfg, db = env
    pipe = Pipeline(cfg, db, posts=[])

    payload = {
        "entry": [{
            "id": cfg.page_id,
            "changes": [{
                "field": "feed",
                "value": {
                    "post_id": "100093998385846_999",
                    "message": "Vu via webhook",
                    "created_time": "2026-12-22T11:00:00+0000",
                },
            }],
        }]
    }
    new = pipe.monitor.handle_webhook(payload)
    assert len(new) == 1

    pipe.notify(new)
    assert pipe.telegram_texts
    assert "100093998385846/999" in pipe.telegram_texts[0] or "999" in pipe.telegram_texts[0]
