"""Tests de robustesse : chemins d'erreur de l'application et du thème.

Couvre les branches de secours (fichier corrompu, sauvegarde impossible,
saisies invalides, thème sans police détectée…) sans aucun affichage.
"""

import sys

import pytest

from test_interactions_gui import cliquer, dialogues, remplir
from test_structure_gui import _Style, _TkError, _Widget, brancher_faux


@pytest.fixture()
def app(tmp_path, monkeypatch):
    fake = brancher_faux(monkeypatch)
    from gestnotes_app.application import Application

    application = Application(chemin_donnees=tmp_path / "donnees.json")
    application.faux = fake
    return application


# ---------------------------------------------------------------------------
# Thème : fallbacks
# ---------------------------------------------------------------------------


def test_theme_police_indetectable_sans_fenetre(monkeypatch):
    fake = brancher_faux(monkeypatch)
    fake.font.families = lambda: (_ for _ in ()).throw(RuntimeError("Too early"))
    from gestnotes_app import theme

    assert theme.famille_police() == ""
    assert "family" not in theme.police(10).kw  # police par défaut


def test_theme_polices_inconnues_mises_en_cache(monkeypatch):
    fake = brancher_faux(monkeypatch)
    fake.font.families = lambda: ["Comic Sans", "Autre"]
    from gestnotes_app import theme

    assert theme.famille_police() == ""
    assert theme.famille_police() == ""  # valeur mémorisée


def test_theme_deuxieme_candidat_retenu(monkeypatch):
    fake = brancher_faux(monkeypatch)
    fake.font.families = lambda: ["Autre", "Liberation Sans"]
    from gestnotes_app import theme

    assert theme.famille_police() == "Liberation Sans"
    assert theme.police(12, True).kw["family"] == "Liberation Sans"


def test_theme_survit_a_l_absence_de_theme_ttk(monkeypatch):
    fake = brancher_faux(monkeypatch)

    class StyleDure(_Style):
        def theme_use(self, _nom=None):
            raise _TkError("theme indisponible")

    fake.ttk.Style = StyleDure
    from gestnotes_app import theme

    theme.appliquer_styles()  # ne doit pas planter


# ---------------------------------------------------------------------------
# Widgets : cas non couverts par les vues
# ---------------------------------------------------------------------------


def test_widgets_sans_sous_titre_et_valeur_initiale(monkeypatch):
    brancher_faux(monkeypatch)
    from gestnotes_app.widgets import (
        ChampFormulaire,
        badge,
        bouton_contour,
        bouton_plein,
        carte,
        en_tete,
        tableau,
    )

    parent = _Widget()
    en_tete(parent, "Titre seul")  # sans sous-titre
    champ = ChampFormulaire(parent, "Libellé", valeur="abc")
    assert champ.valeur() == "abc"
    bouton_plein(parent, "Plein", lambda: None)
    bouton_contour(parent, "Contour", lambda: None)  # couleur par défaut
    carte(parent, "T", "V")
    badge(parent, "B", "#123456")
    tableau(parent, [("a", "A", 50)])
    assert parent.winfo_children()


# ---------------------------------------------------------------------------
# Application : démarrage, sauvegarde, sortie
# ---------------------------------------------------------------------------


def test_demarrage_avec_fichier_corrompu(tmp_path, monkeypatch):
    fake = brancher_faux(monkeypatch)
    journal = dialogues(fake)
    chemin = tmp_path / "donnees.json"
    chemin.write_text("{corrompu", encoding="utf-8")
    from gestnotes_app.application import Application

    app = Application(chemin_donnees=chemin)
    assert [t for t, _ in journal] == ["avertissement"]
    assert len(app.donnees["etudiants"]) == 5  # jeu d'exemple chargé


