# CLAUDE.md — Berni-Wash Car Manager

> Fichier de contexte persistant pour toute session de travail sur ce dépôt.
> **À lire en entier avant toute modification.** Il survit aux redémarrages de machine.
> **Avant de commencer tout travail, analyser TOUS les documents présents dans `./docs`** (y compris les README, plans, décisions et cahiers des charges), car ils décrivent le périmètre réel des lots et les décisions gelées. Ne jamais se fier seulement au résumé du présent fichier.

## 1. Identité et état actuel

- **Produit :** Berni-Wash Car Manager — plateforme SaaS de gestion de centres de lavage automobile.
- **Éditeur :** BERNIWEGI TECHNOLOGY. Dépôt : `github.com/Carlos4707/berni-wash-car-manager`.
- **⚠️ Projet EN COURS DE DÉVELOPPEMENT — non prêt pour la production.**
- **Dernier checkpoint validé :** lot 11 finalisé (GUI PySide6, recette, distributions).
  - **247 tests PASS** (lot 11 validé le 2026-12-05 : `247 passed, 6 warnings en 595,13 s`, exit 0, baseline 225 + 22), `ruff check` clean.
  - Lot 11 : `docs/DECISION_LOT11.md` (D4.1=A, D4.2=A, D4.3=A, D4.5 PySide6 6.12.1 figé), audit `docs/LOT11_AUDIT.md`, preuve `docs/PLAN_LOT11_GUI_DISTRIBUTIONS.md`. Correctifs contrat sync, session JWT mémoire, cache i18n, écrans PySide6, packaging Linux/Windows. Recette Windows **à exécuter par le collègue** (`docs/LOT11_RECETTE_WINDOWS.md`) : non performée ici.
  - Branche de travail : `master`.
- **Lot 9 — décisions gelées le 2026-12-04** (`docs/DECISION_LOT9.md`, signé éditeur) :
  D2.1 = A (serveur autorité sur le financier, jamais « dernier gagne ») ;
  **D2.2 = D : 120 h hors ligne** ; D2.3 = A (pas de chiffrement) ;
  D2.4 = A (pas de GUI au lot 9) ; D2.5 = A (schéma réduit, zéro donnée financière sensible en clair côté client).
  Audit : `docs/LOT9_AUDIT.md`. Preuve TDD : `docs/PLAN_LOT9_SQLITE_SYNC.md`.
  Incident PostgreSQL résolu : `docs/LOT9_INCIDENT_POSTGRES.md`.
- **⚠️ Entretien après chaque suite complète :** ~156 bases PostgreSQL `tenant_*`
  résiduelles restent après les tests ; les nettoyer avant la suite suivante
  (`DROP DATABASE ... WITH (FORCE)`), sinon btrfs saturé → `ENOSPC` et crash.
- **Direction produit (décision du 2026-12-05) :** remplacer e-mail/WhatsApp
  clients par une **application mobile client** permettant de payer depuis le
  téléphone. Réceptacle d'intention : `docs/LOT_CLIENT_MOBILE_PAIEMENT.md`.
  ⚠️ Ce n'est **pas encore un lot implémenté** : 7 décisions restent ouvertes,
  un plan TDD et un `DECISION_CLIENT_MOBILE.md` seront à écrire plus tard.
  **Méthode demandée : dialogue socratique** — quand le projet sera ouvert (après
  lots 10/11), poser **une question à la fois** pour faire émerger le besoin,
  sans proposer de solution toute faite ; le propriétaire trouve lui-même les
  réponses avant qu'elles soient gelées. Voir `docs/LOT_CLIENT_MOBILE_PAIEMENT.md` §7.
  **Le lot 10 reste la prochaine étape**, pas l'app mobile.

### Avancement par lots

| Lot | Contenu | État |
|---|---|---|
| 0 | Audit et architecture | Réalisé |
| 1 | Registre, entreprises, provisioning, machines | Implémenté |
| 2 | Employés, authentification, rôles, audit | Implémenté |
| 3 | Clients, véhicules, catalogue, tarifs | Implémenté |
| 4 | Ordres, affectations, états, remise | Implémenté |
| 5 | Facturation, caisse, finances | Implémenté (commissions exclues) |
| 6 | Commissions + rapport minimal | **Implémenté (120 tests)** |
| 7 | Abonnements, extensions, paiements (AvadaPay), partage commissions | **Implémenté (133 tests)** |
| 8 | Internationalisation (devises, 4 langues, mises à jour) | **Implémenté (150 tests)** |
| 9 | SQLite locale et synchronisation | **Implémenté et validé (192 tests PASS, 2026-12-05)** — voir `docs/PLAN_LOT9_SQLITE_SYNC.md` et `docs/LOT9_INCIDENT_POSTGRES.md` |
| 10 | Assistance, supervision, sauvegardes | **Implémenté et validé (225 tests PASS, 2026-12-05)** — voir `docs/DECISION_LOT10.md`, `docs/LOT10_AUDIT.md` et `docs/PLAN_LOT10.md` |
| 11 | Recette finale et distributions Windows/Linux | **Implémenté et validé localement (247 tests PASS, 2026-12-05)** — GUI PySide6, packaging Linux/Windows ; recette Windows à exécuter par le collègue (`docs/LOT11_RECETTE_WINDOWS.md`) |

