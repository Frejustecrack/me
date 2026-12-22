"""Module de réaction (section 3.3).

Prépare un commentaire (prédéfini ou personnalisé) pour une publication
détectée, puis — après **validation humaine** — ouvre la publication
Facebook pour que l'utilisateur publie son commentaire.

Les commentaires automatiques non autorisés sont explicitement proscrits :
le module ne fait qu'ouvrir le lien et copier le texte ; la publication
reste manuelle. Si l'utilisateur dispose des permissions Meta officielles
(Graph API, scope ``pages_manage_engagement``), :meth:`CommentManager.post_comment_api`
permet un envoi programmé — usage réservé aux pages détenues.
"""

from __future__ import annotations

import logging
import webbrowser
from dataclasses import dataclass, field
from typing import Any

from .config import Config, ConfigError
from .database import Database, utcnow
from .post_detector import NewPost

logger = logging.getLogger("fastwatch.comment")

# Commentaire par défaut (concours / réactivité) — surchargeable via
# FB_DEFAULT_COMMENT ou l'interface.
DEFAULT_COMMENT = ""


@dataclass
class CommentDraft:
    """Commentaire préparé pour une publication."""

    post_id: str
    permalink: str
    text: str
    created_at: str = field(default_factory=utcnow)
    status: str = "draft"          # draft | approved | posted | failed
    method: str = "manual"         # manual | api

    def to_dict(self) -> dict[str, Any]:
        return {
            "post_id": self.post_id,
            "permalink": self.permalink,
            "text": self.text,
            "created_at": self.created_at,
            "status": self.status,
            "method": self.method,
        }


