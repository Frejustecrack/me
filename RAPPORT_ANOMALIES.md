# Rapport d'anomalies — GestNotes (TP 1, UE INF1327)

Les tests unitaires du dossier `tests/` ont permis d'identifier **8 anomalies**
dans le code initial de `gestnotes/`. Toutes ont été **corrigées** dans cette
version (`gestnotes/` v2.0), et chaque correction est verrouillée par au moins
un test de non-régression (voir la colonne « Test »).

| # | Règle | Fichier | Symptôme observé | Cause | Correction | Test de non-régression |
|---|-------|---------|------------------|-------|------------|------------------------|
| 1 | R1 | `notes.py` | La note **20 est refusée** alors que la règle dit « 0 et 20, bornes incluses » | Comparaison `note < NOTE_MAX` (borne exclue) | `NOTE_MIN <= note <= NOTE_MAX` | `test_borne_superieure_20_acceptee` |
| 2 | R2 | `notes.py` | `moyenne_ponderee([], [])` lève `ZeroDivisionError` au lieu de `ValueError` | Aucun contrôle des listes vides | Refus explicite des listes vides | `test_moyenne_listes_vides_refusees` |
| 3 | R2 | `notes.py` | Listes de **longueurs différentes** : `zip()` tronque silencieusement → moyenne fausse sans erreur | Aucun contrôle de longueur | Refus si `len(notes) != len(coefficients)` | `test_moyenne_notes_plus_longues_refusee` |
| 4 | R2 | `notes.py` | Coefficient non numérique (ex. `"2"`) : `TypeError` au lieu de `ValueError` | Comparaison `coef <= 0` sans contrôle de type | Contrôle numérique (booléens refusés) | `test_moyenne_coefficient_non_numerique_refuse` |
| 5 | R3 | `notes.py` | Moyenne **12 exactement → « Passable »** alors que la règle dit « de 10 à *moins de* 12 : Passable » (donc 12 = « Assez bien ») | Comparaison `moyenne <= 12` | `moyenne < 12` | `test_mention_exactement_12` |
| 6 | R4 | `etudiant.py` | Matricules **`ETU1234567` et `ETU123456X` acceptés** alors qu'il faut exactement 6 chiffres | Motif `re.match(r"ETU\d{6}", ...)` non ancré en fin | `re.fullmatch(r"ETU\d{6}", ...)` | `test_matricule_sept_chiffres_refuse`, `test_matricule_avec_suffixe_refuse` |
| 7 | R4 | `etudiant.py` | Nom composé uniquement d'espaces (`"   "`) accepté, puis enregistré vide après `strip()` | Contrôle `nom == ""` avant nettoyage | Contrôle `nom.strip()` non vide | `test_nom_espaces_seulement_refuse` |
| 8 | R5 | `ue.py` | Note **5 exactement déclarée éliminatoire** alors que la règle dit « *strictement* inférieure à 5 » | Comparaison `ec.note <= NOTE_ELIMINATOIRE` | `ec.note < NOTE_ELIMINATOIRE` | `test_note_exactement_5_n_est_pas_eliminatoire` |
| 9 | R7 | `bulletin.py` | Ex aequo mal classés : 15, 12, 12, 10 → rangs 1, 2, **3**, 4 au lieu de 1, 2, **2**, 4 | Rang = simple index de la liste triée | Rang par palier de moyenne (rang suivant sauté) | `test_classement_ex_aequo_meme_rang_et_rang_sauté` |

> Note : la ligne 4 (coefficients) est un durcissement cohérent avec la phrase
> de R2 « dans tous les autres cas, une ValueError est levée ».

## Règles conformes dès l'origine

- **R6** (semestre) : moyenne pondérée par les crédits, validation à 10 et
  plancher d'UE à 8, crédits obtenus — aucun défaut détecté.
- **R8** (publication du bulletin) : contenu à 5 champs, envoi unique,
  renvoi `False` sans e-mail — aucun défaut détecté.

## Tests associés

```
pytest -q                      # 257 tests, tous verts
pytest --cov=gestnotes --cov-branch --cov-report=term-missing
                               # couverture du coeur métier : 100 %
```

## Suite : interface moderne (2026-12)

L'application a ensuite reçu une refonte visuelle complète (chrome sans
bordure, sidebar à icônes, thème sombre/clair mémorisé, animations). Un
défaut supplémentaire a été **trouvé par les tests** et corrigé : l'import
en valeur de `THEME_ACTUEL` figeait le thème au démarrage, empêchant la
bascule sombre/clair de fonctionner (corrigé par une lecture du module
`theme` à chaque bascule, avec tests de non-régression dans
`tests/test_ui_moderne.py`).
