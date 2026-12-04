# Lot 8 — Internationalisation : plan et preuve TDD

> ⚠️ **Statut : PLAN — LOT 8 NON IMPLÉMENTÉ.** Ce document décrit le travail à faire.
> État réel au 2026-12-04 : lots 1-7 implémentés, **133 tests PASS**, `ruff check` clean.
> Références : CDC V3 §6, §7.6, §11, §17, §18 ; `README.md` ; décisions gelées `CLAUDE.md` §2.
> Modèles suivis : `docs/PLAN_LOT7_ABONNEMENTS_PAIEMENTS.md`, `docs/PLAN_LOT6_COMMISSIONS.md`, `docs/DECISION_LOT7.md`.

## 0. Point de départ vérifié (faits du codebase, 2026-12-04)

1. **Aucune notion de langue n'existe dans le backend** : 0 occurrence de `langue`, `language`, `locale`, `i18n` ou `translation` dans `server/`. Le lot 8 part de zéro.
2. **`ParametresEntreprise` existe déjà** (`server/models/tenant_base.py:39-61`) : table clé/valeur dans chaque base tenant (`cle: String(128) UNIQUE`, `valeur: Text`, `description`, `date_modification`). Point d'accroche retenu : **aucune nouvelle table de préférences, aucun `ALTER TABLE`**.
3. **`Employe` n'a pas de champ langue** (`tenant_base.py:122-152`). La préférence individuelle sera stockée comme clé `i18n.langue_employe:<uuid>`.
4. **La devise est codée en dur `default="BIF"`** dans 7 colonnes de `server/models/finance.py` (lignes 144, 199, 248, 310, 342, 387, 420) et dans les schémas existants. **Ces defaults ne seront PAS modifiés** : fallback historique, leur modification casserait les 133 tests.
5. **Règle d'or intacte** : `exiger_meme_devise` (`server/services/finance.py:136-145`) refuse toute devise différente. Aucun garde-fou ne sera assoupli.
6. **Fixtures** : réutiliser `tests/lot6_fixtures.py` (TRUNCATE CASCADE), pas de fixture maison.
7. **Codes langue** : `fr`, `en`, `sw` (Kiswahili), `rn` (Ikirundi).
8. **Client desktop PySide6 inexistant** (lot 9+) : le lot 8 fournit uniquement les fondations serveur.

## 1. Périmètre

### Livré

- Service de résolution de la devise par défaut de l'entreprise (fallback `BIF` immuable).
- Service i18n : résolution de langue (**employé > entreprise > défaut `fr`**), catalogue de traductions versionné, formatage localisé des montants et dates.
- Quatre langues, catalogue JSON versionné par langue (`server/locales/{fr,en,sw,rn}.json`), source de vérité validée au chargement, exposé via API.
- Routes : préférences, langues, devises, traductions, formatage, rechargement du catalogue — et, **si validé par l'éditeur**, registre de taux de change daté (lecture seule, aucune conversion appliquée).
- Journalisation `JournalAudit`, permissions dédiées, isolation tenant, preuve TDD.

### Exclu explicitement

| Exclusion | Raison |
|---|---|
| Client desktop / UI traduite | Lot 9+. Fondations serveur uniquement. |
| Conversion automatique / temps réel | CDC §17.6 décision ouverte + règle d'or §7.6. |
| Application d'un taux à une opération financière | Même avec registre, aucune route lot 5/6/7 ne l'utilise au lot 8. |
| Modification des defaults `BIF` | Compatibilité + 133 tests. |
| Colonne `langue` sur `Employe` / `ALTER TABLE` | `parametres_entreprise` suffit. |
| Traductions légales certifiées | Relecture à la charge de l'éditeur (CDC §11). |
| Langue des notifications / documents, formats par établissement | Lots 10/11. |
| Mises à jour logicielles, règles fiscales, SQLite/hors-ligne | Lots 9-11. |

## 2. Décisions de conception

### 2.1 Décision à valider par l'éditeur AVANT codage : conversion de devises

