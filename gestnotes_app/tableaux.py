"""Logique des tableaux (Treeview), indépendante de tkinter.

Ces fonctions ne manipulent que les méthodes `get_children()` et `item()`
de l'objet tableau passé en argument : elles sont donc testables sans
affichage ni tkinter.

Note de compatibilité : selon les versions de tkinter (et notamment depuis
Python 3.14), `tree.item(iid, "tags")` renvoie les tags parfois sous forme
de tuple et parfois de chaîne (liste Tcl), en particulier `''` pour un item
sans tag. La normalisation gère les deux représentations.
"""


def normaliser_tags(tags):
    """Normalise la valeur `tags` d'un item en tuple de chaînes."""
    if tags is None:
        return ()
    if isinstance(tags, str):
        return tuple(t for t in tags.split() if t)
    return tuple(tags)


def lignes_alternées(tree):
    """Applique un fond alterné (tag « stripe ») aux lignes d'un tableau."""
    for index, item in enumerate(tree.get_children()):
        ajout = ("stripe",) if index % 2 else ()
        actuels = normaliser_tags(tree.item(item, "tags"))
        tree.item(item, tags=tuple(dict.fromkeys(actuels + ajout)))
