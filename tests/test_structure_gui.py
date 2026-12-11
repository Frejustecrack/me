"""Vérification structurelle de l'interface, SANS affichage.

Un « faux tkinter » enregistre chaque widget créé et son rattachement
géométrique (pack/grid/place). On s'assure ainsi que chaque widget d'une
vue est bien confié à un gestionnaire de géométrie — et donc visible.

Régression couverte : les vues étaient construites mais jamais pack()
dans `afficher_vue` -> interface entièrement vide malgré un code sain.
"""

import sys
import types

import pytest


# ---------------------------------------------------------------------------
# Faux tkinter
# ---------------------------------------------------------------------------


class _Widget:
    """Widget de simulation : accepte tout, mémorise le rattachement."""

    def __init__(self, parent=None, **kw):
        self.kw = dict(kw)
        self.parent = parent if isinstance(parent, _Widget) else None
        self.enfants = []
        self.gestionnaire = ""
        self.detruit = False
        if self.parent is not None:
            self.parent.enfants.append(self)

    # gestionnaires de géométrie
    def pack(self, **kw):
        self.gestionnaire = "pack"
        return self

    def grid(self, **kw):
        self.gestionnaire = "grid"
        return self

    def place(self, **kw):
        self.gestionnaire = "place"
        return self

    def pack_propagate(self, *_a, **_kw):
        pass

    # introspection
    def winfo_children(self):
        return [c for c in self.enfants if not c.detruit]

    def winfo_manager(self):
        return self.gestionnaire

    def winfo_reqwidth(self):
        return 120

    def winfo_reqheight(self):
        return 40

    def destroy(self):
        self.detruit = True
        for enfant in self.enfants:
            enfant.destroy()
        if self.parent is not None and self in self.parent.enfants:
            self.parent.enfants.remove(self)

    # divers
    def configure(self, **kw):
        self.kw.update(kw)

    config = configure

    def cget(self, cle):
        return self.kw.get(cle)

    def __setitem__(self, cle, valeur):
        self.kw[cle] = valeur

    def __getitem__(self, cle):
        return self.kw.get(cle)

    def bind(self, *_a, **_kw):
        pass

    def unbind(self, *_a, **_kw):
        pass

    def focus_set(self):
        pass

    def columnconfigure(self, *_a, **_kw):
        pass

    def rowconfigure(self, *_a, **_kw):
        pass

    def yview(self, *_a):
        pass

    def set(self, *_a):
        pass

    # -- canvas (dessin d'icônes) --
    def create_line(self, *a, **kw):
        return 1

    create_rectangle = create_line
    create_oval = create_line
    create_polygon = create_line
    create_text = create_line
    create_arc = create_line
    create_window = create_line
    create_image = create_line

    def itemconfig(self, *a, **kw):
        pass

    def coords(self, *a, **kw):
        return ()

    def delete(self, *a, **kw):
        pass

    def tag_bind(self, *a, **kw):
        pass

    # -- fenêtre / géométrie --
    def pack_forget(self):
        self.gestionnaire = ""

    def grid_forget(self):
        self.gestionnaire = ""

    def winfo_exists(self):
        return not self.detruit

    def winfo_rootx(self):
        return 0

    def winfo_rooty(self):
        return 0

    def winfo_pointerx(self):
        return 100

    def winfo_pointery(self):
        return 100

    def winfo_screenwidth(self):
        return 1920

    def winfo_screenheight(self):
        return 1080

    def winfo_x(self):
        return 0

    def winfo_y(self):
        return 0

    def geometry(self, taille=None):
        if taille is None:
            return getattr(self, "_geometry", "")
        self._geometry = taille

    def overrideredirect(self, *a):
        pass

    def state(self, *a):
        return "normal"

    def lift(self, *a):
        pass

    def iconify(self):
        pass

    def wm_attributes(self, *a, **kw):
        pass

    attributes = wm_attributes

    def after(self, _ms, fn=None):
        return "after#0"  # jamais exécuté : les animations restent silencieuses

    def after_cancel(self, *a):
        pass

    def update(self):
        pass

    def update_idletasks(self):
        pass


class _Tk(_Widget):
    def __init__(self, **kw):
        super().__init__(None, **kw)
        self._titre = ""

    def title(self, texte=None):
        if texte is None:
            return self._titre
        self._titre = texte

    def minsize(self, *_a):
        pass

    def protocol(self, *_a, **_kw):
        pass

    def mainloop(self, *_a):
        pass

    def iconphoto(self, *_a):
        pass


class _TkError(Exception):
    pass


class _Entry(_Widget):
    def __init__(self, parent=None, **kw):
        super().__init__(parent, **kw)
        self.texte = ""

    def get(self):
        return self.texte

    def insert(self, index, texte):
        self.texte += str(texte)

    def delete(self, _debut, _fin=None):
        self.texte = ""


class _Combobox(_Widget):
    def __init__(self, parent=None, **kw):
        super().__init__(parent, **kw)
        self._courant = None

    def current(self, index=None):
        if index is None:
            return 0 if self._courant is None else self._courant
        self._courant = index

    def get(self):
        return ""


