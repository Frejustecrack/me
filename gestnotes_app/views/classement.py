"""Vue « Classement » : rangs de la promotion pour un semestre, export CSV."""

import tkinter as tk
from tkinter import filedialog, ttk

from gestnotes_app.services import (
    classement_pour_libelle,
    format_classement_csv,
    libelles_semestres,
)
from gestnotes_app.theme import COULEURS, police
from gestnotes_app.widgets import (
    bouton_contour,
    en_tete,
    lignes_alternées,
    tableau,
)


class VueClassement(tk.Frame):
    """Classement de la promotion (ex aequo : même rang, rang suivant sauté)."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=COULEURS["fond"])
        self.app = app
        en_tete(
            self,
            "Classement de la promotion",
            "Moyennes décroissantes — les ex aequo partagent le même rang "
            "et le rang suivant est sauté",
        )

        barre = tk.Frame(self, bg=COULEURS["fond"])
        barre.pack(fill="x", padx=28, pady=(0, 12))
        tk.Label(
            barre, text="Semestre :", font=police(9, True),
            bg=COULEURS["fond"], fg=COULEURS["texte_faible"],
        ).pack(side="left")
        self.combo_semestre = ttk.Combobox(
            barre, state="readonly", width=10, font=police(10)
        )
        self.combo_semestre.pack(side="left", padx=8)
        self.combo_semestre.bind("<<ComboboxSelected>>", lambda _e: self._rafraichir())
        bouton_contour(barre, "Exporter en CSV…", self._exporter_csv).pack(
            side="right"
        )

        colonnes = [
            ("rang", "Rang", 60),
            ("matricule", "Matricule", 110),
            ("nom", "Nom", 190),
            ("moyenne", "Moyenne", 90),
            ("mention", "Mention", 120),
            ("decision", "Décision", 110),
        ]
        cadre, self.tree = tableau(self, colonnes)
        cadre.pack(fill="both", expand=True, padx=28, pady=(0, 10))

        self.tree.tag_configure("or", background="#FFF3D6")
        self.tree.tag_configure("argent", background="#F0F3F8")
        self.tree.tag_configure("bronze", background="#FBEDE4")
        self.tree.tag_configure("valide", foreground=COULEURS["succes"])
        self.tree.tag_configure("nonvalide", foreground=COULEURS["danger"])

        self.lignes = []
        self.label_pied = tk.Label(
            self, text="", font=police(9), bg=COULEURS["fond"],
            fg=COULEURS["texte_faible"], anchor="w",
        )
        self.label_pied.pack(fill="x", padx=28, pady=(0, 16))

        self.libelles = libelles_semestres(app.donnees)
        self.combo_semestre["values"] = self.libelles
        if self.libelles:
            self.combo_semestre.current(0)
        self._rafraichir()

    # ------------------------------------------------------------------

    def _semestre_courant(self):
        if not self.libelles:
            return None
        index = self.combo_semestre.current()
        return self.libelles[index] if 0 <= index < len(self.libelles) else None

    def _rafraichir(self):
        self.tree.delete(*self.tree.get_children())
        libelle = self._semestre_courant()
        self.lignes = (
            classement_pour_libelle(self.app.donnees, libelle) if libelle else []
        )
        for ligne in self.lignes:
            rang = ligne["rang"]
            etagette = {1: "or", 2: "argent", 3: "bronze"}.get(rang, ())
            tags = (etagette,) if etagette else ()
            tags = tags + (
                ("valide",) if ligne["decision"] == "Validé" else ("nonvalide",)
            )
            self.tree.insert(
                "", "end",
                values=(
                    rang, ligne["matricule"], ligne["nom"],
                    f"{ligne['moyenne']:.2f}", ligne["mention"], ligne["decision"],
                ),
                tags=tags,
            )
        lignes_alternées(self.tree)
        self.label_pied.configure(
            text=(
                f"{len(self.lignes)} étudiant(s) classé(s) pour « {libelle} »."
                if self.lignes
                else "Aucun étudiant pour ce semestre."
            )
        )
        self.app.message_statut(f"Classement « {libelle or '—'} » affiché.")

    def _exporter_csv(self):
        if not self.lignes:
            return
        chemin = filedialog.asksaveasfilename(
            parent=self,
            title="Exporter le classement",
            defaultextension=".csv",
            initialfile=f"classement_{self._semestre_courant() or 'semestre'}.csv",
            filetypes=[("Fichier CSV", "*.csv")],
        )
        if not chemin:
            return
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(format_classement_csv(self.lignes))
        self.app.message_statut(f"Classement exporté vers {chemin}.")
