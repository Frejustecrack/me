"""Tests de bout en bout : tous les cas d'utilisation de l'application.

Chaque test suit un parcours réel d'utilisateur (via la même couche
`storage` + `services` que les vues de l'interface appellent) :

CU1  Premier lancement -> jeu d'exemple créé automatiquement
CU2  Ajouter un étudiant -> persisté après redémarrage
CU3  Données invalides refusées (matricule, nom, notes, coefficients)
CU4  Saisir un semestre complet -> moyennes, validations, crédits
CU5  Note éliminatoire -> UE non validée malgré une bonne moyenne
CU6  Bulletin complet -> publication par e-mail simulée (outbox)
CU7  Bulletin sans e-mail -> rien n'est envoyé
CU8  Classement avec ex aequo -> même rang, rang suivant sauté
CU9  Export CSV du classement -> fichier réutilisable
CU10 Export texte du bulletin -> toutes les rubriques présentes
CU11 Persistance après modifications complexes -> rechargement identique
CU12 Fichier de données corrompu -> erreur explicite
CU13 Réinitialisation -> retour au jeu d'exemple
CU14 Supprimer un étudiant -> statistiques mises à jour
CU15 Étudiant sans semestre / semestre incomplet -> pas de crash
CU16 Modifier une note -> moyennes recalculées
CU17 Parcours complet « vraie vie » d'un enseignant
"""

import csv
import io

import pytest

from gestnotes.etudiant import Etudiant
from gestnotes.ue import EC
from gestnotes_app.services import (
    ServiceMailLocal,
    classement_pour_libelle,
    format_bulletin_texte,
    format_classement_csv,
    libelles_semestres,
    statistiques,
)
from gestnotes_app.storage import (
    DepotDonnees,
    bulletin_de,
    donnees_exemple,
    structure_vide,
    vers_etudiant,
    vers_semestre,
    vers_ue,
)


def _sem(libelle, *ues):
    """Fabrique un dictionnaire de semestre : (code, credits, [(nom, coef, note), ...])."""
    return {
        "libelle": libelle,
        "ues": [
            {
                "code": code,
                "credits": credits,
                "ecs": [
                    {"nom": n, "coefficient": co, "note": no} for (n, co, no) in ecs
                ],
            }
            for code, credits, ecs in ues
        ],
    }


def _etu(matricule, nom, email="", semestres=None):
    return {
        "matricule": matricule,
        "nom": nom,
        "email": email,
        "semestres": semestres if semestres is not None else [],
    }


def _donnees(*etudiants):
    return {"version": 1, "etudiants": list(etudiants)}


# ---------------------------------------------------------------------------
# CU1 — premier lancement
# ---------------------------------------------------------------------------


def test_cu1_premier_lancement_cree_le_jeu_exemple(tmp_path):
    depot = DepotDonnees(tmp_path / "donnees.json")
    donnees = depot.charger()
    assert depot.chemin.exists()
    assert len(donnees["etudiants"]) == 5
    assert libelles_semestres(donnees) == ["S1", "S2"]


def test_cu1_le_jeu_exemple_est_vivant():
    """Le jeu d'exemple doit montrer des cas variés (échecs, réussites, sans e-mail)."""
    donnees = donnees_exemple()
    stats = statistiques(donnees)
    assert stats["effectif"] == 5
    assert stats["nb_semestres"] == 10
    # au moins un semestre validé et un non validé, des mentions variées
    assert 0 < stats["taux_reussite"] < 100
    assert stats["mentions"]["Ajourné"] > 0
    assert stats["mentions"]["Très bien"] > 0
    # au moins un étudiant sans e-mail (cas « publication impossible »)
    assert any(not e["email"] for e in donnees["etudiants"])


# ---------------------------------------------------------------------------
# CU2 — ajouter un étudiant
# ---------------------------------------------------------------------------


def test_cu2_ajouter_un_etudiant_persiste(tmp_path):
    depot = DepotDonnees(tmp_path / "donnees.json")
    donnees = structure_vide()
    donnees["etudiants"].append(_etu("ETU000001", "  Adjovi Mariam  ", "m@uac.bj"))
    depot.sauvegarder(donnees)

    relu = DepotDonnees(tmp_path / "donnees.json").charger()
    etu = relu["etudiants"][0]
    assert etu["matricule"] == "ETU000001"
    # le nom est validé/nettoyé par le coeur métier
    assert vers_etudiant(etu).nom == "Adjovi Mariam"


# ---------------------------------------------------------------------------
# CU3 — données invalides refusées
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "matricule",
    ["ETU12345", "ETU1234567", "ETU123456X", "etu123456", "", "123456"],
)
def test_cu3_matricules_invalides_refuses(matricule):
    with pytest.raises(ValueError):
        Etudiant(matricule, "Alice")