**Recommandation : ne PAS implémenter la conversion au lot 8, mais créer le registre de taux daté `taux_change` pour rendre la conversion explicite possible plus tard.**

- CDC §17.6 classe la conversion comme **décision ouverte** — ne pas inventer.
- La règle d'or exige une conversion **explicite et datée** : un registre daté en est le prérequis minimal, sans l'autoriser maintenant.
- Même principe que le lot 5 pour les commissions : ne pas coder de calcul financier avant validation de sa base.

**Conséquence** : la tranche 5 ne sera codée **qu'après** validation de `docs/DECISION_LOT8.md`. Si refusée, le lot 8 reste limité aux tranches 0-4. Si l'éditeur autorise la conversion, il faudra un lot séparé avec décision explicite du sens, de la date de référence et de l'arrondi.

### 2.2 Stockage des préférences — clés `i18n.` dans `parametres_entreprise`

| Clé | Valeur |
|---|---|
| `i18n.devise_par_defaut` | ISO 4217, 3 lettres (`BIF`, `USD`, `EUR`, `CDF`, `KES`, …) |
| `i18n.langue_par_defaut` | `fr` \| `en` \| `sw` \| `rn` |
| `i18n.langue_employe:<uuid>` | `fr` \| `en` \| `sw` \| `rn` |
| `i18n.format_region` | `BI` \| `CD` \| `KE` \| `US` |
| `i18n.catalogue_version` | ex. `1` (invalidation cache client) |
| `i18n.traduction:<langue>:<clé>` | surcharge tenant |

Upsert journalisé (`valeur_avant`/`valeur_apres`, `motif` obligatoire, `correlation_id`). Aucune suppression de clé. Validation de l'UUID employé + existence côté service (pas de FK).

### 2.3 Modules

| Fichier | Rôle |
|---|---|
| `shared/enums.py` (additif) | `Langue` (`fr`,`en`,`sw`,`rn`), `FormatRegion`, `TypeParametreI18n` |
| `server/services/i18n.py` | résolution, paramètres, catalogue, formatage |
| `server/schemas/i18n.py` | Pydantic v2 |
| `server/api/i18n.py` | router `/api/i18n` |
| `server/models/taux_change.py` | **conditionnel** (décision éditeur) |
| `server/locales/{fr,en,sw,rn}.json` | catalogues source de vérité |
| `docs/DECISION_LOT8.md` | décisions à valider |

### 2.4 Catalogue

JSON par langue, clés `domaine.cle`. Même jeu de clés dans les 4 langues, vérifié au chargement ; une clé manquante lève une erreur (pas de fallback silencieux). Surcharge tenant appliquée après. Cache mémoire immuable, rechargement admin `POST /api/i18n/traductions/recharger` (journalisé, 503 si JSON invalide sans remplacer le cache). Ajout d'une 5ᵉ langue = déposer un JSON + ajouter le membre à `Langue`, aucune route modifiée. Traductions `legal`/`finance` marquées avec `revision` et signalées `non_relues`.

### 2.5 Résolution de la langue

`resoudre_langue(tdb, employe)` : paramètre employé → paramètre entreprise → `Langue.FR`. Valeur invalide ignorée avec `JournalAudit("LANGUE_INVALIDE")` puis descente d'un niveau, jamais de 500. Normalisation `.strip().lower()`.

### 2.6 Devise configurable — additive

`resoudre_devise_par_defaut(tdb)` : lit `i18n.devise_par_defaut`, valide ISO 3 lettres, sinon `BIF`. Branché via dépendance FastAPI sur les routes de création (ordre, facture, session caisse, tarif) : `payload.devise = devise or devise_par_defaut` avant validation métier. **Aucun default SQLAlchemy/Pydantic modifié.** Comportement additif : les tests existants envoient `devise="BIF"` et gardent le même résultat.

### 2.7 Formatage localisé

