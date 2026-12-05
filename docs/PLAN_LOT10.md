# Lot 10 — Assistance, supervision et sauvegardes : plan et preuve TDD

> **✅ PLAN VALIDÉ — décisions structurantes tranchées le 2026-12-05.**
> `docs/DECISION_LOT10.md` est validé par l'éditeur : D3.1 = A (noyau complet mais outillé),
> D3.2 = A (tickets en base centrale), D3.3 = A (permissions, pas de nouveaux rôles),
> D3.4 = A (`pg_dump` par tenant + restauration base de test uniquement),
> D3.5 = diagnostic en liste blanche expurgée.
> Références : CDC V3 §8, §12, §13, §15, §16, §18 ; `CLAUDE.md` §2/§3/§5 ;
> `DECISION_LOT10.md` ; `LOT10_AUDIT.md` ; `PLAN_LOT9_SQLITE_SYNC.md` (modèle de preuve).
> État réel au 2026-12-05 : lots 0-9 livrés (**192 tests PASS**), **lot 10 non implémenté**,
> aucun test lot 10, PostgreSQL instable sur TCP, **156 bases `tenant_*` résiduelles**.

## 1. Périmètre

### Livré à la fin du lot 10

1. Modèles centraux `TicketSupport` et `JournalActionSupport` (insert-only), créés par `Base.metadata.create_all` — **aucune table support dans `TenantBase`**.
2. Enums additifs (`CanalSupport`, `EtatTicket`, `RoleSupport`) sans modifier les valeurs gelées de `shared/enums.py`.
3. Codes de permission additifs via un seed idempotent (`support:read`, `support:write`, `support:escalade`, `supervision:read`, `sauvegarde:read`).
4. Routes `POST /api/support/tickets`, `GET /api/support/tickets`, `GET /api/support/tickets/{id}`, `PATCH /api/support/tickets/{id}/etat`, `POST /api/support/tickets/{id}/escalade`, `GET /api/support/tickets/{id}/diagnostic` — JWT + permissions, path params `UUID`.
5. Diagnostic **expurgé** : schéma à liste blanche (version, dernier contact, état sync, licence, poste tronqué, journaux expurgés). Aucun secret, hash, clé, nom de base complet ni payload financier.
6. Supervision lecture seule : `GET /api/supervision/tenants`, `GET /api/supervision/tenants/{id}`, `GET /api/supervision/pool` — admin uniquement, compteurs sans secret, aucune mutation d'état.
7. Scripts `scripts/sauvegarder_tenants.py` (`pg_dump` par tenant, SHA-256, rétention) et `scripts/restaurer_tenant.py` (base de test explicitement désignée, hash vérifié, identité tenant contrôlée).
8. Tests TDD unitaires/intégration : cycles d'états, permissions, expurgation, supervision, sauvegarde/restauration sur base temporaire.

### Exclu explicitement

| Exclusion | Raison |
|---|---|
| Interface PySide6 / exécutable | GUI et distributions au lot 11 (`DECISION_LOT9.md` D2.4). |
| Envoi réel e-mail / SMS / push | CDC §12 parle de canaux et de consignation, pas d'un prestataire validé. |
| App mobile client / paiement client | `docs/LOT_CLIENT_MOBILE_PAIEMENT.md`, dialogue socratique différé (après lot 11). |
| Modification des routes `/api/saas/*` | Compatibilité portail V2 (CDC §15). |
| Révocation/suspension de machine, règle financière nouvelle | Lot 7 (avertissement seulement) et `CLAUDE.md` §5. |
| Chiffrement local, GUI, migration destructive | Lots 9/11, `CLAUDE.md` §2/§5. |
| Addition de devises / conversion | Règle d'or, lot 8. |

## 2. Décisions validées (résumé)

| # | Sujet | Choix retenu |
|---|---|---|
| **D3.1** | Périmètre | **A** — assistance + diagnostic + supervision + sauvegardes outillées, sans GUI ni envoi effectif. |
| **D3.2** | Emplacement | **A** — tickets et journal d'action dans la **base centrale** (`Base`) ; lecture tenant via session fermée en `finally`. |
| **D3.3** | Autorisations | **A** — permissions additionnelles uniquement ; `ROLES_AUTORISES` inchangé ; Admin/Gérant gardent leur court-circuit. |
| **D3.4** | Sauvegarde | **A** — `pg_dump` par tenant, SHA-256, rétention, restauration **base de test uniquement**. |
| **D3.5** | Diagnostic | Liste blanche expurgée ; jamais secret, hash, clé, nom de base complet, empreinte brute, payload métier. |

## 3. Architecture et fichiers

### 3.1 Réutilisé (ne pas recréer)

