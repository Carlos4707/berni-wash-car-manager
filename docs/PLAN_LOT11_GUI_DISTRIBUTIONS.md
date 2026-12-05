# Lot 11 — GUI PySide6, correctifs de contrat et distributions : plan et preuve TDD

> **✅ PLAN VALIDÉ — décisions structurantes tranchées le 2026-12-05.**
> `docs/DECISION_LOT11.md` est validé par l'éditeur : D4.1 = A (GUI + correctifs contrat + recette), D4.2 = A (session mémoire + `TransportHttp`), D4.3 = A (correctifs TDD avant GUI), D4.4 = i18n via API avec hash, D4.5 = PySide6 figé 6.12.1, D4.6 = sécurité GUI.
> Références : CDC V3 §10/§11/§16/§17.8 ; `DECISION_LOT9.md` (D2.3/D2.4/D2.5) ; `DECISION_LOT10.md` ; `LOT11_AUDIT.md` ; `PLAN_LOT10.md` (modèle de preuve).
> État réel au 2026-12-05 : lot 10 livré (**225 tests PASS**), **lot 11 non implémenté**, PySide6 non installé, aucun script de build. Nettoyage PostgreSQL fait (0 base `tenant_*`).

## 1. Périmètre

### Livré à la fin du lot 11

1. Correctifs TDD du contrat client/serveur (D4.3) sans modifier les routes publiées : révocation détectée via `valide`/`statut_machine`, `machine_id` + `horodatage_client` au push, `machine_id` au pull.
2. Session en mémoire et `TransportHttp` portant le Bearer, sans aucune persistance du JWT (D4.2).
3. GUI PySide6 cross-plateforme : écran de login, écran principal, états de synchronisation, cache i18n vérifié par hash (repli `fr`), ticket/diagnostic support expurgé, décisions de mise à jour (jamais forcées).
4. `requirements-gui.txt` avec `pyside6==6.12.1` ; configuration de build Linux (ici) et Windows (collègue).
5. Recette locale Linux (Fedora) documentée ; recette Windows à exécuter par le collègue (acceptation cible distincte).

### Exclu explicitement

| Exclusion | Raison |
|---|---|
| App mobile client / paiement client | Dialogue socratique différé (`LOT_CLIENT_MOBILE_PAIEMENT.md`). |
| Envoi e-mail/SMS, installateur Windows | Aucun prestataire/décision ; D4.5. |
| Installation forcée de mise à jour critique | CDC §17.8 : politique ouverte, non inventée. |
| Écriture financière directe côté client | D2.1/D2.5 : autorité serveur, aucune donnée financière en clair localement. |
| Modification des routes `/api/saas/*` | Compatibilité portail V2. |
| Chiffrement SQLite | D2.3 = A (pas de chiffrement). |

## 2. Séquence TDD

- **Tranche 0 — docs + préflight** : `DECISION_LOT11.md`, `LOT11_AUDIT.md`, ce plan ; baseline 225 tests + ruff (déjà exécutés le 2026-12-05, voir `PLAN_LOT10.md`) ; commit `docs(lot11)`.
- **Tranche 1 — correctifs de contrat** (D4.3) : tests RED (`machine_active` manquant, `machine_id` absent du push/pull) → GREEN → refactor. Aucune route serveur modifiée.
- **Tranche 2 — session + transport JWT** (D4.2) : `SessionMemoire`, `TransportHttp`, tests RED/GREEN, aucun token sur disque ni dans les logs.
- **Tranche 3 — cache i18n** (D4.4) : manifeste → hash → contenu → `cache_i18n`, repli `fr` ; tests RED/GREEN.
- **Tranche 4 — état sync + support** : `device_state_local`, expiration 120 h, ticket/diagnostic expurgé ; tests RED/GREEN.
- **Tranche 5 — écrans GUI** : `QApplication`, login, écran principal, worker synchro non bloquant ; tests des composants testables sans serveur (le GUI réel sera vérifié sur poste cible).
- **Tranche 6 — packaging + recette** : `requirements-gui.txt`, spec Linux + script, spec Windows + script PowerShell (configurations fournies, compilation Windows par le collègue) ; documents de recette ; suite complète + ruff ; preuve remplie ; commit `docs(lot11)`.

Checkpoints : un commit `test:` par tranche (RED validé) puis un commit `fix:`/`feat:` (GREEN validé), puis un commit `refactor:` si nécessaire. Ne pas squasher avant d'avoir rempli la section 5.

## 3. Garanties testables

