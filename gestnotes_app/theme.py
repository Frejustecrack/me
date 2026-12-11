"""Thème visuel de GestNotes (tkinter / ttk).

Palette « moderne » inspirée des applications de bureau actuelles :
mode sombre par défaut (fond ardoise profond, accent indigo, accents
émeraude / ambre / corail), et mode clair en bascule.

`COULEURS` est le dict vivant partagé par toute l'interface : la fonction
`activer_theme()` échange son contenu, puis l'application reconstruit ses
vues — aucun widget n'a besoin de connaître le thème courant.
"""

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

PALETTES = {
    "sombre": {
        "fond": "#0B1220",
        "panneau": "#131C2E",
        "panneau_bord": "#24314C",
        "texte": "#E8EDF7",
        "texte_faible": "#8D9BB8",
        "sidebar": "#0F1727",
        "sidebar_hover": "#1B2942",
        "sidebar_actif": "#26375C",
        "sidebar_texte": "#B7C4DC",
        "accent": "#6C7BFF",
        "accent_fonce": "#4F5DE4",
        "accent_doux": "#232F55",
        "succes": "#2DD4A7",
        "danger": "#FF6B7A",
        "attention": "#F5B841",
        "bordure": "#24314C",
        "stripe": "#182238",
        "chrome": "#0D1524",
        "or": "#F5C542",
        "argent": "#B9C2D4",
        "bronze": "#D08B5B",
    },
    "clair": {
        "fond": "#F1F4FA",
        "panneau": "#FFFFFF",
        "panneau_bord": "#DCE3F0",
        "texte": "#1B2B4B",
        "texte_faible": "#64748B",
        "sidebar": "#111C33",
        "sidebar_hover": "#22345A",
        "sidebar_actif": "#2E4372",
        "sidebar_texte": "#C3CFE6",
        "accent": "#4F5DE4",
        "accent_fonce": "#3B48C4",
        "accent_doux": "#E6E9FD",
        "succes": "#12A678",
        "danger": "#E2445C",
        "attention": "#D99321",
        "bordure": "#DCE3F0",
        "stripe": "#EDF1F9",
        "chrome": "#1B2742",
        "or": "#E0A82E",
        "argent": "#9AA5B8",
        "bronze": "#B9764A",
    },
}

THEME_ACTUEL = "sombre"
COULEURS = dict(PALETTES[THEME_ACTUEL])


def activer_theme(nom):
    """Bascule le thème courant (« sombre » ou « clair »)."""
    global THEME_ACTUEL
    if nom not in PALETTES:
        raise ValueError(f"Thème inconnu : {nom}")
    THEME_ACTUEL = nom
    COULEURS.clear()
    COULEURS.update(PALETTES[nom])
    return COULEURS


def _famille_police():
    familles = set()
    try:
        familles = set(tkfont.families())
    except Exception:
        return ""
    for candidate in ("Segoe UI", "DejaVu Sans", "Liberation Sans", "Helvetica"):
        if candidate in familles:
            return candidate
    return ""


_FAMILLE = None  # None = pas encore détectée


def famille_police():
    """Famille de police disponible, détectée paresseusement.

    L'appel à `tkfont.families()` exige une fenêtre racine (stricte depuis
    Python 3.14) : la détection est donc différée au premier appel de
    `police()`, qui intervient toujours après la création de la fenêtre.
    """
    global _FAMILLE
    if _FAMILLE is not None:
        return _FAMILLE
    try:
        familles = set(tkfont.families())
    except Exception:
        return ""  # fenêtre pas encore créée : on réessaiera au prochain appel
    trouvee = ""
    for candidate in ("Segoe UI", "DejaVu Sans", "Liberation Sans", "Helvetica"):
        if candidate in familles:
            trouvee = candidate
            break
    _FAMILLE = trouvee
    return trouvee


def police(taille=10, gras=False):
    """Retourne une police du thème."""
    options = {"size": taille, "weight": "bold" if gras else "normal"}
    famille = famille_police()
    if famille:
        options["family"] = famille
    return tkfont.Font(**options)


def appliquer_styles():
    """Configure les styles ttk de l'application selon le thème courant."""
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    c = COULEURS
    style.configure(".", font=police(10), background=c["fond"], foreground=c["texte"])
    style.configure("TFrame", background=c["fond"])
    style.configure("Pan.TFrame", background=c["panneau"])
    style.configure("TLabel", background=c["fond"], foreground=c["texte"])
    style.configure("Pan.TLabel", background=c["panneau"], foreground=c["texte"])
    style.configure("Faible.TLabel", background=c["fond"], foreground=c["texte_faible"])
    style.configure(
        "Faible.Pan.TLabel", background=c["panneau"], foreground=c["texte_faible"]
    )
    style.configure(
        "Titre.TLabel", font=police(19, True), background=c["fond"], foreground=c["texte"]
    )
    style.configure(
        "SousTitre.TLabel", font=police(10), background=c["fond"], foreground=c["texte_faible"]
    )

    # Champs de formulaire (aplats sombres, focus accent)
    style.configure(
        "TEntry",
        fieldbackground=c["panneau"],
        foreground=c["texte"],
        insertcolor=c["texte"],
        bordercolor=c["panneau_bord"],
        lightcolor=c["panneau_bord"],
        darkcolor=c["panneau_bord"],
        padding=6,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", c["accent"])],
        lightcolor=[("focus", c["accent"])],
        darkcolor=[("focus", c["accent"])],
    )
    style.configure(
        "TCombobox",
        fieldbackground=c["panneau"],
        background=c["panneau_bord"],
        foreground=c["texte"],
        arrowcolor=c["texte_faible"],
        bordercolor=c["panneau_bord"],
        padding=5,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", c["panneau"])],
        foreground=[("readonly", c["texte"])],
        arrowcolor=[("focus", c["accent"])],
    )

    # Tableaux : lignes hautes, sans bordure, sélection accentuée
    style.configure(
        "Treeview",
        background=c["panneau"],
        fieldbackground=c["panneau"],
        foreground=c["texte"],
        rowheight=38,
        font=police(10),
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        font=police(9, True),
        background=c["fond"],
        foreground=c["texte_faible"],
        relief="flat",
        padding=10,
    )
    style.map(
        "Treeview",
        background=[("selected", c["accent"])],
        foreground=[("selected", "white")],
    )
    style.map("Treeview.Heading", background=[("active", c["stripe"])])

    # Barre de défilement discrète
    style.configure(
        "Vertical.TScrollbar",
        background=c["panneau_bord"],
        troughcolor=c["fond"],
        borderwidth=0,
        arrowsize=12,
    )
