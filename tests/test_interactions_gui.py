"""Tests d'interaction : on « clique » sur chaque bouton de l'interface.

Le faux tkinter (voir test_structure_gui) mémorise les commandes des
boutons : les tests déclenchent les vrais gestionnaires des vues et
vérifient les effets sur les données, les journaux de dialogue et les
fichiers exportés. Aucun affichage n'est nécessaire.
"""

import csv
import io

import pytest

from test_structure_gui import _descendants, brancher_faux


# ---------------------------------------------------------------------------
# Boîte à outils
# ---------------------------------------------------------------------------


@pytest.fixture()
def app(tmp_path, monkeypatch):
    fake = brancher_faux(monkeypatch)
    from gestnotes_app.application import Application

    application = Application(chemin_donnees=tmp_path / "donnees.json")
    application.faux = fake
    application.dossier_tests = tmp_path
    return application


def boutons(widget, texte):
    """Boutons (widget à commande) portant ce texte, dans l'ordre de création."""
    return [
        w
        for w in _descendants(widget)
        if "command" in w.kw and str(w.kw.get("text", "")).strip() == texte
    ]


def cliquer(widget, texte, index=0):
    """Déclenche le bouton demandé, comme un clic utilisateur."""
    candidats = boutons(widget, texte)
    assert candidats, f"bouton « {texte} » introuvable"
    candidats[index].kw["command"]()


def remplir(entree, texte):
    entree.delete(0, "end")
    entree.insert(0, texte)


def dialogues(app, oui_non=True, saisie=None, chemin=None):
    """Branche des dialogues enregistrés (messagebox, simpledialog, filedialog).

    Accepte une application (avec attribut `faux`) ou directement le module
    faux tkinter.
    """
    faux = getattr(app, "faux", app)
    journal = []
    faux.messagebox.showinfo = lambda *a, **k: journal.append(("info", a)) or "ok"
    faux.messagebox.showwarning = (
        lambda *a, **k: journal.append(("avertissement", a)) or "ok"
    )
    faux.messagebox.showerror = lambda *a, **k: journal.append(("erreur", a)) or "ok"
    faux.messagebox.askyesno = (
        lambda *a, **k: journal.append(("oui_non", a)) or oui_non
    )
    faux.simpledialog.askstring = lambda *a, **k: saisie
    if chemin is not None:
        faux.filedialog.asksaveasfilename = lambda *a, **k: str(chemin)
    return journal


# ---------------------------------------------------------------------------
# Vue « Étudiants »
# ---------------------------------------------------------------------------


def test_ajouter_un_etudiant(app):
    vue = app.afficher_vue("etudiants")
    vue._nouveau()
    vue.champ_matricule.definir_valeur("ETU777777")
    vue.champ_nom.definir_valeur("  Test Manuel  ")
    vue.champ_email.definir_valeur("t@etu.uac.bj")
    cliquer(vue, "Enregistrer")

    etu = app.donnees["etudiants"][-1]
    assert etu["matricule"] == "ETU777777"
    assert etu["nom"] == "Test Manuel"
    assert vue.label_erreur.cget("text") == ""
    assert "ETU777777" in vue.tree.get_children()


def test_matricule_invalide_refuse_avec_message(app):
    dialogues(app)
    vue = app.afficher_vue("etudiants")
    vue._nouveau()
    vue.champ_matricule.definir_valeur("ETU123")
    vue.champ_nom.definir_valeur("Bob")
    cliquer(vue, "Enregistrer")

    assert vue.label_erreur.cget("text") != ""
    assert all(e["matricule"] != "ETU123" for e in app.donnees["etudiants"])


def test_matricule_doublon_refuse(app):
    vue = app.afficher_vue("etudiants")
    vue._nouveau()
    vue.champ_matricule.definir_valeur("ETU102345")  # déjà présent dans l'exemple
    vue.champ_nom.definir_valeur("Un Autre")
    cliquer(vue, "Enregistrer")

    assert "existe déjà" in vue.label_erreur.cget("text")
    assert sum(e["matricule"] == "ETU102345" for e in app.donnees["etudiants"]) == 1


