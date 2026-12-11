"""L'étudiant (règle R4 du cahier des charges).

Correction apportée (voir RAPPORT_ANOMALIES.md) :
- le matricule doit être EXACTEMENT « ETU » + 6 chiffres (motif ancré) ;
- un nom composé uniquement d'espaces est refusé.
"""

import re

MATRICULE_PATTERN = re.compile(r"ETU\d{6}")


class Etudiant:
    """Un étudiant inscrit.

    Règle R4 :
    - le matricule est composé de « ETU » suivi d'exactement 6 chiffres
      (exemple : ETU123456) ;
    - le nom ne peut pas être vide ni composé uniquement d'espaces ;
      il est enregistré sans les espaces au début et à la fin ;
    - l'adresse e-mail est facultative (None si absente) ;
    - en cas de donnée invalide, une ValueError est levée.
    """

    def __init__(self, matricule, nom, email=None):
        if not isinstance(matricule, str) or not MATRICULE_PATTERN.fullmatch(matricule):
            raise ValueError(f"Matricule invalide : {matricule}")
        if not isinstance(nom, str) or not nom.strip():
            raise ValueError("Le nom est obligatoire")
        self.matricule = matricule
        self.nom = nom.strip()
        self.email = email

    def __repr__(self):
        return f"Etudiant({self.matricule}, {self.nom})"