@pytest.mark.parametrize("note", [-1, 20.5, "12", None, True, 21])
def test_cu3_notes_invalides_refusees_a_la_construction(note):
    with pytest.raises(ValueError):
        EC("Algo", 2, note)


def test_cu3_ue_sans_ec_refusee():
    with pytest.raises(ValueError):
        vers_ue({"code": "U1", "credits": 6, "ecs": []})


# ---------------------------------------------------------------------------
# CU4 — saisir un semestre complet
# ---------------------------------------------------------------------------


def test_cu4_semestre_complet_moyennes_validations_credits():
    sem = vers_semestre(
        _sem(
            "S1",
            ("MATH101", 6, [("Analyse", 3, 14), ("Algebre", 2, 10)]),  # moy 12.4
            ("INFO101", 6, [("Algo", 3, 8), ("Prog", 2, 16)]),        # moy 11.2
        )
    )
    assert sem.moyenne() == 11.8  # (12.4*6 + 11.2*6) / 12
    assert sem.est_valide() is True
    assert sem.credits_obtenus() == 12


# ---------------------------------------------------------------------------
# CU5 — note éliminatoire
# ---------------------------------------------------------------------------


def test_cu5_note_eliminatoire_ue_non_validee():
    sem = vers_semestre(
        _sem("S1", ("U1", 6, [("A", 1, 4), ("B", 1, 18)]))  # moy 11 mais 4 < 5
    )
    ue = sem.ues[0]
    assert ue.moyenne() == 11.0
    assert ue.a_note_eliminatoire() is True
    assert ue.est_validee() is False
    # R6 : la note éliminatoire invalide l'UE, mais PAS directement le semestre.
    # Ici moyenne 11 >= 10 et aucune UE sous 8 -> semestre validé : la règle
    # donne alors la totalité des crédits.
    assert sem.est_valide() is True
    assert sem.credits_obtenus() == 6


def test_cu5_semestre_non_valide_credits_partiels():
    # U1 validée (12), U2 non validée (moyenne 7 < 8) -> semestre non validé :
    # seuls les crédits des UE validées sont obtenus.
    sem = vers_semestre(
        _sem("S1", ("U1", 6, [("A", 1, 12)]), ("U2", 4, [("B", 1, 7)]))
    )
    assert sem.est_valide() is False
    assert sem.credits_obtenus() == 6


# ---------------------------------------------------------------------------
# CU6 / CU7 — publication du bulletin
# ---------------------------------------------------------------------------


def test_cu6_publier_bulletin_ecrit_dans_outbox(tmp_path):
    donnees = donnees_exemple()
    etu, sem = donnees["etudiants"][0], donnees["etudiants"][0]["semestres"][0]
    mail = ServiceMailLocal(tmp_path / "outbox")
    bulletin = bulletin_de(etu, sem)
    assert bulletin.publier(mail) is True
    assert mail.nb_envois == 1
    fichier = mail.envois[0]["fichier"]
    assert fichier.exists()
    contenu = fichier.read_text(encoding="utf-8")
    assert f"À : {etu['email']}" in contenu
    assert "Bulletin de notes" in contenu
    assert etu["matricule"] in contenu


def test_cu7_bulletin_sans_email_n_envoie_rien(tmp_path):
    donnees = donnees_exemple()
    etu = next(e for e in donnees["etudiants"] if not e["email"])
    mail = ServiceMailLocal(tmp_path / "outbox")
    assert bulletin_de(etu, etu["semestres"][0]).publier(mail) is False
    assert mail.nb_envois == 0
    assert not (tmp_path / "outbox").exists()


# ---------------------------------------------------------------------------
# CU8 — classement avec ex aequo
# ---------------------------------------------------------------------------


def test_cu8_classement_ex_aequo():
    donnees = _donnees(
        _etu("ETU000001", "A", semestres=[_sem("S1", ("U1", 6, [("E", 1, 15)]))]),
        _etu("ETU000002", "B", semestres=[_sem("S1", ("U1", 6, [("E", 1, 12)]))]),
        _etu("ETU000003", "C", semestres=[_sem("S1", ("U1", 6, [("E", 1, 12)]))]),
        _etu("ETU000004", "D", semestres=[_sem("S1", ("U1", 6, [("E", 1, 10)]))]),
    )
    lignes = classement_pour_libelle(donnees, "S1")
    assert [(ligne["rang"], ligne["matricule"]) for ligne in lignes] == [
        (1, "ETU000001"),
        (2, "ETU000002"),
        (2, "ETU000003"),
        (4, "ETU000004"),
    ]


# ---------------------------------------------------------------------------
# CU9 / CU10 — exports
# ---------------------------------------------------------------------------


