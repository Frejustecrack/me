"""Services de l'application GestNotes.

Statistiques de promotion, classement, mise en forme des bulletins,
exports (texte, CSV) et envoi simulé de mails (dossier « outbox »).
Aucune dépendance à tkinter : cette couche est entièrement testable.
"""

import csv
import io
from datetime import datetime
from pathlib import Path

from gestnotes.bulletin import classement as trier_resultats
from gestnotes.notes import mention
from gestnotes_app.storage import bulletin_de, vers_semestre

MENTIONS = ["Très bien", "Bien", "Assez bien", "Passable", "Ajourné"]


# ---------------------------------------------------------------------------
# Service de mail simulé
# ---------------------------------------------------------------------------


class ServiceMailLocal:
    """Simule un service d'envoi de mails : chaque envoi est écrit dans `dossier`.

    Interface compatible avec `Bulletin.publier(service_mail)` :
    la méthode `envoyer(adresse, sujet, contenu)` est appelée par le coeur métier.
    """

    def __init__(self, dossier):
        self.dossier = Path(dossier)
        self.envois = []

    def envoyer(self, adresse, sujet, contenu):
        self.dossier.mkdir(parents=True, exist_ok=True)
        horodatage = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        nom = f"{horodatage}-{adresse.replace('@', '_at_').replace('/', '_')}.txt"
        chemin = self.dossier / nom
        chemin.write_text(
            f"À : {adresse}\nSujet : {sujet}\n\n{contenu}\n", encoding="utf-8"
        )
        self.envois.append(
            {"adresse": adresse, "sujet": sujet, "contenu": contenu, "fichier": chemin}
        )
        return chemin

    @property
    def nb_envois(self):
        return len(self.envois)


# ---------------------------------------------------------------------------
# Statistiques de la promotion
# ---------------------------------------------------------------------------


def _moyennes_semestres(donnees):
    """Moyenne de chaque semestre de chaque étudiant."""
    moyennes = []
    for etu in donnees.get("etudiants", []):
        for sem in etu.get("semestres", []):
            try:
                moyennes.append(vers_semestre(sem).moyenne())
            except ValueError:
                continue  # semestre incomplet : ignoré dans les statistiques
    return moyennes


def statistiques(donnees):
    """Effectif, moyenne de la promotion, taux de réussite et répartition des mentions."""
    etudiants = donnees.get("etudiants", [])
    moyennes = _moyennes_semestres(donnees)

    valides = 0
    total = 0
    for etu in etudiants:
        for sem in etu.get("semestres", []):
            try:
                sem_obj = vers_semestre(sem)
            except ValueError:
                continue
            total += 1
            if sem_obj.est_valide():
                valides += 1

    mentions = {m: 0 for m in MENTIONS}
    for moy in moyennes:
        mentions[mention(moy)] += 1

    return {
        "effectif": len(etudiants),
        "nb_semestres": total,
        "moyenne_promo": round(sum(moyennes) / len(moyennes), 2) if moyennes else 0.0,
        "taux_reussite": round(100 * valides / total, 1) if total else 0.0,
        "mentions": mentions,
    }


# ---------------------------------------------------------------------------
# Classement de la promotion
# ---------------------------------------------------------------------------


def libelles_semestres(donnees):
    """Liste triée des libellés de semestres présents dans les données."""
    libelles = set()
    for etu in donnees.get("etudiants", []):
        for sem in etu.get("semestres", []):
            if sem.get("libelle"):
                libelles.add(sem["libelle"])
    return sorted(libelles)


def semestre_de(etu_donnees, libelle):
    """Premier semestre d'un étudiant portant ce libellé (ou None)."""
    for sem in etu_donnees.get("semestres", []):
        if sem.get("libelle") == libelle:
            return sem
    return None


def classement_pour_libelle(donnees, libelle):
    """Classement de la promotion pour un libellé de semestre (ex. « S1 »).

    Renvoie une liste de dictionnaires :
    {rang, matricule, nom, moyenne, mention, decision}.
    """
    resultats = []
    noms = {}
    decisions = {}
    for etu in donnees.get("etudiants", []):
        sem = semestre_de(etu, libelle)
        if sem is None:
            continue
        try:
            sem_obj = vers_semestre(sem)
        except ValueError:
            continue
        moyenne = sem_obj.moyenne()
        resultats.append((etu["matricule"], moyenne))
        noms[etu["matricule"]] = etu["nom"]
        decisions[etu["matricule"]] = (
            "Validé" if sem_obj.est_valide() else "Non validé"
        )

    return [
        {
            "rang": rang,
            "matricule": matricule,
            "nom": noms[matricule],
            "moyenne": moyenne,
            "mention": mention(moyenne),
            "decision": decisions[matricule],
        }
        for rang, matricule, moyenne in trier_resultats(resultats)
    ]


# ---------------------------------------------------------------------------
# Mise en forme et exports
# ---------------------------------------------------------------------------


def format_bulletin_texte(bulletin, libelle=""):
    """Bulletin complet sous forme de texte (e-mail, export fichier)."""
    donnees = bulletin.contenu()
    semestre = bulletin.semestre
    lignes = [
        "════════════════════════════════════════════",
        f"   BULLETIN DE NOTES{(' — ' + libelle) if libelle else ''}",
        "════════════════════════════════════════════",
        f"Matricule : {donnees['matricule']}",
        f"Nom       : {donnees['nom']}",
        "",
        f"Moyenne générale : {donnees['moyenne']} / 20",
        f"Mention          : {donnees['mention']}",
        f"Décision         : {donnees['decision']}",
        "──────────────────────────────────────────",
        "Détail des unités d'enseignement :",
    ]
    for ue in semestre.ues:
        statut = "validée" if ue.est_validee() else "non validée"
        lignes.append(f"  {ue.code} ({ue.credits:g} cr.) — moyenne {ue.moyenne():g}/20 — {statut}")
        for ec in ue.ecs:
            lignes.append(f"      · {ec.nom} (coef {ec.coefficient:g}) : {ec.note:g}/20")
    lignes.append("──────────────────────────────────────────")
    lignes.append(f"Crédits obtenus : {semestre.credits_obtenus():g}")
    return "\n".join(lignes)


def format_classement_csv(lignes):
    """Export CSV du classement (séparateur « ; » pour Excel FR)."""
    tampon = io.StringIO()
    ecrivain = csv.writer(tampon, delimiter=";")
    ecrivain.writerow(["rang", "matricule", "nom", "moyenne", "mention", "decision"])
    for ligne in lignes:
        ecrivain.writerow(
            [
                ligne["rang"],
                ligne["matricule"],
                ligne["nom"],
                ligne["moyenne"],
                ligne["mention"],
                ligne["decision"],
            ]
        )
    return tampon.getvalue()


def bulletin_texte_de(donnees_etudiant, donnees_semestre, libelle=""):
    """Raccourci : construit puis formate le bulletin d'un étudiant."""
    return format_bulletin_texte(
        bulletin_de(donnees_etudiant, donnees_semestre), libelle
    )
