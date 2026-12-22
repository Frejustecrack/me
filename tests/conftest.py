"""Fixtures partagées pour les tests FB FastWatch."""

from __future__ import annotations

import sys
from pathlib import Path

# S'assurer que la racine du projet est dans sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest

from src.config import Config
from src.database import Database


@pytest.fixture
def tmp_db(tmp_path):
    """Base SQLite temporaire pour chaque test."""
    db = Database(tmp_path / "history.db")
    yield db
    db.close()


@pytest.fixture
def basic_config():
    """Configuration minimale valide (sans secrets réels)."""
    return Config(
        page_id="100093998385846",
        page_url="https://web.facebook.com/profile.php?id=100093998385846",
        meta_access_token="test-meta-token",
        telegram_bot_token="test-bot-token",
        telegram_chat_id="123456",
        interval_seconds=30,
        database_path=":memory:",
        default_comment="Je participe !",
    )


@pytest.fixture
def sample_post():
    """Exemple de publication renvoyée par Graph API."""
    return {
        "id": "100093998385846_123456789",
        "message": "Nouveau concours ! Partagez vite.",
        "created_time": "2026-12-22T10:00:00+0000",
        "permalink_url": "https://www.facebook.com/100093998385846/posts/123456789",
        "from": {"name": "Page Test", "id": "100093998385846"},
        "type": "status",
    }


@pytest.fixture
def sample_posts(sample_post):
    """Plusieurs publications (dont une en double)."""
    other = dict(sample_post)
    other["id"] = "100093998385846_987654321"
    other["message"] = "Autre publication."
    other["permalink_url"] = "https://www.facebook.com/100093998385846/posts/987654321"
    return [sample_post, other, dict(sample_post)]  # le 3e est un doublon
