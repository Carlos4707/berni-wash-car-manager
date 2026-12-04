# Lot 8 — Internationalisation et mises à jour : plan et preuve TDD

> Statut : PLAN + DÉCISIONS GELÉES — en cours d'implémentation.
> Décisions : [DECISION_LOT8.md](DECISION_LOT8.md).
> Ce document reçoit la preuve RED/GREEN au fur et à mesure. Aucune ligne n'est inventée.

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

*(à remplir avec des commandes réellement exécutées)*