def test_reinitialiser_annule_ne_change_rien(app):
    dialogues(app, oui_non=False)
    app.donnees["etudiants"].append(
        {"matricule": "ETU999999", "nom": "Temp", "email": "", "semestres": []}
    )
    cliquer(app, "Réinitialiser les données")
    assert any(e["matricule"] == "ETU999999" for e in app.donnees["etudiants"])


def test_echec_de_sauvegarde_affiche_une_erreur(app, monkeypatch):
    journal = dialogues(app)

    def sauvegarde_impossible(_donnees):
        raise OSError("disque plein")

    monkeypatch.setattr(app.depot, "sauvegarder", sauvegarde_impossible)
    app.enregistrer()
    assert [t for t, _ in journal] == ["erreur"]


def test_quitter_survit_a_une_erreur_de_sauvegarde(app, monkeypatch):
    def sauvegarde_impossible(_donnees):
        raise OSError("disque plein")

    monkeypatch.setattr(app.depot, "sauvegarder", sauvegarde_impossible)
    cliquer(app, "Quitter")
    assert app.detruit is True


# ---------------------------------------------------------------------------
# Vue « Notes & UE » : saisies invalides
# ---------------------------------------------------------------------------


def test_ue_sans_code_signalee(app):
    journal = dialogues(app)
    vue = app.afficher_vue("notes")
    remplir(vue.entree_ue_code, "")
    cliquer(vue, "Ajouter l'UE")
    assert [t for t, _ in journal] == ["erreur"]


def test_ue_credits_non_numeriques_signales(app):
    journal = dialogues(app)
    vue = app.afficher_vue("notes")
    remplir(vue.entree_ue_code, "X9")
    remplir(vue.entree_ue_credits, "abc")
    cliquer(vue, "Ajouter l'UE")
    assert [t for t, _ in journal] == ["erreur"]


def test_semestre_doublon_signale(app):
    journal = dialogues(app, saisie="S1")  # existe déjà
    vue = app.afficher_vue("notes")
    cliquer(vue, "+ Semestre")
    assert [t for t, _ in journal] == ["erreur"]


def test_actions_ue_sans_selection_signalees(app):
    journal = dialogues(app)
    vue = app.afficher_vue("notes")
    cliquer(vue, "Enregistrer", index=0)  # modifier l'UE sans sélection
    cliquer(vue, "Supprimer l'UE")
    cliquer(vue, "Supprimer l'EC")
    assert [t for t, _ in journal] == ["info", "info", "info"]


def test_ec_sans_nom_signale(app):
    journal = dialogues(app)
    vue = app.afficher_vue("notes")
    vue.tree._selection = ("ue0",)
    vue._selection_change(None)
    remplir(vue.entree_ec_nom, "")
    remplir(vue.entree_ec_coef, "1")
    remplir(vue.entree_ec_note, "10")
    cliquer(vue, "Ajouter l'EC")
    assert [t for t, _ in journal] == ["erreur"]


def test_semestre_incomplet_affiche_un_badge(app):
    app.donnees["etudiants"][0]["semestres"].append(
        {"libelle": "SX", "ues": [{"code": "U", "credits": 6, "ecs": []}]}
    )
    vue = app.afficher_vue("notes")
    vue.combo_sem.current(2)  # le semestre incomplet
    vue._semestre_change(None)
    assert vue.label_moyenne.cget("text") == "—"
    assert vue.zone_badge.winfo_children()  # badge « Semestre incomplet »


# ---------------------------------------------------------------------------
# Vue « Bulletins » et « Classement » : cas limites
# ---------------------------------------------------------------------------


def test_bulletin_incomplet_affiche_le_message(app):
    app.donnees["etudiants"][0]["semestres"].append(
        {"libelle": "SX", "ues": [{"code": "U", "credits": 6, "ecs": []}]}
    )
    vue = app.afficher_vue("bulletins")
    vue.combo_sem.current(2)
    vue._semestre_change(None)
    assert "incomplet" in vue.label_identite.cget("text").lower()
    assert vue.label_moyenne.cget("text") == "—"


