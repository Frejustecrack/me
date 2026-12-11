"""Fenêtre principale de GestNotes : chrome sans bordure, sidebar à icônes,
navigation par vues, bascule de thème et barre d'état."""

import tkinter as tk
from datetime import datetime
from tkinter import messagebox

from gestnotes_app import storage, theme
from gestnotes_app.services import ServiceMailLocal
from gestnotes_app.theme import (
    COULEURS,
    activer_theme,
    appliquer_styles,
    police,
)
from gestnotes_app.views import (
    VueAccueil,
    VueBulletins,
    VueClassement,
    VueEtudiants,
    VueNotes,
)
from gestnotes_app.widgets import survol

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

ICONE_NAV = {
    "accueil": "maison",
    "etudiants": "etudiants",
    "notes": "notes",
    "bulletins": "bulletin",
    "classement": "classement",
}


# ---------------------------------------------------------------------------
# Icônes dessinées (canvas) — pas de dépendance externe
# ---------------------------------------------------------------------------


def dessiner_icone(canvas, nom, couleur):
    """Dessine une petite icône filaire de 22×22 px dans un canvas."""
    try:
        canvas.delete("all")
    except Exception:
        pass
    t, m = 22, 11

    def ligne(*points, **kw):
        canvas.create_line(*points, fill=couleur, width=2, **kw)

    if nom == "maison":
        canvas.create_polygon(3, m, t // 2 + 1, 3, t - 3, m, fill="", outline=couleur, width=2)
        ligne(6, m, 6, t - 3, t - 6, t - 3, t - 6, m)
    elif nom == "etudiants":
        canvas.create_oval(4, 3, 10, 9, outline=couleur, width=2, fill="")
        canvas.create_arc(2, 11, 12, 22, start=0, extent=180, style="arc", outline=couleur, width=2)
        canvas.create_oval(13, 5, 18, 10, outline=couleur, width=2, fill="")
    elif nom == "notes":
        ligne(5, 3, 5, t - 3)
        ligne(9, 6, t - 3, 6)
        ligne(9, 11, t - 5, 11)
        ligne(9, 16, t - 8, 16)
    elif nom == "bulletin":
        canvas.create_polygon(5, 3, 14, 3, 18, 7, 18, t - 3, 5, t - 3, fill="", outline=couleur, width=2)
        ligne(14, 3, 14, 7, 18, 7)
    elif nom == "classement":
        ligne(6, t - 3, t - 3, t - 3)
        ligne(7, t - 6, 7, 12, 3, 12)
        ligne(12, t - 6, 12, 6, 8, 6)
        ligne(17, t - 6, 17, 9, 13, 9)
    elif nom == "lune":
        canvas.create_arc(3, 3, t - 3, t - 3, start=60, extent=230, style="arc", outline=couleur, width=2)
    elif nom == "soleil":
        canvas.create_oval(7, 7, t - 7, t - 7, outline=couleur, width=2, fill="")
        for dx, dy in ((0, -9), (0, 9), (-9, 0), (9, 0)):
            ligne(m + dx * 0.75, m + dy * 0.75, m + dx, m + dy)


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------


class Application(tk.Tk):
    """Fenêtre principale de l'application de bureau GestNotes."""

    def __init__(self, chemin_donnees=None):
        super().__init__()
        self.title("GestNotes — Gestion des notes universitaires")
        self.overrideredirect(True)  # chrome personnalisé
        self.geometry("1280x820+140+60")
        self.minsize(1080, 700)
        self.configure(bg=COULEURS["fond"])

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

        # thème mémorisé
        self.theme = storage.charger_theme(self.depot, theme.THEME_ACTUEL)
        activer_theme(self.theme)
        appliquer_styles()
        self.configure(bg=COULEURS["fond"])

        self.vue_courante = None
        self._cadre_vue = None
        self._boutons_nav = {}
        self._maximise = False
        self._geometrie_avant = None
        self._decalage_x = self._decalage_y = 0

        self._construire_chrome()
        self._construire_sidebar()
        self._construire_zone_vue()
        self._construire_barre_statut()
        self.protocol("WM_DELETE_WINDOW", self.quitter)
        self.bind("<Double-Button-1>", lambda _e: self._plein_ecran())
        self.afficher_vue("accueil")
        self._demarrer_horloge()

    # ------------------------------------------------------------------
    # Chrome personnalisé (fenêtre sans bordure)
    # ------------------------------------------------------------------

    def _construire_chrome(self):
        if getattr(self, "_chrome", None) is None:
            self._chrome = tk.Frame(self, bg=COULEURS["chrome"], height=42)
            self._chrome.pack(side="top", fill="x")
            self._chrome.pack_propagate(False)
        self._chrome.configure(bg=COULEURS["chrome"])

        # logo
        logo = tk.Canvas(self._chrome, width=26, height=26, bg=COULEURS["chrome"],
                         highlightthickness=0)
        logo.create_polygon(2, 2, 24, 2, 24, 24, 2, 24, fill=COULEURS["accent"], smooth=True)
        logo.create_text(13, 13, text="G", font=police(12, True), fill="white")
        logo.pack(side="left", padx=(14, 8))

        titre = tk.Label(self._chrome, text="GestNotes", font=police(11, True),
                         bg=COULEURS["chrome"], fg="white")
        titre.pack(side="left")
        self._label_module = tk.Label(self._chrome, text="·  Tableau de bord",
                                      font=police(10),
                                      bg=COULEURS["chrome"], fg=COULEURS["texte_faible"])
        self._label_module.pack(side="left", padx=(8, 0))

        # boutons fenêtre
        self._bouton_fermer = self._bouton_chrome("✕", self.quitter, "#E2445C")
        self._bouton_fermer.pack(side="right")
        self._bouton_chrome("▢", self._plein_ecran).pack(side="right")
        self._bouton_chrome("—", self.iconify).pack(side="right")

        self._bouton_theme = tk.Button(
            self._chrome, text=self._libelle_theme(), command=self.changer_theme,
            bg=COULEURS["chrome"], fg=COULEURS["texte_faible"],
            activebackground=COULEURS["sidebar_hover"], activeforeground="white",
            relief="flat", bd=0, highlightthickness=0, font=police(9), cursor="hand2",
            padx=10, pady=4,
        )
        self._bouton_theme.pack(side="right", padx=(0, 10))

        self._label_horloge = tk.Label(self._chrome, text="", font=police(9, True),
                                       bg=COULEURS["chrome"], fg=COULEURS["texte_faible"])
        self._label_horloge.pack(side="right", padx=(0, 14))

        # glisser la fenêtre
        for widget in (self._chrome, titre, self._label_module):
            widget.bind("<Button-1>", self._glisser_debut)
            widget.bind("<B1-Motion>", self._glisser)

    def _bouton_chrome(self, texte, commande, couleur_survol=None):
        bouton = tk.Button(
            self._chrome, text=texte, command=commande,
            bg=COULEURS["chrome"], fg=COULEURS["texte_faible"],
            activebackground=couleur_survol or COULEURS["sidebar_hover"],
            activeforeground="white", relief="flat", bd=0, highlightthickness=0,
            font=police(11), cursor="hand2", width=4, pady=4,
        )
        survol(bouton, COULEURS["chrome"], couleur_survol or COULEURS["sidebar_hover"])
        return bouton

    def _glisser_debut(self, _event):
        self._decalage_x = self.winfo_pointerx() - self.winfo_rootx()
        self._decalage_y = self.winfo_pointery() - self.winfo_rooty()

    def _glisser(self, _event):
        x = self.winfo_pointerx() - self._decalage_x
        y = self.winfo_pointery() - self._decalage_y
        self.geometry(f"+{x}+{y}")

    def _plein_ecran(self):
        if self._maximise:
            if self._geometrie_avant:
                self.geometry(self._geometrie_avant)
            self._maximise = False
        else:
            self._geometrie_avant = self.geometry()
            self.geometry(
                f"{self.winfo_screenwidth()}x{self.winfo_screenheight()}+0+0"
            )
            self._maximise = True

    def _demarrer_horloge(self):
        try:
            self._label_horloge.configure(text=datetime.now().strftime("%H:%M"))
            self.after(1000, self._demarrer_horloge)
        except tk.TclError:
            pass

    def animer_compteur(self, label, texte_final):
        """Animation douce d'un compteur (cosmétique).

        La valeur finale est posée immédiatement : l'animation ne fait
        que la rejouer, et reste silencieuse si le `after` ne tourne pas.
        """
        label.configure(text=texte_final)
        premier = str(texte_final).split(" ", 1)
        try:
            valeur = float(premier[0].replace(",", "."))
        except ValueError:
            return
        suffixe = (" " + premier[1]) if len(premier) > 1 else ""
        decimales = len(premier[0].split(".")[1]) if "." in premier[0] else 0
        etapes = 14

        def pas(i=0):
            try:
                if i >= etapes:
                    label.configure(text=texte_final)
                    return
                label.configure(text=f"{valeur * (i + 1) / etapes:.{decimales}f}{suffixe}")
                self.after(28, lambda: pas(i + 1))
            except tk.TclError:
                pass

        self.after(0, lambda: pas(0))

    # ------------------------------------------------------------------
    # Thème
    # ------------------------------------------------------------------

    @staticmethod
    def _libelle_theme():
        return "☀  Mode clair" if theme.THEME_ACTUEL == "sombre" else "☾  Mode sombre"

    def changer_theme(self):
        nouveau = "clair" if theme.THEME_ACTUEL == "sombre" else "sombre"
        activer_theme(nouveau)
        appliquer_styles()
        storage.sauver_theme(self.depot, nouveau)
        # reconstruction du contenu du chrome et de la sidebar
        for zone in (self._chrome, self._sidebar):
            for enfant in zone.winfo_children():
                enfant.destroy()
        self._construire_chrome()
        self._construire_sidebar()
        self.afficher_vue(self.vue_courante or "accueil")
        self.message_statut(f"Thème « {nouveau} » activé.")

    # ------------------------------------------------------------------
    # Sidebar
    # ------------------------------------------------------------------

    def _construire_sidebar(self):
        if getattr(self, "_sidebar", None) is None:
            self._sidebar = tk.Frame(self, bg=COULEURS["sidebar"], width=252)
            self._sidebar.pack(side="left", fill="y")
            self._sidebar.pack_propagate(False)
        self._sidebar.configure(bg=COULEURS["sidebar"])

        entete = tk.Frame(self._sidebar, bg=COULEURS["sidebar"])
        entete.pack(fill="x", padx=22, pady=(22, 16))
        tk.Label(
            entete, text="GestNotes", font=police(18, True),
            bg=COULEURS["sidebar"], fg="white", anchor="w",
        ).pack(fill="x")
        tk.Label(
            entete, text="Gestion des notes universitaires", font=police(9),
            bg=COULEURS["sidebar"], fg=COULEURS["texte_faible"], anchor="w",
        ).pack(fill="x", pady=(2, 0))

        navigation = tk.Frame(self._sidebar, bg=COULEURS["sidebar"])
        navigation.pack(fill="x", padx=12)
        self._boutons_nav = {}
        for nom, libelle in LIBELLES_NAVIGATION:
            ligne = tk.Frame(navigation, bg=COULEURS["sidebar"])
            ligne.pack(fill="x", pady=2)
            barre = tk.Frame(ligne, bg=COULEURS["accent"], width=4)
            barre.pack_propagate(False)
            barre.pack(side="left", fill="y", pady=6)

            icone = tk.Canvas(ligne, width=22, height=22, bg=COULEURS["sidebar"],
                              highlightthickness=0)
            icone.pack(side="left", padx=(12, 8))
            dessiner_icone(icone, ICONE_NAV[nom], COULEURS["sidebar_texte"])

            bouton = tk.Button(
                ligne, text=libelle, anchor="w", font=police(11),
                bg=COULEURS["sidebar"], fg=COULEURS["sidebar_texte"],
                activebackground=COULEURS["sidebar_hover"], activeforeground="white",
                relief="flat", bd=0, highlightthickness=0, cursor="hand2", pady=9,
                command=lambda n=nom: self.afficher_vue(n),
            )
            bouton.pack(side="left", fill="x", expand=True)
            survol(bouton, COULEURS["sidebar"], COULEURS["sidebar_hover"])
            self._boutons_nav[nom] = (bouton, barre, icone)

        pied = tk.Frame(self._sidebar, bg=COULEURS["sidebar"])
        pied.pack(side="bottom", fill="x", padx=12, pady=16)
        bouton_reinit = tk.Button(
            pied, text="Réinitialiser les données", anchor="w",
            font=police(9), bg=COULEURS["sidebar"], fg=COULEURS["texte_faible"],
            activebackground=COULEURS["sidebar_hover"], activeforeground="white",
            relief="flat", bd=0, highlightthickness=0, cursor="hand2", pady=7,
            command=self.reinitialiser,
        )
        bouton_reinit.pack(fill="x", pady=2)
        survol(bouton_reinit, COULEURS["sidebar"], COULEURS["sidebar_hover"])
        bouton_quitter = tk.Button(
            pied, text="Quitter", anchor="w",
            font=police(9, True), bg=COULEURS["sidebar"], fg="white",
            activebackground=COULEURS["danger"], activeforeground="white",
            relief="flat", bd=0, highlightthickness=0, cursor="hand2", pady=7,
            command=self.quitter,
        )
        bouton_quitter.pack(fill="x", pady=2)
        survol(bouton_quitter, COULEURS["sidebar"], COULEURS["danger"])
        tk.Label(
            self._sidebar, text="v2.1 — INF1327", font=police(8),
            bg=COULEURS["sidebar"], fg=COULEURS["texte_faible"],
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
        for cle, (bouton, barre, icone) in self._boutons_nav.items():
            actif = cle == nom
            bouton.configure(
                bg=COULEURS["sidebar_actif"] if actif else COULEURS["sidebar"],
                fg="white" if actif else COULEURS["sidebar_texte"],
                font=police(11, actif),
            )
            try:
                if actif:
                    barre.pack(side="left", fill="y", pady=6)
                else:
                    barre.pack_forget()
                dessiner_icone(
                    icone, ICONE_NAV[cle],
                    "white" if actif else COULEURS["sidebar_texte"],
                )
            except tk.TclError:
                pass
        self._label_module.configure(text=f"·  {libelles[nom]}")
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
