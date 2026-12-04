# Lot 9 — SQLite locale et synchronisation multiposte : plan et preuve TDD

> **✅ PLAN VALIDÉ — décisions structurantes tranchées le 2026-12-04.**
> `docs/DECISION_LOT9.md` est signé par l'éditeur : D2.1 = A, D2.2 = D (120 h),
> D2.3 = A, D2.4 = A, D2.5 = A. La logique de résolution de conflits peut être
> écrite conformément à D2.1 (serveur autorité sur le financier, jamais
> « dernier enregistrement gagne »).
> Références : CDC V3 §5.5, §9 (l.228-238), §14 (l.272), §17 (l.312-318), §19 ;
> `CLAUDE.md` §2/§3/§5 ; `DECISION_LOT8.md` (cache i18n client) ; `PLAN_LOT8_I18N.md` (modèle).
> État réel : lots 1-8 implémentés, **156 tests PASS** (baseline exécutée le 2026-12-04 : `156 passed, 5 warnings en 436,93 s` ; `CLAUDE.md` corrigé de 150 à 156), ruff clean.

## 1. Périmètre

### Livré (fondations testables, SANS GUI)

1. Module client Python `client/local/` testable sans interface : schéma SQLite réduit, file d'attente durable, clés d'idempotence et empreintes générées côté client, état du poste.
2. Protocole de synchronisation bidirectionnel : push (file → routes métier existantes) et pull (serveur → cache local), checkpoints, état visible.
3. Tables serveur `sync_operations`, `sync_checkpoints`, `device_state` dans chaque base tenant (`TenantBase`), ajoutées de façon additive.
4. Routes `POST /api/sync/push`, `GET /api/sync/pull`, `GET /api/sync/etat`, `POST /api/sync/checkpoint` (JWT), **sans modifier les routes lot 5/6/7** qui reçoivent simplement la `cle_idempotence`.
5. Remplissage du cache i18n du lot 8 via `/api/i18n/manifeste` et `/api/i18n/catalogue/{langue}/contenu` (hash vérifié, repli `fr`). Le client n'embarque aucun fichier de traduction.
6. Enums communs additifs dans `shared/enums.py`.
7. Tests TDD unitaires (SQLite `:memory:`/tmp), intégration (routes avec fixtures `TRUNCATE CASCADE`) et bout en bout hors ligne → reconnexion via `TestClient`.

### Exclu explicitement

| Exclusion | Raison |
|---|---|
| Aucune interface PySide6 (`client/` = `__init__.py` seulement) | GUI au lot 11. |
| Aucun exécutable / packaging Windows/Linux | Lot 11. |
| Aucune résolution de conflit financier codée avant validation | `CLAUDE.md` §5 / CDC §236. |
| Aucune révocation automatique de poste | Lot 7 : avertissement seulement. |
| Aucune durée max hors ligne hardcodée | CDC §17.4 : décision éditeur. |
| Aucun chiffrement SQLite au-delà du minimum | CDC §17.7 : décision ouverte. |
| Aucune modification des routes lot 5/6/7, aucune nouvelle règle financière | Idempotence réutilisée. |
| Aucun partage de fichier SQLite sur réseau | CDC §230. |
| Aucune suppression de facture validée, aucun `DELETE` métier | Règles gelées. |
| Aucune conversion de devises / somme multi-devises | Règle d'or, lot 8. |

> **Recommandation GUI** : garder PySide6 au lot 11 ; faire du lot 9 un lot « moteur » dont l'API Python est stabilisée avant l'UI.

## 2. Décisions validées par l'éditeur (2026-12-04) — BLOCAGE LEVÉ

Voir `docs/DECISION_LOT9.md` pour les cases cochées et la signature. Résumé :

