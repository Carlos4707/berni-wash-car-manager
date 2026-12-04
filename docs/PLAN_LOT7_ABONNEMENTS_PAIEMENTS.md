# Lot 7 — Abonnements, extensions et paiements : plan et preuve TDD

> Statut : LOT 7 IMPLÉMENTÉ ET TESTÉ — 133 tests PASS, ruff clean (2026-12-04).
> Décisions : [DECISION_LOT7.md](DECISION_LOT7.md).
> La preuve RED/GREEN ci-dessous correspond à des commandes réellement exécutées.

## Périmètre

voir [DECISION_LOT7.md](DECISION_LOT7.md) §4.

## État existing à réutiliser

- `server/models/registre.py` : `Entreprise`, `CleEntreprise`, `Tenant`, `Abonnement`,
  `Extension`, `Machine`, `JournalActivation`. Le forfait principal, les extensions
  cumulables, la période de grâce et le calcul de capacité sont déjà modélisés.
- `server/services/activation.py` : `_calculer_capacite_totale`, `activer_machine`,
  `verifier_machine`, journalisation des activations.
- `server/api/saas.py` : endpoints `activate` et `verify`.
- `shared/enums.py` : `StatutAbonnement`, `TypeForfait`, `Produit`,
  `ActionJournalActivation`, `ResultatAction`.

Aucune migration destructive : les nouvelles tables vivent dans la base centrale et
sont créées de façon idempotente (`Base.metadata.create_all`), comme au lot 6.

## Modèles à ajouter (base centrale)

Nouveau fichier `server/models/abonnement_paiement.py` (many small files).

### `PaiementAbonnement`

| Champ | Note |
|---|---|
| `id` (UUID), `numero_paiement` unique | pattern `generer_numero` adapté au registre |
| `entreprise_id` (FK), `achat_type` (`ABONNEMENT` / `EXTENSION`), `achat_id` (UUID) | achat payé |
| `montant`, `devise` | devise ISO, jamais de somme multi-devises |
| `moyen` (`ESPECES`, `MOBILE_MONEY`, `CARTE`, `VIREMENT`) | via AvadaPay pour les moyens automatiques |
| `statut` (`EN_ATTENTE`, `CONFIRME`, `ECHEC`, `REMBOURSE`) | confirmation fiable requise |
| `reference_externe_hash` | hash SHA-256, jamais la référence brute (convention lot 5) |
| `cle_idempotence` unique, `empreinte_request` | pattern lot 5 |
| `date_creation`, `date_confirmation` | traçabilité |

### `EvenementWebhook`

| Champ | Note |
|---|---|
| `id` (UUID), `evenement_id` unique | identifiant AvadaPay, arbitre d'idempotence |
| `type_evenement`, `signature_verifiee` (bool) | HMAC vérifié avant traitement |
| `charge_hash` | hash de la charge brute, jamais le secret |
| `statut_traitement` (`RECU`, `TRAITE`, `ECARTE`, `ERREUR`) | |
| `date_reception`, `date_traitement` | |

### `ReconciliationAbonnement`

| Champ | Note |
|---|---|
| `id`, `entreprise_id`, `periode_debut`, `periode_fin` | |
| `paiements_enregistres`, `paiements_prestataire`, `ecart` | Montants par devise, jamais additionnés entre devises |
| `devise`, `date_calcul`, `details` | |

### `ReglePartageCommission` (base tenant)

| Champ | Note |
|---|---|
| `id`, `role` (rôle métier), `pourcentage` (0-100) | somme = 100 |
| `cle_idempotence`, `date_creation` | |

## Service de paiement

Nouveau fichier `server/services/paiement_abonnement.py`.

- `verifier_signature_hmac(charge: bytes, signature: str, secret: str) -> bool` :
  comparaison temps constant (`hmac.compare_digest`), secret issu de l'environnement.
- `enregistrer_evenement(db, ...)` : idempotent par `evenement_id`.
- `confirmer_paiement(db, ...)` : ne valide le renouvellement que si la signature est
  vérifiée, le montant et la devise correspondent, et l'événement est nouveau.
- `renouveler(db, achat)` : prolonge `date_echeance` de l'achat, journalise,
  sans modifier les échéances des autres achats (CDC §5.3).
- `reconcilier(db, entreprise_id, periode, devise)` : calcule l'écart par devise.

Aucun appel réseau réel dans les tests : les événements sont simulés avec une charge
signée avec le secret de test. Le code de production utilise `settings.avada_secret`
via `.env`, jamais une valeur littérale.

## Service de partage des commissions

Nouveau fichier `server/services/partage_commission.py`.

- `valider_regles(regles)` : somme des pourcentages = 100, sinon erreur 422.
- `calculer_parts(commission, employes, regles)` : parts figées, devise conservée,
  arrondi ligne par ligne, somme des parts = montant de la commission.
- `appliquer_partage` : appelé depuis le calcul lot 6, tracé dans l'historique.

## Routes

- `POST /api/saas/paiements` : déclarer un paiement manuel.
- `POST /api/saas/webhooks/avadapay` : recevoir un événement signé.
- `GET /api/saas/paiements` : liste des paiements d'une entreprise.
- `GET /api/saas/reconciliation` : rapport d'écart par devise.
- `POST /api/regles-partage-commission` / `GET ...` : règles de partage (base tenant).
- `POST /api/saas/renouvellement-auto` : activer/désactiver le renouvellement
  automatique pour un achat, avec consentement explicite.

