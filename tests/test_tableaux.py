"""Tests de la logique des tableaux (normalisation des tags, lignes alternées).

Régression : `tree.item(iid, "tags")` renvoie une chaîne (surtout `''` pour
un item sans tag) selon les versions de tkinter — depuis Python 3.14, cela
provoquait un TypeError dans `lignes_alternées` et plantait les vues
Étudiants, Accueil et Classement.
"""

from gestnotes_app.tableaux import lignes_alternées, normaliser_tags


class FauxTree:
    """Simule l'interface minimale d'un ttk.Treeview, sans tkinter."""

    def __init__(self, tags_par_item):
        self.items = dict(tags_par_item)

    def get_children(self):
        return list(self.items)

    def item(self, iid, option=None, **kw):
        if kw:
            self.items[iid] = kw.get("tags", self.items.get(iid, ()))
            return None
        return self.items[iid]


# ---------------------------------------------------------------------------
# normaliser_tags
# ---------------------------------------------------------------------------


def test_normaliser_tags_none():
    assert normaliser_tags(None) == ()


def test_normaliser_tags_chaine_vide():
    """Cas exact du crash : tags lus en chaîne vide."""
    assert normaliser_tags("") == ()


def test_normaliser_tags_chaine_unique():
    assert normaliser_tags("valide") == ("valide",)


def test_normaliser_tags_chaine_multiple():
    assert normaliser_tags("valide stripe") == ("valide", "stripe")


def test_normaliser_tags_tuple():
    assert normaliser_tags(("ue", "valide")) == ("ue", "valide")


def test_normaliser_tags_tuple_vide():
    assert normaliser_tags(()) == ()


# ---------------------------------------------------------------------------
# lignes_alternées
# ---------------------------------------------------------------------------


def test_lignes_alternees_sans_tags_chaine_vide():
    """Régression : 3 lignes sans tag, tags lus en chaîne vide."""
    tree = FauxTree({"a": "", "b": "", "c": ""})
    lignes_alternées(tree)
    assert tree.items == {"a": (), "b": ("stripe",), "c": ()}


def test_lignes_alternees_sans_tags_tuple():
    tree = FauxTree({"a": (), "b": (), "c": ()})
    lignes_alternées(tree)
    assert tree.items == {"a": (), "b": ("stripe",), "c": ()}


def test_lignes_alternees_avec_tag_unique_chaine():
    tree = FauxTree({"a": "valide", "b": "nonvalide"})
    lignes_alternées(tree)
    assert tree.items == {"a": ("valide",), "b": ("nonvalide", "stripe")}


def test_lignes_alternees_avec_tags_tuple():
    tree = FauxTree({"a": ("or", "valide"), "b": ("argent", "valide")})
    lignes_alternées(tree)
    assert tree.items["a"] == ("or", "valide")
    assert tree.items["b"] == ("argent", "valide", "stripe")


def test_lignes_alternees_idempotent():
    tree = FauxTree({"a": "", "b": ""})
    lignes_alternées(tree)
    lignes_alternées(tree)
    assert tree.items == {"a": (), "b": ("stripe",)}


def test_lignes_alternees_ne_doublonne_pas_stripe():
    tree = FauxTree({"a": ("stripe", "valide")})
    lignes_alternées(tree)
    assert tree.items["a"] == ("stripe", "valide")


def test_lignes_alternees_tableau_vide():
    tree = FauxTree({})
    lignes_alternées(tree)
    assert tree.items == {}
