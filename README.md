# FB FastWatch — Agent intelligent de surveillance des publications Facebook

**Version :** 1.0 · **Date :** 22 décembre 2026
**Type :** application de surveillance et de notification en temps réel
**Plateforme cible :** Facebook (Page publique) · **Environnements :** Google Colab, VPS ou serveur local

FB FastWatch surveille une Page Facebook pour détecter ses **nouvelles
publications le plus vite possible** et vous en informer immédiatement sur
**Telegram**, avec le lien direct vers la publication. Objectif : être parmi
les premiers à réagir (concours, commentaires rapides).

---

## ✨ Fonctionnalités

| Section du cahier des charges | Implémentation |
|---|---|
| **3.1 Surveillance** | Interrogation Meta Graph API (`/posts` puis `/feed`), détection des nouveautés, **dédoublonnage** via contrainte SQLite `UNIQUE`, lien + date de publication, historique complet |
| **3.2 Notifications** | Telegram Bot API : lien direct, **heure de détection**, extrait du message, **signalement des erreurs** de surveillance |
| **3.3 Module de réaction** | Commentaire **prédéfini ou personnalisé**, ouverture rapide de la publication, **validation humaine** avant publication (manuel ou via l'API Graph avec les permissions Meta appropriées) |
| **3.4 Tableau de bord** | État actif/arrêté, Page surveillée, nombre de publications, dernière publication, historique des alertes, erreurs, **délai détection → notification** (Streamlit) |
| **5 Google Colab** | Notebook dédié : installation, secrets, init BDD, démarrage/arrêt, journaux, **restauration de l'historique** — reprise automatique après interruption |
| **6 Fréquence** | Configurable : **15 / 30 / 60 s** (ou tout intervalle ≥ 5 s) ; **Webhooks Meta** supportés (`handle_webhook`) |
| **7 Sécurité** | Identifiants **uniquement** en variables d'environnement ou **Secrets Colab** — jamais dans le code ; jetons masqués dans les journaux et le dashboard |

## 🏗 Architecture

```
Facebook / Meta API  ──►  Module de surveillance (facebook_monitor)
                                │
                                ▼
                    Détection d'une nouvelle publication (post_detector)
                                │
                                ▼
                    Vérification des doublons + enregistrement SQLite (database)
                                │
                                ▼
                    Module de notification Telegram (notification)
                                │
                                ▼
                    Ouverture rapide de la publication (comment_manager)
                                │
                                ▼
                    Commentaire préparé + validation humaine
```

## 📂 Organisation du projet

```
FB-FastWatch/
│
├── notebook/
│   └── FB_FastWatch_Colab.ipynb     # exécution Google Colab
│
├── src/
│   ├── config.py                    # config (env / secrets Colab) + validation
│   ├── facebook_monitor.py          # surveillance Meta Graph API + webhooks
│   ├── post_detector.py             # détection, dédoublonnage, boucle
│   ├── notification.py              # alertes Telegram
│   ├── database.py                 # historique SQLite (posts, alertes, erreurs)
│   ├── comment_manager.py           # module de réaction (validation humaine)
│   ├── dashboard.py                 # tableau de bord Streamlit
│   ├── __main__.py                  # CLI : run / once / status / check
│   └── __init__.py
│
├── database/
│   └── history.db                  # créé à l'exécution (ignoré par git)
│
├── logs/
│   └── application.log             # journal d'exécution (ignoré par git)
│
├── tests/                          # 403 tests (voir § Tests)
│   ├── conftest.py
│   ├── test_detector.py  test_database.py  test_config.py
│   ├── test_monitor.py   test_notification.py  test_comment_manager.py
│   ├── test_dashboard.py test_cli.py  test_integration.py
│
├── requirements.txt
├── .env.example                    # modèle de configuration (jamais de secrets)
└── README.md
```

## 🚀 Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Python **3.10+** requis. **GPU non nécessaire** — environnement CPU suffisant.

## ⚙️ Configuration (jamais d'identifiants dans le code)

Copiez `.env.example` vers `.env` et renseignez vos valeurs, **ou** utilisez
les variables d'environnement, **ou** — sur Colab — les **Secrets** :

| Variable | Rôle |
|---|---|
| `FB_PAGE_ID` | Identifiant de la Page (défaut : `100093998385846`) |
| `META_ACCESS_TOKEN` | Jeton Meta Graph API (accès aux publications) |
| `TELEGRAM_BOT_TOKEN` | Jeton du bot Telegram (@BotFather) |
| `TELEGRAM_CHAT_ID` | Chat destinataire des alertes |
| `FB_INTERVAL` | Fréquence : `15`, `30`, `60`… (secondes) |
| `FB_DEFAULT_COMMENT` | Commentaire prédéfini du module de réaction |
| `FB_DB_PATH` / `FB_LOG_PATH` | Chemins BDD / journaux |

> 🔐 Les jetons sont **masqués** dans `status`, le dashboard et les alertes.
> Ne commitez jamais un fichier `.gitignore`-exclu `.env`.

## 💻 Utilisation

### CLI (local / VPS)

```bash
python -m src check      # vérifie l'accès Page + Telegram
python -m src run        # démarre la surveillance (Ctrl+C pour arrêter)
python -m src run --interval 15 --once   # un cycle à 15 s puis exit
python -m src status     # état du système (JSON)
python -m src once       # un cycle détection + notification
python -m src dashboard  # tableau de bord Streamlit
```

### Google Colab

1. Ouvrez `notebook/FB_FastWatch_Colab.ipynb` dans Colab ;
2. ajoutez les **Secrets** (`META_ACCESS_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) ;
3. exécutez les cellules dans l'ordre (installation → config → vérification → surveillance) ;
4. la cellule **8** sauvegarde/restaure l'historique sur Google Drive.

> ⚠️ Colab n'est pas permanent : à la fin de la session, le notebook
> **reprend son historique** au redémarrage (SQLite). Pour de la veille 24/7,
> migrez sur un VPS avec la **même** commande `python -m src run`.

### Tableau de bord

```bash
streamlit run src/dashboard.py
```

Affiche : état du système, Page surveillée, publications détectées, dernière
publication, historique des alertes, erreurs, délai détection → notification.

## 🧪 Tests

```bash
pytest -v                                  # 403 tests
pytest --cov=src --cov-report=term-missing # couverture 92 %
```

| Fichier | Couvre |
|---|---|
| `test_detector.py` | détection, doublons, reprise, fréquence 15/30/60 s |
| `test_database.py` | historique, contrainte UNIQUE, import/export, reprise après interruption |
| `test_config.py` | validation, secrets masqués, **aucun identifiant en dur** |
| `test_monitor.py` | Graph API (posts→feed), webhooks, erreurs API, état active/stopped |
| `test_notification.py` | format des alertes (lien + heure), refus Telegram, erreurs signalées |
| `test_comment_manager.py` | brouillon, validation humaine, publication manuelle/API |
| `test_dashboard.py` | métriques du tableau de bord (sans affichage réel) |
| `test_cli.py` | commandes `run / once / status / check` |
| `test_integration.py` | chaîne complète **API → détection → SQLite → Telegram** (critères §10) |

## 📐 Grille de conformité — critères de réussite (§10)

| # | Critère | Verrouillé par |
|---|---|---|
| 1 | Surveille la Page avec accès autorisé | `test_monitor.py::test_check_access_success` |
| 2 | Détecte correctement les nouvelles publications | `test_detector.py`, `test_integration.py` |
| 3 | Notification contenant le lien du post | `test_integration.py::test_notification_contains_link_and_time` |
| 4 | Évite les notifications répétées | `test_integration.py::test_no_duplicate_notifications_across_cycles` |
| 5 | Conserve un historique | `test_database.py::test_reprise_apres_interruption` |
| 6 | Fonctionne dans Google Colab | `notebook/FB_FastWatch_Colab.ipynb`, `test_integration.py::test_colab_*` |
| 7 | Migrable vers un VPS sans réécriture | même `python -m src run`, config par variables d'environnement |

## 🔒 Sécurité (§7)

- **Aucun identifiant dans le code** — test dédié `test_no_hardcoded_secrets_in_source` ;
- variables d'environnement ou **Secrets Colab** uniquement ;
- jetons **masqués** (`redacted()`) dans les journaux, CLI et dashboard ;
- aucune donnée personnelle stockée en dehors des publications publiques ;
- **aucun contournement** des protections Facebook : accès via l'API officielle
  et les Webhooks Meta, respect des conditions d'utilisation ;
- commentaires uniquement après **validation humaine** (ou API avec les
  permissions `pages_manage_engagement` sur vos propres Pages).

## 📈 Évolutions futures (§11)

- surveillance de **plusieurs Pages** ;
- profils de notification multiples ;
- classification automatique et **détection de concours** ;
- préparation intelligente de commentaires ;
- tableau de bord statistiques ;
- architecture serveur permanente (webhooks + workers).

## 📄 Licence / Usage

Usage personnel compatible avec les conditions d'utilisation de Meta et de
Telegram. Le mainteneur du dépôt est responsable de l'obtention des jetons
API légitimes.

---

### 🗂 Projet initial (GestNotes)

Ce dépôt contenait **GestNotes v2** (application de gestion des notes,
TP tests unitaires UE INF1327) — voir l'historique Git pour cette version.
