"""Tableau de bord Streamlit (section 3.4).

Affiche :

- l'état du système (actif / arrêté) ;
- la Page surveillée ;
- le nombre de publications détectées ;
- la dernière publication détectée ;
- l'historique des alertes ;
- les erreurs éventuelles ;
- le délai entre la détection et la notification.

Lancement :

    streamlit run src/dashboard.py
    # ou depuis le notebook Colab (voir notebook/FB_FastWatch_Colab.ipynb)
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path
from types import SimpleNamespace

# Permet l'exécution directe : `streamlit run src/dashboard.py`
if __package__ in (None, ""):  # pragma: no cover
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import Config, ConfigError  # noqa: E402
from src.database import Database  # noqa: E402

logger = logging.getLogger("fastwatch.dashboard")

# Point d'accès `st` : remplacé par le vrai module Streamlit dans main().
# Faux par défaut pour que les fonctions de rendu restent testables sans
# installation de Streamlit (tests unitaires).
try:  # pragma: no cover - dépend de l'environnement
    import streamlit as st  # type: ignore[no-redef]
except ImportError:  # pragma: no cover
    st = SimpleNamespace()  # type: ignore[assignment]


# --------------------------------------------------------------------------- #
# Chargement de la configuration et de l'état
# --------------------------------------------------------------------------- #
def load_config() -> Config:
    """Charge la configuration (secrets Colab si disponibles, sinon env).

    En cas de paramètre invalide, on renvoie une configuration par défaut
    pour que le dashboard reste affichable (les champs manquants sont
    signalés dans l'interface).
    """
    try:
        return Config.from_colab()
    except ConfigError as exc:
        logger.warning("Configuration Colab incomplète : %s", exc)
    try:
        return Config.from_env()
    except ConfigError as exc:
        logger.warning("Configuration environnement incomplète : %s", exc)
    cfg = Config()  # défauts : dashboard lisible, configuration à compléter
    try:
        cfg.validate()
    except ConfigError:  # pragma: no cover - défauts toujours valides
        pass
    return cfg


def load_database(config: Config) -> Database:
    return Database(config.database_path)


# --------------------------------------------------------------------------- #
# Vues
# --------------------------------------------------------------------------- #
def render_header() -> None:
    st.title("🚀 FB FastWatch — Tableau de bord")
    st.caption(
        "Agent intelligent de surveillance des publications Facebook · v1.0"
    )


def render_system_state(config: Config, db: Database, monitor_status: dict | None) -> None:
    col1, col2, col3, col4 = st.columns(4)

    running = (
        bool((monitor_status or {}).get("running"))
        or db.get_meta("monitor_state") == "active"
    )
    with col1:
        st.metric(
            "État du système",
            "✅ Actif" if running else "⏸ Arrêté",
            help="Démarré / arrêté depuis le notebook ou le CLI.",
        )
    with col2:
        st.metric("Publications détectées", db.count_posts())
    with col3:
        st.metric("Alertes envoyées", db.count_alerts("sent"))
    with col4:
        latency = db.average_latency_ms()
        st.metric(
            "Délai détection → notification",
            "—" if latency is None else f"{latency:.0f} ms",
        )


def render_monitored_page(config: Config) -> None:
    with st.expander("📄 Page surveillée", expanded=True):
        st.write(f"**Identifiant :** `{config.page_id}`")
        st.write(f"**URL :** {config.page_url}")
        st.write(f"**Fréquence :** toutes les {config.interval_seconds} s")
        st.write(f"**API Graph :** {config.meta_api_version}")

        meta_ok = bool(config.meta_access_token)
        tg_ok = config.is_configured_for_notifications
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**Jeton Meta :** {'✅ configuré' if meta_ok else '❌ manquant'}")
        with col2:
            st.write(f"**Telegram :** {'✅ configuré' if tg_ok else '❌ non configuré'}")
        if not meta_ok or not tg_ok:
            st.info(
                "Renseignez les secrets (Colab) ou les variables d'environnement "
                "— voir `.env.example` et le README."
            )


def render_last_post(db: Database) -> None:
    st.subheader("🕒 Dernière publication détectée")
    post = db.latest_post()
    if post is None:
        st.info("Aucune publication détectée pour l'instant.")
        return
    st.write(f"**ID :** `{post.post_id}`")
    st.write(f"**Détectée le :** {post.detected_at}")
    if post.created_time:
        st.write(f"**Publiée le :** {post.created_time}")
    if post.message:
        st.text_area("Message", post.message, height=120, disabled=True)
    if post.permalink:
        st.link_button("🔗 Ouvrir la publication", post.permalink)


def render_alert_history(db: Database, limit: int = 30) -> None:
    st.subheader("🔔 Historique des alertes")
    alerts = db.list_alerts(limit=limit)
    if not alerts:
        st.info("Aucune alerte envoyée.")
        return
    st.dataframe(
        [
            {
                "Envoyée le": a.get("sent_at"),
                "Publication": a.get("post_id"),
                "Canal": a.get("channel"),
                "Statut": a.get("status"),
                "Latence (ms)": a.get("latency_ms"),
                "Message": a.get("message"),
            }
            for a in alerts
        ],
        use_container_width=True,
        hide_index=True,
    )


def render_posts_history(db: Database, limit: int = 50) -> None:
    st.subheader("📚 Historique des publications")
    posts = db.list_posts(limit=limit)
    if not posts:
        st.info("Historique vide.")
        return
    st.dataframe(
        [
            {
                "Détectée le": p.detected_at,
                "Publication": p.post_id,
                "Publiée le": p.created_time or "—",
                "Extrait": (p.message or "—")[:80],
                "Lien": p.permalink,
            }
            for p in posts
        ],
        use_container_width=True,
        hide_index=True,
    )


def render_errors(db: Database, limit: int = 20) -> None:
    st.subheader("⚠️ Erreurs de surveillance")
    errors = db.list_errors(limit=limit)
    if not errors:
        st.success("Aucune erreur enregistrée.")
        return
    st.dataframe(
        [
            {
                "Horodatage": e.get("occurred_at"),
                "Portée": e.get("scope"),
                "Message": e.get("message"),
                "Détails": e.get("details"),
            }
            for e in errors
        ],
        use_container_width=True,
        hide_index=True,
    )


def render_config(config: Config) -> None:
    with st.expander("⚙️ Configuration (secrets masqués)"):
        st.json(config.redacted())


# --------------------------------------------------------------------------- #
# Point d'entrée Streamlit
# --------------------------------------------------------------------------- #
def main() -> None:  # pragma: no cover - interface graphique
    import streamlit as st_mod

    st_mod.set_page_config(
        page_title="FB FastWatch",
        page_icon="🚀",
        layout="wide",
    )
    # Rend `st` disponible pour les fonctions de rendu de ce module.
    globals()["st"] = st_mod

    config = load_config()
    db = load_database(config)
    try:
        monitor_status = db.get_meta("monitor_status") or None
        render_header()
        render_system_state(config, db, monitor_status)
        render_monitored_page(config)
        render_last_post(db)

        tab1, tab2, tab3 = st_mod.tabs(["🔔 Alertes", "📚 Publications", "⚠️ Erreurs"])
        with tab1:
            render_alert_history(db)
        with tab2:
            render_posts_history(db)
        with tab3:
            render_errors(db)

        render_config(config)

        st_mod.caption(
            "Actualisation automatique toutes les 5 s — les données proviennent "
            "de la base SQLite partagée avec le module de surveillance."
        )
        time.sleep(5)
        st_mod.rerun()
    finally:
        db.close()


if __name__ == "__main__":  # pragma: no cover
    main()