| # | Garantie | Fichier | Type |
|---|---|---|---|
| 1 | Révocation détectée via `valide`/`statut_machine` et file conservée | `test_gui_contrat_sync.py` | unit |
| 2-3 | Push envoie `machine_id` + `horodatage_client` ; pull envoie `machine_id` | `test_gui_contrat_sync.py` | unit |
| 4-5 | JWT en mémoire seulement ; Bearer ajouté à chaque appel ; rien sur disque | `test_gui_session.py` | unit |
| 6-8 | Manifeste public → hash → contenu JWT → cache local ; repli `fr` si hash faux/langue inconnue | `test_gui_i18n_cache.py` | unit |
| 9-10 | État sync depuis `device_state_local`, expiration 120 h, aucun stockage de mot de passe | `test_gui_etat_sync.py` | unit |
| 11-12 | Ticket + diagnostic : liste blanche, aucun secret/champ interdit affiché | `test_gui_support_diagnostic.py` | unit |
| 13 | Chaînes UI toutes issues du catalogue (aucune chaîne codée en dur dans les écrans) | `test_gui_app.py` | unit |
| 14 | Non-régression : 225 tests lot 0-10 verts, `/api/saas/*` inchangé | suite complète | regression |
| 15 | Recette Linux exécutée ici ; recette Windows **à faire par le collègue** (acceptation cible) | `LOT11_RECETTE_*.md` | target |

## 4. Répartition Linux / Windows

- **Code partagé (identique des deux côtés)** : `client/gui/*`, correctifs `client/protocole/*`, `client/local/*`, schémas et services serveur existants.
- **Linux (propriétaire, Fedora)** : `scripts/build_linux.sh`, `packaging/linux/berni-wash.spec`, `packaging/linux/berni-wash.desktop`, `docs/LOT11_RECETTE_LINUX.md` — build et tests exécutés ici.
- **Windows (collègue)** : `packaging/windows/berni-wash.spec`, `scripts/build_windows.ps1`, `docs/LOT11_RECETTE_WINDOWS.md` — configurations fournies, **build/test à exécuter par le collègue sur son poste**. La réussite locale Linux n'établit pas l'acceptation Windows.

## 5. Preuve RED / GREEN

> **À remplir uniquement après exécution réelle. Aucune ligne inventée.**

| Étape | Commande | Résultat |
|---|---|---|
| Audit initial | lecture des docs + exploration du dépôt + grep | `docs/LOT11_AUDIT.md` créé — aucun GUI, PySide6 absent, 3 divergences de contrat, aucun script de build |
| Baseline (2026-12-05, déjà exécutée au lot 10) | `.venv/bin/python -m pytest -q --tb=short` | **225 passed, 6 warnings en 967,13 s (exit 0)** |
| Lint baseline | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| RED tranche 1 (2026-12-05) | `.venv/bin/python -m pytest tests/test_gui_contrat_sync.py -q --tb=short` | **4 failed** — `assert 'EN_LIGNE' == 'REVOQUE'` (2x, `machine_active` inexistant), `TypeError: pousser() got an unexpected keyword argument 'machine_id'`, idem pour `tirer`. Cause intentionnelle : contrat client/serveur divergente. |
| GREEN tranche 1 (2026-12-05) | idem | **4 passed en 0,02 s** — révocation détectée via `valide`/`statut_machine` (file conservée), push mappe `machine_id` + `horodatage_client` vers `OperationSyncEntree`, pull transmet `machine_id`. Aucune route serveur modifiée. Non-régression lot 9 : **13 passed** (`test_lot9_hors_ligne.py`, `test_lot9_modele_local.py`, `test_lot9_reconnexion_pg.py`). |
| Lint tranche 1 | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| RED tranche 2 (2026-12-05) | `.venv/bin/python -m pytest tests/test_gui_session.py -q --tb=line` | **4 failed** — `ModuleNotFoundError: No module named 'client.gui'` (cause intentionnelle : briques GUI absentes). |
| GREEN tranche 2 (2026-12-05) | idem | **4 passed en 0,34 s** — JWT en mémoire (`__slots__`, `repr` masqué, `effacer()`), Bearer ajouté par `TransportHttp`, aucun en-tête sans session, rien sur disque. |
| Lint tranche 2 | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| RED tranche 3 (2026-12-05) | `.venv/bin/python -m pytest tests/test_gui_i18n_cache.py -q --tb=line` | **3 failed, 1 passed** — `ModuleNotFoundError: No module named 'client.gui.i18n'` ; le test « aucun JSON dans client/ » passe déjà. |
| GREEN tranche 3 (2026-12-05) | idem | **4 passed en 0,05 s** — manifeste public → hash SHA-256 des messages triés (contrat serveur) → `cache_i18n`, hash invalide refusé, langue inconnue → repli `fr`, zéro catalogue JSON embarqué dans `client/`. |
| Lint tranche 3 | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| RED tranche 4 (2026-12-05) | `.venv/bin/python -m pytest tests/test_gui_etat_sync.py tests/test_gui_support_diagnostic.py -q --tb=line` | **6 failed** — `ModuleNotFoundError: No module named 'client.gui.etat_sync'` et `client.gui.support` (cause intentionnelle). |
| GREEN tranche 4 (2026-12-05) | idem | **6 passed en 0,05 s** — état lu depuis `device_state_local` + file locale (aucun secret), expiration 120 h fail-closed, absence d'état = pas d'écriture, ticket via API, diagnostic formaté en liste blanche, erreurs remplacées par un message générique (aucune stack trace). |
| Lint tranche 4 | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| RED tranche 5 (2026-12-05) | `.venv/bin/python -m pytest tests/test_gui_app.py -q --tb=short` | **1 erreur de collecte** — `ModuleNotFoundError: No module named 'client.gui.app'` (PySide6 6.12.1 installé entre-temps, cause intentionnelle : écrans absents). |
| GREEN tranche 5 (2026-12-05) | idem | **4 passed en 0,86 s** — `QApplication` idempotente, écran de login dont tous les libellés viennent du catalogue (repli sur la clé), écran principal affichant état + opérations en attente sans secret. |
| Lint tranche 5 | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| Suite complète finale (2026-12-05) | `.venv/bin/python -m pytest -q --tb=short` | **247 passed, 6 warnings en 595,13 s (exit 0)** — 225 lot 0-10 + 22 lot 11, aucune régression. |
| Lint final (2026-12-05) | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |

