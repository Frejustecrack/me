"""Exemple de tests fourni pour démarrer le TP.

Lancer tous les tests :   pytest -v
"""
import pytest

from gestnotes.notes import valider_note


def test_une_note_de_12_est_valide():
    assert valider_note(12) == 12


def test_une_note_negative_est_refusee():
    with pytest.raises(ValueError):
        valider_note(-1)


# À vous de jouer : créez vos propres fichiers test_*.py dans ce dossier.
