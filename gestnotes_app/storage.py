"""Persistance des données de GestNotes (fichier JSON).

Schéma du fichier de données :

{
  "version": 1,
  "etudiants": [
    {
      "matricule": "ETU102345", "nom": "Adjovi Mariam",
      "email": "mariam.adjovi@etu.uac.bj",
      "semestres": [
        {
          "libelle": "S1",
          "ues": [
            {
              "code": "MATH101", "credits": 6,
              "ecs": [{"nom": "Analyse", "coefficient": 3, "note": 14.5}]
            }
          ]
        }
      ]
    }
  ]
}
"""

import json
import os
from pathlib import Path

from gestnotes.bulletin import Bulletin
from gestnotes.etudiant import Etudiant
from gestnotes.ue import EC, UE, Semestre

VERSION_SCHEMA = 1


def dossier_donnees():
    """Dossier de données : $GESTNOTES_DATA si défini, sinon <racine du projet>/data."""
    env = os.environ.get("GESTNOTES_DATA")
    if env:
        return Path(env).expanduser()
    return Path(__file__).resolve().parent.parent / "data"


def structure_vide():
    return {"version": VERSION_SCHEMA, "etudiants": []}


# ---------------------------------------------------------------------------
# Préférences d'affichage (thème), stockées à côté des données
# ---------------------------------------------------------------------------


def _chemin_preferences(depot):
    return depot.chemin.parent / "preferences.json"


def charger_theme(depot, defaut="sombre"):
    """Lit le thème mémorisé (« sombre » ou « clair »), ou `defaut`."""
    try:
        with open(_chemin_preferences(depot), encoding="utf-8") as f:
            donnees = json.load(f)
        theme = donnees.get("theme")
        return theme if theme in ("sombre", "clair") else defaut
    except (OSError, ValueError):
        return defaut


def sauver_theme(depot, nom):
    """Mémorise le thème choisi ; jamais bloquant pour l'application."""
    try:
        chemin = _chemin_preferences(depot)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(
            json.dumps({"theme": nom}, ensure_ascii=False), encoding="utf-8"
        )
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Construction des objets du coeur métier à partir des dictionnaires
# ---------------------------------------------------------------------------


def vers_etudiant(d):
    """Construit un `Etudiant` à partir d'un dictionnaire."""
    return Etudiant(d["matricule"], d["nom"], d.get("email") or None)


def vers_ec(d):
    """Construit un `EC` à partir d'un dictionnaire."""
    return EC(d["nom"], d["coefficient"], d["note"])


def vers_ue(d):
    """Construit une `UE` à partir d'un dictionnaire."""
    return UE(d["code"], d["credits"], [vers_ec(e) for e in d["ecs"]])


def vers_semestre(d):
    """Construit un `Semestre` à partir d'un dictionnaire."""
    return Semestre([vers_ue(u) for u in d["ues"]])


def bulletin_de(etudiant_d, semestre_d):
    """Construit le `Bulletin` d'un étudiant pour un semestre."""
    return Bulletin(vers_etudiant(etudiant_d), vers_semestre(semestre_d))


# ---------------------------------------------------------------------------
# Dépôt de données
# ---------------------------------------------------------------------------


class DepotDonnees:
    """Charge et sauvegarde les données dans un fichier JSON."""

    def __init__(self, chemin=None):
        self.chemin = Path(chemin) if chemin else dossier_donnees() / "donnees.json"

    def charger(self):
        """Charge les données ; crée un jeu d'exemple au premier lancement."""
        if not self.chemin.exists():
            donnees = donnees_exemple()
            self.sauvegarder(donnees)
            return donnees
        try:
            with open(self.chemin, encoding="utf-8") as f:
                donnees = json.load(f)
        except (json.JSONDecodeError, OSError) as exc:
            raise ValueError(f"Fichier de données illisible : {self.chemin}") from exc
        return _normaliser(donnees)

    def sauvegarder(self, donnees):
        """Sauvegarde atomique des données dans le fichier JSON."""
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        temporaire = self.chemin.with_suffix(".tmp")
        with open(temporaire, "w", encoding="utf-8") as f:
            json.dump(donnees, f, ensure_ascii=False, indent=2)
        temporaire.replace(self.chemin)