def test_modifier_une_fiche_par_la_selection(app):
    vue = app.afficher_vue("etudiants")
    vue.tree._selection = ("ETU102345",)
    vue._selection_change(None)
    assert vue.matricule_en_cours == "ETU102345"
    assert vue.champ_nom.valeur() == "Adjovi Mariam"

    vue.champ_nom.definir_valeur("Nom Modifié")
    cliquer(vue, "Enregistrer")
    etu = next(e for e in app.donnees["etudiants"] if e["matricule"] == "ETU102345")
    assert etu["nom"] == "Nom Modifié"


def test_supprimer_un_etudiant(app):
    dialogues(app, oui_non=True)
    vue = app.afficher_vue("etudiants")
    vue.tree._selection = ("ETU102345",)
    vue._selection_change(None)
    cliquer(vue, "Supprimer")
    assert all(e["matricule"] != "ETU102345" for e in app.donnees["etudiants"])


def test_recherche_filtre_le_tableau(app):
    vue = app.afficher_vue("etudiants")
    remplir(vue.champ_recherche, "prudence")
    vue._rafraichir_tableau()
    assert vue.tree.get_children() == ("ETU109812",)


# ---------------------------------------------------------------------------
# Vue « Notes & UE »
# ---------------------------------------------------------------------------


def test_parcours_saisie_complet(app):
    journal = dialogues(app, saisie="S3")
    vue = app.afficher_vue("notes")
    etu = app.donnees["etudiants"][vue.i_etu]

    # 1. nouveau semestre
    cliquer(vue, "+ Semestre")
    assert etu["semestres"][-1]["libelle"] == "S3"

    # 2. nouvelle UE
    remplir(vue.entree_ue_code, "NEW1")
    remplir(vue.entree_ue_credits, "5")
    cliquer(vue, "Ajouter l'UE")
    sem = etu["semestres"][vue.i_sem]
    assert sem["ues"][-1]["code"] == "NEW1"

    # 3. sélection de l'UE puis nouvel EC
    i = len(sem["ues"]) - 1
    vue.tree._selection = (f"ue{i}",)
    vue._selection_change(None)
    remplir(vue.entree_ec_nom, "Examen")
    remplir(vue.entree_ec_coef, "2")
    remplir(vue.entree_ec_note, "15")
    cliquer(vue, "Ajouter l'EC")
    assert sem["ues"][i]["ecs"] == [
        {"nom": "Examen", "coefficient": 2.0, "note": 15.0}
    ]

    # 4. le résumé se recalcule en direct
    assert vue.label_moyenne.cget("text") == "15.00 / 20"
    assert vue.zone_badge.winfo_children()  # badge de décision présent

    # 5. modifier la note de l'EC (2e bouton « Enregistrer » = formulaire EC)
    vue.tree._selection = (f"ue{i}-ec0",)
    vue._selection_change(None)
    assert vue.entree_ec_nom.get() == "Examen"  # formulaire pré-rempli
    remplir(vue.entree_ec_note, "18")
    cliquer(vue, "Enregistrer", index=1)
    assert sem["ues"][i]["ecs"][0]["note"] == 18.0
    assert vue.label_moyenne.cget("text") == "18.00 / 20"
    assert journal == []  # aucune erreur sur le chemin nominal


def test_note_invalide_signalee_sans_ajout(app):
    journal = dialogues(app)
    vue = app.afficher_vue("notes")
    etu = app.donnees["etudiants"][vue.i_etu]
    sem = etu["semestres"][vue.i_sem]
    i = 0
    vue.tree._selection = ("ue0",)
    vue._selection_change(None)
    remplir(vue.entree_ec_nom, "Faux")
    remplir(vue.entree_ec_coef, "1")
    remplir(vue.entree_ec_note, "25")
    cliquer(vue, "Ajouter l'EC")

    assert [t for t, _ in journal] == ["erreur"]
    assert all(ec["nom"] != "Faux" for ec in sem["ues"][i]["ecs"])


def test_ec_sans_selection_signale(app):
    journal = dialogues(app)
    vue = app.afficher_vue("notes")
    cliquer(vue, "Ajouter l'EC")
    assert [t for t, _ in journal] == ["info"]