def test_cu9_export_csv_reutilisable():
    donnees = donnees_exemple()
    texte = format_classement_csv(classement_pour_libelle(donnees, "S1"))
    lignes = list(csv.reader(io.StringIO(texte), delimiter=";"))
    assert lignes[0] == ["rang", "matricule", "nom", "moyenne", "mention", "decision"]
    assert len(lignes) == 6  # en-tête + 5 étudiants
    assert all(len(ligne) == 6 for ligne in lignes)


def test_cu10_export_texte_bulletin_complet():
    donnees = donnees_exemple()
    etu = donnees["etudiants"][3]  # Sossou Prudence (meilleure)
    texte = format_bulletin_texte(bulletin_de(etu, etu["semestres"][0]), "S1")
    for rubrique in (
        "BULLETIN DE NOTES — S1",
        etu["matricule"],
        etu["nom"],
        "Moyenne générale",
        "Mention",
        "Décision",
        "MATH101",
        "Crédits obtenus",
    ):
        assert rubrique in texte


# ---------------------------------------------------------------------------
# CU11 — persistance après modifications complexes
# ---------------------------------------------------------------------------


def test_cu11_persistance_modifications_complexes(tmp_path):
    chemin = tmp_path / "donnees.json"
    depot = DepotDonnees(chemin)
    donnees = donnees_exemple()

    # ajout d'un étudiant avec un semestre complet
    donnees["etudiants"].append(
        _etu(
            "ETU999999", "Nouvel Etudiant", "n@uac.bj",
            [_sem("S3", ("U9", 4, [("E9", 2, 17.5)]))],
        )
    )
    # suppression d'un étudiant + modification d'une note
    del donnees["etudiants"][1]
    donnees["etudiants"][0]["semestres"][0]["ues"][0]["ecs"][0]["note"] = 8.0
    depot.sauvegarder(donnees)

    relu = DepotDonnees(chemin).charger()
    assert len(relu["etudiants"]) == 5
    assert relu["etudiants"][-1]["matricule"] == "ETU999999"
    assert relu["etudiants"][0]["semestres"][0]["ues"][0]["ecs"][0]["note"] == 8.0
    assert relu == donnees


# ---------------------------------------------------------------------------
# CU12 — fichier corrompu
# ---------------------------------------------------------------------------


def test_cu12_fichier_corrompu_leve_une_erreur_explicite(tmp_path):
    chemin = tmp_path / "donnees.json"
    chemin.write_text("{corrompu", encoding="utf-8")
    with pytest.raises(ValueError, match="illisible"):
        DepotDonnees(chemin).charger()


# ---------------------------------------------------------------------------
# CU13 — réinitialisation
# ---------------------------------------------------------------------------


def test_cu13_reinitialisation_retour_au_jeu_exemple(tmp_path):
    depot = DepotDonnees(tmp_path / "donnees.json")
    donnees = structure_vide()
    donnees["etudiants"].append(_etu("ETU000001", "Seul"))
    depot.sauvegarder(donnees)

    # ce que fait le bouton « Réinitialiser les données » :
    depot.sauvegarder(donnees_exemple())
    assert depot.charger() == donnees_exemple()


# ---------------------------------------------------------------------------
# CU14 — supprimer un étudiant
# ---------------------------------------------------------------------------


def test_cu14_suppression_etudiant_met_a_jour_stats():
    donnees = donnees_exemple()
    avant = statistiques(donnees)
    del donnees["etudiants"][0]  # action de la vue Étudiants
    apres = statistiques(donnees)
    assert apres["effectif"] == avant["effectif"] - 1
    assert apres["nb_semestres"] == avant["nb_semestres"] - 2


# ---------------------------------------------------------------------------
# CU15 — cas limites sans crash
# ---------------------------------------------------------------------------


def test_cu15_etudiant_sans_semestre_ne_crash_rien():
    donnees = _donnees(_etu("ETU000001", "Sans Notes"))
    stats = statistiques(donnees)
    assert stats["effectif"] == 1
    assert stats["nb_semestres"] == 0
    assert stats["moyenne_promo"] == 0.0
    assert classement_pour_libelle(donnees, "S1") == []


def test_cu15_semestre_incomplet_ignore_par_les_stats():
    donnees = _donnees(
        _etu("ETU000001", "Incomplet", semestres=[{"libelle": "S1", "ues": []}])
    )
    stats = statistiques(donnees)  # ne doit pas lever d'exception
    assert stats["nb_semestres"] == 0
    with pytest.raises(ValueError):
        bulletin_de(donnees["etudiants"][0], donnees["etudiants"][0]["semestres"][0])


# ---------------------------------------------------------------------------
# CU16 — modifier une note
# ---------------------------------------------------------------------------


