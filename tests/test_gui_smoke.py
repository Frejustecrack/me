"""Smoke test de l'interface graphique (ignoré si tkinter ou l'affichage manque).

Sur une machine avec bureau (Kali), ce test construit la fenêtre principale,
parcourt les vues et vérifie que rien ne plante.
"""

import pytest

tk = pytest.importorskip("tkinter")

from gestnotes_app.storage import donnees_exemple  # noqa: E402


@pytest.fixture()
def application(tmp_path):
    try:
        from gestnotes_app.application import Application
    except tk.TclError:  # pas d'affichage disponible
        pytest.skip("Aucun affichage disponible pour tkinter")
    chemin = tmp_path / "donnees.json"
    try:
        app = Application(chemin_donnees=chemin)
    except tk.TclError:
        pytest.skip("Aucun affichage disponible pour tkinter")
    yield app
    app.destroy()


def test_fenetre_principale_se_construit(application):
    assert application.title().startswith("GestNotes")


def test_navigation_entre_les_vues(application):
    for nom in ("accueil", "etudiants", "notes", "bulletins", "classement"):
        application.afficher_vue(nom)
        application.update_idletasks()
    assert application.vue_courante == "classement"


def test_vues_sont_affichees(application):
    """Régression : les vues étaient construites mais jamais pack() -> zone vide."""
    for nom in ("accueil", "etudiants", "notes", "bulletins", "classement"):
        vue = application.afficher_vue(nom)
        application.update_idletasks()
        assert vue.winfo_manager() != "", f"la vue « {nom} » n'est pas affichée"
        assert vue.winfo_children(), f"la vue « {nom} » est vide"
        assert vue.winfo_reqheight() > 1, f"la vue « {nom} » a une hauteur nulle"


def test_donnees_exemple_chargees(application):
    assert len(application.donnees["etudiants"]) == len(donnees_exemple()["etudiants"])
