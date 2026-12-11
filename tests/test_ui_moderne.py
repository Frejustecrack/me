"""Tests de l'interface moderne : thème, chrome sans cadre, animations.

Les imports de ``gestnotes_app`` se font à l'intérieur des tests : la fixture
``brancher_faux`` purge et réimporte les modules GUI contre le faux tkinter.
"""

import re

from test_structure_gui import application, brancher_faux  # noqa: F401 (fixtures)


def test_thème_sombre_par_défaut(application):  # noqa: F811 (fixture)
    from gestnotes_app.theme import COULEURS

    assert COULEURS["fond"] == "#0B1220"
    assert application._bouton_theme.kw["text"] == "☀  Mode clair"


def test_bascule_thème_et_persiste(application):  # noqa: F811
    from gestnotes_app import storage
    from gestnotes_app.theme import COULEURS

    application._bouton_theme.kw["command"]()
    assert COULEURS["fond"] == "#F1F4FA"
    assert application._bouton_theme.kw["text"] == "☾  Mode sombre"
    assert storage.charger_theme(application.depot) == "clair"

    application._bouton_theme.kw["command"]()
    assert COULEURS["fond"] == "#0B1220"
    assert application._bouton_theme.kw["text"] == "☀  Mode clair"
    assert storage.charger_theme(application.depot) == "sombre"


def test_couleurs_mentions_suivent_le_thème(application):  # noqa: F811
    from gestnotes_app.theme import COULEURS
    from gestnotes_app.widgets import couleurs_mentions

    application.changer_theme()
    assert couleurs_mentions()["Très bien"] == COULEURS["succes"]


def test_chrome_horloge_et_module(application):  # noqa: F811
    textes = [
        enfant.kw.get("text", "")
        for enfant in application._chrome.winfo_children()
    ]
    assert any(re.fullmatch(r"\d{2}:\d{2}", t or "") for t in textes)
    assert application._label_module.kw["text"].startswith("·")


def test_compteur_animer_atteint_la_valeur(application):  # noqa: F811
    import tkinter as tk

    etiquette = tk.Label(application, text="")
    application.animer_compteur(etiquette, "42")
    assert etiquette.kw.get("text") == "42"
    # sans valeur numérique, le texte est simplement posé
    application.animer_compteur(etiquette, "—")
    assert etiquette.kw.get("text") == "—"


def test_plein_ecran_et_retour(application):  # noqa: F811
    application._plein_ecran()
    assert application._maximise is True
    assert "x" in application._geometry
    application._plein_ecran()
    assert application._maximise is False


def test_glisser_la_fenêtre(application):  # noqa: F811
    class Evenement:
        pass

    application._glisser_debut(Evenement())
    application._glisser(Evenement())
    assert application._geometry.startswith("+")


def test_toutes_les_icônes_se_dessinent(application):  # noqa: F811
    import tkinter as tk

    from gestnotes_app.application import ICONE_NAV, dessiner_icone

    toile = tk.Canvas(application)
    for nom in ICONE_NAV.values():
        dessiner_icone(toile, nom, "white")
    dessiner_icone(toile, "forme_inconnue", "white")  # rest silencieux


def test_préférences_de_thème(tmp_path, monkeypatch):
    from gestnotes_app import storage

    brancher_faux(monkeypatch)
    depot = storage.DepotDonnees(tmp_path / "donnees.json")
    assert storage.charger_theme(depot) == "sombre"
    storage.sauver_theme(depot, "clair")
    assert storage.charger_theme(depot) == "clair"
    # fichier illisible → valeur par défaut
    (tmp_path / "preferences.json").write_text("{pas du json", encoding="utf-8")
    assert storage.charger_theme(depot) == "sombre"
    # thème inconnu → valeur par défaut
    storage.sauver_theme(depot, "violet")
    assert storage.charger_theme(depot) == "sombre"


def test_application_démarre_avec_le_thème_mémorisé(tmp_path, monkeypatch):
    from gestnotes_app import storage
    from gestnotes_app.application import Application
    from gestnotes_app.theme import COULEURS

    brancher_faux(monkeypatch)
    depot = storage.DepotDonnees(tmp_path / "donnees.json")
    storage.sauver_theme(depot, "clair")
    app = Application(chemin_donnees=tmp_path / "donnees.json")
    try:
        assert COULEURS["fond"] == "#F1F4FA"
    finally:
        app.quitter()