def test_cu16_modifier_une_note_recalcule_tout():
    sem_d = _sem("S1", ("U1", 6, [("A", 1, 10)]))
    etu_d = _etu("ETU000001", "A", "a@x", [sem_d])
    assert vers_semestre(sem_d).moyenne() == 10.0

    sem_d["ues"][0]["ecs"][0]["note"] = 18  # correction de la note
    sem = vers_semestre(sem_d)
    assert sem.moyenne() == 18.0
    assert vers_ue(sem_d["ues"][0]).est_validee() is True
    assert bulletin_de(etu_d, sem_d).contenu()["mention"] == "Très bien"


# ---------------------------------------------------------------------------
# CU17 — parcours complet « vraie vie »
# ---------------------------------------------------------------------------


def test_cu17_parcours_complet_enseignant(tmp_path):
    depot = DepotDonnees(tmp_path / "donnees.json")
    mail = ServiceMailLocal(depot.chemin.parent / "outbox")
    donnees = structure_vide()

    # 1. inscrire deux étudiants
    donnees["etudiants"] = [
        _etu("ETU200001", "Kponton Abel", "abel@etu.uac.bj"),
        _etu("ETU200002", "Zinsou Cara", "cara@etu.uac.bj"),
    ]

    # 2. saisir le même semestre pour les deux (notes différentes)
    for etu, notes in zip(donnees["etudiants"], [(14, 12, 16, 15), (8, 7, 9, 10)]):
        etu["semestres"] = [
            _sem(
                "S1",
                ("MATH101", 6, [("Analyse", 3, notes[0]), ("Algebre", 2, notes[1])]),
                ("INFO101", 6, [("Algo", 3, notes[2]), ("Prog", 2, notes[3])]),
            )
        ]

    # 3. vérifier les calculs
    s1 = vers_semestre(donnees["etudiants"][0]["semestres"][0])
    s2 = vers_semestre(donnees["etudiants"][1]["semestres"][0])
    assert s1.est_valide() is True
    assert s2.est_valide() is False  # moyenne < 10

    # 4. publier les bulletins (1 envoi possible sur 2)
    envoyes = sum(
        bulletin_de(e, e["semestres"][0]).publier(mail) for e in donnees["etudiants"]
    )
    assert envoyes == 2  # les deux ont un e-mail

    # 5. classer la promotion
    lignes = classement_pour_libelle(donnees, "S1")
    assert [ligne["nom"] for ligne in lignes] == ["Kponton Abel", "Zinsou Cara"]
    assert lignes[0]["decision"] == "Validé"
    assert lignes[1]["decision"] == "Non validé"

    # 6. exporter puis sauvegarder
    csv_texte = format_classement_csv(lignes)
    assert "Kponton Abel" in csv_texte
    depot.sauvegarder(donnees)

    # 7. « redémarrage » : tout est encore là
    relu = DepotDonnees(depot.chemin).charger()
    assert relu == donnees
    assert statistiques(relu)["taux_reussite"] == 50.0


# ---------------------------------------------------------------------------
# CU18 — configuration et derniers cas limites
# ---------------------------------------------------------------------------


def test_cu18_variable_environnement_gestnotes_data(tmp_path, monkeypatch):
    monkeypatch.setenv("GESTNOTES_DATA", str(tmp_path / "mon_dossier"))
    from gestnotes_app.storage import dossier_donnees

    assert dossier_donnees() == tmp_path / "mon_dossier"
    depot = DepotDonnees()
    assert depot.chemin.parent == tmp_path / "mon_dossier"
    depot.sauvegarder(structure_vide())
    assert (tmp_path / "mon_dossier" / "donnees.json").exists()


def test_cu18_structure_non_dictionnaire_rejetee(tmp_path):
    chemin = tmp_path / "donnees.json"
    chemin.write_text('["pas", "un", "dico"]', encoding="utf-8")
    with pytest.raises(ValueError, match="invalide"):
        DepotDonnees(chemin).charger()


def test_cu18_classement_ignore_les_semestres_incomplets():
    donnees = _donnees(
        _etu("ETU000001", "Valide", semestres=[_sem("S1", ("U1", 6, [("E", 1, 12)]))]),
        _etu("ETU000002", "Incomplet", semestres=[{"libelle": "S1", "ues": []}]),
    )
    lignes = classement_pour_libelle(donnees, "S1")
    assert [ligne["matricule"] for ligne in lignes] == ["ETU000001"]


def test_cu18_dossier_de_donnees_par_defaut(monkeypatch):
    monkeypatch.delenv("GESTNOTES_DATA", raising=False)
    from gestnotes_app.storage import dossier_donnees

    assert dossier_donnees().name == "data"


def test_cu18_libelles_semestres_ignore_les_libelles_vides():
    donnees = _donnees(
        _etu(
            "ETU000001", "X",
            semestres=[{"libelle": "", "ues": []}, {"ues": []}, _sem("S1", ("U1", 6, [("E", 1, 10)]))],
        )
    )
    assert libelles_semestres(donnees) == ["S1"]