class _Treeview(_Widget):
    def __init__(self, parent=None, **kw):
        super().__init__(parent, **kw)
        self.items = {}
        self.ordre = []
        self._selection = ()

    def heading(self, _identifiant, **_kw):
        pass

    def column(self, _identifiant, **_kw):
        pass

    def tag_configure(self, _tag, **_kw):
        pass

    def insert(self, parent, _index, iid=None, **kw):
        if iid is None:
            iid = f"item{len(self.ordre)}"
        self.items[iid] = {"parent": parent or "", **kw}
        self.ordre.append(iid)
        return iid

    def item(self, iid, option=None, **kw):
        if kw:
            self.items.setdefault(iid, {}).update(kw)
            return None
        if option is not None:
            valeur = self.items.get(iid, {}).get(option)
            if option == "tags" and not valeur:
                # Python 3.14 renvoie '' pour un item sans tag
                return ""
            return valeur
        return dict(self.items.get(iid, {}))

    def get_children(self, parent=None):
        parent = parent or ""
        return tuple(i for i in self.ordre if self.items.get(i, {}).get("parent") == parent)

    def delete(self, *iids):
        for iid in iids:
            self.items.pop(iid, None)
            if iid in self.ordre:
                self.ordre.remove(iid)

    def selection(self):
        return self._selection

    def selection_remove(self, *_a):
        self._selection = ()


class _Style:
    def theme_use(self, _nom=None):
        return "clam"

    def configure(self, *_a, **_kw):
        pass

    def map(self, *_a, **_kw):
        pass


class _Font:
    def __init__(self, **kw):
        self.kw = kw


class _Messagebox(types.ModuleType):
    def showinfo(self, *_a, **_kw):
        return "ok"

    showwarning = showerror = showinfo

    def askyesno(self, *_a, **_kw):
        return False


def _construire_faux_tkinter():
    fake = types.ModuleType("tkinter")
    fake.Tk = _Tk
    fake.TkVersion = "8.6"
    fake.TclError = _TkError
    fake.Frame = _Widget
    fake.Label = _Widget
    fake.Button = _Widget
    fake.Canvas = _Widget

    font = types.ModuleType("tkinter.font")
    font.Font = _Font
    font.families = lambda: ["DejaVu Sans", "Segoe UI"]

    ttk = types.ModuleType("tkinter.ttk")
    ttk.Style = _Style
    ttk.Entry = _Entry
    ttk.Combobox = _Combobox
    ttk.Treeview = _Treeview
    ttk.Scrollbar = _Widget

    messagebox = _Messagebox("tkinter.messagebox")
    simpledialog = types.ModuleType("tkinter.simpledialog")
    simpledialog.askstring = lambda *_a, **_kw: None
    filedialog = types.ModuleType("tkinter.filedialog")
    filedialog.asksaveasfilename = lambda *_a, **_kw: ""

    fake.ttk = ttk
    fake.font = font
    fake.messagebox = messagebox
    fake.simpledialog = simpledialog
    fake.filedialog = filedialog
    return fake


def _descendants(widget):
    for enfant in widget.winfo_children():
        yield enfant
        yield from _descendants(enfant)


# ---------------------------------------------------------------------------
# Fixture : application branchée sur le faux tkinter
# ---------------------------------------------------------------------------


def brancher_faux(monkeypatch):
    """Installe le faux tkinter dans sys.modules et purge les modules GUI.

    `monkeypatch` restaure automatiquement l'état après le test.
    """
    fake = _construire_faux_tkinter()
    monkeypatch.setitem(sys.modules, "tkinter", fake)
    monkeypatch.setitem(sys.modules, "tkinter.ttk", fake.ttk)
    monkeypatch.setitem(sys.modules, "tkinter.font", fake.font)
    monkeypatch.setitem(sys.modules, "tkinter.messagebox", fake.messagebox)
    monkeypatch.setitem(sys.modules, "tkinter.simpledialog", fake.simpledialog)
    monkeypatch.setitem(sys.modules, "tkinter.filedialog", fake.filedialog)
    for nom in list(sys.modules):
        if nom.startswith("gestnotes_app"):
            monkeypatch.delitem(sys.modules, nom)
    return fake


@pytest.fixture()
def application(tmp_path, monkeypatch):
    brancher_faux(monkeypatch)
    from gestnotes_app.application import Application

    return Application(chemin_donnees=tmp_path / "donnees.json")


VUES = ("accueil", "etudiants", "notes", "bulletins", "classement")


# ---------------------------------------------------------------------------
# Tests structurels
# ---------------------------------------------------------------------------


def test_application_se_construit(application):
    assert application.title().startswith("GestNotes")
    assert application.winfo_children()  # sidebar, zone de vue, barre de statut


def test_chaque_vue_est_rattachee_a_la_fenetre(application):
    """Régression : les vues construites mais jamais pack() -> écran vide."""
    for nom in VUES:
        vue = application.afficher_vue(nom)
        assert vue.winfo_manager() != "", f"la vue « {nom} » n'est pas affichée"
        assert vue.winfo_children(), f"la vue « {nom} » est vide"


def test_tous_les_widgets_des_vues_sont_geres(application):
    """Aucun widget ne doit être créé sans gestionnaire de géométrie."""
    for nom in VUES:
        vue = application.afficher_vue(nom)
        orphelins = [
            w for w in _descendants(vue) if w.winfo_manager() == ""
        ]
        assert not orphelins, (
            f"vue « {nom} » : {len(orphelins)} widget(s) invisible(s) "
            f"(ex. {type(orphelins[0]).__name__})"
        )


def test_navigation_reconstruit_sans_erreur(application):
    for nom in VUES:
        application.afficher_vue(nom)
        application.afficher_vue(nom)  # double passage : reconstruction
        assert application.vue_courante == nom