def test_supprimer_ec_et_ue(app):
    dialogues(app, oui_non=True)
    vue = app.afficher_vue("notes")
    etu = app.donnees["etudiants"][vue.i_etu]
    sem = etu["semestres"][vue.i_sem]
    nb_ec = len(sem["ues"][0]["ecs"])
    nb_ue = len(sem["ues"])

    vue.tree._selection = ("ue0-ec0",)
    vue._selection_change(None)
    cliquer(vue, "Supprimer l'EC")
    assert len(sem["ues"][0]["ecs"]) == nb_ec - 1

    vue.tree._selection = ("ue0",)
    vue._selection_change(None)
    cliquer(vue, "Supprimer l'UE")
    assert len(sem["ues"]) == nb_ue - 1


def test_renommer_et_supprimer_semestre(app):
    dialogues(app, oui_non=True, saisie="S1 bis")
    vue = app.afficher_vue("notes")
    etu = app.donnees["etudiants"][vue.i_etu]

    cliquer(vue, "Renommer")
    assert etu["semestres"][vue.i_sem]["libelle"] == "S1 bis"

    nb = len(etu["semestres"])
    cliquer(vue, "Supprimer")
    assert len(etu["semestres"]) == nb - 1


# ---------------------------------------------------------------------------
# Vue « Bulletins »
# ---------------------------------------------------------------------------


def test_publier_bulletin_avec_email(app):
    journal = dialogues(app)
    vue = app.afficher_vue("bulletins")  # étudiant 0 = Adjovi (e-mail présent)
    cliquer(vue, "Publier par e-mail")
    assert app.service_mail.nb_envois == 1
    assert [t for t, _ in journal] == ["info"]


def test_publier_sans_email_propose_d_en_saisir_un(app):
    journal = dialogues(app, oui_non=True, saisie="nouveau@etu.uac.bj")
    vue = app.afficher_vue("bulletins")
    vue.combo_etu.current(4)  # Agbodjan Lionel : e-mail vide
    vue._etudiant_change(None)
    cliquer(vue, "Publier par e-mail")

    etu = app.donnees["etudiants"][4]
    assert etu["email"] == "nouveau@etu.uac.bj"
    assert app.service_mail.nb_envois == 1
    assert [t for t, _ in journal] == ["oui_non", "info"]


def test_exporter_bulletin_en_texte(app):
    chemin = app.dossier_tests / "bulletin.txt"
    dialogues(app, chemin=chemin)
    vue = app.afficher_vue("bulletins")
    cliquer(vue, "Exporter en texte…")

    contenu = chemin.read_text(encoding="utf-8")
    assert "BULLETIN DE NOTES" in contenu
    assert "ETU102345" in contenu
    assert "Crédits obtenus" in contenu


# ---------------------------------------------------------------------------
# Vue « Classement »
# ---------------------------------------------------------------------------


def test_exporter_classement_en_csv(app):
    chemin = app.dossier_tests / "classement.csv"
    dialogues(app, chemin=chemin)
    vue = app.afficher_vue("classement")
    cliquer(vue, "Exporter en CSV…")

    lignes = list(csv.reader(io.StringIO(chemin.read_text(encoding="utf-8")), delimiter=";"))
    assert lignes[0] == ["rang", "matricule", "nom", "moyenne", "mention", "decision"]
    assert len(lignes) == 6  # en-tête + 5 étudiants


def test_changer_de_semestre_reclasse(app):
    vue = app.afficher_vue("classement")
    vue.combo_semestre.current(1)  # S2
    vue._rafraichir()
    assert len(vue.lignes) == 5
    assert vue.combo_semestre.current() == 1


# ---------------------------------------------------------------------------
# Application : réinitialisation et sortie
# ---------------------------------------------------------------------------


def test_reinitialiser_les_donnees(app):
    dialogues(app, oui_non=True)
    app.donnees["etudiants"].append(
        {"matricule": "ETU999999", "nom": "Temp", "email": "", "semestres": []}
    )
    cliquer(app, "Réinitialiser les données")
    assert len(app.donnees["etudiants"]) == 5
    assert all(e["matricule"] != "ETU999999" for e in app.donnees["etudiants"])


def test_quitter_sauvegarde_et_detruit(app):
    cliquer(app, "Quitter")
    assert app.detruit is True
    assert app.depot.chemin.exists()  # données sauvegardées à la sortie
