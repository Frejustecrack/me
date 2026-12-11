"""Vue « Étudiants » : liste, recherche et fiche étudiant (ajout / modification / suppression)."""

import tkinter as tk
from tkinter import messagebox, ttk

from gestnotes.etudiant import Etudiant
from gestnotes_app.storage import vers_semestre
from gestnotes_app.theme import COULEURS, police
from gestnotes_app.widgets import (
    ChampFormulaire,
    bouton_contour,
    bouton_plein,
    en_tete,
    lignes_alternées,
    tableau,
)


class VueEtudiants(tk.Frame):
    """Gestion des étudiants inscrits."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=COULEURS["fond"])
        self.app = app
        self.matricule_en_cours = None  # None => création
        en_tete(
            self,
            "Étudiants",
            "Consulter la promotion, ajouter ou modifier une fiche étudiant",
        )

        corps = tk.Frame(self, bg=COULEURS["fond"])
        corps.pack(fill="both", expand=True, padx=28, pady=(0, 18))
        corps.columnconfigure(0, weight=3)
        corps.columnconfigure(1, weight=2)
        corps.rowconfigure(1, weight=1)

        # --- recherche ---
        recherche = tk.Frame(corps, bg=COULEURS["fond"])
        recherche.grid(row=0, column=0, sticky="ew", padx=(0, 12), pady=(0, 10))
        tk.Label(
            recherche, text="Rechercher :", font=police(9, True),
            bg=COULEURS["fond"], fg=COULEURS["texte_faible"],
        ).pack(side="left")
        self.champ_recherche = ttk.Entry(recherche, width=32, font=police(10))
        self.champ_recherche.pack(side="left", padx=8)
        self.champ_recherche.bind("<KeyRelease>", lambda _e: self._rafraichir_tableau())

        # --- tableau ---
        colonnes = [
            ("matricule", "Matricule", 110),
            ("nom", "Nom", 170),
            ("email", "E-mail", 200),
            ("semestres", "Sem.", 55),
            ("moyenne", "Moyenne", 85),
        ]
        cadre, self.tree = tableau(corps, colonnes)
        cadre.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        self.tree.bind("<<TreeviewSelect>>", self._selection_change)

        # --- fiche étudiant ---
        fiche = tk.Frame(
            corps, bg=COULEURS["panneau"],
            highlightbackground=COULEURS["bordure"], highlightthickness=1,
        )
        fiche.grid(row=0, column=1, rowspan=2, sticky="nsew")
        self._construire_fiche(fiche)

        self._rafraichir_tableau()

    # ------------------------------------------------------------------

    def _construire_fiche(self, fiche):
        tk.Label(
            fiche, text="Fiche étudiant", font=police(12, True),
            bg=COULEURS["panneau"], fg=COULEURS["texte"], anchor="w",
        ).pack(fill="x", padx=18, pady=(16, 10))

        formulaire = tk.Frame(fiche, bg=COULEURS["panneau"])
        formulaire.pack(fill="x", padx=18)
        self.champ_matricule = ChampFormulaire(formulaire, "Matricule (ETU + 6 chiffres)")
        self.champ_matricule.pack(fill="x")
        self.champ_nom = ChampFormulaire(formulaire, "Nom complet")
        self.champ_nom.pack(fill="x")
        self.champ_email = ChampFormulaire(formulaire, "E-mail (facultatif)")
        self.champ_email.pack(fill="x")

        self.label_erreur = tk.Label(
            fiche, text="", font=police(9), bg=COULEURS["panneau"],
            fg=COULEURS["danger"], anchor="w", wraplength=300, justify="left",
        )
        self.label_erreur.pack(fill="x", padx=18, pady=(2, 6))

        actions = tk.Frame(fiche, bg=COULEURS["panneau"])
        actions.pack(fill="x", padx=18, pady=(4, 8))
        bouton_plein(actions, "Enregistrer", self._enregistrer).pack(
            side="left", padx=(0, 8)
        )
        bouton_contour(actions, "Nouveau", self._nouveau).pack(side="left", padx=(0, 8))
        bouton_contour(
            actions, "Supprimer", self._supprimer, COULEURS["danger"]
        ).pack(side="left")

        self.label_aide = tk.Label(
            fiche,
            text="Astuce : sélectionnez une ligne du tableau\n"
                 "pour modifier une fiche existante.",
            font=police(9), bg=COULEURS["panneau"], fg=COULEURS["texte_faible"],
            anchor="w", justify="left",
        )
        self.label_aide.pack(fill="x", padx=18, pady=(14, 18))

    # ------------------------------------------------------------------

    def _etudiants(self):
        return self.app.donnees["etudiants"]

    def _rafraichir_tableau(self):
        self.tree.delete(*self.tree.get_children())
        filtre = self.champ_recherche.get().strip().lower()
        for etu in self._etudiants():
            if filtre and filtre not in (
                etu["matricule"] + " " + etu["nom"] + " " + etu.get("email", "")
            ).lower():
                continue
            semestres = etu.get("semestres", [])
            moyennes = []
            for sem in semestres:
                try:
                    moyennes.append(vers_semestre(sem).moyenne())
                except ValueError:
                    continue
            moyenne = f"{sum(moyennes) / len(moyennes):.2f}" if moyennes else "—"
            self.tree.insert(
                "", "end", iid=etu["matricule"],
                values=(
                    etu["matricule"], etu["nom"], etu.get("email", "") or "—",
                    len(semestres), moyenne,
                ),
            )
        lignes_alternées(self.tree)

    def _selection_change(self, _event):
        selection = self.tree.selection()
        if not selection:
            return
        matricule = selection[0]
        etu = next(
            (e for e in self._etudiants() if e["matricule"] == matricule), None
        )
        if etu is None:
            return
        self.matricule_en_cours = matricule
        self.champ_matricule.definir_valeur(etu["matricule"])
        self.champ_matricule.activer(False)
        self.champ_nom.definir_valeur(etu["nom"])
        self.champ_email.definir_valeur(etu.get("email", ""))
        self.label_erreur.configure(text="")

    def _nouveau(self):
        self.matricule_en_cours = None
        self.champ_matricule.activer(True)
        self.champ_matricule.definir_valeur("")
        self.champ_nom.definir_valeur("")
        self.champ_email.definir_valeur("")
        self.label_erreur.configure(text="")
        self.tree.selection_remove(self.tree.selection())
        self.champ_matricule.entree.focus_set()

    def _enregistrer(self):
        matricule = self.champ_matricule.valeur().strip()
        nom = self.champ_nom.valeur()
        email = self.champ_email.valeur().strip()
        try:
            etudiant = Etudiant(matricule, nom, email or None)
        except ValueError as exc:
            self.label_erreur.configure(text=str(exc))
            return

        if self.matricule_en_cours is None:
            if any(e["matricule"] == matricule for e in self._etudiants()):
                self.label_erreur.configure(
                    text=f"Le matricule {matricule} existe déjà."
                )
                return
            self._etudiants().append(
                {
                    "matricule": etudiant.matricule,
                    "nom": etudiant.nom,
                    "email": email,
                    "semestres": [],
                }
            )
            action = f"Étudiant {etudiant.nom} ajouté."
        else:
            etu = next(
                (e for e in self._etudiants()
                 if e["matricule"] == self.matricule_en_cours),
                None,
            )
            if etu is None:
                self.label_erreur.configure(text="Étudiant introuvable.")
                return
            etu["nom"] = etudiant.nom
            etu["email"] = email
            action = f"Fiche de {etudiant.nom} mise à jour."

        self.app.enregistrer()
        self.label_erreur.configure(text="")
        self.matricule_en_cours = etudiant.matricule
        self._rafraichir_tableau()
        self.app.message_statut(action)

    def _supprimer(self):
        if self.matricule_en_cours is None:
            self.label_erreur.configure(
                text="Sélectionnez d'abord l'étudiant à supprimer."
            )
            return
        etu = next(
            (e for e in self._etudiants()
             if e["matricule"] == self.matricule_en_cours),
            None,
        )
        if etu is None:
            return
        if not messagebox.askyesno(
            "Supprimer",
            f"Supprimer définitivement {etu['nom']} ({etu['matricule']}) ?",
            parent=self,
        ):
            return
        self._etudiants().remove(etu)
        self.app.enregistrer()
        self._nouveau()
        self._rafraichir_tableau()
        self.app.message_statut(f"{etu['nom']} supprimé.")
