"""Widgets réutilisables de l'interface GestNotes (style moderne).

Boutons avec survol, cartes de statistique à liseré coloré, badges
pilule, en-têtes de vue, tableaux zébrés : tout est reconstruit depuis
`theme.COULEURS` à chaque création, ce qui rend la bascule de thème
transparente.
"""

import tkinter as tk
from tkinter import ttk

from gestnotes_app.tableaux import lignes_alternées  # noqa: F401 (réexport)
from gestnotes_app.theme import COULEURS, police

def couleurs_mentions():
    """Couleurs des mentions, recalculées pour le thème courant."""
    return {
        "Très bien": COULEURS["succes"],
        "Bien": "#38BDF8",
        "Assez bien": COULEURS["accent"],
        "Passable": COULEURS["attention"],
        "Ajourné": COULEURS["danger"],
    }


def survol(bouton, couleur, couleur_survol):
    """Effet de survol (hover) sur un bouton tk.Button."""

    def entrer(_event):
        bouton.configure(bg=couleur_survol)

    def sortir(_event):
        bouton.configure(bg=couleur)

    bouton.bind("<Enter>", entrer)
    bouton.bind("<Leave>", sortir)


# ---------------------------------------------------------------------------
# Boutons
# ---------------------------------------------------------------------------


def bouton_plein(parent, texte, commande, couleur=None):
    """Bouton plein coloré (action principale), avec survol."""
    couleur = couleur or COULEURS["accent"]
    bouton = tk.Button(
        parent,
        text=texte,
        command=commande,
        bg=couleur,
        fg="white",
        activebackground=COULEURS["accent_fonce"],
        activeforeground="white",
        relief="flat",
        bd=0,
        highlightthickness=0,
        font=police(10, True),
        cursor="hand2",
        padx=18,
        pady=8,
    )
    survol(bouton, couleur, COULEURS["accent_fonce"])
    return bouton


def bouton_contour(parent, texte, commande, couleur=None):
    """Bouton discret à contour (action secondaire), avec survol."""
    couleur = couleur or COULEURS["accent"]
    bordure = COULEURS["panneau_bord"]
    bouton = tk.Button(
        parent,
        text=texte,
        command=commande,
        bg=COULEURS["panneau"],
        fg=couleur,
        activebackground=COULEURS["stripe"],
        activeforeground=couleur,
        relief="solid",
        bd=1,
        highlightthickness=0,
        highlightbackground=bordure,
        font=police(10, True),
        cursor="hand2",
        padx=16,
        pady=7,
    )
    survol(bouton, COULEURS["panneau"], COULEURS["stripe"])
    return bouton


# ---------------------------------------------------------------------------
# En-tête de vue
# ---------------------------------------------------------------------------


def en_tete(parent, titre, sous_titre=""):
    """Bloc titre + sous-titre + filet séparateur."""
    cadre = tk.Frame(parent, bg=COULEURS["fond"])
    cadre.pack(fill="x", padx=32, pady=(26, 12))
    ligne = tk.Frame(cadre, bg=COULEURS["fond"])
    ligne.pack(fill="x")
    liseré = tk.Frame(ligne, bg=COULEURS["accent"], width=5, height=34)
    liseré.pack_propagate(False)
    liseré.pack(side="left", padx=(0, 14))
    textes = tk.Frame(ligne, bg=COULEURS["fond"])
    textes.pack(side="left", fill="x", expand=True)
    tk.Label(
        textes, text=titre, font=police(20, True), bg=COULEURS["fond"],
        fg=COULEURS["texte"], anchor="w",
    ).pack(fill="x")
    if sous_titre:
        tk.Label(
            textes, text=sous_titre, font=police(10), bg=COULEURS["fond"],
            fg=COULEURS["texte_faible"], anchor="w",
        ).pack(fill="x", pady=(2, 0))
    tk.Frame(cadre, bg=COULEURS["bordure"], height=1).pack(fill="x", pady=(14, 0))
    return cadre


# ---------------------------------------------------------------------------
# Carte statistique
# ---------------------------------------------------------------------------


