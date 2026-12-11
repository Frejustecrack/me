"""Classement d'une promotion et publication des bulletins
(règles R7 et R8 du cahier des charges).

Correction apportée (voir RAPPORT_ANOMALIES.md) :
- R7 : les ex aequo reçoivent le même rang et le rang suivant est sauté
  (moyennes 15, 12, 12, 10 -> rangs 1, 2, 2, 4).
"""

from gestnotes.notes import mention


def classement(resultats):
    """Classe les étudiants par moyenne décroissante.

    Règle R7 :
    - `resultats` est une liste de couples (matricule, moyenne) ;
    - la fonction renvoie une liste de triplets (rang, matricule, moyenne)
      triée par moyenne décroissante ;
    - les ex aequo ont le même rang, et le rang suivant est sauté :
      moyennes 15, 12, 12, 10 -> rangs 1, 2, 2, 4 ;
    - une liste vide donne un classement vide.
    """
    if not resultats:
        return []

    tries = sorted(resultats, key=lambda r: r[1], reverse=True)
    tableau = []
    rang = 0
    moyenne_precedente = None
    for position, (matricule, moyenne) in enumerate(tries):
        if moyenne != moyenne_precedente:
            rang = position + 1
            moyenne_precedente = moyenne
        tableau.append((rang, matricule, moyenne))
    return tableau


class Bulletin:
    """Le bulletin d'un étudiant pour un semestre.

    Règle R8 :
    - le bulletin contient le matricule, le nom, la moyenne du semestre,
      la mention et la décision (« Validé » ou « Non validé ») ;
    - `publier(service_mail)` envoie le bulletin par e-mail en appelant
      `service_mail.envoyer(adresse, sujet, contenu)` UNE seule fois,
      et renvoie True ;
    - si l'étudiant n'a pas d'adresse e-mail, rien n'est envoyé
      et la méthode renvoie False.
    """

    def __init__(self, etudiant, semestre):
        self.etudiant = etudiant
        self.semestre = semestre

    def contenu(self):
        moyenne = self.semestre.moyenne()
        return {
            "matricule": self.etudiant.matricule,
            "nom": self.etudiant.nom,
            "moyenne": moyenne,
            "mention": mention(moyenne),
            "decision": "Validé" if self.semestre.est_valide() else "Non validé",
        }

    def publier(self, service_mail):
        if not self.etudiant.email:
            return False
        donnees = self.contenu()
        sujet = f"Bulletin de notes - {donnees['matricule']}"
        texte = (
            f"{donnees['nom']} : moyenne {donnees['moyenne']}/20, "
            f"{donnees['mention']}, {donnees['decision']}"
        )
        service_mail.envoyer(self.etudiant.email, sujet, texte)
        return True
