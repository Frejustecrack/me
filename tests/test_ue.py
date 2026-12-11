"""Tests de la règle R5 : EC, UE, validation et note éliminatoire."""

import pytest

from gestnotes.ue import NOTE_ELIMINATOIRE, EC, UE


# ---------------------------------------------------------------------------
# EC
# ---------------------------------------------------------------------------


def test_ec_valide():
    ec = EC("Algorithmique", 3, 14.5)
    assert ec.nom == "Algorithmique"
    assert ec.coefficient == 3
    assert ec.note == 14.5


def test_ec_coefficient_nul_refuse():
    with pytest.raises(ValueError):
        EC("Algo", 0, 10)


def test_ec_coefficient_negatif_refuse():
    with pytest.raises(ValueError):
        EC("Algo", -1, 10)


def test_ec_coefficient_non_numerique_refuse():
    with pytest.raises(ValueError):
        EC("Algo", "3", 10)


def test_ec_note_invalide_refusee():
    with pytest.raises(ValueError):
        EC("Algo", 3, 21)


def test_ec_note_20_acceptee():
    assert EC("Algo", 3, 20).note == 20


def test_ec_note_0_acceptee():
    assert EC("Algo", 3, 0).note == 0


# ---------------------------------------------------------------------------
# UE : construction et moyenne
# ---------------------------------------------------------------------------


def test_ue_valide_avec_un_ec():
    ue = UE("UE1", 6, [EC("Algo", 3, 12)])
    assert ue.code == "UE1"
    assert ue.credits == 6


def test_ue_sans_ec_refusee():
    with pytest.raises(ValueError):
        UE("UE1", 6, [])


def test_ue_credits_nuls_refuses():
    with pytest.raises(ValueError):
        UE("UE1", 0, [EC("Algo", 3, 12)])


def test_ue_credits_negatifs_refuses():
    with pytest.raises(ValueError):
        UE("UE1", -3, [EC("Algo", 3, 12)])


def test_ue_moyenne_simple():
    ue = UE("UE1", 6, [EC("A", 1, 10), EC("B", 1, 20)])
    assert ue.moyenne() == 15.0


def test_ue_moyenne_ponderee_par_coefficients():
    ue = UE("UE1", 6, [EC("A", 1, 8), EC("B", 3, 16)])
    assert ue.moyenne() == 14.0


def test_ue_moyenne_arrondie():
    ue = UE("UE1", 6, [EC("A", 1, 10), EC("B", 2, 10.5)])
    assert ue.moyenne() == 10.33


# ---------------------------------------------------------------------------
# UE : note éliminatoire et validation (R5)
# ---------------------------------------------------------------------------


def test_note_strictement_inferieure_a_5_est_eliminatoire():
    ue = UE("UE1", 6, [EC("A", 1, 4.9)])
    assert ue.a_note_eliminatoire() is True


def test_note_exactement_5_n_est_pas_eliminatoire():
    """Régression défaut R5 : 5 n'est PAS strictement inférieur à 5."""
    ue = UE("UE1", 6, [EC("A", 1, 5)])
    assert ue.a_note_eliminatoire() is False


def test_note_superieure_a_5_n_est_pas_eliminatoire():
    ue = UE("UE1", 6, [EC("A", 1, 5.5)])
    assert ue.a_note_eliminatoire() is False


def test_seuil_eliminatoire_est_5():
    assert NOTE_ELIMINATOIRE == 5


def test_ue_validee_moyenne_10_sans_eliminatoire():
    ue = UE("UE1", 6, [EC("A", 1, 10)])
    assert ue.est_validee() is True


def test_ue_non_validee_moyenne_inferieure_a_10():
    ue = UE("UE1", 6, [EC("A", 1, 9.5)])
    assert ue.est_validee() is False


def test_ue_non_validee_malgre_bonne_moyenne_si_note_eliminatoire():
    ue = UE("UE1", 6, [EC("A", 1, 4), EC("B", 1, 18)])
    assert ue.moyenne() >= 10
    assert ue.est_validee() is False


def test_ue_validee_avec_note_5_exactement():
    """Une note de 5 avec une bonne moyenne valide l'UE (défaut R5 corrigé)."""
    ue = UE("UE1", 6, [EC("A", 1, 5), EC("B", 1, 15)])
    assert ue.est_validee() is True
