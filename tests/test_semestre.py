"""Tests de la règle R6 : moyenne, validation et crédits d'un semestre."""

import pytest

from gestnotes.ue import EC, UE, Semestre


def _ue(code, credits, note):
    """Fabrique une UE mono-EC de moyenne `note`."""
    return UE(code, credits, [EC(f"{code}-EC", 1, note)])


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------


def test_semestre_valide_avec_une_ue():
    s = Semestre([_ue("UE1", 6, 12)])
    assert len(s.ues) == 1


def test_semestre_sans_ue_refuse():
    with pytest.raises(ValueError):
        Semestre([])


# ---------------------------------------------------------------------------
# Moyenne (pondérée par les crédits)
# ---------------------------------------------------------------------------


def test_semestre_moyenne_ponderee_par_credits():
    s = Semestre([_ue("UE1", 6, 10), _ue("UE2", 2, 20)])
    # (10*6 + 20*2) / 8 = 12.5
    assert s.moyenne() == 12.5


def test_semestre_moyenne_arrondie():
    s = Semestre([_ue("UE1", 3, 10), _ue("UE2", 2, 10.5)])
    # (10*3 + 10.5*2) / 5 = 10.2
    assert s.moyenne() == 10.2


def test_semestre_moyenne_une_seule_ue():
    s = Semestre([_ue("UE1", 6, 14)])
    assert s.moyenne() == 14.0


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def test_semestre_valide_moyenne_10_et_ues_conformes():
    s = Semestre([_ue("UE1", 6, 10), _ue("UE2", 6, 12)])
    assert s.est_valide() is True


def test_semestre_non_valide_moyenne_inferieure_a_10():
    s = Semestre([_ue("UE1", 6, 9), _ue("UE2", 6, 9)])
    assert s.est_valide() is False


def test_semestre_non_valide_si_ue_sous_8():
    s = Semestre([_ue("UE1", 1, 7.5), _ue("UE2", 3, 15)])
    assert s.moyenne() >= 10
    assert s.est_valide() is False


def test_semestre_valide_si_ue_exactement_8():
    """8 n'est pas strictement inférieur à 8 : le semestre reste validable."""
    s = Semestre([_ue("UE1", 1, 8), _ue("UE2", 3, 15)])
    assert s.est_valide() is True


# ---------------------------------------------------------------------------
# Crédits obtenus
# ---------------------------------------------------------------------------


def test_credits_obtenus_total_si_semestre_valide():
    s = Semestre([_ue("UE1", 6, 12), _ue("UE2", 4, 14)])
    assert s.credits_obtenus() == 10


def test_credits_obtenus_partiels_si_semestre_non_valide():
    s = Semestre([_ue("UE1", 6, 12), _ue("UE2", 4, 7)])
    assert s.est_valide() is False
    assert s.credits_obtenus() == 6


def test_credits_obtenus_aucun_si_aucune_ue_validee():
    s = Semestre([_ue("UE1", 6, 3), _ue("UE2", 4, 7)])
    assert s.credits_obtenus() == 0


def test_semestre_valide_donner_la_totalite_des_credits_meme_si_ue_non_validee():
    # UE2 a une note éliminatoire (non validée) mais une moyenne d'UE >= 8 :
    # le semestre est validé, la règle R6 donne alors la totalité des crédits.
    ue1 = _ue("UE1", 6, 12)
    ue2 = UE("UE2", 4, [EC("A", 1, 3), EC("B", 1, 18)])
    s = Semestre([ue1, ue2])
    assert ue2.est_validee() is False
    assert s.est_valide() is True
    assert s.credits_obtenus() == 10


def test_credits_obtenus_partiels_si_ue_avec_note_eliminatoire():
    # Semestre non validé : seuls les crédits des UE validées sont obtenus.
    ue1 = _ue("UE1", 6, 12)
    ue2 = UE("UE2", 4, [EC("A", 1, 3), EC("B", 1, 9)])
    s = Semestre([ue1, ue2])
    assert ue2.est_validee() is False
    assert s.est_valide() is False
    assert s.credits_obtenus() == 6
