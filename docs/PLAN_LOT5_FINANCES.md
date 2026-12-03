# Lot 5 — Facturation, caisse et finances : plan et preuve TDD

## Périmètre

Livré : facturation, paiements, reçus, avoirs, remboursements, caisse,
dépenses, rapports financiers groupés par devise, permissions
Caissier/Comptable, journalisation et idempotence.

**Exclu volontairement** : calcul des commissions des laveurs. Le
CDC V3 §7.4 précise que la base de calcul (HT/TTC, avant/après remise,
prestation effectuée ou paiement encaissé) n'est pas validée et qu'il
ne faut pas coder le calcul financier avant validation. Aucune table,
champ ou calcul de commission n'a été créé.

## Décisions

- `server/models/finance.py` dérive de la même `TenantBase` : les tables
  sont créées par `create_all(checkfirst=True)` dans le provisioning et
  `scripts/migrer_tenants.py`. Aucune migration destructrice.
- Les lignes de facture figent `libelle`, `prix_unitaire`, `taux_taxe` et
  `montant_ligne`. Aucune relecture du tarif courant.
- Un ordre doit être `REMIS` avant facturation : un lavage réalisé n'est
  pas une recette encaissée. La facture est créée en `BROUILLON` ; la
  validation est une action explicite séparée.
- Une facture validée n'est jamais modifiée ni supprimée : les
  corrections passent par un avoir. Aucun endpoint DELETE n'est exposé.
- Chaque opération financière porte une `cle_idempotence` unique. Un
  doublon renvoie l'objet existant (200) ; une même clé avec un corps
  différent renvoie 409. Empreinte stockée dans `empreinte_request`.
- Aucune addition de devises différentes : les paiements doivent avoir
  la devise de la facture, les dépenses celle de la session, et les
  rapports sont groupés par devise.
- Le solde est un montant positif. `solde_credit_client` indique qu'il
  est dû au client (avoir sur facture déjà payée).
- La devise par défaut est BIF (CDC V3 §7.6), configurable.

## Preuve RED / GREEN

| Étape | Commande | Résultat |
|---|---|---|
| Baseline avant lot 5 | `.venv/bin/python -m pytest -q` | 41 passed |
| RED (reproducer) | `.venv/bin/python -m pytest tests/test_lot5_facturation.py::test_creer_facture_brouillon_snapshot_prix -q` | 1 failed — `404 {"detail":"Not Found"}` sur `/api/factures` |
| GREEN facturation | `.venv/bin/python -m pytest tests/test_lot5_facturation.py -q` | 10 passed |
| GREEN paiements | `.venv/bin/python -m pytest tests/test_lot5_paiements.py -q` | 8 passed |
| GREEN caisse | `.venv/bin/python -m pytest tests/test_lot5_caisse.py -q` | 10 passed |
| GREEN sécurité | `.venv/bin/python -m pytest tests/test_lot5_securite.py -q` | 7 passed |
| Suite complète | `.venv/bin/python -m pytest -q` | 76 passed |
| Lint | `.venv/bin/ruff check server tests scripts alembic` | All checks passed |
| Migration idempotente | `.venv/bin/python scripts/migrer_tenants.py` (×2) | 0 tenant(s), aucune erreur |

Checkpoints Git sur `master` :
- `eb97715 test(lot5): reproducer facturation (RED - routes 404)`
- `afc119e feat(lot5): facturation, modeles et regles financieres (GREEN)`
- `feat(lot5): caisse, finances, permissions et tests securite (GREEN)`

## Couverture des garanties

| # | Garantie | Test | Type | Résultat |
|---|---|---|---|---|
| 1 | Facture créée en BROUILLON avec numéro unique | `test_lot5_facturation.py:test_creer_facture_brouillon_snapshot_prix` | intégration | PASS |
| 2 | Prix et libellé figés malgré modification du tarif | `test_prix_fige_apres_modification_tarif` | intégration | PASS |
| 3 | Validation et historique tracé | `test_validation_facture`, `test_historique_facture` | intégration | PASS |
| 4 | Transition invalide refusée | `test_transition_invalide_refusee` | intégration | PASS |
| 5 | Annulation sans motif refusée (422) | `test_annulation_sans_motif_refusee` | intégration | PASS |
| 6 | Facture validée non modifiable | `test_facture_validee_jamais_modifiee` | intégration | PASS |
| 7 | Idempotence création (200 au 2ᵉ appel) | `test_idempotence_creation_facture` | intégration | PASS |
| 8 | Paiement partiel puis complet, solde exact | `test_lot5_paiements.py:test_paiement_partiel_puis_complet` | intégration | PASS |
| 9 | Paiement excedentaire refusé sans effet | `test_paiement_excedentaire_refuse` | intégration | PASS |
| 10 | Idempotence paiement et conflit 409 | `test_idempotence_paiement`, `test_conflit_idempotence_409` | intégration | PASS |
| 11 | Reçu figé | `test_recu_genere` | intégration | PASS |
| 12 | Avoir crée un solde créditeur client | `test_avoir_diminue_solde` | intégration | PASS |
| 13 | Remboursement plafonné au paiement | `test_remboursement_ne_depasse_pas_paiement` | intégration | PASS |
| 14 | Refus de mélange de devises | `test_devise_differente_refusee` | intégration | PASS |
| 15 | Session caisse, fonds initial, une seule ouverte | `test_lot5_caisse.py:test_ouverture_session_fonds_initial`, `test_deux_sessions_ouvertes_refusees` | intégration | PASS |
| 16 | Dépense avec justificatif obligatoire | `test_depense_avec_justificatif`, `test_depense_sans_justificatif_refusee` | intégration | PASS |
| 17 | Comptage, écart et motif | `test_fermeture_avec_ecart`, `test_fermeture_ecart_sans_motif_refusee` | intégration | PASS |
| 18 | Solde théorique après dépense | `test_solde_theorique_apres_depense` | intégration | PASS |
| 19 | Rapport groupé par devise | `test_rapport_groupe_par_devise` | intégration | PASS |
| 20 | Permissions Caissier/Comptable/Laveur | `test_lot5_securite.py:test_caissier_peut_payer_mais_pas_valider`, `test_comptable_peut_valider_mais_pas_ouvrir_caisse`, `test_laveur_sans_acces_financier` | intégration | PASS |
| 21 | Isolation entre deux tenants | `test_isolation_deux_tenants` | intégration | PASS |
| 22 | Journal d'audit avec clé de corrélation | `test_journal_audit_opeation_financiere` | intégration | PASS |
| 23 | Aucune table de commission | `test_aucune_table_commission` | intégration | PASS |
| 24 | JWT requis sur toutes les routes financières | `test_sans_jwt_refuse` (×2) | intégration | PASS |

## Limites connues

- Conversion de devises explicite et datée non implémentée (décision
  ouverte CDC V3 §17.6) : toute opération de devise différente est
  refusée.
- Les rapports financiers avancés (statistiques d'activité,
  rapprochements) et le calcul des commissions restent à développer.
- Aucune collecte de couverture de code n'est configurée dans le
  projet ; la preuve est la suite complète de 76 tests.
