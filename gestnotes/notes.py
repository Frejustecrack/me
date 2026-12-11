"""Fonctions de calcul sur les notes (règles R1 à R3 du cahier des charges).

Corrections apportées (voir RAPPORT_ANOMALIES.md) :
- R1 : la borne supérieure 20 est incluse (bornes incluses) ;
- R2 : listes vides, longueurs différentes et coefficients non numériques
  lèvent correctement une ValueError ;
- R3 : une moyenne de 12 exactement donne « Assez bien ».
"""

NOTE_MIN = 0
NOTE_MAX = 20


def valider_note(note):
    """Vérifie qu'une note est valide et la renvoie.

    Règle R1 : une note est un nombre (entier ou décimal) compris entre
    0 et 20, bornes incluses. Sinon, une ValueError est levée.
    """
    if isinstance(note, bool) or not isinstance(note, (int, float)):
        raise ValueError("Une note doit être un nombre")
    if not (NOTE_MIN <= note <= NOTE_MAX):
        raise ValueError(f"Note hors limites : {note}")
    return note


def _valider_coefficient(coef):
    """Vérifie qu'un coefficient est un nombre strictement positif.

    Règle R2 : tout autre cas lève une ValueError.
    """
    if isinstance(coef, bool) or not isinstance(coef, (int, float)):
        raise ValueError("Un coefficient doit être un nombre")
    if coef <= 0:
        raise ValueError("Un coefficient doit être strictement positif")
    return coef


def moyenne_ponderee(notes, coefficients):
    """Calcule la moyenne pondérée d'une liste de notes.

    Règle R2 :
    - moyenne = somme(note x coefficient) / somme(coefficients) ;
    - chaque note doit être valide (règle R1) ;
    - chaque coefficient doit être strictement positif ;
    - les deux listes doivent être non vides et de même longueur ;
    - dans tous les autres cas, une ValueError est levée ;
    - le résultat est arrondi à 2 décimales.
    """
    if notes is None or coefficients is None:
        raise ValueError("Les listes de notes et de coefficients sont obligatoires")
    if len(notes) == 0 or len(coefficients) == 0:
        raise ValueError("Les listes de notes et de coefficients ne doivent pas être vides")
    if len(notes) != len(coefficients):
        raise ValueError(
            "Les listes de notes et de coefficients doivent avoir la même longueur"
        )

    total = 0
    somme_coef = 0
    for note, coef in zip(notes, coefficients):
        valider_note(note)
        _valider_coefficient(coef)
        total += note * coef
        somme_coef += coef
    return round(total / somme_coef, 2)


def mention(moyenne):
    """Renvoie la mention correspondant à une moyenne.

    Règle R3 :
    - moins de 10          : « Ajourné »
    - de 10 à moins de 12  : « Passable »
    - de 12 à moins de 14  : « Assez bien »
    - de 14 à moins de 16  : « Bien »
    - 16 et plus           : « Très bien »
    """
    if moyenne < 10:
        return "Ajourné"
    if moyenne < 12:
        return "Passable"
    if moyenne < 14:
        return "Assez bien"
    if moyenne < 16:
        return "Bien"
    return "Très bien"