def test_export_bulletin_annule_ne_crash_pas(app):
    journal = dialogues(app, chemin="")  # l'utilisateur annule
    vue = app.afficher_vue("bulletins")
    cliquer(vue, "Exporter en texte…")
    assert journal == []


def test_export_classement_sans_lignes_inerte(app):
    journal = dialogues(app, chemin=str(app.depot.chemin.parent / "c.csv"))
    vue = app.afficher_vue("classement")
    vue.libelles = ["S9"]  # libellé sans étudiant
    vue.combo_semestre["values"] = ["S9"]
    vue.combo_semestre.current(0)
    vue._rafraichir()
    assert vue.lignes == []
    cliquer(vue, "Exporter en CSV…")  # doit rester inerte sans erreur
    assert journal == []


def test_supprimer_etudiant_sans_selection_signale(app):
    journal = dialogues(app)
    vue = app.afficher_vue("etudiants")
    vue._nouveau()
    cliquer(vue, "Supprimer")
    assert vue.label_erreur.cget("text") != ""
    assert journal == []


# ---------------------------------------------------------------------------
# Vue « Accueil » : données dégradées
# ---------------------------------------------------------------------------


def test_accueil_survit_aux_semestres_invalides(app):
    app.donnees["etudiants"][0]["semestres"].append({"libelle": "SX", "ues": []})
    vue = app.afficher_vue("accueil")
    assert vue.winfo_children()  # la vue s'affiche malgré la donnée invalide


# ---------------------------------------------------------------------------
# Points d'entrée (main.py, __init__.py)
# ---------------------------------------------------------------------------


def test_point_d_entree_main(tmp_path, monkeypatch):
    fake = brancher_faux(monkeypatch)
    monkeypatch.setenv("GESTNOTES_DATA", str(tmp_path))
    dialogues(fake)
    import gestnotes_app.main as module_main

    module_main.main()  # construit la fenêtre et démarre la boucle (simulée)


def test_point_d_entree_module_principal(tmp_path, monkeypatch):
    """`python -m gestnotes_app` exécute gestnotes_app/__main__.py."""
    fake = brancher_faux(monkeypatch)
    monkeypatch.setenv("GESTNOTES_DATA", str(tmp_path))
    dialogues(fake)
    import runpy

    runpy.run_module("gestnotes_app", run_name="__main__", alter_sys=True)


def test_main_signale_tkinter_absent(monkeypatch):
    brancher_faux(monkeypatch)
    monkeypatch.setitem(sys.modules, "tkinter", None)  # import impossible
    import importlib

    import gestnotes_app.main as module_main

    importlib.reload(module_main)
    with pytest.raises(SystemExit) as sortie:
        module_main.main()
    assert sortie.value.code == 1
    importlib.reload(module_main)  # remettre un module sain


def test_executable_direct_du_module_main(tmp_path, monkeypatch):
    """`python gestnotes_app/main.py` exécute aussi le point d'entrée."""
    fake = brancher_faux(monkeypatch)
    monkeypatch.setenv("GESTNOTES_DATA", str(tmp_path))
    dialogues(fake)
    import runpy

    runpy.run_module("gestnotes_app.main", run_name="__main__", alter_sys=True)


# ---------------------------------------------------------------------------
# Vues : dernières branches d'erreur
# ---------------------------------------------------------------------------


def test_publier_sans_email_refuse_ne_rien_faire(app):
    journal = dialogues(app, oui_non=False)
    vue = app.afficher_vue("bulletins")
    vue.combo_etu.current(4)  # sans e-mail
    vue._etudiant_change(None)
    cliquer(vue, "Publier par e-mail")
    assert [t for t, _ in journal] == ["oui_non"]
    assert app.service_mail.nb_envois == 0


