"""Tests du tableau de bord Streamlit (section 3.4).

Les fonctions de rendu sont testées avec un faux module ``st`` qui
enregistre les appels (même technique que les tests d'interface du
projet voisin) : aucun affichage réel n'est nécessaire.
"""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

import src.dashboard as dashboard

# Le module streamlit n'est pas importé au chargement de src.dashboard :
# on fournit un faux avant tout import pour que le module reste importable.
if "streamlit" not in sys.modules:
    sys.modules["streamlit"] = SimpleNamespace()  # type: ignore[assignment]


class _Ctx:
    """Supporte `with st.expander(...)` et l'attribut `.column` d'une colonne."""

    def __init__(self, column=None):
        if column is not None:
            self.column = column

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeSt:
    """Enregistre les appels Streamlit sans ouvrir de fenêtre."""

    def __init__(self):
        self.calls: list[tuple] = []
        self._last_columns: list = []

    def columns(self, spec, *args, **kwargs):
        """`st.columns(...)` — retourne des colonnes contextuelles."""
        count = len(spec) if isinstance(spec, (list, tuple)) else int(spec)
        cols = [_Ctx(column=i) for i in range(count)]
        self._last_columns = cols
        self.calls.append(("columns", (spec,), kwargs))
        return cols

    def __getattr__(self, name):
        def recorder(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            # Valeurs de retour typiques
            if name in {"tab", "tabs"}:
                return [_Ctx() for _ in range(len(args[0]))]
            if name in {"expander", "popover", "container"}:
                return _Ctx()
            if name in {"metric", "link_button", "button", "download_button"}:
                return False
            return _Ctx()

        return recorder


@pytest.fixture
def fake_st(monkeypatch):
    fake = FakeSt()
    monkeypatch.setattr(dashboard, "st", fake, raising=False)
    # Les fonctions de rendu lisent le nom global `st` du module dashboard
    monkeypatch.setitem(dashboard.__dict__, "st", fake)
    return fake


# --------------------------------------------------------------------------- #
# Chargement de la configuration
# --------------------------------------------------------------------------- #
def test_load_config_returns_config():
    cfg = dashboard.load_config()
    assert cfg is not None
    assert cfg.page_id  # jamais vide
    assert cfg.interval_seconds >= 5


def test_load_config_survives_bad_env(monkeypatch):
    """Une variable invalide ne doit pas faire échouer le dashboard."""
    monkeypatch.setenv("FB_INTERVAL", "not-a-number")
    cfg = dashboard.load_config()
    assert cfg is not None
    assert cfg.interval_seconds >= 5  # valeur par défaut


def test_load_database(tmp_path):
    cfg = dashboard.load_config()
    cfg.database_path = str(tmp_path / "d.db")
    db = dashboard.load_database(cfg)
    try:
        assert db.count_posts() == 0
    finally:
        db.close()


# --------------------------------------------------------------------------- #
# Rendus (avec faux st)
# --------------------------------------------------------------------------- #
def _db_with_data(tmp_path):
    from src.database import Database

    db = Database(tmp_path / "dash.db")
    db.insert_post(
        post_id="1_1",
        message="Hello",
        permalink="https://facebook.com/1_1",
        created_time="2026-12-22T10:00:00+0000",
    )
    db.record_alert("1_1", status="sent", latency_ms=120)
    db.record_error("API 500", scope="monitor")
    return db


def test_render_header(fake_st):
    dashboard.render_header()
    names = [c[0] for c in fake_st.calls]
    assert "title" in names


def test_render_system_state(fake_st, tmp_path):
    db = _db_with_data(tmp_path)
    try:
        cfg = dashboard.load_config()
        dashboard.render_system_state(cfg, db, {"running": True})
        metrics = [c for c in fake_st.calls if c[0] == "metric"]
        # 4 métriques : état, publications, alertes, latence
        assert len(metrics) == 4
        labels = [m[1][0] for m in metrics]
        assert "État du système" in labels
        assert any("Publications détectées" in l for l in labels)
        assert any("Délai" in l for l in labels)
        # valeur de l'état : « Actif »
        assert "Actif" in str(metrics[0][1][1])
    finally:
        db.close()


def test_render_system_state_stopped(fake_st, tmp_path):
    db = _db_with_data(tmp_path)
    try:
        cfg = dashboard.load_config()
        dashboard.render_system_state(cfg, db, {"running": False})
        metrics = [c for c in fake_st.calls if c[0] == "metric"]
        assert "Arrêté" in str(metrics[0][1][1])
    finally:
        db.close()


def test_render_monitored_page(fake_st):
    cfg = dashboard.load_config()
    dashboard.render_monitored_page(cfg)
    text = str(fake_st.calls)
    assert cfg.page_id in text
    assert str(cfg.interval_seconds) in text


def test_render_last_post_empty(fake_st, tmp_path):
    from src.database import Database

    db = Database(tmp_path / "empty.db")
    try:
        dashboard.render_last_post(db)
        assert any(c[0] == "info" for c in fake_st.calls)
    finally:
        db.close()


def test_render_last_post_with_data(fake_st, tmp_path):
    db = _db_with_data(tmp_path)
    try:
        dashboard.render_last_post(db)
        text = str(fake_st.calls)
        assert "1_1" in text
        assert "https://facebook.com/1_1" in text
        # bouton d'ouverture de la publication
        assert any(c[0] == "link_button" for c in fake_st.calls)
    finally:
        db.close()


def test_render_alert_history(fake_st, tmp_path):
    db = _db_with_data(tmp_path)
    try:
        dashboard.render_alert_history(db)
        frames = [c for c in fake_st.calls if c[0] == "dataframe"]
        assert len(frames) == 1
        rows = frames[0][1][0]
        assert rows[0]["Publication"] == "1_1"
        assert rows[0]["Statut"] == "sent"
    finally:
        db.close()


def test_render_posts_history(fake_st, tmp_path):
    db = _db_with_data(tmp_path)
    try:
        dashboard.render_posts_history(db)
        frames = [c for c in fake_st.calls if c[0] == "dataframe"]
        assert frames[0][1][0][0]["Publication"] == "1_1"
    finally:
        db.close()


def test_render_errors(fake_st, tmp_path):
    db = _db_with_data(tmp_path)
    try:
        dashboard.render_errors(db)
        frames = [c for c in fake_st.calls if c[0] == "dataframe"]
        assert frames[0][1][0][0]["Message"] == "API 500"
    finally:
        db.close()


def test_render_errors_empty(fake_st, tmp_path):
    from src.database import Database

    db = Database(tmp_path / "noerr.db")
    try:
        dashboard.render_errors(db)
        assert any(c[0] == "success" for c in fake_st.calls)
    finally:
        db.close()


def test_render_config_masks_secrets(fake_st):
    cfg = dashboard.load_config()
    cfg.meta_access_token = "SUPER_SECRET_TOKEN_123"
    dashboard.render_config(cfg)
    json_calls = [c for c in fake_st.calls if c[0] == "json"]
    assert json_calls
    payload = str(json_calls[0][1][0])
    assert "SUPER_SECRET_TOKEN_123" not in payload  # masqué
