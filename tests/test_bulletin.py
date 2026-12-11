"""Tests des règles R7 et R8 : classement et publication du bulletin."""

import pytest

from gestnotes.bulletin import Bulletin, classement
from gestnotes.etudiant import Etudiant
from gestnotes.ue import EC, UE, Semestre


class ServiceMailTest:
    """Double de test : mémorise les appels à envoyer()."""

    def __init__(self):
        self.appels = []

    def envoyer(self, adresse, sujet, contenu):
        self.appels.append((adresse, sujet, contenu))


def _semestre(note=12.0):
    return Semestre([UE("UE1", 6, [EC("EC1", 1, note)])])


# ---------------------------------------------------------------------------
# R7 - classement
# ---------------------------------------------------------------------------


def test_classement_liste_vide():
    assert classement([]) == []


def test_classement_un_seul_etudiant():
    assert classement([("ETU000001", 12)]) == [(1, "ETU000001", 12)]


def test_classement_trie_par_moyenne_decroissante():
    res = [("ETU000001", 10), ("ETU000002", 15), ("ETU000003", 12)]
    assert classement(res) == [
        (1, "ETU000002", 15),
        (2, "ETU000003", 12),
        (3, "ETU000001", 10),
    ]


def test_classement_ex_aequo_meme_rang_et_rang_sauté():
    """Régression défaut R7 : 15, 12, 12, 10 -> 1, 2, 2, 4."""
    res = [("A", 12), ("B", 15), ("C", 10), ("D", 12)]
    rangs = [(r, m) for (r, m, _) in classement(res)]
    assert rangs == [(1, "B"), (2, "A"), (2, "D"), (4, "C")]


def test_classement_tous_ex_aequo():
    res = [("A", 12), ("B", 12), ("C", 12)]
    assert [r for (r, _, _) in classement(res)] == [1, 1, 1]


def test_classement_deux_groupes_ex_aequo():
    res = [("A", 8), ("B", 12), ("C", 8), ("D", 12)]
    rangs = {matricule: rang for (rang, matricule, _) in classement(res)}
    assert rangs == {"B": 1, "D": 1, "A": 3, "C": 3}


def test_classement_conserve_matricules_et_moyennes():
    res = [("ETU000009", 12.5)]
    rang, matricule, moyenne = classement(res)[0]
    assert (rang, matricule, moyenne) == (1, "ETU000009", 12.5)


def test_classement_ne_modifie_pas_la_liste_initiale():
    res = [("A", 10), ("B", 15)]
    classement(res)
    assert res == [("A", 10), ("B", 15)]


# ---------------------------------------------------------------------------
# R8 - bulletin
# ---------------------------------------------------------------------------


def test_bulletin_contient_les_cinq_champs():
    etu = Etudiant("ETU123456", "Alice", "alice@univ.bj")
    b = Bulletin(etu, _semestre(12))
    contenu = b.contenu()
    assert set(contenu) == {"matricule", "nom", "moyenne", "mention", "decision"}
    assert contenu["matricule"] == "ETU123456"
    assert contenu["nom"] == "Alice"
    assert contenu["moyenne"] == 12.0
    assert contenu["mention"] == "Assez bien"
    assert contenu["decision"] == "Validé"


def test_bulletin_decision_non_valide():
    etu = Etudiant("ETU123456", "Alice")
    b = Bulletin(etu, _semestre(8))
    assert b.contenu()["decision"] == "Non validé"


def test_bulletin_mention_calculée_sur_la_moyenne():
    etu = Etudiant("ETU123456", "Alice")
    b = Bulletin(etu, _semestre(16))
    assert b.contenu()["mention"] == "Très bien"


def test_publier_appelle_le_service_une_seule_fois():
    etu = Etudiant("ETU123456", "Alice", "alice@univ.bj")
    b = Bulletin(etu, _semestre(12))
    mail = ServiceMailTest()
    assert b.publier(mail) is True
    assert len(mail.appels) == 1


def test_publier_arguments_corrects():
    etu = Etudiant("ETU123456", "Alice", "alice@univ.bj")
    b = Bulletin(etu, _semestre(12))
    mail = ServiceMailTest()
    b.publier(mail)
    adresse, sujet, contenu = mail.appels[0]
    assert adresse == "alice@univ.bj"
    assert "ETU123456" in sujet
    assert "Alice" in contenu
    assert "12" in contenu
    assert "Assez bien" in contenu
    assert "Validé" in contenu


def test_publier_sans_email_ne_rien_envoyer():
    etu = Etudiant("ETU123456", "Alice")
    b = Bulletin(etu, _semestre(12))
    mail = ServiceMailTest()
    assert b.publier(mail) is False
    assert mail.appels == []


def test_publier_email_vide_ne_rien_envoyer():
    etu = Etudiant("ETU123456", "Alice", "")
    b = Bulletin(etu, _semestre(12))
    mail = ServiceMailTest()
    assert b.publier(mail) is False
    assert mail.appels == []


def test_publier_envoie_le_bon_texte():
    etu = Etudiant("ETU123456", "Alice", "alice@univ.bj")
    b = Bulletin(etu, _semestre(14))
    mail = ServiceMailTest()
    b.publier(mail)
    _, _, contenu = mail.appels[0]
    assert contenu == "Alice : moyenne 14.0/20, Bien, Validé"
