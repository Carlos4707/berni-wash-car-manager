# Lot 8 — Internationalisation et mises à jour : plan et preuve TDD

> Statut : LOT 8 IMPLÉMENTÉ ET TESTÉ — 150 tests PASS, ruff clean (2026-12-04).
> Décisions : [DECISION_LOT8.md](DECISION_LOT8.md).
> La preuve RED/GREEN ci-dessous correspond à des commandes réellement exécutées.

## Périmètre

Voir [DECISION_LOT8.md](DECISION_LOT8.md) §5.

## État existant à réutiliser

- `shared/enums.py` : `Produit`, `StatutAbonnement`, etc.
- `server/models/tenant_base.py` : `Employe`, `JournalAudit`.
- `server/api/deps.py` : `get_current_employe` (JWT, session tenant).
- `server/services/finance.py` : conventions devise/idempotence/journalisation.
- `server/main.py` : enregistrement des routers et `create_all`.

## Fichiers à ajouter

```
server/i18n/
  __init__.py
  fr.json                 # catalogue de référence (langue de repli)
  en.json
  sw.json
  rn.json
  catalogues.py           # chargement, résolution, repli
server/models/localisation.py     # PréférencesLangue, DeviseEntreprise (tenant)
server/models/mise_a_jour.py      # VersionLogiciel, ApprobationMiseAJour (registre)
server/schemas/i18n.py
server/services/i18n.py
server/services/mise_a_jour.py
server/api/i18n.py
server/api/mises_a_jour.py
tests/test_lot8_i18n.py
tests/test_lot8_devises.py
tests/test_lot8_mises_a_jour.py
```

Aucune migration destructive : `create_all` idempotent, comme aux lots 6 et 7.

## Règles de conception

### Traductions

- Chaque catalogue est un objet JSON : `{"meta": {...}, "messages": {"cle": "texte"}}`.
- `traduire(langue, cle, **params)` : cherche dans la langue demandée, repli sur
  `fr`, puis sur la clé. Les paramètres sont substitués avec `str.format`.
- Aucune exception sur une clé manquante ou une langue inconnue.
- Le endpoint `GET /api/i18n/catalogue/{langue}` ne renvoie que les métadonnées
  (`langue`, `revue`) et les clés disponibles, jamais de secret.

### Préférences langue

`PreferenceLangue` (tenant) : `employe_id` unique, `langue_interface`,
`langue_notifications`, `langue_documents` (valeurs `fr|en|sw|rn`).

### Devise entreprise

`DeviseEntreprise` (tenant) : une seule ligne active par entreprise,
`devise` ISO 3 lettres (défaut BIF), `date_modification`.
Aucune opération existante n'est convertie lors d'un changement.

### Mises à jour

`VersionLogiciel` (registre) : `version` unique, `notes`, `prrequis`,
`signature`, `somme_checksum`, `critique`, `date_publication`, `version_minimale`.

`ApprobationMiseAJour` (registre) : `version_id`, `machine_id`, `employe_id`,
`decision` (`ACCEPTEE|REFUSEE|DIFFEREE`), `date_decision`, `cle_idempotence`.

`verifier_version(version, signature_fournie, checksum_fourni)` : HMAC/SHA-256
en temps constant ; échec -> refus, jamais d'installation.

## Garanties à tester (RED puis GREEN)

| # | Garantie | Fichier de test |
|---|---|---|
| 1 | Les 4 catalogues existent et contiennent les clés de référence | `test_lot8_i18n.py` |
| 2 | Une clé manquante en `sw` replie sur `fr`, sans erreur | `test_lot8_i18n.py` |
| 3 | Une langue inconnue replie sur `fr` | `test_lot8_i18n.py` |
| 4 | Les paramètres sont substitués dans le message | `test_lot8_i18n.py` |
| 5 | Préférences par employé : 3 langues distinctes, isolées par tenant | `test_lot8_i18n.py` |
| 6 | Devise par entreprise : défaut BIF, configurable, ISO 3 lettres | `test_lot8_devises.py` |
| 7 | Changer la devise ne réécrit aucune opération existante | `test_lot8_devises.py` |
| 8 | Aucune somme multi-devises dans les rapports après changement | `test_lot8_devises.py` |
| 9 | Signature ou checksum invalide -> installation refusée | `test_lot8_mises_a_jour.py` |
| 10 | Décision ACCEPTEE/REFUSEE/DIFFEREE tracée avec idempotence | `test_lot8_mises_a_jour.py` |
| 11 | Version critique = signal clair, mais aucune installation forcée | `test_lot8_mises_a_jour.py` |
| 12 | Aucun secret ni signature brute exposés dans les réponses | `test_lot8_mises_a_jour.py` |