def carte(parent, titre, valeur, couleur=None, icone=None, app=None):
    """Carte de statistique : liseré coloré, titre, grande valeur, icône.

    Si `app` est fournie, la valeur est animée (compteur doux).
    """
    couleur = couleur or COULEURS["accent"]
    boite = tk.Frame(
        parent,
        bg=COULEURS["panneau"],
        highlightbackground=COULEURS["panneau_bord"],
        highlightthickness=1,
    )
    liseré = tk.Frame(boite, bg=couleur, height=4)
    liseré.pack(fill="x")
    corps = tk.Frame(boite, bg=COULEURS["panneau"])
    corps.pack(fill="both", expand=True, padx=18, pady=14)
    haut = tk.Frame(corps, bg=COULEURS["panneau"])
    haut.pack(fill="x")
    tk.Label(
        haut, text=titre, font=police(9), bg=COULEURS["panneau"],
        fg=COULEURS["texte_faible"], anchor="w",
    ).pack(side="left")
    if icone:
        tk.Label(
            haut, text=icone, font=police(13, True), bg=COULEURS["panneau"],
            fg=couleur, anchor="e",
        ).pack(side="right")
    etiquette = tk.Label(
        corps, text=valeur, font=police(22, True), bg=COULEURS["panneau"],
        fg=couleur, anchor="w",
    )
    etiquette.pack(fill="x", pady=(4, 0))
    if app is not None and hasattr(app, "animer_compteur"):
        app.animer_compteur(etiquette, valeur)
    return boite


# ---------------------------------------------------------------------------
# Badge
# ---------------------------------------------------------------------------


def badge(parent, texte, couleur):
    """Badge coloré (mention, décision…)."""
    return tk.Label(
        parent,
        text=f"  {texte}  ",
        bg=couleur,
        fg="white",
        font=police(10, True),
        padx=8,
        pady=4,
    )


# ---------------------------------------------------------------------------
# État vide
# ---------------------------------------------------------------------------


def etat_vide(parent, message):
    """Message centré pour une zone sans contenu."""
    cadre = tk.Frame(parent, bg=COULEURS["panneau"])
    tk.Label(
        cadre, text="◇", font=police(22, True), bg=COULEURS["panneau"],
        fg=COULEURS["texte_faible"],
    ).pack(pady=(6, 2))
    tk.Label(
        cadre, text=message, font=police(10), bg=COULEURS["panneau"],
        fg=COULEURS["texte_faible"], justify="center",
    ).pack(pady=(0, 10))
    return cadre


# ---------------------------------------------------------------------------
# Champ de formulaire
# ---------------------------------------------------------------------------


class ChampFormulaire(tk.Frame):
    """Étiquette + champ de saisie (ttk.Entry)."""

    def __init__(self, parent, libelle, largeur=30, valeur=""):
        super().__init__(parent, bg=COULEURS["panneau"])
        tk.Label(
            self, text=libelle, font=police(9, True), bg=COULEURS["panneau"],
            fg=COULEURS["texte_faible"], anchor="w",
        ).pack(fill="x")
        self.entree = ttk.Entry(self, width=largeur, font=police(10))
        self.entree.pack(fill="x", pady=(4, 10))
        if valeur:
            self.entree.insert(0, valeur)

    def valeur(self):
        return self.entree.get()

    def definir_valeur(self, texte):
        self.entree.delete(0, "end")
        self.entree.insert(0, texte)

    def activer(self, etat=True):
        self.entree.configure(state="normal" if etat else "disabled")


# ---------------------------------------------------------------------------
# Tableau (ttk.Treeview) avec barre de défilement
# ---------------------------------------------------------------------------


def tableau(parent, colonnes):
    """Crée un Treeview avec en-têtes, colonnes et ascenseur vertical.

    `colonnes` : liste de (identifiant, titre, largeur).
    Retourne (cadre, treeview).
    """
    cadre = tk.Frame(parent, bg=COULEURS["panneau"])
    ids = [c[0] for c in colonnes]
    tree = ttk.Treeview(cadre, columns=ids, show="headings", height=10)
    for identifiant, titre, largeur in colonnes:
        tree.heading(identifiant, text=titre)
        tree.column(identifiant, width=largeur, anchor="w", stretch=True)
    ascenseur = ttk.Scrollbar(cadre, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=ascenseur.set)
    tree.pack(side="left", fill="both", expand=True)
    ascenseur.pack(side="right", fill="y")
    tree.tag_configure("stripe", background=COULEURS["stripe"])
    return cadre, tree