def _normaliser(donnees):
    """Complète les champs manquants d'un dictionnaire de données."""
    if not isinstance(donnees, dict):
        raise ValueError("Structure de données invalide")
    donnees.setdefault("version", VERSION_SCHEMA)
    donnees.setdefault("etudiants", [])
    for etu in donnees["etudiants"]:
        etu.setdefault("email", "")
        etu.setdefault("semestres", [])
        for sem in etu["semestres"]:
            sem.setdefault("libelle", "S?")
            sem.setdefault("ues", [])
            for ue in sem["ues"]:
                ue.setdefault("ecs", [])
    return donnees


# ---------------------------------------------------------------------------
# Données d'exemple (premier lancement)
# ---------------------------------------------------------------------------

_NOTES_S1 = {
    "ETU102345": [(15.5, 16), (17, 16.5), (14, 15)],          # très bon niveau
    "ETU104521": [(11, 12), (12.5, 11), (10.5, 12)],          # milieu de promo
    "ETU108763": [(7, 8.5), (4.5, 9), (11, 10.5)],            # note éliminatoire
    "ETU109812": [(18, 17.5), (19, 18.5), (16, 17)],          # excellent
    "ETU110238": [(9.5, 10), (10, 9), (12, 10)],              # sans e-mail
}

_NOTES_S2 = {
    "ETU102345": [(14.5, 15), (16, 15.5), (13.5, 14.5)],
    "ETU104521": [(12, 11.5), (10.5, 12), (13, 11)],
    "ETU108763": [(10, 11), (11.5, 12), (9, 10.5)],
    "ETU109812": [(17, 18), (18.5, 17.5), (16.5, 17)],
    "ETU110238": [(8, 7.5), (9, 10), (11, 9.5)],
}

_UES_S1 = [
    ("MATH101", 6, [("Analyse", 3), ("Algèbre", 2)]),
    ("INFO101", 6, [("Algorithmique", 3), ("Programmation", 2)]),
    ("HUM101", 4, [("Anglais", 2), ("Méthodologie", 2)]),
]

_UES_S2 = [
    ("MATH201", 6, [("Probabilités", 3), ("Statistiques", 2)]),
    ("INFO201", 6, [("Bases de données", 3), ("Réseaux", 2)]),
    ("HUM201", 4, [("Communication", 2), ("Économie", 2)]),
]


def _semestre_exemple(libelle, gabarit_ues, notes):
    ues = []
    for (code, credits, ecs), paires in zip(gabarit_ues, notes):
        ues.append(
            {
                "code": code,
                "credits": credits,
                "ecs": [
                    {"nom": nom, "coefficient": coef, "note": note}
                    for (nom, coef), note in zip(ecs, paires)
                ],
            }
        )
    return {"libelle": libelle, "ues": ues}


def donnees_exemple():
    """Un petit jeu de données vivant pour démarrer l'application."""
    etudiants = [
        ("ETU102345", "Adjovi Mariam", "mariam.adjovi@etu.uac.bj"),
        ("ETU104521", "Hounkpatin Grâce", "grace.hounkpatin@etu.uac.bj"),
        ("ETU108763", "Dossou Yannick", "yannick.dossou@etu.uac.bj"),
        ("ETU109812", "Sossou Prudence", "prudence.sossou@etu.uac.bj"),
        ("ETU110238", "Agbodjan Lionel", ""),
    ]
    return {
        "version": VERSION_SCHEMA,
        "etudiants": [
            {
                "matricule": matricule,
                "nom": nom,
                "email": email,
                "semestres": [
                    _semestre_exemple("S1", _UES_S1, _NOTES_S1[matricule]),
                    _semestre_exemple("S2", _UES_S2, _NOTES_S2[matricule]),
                ],
            }
            for matricule, nom, email in etudiants
        ],
    }