## 2. Décisions gelées (ne pas re-débattre sans l'éditeur)

- **Commission (CDC V3 §7.4) :** base = **TTC / après remise / prestation effectuée** (ordre `REMIS`).
  Voir `docs/DECISION_COMMISSION.md`.
  - Hiérarchie des taux : service+laveur > individuel > général.
  - Taux, base et montant **figés au moment du calcul** (jamais de relecture d'une règle modifiée).
  - États : `CALCULEE` → `A_APPROUVER` → `APPROUVEE` → `PAYEE`, plus `ANNULEE`/`AJUSTEE` avec motif.
- **Devise par défaut :** BIF, configurable par entreprise (CDC §7.6, lot 8) — sans conversion rétroactive des montants figés.
- **Lot 8 (gelé) :** catalogues `fr/en/sw/rn` **côté serveur uniquement**, servis au client via `/api/i18n/manifeste` (public) et `/api/i18n/catalogue/{langue}/contenu` (JWT) avec hash de contenu ; **le client n'embarque aucun fichier de traduction** et remplit son cache local au lot 9. Repli sur `fr`. 3 langues par employé (interface / notifications / documents). Mises à jour vérifiées (HMAC + SHA-256) avec approbation utilisateur, même pour une faille critique. Voir `docs/DECISION_LOT8.md`.
- **Règle d'or financière :** jamais d'addition de devises différentes sans conversion explicite et datée. Toute opération porte la devise de sa facture/session.
- **Moyens de paiement modélisés :** `ESPECES`, `MOBILE_MONEY`, `CARTE`, `VIREMENT`. Prestataire retenu : **AvadaPay** (lot 7), webhooks HMAC vérifiés, secrets en `.env`. Voir `docs/DECISION_LOT7.md`.
- **Lot 7 (gelé) :** extension expirée avec trop de machines → **avertissement seulement**, jamais de révocation automatique ; partage des commissions **par rôle/tâche** (somme = 100), sans modifier la commission figée du lot 6.
- **Facture validée = immuable.** Corrections uniquement par avoir. Aucun endpoint DELETE.
- **Un lavage réalisé n'est pas une recette encaissée** : facture créée en `BROUILLON`, validation explicite séparée.
- **Multi-tenant :** chaque entreprise a sa propre base PostgreSQL (`tenant_*`). Isolation stricte, contrôlée côté serveur.

## 3. Règles de travail obligatoires (TDD)

1. **Tests AVANT le code.** Workflow : RED (reproducer compilé et exécuté) → commit checkpoint → GREEN → commit checkpoint → refactor → commit.
2. **Coverage visé : 80 %+.** La preuve actuelle est la suite complète + tableau de garanties dans `docs/PLAN_LOT5_FINANCES.md`.
3. **Commits checkpoint** avec messages `test:`, `fix:`, `refactor:`, `docs:`. Ne pas squasher avant d'avoir préservé la preuve RED/GREEN dans un doc.
4. **Vérification avant de déclarer terminé :**
   ```bash
   .venv/bin/python -m pytest -q
   .venv/bin/ruff check server tests scripts alembic
   ```
5. **Écrire un doc de preuve TDD** par lot dans `docs/` (voir `PLAN_LOT5_FINANCES.md` comme modèle).

## 4. Conventions de code

- Python 3.15, FastAPI, SQLAlchemy 2 (typé `Mapped`), Pydantic v2, Alembic, PostgreSQL.
- **Immutabilité** : créer de nouveaux objets, jamais muter en place.
- **Fonctions < 50 lignes**, fichiers < 800 lignes, many small files.
- **Aucun `console.log` / print de debug** dans le code livré.
- **Aucun secret en dur** : tout dans `.env` via variables d'environnement. Ne jamais coller de token/cle dans un chat, un commit ou un fichier versionné.
- Arrondi **ligne par ligne** (`calculer_ligne`) ; le total = somme des lignes.
- Idempotence : chaque opération financière a une `cle_idempotence` unique + `empreinte_request` hachée (SHA-256). `reference_externe` n'est jamais persistée.
- Journalisation : chaque opération financière écrit dans `JournalAudit` avec `correlation_id`.
- Path params typés `UUID` (422 sur identifiant malformé, pas 500).
- Sessions tenant fermées dans un `finally` via générateur FastAPI.

## 5. Pièges connus / ne pas refaire

- Ne **jamais** coder un calcul financier avant validation de sa base par l'éditeur (c'est pour ça que le lot 5 a exclu les commissions).
- Ne pas additionner des montants de devises différentes.
- Ne pas modifier une facture validée — passer par un avoir.
- Un avoir seul ne marque **pas** une facture `REMBOURSEE` ; seul un remboursement effectif le fait.
- Un remboursement total ne doit **pas** effacer un solde créditeur créé par un avoir (corrigé avant lot 6 — test de régression dans `tests/test_corrections_avant_lot6.py`).
- `generer_numero` : la contrainte d'unicité en base est l'arbitre final ; sous concurrence extrême un collision donne encore un 500 (séquence PostgreSQL recommandée).
- Les fixtures de tests nettoient les tables mais **pas** les bases `tenant_*` résiduelles : nettoyage manuel périodique en dev (le 2026-12-04 : ~1000 bases supprimées ; `DROP DATABASE ... WITH (FORCE)` par lot).
- Le nettoyage des tables `tenant_*` doit utiliser `TRUNCATE ... CASCADE` : un `DELETE` ordonné casse sur les FK `factures → ordres` (corrigé dans `tests/lot6_fixtures.py`).
- `Settings.__repr__` masque les secrets : ne jamais restaurer un `repr` Pydantic par défaut (une traceback de test les avait exposés le 2026-12-04).
- AvadaPay n'est pas connecté en production : les tests injectent un secret de test par `monkeypatch` ; la vraie intégration se fera en sandbox après validation de l'éditeur.
- Ne pas exécuter les tests sur une base contenant des données réelles.