## Tranches de travail

1. **Tranche 0 — doc et baseline** : décisions + plan, vérifier 133 tests verts,
   ruff clean, commit `docs(lot8)`.
2. **Tranche 1 — catalogues et i18n** : tests 1-5, RED puis GREEN, commit.
3. **Tranche 2 — devises** : tests 6-8, RED puis GREEN, commit.
4. **Tranche 3 — mises à jour** : tests 9-12, RED puis GREEN, commit.
5. **Tranche 4 — vérification finale** : suite complète, ruff, preuve TDD,
   mise à jour CLAUDE.md/README.md, push, commit `docs(lot8)`.

## Preuve RED / GREEN

| Étape | Commande | Résultat |
|---|---|---|
| Baseline avant lot 8 | `.venv/bin/python -m pytest -q --tb=short` | **133 passed** (2026-12-04, après nettoyage des 256 bases `tenant_*` résiduelles) |
| Lint baseline | `.venv/bin/ruff check server tests scripts alembic` | **All checks passed** |
| RED i18n | `.venv/bin/python -m pytest tests/test_lot8_i18n.py -q` | **1 error de collecte** — `ModuleNotFoundError: server.i18n` (module absent) |
| GREEN i18n | même commande après implémentation | **7 passed** — 4 catalogues, repli fr, langues par employé, isolées par tenant |
| RED devises | `.venv/bin/python -m pytest tests/test_lot8_devises.py -q` | **3 failed, 2 passed** — 404 sur `/api/devise-entreprise` |
| GREEN devises | même commande après implémentation | **5 passed** — BIF par défaut, ISO 3 lettres, aucune réécriture rétroactive |
| RED mises à jour | `.venv/bin/python -m pytest tests/test_lot8_mises_a_jour.py -q` | **1 error de collecte** — `ModuleNotFoundError: server.models.mise_a_jour` |
| GREEN mises à jour | même commande après implémentation | **5 passed** — HMAC/checksum, décisions idempotentes, critique non forcé, secrets absents |
| Suite complète finale | `.venv/bin/python -m pytest -q --tb=short` | **150 passed, 5 warnings en 463 s** (2026-12-04) |
| Lint final | `.venv/bin/ruff check server tests scripts alembic` | **All checks passed** |

Checkpoints Git sur `master` (lot 8) :
- `26ddd37 docs(lot8): freeze decisions and TDD plan for i18n and updates`
- `26e38b7 test(lot8): i18n catalogues and preferences RED reproducers`
- `1166b22 feat(lot8): static translation catalogues with fallback and per-employee preferences (GREEN)`
- `9d49fca test(lot8): configurable currency RED reproducers`
- `0f5c5e7 feat(lot8): configurable company currency without retroactive conversion (GREEN)`
- `6946396 test(lot8): update verification and approval RED reproducers`
- `032e322 feat(lot8): verified software updates with user approval (GREEN)`
- `0020063 test(lot8): client-facing catalogue API RED reproducers`
- `ea11c86 feat(lot8): serve translation catalogues via API for thin SaaS client (GREEN)`

### Correctif — catalogues servis via API (décision éditeur du 2026-12-04)

Le client ne doit embarquer aucun fichier de traduction : les JSON restent
côté serveur et sont servis par l'API avec un hash de contenu pour le cache local.

| Étape | Commande | Résultat |
|---|---|---|
| RED correctif | `.venv/bin/python -m pytest tests/test_lot8_catalogues_api.py -q` | **5 failed, 1 passed** — routes manifeste et contenu absentes (404/401) |
| GREEN correctif | même commande après implémentation | **6 passed** — manifeste public, contenu sous JWT, hash concordants, 404 langue inconnue |