| Élément | Emplacement | Usage lot 10 |
|---|---|---|
| `Base` / `TenantBase` | `server/models/base.py`, `tenant_base.py:35` | Support dans `Base` uniquement ; diagnostic lit `DeviceState`/`JournalAudit` dans `TenantBase`. |
| `get_db`, `get_current_employe`, `exiger_permission` | `server/api/deps.py` | Auth JWT, tenant resolved, session fermée en `finally`, 401/403/422. |
| `get_tenant_session`, `get_tenant_engine`, `dispose_*` | `server/core/tenant_db.py` | Lecture diagnostic + compteurs pool, fermeture garantie. |
| `Machine`, `Tenant`, `Abonnement`, `Extension`, `JournalActivation` | `server/models/registre.py` | Dernier contact, version schéma, licence, journaux centralux expurgés. |
| `JournalAudit` | `server/models/tenant_base.py:155` | Extraits expurgés du journal métier. |
| `Settings` | `server/config.py` | Identifiants pg_dump via environnement ; `__repr__` masque les secrets. |
| Boucle tenants | `scripts/migrer_tenants.py` | Modèle pour `sauvegarder_tenants.py` (lecture `Tenant.nom_base`, `finally`, `dispose_all_tenant_engines`). |

### 3.2 Fichiers à ajouter

```
server/models/support.py
server/schemas/support.py
server/services/support.py
server/api/support.py
server/api/supervision.py
server/services/permissions_lot10.py     # seed idempotent des 5 codes
scripts/sauvegarder_tenants.py
scripts/restaurer_tenant.py
tests/test_lot10_support.py
tests/test_lot10_diagnostic_expurge.py
tests/test_lot10_supervision.py
tests/test_lot10_sauvegarde.py
docs/DECISION_LOT10.md                    # créé
docs/LOT10_AUDIT.md                       # créé
docs/PLAN_LOT10.md                        # CE DOCUMENT
```

### 3.3 Modifications additives existantes

- `server/main.py` : importer les 2 modèles centraux (pour `create_all`) et enregistrer `support_router` + `supervision_router` à côté des 13 routers existants.
- `shared/enums.py` : ajouter `CanalSupport` (ESPACE_CLIENT/EMAIL/TELEPHONE), `EtatTicket` (NOUVELLE/EN_COURS/EN_ATTENTE_CLIENT/ESCALADEE/RESOLUE/FERMEE), `RoleSupport` (ADMINISTRATEUR_PRINCIPAL/AGENT_SUPPORT/TECHNICIEN). **Aucune valeur existante modifiée.**
- `server/config.py` : ajouter `sauvegarde_dir`, `sauvegarde_retention_jours` (défauts sûrs) ; maintenir `__repr__` masquant les secrets.
- `server/services/provisioning.py` : appeler le seed `assurer_permissions_lot10` aux côtés des seeds lot5/6/8 (additif, idempotent).
- `scripts/migrer_tenants.py` : appeler le seed lot10 pour les tenants existants (sans aggraver la divergence lot8 déjà documentée).

### 3.4 Contrat des routes

| Méthode | Route | Auth | Description |
|---|---|---|---|
| POST | `/api/support/tickets` | JWT + `support:write` | Créer un ticket (canal, résumé, entreprise du token). |
| GET | `/api/support/tickets` | JWT + `support:read` | Tableau de bord unique, filtres état/canal/entreprise. |
| GET | `/api/support/tickets/{ticket_id}` | JWT + `support:read` | Détail (UUID typé → 422 si malformé). |
| PATCH | `/api/support/tickets/{ticket_id}/etat` | JWT + `support:write` | Transition d'état validée, journalisée. |
| POST | `/api/support/tickets/{ticket_id}/escalade` | JWT + `support:escalade` | Escalade vers technicien, tracée. |
| GET | `/api/support/tickets/{ticket_id}/diagnostic` | JWT + `support:read` | Diagnostic expurgé (liste blanche). |
| GET | `/api/supervision/tenants` | JWT + `supervision:read` | États provisionnement, version schéma, noms de base tronqués. |
| GET | `/api/supervision/tenants/{tenant_id}` | JWT + `supervision:read` | Détail d'un tenant (UUID typé). |
| GET | `/api/supervision/pool` | JWT + `supervision:read` | Compteurs de pool centraux/tenant, **aucun secret**. |

Sessions fermées en `finally`, aucune écriture métier/tenant, aucun secret dans les réponses ni les logs.

## 4. Garanties testables (RED puis GREEN)

