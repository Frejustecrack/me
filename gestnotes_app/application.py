"""Fenêtre principale de GestNotes : sidebar de navigation, vues et barre d'état."""

import tkinter as tk
from datetime import datetime
from tkinter import messagebox

from gestnotes_app import storage
from gestnotes_app.services import ServiceMailLocal
from gestnotes_app.theme import COULEURS, appliquer_styles, police
from gestnotes_app.views import (
    VueAccueil,
    VueBulletins,
    VueClassement,
    VueEtudiants,
    VueNotes,
)

VUES = {
    "accueil": VueAccueil,
    "etudiants": VueEtudiants,
    "notes": VueNotes,
    "bulletins": VueBulletins,
    "classement": VueClassement,
}

LIBELLES_NAVIGATION = [
    ("accueil", "Tableau de bord"),
    ("etudiants", "Étudiants"),
    ("notes", "Notes & UE"),
    ("bulletins", "Bulletins"),
    ("classement", "Classement"),
]


class Application(tk.Tk):
    """Fenêtre principale de l'application de bureau GestNotes."""

    def __init__(self, chemin_donnees=None):
        super().__init__()
        self.title("GestNotes — Gestion des notes universitaires")
        self.geometry("1240x780")
        self.minsize(1080, 700)
        self.configure(bg=COULEURS["fond"])
        appliquer_styles()

        self.depot = storage.DepotDonnees(chemin_donnees)
        try:
            self.donnees = self.depot.charger()
        except ValueError:
            messagebox.showwarning(
                "Données",
                "Le fichier de données est illisible : un jeu de données d'exemple "
                "a été chargé à sa place.",
                parent=self,
            )
            self.donnees = storage.donnees_exemple()
            self.depot.sauvegarder(self.donnees)
        self.service_mail = ServiceMailLocal(self.depot.chemin.parent / "outbox")

        self.vue_courante = None
        self._cadre_vue = None
        self._boutons_nav = {}
        self._construire_sidebar()
        self._construire_zone_vue()
        self._construire_barre_statut()
        self.protocol("WM_DELETE_WINDOW", self.quitter)
        self.afficher_vue("accueil")

    # ------------------------------------------------------------------
    # Construction de l'interface
    # ------------------------------------------------------------------

    def _construire_sidebar(self):
        barre = tk.Frame(self, bg=COULEURS["sidebar"], width=246)
        barre.pack(side="left", fill="y")
        barre.pack_propagate(False)

        entete = tk.Frame(barre, bg=COULEURS["sidebar"])
        entete.pack(fill="x", padx=20, pady=(24, 18))
        tk.Label(
            entete, text="GestNotes", font=police(19, True),
            bg=COULEURS["sidebar"], fg="white", anchor="w",
        ).pack(fill="x")
        tk.Label(
            entete, text="Gestion des notes universitaires", font=police(9),
            bg=COULEURS["sidebar"], fg="#8FA3C8", anchor="w",
        ).pack(fill="x", pady=(2, 0))

        navigation = tk.Frame(barre, bg=COULEURS["sidebar"])
        navigation.pack(fill="x", padx=12)
        for nom, libelle in LIBELLES_NAVIGATION:
            bouton = tk.Button(
                navigation,
                text=f"   {libelle}",
                anchor="w",
                font=police(11),
                bg=COULEURS["sidebar"],
                fg=COULEURS["sidebar_texte"],
                activebackground=COULEURS["sidebar_hover"],
                activeforeground="white",
                relief="flat", bd=0, highlightthickness=0,
                cursor="hand2", pady=9,
                command=lambda n=nom: self.afficher_vue(n),
            )
            bouton.pack(fill="x", pady=2)
            self._boutons_nav[nom] = bouton

        pied = tk.Frame(barre, bg=COULEURS["sidebar"])
        pied.pack(side="bottom", fill="x", padx=12, pady=14)
        tk.Button(
            pied, text="   Réinitialiser les données", anchor="w",
            font=police(9), bg=COULEURS["sidebar"], fg="#8FA3C8",
            activebackground=COULEURS["sidebar_hover"], activeforeground="white",
            relief="flat", bd=0, highlightthickness=0, cursor="hand2", pady=7,
            command=self.reinitialiser,
        ).pack(fill="x", pady=2)
        tk.Button(
            pied, text="   Quitter", anchor="w",
            font=police(9, True), bg=COULEURS["sidebar"], fg="white",
            activebackground=COULEURS["danger"], activeforeground="white",
            relief="flat", bd=0, highlightthickness=0, cursor="hand2", pady=7,
            command=self.quitter,
        ).pack(fill="x", pady=2)
        tk.Label(
            barre, text="v2.0 — INF1327", font=police(8),
            bg=COULEURS["sidebar"], fg="#5E7099",
        ).pack(side="bottom")

    def _construire_zone_vue(self):
        self._zone_vue = tk.Frame(self, bg=COULEURS["fond"])
        self._zone_vue.pack(side="top", fill="both", expand=True)

    def _construire_barre_statut(self):
        self.barre_statut = tk.Label(
            self, text="  Prêt.", anchor="w", font=police(9),
            bg=COULEURS["stripe"], fg=COULEURS["texte_faible"], pady=5,
        )
        self.barre_statut.pack(side="bottom", fill="x")

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    def afficher_vue(self, nom, **parametres):
        """Affiche la vue demandée (et la reconstruit pour rafraîchir les données)."""
        if self._cadre_vue is not None:
            self._cadre_vue.destroy()
        self._cadre_vue = tk.Frame(self._zone_vue, bg=COULEURS["fond"])
        self._cadre_vue.pack(fill="both", expand=True)
        vue = VUES[nom](self._cadre_vue, self, **parametres)
        vue.pack(fill="both", expand=True)
        self.vue_courante = nom

        libelles = dict(LIBELLES_NAVIGATION)
        for cle, bouton in self._boutons_nav.items():
            actif = cle == nom
            bouton.configure(
                bg=COULEURS["sidebar_actif"] if actif else COULEURS["sidebar"],
                fg="white" if actif else COULEURS["sidebar_texte"],
                font=police(11, actif),
            )
        self.message_statut(f"Vue : {libelles[nom]}")
        return vue

    # ------------------------------------------------------------------
    # Services communs
    # ------------------------------------------------------------------

    def message_statut(self, texte):
        horodatage = datetime.now().strftime("%H:%M:%S")
        self.barre_statut.configure(text=f"  [{horodatage}]  {texte}")

    def enregistrer(self):
        """Sauvegarde les données sur le disque."""
        try:
            self.depot.sauvegarder(self.donnees)
            self.message_statut("Modifications enregistrées.")
        except OSError as exc:
            messagebox.showerror(
                "Sauvegarde impossible", str(exc), parent=self
            )

    def reinitialiser(self):
        if not messagebox.askyesno(
            "Réinitialiser",
            "Remplacer toutes les données par le jeu d'exemple ?\n"
            "Cette action est irréversible.",
            parent=self,
        ):
            return
        self.donnees = storage.donnees_exemple()
        self.enregistrer()
        self.afficher_vue("accueil")
        self.message_statut("Données réinitialisées avec le jeu d'exemple.")

    def quitter(self):
        try:
            self.depot.sauvegarder(self.donnees)
        except OSError:
            pass
        self.destroy()
