"""Tests des règles R1 à R3 : validation des notes, moyenne pondérée, mention."""

import math

import pytest

from gestnotes.notes import NOTE_MAX, NOTE_MIN, mention, moyenne_ponderee, valider_note


# ---------------------------------------------------------------------------
# R1 - validation d'une note
# ---------------------------------------------------------------------------


def test_note_entiere_valide_est_renvoyee():
    assert valider_note(12) == 12


def test_note_decimale_valide_est_renvoyee():
    assert valider_note(14.5) == 14.5


def test_borne_inferieure_0_acceptee():
    assert valider_note(0) == 0


def test_borne_superieure_20_acceptee():
    """Régression défaut R1 : la note 20 est une borne incluse."""
    assert valider_note(20) == 20


def test_borne_superieure_20_flottant_acceptee():
    assert valider_note(20.0) == 20.0


def test_note_negative_refusee():
    with pytest.raises(ValueError):
        valider_note(-0.5)


def test_note_strictement_superieure_a_20_refusee():
    with pytest.raises(ValueError):
        valider_note(20.5)


def test_note_21_refusee():
    with pytest.raises(ValueError):
        valider_note(21)


def test_note_chaine_refusee():
    with pytest.raises(ValueError):
        valider_note("12")


def test_note_none_refusee():
    with pytest.raises(ValueError):
        valider_note(None)


def test_note_bool_true_refusee():
    with pytest.raises(ValueError):
        valider_note(True)


def test_note_bool_false_refusee():
    with pytest.raises(ValueError):
        valider_note(False)


def test_note_liste_refusee():
    with pytest.raises(ValueError):
        valider_note([12])


def test_note_nan_refusee():
    with pytest.raises(ValueError):
        valider_note(math.nan)


def test_note_infinie_refusee():
    with pytest.raises(ValueError):
        valider_note(math.inf)


def test_les_borne_sont_0_et_20():
    assert NOTE_MIN == 0
    assert NOTE_MAX == 20


# ---------------------------------------------------------------------------
# R2 - moyenne pondérée
# ---------------------------------------------------------------------------


def test_moyenne_simple_de_deux_notes():
    assert moyenne_ponderee([10, 20], [1, 1]) == 15.0


def test_moyenne_ponderee_reelle():
    assert moyenne_ponderee([8, 16], [1, 3]) == 14.0


def test_moyenne_arrondie_a_deux_decimales():
    assert moyenne_ponderee([10, 10.5], [1, 2]) == 10.33


def test_moyenne_un_seul_couple():
    assert moyenne_ponderee([15], [2]) == 15.0


def test_moyenne_avec_notes_aux_bornes():
    assert moyenne_ponderee([0, 20], [1, 1]) == 10.0


def test_moyenne_note_invalide_leve_value_error():
    with pytest.raises(ValueError):
        moyenne_ponderee([21, 10], [1, 1])


def test_moyenne_note_non_numerique_leve_value_error():
    with pytest.raises(ValueError):
        moyenne_ponderee(["10", 10], [1, 1])


def test_moyenne_coefficient_nul_refuse():
    with pytest.raises(ValueError):
        moyenne_ponderee([10, 12], [1, 0])


def test_moyenne_coefficient_negatif_refuse():
    with pytest.raises(ValueError):
        moyenne_ponderee([10, 12], [1, -2])


def test_moyenne_coefficient_non_numerique_refuse():
    """Régression défaut R2 : TypeError -> ValueError."""
    with pytest.raises(ValueError):
        moyenne_ponderee([10, 12], [1, "2"])


def test_moyenne_coefficient_bool_refuse():
    with pytest.raises(ValueError):
        moyenne_ponderee([10, 12], [1, True])


def test_moyenne_listes_vides_refusees():
    """Régression défaut R2 : les listes vides lèvent ValueError."""
    with pytest.raises(ValueError):
        moyenne_ponderee([], [])


def test_moyenne_notes_vides_refusees():
    with pytest.raises(ValueError):
        moyenne_ponderee([], [1, 2])


def test_moyenne_coefficients_vides_refuses():
    with pytest.raises(ValueError):
        moyenne_ponderee([10, 12], [])


def test_moyenne_notes_plus_longues_refusee():
    """Régression défaut R2 : zip() tronquait silencieusement."""
    with pytest.raises(ValueError):
        moyenne_ponderee([10, 12, 14], [1, 2])


def test_moyenne_coefficients_plus_longs_refusee():
    with pytest.raises(ValueError):
        moyenne_ponderee([10, 12], [1, 2, 3])


def test_moyenne_listes_none_refusees():
    with pytest.raises(ValueError):
        moyenne_ponderee(None, None)


# ---------------------------------------------------------------------------
# R3 - mention
# ---------------------------------------------------------------------------


def test_mention_zero():
    assert mention(0) == "Ajourné"


def test_mention_juste_sous_10():
    assert mention(9.99) == "Ajourné"


def test_mention_exactement_10():
    assert mention(10) == "Passable"


def test_mention_juste_sous_12():
    assert mention(11.99) == "Passable"


def test_mention_exactement_12():
    """Régression défaut R3 : 12 donne « Assez bien », pas « Passable »."""
    assert mention(12) == "Assez bien"


def test_mention_juste_sous_14():
    assert mention(13.99) == "Assez bien"


def test_mention_exactement_14():
    assert mention(14) == "Bien"


def test_mention_juste_sous_16():
    assert mention(15.99) == "Bien"


def test_mention_exactement_16():
    assert mention(16) == "Très bien"


def test_mention_20():
    assert mention(20) == "Très bien"