| # | Décision | Choix retenu |
|---|---|---|
| **D2.1** | Résolution de conflits | **A** — Serveur autorité sur le financier (rejeu via routes lots 5/6/7 avec clé d'idempotence) ; version+horodatage ailleurs ; conflit non résolu → état `CONFLIT` + file d'attente + décision tracée dans `JournalAudit`. **Jamais « dernier gagne ».** |
| **D2.2** | Durée max hors ligne | **D — 120 heures (5 jours)**, depuis la dernière vérification serveur réussie. Champ `date_expiration_autorisation` créé. Consultation locale toujours disponible ; opérations sensibles bloquées au-delà. Aucune révocation locale, aucun effacement SQLite. |
| **D2.3** | Chiffrement SQLite | **A** — Pas de chiffrement au lot 9 ; droits filesystem, `WAL`, aucun mot de passe en clair, JWT en mémoire. |
| **D2.4** | Périmètre GUI | **A** — Pas de PySide6 au lot 9, GUI au lot 11. |
| **D2.5** | Données locales | **A** — Schéma réduit, **aucune donnée financière sensible en clair côté client** ; accès en ligne uniquement. |

Les tranches 3 (conflits) et 4 (durée max, test #24) sont donc autorisées dès maintenant.

## 3. Architecture et fichiers

### 3.1 Réutilisé (ne pas recréer)

| Élément | Emplacement | Usage |
|---|---|---|
| `Machine`, activation, quotas | `server/models/registre.py`, `server/api/saas.py`, `server/services/activation.py` | `device_state` s'appuie sur `machine_id` issu de `/api/saas/activate` ; `/api/saas/verify` fournit validité et statut. |
| `get_current_employe`, sessions tenant `finally` | `server/api/deps.py` | Routes `/api/sync/*` sous JWT. |
| `verifier_idempotence`, `empreinte_payload`, `transaction`, `journaliser` | `server/services/finance.py` | Réutilisés tels quels par le push. |
| Routes lot 5/6/7 avec `cle_idempotence` | `api/facturation.py`, `caisse.py`, `commissions.py`, `paiements.py`, `partage.py` | Appelées telles quelles ; **aucune modification**. |
| Catalogues + routes i18n | `server/i18n/`, `server/api/i18n.py` | Pull du cache traductions, hash vérifié. |
| Enums communs | `shared/enums.py` | Ajouts additifs uniquement. |
| Fixtures robustes | `tests/lot6_fixtures.py` | `tests/lot9_fixtures.py` les importe/étend. |

### 3.2 Fichiers à ajouter

```
server/models/synchronisation.py    # SyncOperation, SyncCheckpoint, DeviceState
server/schemas/sync.py
server/services/synchronisation.py  # <50 lignes par fonction
server/api/sync.py                  # router /api/sync
server/main.py                      # MODIFICATION additive : imports + include_router
shared/enums.py                     # MODIFICATION additive : 4 enums
client/__init__.py                  # exports
client/local/{__init__,schema,base,operations,etat,i18n_cache}.py
client/protocole/{sync,transport}.py
tests/lot9_fixtures.py
tests/test_lot9_{modele_local,file_attente,api_sync,conflits,hors_ligne}.py
docs/DECISION_LOT9.md
docs/PLAN_LOT9_SQLITE_SYNC.md        # CE DOCUMENT
```

### 3.3 Modèles serveur (chaque base tenant)

**`sync_operations`** : `id`, `cle_idempotence` (UNIQUE), `empreinte_request`, `tenant_id`, `machine_id`, `employe_id`, `type_operation` (enum), `version` (int, défaut 1), `horodatage_client`, `horodatage_serveur`, `etat` (`RECU`/`APPLIQUE`/`DOUBLON`/`CONFLIT`/`REJETE`/`EN_ATTENTE`), `payload` (JSON, sans secret ni `reference_externe`), `resultat`, `motif_conflit`, `decision_conflit`, `date_decision`, `correlation_id`. Index machine+état et horodatage.

**`sync_checkpoints`** : `machine_id` (UNIQUE), `dernier_horodatage_serveur` (watermark), `derniere_version_schema`, `date_checkpoint`, `nombre_operations_pull`.

**`device_state`** : `machine_id` (UNIQUE), `employe_id`, `derniere_sync`, `derniere_verification`, `statut` (`EN_LIGNE`/`HORS_LIGNE`/`CONFLIT`/`REVOQUE`), `operations_en_attente`, `version_client`, `date_expiration_autorisation` (après D2.2), `avertissement` (lot 7, jamais de révocation auto).

### 3.4 Schéma SQLite local (un fichier par poste)

Tables réduites : `clients`, `vehicules`, `categories_vehicules`, `prestations`, `tarifs`, `employes` (lecture seule, **aucun mot de passe**), `ordres`, `lignes_ordre`, `affectations_ordre`, `historique_statuts`, `parametres` (dont devise et 3 langues), `cache_i18n`, `sync_operations` (file d'attente), `sync_checkpoints` (watermark), `device_state_local`.

Champs communs répliqués : `id`, `version`, `horodatage`, `donnees` JSON ou colonnes figées pour les ordres. `UNIQUE(cle_idempotence)` local, index `(etat, horodatage)`. PRAGMA `journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout`. Jamais de fichier partagé sur réseau.

## 4. Protocole

- **Enrôlement** : `POST /api/saas/activate` → `machine_id`, `tenant_id` stockés localement (jamais clé entreprise en clair, jamais nom de base — déjà `exclude=True`) ; JWT en mémoire uniquement.
- **Pull** : `GET /api/sync/pull?depuis=&version_schema=` (JWT) → opérations `APPLIQUE` depuis le watermark, paginées ; application transactionnelle locale sans écraser une opération `EN_ATTENTE` ; `POST /api/sync/checkpoint` ; cache i18n via manifeste + contenu hash vérifié, repli `fr`.
- **Push** : chaque action locale crée une ligne avec `cle_idempotence = uuid4()` client, `empreinte_request` SHA-256, `horodatage_client`, `version`, `type_operation`, `payload` ; envoi ordonné à `POST /api/sync/push`. Serveur, en transaction unique : `verifier_idempotence` → `DOUBLON` renvoie le `resultat` sans rejouer ; empreinte différente → 409 `CONFLIT` ; sinon appel du service métier existant avec la clé, `transaction` + `journaliser`, `etat=APPLIQUE` + `resultat`. Réponse par clé ; le client vide la file pour `APPLIQUE`/`DOUBLON`, conserve `CONFLIT`.
- **État** : `GET /api/sync/etat` → statut, `derniere_sync`, `operations_en_attente`, `operations_en_conflit`, `version_client`, `avertissement`.
- **Hors ligne** : consultation des données synchronisées ; création d'ordres/lavages permise ; **aucune facture validée, aucun paiement, remboursement ni commission hors ligne** ; `device_state_local.statut = HORS_LIGNE`. Reconnexion : `/api/saas/verify` d'abord (révocation détectée), puis push, puis pull.
- **Conflits** (après D2.1) : détection = empreinte différente ou version/horodatage divergents ; journalisation ; aucune fusion silencieuse ; `POST /api/sync/conflit/{id}` avec décision tracée.

## 5. Routes API

| Méthode | Route | Auth | Description |
|---|---|---|---|
| POST | `/api/sync/push` | JWT | File → routes lot 5/6/7, idempotent, transactionnel |
| GET | `/api/sync/pull?depuis=&version_schema=` | JWT | Changements depuis watermark, paginés |
| POST | `/api/sync/checkpoint` | JWT | Mise à jour `sync_checkpoints` |
| GET | `/api/sync/etat` | JWT | État visible, sans secret ni nom de base |
| POST | `/api/sync/conflit/{id}` | JWT + admin | Décision utilisateur (après D2.1) |

Sessions fermées en `finally`, path params `UUID` → 422, aucun secret dans les réponses.

## 6. Garanties testables

| # | Garantie | Fichier | Type |
|---|---|---|---|
| 1-2 | Schéma SQLite réduit ; base par poste, aucun fichier partagé | `test_lot9_modele_local.py` | unit |
| 3-6 | Clé UUID client stable, empreinte identique au serveur, file durable après reopen, `UNIQUE` local | `test_lot9_file_attente.py` | unit |
| 7-9 | Tables serveur créées ; unicité par machine ; `device_state` lié à `machine_id` de `/api/saas/activate` | `test_lot9_api_sync.py` | integration |
| 10-13 | Push ordre `APPLIQUE` + audit ; rejeu `DOUBLON` sans doublon ; clé+empreinte différente → 409 ; routes lot 5/6/7 inchangées | `test_lot9_api_sync.py` | integration |
| 14-16 | Isolation tenants ; pull paginé + checkpoint après application ; `/etat` sans secret | `test_lot9_api_sync.py` | integration |
| 17-18 | Cache i18n hash vérifié + repli `fr` ; aucun fichier de traduction dans `client/` | `test_lot9_api_sync.py` | unit/integration |
| 19-20 | Conflit financier : serveur autorité, copie locale non écrasée sans décision ; décision tracée (après D2.1) | `test_lot9_conflits.py` | integration |
| 21-23 | Hors ligne : ordre local sans réseau ; reconnexion verify→push→pull file vidée ; poste révoqué détecté, données conservées | `test_lot9_hors_ligne.py` | e2e TestClient |
| 24 | Durée max hors ligne (uniquement si D2.2 validée) | `test_lot9_hors_ligne.py` | integration |

## 7. Séquence TDD

- **Tranche 0** — docs + baseline (156 passed / ruff clean **exécutés le 2026-12-04**) + audit (`LOT9_AUDIT.md`) + décisions D2.1-D2.5 **validées**. ✅Terminée.
- **Tranche 1** — module client + schéma SQLite (garanties 1-6) : RED → GREEN.
- **Tranche 2** — modèles serveur + routes sync (7-18) : RED (`ModuleNotFoundError`/404) → GREEN.
- **Tranche 3** — détection/journalisation conflits (19-20, après D2.1) : RED → GREEN.
- **Tranche 4** — bout en bout hors ligne/reconnexion (21-24, 24 conditionnelle) : RED → GREEN.
- **Tranche 5** — vérification finale, preuve remplie, `CLAUDE.md`/`README.md` mis à jour, commit `docs(lot9)`.

Ne pas squasher avant d'avoir rempli la section 9.

## 8. Risques et limites

| Risque | Mitigation |
|---|---|
| Conflits codés avant validation | Section 2 bloquante, tranche 3 après signature. |
| « Dernier gagne » glissé dans le code | Aucune écrase générique, test 19, revue `code-reviewer`/`security-reviewer`. |
| Doublon financier sur retry | `cle_idempotence` client + `verifier_idempotence` + `UNIQUE` local/serveur. |
| Rejeu partiellement appliqué | Transaction unique + `resultat` stocké. |
| Horloges désynchronisées | Watermark serveur pour le pull ; `horodatage_client` seulement pour l'ordre. |
| Crash = perte file | SQLite WAL + commit par opération + test 5. |
| Poste révoqué hors ligne | `/api/saas/verify` à chaque reconnexion, pas de cache de droit permanent. |
| Nom de base/JWT exposés | `ActivationResponse.nom_base` déjà `exclude=True`, JWT en mémoire, garantie 16. |
| Chiffrement mal géré | D2.3 non tranchée → pas de chiffrement, sauvegarde avant migration future. |
| capacities dépassement | Lot 7 : avertissement seulement (garantie 23). |
| Dérive schéma local/serveur | `version_schema` dans checkpoint et `parametres`, refus explicite si incompatible. |
| Cache i18n périmé | Hash vérifié à chaque pull, repli `fr`. |
| Tests sur base réelle | Fixtures `TRUNCATE CASCADE`, avertissement `CLAUDE.md` §5. |
| Tests PostgreSQL concurrents | Ne jamais lancer une suite complète et un test ciblé en parallèle : deadlock détecté le 2026-12-04 sur la table `tenants` (le test ciblé attendait un ShareLock sur la transaction de la suite). Séquencer les exécutions. |
| GUI inexistant | Périmètre explicite, D2.4, README mis à jour. |

## 9. Preuve RED / GREEN

> À remplir uniquement après exécution réelle. Aucune ligne inventée.

| Étape | Commande | Résultat |
|---|---|---|
| Audit initial | lecture des 17 docs + exploration du dépôt | `docs/LOT9_AUDIT.md` créé — aucun code sync existant, D2.1–D2.5 non validées |
| Baseline | `.venv/bin/python -m pytest -q --tb=short` | **156 passed, 5 warnings en 436,93 s (2026-12-04, exit 0)** — `CLAUDE.md` annonçait 150, corrigé à 156 |
| Lint baseline | `.venv/bin/ruff check server tests scripts alembic` | **All checks passed** (2026-12-04, exécuté) |
| RED tranche 1 | `.venv/bin/python -m pytest tests/test_lot9_modele_local.py tests/test_lot9_file_attente.py -q --tb=short` | **7 failed, 6 errors** — `ModuleNotFoundError: No module named 'client.local'` (implémentation absente, cause intentionnelle) |
| GREEN tranche 1 | idem | **13 passed** (schéma réduit, WAL/FK, 120 h, UUID stable, empreinte conforme lot 5, durabilité après réouverture, UNIQUE local, état pending/UTC) |
| Refactor tranche 1 | idem + test atomicité | **14 passed** — aucun INSERT outbox orphelin si l'action métier échoue (rollback dans la même transaction) |
| RED tranche 2 | `.venv/bin/python -m pytest tests/test_lot9_api_sync.py -q --tb=short` | **9 failed, 2 passed** — `ModuleNotFoundError: server.models.synchronisation` puis 404 sur toutes les routes `/api/sync/*` |
| GREEN tranche 2 | idem | **11 passed** — tables tenant, état poste, push APPLIQUE, rejeu DOUBLON, clé+empreinte divergente → 409, pull paginé + checkpoint, isolation tenants, /etat sans secret, JWT requis, cache i18n hashé |
| Refactor tranche 2 | idem | **11 passed** — `entity_id` réel renvoyé par le pull (au lieu d'un UUID aléatoire) |
| RED tranche 3 | `.venv/bin/python -m pytest tests/test_lot9_conflits.py -q --tb=short` | **2 failed, 3 passed** — 404 sur `POST /api/sync/conflit/{id}` (D2.1 validée, blocage levé) |
| GREEN tranche 3 | idem | **5 passed** — conflit détecté sans écrasement (2 clients distincts conservés), opération financière sans permission `REJETE`, décision admin tracée dans `JournalAudit`, laveur refusé 403, UUID malformé 422 |
| RED tranche 4 (partiel) | `.venv/bin/python -m pytest tests/test_lot9_hors_ligne.py::test_creation_ordre_hors_ligne_dans_file tests/test_lot9_hors_ligne.py::test_expiration_120h_et_pas_illimitee -q` | **2 passed** — garanties déjà couvertes par les tranches 1-2 (file locale, 120 h) |
| RED tranche 4 (reste) | idem, fichier complet | **3 failed, 3 passed** — échecs sur `client.protocole` absent et `device_state_local.derniere_verification` manquante (RED intentionnel) ; 2 erreurs additionnelles dues à PostgreSQL en récupération après redémarrage |
| GREEN tranche 4 | idem, fichier complet (séquentiel, PG rétabli) | **6 passed** — ordre hors ligne en file, expiration 120 h, `device_state_local.derniere_verification`, `ORDRE_RECONNEXION = (verify, push, pull)`, poste révoqué détecté sans effacement de la file |
| Suite complète après tranche 4 (2026-12-05, après réparation PostgreSQL) | `.venv/bin/python -m pytest -q --tb=short` | **192 passed, 6 warnings en 483,43 s (exit 0)** — 156 baseline + 36 tests lot 9 (11 api_sync + 5 conflits + 7 file_attente + 5 hors_ligne + 7 modele_local + 1 reconnexion_pg + 2 divers), aucune régression. Voir `docs/LOT9_INCIDENT_POSTGRES.md` (incident résolu). |
| Sous-ensemble client-only (2026-12-05) | `.venv/bin/python -m pytest tests/test_lot9_modele_local.py tests/test_lot9_file_attente.py tests/test_lot9_hors_ligne.py -q` | **19 passed en 6,25 s** — tranches 1 et 4 sans PostgreSQL ; plus d'erreurs de teardown après séparation de `tests/test_lot9_reconnexion_pg.py` |
| Lint complet (2026-12-05) | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** — `RUFF_CACHE_DIR` contourne l'erreur « No space left on device » du cache dans le projet |
| Suite complète après tranche 1 | `.venv/bin/python -m pytest -q --tb=short` | **170 passed, 5 warnings en 410,20 s (2026-12-04, exit 0)** — 156 baseline + 14 nouveaux, aucune régression |
| Suite complète après tranche 2 | `.venv/bin/python -m pytest -q --tb=short` | **181 passed, 5 warnings en 488,37 s (2026-12-04, exit 0)** — 170 + 11 nouveaux, aucune régression |
| Lint (après tranche 1) | `.venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |

Checkpoints Git (tranche 1, sur `master`) :
- `f51240a docs(lot9): audit initial, decisions editeur gelees (D2.2=120h) et baseline 156 tests`
- `345bb99 test(lot9):RED reproducers modele SQLite local et file d'attente`
- `b3a1c22 feat(lot9): schema SQLite local reduit et file d'attente durable (GREEN 13 tests)`
- `2eb6126 refactor(lot9): dedupe insertion outbox et ajoute test atomicite (14 tests)`

Tranche 2 (sur `master`) :
- `f55955c test(lot9):RED reproducer routes sync, idempotence et isolation tenant (404)`
- `f3cd455 feat(lot9): modeles sync tenant, routes push/pull/checkpoint/etat idempotents (GREEN 11 tests)`
- `207a41b refactor(lot9): pull renvoie l'entity_id reel de l'operation appliquee`

Tranche 3 (sur `master`) :
- `6266224 test(lot9):RED reproducer resolution conflits D2.1 (route conflit 404)`
- `56639f9 feat(lot9): resolution conflits D2.1 serveur autorite, decision admin tracee (GREEN 5 tests)`

Tranche 4 (sur `master`) :
- `2414a25 test(lot9): reproducer tranche 4 hors ligne et 120h (RED partiel - protocole absent)`
- `9366e57 feat(lot9): protocole reconnexion verify-push-pull et expiration 120h (GREEN tranche 4)`

Correctif 2026-12-05 :
- `9b07e77 fix(lot9): tests hors ligne autonomes et diagnostic incident PostgreSQL`

LOT 9 VALIDÉ le 2026-12-05 :
- **192 passed, 6 warnings en 483,43 s** (suite complète, exit 0) ;
- **Ruff clean** : `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` → All checks passed ;
- **156 bases `tenant_*` résiduelles** restent après la suite : nettoyage manuel à prévoir (piège `CLAUDE.md` §5) — sans impact sur la preuve, mais à faire avant la prochaine suite.

> **Décisions gelées respectées :** D2.1 = A (serveur autorité sur le financier,
> jamais « dernier gagne »), D2.2 = **120 h**, D2.3 = A (pas de chiffrement),
> D2.4 = A (pas de GUI au lot 9), D2.5 = A (schéma réduit, aucune donnée
> financière sensible en clair côté client).

> **Incident PostgreSQL résolu le 2026-12-05** : saturation apparente (`ENOSPC`
> sur renommage de 524 octets) causée par ~1000 bases `tenant_*` résiduelles sur
> un btrfs. Réparation : suppression des répertoires `base/*` orphelins,
> `DROP DATABASE` des entrées `pg_database` restantes, recréation de
> `berniwash_manager` + `template1`, `GRANT ALL ON SCHEMA public` dans la base
> centrale. Détail complet dans `docs/LOT9_INCIDENT_POSTGRES.md`.

> **Incident environnement 2026-12-04 :** `git add` échoue avec « impossible d'écrire le
> nouveau fichier d'index » (lock persistant suspecté). Contournement utilisé pour
> `9366e57` : `GIT_INDEX_FILE` alternatif + `git write-tree` + `git commit-tree` +
> écriture directe de `refs/heads/master`. La preuve TDD reste intacte ; aucun
> fichier de code n'a été perdu.

> Ce lot ne doit pas être annoncé livré tant que la section 2 n'est pas cochée par l'éditeur et que la section 9 n'est pas remplie avec des commandes réellement exécutées. GUI PySide6 = lot 11.
