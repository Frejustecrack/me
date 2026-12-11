"""Tests de la couche applicative : dépôt de données, statistiques, exports, mail."""

import json

import pytest

from gestnotes.bulletin import Bulletin
from gestnotes_app.services import (
    ServiceMailLocal,
    bulletin_texte_de,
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


def _mini():
    """Jeu de données minimal aux valeurs exactes."""
    return {
        "version": 1,
        "etudiants": [
            {
                "matricule": "ETU000001",
                "nom": "A",
                "email": "a@x",
                "semestres": [
                    {
                        "libelle": "S1",
                        "ues": [
                            {
                                "code": "U1",
                                "credits": 6,
                                "ecs": [{"nom": "E1", "coefficient": 1, "note": 15}],
                            }
                        ],
                    },
                    {
                        "libelle": "S2",
                        "ues": [
                            {
                                "code": "U1",
                                "credits": 6,
                                "ecs": [{"nom": "E1", "coefficient": 1, "note": 9}],
                            }
                        ],
                    },
                ],
            },
            {
                "matricule": "ETU000002",
                "nom": "B",
                "email": "",
                "semestres": [
                    {
                        "libelle": "S1",
                        "ues": [
                            {
                                "code": "U1",
                                "credits": 4,
                                "ecs": [{"nom": "E1", "coefficient": 1, "note": 15}],
                            }
                        ],
                    }
                ],
            },
            {
                "matricule": "ETU000003",
                "nom": "C",
                "email": "",
                "semestres": [
                    {
                        "libelle": "S1",
                        "ues": [
                            {
                                "code": "U1",
                                "credits": 6,
                                "ecs": [{"nom": "E1", "coefficient": 1, "note": 7}],
                            }
                        ],
                    }
                ],
            },
        ],
    }


# ---------------------------------------------------------------------------
# Dépôt de données
# ---------------------------------------------------------------------------


def test_premier_lancement_cree_un_fichier_exemple(tmp_path):
    depot = DepotDonnees(tmp_path / "donnees.json")
    donnees = depot.charger()
    assert depot.chemin.exists()
    assert len(donnees["etudiants"]) == 5


def test_sauvegarde_et_chargement_roundtrip(tmp_path):
    depot = DepotDonnees(tmp_path / "donnees.json")
    depot.sauvegarder(_mini())
    assert depot.charger() == _mini()


def test_fichier_corrompu_leve_value_error(tmp_path):
    chemin = tmp_path / "donnees.json"
    chemin.write_text("{pas du json", encoding="utf-8")
    with pytest.raises(ValueError):
        DepotDonnees(chemin).charger()


def test_normalisation_complete_les_champs_manquants(tmp_path):
    chemin = tmp_path / "donnees.json"
    chemin.write_text(
        json.dumps({"etudiants": [{"matricule": "ETU000001", "nom": "A"}]}),
        encoding="utf-8",
    )
    donnees = DepotDonnees(chemin).charger()
    etu = donnees["etudiants"][0]
    assert etu["email"] == ""
    assert etu["semestres"] == []
    assert donnees["version"] == 1


def test_donnees_exemple_est_construisible():
    for etu in donnees_exemple()["etudiants"]:
        assert vers_etudiant(etu).nom
        for sem in etu["semestres"]:
            s = vers_semestre(sem)
            assert s.moyenne() >= 0


def test_vers_etudiant_email_vide_devient_none():
    etu = vers_etudiant({"matricule": "ETU000001", "nom": "A", "email": ""})
    assert etu.email is None


def test_vers_ue_construit_les_ec():
    ue = vers_ue(
        {"code": "U1", "credits": 6, "ecs": [{"nom": "E1", "coefficient": 2, "note": 12}]}
    )
    assert ue.moyenne() == 12.0


def test_bulletin_de_construit_le_bon_contenu():
    donnees = _mini()
    b = bulletin_de(donnees["etudiants"][0], donnees["etudiants"][0]["semestres"][0])
    contenu = b.contenu()
    assert contenu["matricule"] == "ETU000001"
    assert contenu["moyenne"] == 15.0
    assert contenu["decision"] == "Validé"


# ---------------------------------------------------------------------------
# Statistiques
# ---------------------------------------------------------------------------


def test_statistiques_sur_le_jeu_mini():
    stats = statistiques(_mini())
    assert stats["effectif"] == 3
    assert stats["nb_semestres"] == 4
    assert stats["moyenne_promo"] == 11.5
    assert stats["taux_reussite"] == 50.0
    assert stats["mentions"] == {
        "Très bien": 0,
        "Bien": 2,
        "Assez bien": 0,
        "Passable": 0,
        "Ajourné": 2,
    }


def test_statistiques_donnees_vides():
    stats = statistiques(structure_vide())
    assert stats["effectif"] == 0
    assert stats["moyenne_promo"] == 0.0
    assert stats["taux_reussite"] == 0.0
    assert sum(stats["mentions"].values()) == 0


def test_statistiques_coherentes_sur_l_exemple():
    stats = statistiques(donnees_exemple())
    assert stats["effectif"] == 5
    assert stats["nb_semestres"] == 10
    assert sum(stats["mentions"].values()) == stats["nb_semestres"]
    assert 0 <= stats["taux_reussite"] <= 100


# ---------------------------------------------------------------------------
# Classement
# ---------------------------------------------------------------------------


def test_libelles_semestres():
    assert libelles_semestres(_mini()) == ["S1", "S2"]
    assert libelles_semestres(structure_vide()) == []


def test_classement_pour_libelle_s1():
    lignes = classement_pour_libelle(_mini(), "S1")
    assert [ligne["rang"] for ligne in lignes] == [1, 1, 3]  # ex aequo -> rang 3 sauté
    assert [ligne["matricule"] for ligne in lignes] == ["ETU000001", "ETU000002", "ETU000003"]
    assert lignes[0]["decision"] == "Validé"
    assert lignes[2]["decision"] == "Non validé"
    assert lignes[2]["mention"] == "Ajourné"


def test_classement_pour_libelle_s2():
    lignes = classement_pour_libelle(_mini(), "S2")
    assert len(lignes) == 1
    assert lignes[0]["moyenne"] == 9.0


def test_classement_libelle_inconnu_vide():
    assert classement_pour_libelle(_mini(), "S9") == []


# ---------------------------------------------------------------------------
# Mise en forme
# ---------------------------------------------------------------------------


def test_format_bulletin_texte_contient_les_infos():
    donnees = _mini()
    texte = bulletin_texte_de(
        donnees["etudiants"][0], donnees["etudiants"][0]["semestres"][0], "S1"
    )
    assert "BULLETIN DE NOTES — S1" in texte
    assert "ETU000001" in texte
    assert "15" in texte
    assert "Bien" in texte
    assert "Validé" in texte
    assert "U1" in texte


def test_format_bulletin_texte_sans_libelle():
    donnees = _mini()
    b = bulletin_de(donnees["etudiants"][1], donnees["etudiants"][1]["semestres"][0])
    texte = format_bulletin_texte(b)
    assert "BULLETIN DE NOTES" in texte
    assert "ETU000002" in texte


def test_format_classement_csv():
    lignes = classement_pour_libelle(_mini(), "S1")
    csv_texte = format_classement_csv(lignes)
    lignes_csv = csv_texte.strip().splitlines()
    assert lignes_csv[0] == "rang;matricule;nom;moyenne;mention;decision"
    assert lignes_csv[1].startswith("1;ETU000001;A;15")
    assert len(lignes_csv) == 4


# ---------------------------------------------------------------------------
# Service de mail simulé
# ---------------------------------------------------------------------------


def test_service_mail_ecrit_un_fichier(tmp_path):
    mail = ServiceMailLocal(tmp_path / "outbox")
    mail.envoyer("a@x", "Sujet", "Contenu")
    assert mail.nb_envois == 1
    fichier = mail.envois[0]["fichier"]
    contenu = fichier.read_text(encoding="utf-8")
    assert "À : a@x" in contenu
    assert "Sujet : Sujet" in contenu
    assert "Contenu" in contenu


def test_service_mail_fonctionne_avec_bulletin_publier(tmp_path):
    donnees = _mini()
    b = Bulletin(
        vers_etudiant(donnees["etudiants"][0]),
        vers_semestre(donnees["etudiants"][0]["semestres"][0]),
    )
    mail = ServiceMailLocal(tmp_path / "outbox")
    assert b.publier(mail) is True
    assert mail.nb_envois == 1
    assert mail.envois[0]["adresse"] == "a@x"


def test_service_mail_refus_sans_email(tmp_path):
    donnees = _mini()
    b = Bulletin(
        vers_etudiant(donnees["etudiants"][1]),
        vers_semestre(donnees["etudiants"][1]["semestres"][0]),
    )
    mail = ServiceMailLocal(tmp_path / "outbox")
    assert b.publier(mail) is False
    assert mail.nb_envois == 0
