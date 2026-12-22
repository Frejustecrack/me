"""Point d'entrée CLI : ``python -m src`` (+ sous-commandes).

Commandes :

- ``run``       : démarre la surveillance en boucle (Colab / VPS / local)
- ``once``      : un seul cycle de détection + notification
- ``status``    : affiche l'état du système (JSON)
- ``check``     : vérifie l'accès à la Page et la connexion Telegram
- ``dashboard`` : lance le tableau de bord Streamlit

Exemples :

    python -m src check
    python -m src run --interval 30
    python -m src status
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

# Racine du projet (pour exécution directe `python -m src`)
if __package__ in (None, ""):  # pragma: no cover
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def setup_logging(log_path: str = "logs/application.log") -> None:
    """Configure la console + fichier (section 5 — journaux d'exécution)."""
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s — %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(fmt)
    file_handler = logging.FileHandler(path, encoding="utf-8")
    file_handler.setFormatter(fmt)

    # Évite les handlers dupliqués en cas d'appels répétés
    if not root.handlers:
        root.addHandler(stream)
        root.addHandler(file_handler)


def build_components(config=None):
    """Construit (config, db, monitor, notifier, comment manager)."""
    from src.comment_manager import CommentManager
    from src.config import Config
    from src.database import Database
    from src.facebook_monitor import FacebookMonitor
    from src.notification import TelegramNotifier

    cfg = config or Config.from_colab()
    setup_logging(cfg.log_path)
    db = Database(cfg.database_path)
    monitor = FacebookMonitor(cfg, db=db)
    notifier = TelegramNotifier(cfg, db=db)
    comments = CommentManager(cfg, db=db)
    return cfg, db, monitor, notifier, comments


def notify_factory(cfg, notifier, db):
    """Callback : notifie les nouveaux posts + signale les erreurs."""

    def notify(posts, error=None):
        if error:
            notifier.notify_error(error, page_id=cfg.page_id)
            return
        for post in posts:
            notifier.notify_new_post(post)

    return notify


def cmd_run(args) -> int:
    from src.post_detector import DetectionLoop

    cfg, db, monitor, notifier, _ = build_components()
    cfg.require_meta()
    cfg.require_telegram()

    monitor.start()
    notify = notify_factory(cfg, notifier, db)
    log = logging.getLogger("fastwatch")

    if cfg.notify_on_start:
        try:
            notifier.send_message(
                "🚀 <b>FB FastWatch démarré</b>\n"
                f"📄 Page : {cfg.page_id}\n"
                f"⏱ Fréquence : {cfg.interval_seconds}s"
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("Alerte de démarrage : %s", exc)

    interval = args.interval or cfg.interval_seconds
    log.info(
        "Surveillance de la Page %s toutes les %ss — Ctrl+C pour arrêter",
        cfg.page_id, interval,
    )

    loop = DetectionLoop(
        detector=monitor.detector,
        fetch_page=monitor.fetch_posts,
        on_new_posts=notify,
        interval_seconds=interval,
        sleep_fn=time.sleep,
    )

    try:
        if args.once:
            loop.run_once()
            monitor.stop()
            return 0
        while True:
            try:
                loop.run_once()
            except Exception:  # noqa: BLE001 - on continue malgré les erreurs
                notify([], error=loop.last_error or "erreur inconnue")
            time.sleep(interval)
    except KeyboardInterrupt:
        log.info("Arrêt demandé par l'utilisateur.")
        monitor.stop()
        return 0


def cmd_once(args) -> int:
    cfg, db, monitor, notifier, _ = build_components()
    cfg.require_meta()
    notify = notify_factory(cfg, notifier, db)
    new_posts = monitor.run_cycle(notify=notify)
    print(json.dumps(
        {
            "new_posts": len(new_posts),
            "ids": [p.post_id for p in new_posts],
            "errors": monitor.last_error,
        },
        ensure_ascii=False, indent=2,
    ))
    return 0 if monitor.last_error is None else 1


def cmd_status(args) -> int:
    cfg, db, monitor, notifier, comments = build_components()
    status = monitor.status()
    status["notifications"] = notifier.status()
    status["comments"] = comments.status()
    status["config"] = cfg.redacted()
    print(json.dumps(status, ensure_ascii=False, indent=2, default=str))
    return 0


def cmd_check(args) -> int:
    cfg, db, monitor, notifier, _ = build_components()
    report: dict = {"page_id": cfg.page_id, "errors": []}

    try:
        report["facebook"] = monitor.check_access()
    except Exception as exc:  # noqa: BLE001
        report["facebook"] = {"accessible": False, "error": str(exc)}
        report["errors"].append(str(exc))

    try:
        report["telegram"] = notifier.test_connection()
    except Exception as exc:  # noqa: BLE001
        report["telegram"] = {"ok": False, "error": str(exc)}
        report["errors"].append(str(exc))

    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    return 0 if not report["errors"] else 1


def cmd_dashboard(args) -> int:  # pragma: no cover - lance un serveur
    import subprocess

    dashboard = Path(__file__).parent / "dashboard.py"
    return subprocess.call(
        [sys.executable, "-m", "streamlit", "run", str(dashboard)]
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="fastwatch",
        description="FB FastWatch — surveillance des publications Facebook",
    )
    sub = parser.add_subparsers(dest="command")

    p_run = sub.add_parser("run", help="démarrer la surveillance en boucle")
    p_run.add_argument("--interval", type=int, default=None,
                       help="fréquence en secondes (15, 30, 60…)")
    p_run.add_argument("--once", action="store_true", help="un seul cycle puis exit")
    p_run.set_defaults(func=cmd_run)

    p_once = sub.add_parser("once", help="un cycle de détection + notification")
    p_once.set_defaults(func=cmd_once)

    p_status = sub.add_parser("status", help="afficher l'état du système")
    p_status.set_defaults(func=cmd_status)

    p_check = sub.add_parser("check", help="vérifier l'accès Page + Telegram")
    p_check.set_defaults(func=cmd_check)

    p_dash = sub.add_parser("dashboard", help="lancer le tableau de bord Streamlit")
    p_dash.set_defaults(func=cmd_dashboard)

    parser.set_defaults(func=cmd_status)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
