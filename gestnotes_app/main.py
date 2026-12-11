"""Point d'entrée de l'application de bureau GestNotes."""

import sys


def main():
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print(
            "Tkinter n'est pas installé.\n"
            "Sur Kali / Debian : sudo apt install python3-tk",
            file=sys.stderr,
        )
        raise SystemExit(1)

    from gestnotes_app.application import Application

    app = Application()
    app.mainloop()


if __name__ == "__main__":
    main()