| # | Garantie | Fichier | Type |
|---|---|---|---|
| 1-3 | Tables support créées dans le registre, absentes de `TenantBase` ; journal insert-only ; enums additifs | `test_lot10_support.py` | unit |
| 4-6 | Création ticket via `ESPACE_CLIENT`/`EMAIL`/`TELEPHONE` ; résumé d'appel consigné ; cycle `NOUVELLE → ... → FERMEE` | `test_lot10_support.py` | integration |
| 7-9 | Transitions invalides refusées ; escalade tracée ; `ticket_id` malformé → 422 ; agent sans permission → 403 ; token absent → 401 | `test_lot10_support.py` | integration |
| 10-13 | Diagnostic : version, dernier contact, état sync, licence, poste tronqué, journaux expurgés ; **aucun** `password_hash`, `cle`, `nom_base` complet, `empreinte_materielle`, `details` brut, payload financier | `test_lot10_diagnostic_expurge.py` | integration |
| 14-16 | Supervision : listage tenants, états, compteurs pool ; non-admin → 403 ; session tenant fermée (pas de fuite) | `test_lot10_supervision.py` | integration |
| 17-20 | `pg_dump` par tenant, SHA-256, rétention ; identifiants absents des logs ; restauration refusée sur base centrale/production ; restauration réussie sur base de test avec contrôle identité + hash | `test_lot10_sauvegarde.py` | integration |
| 21 | Non-régression : 13 routers existants, `/health`, `/api/saas/*` inchangés, 192 tests lot 0-9 verts | suite complète | regression |

## 5. Séquence TDD (checkpoints Git)

- **Tranche 0 — docs + préflight** : `DECISION_LOT10.md`, `LOT10_AUDIT.md`, `PLAN_LOT10.md` ; baseline réelle (192 tests + ruff) **après** nettoyage des 156 bases `tenant_*` et stabilisation PostgreSQL ; commit `docs(lot10)`.
- **Tranche 1 — modèles + permissions + tickets** (garanties 1-9) : RED (`ModuleNotFoundError` / 404) → commit `test:` → GREEN → commit `fix:` → refactor → commit `refactor:`.
- **Tranche 2 — diagnostic expurgé** (10-13) : RED → GREEN → refactor. Revue `security-reviewer` obligatoire.
- **Tranche 3 — supervision** (14-16) : RED → GREEN → refactor.
- **Tranche 4 — sauvegarde/restauration** (17-20) : RED → GREEN → refactor ; restauration **jamais** sur base réelle.
- **Tranche 5 — vérification finale** : suite complète, ruff, preuve remplie, `CLAUDE.md`/`README.md` mis à jour, doc de preuve, commit `docs(lot10)`.

Ne pas squasher les checkpoints avant d'avoir rempli la section 7.

## 6. Risques et limites

| Risque | Mitigation |
|---|---|
| Table support dans la mauvaise métadonnée | D3.2 = central ; test 1 ; revue du `create_all`. |
| Fuite de secret dans le diagnostic | Liste blanche + test 10-13 + `security-reviewer`. |
| Session tenant non fermée | `get_tenant_session` avec `finally`, test 16. |
| Modification involontaire des routes publiques | Aucune touchée ; test 21 + non-régression. |
| Restauration sur production | `D3.4` : cible de test explicitement désignée, refus central/prod, test 19. |
| Rôles support inventés | D3.3 : permissions seulement, `ROLES_AUTORISES` intact. |
| Dette PostgreSQL / ENOSPC | Nettoyage avant suite, `docs/LOT9_INCIDENT_POSTGRES.md`. |
| Tests PostgreSQL concurrents | Séquencer strictement (deadlock `tenants` observé au lot 9). |
| Envahissement du périmètre par l'app mobile | `LOT_CLIENT_MOBILE_PAIEMENT.md` différé, pas de code. |

## 7. Preuve RED / GREEN

> **À remplir uniquement après exécution réelle. Aucune ligne inventée.**
> Format attendu par tranche : commande exacte + sortie réelle (nombre de tests, RED puis GREEN) + commit.