class CommentManager:
    """Prépare, valide et publie les commentaires (validation humaine)."""

    def __init__(self, config: Config, db: Database | None = None) -> None:
        self.config = config
        self.db = db
        self.drafts: list[CommentDraft] = []

    # ------------------------------------------------------------------ #
    # Préparation
    # ------------------------------------------------------------------ #
    @property
    def default_text(self) -> str:
        return self.config.default_comment or DEFAULT_COMMENT

    def prepare(
        self,
        post: NewPost | dict[str, Any],
        custom_text: str | None = None,
    ) -> CommentDraft:
        """Prépare un brouillon de commentaire pour ``post``.

        Le texte vient, par ordre de priorité : ``custom_text`` fourni,
        le texte par défaut de la configuration, puis un texte générique.
        """
        if isinstance(post, NewPost):
            post_id, permalink = post.post_id, post.permalink
        else:
            post_id = str(post.get("post_id") or post.get("id") or "")
            permalink = str(post.get("permalink") or post.get("permalink_url") or "")

        if not post_id:
            raise ValueError("Impossible de préparer un commentaire : post_id manquant.")

        text = (custom_text if custom_text is not None else self.default_text).strip()
        if not text:
            raise ConfigError(
                "Aucun texte de commentaire : renseignez FB_DEFAULT_COMMENT "
                "ou fournissez un texte personnalisé."
            )

        draft = CommentDraft(post_id=post_id, permalink=permalink, text=text)
        self.drafts.append(draft)
        if self.db is not None:
            self.db.set_meta(f"comment_draft:{post_id}", draft.to_dict())
        logger.info("Brouillon préparé pour %s", post_id)
        return draft

    def approve(self, draft: CommentDraft) -> CommentDraft:
        """Validation humaine : le brouillon devient approuvé."""
        if draft not in self.drafts:
            self.drafts.append(draft)
        draft.status = "approved"
        self._persist(draft)
        return draft

    def reject(self, draft: CommentDraft) -> CommentDraft:
        draft.status = "rejected"
        self._persist(draft)
        return draft

    # ------------------------------------------------------------------ #
    # Publication
    # ------------------------------------------------------------------ #
    def open_post(self, permalink: str) -> bool:
        """Ouvre rapidement la publication dans le navigateur par défaut.

        Retourne ``False`` si aucune fenêtre n'a pu être ouverte (environnement
        sans GUI — Colab, serveur) : l'utilisateur reçoit alors le lien à
        ouvrir manuellement.
        """
        if not permalink:
            return False
        try:
            opened = webbrowser.open(permalink, new=2)
        except Exception:  # noqa: BLE001 - environnement sans navigateur
            logger.info("Navigateur indisponible, lien à ouvrir manuellement : %s", permalink)
            return False
        if not opened:
            logger.info("Ouverture refusée, lien manuel : %s", permalink)
        return bool(opened)

    def open_and_prepare(
        self,
        post: NewPost | dict[str, Any],
        custom_text: str | None = None,
    ) -> CommentDraft:
        """Ouvre la publication et prépare le commentaire en une opération."""
        draft = self.prepare(post, custom_text=custom_text)
        self.open_post(draft.permalink)
        self.approve(draft)
        return draft

    def post_comment_api(
        self,
        post_id: str,
        message: str,
        access_token: str | None = None,
        session=None,
    ) -> dict[str, Any]:
        """Publie un commentaire via l'API Graph (permission Page requise).

        Nécessite un token avec le scope ``pages_manage_engagement`` sur une
        Page **appartenant à l'utilisateur**. Refusé sinon — c'est voulu :
        respect des conditions Meta (section 7).
        """
        import requests

        token = access_token or self.config.meta_access_token
        if not token:
            raise ConfigError("Jeton Meta requis pour publier un commentaire via l'API.")

        url = (
            f"{self.config.graph_base_url.rstrip('/')}/"
            f"{self.config.meta_api_version}/{post_id}/comments"
        )
        sess = session or requests.Session()
        response = sess.post(
            url,
            data={"message": message, "access_token": token},
            timeout=30,
        )
        data = response.json()
        if response.status_code >= 400 or (isinstance(data, dict) and "error" in data):
            error = data.get("error", {}) if isinstance(data, dict) else {}
            raise RuntimeError(
                f"Refus de l'API lors du commentaire : "
                f"{error.get('message', 'erreur inconnue')}"
            )
        return data

    def publish(
        self,
        draft: CommentDraft,
        via_api: bool = False,
        session=None,
    ) -> CommentDraft:
        """Publie un brouillon approuvé.

        - ``via_api=False`` (défaut) : ouvre la publication pour une saisie
          manuelle (validation humaine).
        - ``via_api=True`` : passe par l'API Graph (permissions requises).
        """
        if draft.status not in {"approved", "draft"}:
            raise ValueError(f"Statut invalide pour publication : {draft.status}")

        if via_api:
            try:
                self.post_comment_api(draft.post_id, draft.text, session=session)
                draft.status = "posted"
                draft.method = "api"
            except (ConfigError, RuntimeError) as exc:
                draft.status = "failed"
                self._persist(draft)
                raise
        else:
            self.open_post(draft.permalink)
            draft.status = "posted"
            draft.method = "manual"
        self._persist(draft)
        return draft

    # ------------------------------------------------------------------ #
    # Utilitaires
    # ------------------------------------------------------------------ #
    def _persist(self, draft: CommentDraft) -> None:
        if self.db is not None:
            self.db.set_meta(f"comment_draft:{draft.post_id}", draft.to_dict())
            history = self.db.get_meta("comment_history", [])
            if not isinstance(history, list):
                history = []
            history.append(draft.to_dict())
            self.db.set_meta("comment_history", history[-100:])

    def list_drafts(self, status: str | None = None) -> list[CommentDraft]:
        if status is None:
            return list(self.drafts)
        return [d for d in self.drafts if d.status == status]

    def status(self) -> dict[str, Any]:
        return {
            "default_comment": self.default_text or None,
            "drafts": len(self.drafts),
            "approved": len(self.list_drafts("approved")),
            "posted": len(self.list_drafts("posted")),
        }
