"""Widgets réutilisables de l'interface GestNotes."""

import tkinter as tk
from tkinter import ttk

from gestnotes_app.theme import COULEURS, police


# ---------------------------------------------------------------------------
# Boutons
# ---------------------------------------------------------------------------


def bouton_plein(parent, texte, commande, couleur=None):
    """Bouton plein coloré (action principale)."""
    couleur = couleur or COULEURS["accent"]
    return tk.Button(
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
        padx=16,
        pady=6,
    )


def bouton_contour(parent, texte, commande, couleur=None):
    """Bouton discret à contour (action secondaire)."""
    couleur = couleur or COULEURS["accent"]
    return tk.Button(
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
        font=police(10, True),
        cursor="hand2",
        padx=14,
        pady=5,
    )


# ---------------------------------------------------------------------------
# En-tête de vue
# ---------------------------------------------------------------------------


def en_tete(parent, titre, sous_titre=""):
    """Bloc titre + sous-titre + filet séparateur."""
    cadre = tk.Frame(parent, bg=COULEURS["fond"])
    cadre.pack(fill="x", padx=28, pady=(22, 10))
    tk.Label(cadre, text=titre, font=police(19, True), bg=COULEURS["fond"],
             fg=COULEURS["texte"], anchor="w").pack(fill="x")
    if sous_titre:
        tk.Label(cadre, text=sous_titre, font=police(10), bg=COULEURS["fond"],
                 fg=COULEURS["texte_faible"], anchor="w").pack(fill="x", pady=(2, 0))
    tk.Frame(cadre, bg=COULEURS["bordure"], height=1).pack(fill="x", pady=(10, 0))
    return cadre


# ---------------------------------------------------------------------------
# Carte statistique
# ---------------------------------------------------------------------------


def carte(parent, titre, valeur, couleur=None):
    """Carte de statistique : titre, grande valeur, liseré coloré."""
    couleur = couleur or COULEURS["accent"]
    boite = tk.Frame(
        parent,
        bg=COULEURS["panneau"],
        highlightbackground=COULEURS["bordure"],
        highlightthickness=1,
    )
    liseré = tk.Frame(boite, bg=couleur, height=4)
    liseré.pack(fill="x")
    corps = tk.Frame(boite, bg=COULEURS["panneau"])
    corps.pack(fill="both", expand=True, padx=16, pady=12)
    tk.Label(corps, text=titre, font=police(9), bg=COULEURS["panneau"],
             fg=COULEURS["texte_faible"], anchor="w").pack(fill="x")
    tk.Label(corps, text=valeur, font=police(21, True), bg=COULEURS["panneau"],
             fg=couleur, anchor="w").pack(fill="x", pady=(2, 0))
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
        padx=6,
        pady=3,
    )


COULEUR_MENTIONS = {
    "Très bien": COULEURS["succes"],
    "Bien": "#2E8BC0",
    "Assez bien": COULEURS["accent"],
    "Passable": COULEURS["attention"],
    "Ajourné": COULEURS["danger"],
}


# ---------------------------------------------------------------------------
# Champ de formulaire
# ---------------------------------------------------------------------------


class ChampFormulaire(tk.Frame):
    """Étiquette + champ de saisie (ttk.Entry)."""

    def __init__(self, parent, libelle, largeur=30, valeur=""):
        super().__init__(parent, bg=COULEURS["panneau"])
        tk.Label(self, text=libelle, font=police(9, True), bg=COULEURS["panneau"],
                 fg=COULEURS["texte_faible"], anchor="w").pack(fill="x")
        self.entree = ttk.Entry(self, width=largeur, font=police(10))
        self.entree.pack(fill="x", pady=(3, 8))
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
    tree = ttk.Treeview(cadre, columns=ids, show="headings", height=12)
    for identifiant, titre, largeur in colonnes:
        tree.heading(identifiant, text=titre)
        tree.column(identifiant, width=largeur, anchor="w", stretch=True)
    ascenseur = ttk.Scrollbar(cadre, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=ascenseur.set)
    tree.pack(side="left", fill="both", expand=True)
    ascenseur.pack(side="right", fill="y")
    tree.tag_configure("stripe", background=COULEURS["stripe"])
    return cadre, tree


def lignes_alternées(tree):
    """Applique un fond alterné aux lignes d'un tableau."""
    for index, item in enumerate(tree.get_children()):
        tags = ("stripe",) if index % 2 else ()
        actuels = tree.item(item, "tags")
        tree.item(item, tags=tuple(dict.fromkeys(actuels + tags)))