def test_publier_sans_email_saisie_vide_ne_rien_faire(app):
    journal = dialogues(app, oui_non=True, saisie="")
    vue = app.afficher_vue("bulletins")
    vue.combo_etu.current(4)
    vue._etudiant_change(None)
    cliquer(vue, "Publier par e-mail")
    assert [t for t, _ in journal] == ["oui_non"]
    assert app.service_mail.nb_envois == 0


def test_export_bulletin_incomplet_signale(app):
    app.donnees["etudiants"][0]["semestres"].append(
        {"libelle": "SX", "ues": [{"code": "U", "credits": 6, "ecs": []}]}
    )
    journal = dialogues(app, chemin="x.txt")
    vue = app.afficher_vue("bulletins")
    vue.combo_sem.current(2)
    vue._semestre_change(None)
    cliquer(vue, "Publier par e-mail")
    cliquer(vue, "Exporter en texte…")
    assert [t for t, _ in journal] == ["erreur", "erreur"]


def test_etudiant_sans_semestre_affichage_vide(app):
    app.donnees["etudiants"].append(
        {"matricule": "ETU888888", "nom": "Sans Notes", "email": "", "semestres": []}
    )
    vue = app.afficher_vue("bulletins")
    vue.combo_etu.current(5)
    vue._etudiant_change(None)
    assert "Aucun semestre" in vue.label_identite.cget("text")


def test_ue_code_doublon_signale(app):
    journal = dialogues(app)
    vue = app.afficher_vue("notes")
    remplir(vue.entree_ue_code, "MATH101")  # existe déjà dans S1
    remplir(vue.entree_ue_credits, "5")
    cliquer(vue, "Ajouter l'UE")
    assert [t for t, _ in journal] == ["erreur"]


def test_modifier_ue_credits_invalides_signales(app):
    journal = dialogues(app)
    vue = app.afficher_vue("notes")
    vue.tree._selection = ("ue0",)
    vue._selection_change(None)
    remplir(vue.entree_ue_credits, "-3")
    cliquer(vue, "Enregistrer", index=0)
    assert [t for t, _ in journal] == ["erreur"]


def test_renommer_annule_ne_change_rien(app):
    dialogues(app, saisie=None)  # l'utilisateur annule
    vue = app.afficher_vue("notes")
    etu = app.donnees["etudiants"][vue.i_etu]
    cliquer(vue, "Renommer")
    assert etu["semestres"][vue.i_sem]["libelle"] == "S1"


def test_supprimer_semestre_annule_ne_change_rien(app):
    dialogues(app, oui_non=False)
    vue = app.afficher_vue("notes")
    etu = app.donnees["etudiants"][vue.i_etu]
    nb = len(etu["semestres"])
    cliquer(vue, "Supprimer")
    assert len(etu["semestres"]) == nb


def test_ajouter_semestre_sans_etudiant_signale(tmp_path, monkeypatch):
    fake = brancher_faux(monkeypatch)
    from gestnotes_app.application import Application

    app = Application(chemin_donnees=tmp_path / "donnees.json")
    app.faux = fake
    journal = dialogues(app, saisie="S1")
    app.donnees["etudiants"] = []  # promotion vide
    vue = app.afficher_vue("notes")
    cliquer(vue, "+ Semestre")
    assert [t for t, _ in journal] == ["info"]


def test_ec_coefficient_non_numerique_signale(app):
    journal = dialogues(app)
    vue = app.afficher_vue("notes")
    vue.tree._selection = ("ue0",)
    vue._selection_change(None)
    remplir(vue.entree_ec_nom, "Coef Faux")
    remplir(vue.entree_ec_coef, "deux")
    remplir(vue.entree_ec_note, "10")
    cliquer(vue, "Ajouter l'EC")
    assert [t for t, _ in journal] == ["erreur"]


def test_selection_inconnue_au_tableau_etudiants(app):
    vue = app.afficher_vue("etudiants")
    vue.tree._selection = ("ETU000000",)  # n'existe pas
    vue._selection_change(None)  # ne doit rien faire ni planter
    assert vue.matricule_en_cours is None