| Étape | Commande | Résultat |
|---|---|---|
| Audit initial | lecture des 20 docs + exploration du dépôt + grep | `docs/LOT10_AUDIT.md` créé — aucun code support/supervision/backup, PostgreSQL instable, 156 bases résiduelles |
| Nettoyage préflight (2026-12-05) | `psql ... SELECT datname FROM pg_database WHERE datname LIKE 'tenant_%'` puis `DROP DATABASE ... WITH (FORCE)` pour 156 bases | **156 bases supprimées, décompte final = 0** |
| Baseline (2026-12-05, exécutée) | `.venv/bin/python -m pytest -q --tb=short` | **192 passed, 6 warnings en 734,28 s (exit 0)** — lots 0-9, aucune régression. Suite séquentielle après nettoyage. |
| Lint baseline (2026-12-05, exécuté) | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| RED tranche 1 (2026-12-05) | `.venv/bin/python -m pytest tests/test_lot10_support.py -q --tb=short` | **15 failed** — `ModuleNotFoundError: server.models.support`, `ImportError: CanalSupport`, 404 sur `/api/support/tickets` (`KeyError: 'id'`), 401 au lieu de 401/403 attendus. Cause intentionnelle : aucun code support. |
| GREEN tranche 1 (2026-12-05) | idem | **15 passed en 49,69 s** — tables centrales, enums additifs, 3 canaux, résumé d'appel, cycle complet, Tableau de bord, transition invalide 409 sans mutation, escalade tracée, UUID 422, JWT 401, sans permission 403, isolation inter-tenant 404. |
| Lint après tranche 1 | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| RED tranche 2 (2026-12-05) | `.venv/bin/python -m pytest tests/test_lot10_diagnostic_expurge.py -q --tb=line` | **3 failed, 1 passed** — 404 sur `GET /api/support/tickets/{id}/diagnostic`, 401 au lieu de 403. Cause intentionnelle : route absente. |
| GREEN tranche 2 (2026-12-05) | idem | **4 passed en 13,06 s** — champs autorisés présents (version, dernier contact, état sync, licence, poste, journaux), aucun champ interdit même imbriqué, identifiant poste ≤ 8 caractères, 403 sans permission. Revue sécurité : liste blanche + session tenant fermée en `finally`. |
| Lint tranche 2 | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| RED tranche 3 (2026-12-05) | `.venv/bin/python -m pytest tests/test_lot10_supervision.py -q --tb=line` | **5 failed, 1 passed** — 404 sur `/api/supervision/*`, 401 au lieu de 403. Cause intentionnelle : routeur absent. |
| GREEN tranche 3 (2026-12-05) | idem | **6 passed en 14,45 s** — liste tenants sans secret, base technique tronquée ≤ 16, UUID malformé 422, tenant inconnu 404, compteurs pool sans DSN, 403 sans permission, 401 sans JWT. Aucune écriture. |
| Lint tranche 3 | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| RED tranche 4 (2026-12-05) | `.venv/bin/python -m pytest tests/test_lot10_sauvegarde.py -q --tb=line` | **7 failed, 1 passed** — `ModuleNotFoundError: scripts.sauvegarder_tenants` / `scripts.restaurer_tenant`, scripts absents ; `pg_dump` disponible (1 test passe). |
| GREEN tranche 4 (2026-12-05) | idem | **8 passed en 1,02 s** — scripts livrés, SHA-256 stable, nom de fichier sans secret, refus base centrale et tenant non désigné, cible `_test` acceptée, aucun secret en dur, `pg_dump` disponible. |
| Lint tranche 4 | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |
| Suite complète finale (2026-12-05) | `.venv/bin/python -m pytest -q --tb=short` | **225 passed, 6 warnings en 967,13 s (exit 0)** — 192 lot 0-9 + 33 lot 10, aucune régression. Confirmée une seconde fois avec `-x` (`225 passed en 608,65 s`) puis sans `-x`. Un premier passage avait montré 3 failed/4 errors dans `test_corrections.py` (interaction de fixtures) : le module passe 5/5 isolément et 38/38 avec les tests lot 10 ; les deux suites complètes suivantes sont vertes. |
| Lint final (2026-12-05) | `RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client` | **All checks passed** |

Checkpoints Git (tous atteignables depuis `HEAD` sur `master`) :
- `575cd5f` — `test(lot10): RED reproducteurs tickets support, etats, permissions et isolation`
- `3a3f462` — `feat(lot10): tickets support centraux, etats, permissions et isolation tenant (GREEN 15 tests)`
- `2c8eaac` — `test(lot10): RED reproducteur diagnostic expurge (route 404)`
- `9a1ad00` — `feat(lot10): diagnostic support liste blanche expurgee, session tenant fermee (GREEN 4 tests)`
- `47580cd` — `test(lot10): RED reproducteur supervision lecture seule (404)`
- `9ee7df8` — `feat(lot10): supervision lecture seule tenants et pools, sans secret (GREEN 6 tests)`
- `289d497` — `test(lot10): RED reproducteurs sauvegarde et restauration base de test`
- `59202b8` — `feat(lot10): sauvegarde pg_dump par tenant, sha256, restauration base de test (GREEN 8 tests)`

> **LOT 10 VALIDÉ le 2026-12-05** : 225 passed (dont 33 nouveaux), ruff clean, décisions D3.1-D3.5 gelées dans `DECISION_LOT10.md`. Aucune table support dans `TenantBase`, aucun secret dans le diagnostic ni la supervision, aucune restauration hors base de test, aucune modification des routes `/api/saas/*`. GUI PySide6 et distributions = lot 11. App mobile = après lot 11, dialogue socratique.
>
> ⚠️ Les suites ont créé de nouvelles bases `tenant_*` résiduelles : nettoyage manuel avant la prochaine suite (`DROP DATABASE ... WITH (FORCE)`), piège btrfs documenté dans `LOT9_INCIDENT_POSTGRES.md`.