`formater_montant(montant, devise, langue, region)` et `formater_date/dt`, `formater_heure` : fonctions pures. Vérifier `babel` dans `requirements.txt` en tranche 0 ; sinon formateur maison déterministe (`SEPARATEURS` par région, `SYMBOLES_DEVISE` explicite). Le code ISO est toujours renvoyé à côté du texte formaté. Aucune addition multi-devises. UTC conservé par défaut.

### 2.8 Registre de taux daté — conditionnel

Si validé : `taux_change` (TenantBase) avec `devise_source`, `devise_cible`, `taux > 0`, `date_effet`, `date_creation`, `employe_creation_id`, `source` (jamais de secret/URL signée), `cle_idempotence` unique, `empreinte_request`, `actif`. Contrainte d'unicité `(source, cible, date_effet)`, index de lookup, `source <> cible`. Service : `enregistrer_taux` (idempotent, journalisé), `taux_a_la_date` (taux actif le plus récent ≤ date). **`convertir` délibérément absent.**

## 3. Routes API

Toutes JWT + base tenant, path params `UUID`, aucun DELETE.

| Méthode | Route | Permission | Description |
|---|---|---|---|
| GET | `/api/i18n/langues` | `i18n:read` | 4 langues |
| GET | `/api/i18n/devises` | `i18n:read` | devises supportées + défaut courant |
| GET | `/api/i18n/preferences` | `i18n:read` | 5 champs effectifs |
| PUT | `/api/i18n/preferences` | `i18n:configure` | upsert, `motif` + `cle_idempotence`, journalisé |
| GET | `/api/i18n/traductions?langue=sw&domain=finance` | `i18n:read` | catalogue fusionné + surcharges |
| POST | `/api/i18n/traductions/recharger` | `i18n:configure` | journalisé, 503 si invalide |
| POST | `/api/i18n/format/montant` | `i18n:read` | `{texte, devise, langue, region}` |
| POST | `/api/i18n/format/date` | `i18n:read` | `{texte, langue, region}` |
| POST | `/api/i18n/taux-change` | `i18n:configure` | **conditionnel** |
| GET | `/api/i18n/taux-change?source=&cible=&date=` | `i18n:read` | **conditionnel**, 404 si aucun |

`i18n:read` pour tous les rôles ; `i18n:configure` pour Admin/Gérant (seed explicite). Intégration dans `server/main.py`.

## 4. Séquence TDD

- **Tranche 0** — `docs/DECISION_LOT8.md` soumis à l'éditeur, vérif `babel`, baseline (133 passed / ruff clean).
- **Tranche 1** — langue + préférences (garanties 1-12) : RED 404/ImportError → commit `test:` → GREEN → commit `feat:`.
- **Tranche 2** — traductions + formatage (13-29) : RED → GREEN.
- **Tranche 3** — devise configurable (30-35) : RED (`USD` attendu, `BIF` obtenu) → GREEN sans toucher aux defaults → régression suite complète.
- **Tranche 4** — sécurité/isolation (36-40) : RED → GREEN.
- **Tranche 5** — registre de taux (41-43) : **BLOQUÉE jusqu'à validation éditeur**.
- **Tranche 6** — vérification finale (≥ 173 tests sans tranche 5, ≥ 176 avec), preuve remplie, `CLAUDE.md`/`README.md` mis à jour sans annoncer d'UI traduite.

## 5. Garanties testables

| # | Garantie | Test |
|---|---|---|
| 1-7 | 4 langues, 422 code inconnu, défaut `fr`, employé > entreprise, fallback, valeur invalide journalisée, normalisation | `test_lot8_langue.py::test_*` |
| 8-12 | lecture préférences, upsert sans doublon, motif obligatoire, idempotence, audit | `test_lot8_preferences.py::test_*` |
| 13-22 | catalogues cohérents, JSON invalide 503, traductions sw, langue effective, filtre domaine, surcharge tenant + isolation, `revision`/`non_relues`, rechargement journalisé, ajout 5ᵉ langue | `test_lot8_traductions.py::test_*` |
| 23-29 | format montant fr-BI / en-US, ISO toujours présent, aucune addition multi-devises, dates fr-BI / en-US, heure UTC | `test_lot8_formatage.py::test_*` |
| 30-35 | devise `USD` sur ordre/facture, explicite conservée, fallback `BIF`, defaults historiques intacts, conversion auto toujours refusée | `test_lot8_devise.py::test_*` |
| 36-40 | JWT requis, permission `i18n:configure`, aucun secret, UUID malformé 422, isolation tenants | `test_lot8_securite.py::test_*` |
| 41-43 | taux invalide refusé, `taux_a_la_date`, aucune conversion automatique | `test_lot8_taux_change.py::test_*` (si validé) |

