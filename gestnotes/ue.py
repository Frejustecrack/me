"""Éléments constitutifs (EC), unités d'enseignement (UE) et semestre
(règles R5 et R6 du cahier des charges).

Correction apportée (voir RAPPORT_ANOMALIES.md) :
- R5 : la note éliminatoire est strictement inférieure à 5 ;
  une note de 5 exactement n'est PAS éliminatoire.
"""

from gestnotes.notes import _valider_coefficient, moyenne_ponderee, valider_note

NOTE_ELIMINATOIRE = 5


class EC:
    """Un élément constitutif : un nom, un coefficient et une note."""

    def __init__(self, nom, coefficient, note):
        _valider_coefficient(coefficient)
        self.nom = nom
        self.coefficient = coefficient
        self.note = valider_note(note)


class UE:
    """Une unité d'enseignement composée d'un ou plusieurs EC.

    Règle R5 :
    - la moyenne de l'UE est la moyenne pondérée des notes de ses EC ;
    - une UE est validée si sa moyenne est supérieure ou égale à 10
      ET si aucune note d'EC n'est strictement inférieure à 5
      (une note < 5 est éliminatoire) ;
    - une UE doit avoir au moins un EC, sinon ValueError.
    """

    def __init__(self, code, credits, ecs):
        if not ecs:
            raise ValueError("Une UE doit contenir au moins un EC")
        if (
            isinstance(credits, bool)
            or not isinstance(credits, (int, float))
            or credits <= 0
        ):
            raise ValueError("Le nombre de crédits doit être positif")
        self.code = code
        self.credits = credits
        self.ecs = list(ecs)

    def moyenne(self):
        return moyenne_ponderee(
            [ec.note for ec in self.ecs], [ec.coefficient for ec in self.ecs]
        )

    def a_note_eliminatoire(self):
        return any(ec.note < NOTE_ELIMINATOIRE for ec in self.ecs)

    def est_validee(self):
        return self.moyenne() >= 10 and not self.a_note_eliminatoire()


class Semestre:
    """Un semestre : l'ensemble des UE suivies par un étudiant.

    Règle R6 :
    - la moyenne du semestre est la moyenne des moyennes d'UE,
      pondérée par les crédits de chaque UE ;
    - le semestre est validé si sa moyenne est supérieure ou égale à 10
      ET si aucune UE n'a une moyenne strictement inférieure à 8 ;
    - les crédits obtenus sont la somme des crédits des UE validées,
      ou la totalité des crédits si le semestre est validé.
    """

    def __init__(self, ues):
        if not ues:
            raise ValueError("Un semestre doit contenir au moins une UE")
        self.ues = list(ues)

    def moyenne(self):
        return moyenne_ponderee(
            [ue.moyenne() for ue in self.ues], [ue.credits for ue in self.ues]
        )

    def est_valide(self):
        if self.moyenne() < 10:
            return False
        return all(ue.moyenne() >= 8 for ue in self.ues)

    def credits_obtenus(self):
        if self.est_valide():
            return sum(ue.credits for ue in self.ues)
        return sum(ue.credits for ue in self.ues if ue.est_validee())
