"""Tests du module de réaction (section 3.3)."""

from __future__ import annotations

import pytest

from src.comment_manager import CommentDraft, CommentManager
from src.config import Config, ConfigError
from src.post_detector import NewPost
from tests.test_monitor import FakeResponse, FakeSession


@pytest.fixture
def post():
    return NewPost(
        post_id="100093998385846_123",
        permalink="https://www.facebook.com/100093998385846/posts/123",
        message="Concours !",
    )


@pytest.fixture
def manager(tmp_db, basic_config):
    return CommentManager(basic_config, db=tmp_db)


# --------------------------------------------------------------------------- #
# Préparation
# --------------------------------------------------------------------------- #
def test_prepare_uses_default_comment(manager, post):
    draft = manager.prepare(post)
    assert draft.text == manager.config.default_comment  # "Je participe !"
    assert draft.post_id == post.post_id
    assert draft.permalink == post.permalink
    assert draft.status == "draft"


def test_prepare_custom_text(manager, post):
    draft = manager.prepare(post, custom_text="Bravo pour ce concours !")
    assert draft.text == "Bravo pour ce concours !"


def test_prepare_accepts_dict(manager):
    draft = manager.prepare(
        {"post_id": "abc", "permalink": "https://x/abc"}, custom_text="ok"
    )
    assert draft.post_id == "abc"


def test_prepare_without_text_raises(tmp_db):
    cfg = Config(default_comment="")
    m = CommentManager(cfg, db=tmp_db)
    with pytest.raises(ConfigError):
        m.prepare({"post_id": "1", "permalink": "https://x/1"})


def test_prepare_without_post_id_raises(manager):
    with pytest.raises(ValueError):
        manager.prepare({"permalink": "https://x"})


def test_prepare_persists_draft(manager, post):
    manager.prepare(post)
    saved = manager.db.get_meta(f"comment_draft:{post.post_id}")
    assert saved["text"] == manager.config.default_comment


# --------------------------------------------------------------------------- #
# Validation humaine (section 3.3)
# --------------------------------------------------------------------------- #
def test_approve_and_reject(manager, post):
    draft = manager.prepare(post)
    manager.approve(draft)
    assert draft.status == "approved"

    manager.reject(draft)
    assert draft.status == "rejected"
    assert manager.list_drafts("rejected") == [draft]


def test_list_drafts_filters_status(manager, post):
    d1 = manager.prepare(post)
    d2 = manager.prepare({"post_id": "2", "permalink": "https://x/2"}, custom_text="x")
    manager.approve(d1)
    assert manager.list_drafts("approved") == [d1]
    assert len(manager.list_drafts()) == 2


# --------------------------------------------------------------------------- #
# Ouverture rapide (section 3.3)
# --------------------------------------------------------------------------- #
def test_open_post_returns_false_without_browser(manager, monkeypatch):
    """Environnement sans GUI (Colab/serveur) : retourne False, pas d'erreur."""
    monkeypatch.setattr(
        "src.comment_manager.webbrowser.open", lambda *a, **k: False
    )
    assert manager.open_post("https://x/1") is False


def test_open_post_empty_permalink(manager):
    assert manager.open_post("") is False


def test_open_post_calls_browser(manager, monkeypatch):
    opened = []
    monkeypatch.setattr(
        "src.comment_manager.webbrowser.open",
        lambda url, new=2: opened.append(url) or True,
    )
    assert manager.open_post("https://x/1") is True
    assert opened == ["https://x/1"]


def test_open_and_prepare(manager, post, monkeypatch):
    opened = []
    monkeypatch.setattr(
        "src.comment_manager.webbrowser.open",
        lambda url, new=2: opened.append(url) or True,
    )
    draft = manager.open_and_prepare(post)
    assert opened == [post.permalink]
    assert draft.status == "approved"


# --------------------------------------------------------------------------- #
# Publication
# --------------------------------------------------------------------------- #
def test_publish_manual_opens_browser(manager, post, monkeypatch):
    opened = []
    monkeypatch.setattr(
        "src.comment_manager.webbrowser.open",
        lambda url, new=2: opened.append(url) or True,
    )
    draft = manager.prepare(post)
    manager.approve(draft)
    result = manager.publish(draft)
    assert result.status == "posted"
    assert result.method == "manual"
    assert opened == [post.permalink]


def test_publish_requires_valid_status(manager, post):
    draft = manager.prepare(post)
    draft.status = "posted"
    with pytest.raises(ValueError):
        manager.publish(draft)


def test_publish_via_api_success(manager, post):
    session = FakeSession(default=FakeResponse({"id": "comment_1", "message": "ok"}))
    draft = manager.prepare(post)
    manager.approve(draft)
    result = manager.publish(draft, via_api=True, session=session)
    assert result.status == "posted"
    assert result.method == "api"
    call = session.calls[-1]
    assert call["method"] == "POST"
    assert call["data"]["message"] == draft.text


def test_publish_via_api_refusal_marks_failed(manager, post):
    session = FakeSession(
        default=FakeResponse(
            {"error": {"message": "Permission denied", "code": 200}},
            status_code=403,
        )
    )
    draft = manager.prepare(post)
    manager.approve(draft)
    with pytest.raises(RuntimeError, match="Permission denied"):
        manager.publish(draft, via_api=True, session=session)
    assert draft.status == "failed"


def test_post_comment_api_requires_token(tmp_db):
    cfg = Config(meta_access_token="")
    m = CommentManager(cfg, db=tmp_db)
    with pytest.raises(ConfigError):
        m.post_comment_api("1_1", "hello")


def test_post_comment_api_url(tmp_db, basic_config):
    session = FakeSession(default=FakeResponse({"id": "c1"}))
    basic_config.post if False else None
    m = CommentManager(basic_config, db=tmp_db)
    m.post_comment_api("100093998385846_123", "hello", session=session)
    call = session.calls[-1]
    assert call["url"].endswith("/100093998385846_123/comments")
    assert call["data"]["message"] == "hello"
    assert "access_token" in call["data"]


# --------------------------------------------------------------------------- #
# Statut
# --------------------------------------------------------------------------- #
def test_comment_status(manager, post):
    manager.prepare(post)
    st = manager.status()
    assert st["drafts"] == 1
    assert st["default_comment"] == manager.config.default_comment


def test_comment_history_persisted(manager, post):
    draft = manager.prepare(post)
    manager.publish.__self__  # noqa: B018 - accès à la méthode
    manager.approve(draft)
    history = manager.db.get_meta("comment_history", [])
    assert any(h["post_id"] == post.post_id for h in history)