## 6. Risques et limites

- Décision conversion non validée → tranche 5 bloquée, aucun calcul financier nouveau.
- Casser les 133 tests → aucun default modifié, garantie 34 + suite complète.
- Bases `tenant_*` résiduelles → aucun `ALTER TABLE`, upsert clé/valeur.
- `ObjectDeletedError` → fixtures `lot6_fixtures.py`.
- Traductions `sw`/`rn` partielles → contrôle d'intégrité, `revision`, surcharge tenant.
- `babel` absent → formateur maison.
- Pas de FK sur la clé employé → validation UUID + existence.
- Secrets dans `source` → validation Pydantic, test 38, `Settings.__repr__` inchangé.

## 7. Critères d'acceptation

- 4 langues via API, résolution employé > entreprise > `fr`, sans 500.
- Catalogues cohérents, surchargeables, ajout de langue sans refonte.
- Devise configurable, `BIF` fallback, defaults inchangés, 133 tests verts.
- Aucune addition multi-devises ni conversion automatique, `exiger_meme_devise` intact.
- Si validé : registre `taux_change` daté idempotent, sans application automatique.
- JWT, permissions, isolation, audit, 422 vérifiés.
- `DECISION_LOT8.md` validé pour tout ce qui touche à la conversion.
- Preuve RED/GREEN remplie, docs mis à jour sans annoncer d'UI traduite.

## 8. Preuve RED / GREEN

> Section vide à remplir pendant l'implémentation. Ne pas inventer de résultats.

| Étape | Commande | Résultat |
|---|---|---|
| Baseline avant lot 8 | `.venv/bin/python -m pytest -q --tb=short` | _à remplir_ |
| Lint baseline | `.venv/bin/ruff check server tests scripts alembic` | _à remplir_ |
| RED tranche 1 | `.venv/bin/python -m pytest tests/test_lot8_langue.py tests/test_lot8_preferences.py -q --tb=short` | _à remplir_ |
| GREEN tranche 1 | idem | _à remplir_ |
| RED tranche 2 | `.venv/bin/python -m pytest tests/test_lot8_traductions.py tests/test_lot8_formatage.py -q --tb=short` | _à remplir_ |
| GREEN tranche 2 | idem | _à remplir_ |
| RED tranche 3 | `.venv/bin/python -m pytest tests/test_lot8_devise.py -q --tb=short` | _à remplir_ |
| GREEN tranche 3 | idem | _à remplir_ |
| Régression après tranche 3 | `.venv/bin/python -m pytest -q --tb=short` | _à remplir_ |
| RED tranche 4 | `.venv/bin/python -m pytest tests/test_lot8_securite.py -q --tb=short` | _à remplir_ |
| GREEN tranche 4 | idem | _à remplir_ |
| RED tranche 5 (si validé) | `.venv/bin/python -m pytest tests/test_lot8_taux_change.py -q --tb=short` | _à remplir / N/A_ |
| GREEN tranche 5 (si validé) | idem | _à remplir / N/A_ |
| Suite finale | `.venv/bin/python -m pytest -q --tb=short` | _à remplir_ |
| Lint final | `.venv/bin/ruff check server tests scripts alembic` | _à remplir_ |

Checkpoints Git (à remplir) : `docs(lot8)` → `test(lot8): ... (RED)` → `feat(lot8): ... (GREEN)` → `refactor(lot8)` → `docs(lot8): final proof`.
