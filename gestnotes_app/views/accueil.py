"""Vue « Tableau de bord » : statistiques de la promotion et accès rapides."""

import tkinter as tk
from datetime import date

from gestnotes_app.services import statistiques
from gestnotes_app.storage import vers_semestre
from gestnotes_app.theme import COULEURS, police
from gestnotes_app.widgets import (
    bouton_contour,
    bouton_plein,
    carte,
    couleurs_mentions,
    en_tete,
    lignes_alternées,
    tableau,
)


class VueAccueil(tk.Frame):
    """Tableau de bord : cartes de statistiques, mentions et aperçu des bulletins."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=COULEURS["fond"])
        self.app = app
        en_tete(
            self,
            "Tableau de bord",
            f"Aperçu de la promotion — {date.today().strftime('%d/%m/%Y')}",
        )

        stats = statistiques(app.donnees)

        # --- cartes de statistiques ---
        grille = tk.Frame(self, bg=COULEURS["fond"])
        grille.pack(fill="x", padx=32, pady=(2, 14))
        cartes = [
            ("Effectif", str(stats["effectif"]), "◉"),
            ("Semestres suivis", str(stats["nb_semestres"]), "▤"),
            ("Moyenne de la promotion", f"{stats['moyenne_promo']:.2f} / 20", "Σ"),
            ("Taux de réussite", f"{stats['taux_reussite']:.1f} %", "%"),
        ]
        couleurs_cartes = [
            COULEURS["accent"], "#8B5CF6", COULEURS["succes"], "#0EA5E9"
        ]
        for colonne, ((titre, valeur, icone), couleur) in enumerate(
            zip(cartes, couleurs_cartes)
        ):
            grille.columnconfigure(colonne, weight=1)
            carte(grille, titre, valeur, couleur, icone=icone, app=app).grid(
                row=0, column=colonne, sticky="nsew", padx=6
            )

        # --- corps : mentions + aperçu ---
        corps = tk.Frame(self, bg=COULEURS["fond"])
        corps.pack(fill="both", expand=True, padx=28, pady=(0, 10))
        corps.columnconfigure(0, weight=2)
        corps.columnconfigure(1, weight=3)
        corps.rowconfigure(0, weight=1)

        self._construire_mentions(corps, stats)
        self._construire_apercu(corps)

        # --- raccourcis ---
        actions = tk.Frame(self, bg=COULEURS["fond"])
        actions.pack(fill="x", padx=28, pady=(0, 18))
        bouton_plein(
            actions, "Saisir des notes", lambda: app.afficher_vue("notes")
        ).pack(side="left", padx=(0, 10))
        bouton_plein(
            actions,
            "Voir les bulletins",
            lambda: app.afficher_vue("bulletins"),
            "#7C5CE0",
        ).pack(side="left", padx=(0, 10))
        bouton_contour(
            actions, "Classement de la promotion", lambda: app.afficher_vue("classement")
        ).pack(side="left")

    # ------------------------------------------------------------------

    def _construire_mentions(self, parent, stats):
        panneau = tk.Frame(
            parent, bg=COULEURS["panneau"],
            highlightbackground=COULEURS["bordure"], highlightthickness=1,
        )
        panneau.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=4)
        tk.Label(
            panneau, text="Répartition des mentions", font=police(11, True),
            bg=COULEURS["panneau"], fg=COULEURS["texte"], anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 10))

        total = max(sum(stats["mentions"].values()), 1)
        for libelle in ("Très bien", "Bien", "Assez bien", "Passable", "Ajourné"):
            nombre = stats["mentions"].get(libelle, 0)
            ligne = tk.Frame(panneau, bg=COULEURS["panneau"])
            ligne.pack(fill="x", padx=16, pady=3)
            tk.Label(
                ligne, text=libelle, font=police(9), width=12, anchor="w",
                bg=COULEURS["panneau"], fg=COULEURS["texte_faible"],
            ).pack(side="left")
            largeur = max(4, int(180 * nombre / total))
            barre = tk.Frame(
                ligne, bg=couleurs_mentions()[libelle], height=12, width=largeur
            )
            barre.pack_propagate(False)
            barre.pack(side="left", padx=(0, 8))
            tk.Label(
                ligne, text=str(nombre), font=police(9, True), anchor="w",
                bg=COULEURS["panneau"], fg=COULEURS["texte"],
            ).pack(side="left")

    def _construire_apercu(self, parent):
        panneau = tk.Frame(
            parent, bg=COULEURS["panneau"],
            highlightbackground=COULEURS["bordure"], highlightthickness=1,
        )
        panneau.grid(row=0, column=1, sticky="nsew", padx=(10, 0), pady=4)
        tk.Label(
            panneau, text="Aperçu des bulletins", font=police(11, True),
            bg=COULEURS["panneau"], fg=COULEURS["texte"], anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 8))

        colonnes = [
            ("nom", "Étudiant", 170),
            ("semestre", "Sem.", 60),
            ("moyenne", "Moyenne", 80),
            ("decision", "Décision", 100),
        ]
        cadre, tree = tableau(panneau, colonnes)

        lignes = []
        for etu in self.app.donnees["etudiants"]:
            for sem in etu.get("semestres", []):
                try:
                    sem_obj = vers_semestre(sem)
                except ValueError:
                    continue
                lignes.append(
                    (
                        sem_obj.moyenne(),
                        etu["nom"],
                        sem.get("libelle", "?"),
                        sem_obj.moyenne(),
                        "Validé" if sem_obj.est_valide() else "Non validé",
                    )
                )
        lignes.sort(reverse=True)
        for _, nom, libelle, moyenne, decision in lignes[:8]:
            tree.insert(
                "", "end",
                values=(nom, libelle, f"{moyenne:.2f}", decision),
                tags=("valide" if decision == "Validé" else "nonvalide",),
            )
        tree.tag_configure("valide", foreground=COULEURS["succes"])
        tree.tag_configure("nonvalide", foreground=COULEURS["danger"])
        lignes_alternées(tree)
        cadre.pack(fill="both", expand=True, padx=16, pady=(0, 14))
