"""Vue « Notes & UE » : saisie des UE, EC, coefficients et notes par étudiant.

La moyenne, la validation et les crédits se recalculent en direct
grâce au coeur métier `gestnotes`.
"""

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from gestnotes.ue import EC
from gestnotes_app.storage import vers_semestre, vers_ue
from gestnotes_app.theme import COULEURS, police
from gestnotes_app.widgets import (
    badge,
    bouton_contour,
    bouton_plein,
    en_tete,
)


class VueNotes(tk.Frame):
    """Saisie et suivi des notes : étudiant -> semestre -> UE -> EC."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=COULEURS["fond"])
        self.app = app
        self.etudiants = app.donnees["etudiants"]
        self.i_etu = 0 if self.etudiants else None
        self.i_sem = 0
        self.selection = None  # ("ue", i) ou ("ec", i, j)

        en_tete(
            self,
            "Notes & UE",
            "Ajoutez des UE et des EC ; moyennes, mentions et crédits "
            "se calculent automatiquement",
        )
        self._construire_barre_selection()
        self._construire_corps()
        self._construire_resume()
        self._tout_rafraichir()

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def _construire_barre_selection(self):
        barre = tk.Frame(self, bg=COULEURS["fond"])
        barre.pack(fill="x", padx=28, pady=(0, 12))

        tk.Label(
            barre, text="Étudiant :", font=police(9, True),
            bg=COULEURS["fond"], fg=COULEURS["texte_faible"],
        ).pack(side="left")
        self.combo_etu = ttk.Combobox(barre, state="readonly", width=30, font=police(10))
        self.combo_etu.pack(side="left", padx=(6, 16))
        self.combo_etu.bind("<<ComboboxSelected>>", self._etudiant_change)

        tk.Label(
            barre, text="Semestre :", font=police(9, True),
            bg=COULEURS["fond"], fg=COULEURS["texte_faible"],
        ).pack(side="left")
        self.combo_sem = ttk.Combobox(barre, state="readonly", width=8, font=police(10))
        self.combo_sem.pack(side="left", padx=(6, 12))
        self.combo_sem.bind("<<ComboboxSelected>>", self._semestre_change)

        bouton_contour(barre, "Renommer", self._renommer_semestre).pack(
            side="right", padx=(6, 0)
        )
        bouton_contour(
            barre, "Supprimer", self._supprimer_semestre, COULEURS["danger"]
        ).pack(side="right", padx=6)
        bouton_plein(barre, "+ Semestre", self._ajouter_semestre).pack(side="right")

    def _construire_corps(self):
        corps = tk.Frame(self, bg=COULEURS["fond"])
        corps.pack(fill="both", expand=True, padx=28, pady=(0, 8))
        corps.columnconfigure(0, weight=3)
        corps.columnconfigure(1, weight=2)
        corps.rowconfigure(0, weight=1)

        # --- arbre UE / EC ---
        panneau = tk.Frame(
            corps, bg=COULEURS["panneau"],
            highlightbackground=COULEURS["bordure"], highlightthickness=1,
        )
        panneau.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        tk.Label(
            panneau, text="Structure du semestre", font=police(11, True),
            bg=COULEURS["panneau"], fg=COULEURS["texte"], anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 6))

        colonnes = [
            ("nom", "Élément", 230),
            ("coef", "Coefficient", 90),
            ("note", "Note", 80),
            ("moyenne", "Moyenne UE", 95),
            ("statut", "Statut", 105),
        ]
        self.tree = ttk.Treeview(
            panneau, columns=[c[0] for c in colonnes], show="tree headings",
            selectmode="browse",
        )
        self.tree.heading("#0", text="")
        self.tree.column("#0", width=18, stretch=False)
        for identifiant, titre, largeur in colonnes:
            self.tree.heading(identifiant, text=titre)
            self.tree.column(identifiant, width=largeur, anchor="w")
        ascenseur = ttk.Scrollbar(panneau, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ascenseur.set)
        self.tree.tag_configure("ue", font=police(10, True), background="#EAF0FB")
        self.tree.tag_configure("ec", font=police(10))
        self.tree.tag_configure("valide", foreground=COULEURS["succes"])
        self.tree.tag_configure("nonvalide", foreground=COULEURS["danger"])
        self.tree.bind("<<TreeviewSelect>>", self._selection_change)
        self.tree.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=(0, 14))
        ascenseur.pack(side="right", fill="y", pady=(0, 14), padx=(0, 14))

        # --- formulaires ---
        panneau_form = tk.Frame(corps, bg=COULEURS["fond"])
        panneau_form.grid(row=0, column=1, sticky="nsew")
        self._construire_formulaire_ue(panneau_form)
        self._construire_formulaire_ec(panneau_form)

    def _construire_formulaire_ue(self, parent):
        cadre = tk.Frame(
            parent, bg=COULEURS["panneau"],
            highlightbackground=COULEURS["bordure"], highlightthickness=1,
        )
        cadre.pack(fill="x", pady=(0, 12))
        tk.Label(
            cadre, text="Unité d'enseignement", font=police(11, True),
            bg=COULEURS["panneau"], fg=COULEURS["texte"], anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 8))

        grille = tk.Frame(cadre, bg=COULEURS["panneau"])
        grille.pack(fill="x", padx=14)
        tk.Label(
            grille, text="Code", font=police(9, True), bg=COULEURS["panneau"],
            fg=COULEURS["texte_faible"],
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            grille, text="Crédits", font=police(9, True), bg=COULEURS["panneau"],
            fg=COULEURS["texte_faible"],
        ).grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.entree_ue_code = ttk.Entry(grille, width=16, font=police(10))
        self.entree_ue_code.grid(row=1, column=0, sticky="ew", pady=(2, 8))
        self.entree_ue_credits = ttk.Entry(grille, width=10, font=police(10))
        self.entree_ue_credits.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(2, 8))
        grille.columnconfigure(0, weight=1)

        actions = tk.Frame(cadre, bg=COULEURS["panneau"])
        actions.pack(fill="x", padx=14, pady=(0, 14))
        bouton_plein(actions, "Ajouter l'UE", self._ajouter_ue).pack(
            side="left", padx=(0, 6)
        )
        bouton_contour(actions, "Enregistrer", self._modifier_ue).pack(
            side="left", padx=(0, 6)
        )
        bouton_contour(
            actions, "Supprimer l'UE", self._supprimer_ue, COULEURS["danger"]
        ).pack(side="left")

    def _construire_formulaire_ec(self, parent):
        cadre = tk.Frame(
            parent, bg=COULEURS["panneau"],
            highlightbackground=COULEURS["bordure"], highlightthickness=1,
        )
        cadre.pack(fill="x")
        tk.Label(
            cadre, text="Élément constitutif (EC)", font=police(11, True),
            bg=COULEURS["panneau"], fg=COULEURS["texte"], anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 8))

        grille = tk.Frame(cadre, bg=COULEURS["panneau"])
        grille.pack(fill="x", padx=14)
        for colonne, (titre, largeur) in enumerate(
            [("Nom de l'EC", 22), ("Coef.", 7), ("Note /20", 7)]
        ):
            tk.Label(
                grille, text=titre, font=police(9, True), bg=COULEURS["panneau"],
                fg=COULEURS["texte_faible"],
            ).grid(row=0, column=colonne, sticky="w", padx=(0 if colonne == 0 else 8, 0))
        self.entree_ec_nom = ttk.Entry(grille, width=22, font=police(10))
        self.entree_ec_nom.grid(row=1, column=0, sticky="ew", pady=(2, 8))
        self.entree_ec_coef = ttk.Entry(grille, width=7, font=police(10))
        self.entree_ec_coef.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(2, 8))
        self.entree_ec_note = ttk.Entry(grille, width=7, font=police(10))
        self.entree_ec_note.grid(row=1, column=2, sticky="ew", padx=(8, 0), pady=(2, 8))
        grille.columnconfigure(0, weight=1)

        actions = tk.Frame(cadre, bg=COULEURS["panneau"])
        actions.pack(fill="x", padx=14, pady=(0, 6))
        bouton_plein(actions, "Ajouter l'EC", self._ajouter_ec).pack(
            side="left", padx=(0, 6)
        )
        bouton_contour(actions, "Enregistrer", self._modifier_ec).pack(
            side="left", padx=(0, 6)
        )
        bouton_contour(
            actions, "Supprimer l'EC", self._supprimer_ec, COULEURS["danger"]
        ).pack(side="left")
        tk.Label(
            cadre,
            text="Sélectionnez une UE dans l'arbre pour y ajouter un EC,\n"
                 "ou un EC existant pour le modifier.",
            font=police(9), bg=COULEURS["panneau"], fg=COULEURS["texte_faible"],
            anchor="w", justify="left",
        ).pack(fill="x", padx=14, pady=(4, 12))

    def _construire_resume(self):
        cadre = tk.Frame(
            self, bg=COULEURS["panneau"],
            highlightbackground=COULEURS["bordure"], highlightthickness=1,
        )
        cadre.pack(fill="x", padx=28, pady=(0, 18))
        interieur = tk.Frame(cadre, bg=COULEURS["panneau"])
        interieur.pack(fill="x", padx=16, pady=10)

        tk.Label(
            interieur, text="Moyenne du semestre", font=police(9),
            bg=COULEURS["panneau"], fg=COULEURS["texte_faible"],
        ).grid(row=0, column=0, sticky="w")
        self.label_moyenne = tk.Label(
            interieur, text="—", font=police(16, True),
            bg=COULEURS["panneau"], fg=COULEURS["accent"],
        )
        self.label_moyenne.grid(row=1, column=0, sticky="w")

        tk.Label(
            interieur, text="Crédits obtenus", font=police(9),
            bg=COULEURS["panneau"], fg=COULEURS["texte_faible"],
        ).grid(row=0, column=1, sticky="w", padx=(36, 0))
        self.label_credits = tk.Label(
            interieur, text="—", font=police(16, True),
            bg=COULEURS["panneau"], fg=COULEURS["texte"],
        )
        self.label_credits.grid(row=1, column=1, sticky="w", padx=(36, 0))

        tk.Label(
            interieur, text="Décision", font=police(9),
            bg=COULEURS["panneau"], fg=COULEURS["texte_faible"],
        ).grid(row=0, column=2, sticky="w", padx=(36, 0))
        self.zone_badge = tk.Frame(interieur, bg=COULEURS["panneau"])
        self.zone_badge.grid(row=1, column=2, sticky="w", padx=(36, 0))
        interieur.columnconfigure(3, weight=1)

    # ------------------------------------------------------------------
    # Accès aux données courantes
    # ------------------------------------------------------------------

    def _etudiant_courant(self):
        if self.i_etu is None or not (0 <= self.i_etu < len(self.etudiants)):
            return None
        return self.etudiants[self.i_etu]

    def _semestre_courant(self):
        etu = self._etudiant_courant()
        if etu is None:
            return None
        semestres = etu.get("semestres", [])
        if self.i_sem is None or not (0 <= self.i_sem < len(semestres)):
            return None
        return semestres[self.i_sem]

    # ------------------------------------------------------------------
    # Rafraîchissements
    # ------------------------------------------------------------------

    def _tout_rafraichir(self):
        self._rafraichir_combos()
        self._rafraichir_arbre()
        self._rafraichir_resume()

    def _rafraichir_combos(self):
        self.combo_etu["values"] = [
            f"{e['matricule']} — {e['nom']}" for e in self.etudiants
        ]
        if self.etudiants and self.i_etu is not None:
            self.combo_etu.current(max(0, min(self.i_etu, len(self.etudiants) - 1)))
        etu = self._etudiant_courant()
        libelles = [s.get("libelle", "?") for s in (etu or {}).get("semestres", [])]
        self.combo_sem["values"] = libelles
        if libelles:
            self.i_sem = max(0, min(self.i_sem or 0, len(libelles) - 1))
            self.combo_sem.current(self.i_sem)
        else:
            self.i_sem = None

    def _rafraichir_arbre(self):
        self.tree.delete(*self.tree.get_children())
        self.selection = None
        sem = self._semestre_courant()
        if sem is None:
            return
        for i, ue in enumerate(sem.get("ues", [])):
            moyenne, statut = self._calcul_ue(ue)
            tags = ("ue",)
            if statut == "Validée":
                tags += ("valide",)
            elif statut == "Non validée":
                tags += ("nonvalide",)
            self.tree.insert(
                "", "end", iid=f"ue{i}",
                text="",
                values=(
                    f"{ue['code']} ({ue['credits']:g} crédits)",
                    "—", "—", moyenne, statut,
                ),
                tags=tags,
            )
            for j, ec in enumerate(ue.get("ecs", [])):
                self.tree.insert(
                    f"ue{i}", "end", iid=f"ue{i}-ec{j}",
                    text="",
                    values=(
                        f"· {ec['nom']}",
                        f"{ec['coefficient']:g}",
                        f"{ec['note']:g}",
                        "", "",
                    ),
                    tags=("ec",),
                )
            self.tree.item(f"ue{i}", open=True)

    def _calcul_ue(self, ue):
        try:
            ue_obj = vers_ue(ue)
            return (
                f"{ue_obj.moyenne():.2f}",
                "Validée" if ue_obj.est_validee() else "Non validée",
            )
        except ValueError:
            return "—", "—"

    def _rafraichir_resume(self):
        for enfant in self.zone_badge.winfo_children():
            enfant.destroy()
        sem = self._semestre_courant()
        if sem is None:
            self.label_moyenne.configure(text="—")
            self.label_credits.configure(text="—")
            return
        try:
            sem_obj = vers_semestre(sem)
        except ValueError:
            self.label_moyenne.configure(text="—")
            self.label_credits.configure(text="—")
            badge(self.zone_badge, "Semestre incomplet", COULEURS["attention"]).pack()
            return
        moyenne = sem_obj.moyenne()
        self.label_moyenne.configure(text=f"{moyenne:.2f} / 20")
        total = sum(u["credits"] for u in sem.get("ues", []))
        self.label_credits.configure(
            text=f"{sem_obj.credits_obtenus():g} / {total:g}"
        )
        valide = sem_obj.est_valide()
        badge(
            self.zone_badge,
            "Validé" if valide else "Non validé",
            COULEURS["succes"] if valide else COULEURS["danger"],
        ).pack()

    # ------------------------------------------------------------------
    # Événements
    # ------------------------------------------------------------------

    def _etudiant_change(self, _event):
        self.i_etu = self.combo_etu.current()
        self.i_sem = 0
        self._tout_rafraichir()
        etu = self._etudiant_courant()
        if etu:
            self.app.message_statut(f"Fiche de {etu['nom']} affichée.")

    def _semestre_change(self, _event):
        self.i_sem = self.combo_sem.current()
        self._rafraichir_arbre()
        self._rafraichir_resume()

    def _selection_change(self, _event):
        selection = self.tree.selection()
        if not selection:
            self.selection = None
            return
        iid = selection[0]
        parties = iid.split("-")
        i = int(parties[0][2:])
        if len(parties) == 1:
            self.selection = ("ue", i)
            sem = self._semestre_courant()
            if sem and i < len(sem["ues"]):
                ue = sem["ues"][i]
                self.entree_ue_code.delete(0, "end")
                self.entree_ue_code.insert(0, ue["code"])
                self.entree_ue_credits.delete(0, "end")
                self.entree_ue_credits.insert(0, f"{ue['credits']:g}")
        else:
            j = int(parties[1][2:])
            self.selection = ("ec", i, j)
            sem = self._semestre_courant()
            if sem and i < len(sem["ues"]) and j < len(sem["ues"][i]["ecs"]):
                ec = sem["ues"][i]["ecs"][j]
                self.entree_ec_nom.delete(0, "end")
                self.entree_ec_nom.insert(0, ec["nom"])
                self.entree_ec_coef.delete(0, "end")
                self.entree_ec_coef.insert(0, f"{ec['coefficient']:g}")
                self.entree_ec_note.delete(0, "end")
                self.entree_ec_note.insert(0, f"{ec['note']:g}")

    # ------------------------------------------------------------------
    # Actions : semestres
    # ------------------------------------------------------------------

    def _ajouter_semestre(self):
        etu = self._etudiant_courant()
        if etu is None:
            messagebox.showinfo("Étudiant", "Ajoutez d'abord un étudiant "
                                "(vue « Étudiants »).", parent=self)
            return
        libelle = simpledialog.askstring(
            "Nouveau semestre", "Libellé du semestre (ex. S3) :", parent=self
        )
        if not libelle or not libelle.strip():
            return
        libelle = libelle.strip()
        if any(s.get("libelle") == libelle for s in etu["semestres"]):
            messagebox.showerror("Doublon", f"Le semestre « {libelle} » existe déjà.",
                                 parent=self)
            return
        etu["semestres"].append({"libelle": libelle, "ues": []})
        self.i_sem = len(etu["semestres"]) - 1
        self.app.enregistrer()
        self._tout_rafraichir()
        self.app.message_statut(f"Semestre {libelle} ajouté.")

    def _renommer_semestre(self):
        sem = self._semestre_courant()
        if sem is None:
            return
        libelle = simpledialog.askstring(
            "Renommer le semestre", "Nouveau libellé :", parent=self,
            initialvalue=sem.get("libelle", ""),
        )
        if not libelle or not libelle.strip():
            return
        sem["libelle"] = libelle.strip()
        self.app.enregistrer()
        self._tout_rafraichir()

    def _supprimer_semestre(self):
        sem = self._semestre_courant()
        etu = self._etudiant_courant()
        if sem is None or etu is None:
            return
        if not messagebox.askyesno(
            "Supprimer",
            f"Supprimer le semestre « {sem.get('libelle', '?')} » et toutes ses notes ?",
            parent=self,
        ):
            return
        etu["semestres"].remove(sem)
        self.i_sem = 0
        self.app.enregistrer()
        self._tout_rafraichir()
        self.app.message_statut("Semestre supprimé.")

    # ------------------------------------------------------------------
    # Actions : UE
    # ------------------------------------------------------------------

    def _ue_selectionnee(self):
        if self.selection and self.selection[0] in ("ue", "ec"):
            return self.selection[1]
        return None

    def _ajouter_ue(self):
        sem = self._semestre_courant()
        if sem is None:
            messagebox.showinfo("Semestre", "Créez d'abord un semestre.", parent=self)
            return
        code = self.entree_ue_code.get().strip()
        if not code:
            messagebox.showerror("Saisie invalide", "Le code de l'UE est obligatoire.",
                                 parent=self)
            return
        if any(u["code"] == code for u in sem["ues"]):
            messagebox.showerror("Doublon", f"L'UE « {code} » existe déjà.", parent=self)
            return
        try:
            credits = self._nombre(self.entree_ue_credits.get(), "Crédits")
        except ValueError as exc:
            messagebox.showerror("Saisie invalide", str(exc), parent=self)
            return
        if credits <= 0:
            messagebox.showerror("Saisie invalide",
                                 "Le nombre de crédits doit être strictement positif.",
                                 parent=self)
            return
        sem["ues"].append({"code": code, "credits": credits, "ecs": []})
        self.app.enregistrer()
        self._rafraichir_arbre()
        self._rafraichir_resume()
        self.app.message_statut(f"UE {code} ajoutée.")

    def _modifier_ue(self):
        sem = self._semestre_courant()
        i = self._ue_selectionnee()
        if sem is None or i is None:
            messagebox.showinfo("Sélection", "Sélectionnez une UE dans l'arbre.",
                                parent=self)
            return
        ue = sem["ues"][i]
        code = self.entree_ue_code.get().strip()
        if not code:
            messagebox.showerror("Saisie invalide", "Le code de l'UE est obligatoire.",
                                 parent=self)
            return
        try:
            credits = self._nombre(self.entree_ue_credits.get(), "Crédits")
        except ValueError as exc:
            messagebox.showerror("Saisie invalide", str(exc), parent=self)
            return
        if credits <= 0:
            messagebox.showerror("Saisie invalide",
                                 "Le nombre de crédits doit être strictement positif.",
                                 parent=self)
            return
        ue["code"] = code
        ue["credits"] = credits
        self.app.enregistrer()
        self._rafraichir_arbre()
        self._rafraichir_resume()
        self.app.message_statut(f"UE {code} mise à jour.")

    def _supprimer_ue(self):
        sem = self._semestre_courant()
        i = self._ue_selectionnee()
        if sem is None or i is None:
            messagebox.showinfo("Sélection", "Sélectionnez une UE dans l'arbre.",
                                parent=self)
            return
        ue = sem["ues"][i]
        if not messagebox.askyesno(
            "Supprimer", f"Supprimer l'UE « {ue['code']} » et tous ses EC ?",
            parent=self,
        ):
            return
        del sem["ues"][i]
        self.app.enregistrer()
        self._rafraichir_arbre()
        self._rafraichir_resume()
        self.app.message_statut(f"UE {ue['code']} supprimée.")

    # ------------------------------------------------------------------
    # Actions : EC
    # ------------------------------------------------------------------

    def _lire_ec(self):
        """Lit et valide le formulaire EC ; renvoie un `EC` du coeur métier."""
        nom = self.entree_ec_nom.get().strip()
        if not nom:
            raise ValueError("Le nom de l'EC est obligatoire.")
        coef = self._nombre(self.entree_ec_coef.get(), "Coefficient")
        note = self._nombre(self.entree_ec_note.get(), "Note")
        return EC(nom, coef, note)  # valide coef > 0 et 0 <= note <= 20

    def _ajouter_ec(self):
        sem = self._semestre_courant()
        i = self._ue_selectionnee()
        if sem is None or i is None:
            messagebox.showinfo("Sélection",
                                "Sélectionnez d'abord l'UE destinataire.", parent=self)
            return
        try:
            ec = self._lire_ec()
        except ValueError as exc:
            messagebox.showerror("Saisie invalide", str(exc), parent=self)
            return
        sem["ues"][i]["ecs"].append(
            {"nom": ec.nom, "coefficient": ec.coefficient, "note": ec.note}
        )
        self.app.enregistrer()
        self._rafraichir_arbre()
        self._rafraichir_resume()
        self.app.message_statut(f"EC « {ec.nom} » ajouté.")

    def _modifier_ec(self):
        sem = self._semestre_courant()
        if sem is None or not self.selection or self.selection[0] != "ec":
            messagebox.showinfo("Sélection", "Sélectionnez un EC dans l'arbre.",
                                parent=self)
            return
        _, i, j = self.selection
        try:
            ec = self._lire_ec()
        except ValueError as exc:
            messagebox.showerror("Saisie invalide", str(exc), parent=self)
            return
        sem["ues"][i]["ecs"][j] = {
            "nom": ec.nom, "coefficient": ec.coefficient, "note": ec.note,
        }
        self.app.enregistrer()
        self._rafraichir_arbre()
        self._rafraichir_resume()
        self.app.message_statut(f"EC « {ec.nom} » mis à jour.")

    def _supprimer_ec(self):
        sem = self._semestre_courant()
        if sem is None or not self.selection or self.selection[0] != "ec":
            messagebox.showinfo("Sélection", "Sélectionnez un EC dans l'arbre.",
                                parent=self)
            return
        _, i, j = self.selection
        ec = sem["ues"][i]["ecs"][j]
        if not messagebox.askyesno(
            "Supprimer", f"Supprimer l'EC « {ec['nom']} » ?", parent=self
        ):
            return
        del sem["ues"][i]["ecs"][j]
        self.app.enregistrer()
        self._rafraichir_arbre()
        self._rafraichir_resume()
        self.app.message_statut(f"EC « {ec['nom']} » supprimé.")

    # ------------------------------------------------------------------

    @staticmethod
    def _nombre(texte, libelle):
        texte = (texte or "").strip().replace(",", ".")
        if not texte:
            raise ValueError(f"Le champ « {libelle} » est obligatoire.")
        try:
            return float(texte)
        except ValueError:
            raise ValueError(f"« {libelle} » doit être un nombre (ex. 12 ou 12.5).")
