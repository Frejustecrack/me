"""Vue « Bulletins » : aperçu du bulletin, publication par e-mail simulé, export texte."""

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from gestnotes_app.services import format_bulletin_texte
from gestnotes_app.storage import bulletin_de
from gestnotes_app.theme import COULEURS, police
from gestnotes_app.widgets import (
    badge,
    bouton_contour,
    bouton_plein,
    couleurs_mentions,
    en_tete,
)


class VueBulletins(tk.Frame):
    """Consultation et publication des bulletins d'un étudiant."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=COULEURS["fond"])
        self.app = app
        self.etudiants = app.donnees["etudiants"]
        self.i_etu = 0 if self.etudiants else None
        self.i_sem = 0

        en_tete(
            self,
            "Bulletins",
            "Aperçu du bulletin, publication par e-mail (simulée) et export texte",
        )
        self._construire_barre()
        self._construire_bulletin()
        self._tout_rafraichir()

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def _construire_barre(self):
        barre = tk.Frame(self, bg=COULEURS["fond"])
        barre.pack(fill="x", padx=28, pady=(0, 12))
        tk.Label(
            barre, text="Étudiant :", font=police(9, True),
            bg=COULEURS["fond"], fg=COULEURS["texte_faible"],
        ).pack(side="left")
        self.combo_etu = ttk.Combobox(barre, state="readonly", width=30, font=police(10))
        self.combo_etu.pack(side="left", padx=(6, 16))
        self.combo_etu.bind("<<ComboboxSelected>>", self._etudiant_change)

        tk.Label(
            barre, text="Semestre :", font=police(9, True),
            bg=COULEURS["fond"], fg=COULEURS["texte_faible"],
        ).pack(side="left")
        self.combo_sem = ttk.Combobox(barre, state="readonly", width=8, font=police(10))
        self.combo_sem.pack(side="left", padx=(6, 12))
        self.combo_sem.bind("<<ComboboxSelected>>", self._semestre_change)

    def _construire_bulletin(self):
        self.carte = tk.Frame(
            self, bg=COULEURS["panneau"],
            highlightbackground=COULEURS["bordure"], highlightthickness=1,
        )
        self.carte.pack(fill="both", expand=True, padx=28, pady=(0, 10))

        self.entete_carte = tk.Label(
            self.carte, text="BULLETIN DE NOTES", font=police(14, True),
            bg=COULEURS["panneau"], fg=COULEURS["texte"], anchor="w",
        )
        self.entete_carte.pack(fill="x", padx=22, pady=(18, 2))
        self.label_identite = tk.Label(
            self.carte, text="", font=police(10), bg=COULEURS["panneau"],
            fg=COULEURS["texte_faible"], anchor="w",
        )
        self.label_identite.pack(fill="x", padx=22)
        tk.Frame(self.carte, bg=COULEURS["bordure"], height=1).pack(
            fill="x", padx=22, pady=(12, 0)
        )

        self.zone_ues = tk.Frame(self.carte, bg=COULEURS["panneau"])
        self.zone_ues.pack(fill="both", expand=True, padx=22, pady=10)

        tk.Frame(self.carte, bg=COULEURS["bordure"], height=1).pack(
            fill="x", padx=22, pady=(0, 12)
        )

        synthese = tk.Frame(self.carte, bg=COULEURS["panneau"])
        synthese.pack(fill="x", padx=22, pady=(0, 14))

        bloc_moyenne = tk.Frame(synthese, bg=COULEURS["panneau"])
        bloc_moyenne.pack(side="left")
        tk.Label(
            bloc_moyenne, text="Moyenne générale", font=police(9),
            bg=COULEURS["panneau"], fg=COULEURS["texte_faible"],
        ).pack(anchor="w")
        self.label_moyenne = tk.Label(
            bloc_moyenne, text="—", font=police(22, True),
            bg=COULEURS["panneau"], fg=COULEURS["accent"],
        )
        self.label_moyenne.pack(anchor="w")

        self.zone_mention = tk.Frame(synthese, bg=COULEURS["panneau"])
        self.zone_mention.pack(side="left", padx=(40, 0))
        tk.Label(
            self.zone_mention, text="Mention", font=police(9),
            bg=COULEURS["panneau"], fg=COULEURS["texte_faible"],
        ).pack(anchor="w")
        self.zone_mention_badge = tk.Frame(self.zone_mention, bg=COULEURS["panneau"])
        self.zone_mention_badge.pack(anchor="w", pady=(4, 0))

        self.zone_decision = tk.Frame(synthese, bg=COULEURS["panneau"])
        self.zone_decision.pack(side="left", padx=(40, 0))
        tk.Label(
            self.zone_decision, text="Décision", font=police(9),
            bg=COULEURS["panneau"], fg=COULEURS["texte_faible"],
        ).pack(anchor="w")
        self.zone_decision_badge = tk.Frame(self.zone_decision, bg=COULEURS["panneau"])
        self.zone_decision_badge.pack(anchor="w", pady=(4, 0))

        actions = tk.Frame(synthese, bg=COULEURS["panneau"])
        actions.pack(side="right")
        bouton_plein(actions, "Publier par e-mail", self._publier).pack(
            side="left", padx=(0, 8)
        )
        bouton_contour(actions, "Exporter en texte…", self._exporter).pack(side="left")

    # ------------------------------------------------------------------
    # Données courantes
    # ------------------------------------------------------------------

    def _etudiant_courant(self):
        if self.i_etu is None or not (0 <= self.i_etu < len(self.etudiants)):
            return None
        return self.etudiants[self.i_etu]

    def _semestre_courant(self):
        etu = self._etudiant_courant()
        if etu is None:
            return None
        semestres = etu.get("semestres", [])
        if not (0 <= (self.i_sem or 0) < len(semestres)):
            return None
        return semestres[self.i_sem or 0]

    # ------------------------------------------------------------------
    # Rafraîchissement
    # ------------------------------------------------------------------

    def _tout_rafraichir(self):
        self.combo_etu["values"] = [
            f"{e['matricule']} — {e['nom']}" for e in self.etudiants
        ]
        if self.etudiants:
            self.combo_etu.current(max(0, min(self.i_etu or 0, len(self.etudiants) - 1)))
            self.i_etu = self.combo_etu.current()
        etu = self._etudiant_courant()
        libelles = [s.get("libelle", "?") for s in (etu or {}).get("semestres", [])]
        self.combo_sem["values"] = libelles
        if libelles:
            self.i_sem = max(0, min(self.i_sem or 0, len(libelles) - 1))
            self.combo_sem.current(self.i_sem)
        else:
            self.i_sem = None
        self._afficher_bulletin()

    def _afficher_bulletin(self):
        for zone in (self.zone_ues, self.zone_mention_badge,
                     self.zone_decision_badge):
            for enfant in zone.winfo_children():
                enfant.destroy()
        etu = self._etudiant_courant()
        sem = self._semestre_courant()
        if etu is None or sem is None:
            self.entete_carte.configure(text="BULLETIN DE NOTES")
            self.label_identite.configure(
                text="Aucun semestre à afficher — créez-en dans « Notes & UE »."
            )
            self.label_moyenne.configure(text="—")
            return

        try:
            bulletin = bulletin_de(etu, sem)
        except ValueError as exc:
            self.entete_carte.configure(text="BULLETIN DE NOTES")
            self.label_identite.configure(text=f"Semestre incomplet : {exc}")
            self.label_moyenne.configure(text="—")
            return

        donnees = bulletin.contenu()
        libelle = sem.get("libelle", "")
        self.entete_carte.configure(
            text=f"BULLETIN DE NOTES — {libelle}" if libelle else "BULLETIN DE NOTES"
        )
        self.label_identite.configure(
            text=f"Matricule : {donnees['matricule']}     Nom : {donnees['nom']}"
        )

        for ue in bulletin.semestre.ues:
            statut = "validée" if ue.est_validee() else "non validée"
            ligne = tk.Frame(self.zone_ues, bg=COULEURS["panneau"])
            ligne.pack(fill="x", pady=(6, 0))
            tk.Label(
                ligne,
                text=f"{ue.code} — {ue.credits:g} crédits",
                font=police(10, True), bg=COULEURS["panneau"], fg=COULEURS["texte"],
                anchor="w",
            ).pack(side="left")
            tk.Label(
                ligne, text=f"moyenne {ue.moyenne():.2f}/20 — {statut}",
                font=police(9), bg=COULEURS["panneau"],
                fg=COULEURS["succes"] if ue.est_validee() else COULEURS["danger"],
            ).pack(side="right")
            for ec in ue.ecs:
                tk.Label(
                    self.zone_ues,
                    text=f"      · {ec.nom} (coefficient {ec.coefficient:g}) : "
                         f"{ec.note:g}/20",
                    font=police(9), bg=COULEURS["panneau"],
                    fg=COULEURS["texte_faible"], anchor="w",
                ).pack(fill="x")

        self.label_moyenne.configure(text=f"{donnees['moyenne']:.2f} / 20")
        badge(
            self.zone_mention_badge,
            donnees["mention"],
            couleurs_mentions().get(donnees["mention"], COULEURS["accent"]),
        ).pack(anchor="w")
        badge(
            self.zone_decision_badge,
            donnees["decision"],
            COULEURS["succes"] if donnees["decision"] == "Validé" else COULEURS["danger"],
        ).pack(anchor="w")

    # ------------------------------------------------------------------
    # Événements et actions
    # ------------------------------------------------------------------

    def _etudiant_change(self, _event):
        self.i_etu = self.combo_etu.current()
        self.i_sem = 0
        self._tout_rafraichir()

    def _semestre_change(self, _event):
        self.i_sem = self.combo_sem.current()
        self._afficher_bulletin()

    def _publier(self):
        etu = self._etudiant_courant()
        sem = self._semestre_courant()
        if etu is None or sem is None:
            return
        try:
            bulletin = bulletin_de(etu, sem)
        except ValueError as exc:
            messagebox.showerror("Bulletin incomplet", str(exc), parent=self)
            return

        if not bulletin.publier(self.app.service_mail):
            if not messagebox.askyesno(
                "E-mail manquant",
                "Cet étudiant n'a pas d'adresse e-mail.\n"
                "Voulez-vous en saisir une maintenant ?",
                parent=self,
            ):
                return
            email = simpledialog.askstring(
                "Adresse e-mail", "Adresse e-mail de l'étudiant :", parent=self
            )
            if not email or not email.strip():
                return
            etu["email"] = email.strip()
            self.app.enregistrer()
            bulletin = bulletin_de(etu, sem)
            if not bulletin.publier(self.app.service_mail):
                messagebox.showerror("Échec", "L'envoi a échoué.", parent=self)
                return

        messagebox.showinfo(
            "Bulletin publié",
            f"Bulletin envoyé à {etu['email']} (envoi simulé).\n"
            f"Le fichier se trouve dans le dossier « outbox » des données.",
            parent=self,
        )
        self.app.message_statut(
            f"Bulletin de {etu['nom']} publié vers {etu['email']}."
        )

    def _exporter(self):
        etu = self._etudiant_courant()
        sem = self._semestre_courant()
        if etu is None or sem is None:
            return
        try:
            bulletin = bulletin_de(etu, sem)
        except ValueError as exc:
            messagebox.showerror("Bulletin incomplet", str(exc), parent=self)
            return
        chemin = filedialog.asksaveasfilename(
            parent=self,
            title="Exporter le bulletin",
            defaultextension=".txt",
            initialfile=f"bulletin_{etu['matricule']}_{sem.get('libelle', 'S')}.txt",
            filetypes=[("Fichier texte", "*.txt")],
        )
        if not chemin:
            return
        texte = format_bulletin_texte(bulletin, sem.get("libelle", ""))
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(texte + "\n")
        self.app.message_statut(f"Bulletin exporté vers {chemin}.")
