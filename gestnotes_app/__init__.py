"""GestNotes Desktop — application de bureau de gestion des notes.

Couche applicative autour du coeur métier `gestnotes` :
persistance JSON, services (statistiques, exports, mail simulé)
et interface graphique tkinter.
"""

__all__ = ["main"]


def main():
    """Point d'entrée de l'application de bureau."""
    from gestnotes_app.main import main as _main

    _main()