## 6. Arborescence utile

```
README.md                      # visible sur GitHub, bandeau "en cours"
CLAUDE.md                      # CE FICHIER
docs/
  BERNI-WASH_MANAGER_CAHIER_DES_CHARGES_V3.md   # référence fonctionnelle
  DECISION_COMMISSION.md         # décision gelée lot 6
  PLAN_LOT5_FINANCES.md          # modèle de preuve TDD
  PLAN_LOT6_COMMISSIONS.md       # plan + preuve TDD lot 6
  DECISION_LOT7.md               # décisions gelées lot 7
  PLAN_LOT7_ABONNEMENTS_PAIEMENTS.md  # plan + preuve TDD lot 7
  DECISION_LOT8.md               # décisions gelées lot 8
  PLAN_LOT8_I18N.md              # plan + preuve TDD lot 8
  LOT9_README_Berni_Wash_Manager.md  # cahier technique lot 9 (référence maximale)
  DECISION_LOT9.md               # décisions gelées lot 9 (D2.2 = 120 h)
  LOT9_AUDIT.md                  # audit initial du dépôt pour le lot 9
  PLAN_LOT9_SQLITE_SYNC.md       # plan + preuve TDD lot 9 (192 passed)
  LOT9_INCIDENT_POSTGRES.md      # incident btrfs/ENOSPC résolu (2026-12-05)
  LOT_CLIENT_MOBILE_PAIEMENT.md  # intention app client mobile + paiement (À VALIDER)
server/
  api/        # saas, employes, clients, catalogue, ordres, facturation, caisse, commissions, paiements, partage, i18n, mises_a_jour, sync, deps
  models/     # registre, tenant_base, finance (5), commission (6), paiement_abonnement (7), partage_commission (7), localisation (8), mise_a_jour (8), synchronisation (9)
  i18n/       # catalogues fr/en/sw/rn + résolution avec repli
  schemas/    # commission.py (6), saas.py, i18n.py (8), mise_a_jour.py (8), sync.py (9)
  services/   # finance, commission, paiement_abonnement, partage_commission, mise_a_jour, i18n, synchronisation (9), provisioning, activation, permissions_lot8
client/
  local/      # schema, base, operations — base SQLite locale (lot 9)
  protocole/  # sync (verify→push→pull), transport (lot 9)
tests/        # test_lot1..9 + lot6_fixtures.py + lot9_fixtures.py + test_corrections_avant_lot6
scripts/      # migrer_tenants.py, empecher_veille.sh
```

## 7. Démarrage rapide

```bash
source .venv/bin/activate
python -m uvicorn server.main:app --reload
# Health : http://127.0.0.1:8000/health  |  Docs : /docs
```

## 8. Warning de statut

**Ce dépôt contient un logiciel incomplet.** Toute réponse ou documentation doit
clairement distinguer ce qui est implémenté et testé de ce qui est seulement prévu.
Ne jamais présenter une fonctionnalité planifiée comme livrée.
