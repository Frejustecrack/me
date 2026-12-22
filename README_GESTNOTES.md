# GestNotes v2 — Application de bureau de gestion des notes

> **Note :** ce document est conservé pour l'historique. Le projet actuel du
> dépôt est **FB FastWatch** (voir [`README.md`](README.md)).

**GestNotes** est une application de gestion des notes d'une université :
gestion des étudiants, saisie des EC / UE / coefficients, calcul automatique
des moyennes, mentions, crédits et validations (règles R1 à R8),
bulletins imprimables et classement de la promotion.

Cette version **v2** née du TP 1 « Tests unitaires » (UE INF1327) :
les **8 défauts volontaires** du code initial ont été trouvés par les tests,
puis **corrigés** (détails dans [`RAPPORT_ANOMALIES.md`](RAPPORT_ANOMALIES.md)),
et le projet a reçu une **vraie interface de bureau** (tkinter).

## ✨ Fonctionnalités

- **Tableau de bord** — effectif, moyenne de la promotion, taux de réussite,
  répartition des mentions, aperçu des bulletins.
- **Étudiants** — recherche, ajout, modification, suppression (validation
  stricte du matricule `ETU` + 6 chiffres et du nom).
- **Notes & UE** — arbre Semestre → UE → EC avec saisie des coefficients et
  notes ; moyenne de l'UE, validation (note éliminatoire < 5), moyenne du
  semestre et crédits recalculés **en direct**.
- **Bulletins** — aperçu « papier » du bulletin, publication par e-mail
  (envoi simulé vers `data/outbox/`), export en fichier texte.
- **Classement** — rangs par moyenne décroissante, ex aequo au même rang avec
  saut du rang suivant (15, 12, 12, 10 → 1, 2, 2, 4), export CSV.
- **Persistance JSON** — toutes les données sont conservées dans
  `data/donnees.json` (un jeu d'exemple est chargé au premier lancement).

## 🚀 Installation

1. Python **3.10+** requis.
2. Sur Kali / Debian, installer tkinter pour l'interface :

```bash
sudo apt install python3-tk
```

3. Créer un environnement virtuel et installer les dépendances :

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 💻 Lancer l'application

```bash
python -m gestnotes_app
```

> Les données sont enregistrées dans `data/donnees.json`, les e-mails
> simulés dans `data/outbox/`. Définissez la variable d'environnement
> `GESTNOTES_DATA` pour changer le dossier de données.

### Interface moderne

- **Chrome sans bordure** : barre de titre personnalisée avec logo, horloge
  en direct, boutons réduire / agrandir / fermer, glisser-déposer de la
  fenêtre, double-clic pour agrandir.
- **Sidebar à icônes** dessinées sur canvas (aucune dépendance externe),
  boutons de navigation avec survol animé, compteur d'étudiants.
- **Thème sombre par défaut** avec bascule instantanée vers le thème clair ;
  le choix est mémorisé dans `data/preferences.json`.
- **Cartes de statistiques animées**, badges de mention, barre d'état
  horodatée, formulaires modernisés.

## 🧪 Tests unitaires

```bash
pytest -v                                              # 257 tests (253 sans écran)
pytest --cov=gestnotes --cov-branch --cov-report=term-missing
pytest --cov=gestnotes --cov-branch --cov-report=html  # rapport htmlcov/
```

### Organisation de la suite

| Fichier | Rôle |
|---------|------|
| `tests/test_notes.py` … `test_bulletin.py` | Tests unitaires des règles **R1 à R8** (bornes, cas limites, non-régression des 8 défauts) |
| `tests/test_services.py` | Services : statistiques, classement, exports, mail simulé |
| `tests/test_cas_utilisation.py` | **37 parcours de bout en bout** (premier lancement, saisie, bulletins, classement, exports, persistance, cas limites) |
| `tests/test_tableaux.py` | Régression Python 3.14 (tags de tableau) |
| `tests/test_structure_gui.py` | Structure de l'interface (faux tkinter) : chaque widget doit être affiché |
| `tests/test_interactions_gui.py` | **Clic par clic** : tous les boutons de chaque vue, effets vérifiés sur les données |
| `tests/test_ui_moderne.py` | Interface moderne : thème sombre/clair et sa persistance, chrome sans cadre, horloge, animations |
| `tests/test_robustesse.py` | Chemins d'erreur : fichier corrompu, sauvegarde impossible, saisies invalides, thème de secours |
| `tests/test_gui_smoke.py` | Fenêtre réelle (ignoré automatiquement sans affichage) |

### Couverture

- **100 %** (instructions et branches) sur le coeur métier `gestnotes/`,
  les services, le stockage, les tableaux, les widgets et les vues
  Accueil — **11 modules à 100 %**.
- **92 %** global en incluant l'interface (chrome, icônes, vues riches),
  dont les branches restantes sont des garde-fous défensifs et des
  callbacks graphiques exécutés uniquement sous un vrai affichage.
- L'interface est testée **sans écran** grâce à un faux tkinter qui
  enregistre widgets et commandes de boutons.

## 🗂 Organisation

```
gestnotes/                 coeur métier (règles R1 à R8)
  notes.py                 R1-R3 : validation des notes, moyenne pondérée, mention
  etudiant.py              R4 : matricule et nom d'un étudiant
  ue.py                    R5-R6 : EC, UE, semestre, crédits
  bulletin.py              R7-R8 : classement (ex aequo) et publication
gestnotes_app/             application de bureau (tkinter)
  application.py           fenêtre principale et navigation
  theme.py, widgets.py     thème visuel et widgets réutilisables
  storage.py               persistance JSON + jeu de données d'exemple
  services.py              statistiques, classement, exports, mail simulé
  views/                   tableau de bord, étudiants, notes & UE, bulletins, classement
tests/                     tests unitaires (pytest)
RAPPORT_ANOMALIES.md       les 8 défauts du code initial, trouvés et corrigés
```

## 📐 Grille de conformité du cahier des charges

| Règle | Objet | Défaut du TP corrigé | Verrouillé par |
|-------|-------|----------------------|----------------|
| R1 | Note = nombre entre 0 et 20 **bornes incluses** | note 20 refusée | `test_notes.py` (bornes) |
| R2 | Moyenne pondérée, listes non vides de même longueur, coefficients > 0 | listes vides, longueurs tronquées, TypeError | `test_notes.py` (R2) |
| R3 | Mention : Ajourné / Passable / Assez bien / Bien / Très bien | 12 → « Passable » | `test_notes.py` (R3) |
| R4 | Matricule `ETU` + 6 chiffres, nom non vide (espaces ignorés) | matricule non ancré, nom d'espaces | `test_etudiant.py` |
| R5 | UE validée : moyenne ≥ 10 et aucune note **strictement** < 5 | note 5 éliminatoire | `test_ue.py` |
| R6 | Semestre : moyenne pondérée par crédits, validation ≥ 10 avec UE ≥ 8 | *(conforme)* | `test_semestre.py` |
| R7 | Classement : ex aequo même rang, rang suivant sauté | rangs 1,2,3,4 | `test_bulletin.py` (R7) |
| R8 | Bulletin : 5 champs, envoi e-mail unique, `False` sans e-mail | *(conforme)* | `test_bulletin.py` (R8) |

Chaque correction est verrouillée par au moins un test de non-régression ;
le détail est dans [`RAPPORT_ANOMALIES.md`](RAPPORT_ANOMALIES.md).