**Acceptation cible :**
- **Linux (Fedora) :** configuration et spec livrés ; build non compilé ici (`docs/LOT11_RECETTE_LINUX.md`).
- **Windows (collègue) :** **NON PERFORMÉE** — spec et script PowerShell fournis, build et tests à exécuter sur le poste Windows (`docs/LOT11_RECETTE_WINDOWS.md`). La réussite locale n'établit pas l'acceptation Windows.

Checkpoints Git (tous atteignables depuis `HEAD` sur `master`) :
- `a573afb` — `test(lot11): RED reproducteurs contrat sync (revocation, machine_id, horodatage)`
- `89c81b8` — `fix(lot11): contrat sync aligne (revocation, machine_id, horodatage_client) - GREEN 4 tests`
- `157b3b3` — `test(lot11): RED session JWT memoire et TransportHttp Bearer`
- commit `feat` — session mémoire + TransportHttp (GREEN 4 tests)
- `c3186f5` — `test(lot11): RED cache i18n manifeste, hash et repli fr`
- `a30af35` — `feat(lot11): cache i18n GUI via manifeste, hash verifie et repli fr - GREEN 4 tests`
- commit `test` — état sync local, expiration 120 h, diagnostic GUI (RED 6 tests)
- `fb3e166` — `feat(lot11): etat sync 120h et support diagnostic GUI sans secret - GREEN 6 tests`
- commit `test` — écrans PySide6 login/état sync (RED)
- `f2c9829` — `feat(lot11): ecrans PySide6 login et etat sync via catalogue i18n - GREEN 4 tests`
- commit `test` + `feat` — packaging Linux/Windows et recette (tranche 6)

## 6. Risques et limites

| Risque | Mitigation |
|---|---|
| Correctifs de contrat oubliés → GUI ne synchonise pas | Tranche 1 avant tout GUI, tests dédiés, aucune route serveur modifiée. |
| JWT persisté par erreur | Tests 4-5, revue `security-reviewer`, `SessionMemoire` sans sérialisation. |
| Chaînes UI codées en dur | Test 13 via catalogue de test. |
| PySide6 non installé | `requirements-gui.txt` figé 6.12.1 ; installation avant tests GUI (à valider). |
| Différence Linux/Windows | Code partagé identique, configs séparées, acceptation cible Windows par le collègue uniquement. |
| Mise à jour forcée | D4.6 : décision utilisateur, politique d'urgence ouverte non inventée. |
| ENOSPC btrfs | Nettoyage des bases `tenant_*` avant chaque suite complète (fait : 0 base). |

> **Le lot 11 ne doit pas être annoncé livré** tant que la section 5 n'est pas remplie avec des commandes réellement exécutées et que la non-régression des 225 tests n'est pas démontrée. Acceptation Windows = **non performée ici** ; elle sera exécutée par le collègue sur son poste.
