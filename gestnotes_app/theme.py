"""Thème visuel de GestNotes (tkinter / ttk).

Palette académique moderne : bleu nuit, accent bleu vif, fond clair.
"""

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

COULEURS = {
    "fond": "#F2F5FA",
    "panneau": "#FFFFFF",
    "texte": "#1B2B4B",
    "texte_faible": "#5C6E92",
    "sidebar": "#14213D",
    "sidebar_hover": "#223660",
    "sidebar_actif": "#2A4C96",
    "sidebar_texte": "#C7D4EF",
    "accent": "#2F6FED",
    "accent_fonce": "#2258C4",
    "succes": "#1E9E62",
    "danger": "#D64545",
    "attention": "#E8A33D",
    "bordure": "#D8E1F0",
    "stripe": "#F0F4FB",
    "or": "#F6C445",
    "argent": "#C7CEDB",
    "bronze": "#D9956B",
}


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
    """Configure les styles ttk de l'application."""
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    fond = COULEURS["fond"]
    texte = COULEURS["texte"]
    faible = COULEURS["texte_faible"]

    style.configure(".", font=police(10), background=fond, foreground=texte)
    style.configure("TFrame", background=fond)
    style.configure("Pan.TFrame", background=COULEURS["panneau"])
    style.configure("TLabel", background=fond, foreground=texte)
    style.configure("Pan.TLabel", background=COULEURS["panneau"], foreground=texte)
    style.configure("Faible.TLabel", background=fond, foreground=faible)
    style.configure("Faible.Pan.TLabel", background=COULEURS["panneau"], foreground=faible)
    style.configure("Titre.TLabel", font=police(19, True), background=fond, foreground=texte)
    style.configure(
        "SousTitre.TLabel", font=police(10), background=fond, foreground=faible
    )

    # Champs de formulaire
    style.configure("TEntry", fieldbackground="white", foreground=texte, padding=5)
    style.map("TEntry", bordercolor=[("focus", COULEURS["accent"])])
    style.configure("TCombobox", fieldbackground="white", foreground=texte, padding=4)

    # Tableaux
    style.configure(
        "Treeview",
        background="white",
        fieldbackground="white",
        foreground=texte,
        rowheight=30,
        font=police(10),
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        font=police(10, True),
        background="#E7EDF8",
        foreground=texte,
        relief="flat",
        padding=6,
    )
    style.map(
        "Treeview",
        background=[("selected", COULEURS["accent"])],
        foreground=[("selected", "white")],
    )
    style.map("Treeview.Heading", background=[("active", "#D7E1F4")])

    # Barre de défilement
    style.configure(
        "Vertical.TScrollbar",
        background=COULEURS["bordure"],
        troughcolor=fond,
        borderwidth=0,
        arrowsize=12,
    )
