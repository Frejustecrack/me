"""Tests de la règle R4 : matricule et nom d'un étudiant."""

import pytest

from gestnotes.etudiant import Etudiant


# ---------------------------------------------------------------------------
# Matricule
# ---------------------------------------------------------------------------


def test_matricule_valide_accepte():
    etu = Etudiant("ETU123456", "Alice")
    assert etu.matricule == "ETU123456"


def test_matricule_exactement_six_chiffres():
    etu = Etudiant("ETU000001", "Bob")
    assert etu.matricule == "ETU000001"


def test_matricule_cinq_chiffres_refuse():
    with pytest.raises(ValueError):
        Etudiant("ETU12345", "Alice")


def test_matricule_sept_chiffres_refuse():
    """Régression défaut R4 : le motif devait être ancré en fin aussi."""
    with pytest.raises(ValueError):
        Etudiant("ETU1234567", "Alice")


def test_matricule_avec_suffixe_refuse():
    with pytest.raises(ValueError):
        Etudiant("ETU123456X", "Alice")


def test_matricule_avec_prefixe_refuse():
    with pytest.raises(ValueError):
        Etudiant("XETU123456", "Alice")


def test_matricule_minuscule_refuse():
    with pytest.raises(ValueError):
        Etudiant("etu123456", "Alice")


def test_matricule_lettre_a_la_place_de_chiffre_refuse():
    with pytest.raises(ValueError):
        Etudiant("ETU12345A", "Alice")


def test_matricule_non_chaine_refuse():
    with pytest.raises(ValueError):
        Etudiant(123456, "Alice")


def test_matricule_vide_refuse():
    with pytest.raises(ValueError):
        Etudiant("", "Alice")


# ---------------------------------------------------------------------------
# Nom
# ---------------------------------------------------------------------------


def test_nom_enregistre():
    etu = Etudiant("ETU123456", "Alice Dupont")
    assert etu.nom == "Alice Dupont"


def test_nom_est_debarasse_des_espaces_exterieurs():
    etu = Etudiant("ETU123456", "  Alice  ")
    assert etu.nom == "Alice"


def test_nom_vide_refuse():
    with pytest.raises(ValueError):
        Etudiant("ETU123456", "")


def test_nom_espaces_seulement_refuse():
    """Régression défaut R4 : «    » doit être refusé comme nom vide."""
    with pytest.raises(ValueError):
        Etudiant("ETU123456", "   ")


def test_nom_non_chaine_refuse():
    with pytest.raises(ValueError):
        Etudiant("ETU123456", 42)


# ---------------------------------------------------------------------------
# E-mail et représentation
# ---------------------------------------------------------------------------


def test_email_facultatif_absent():
    etu = Etudiant("ETU123456", "Alice")
    assert etu.email is None


def test_email_facultatif_present():
    etu = Etudiant("ETU123456", "Alice", "alice@univ.bj")
    assert etu.email == "alice@univ.bj"


def test_repr_contient_matricule_et_nom():
    etu = Etudiant("ETU123456", "Alice")
    assert "ETU123456" in repr(etu)
    assert "Alice" in repr(etu)