## Garanties à tester (RED puis GREEN)

| # | Garantie | Fichier de test |
|---|---|---|
| 1 | Un webhook signé avec un mauvais secret est rejeté (401/400) | `test_lot7_webhook.py` |
| 2 | Deux réceptions du même événement ne créent qu'un paiement | `test_lot7_webhook.py` |
| 3 | Un paiement non confirmé ne renouvelle pas l'abonnement | `test_lot7_paiements.py` |
| 4 | Le renouvellement ne modifie pas l'échéance d'une autre extension | `test_lot7_paiements.py` |
| 5 | La réconciliation sépare les devises | `test_lot7_paiements.py` |
| 6 | Une règle de partage dont la somme ≠ 100 est refusée | `test_lot7_partage.py` |
| 7 | Le partage conserve le montant et la devise de la commission | `test_lot7_partage.py` |
| 8 | Sans règle de partage, le comportement lot 6 reste inchangé | `test_lot7_partage.py` |
| 9 | Une extension expirée avec trop de machines renvoie un avertissement, sans révoquer de poste | `test_lot7_capacite.py` |
| 10 | Le renouvellement automatique exige un consentement explicite | `test_lot7_paiements.py` |
| 11 | Aucun secret n'apparaît dans les réponses ou journaux | `test_lot7_securite.py` |
| 12 | JWT et permissions vérifiés sur toutes les routes lot 7 | `test_lot7_securite.py` |

## Tranches de travail

1. **Tranche 0 — doc et baseline** : écrire ce plan + décisions, vérifier 120 tests verts
   et ruff clean, commit `docs(lot7)`.
2. **Tranche 1 — modèles et webhook RED** : tests webhook (1, 2, 11), RED 404,
   commit `test(lot7)`, modèles + service HMAC + route, GREEN, commit `feat(lot7)`.
3. **Tranche 2 — paiements et renouvellement** : tests (3, 4, 5, 10), RED puis GREEN.
4. **Tranche 3 — partage des commissions** : tests (6, 7, 8), RED puis GREEN.
5. **Tranche 4 — capacité et sécurité** : tests (9, 12), RED puis GREEN.
6. **Tranche 5 — vérification finale** : suite complète, ruff, preuve TDD,
   mise à jour `CLAUDE.md` et `README.md`, commit `docs(lot7)`.

## Preuve RED / GREEN

| Étape | Commande | Résultat |
|---|---|---|
| Baseline avant lot 7 | `.venv/bin/python -m pytest -q --tb=short` | **120 passed** (2026-12-04, après nettoyage des 117 bases `tenant_*` résiduelles) |
| Lint baseline | `.venv/bin/ruff check server tests scripts alembic` | **All checks passed** |
| RED webhook | `.venv/bin/python -m pytest tests/test_lot7_webhook.py -q` | **2 failed, 1 passed** — 404 sur `POST /api/saas/webhooks/avadapay` |
| GREEN webhook | même commande après implémentation | **3 passed** — signature HMAC, idempotence, secret jamais exposé |
| RED paiements | `.venv/bin/python -m pytest tests/test_lot7_paiements.py -q` | **4 failed** — 404 sur paiements, renouvellement-auto, réconciliation |
| GREEN paiements | même commande après implémentation | **4 passed** — paiement en attente ne renouvelle pas, échéances indépendantes, devises séparées, consentement exigé |
| RED partage | `.venv/bin/python -m pytest tests/test_lot7_partage.py -q` | **4 failed** — 404 sur `/api/regles-partage-commission` |
| GREEN partage | même commande après implémentation | **4 passed** — somme=100, montant et devise conservés, défaut lot 6 inchangé |
| RED capacité | `.venv/bin/python -m pytest tests/test_lot7_capacite_securite.py -q` | **1 failed, 1 passed** — aucun avertissement de capacité |
| GREEN capacité | même commande après implémentation | **2 passed** — avertissement sans révocation, JWT requis |
| Suite complète finale | `.venv/bin/python -m pytest -q --tb=short` | **133 passed, 5 warnings en 431 s** (2026-12-04) |
| Lint final | `.venv/bin/ruff check server tests scripts alembic` | **All checks passed** |

Checkpoints Git sur `master` (lot 7) :
- `93f637b docs(lot7): freeze decisions and TDD plan for subscriptions and payments`
- `611b360 test(lot7): add webhook RED reproducer and mask secrets in settings repr`
- `4f71b60 feat(lot7): AvadaPay webhook with HMAC verification and idempotency (GREEN)`
- `bb5c5fc test(lot7): payment, renewal and reconciliation RED reproducers`
- `b3f333f feat(lot7): manual payments, independent renewal and reconciliation (GREEN)`
- `2e435a6 test(lot7): commission sharing RED reproducers (role/task rules)`
- `a135aa4 feat(lot7): role/task commission sharing, additive and currency-safe (GREEN)`
- `a573a16 test(lot7): capacity warning and JWT RED reproducers`
- `2a34aab feat(lot7): capacity warning on expired extension without revoking machines (GREEN)`

Note de sécurité : avant le correctif de `Settings.__repr__`, une traceback de test
avait exposé des secrets réels. Le fichier de sortie concerné a été assaini et les
secrets doivent être fait tourner par l'éditeur. Les tests n'utilisent que des secrets
de test injectés par `monkeypatch`.
