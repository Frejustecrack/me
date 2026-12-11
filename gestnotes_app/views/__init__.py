"""Vues de l'application GestNotes."""

from gestnotes_app.views.accueil import VueAccueil
from gestnotes_app.views.bulletins import VueBulletins
from gestnotes_app.views.classement import VueClassement
from gestnotes_app.views.etudiants import VueEtudiants
from gestnotes_app.views.notes_ue import VueNotes

__all__ = [
    "VueAccueil",
    "VueEtudiants",
    "VueNotes",
    "VueBulletins",
    "VueClassement",
]
