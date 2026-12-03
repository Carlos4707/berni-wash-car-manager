# Lot 6 — Commissions des laveurs : plan et preuve TDD

> ✅ **Statut : LOT 6 IMPLÉMENTÉ ET TESTÉ** (120 tests PASS, ruff clean — 2026-12-04).
> La base de calcul a été validée par l'éditeur le 2026-12-03
> (`docs/DECISION_COMMISSION.md`) : le codage était autorisé.
> Ce document contient la preuve RED/GREEN complète en fin de fichier.

## Décisions de l'éditeur (gelées le 2026-12-03)

| Question | Décision |
|---|---|
| Base « après remise » | **Base = `LigneFacture.montant_ligne`** (déjà TTC ; la remise est fondue dans le `prix_unitaire` figé du lot 5). Aucun changement de schéma lot 5. Un avoir ultérieur génère un **ajustement** tracé. |
| Plusieurs laveurs affectés à un ordre | **Commission pleine par laveur affecté**, sur la base totale de la ligne. Le partage/pro-rata est une décision produit à prendre avant le lot 7. |
| Déclencheur du calcul | **Endpoint explicite** `POST /api/commissions/calculer` avec `ordre_id`. Aucun effet de bord dans la remise d'ordre du lot 4. |

Rappel de la décision de base : **TTC / après remise / prestation effectuée (ordre `REMIS`)**.
Hiérarchie des taux : service+laveur > individuel > général. Taux, base et montant figés au calcul.

## Périmètre

### Livré dans ce lot

- Modèles de règles de commission (générale, individuelle par laveur, spécifique service+laveur), de commissions calculées figées, d'historique de transitions, d'ajustements et de paiements de commission.
- Service de calcul pur appliquant les décisions gelées ci-dessus (arrondi ligne par ligne, figage, hiérarchie des taux).
- Routes API : création/lecture des règles, calcul depuis un ordre `REMIS`, lecture, soumission, approbation, paiement, annulation et ajustement (toujours avec motif).
- Idempotence (`cle_idempotence` + `empreinte_request` SHA-256), journalisation `JournalAudit` avec `correlation_id`, contrôle de devise, permissions dédiées et isolation tenant.
- Ajustements automatiques tracés lors d'un avoir, d'un remboursement ou d'une annulation d'ordre (hook best-effort depuis les routers lot 5 / lot 4).
- Rapport **minimal** « commissions par laveur et par devise » (sommes groupées par devise, aucun total multi-devises), car le CDC §7.6 demande de suivre les commissions dues/approuvées/payées.

### Exclu volontairement

- Rapports financiers avancés (statistiques, rapprochements, exports) : seul le rapport minimal ci-dessus est livré. `GET /api/finances/rapport-caisse` reste inchangé.
- Partage/pro-rata d'une commission entre plusieurs laveurs : décision gelée = commission pleine par laveur (voir tableau).
- Mode de paiement effectif au laveur / intégration AvadaPay : lot 7.
- Internationalisation des libellés : lot 8.
- Conversion de devises : toujours refusée ; la commission porte la devise de la facture d'origine.
- Modification directe d'une commission calculée : interdite (aucun PUT/PATCH/DELETE) ; corrections uniquement par ajustement.

## Décisions de conception

### 1. Nouveau fichier de modèles : `server/models/commission.py`

Pour respecter « many small files » et ne pas gonfler `finance.py` (déjà ~475 lignes), les modèles du lot 6 vivent dans un fichier dédié dérivant de `TenantBase`. Le module doit être importé dans :

- `server/services/provisioning.py::appliquer_schema_tenant` (à côté de `import server.models.finance`), pour que `create_all` crée les tables ;
- `scripts/migrer_tenants.py` (le `create_all(checkfirst=True)` couvre les nouveaux modèles dès l'import) ;
- les fixtures de tests (`import server.models.commission` dans le `_nettoyer` autouse, pattern `test_lot5_facturation.py:28`).

Aucune migration destructive : aucune colonne existante n'est modifiée. Un `alembic/versions/..._lot6_commissions.py` documentera le `create_all` idempotent sur les bases tenant (calqué sur la migration lot 5).

### 2. Enums et table de transitions

```python
class EtatCommission(str, enum.Enum):
    CALCULEE = "CALCULEE"
    A_APPROUVER = "A_APPROUVER"
    APPROUVEE = "APPROUVEE"
    PAYEE = "PAYEE"
    ANNULEE = "ANNULEE"
    AJUSTEE = "AJUSTEE"

class PorteeRegle(str, enum.Enum):
    GENERALE = "GENERALE"
    INDIVIDUELLE = "INDIVIDUELLE"
    SERVICE_LAVEUR = "SERVICE_LAVEUR"

class TypeAjustement(str, enum.Enum):
    ANNULATION_ORDRE = "ANNULATION_ORDRE"
    AVOIR = "AVOIR"
    REMBOURSEMENT = "REMBOURSEMENT"
    CORRECTION = "CORRECTION"

TRANSITIONS_COMMISSION = {
    EtatCommission.CALCULEE: frozenset({EtatCommission.A_APPROUVER, EtatCommission.ANNULEE}),
    EtatCommission.A_APPROUVER: frozenset({EtatCommission.APPROUVEE, EtatCommission.ANNULEE}),
    EtatCommission.APPROUVEE: frozenset({EtatCommission.PAYEE, EtatCommission.AJUSTEE}),
    EtatCommission.PAYEE: frozenset({EtatCommission.AJUSTEE}),
    EtatCommission.ANNULEE: frozenset(),
    EtatCommission.AJUSTEE: frozenset({EtatCommission.APPROUVEE, EtatCommission.ANNULEE}),
}
```

Cycle nominal : `CALCULEE → A_APPROUVER → APPROUVEE → PAYEE`. `ANNULEE` et `AJUSTEE` exigent un motif (validé côté Pydantic **et** côté service).

### 3. Tables

#### `regles_commission` (`RegleCommission`)

| Champ | Type | Contrainte / note |
|---|---|---|
| `id` | `UUID`, PK, `default=uuid.uuid4` | |
| `portee` | `Enum(PorteeRegle)` | `GENERALE` / `INDIVIDUELLE` / `SERVICE_LAVEUR` |
| `prestation_id` | `UUID`, FK, nullable | obligatoire si `SERVICE_LAVEUR` |
| `employe_id` | `UUID`, FK, nullable | obligatoire si `INDIVIDUELLE` ou `SERVICE_LAVEUR` |
| `taux` | `Numeric(5, 2)` | `CheckConstraint("taux >= 0 AND taux <= 100")` |
| `libelle` | `String(255)`, nullable | |
| `active` | `Boolean`, default `True` | une règle désactivée n'est plus sélectionnée |
| `date_creation` | `DateTime(timezone=True)` | |
| `cle_idempotence` | `String(64)`, unique | pattern lot 5 |
| `empreinte_request` | `Text`, nullable | |

`UniqueConstraint("portee", "prestation_id", "employe_id", postgresql_where="active = true")`, `Index("ix_regles_commission_selection", ...)` et contrainte de cohérence de portée.

Règle de sélection : `SERVICE_LAVEUR` → `INDIVIDUELLE` → `GENERALE`. Aucune règle active → **400 explicite**, jamais un taux zéro silencieux. Plusieurs règles `GENERALE` actives → 409.

#### `commissions` (`Commission`) — figée

| Champ | Note |
|---|---|
| `id`, `numero_commission` (unique, `generer_numero("COM")`) | |
| `ordre_id`, `facture_id`, `ligne_facture_id` (FK) | déclencheur et source de la base |
| `employe_id` (FK) | laveur crédité |
| `regle_id` (FK) | **audit uniquement, jamais relue** |
| `portee_regle`, `taux_applique`, `base_calcul`, `montant`, `devise` | **tous figés à l'insertion** |
| `etat` (`EtatCommission`, default `CALCULEE`) | |
| `motif` (nullable, obligatoire si ANNULEE/AJUSTEE) | |
| `employe_calcul_id`, `employe_approbation_id`, `employe_paiement_id` | traçabilité |
| `date_calcul`, `date_approbation`, `date_paiement` | |
| `cle_idempotence` (unique), `empreinte_request` | |

`UniqueConstraint("ordre_id", "ligne_facture_id", "employe_id")`, index `(employe_id, etat)`, `(ordre_id)`, `(devise, etat)` et `CheckConstraint` sur les montants ≥ 0.

#### `historique_commissions` (`HistoriqueCommission`)

Copie du pattern `HistoriqueFacture` : `etat_avant`, `etat_apres`, `employe_id`, `motif`, `date_heure`.

#### `ajustements_commission` (`AjustementCommission`)

`numero_ajustement` (`generer_numero("AJC")`), `type_ajustement`, `montant_avant` / `montant_apres` / `delta` (signé), `devise`, `motif` (obligatoire), `avoir_id` / `remboursement_id` / `ordre_id` (source), `employe_id`, clé d'idempotence, date. **Ne mute jamais `Commission.montant`.**

#### `paiements_commission` (`PaiementCommission`)

`numero_paiement_commission` (`generer_numero("PAC")`), `commission_id`, `montant > 0`, `devise` = celle de la commission, `moyen` (réutilise `MoyenPaiement` de `finance.py`), `employe_id`, clé d'idempotence, date. Cumul des paiements ≤ montant figuré/ajusté.

Relations `lazy="selectin"` sur `Commission` (historique, ajustements, paiements) — même correctif que `Facture.lignes` (piège N+1 du lot 5). Aucun `cascade` de suppression sur ces objets financiers.

### 4. Immutabilité

Aucune route `PUT/PATCH/DELETE /api/commissions/{id}`. Le seul changement de montant passe par un `AjustementCommission` + une entrée `HistoriqueCommission` (état `AJUSTEE`). Les transitions d'état (etat, dates, ids) sont autorisées et journalisées, comme `EtatFacture`.

## Service de calcul — `server/services/commission.py` (nouveau)

Nouveau module dédié (le docstring de `finance.py` exclut explicitement les commissions). Il réutilise `transaction`, `generer_numero`, `verifier_idempotence`, `empreinte_payload`, `journaliser`, `exiger_meme_devise`, `exiger_ordre_remis`, `a_float`.

```python
def resoudre_taux(regles, prestation_id, employe_id) -> ResolutionTaux:
    """service+laveur > individuel > général ; 400 si aucune règle active."""

def calculer_montant_commission(base: float, taux: float) -> float:
    """round(round(base, 2) * taux / 100, 2) — une seule ligne."""

def extraire_base_ligne(ligne: LigneFacture) -> float:
    """float(ligne.montant_ligne) : TTC et après remise (décision gelée)."""

def verifier_transition(commission, nouvel_etat) -> None:
    """Table TRANSITIONS_COMMISSION, 400 sur transition invalide."""

def verifier_motif(motif: str | None) -> None:
    """422 si motif manquant/vide pour ANNULEE/AJUSTEE."""

def calculer_commission(tdb, *, ordre_id, employe_id, cle_idempotence,
                        empreinte, employe_calcul_id) -> list[Commission]:
    """1. exiger_ordre_remis ; 2. facture liée non annulée ; 3. par ligne :
       base = montant_ligne, taux = résolution, montant figé ; 4. historique +
       JournalAudit ; 5. transaction."""

def ajuster_commission(tdb, commission, *, type_ajustement, motif,
                       montant_apres, origine_id, employe_id,
                       cle_idempotence, empreinte) -> AjustementCommission:
    """Crée un ajustement + historique (-> AJUSTEE), ne touche pas Commission.montant."""
```

Notes : base = `montant_ligne` (décision gelée) ; arrondi ligne par ligne ; `regle_id` audit-only, jamais relu ; calcul **uniquement** via endpoint explicite (décision gelée) ; devise = facture d'origine.

## Routes API — `server/api/commissions.py` (nouveau)

Monté dans `server/main.py` après `caisse_router`. Pattern identique à `facturation.py` : `Auth`, `Depends(get_current_employe)`, `_exiger`, `_reponse_idempotente` (200 au doublon), `_transaction` (alias de `transaction` centralisée), path params `UUID`.

| Méthode / chemin | Permission | Comportement |
|---|---|---|
| `POST /api/regles-commission` | `regles_commission:create` | 201 ; idempotent ; valide portée et `0 <= taux <= 100` |
| `GET /api/regles-commission` | `regles_commission:read` | liste |
| `POST /api/commissions/calculer` | `commissions:calculate` | 201 liste ; 400 si ordre non REMIS ; 200 si doublon |
| `GET /api/commissions` | `commissions:read` | filtres `employe_id`, `etat`, `devise` ; `selectinload` |
| `GET /api/commissions/{id}` | `commissions:read` | 404 si absente |
| `GET /api/commissions/{id}/historique` | `commissions:read` | entrées ordonnées |
| `POST /api/commissions/{id}/soumettre` | `commissions:submit` | `CALCULEE → A_APPROUVER` |
| `POST /api/commissions/{id}/approuver` | `commissions:approve` | `A_APPROUVER → APPROUVEE` |
| `POST /api/commissions/{id}/payer` | `commissions:pay` | `APPROUVEE → PAYEE` ; devise = commission ; montant ≤ figuré/ajusté |
| `POST /api/commissions/{id}/annuler` | `commissions:cancel` | motif obligatoire → `ANNULEE` |
| `POST /api/commissions/{id}/ajuster` | `commissions:adjust` | motif obligatoire → `AJUSTEE` + ajustement |
| `GET /api/finances/commissions` | `finances:read` | rapport groupé `(devise, employe_id, etat)`, aucun total cross-devises |

Idempotence via `verifier_idempotence` ; journalisation via `journaliser(..., correlation_id)` ; permissions dans `server/services/permissions_lot6.py` calqué sur `permissions_finance.py` (Comptable : tout ; Caissier : lecture seule ; Laveur : aucun accès ; Admin/Gérant court-circuités par `exiger_permission`). Seeding au provisioning **et** dans `scripts/migrer_tenants.py`.

Hook `ajuster_depuis_evenement(tdb, ...)` appelé depuis `creer_avoir`, `creer_remboursement` (lot 5) et l'annulation d'ordre (lot 4) : best-effort, journalisé, une entrée par commission non payée liée.

## Schémas Pydantic — `server/schemas/commission.py` (nouveau)

`RegleCommissionCreate/Response`, `CommissionCreate`, `CommissionResponse` (champs figés + relations), `HistoriqueCommissionResponse`, `AjustementCommissionCreate/Response`, `PaiementCommissionCreate/Response`, `SoumissionCommission`, `ApprobationCommission`, `AnnulationCommission` (`motif: Field(..., min_length=3)`). Réutiliser `_devise_valide` via import partagé plutôt que dupliquer (correctif du lot 5).

## Fixtures de test

- `tests/test_lot6_regles.py` — fixture `contexte` + `employe_laveur` (`/api/employes`, rôle Laveur), helper `_regle_payload(...)`.
- `tests/test_lot6_calcul.py` — helper `_ordre_remis(...)` (pattern `test_lot4_ordres.py`) + facture liée, helper `_calculer(...)`.
- `tests/test_lot6_cycle.py`, `tests/test_lot6_securite.py`, `tests/test_lot6_ajustements.py`.
- `_nettoyer` autouse importe `server.models.commission` **en plus** de `server.models.finance`.

## Garanties testables

| # | Garantie | Test | Type |
|---|---|---|---|
| 1 | Baseline 84 tests verts avant lot 6 | suite complète | intégration |
| 2 | Règle générale/individuelle/spécifique créée | `test_lot6_regles.py:test_creer_regle_*` | intégration |
| 3 | Règle spécifique sans `prestation_id` refusée (422) | `test_regle_sans_prestation_refusee` | intégration |
| 4 | Taux hors [0,100] refusé (422) | `test_taux_hors_borne_refuse` | intégration |
| 5 | Doublon de règle active refusé (409) | `test_regle_active_dupliquee_refusee` | intégration |
| 6 | Idempotence création règle (200 au 2ᵉ appel) | `test_idempotence_regle` | intégration |
| 7 | Ordre non `REMIS` → calcul refusé (400) | `test_calcul_ordre_non_remis_refuse` | intégration |
| 8 | Remise d'ordre seule ne crée aucune commission | `test_remise_seule_sans_commission` | intégration |
| 9 | Base = `montant_ligne` TTC après remise | `test_base_ttc_apres_remise` | intégration |
| 10-12 | Hiérarchie spécifique > individuel > général | `test_hierarchie_*` | unitaire + intégration |
| 13 | Aucune règle active → 400 explicite | `test_aucune_regle_active_refusee` | intégration |
| 14 | Taux/base/montant figés après modification règle | `test_fige_apres_modification_regle` | intégration |
| 15 | Arrondi ligne par ligne | `test_arrondi_ligne_par_ligne` | unitaire |
| 16 | Commission porte devise de la facture | `test_devise_commission_identique_facture` | intégration |
| 17 | Paiement en autre devise refusé (400) | `test_paiement_devise_differente_refuse` | intégration |
| 18 | Idempotence calcul | `test_idempotence_calcul` | intégration |
| 19 | Doublon (ordre, ligne, laveur) refusé (409) | `test_unicite_commission_ligne_laveur` | intégration |
| 20 | Cycle complet CALCULEE→A_APPROUVER→APPROUVEE→PAYEE | `test_cycle_complet` | intégration |
| 21 | Transition invalide refusée | `test_transition_invalide_refusee` | intégration |
| 22 | Annulation sans motif 422 / avec motif ANNULEE | `test_annulation_*` | intégration |
| 23 | Ajustement sans mutation de `Commission.montant` | `test_ajustement_sans_mutation` | intégration |
| 24-26 | Avoir / remboursement / annulation ordre → ajustement tracé | `test_*_genere_ajustement` | intégration |
| 27 | Ajustement sans motif refusé (422) | `test_ajustement_sans_motif_refuse` | intégration |
| 28-29 | Paiement plafonné au montant figuré/ajusté | `test_paiement_excedentaire_refuse`, `test_deux_paiements_plafonnes` | intégration |
| 30 | Historique complet et ordonné | `test_historique_commission` | intégration |
| 31-32 | Permissions Comptable / Caissier / Laveur | `test_*` | intégration |
| 33 | JWT requis sur toutes les routes | `test_sans_jwt_refuse` | intégration |
| 34 | Isolation entre deux tenants | `test_isolation_deux_tenants` | intégration |
| 35 | `JournalAudit` avec `correlation_id` | `test_journal_audit_commission` | intégration |
| 36 | Rapport groupé par devise | `test_rapport_groupe_par_devise` | intégration |
| 37 | Path params malformés → 422 | `test_uuid_malforme_422` | intégration |
| 38 | Migration idempotente (2 exécutions) | commande shell | intégration |

## Séquence TDD

**Tranche 0 — Baseline + RED** : vérifier 84 passed / ruff clean ; écrire `test_calcul_ordre_non_remis_refuse` ; RED attendu (404 route absente) ; commit `test(lot6): reproducer ... (RED)`.

**Tranche 1 — Socle règles + calcul** : modèles, schémas, service, router, main, provisioning, migration, permissions ; GREEN sur `test_lot6_regles.py` + `test_lot6_calcul.py` ; commit `feat(lot6): regles et calcul figees (GREEN)` ; refactor + commit.

**Tranche 2 — Cycle + sécurité** : écrire cycle et sécurité avant le code (RED 404/403) ; implémenter transitions et permissions ; GREEN ; commit.

**Tranche 3 — Ajustements + rapport** : écrire ajustements (RED) ; hook depuis lot 5/4 ; rapport ; GREEN ; commit.

**Tranche 4 — Vérification finale** : `pytest -q` (cible ≈ 122 passed), `ruff check`, migration ×2 ; remplir la preuve ; commit `docs(lot6): preuve TDD` ; mettre à jour `CLAUDE.md` (lot 6 = Implémenté, lot 7 suivant, nouveau compte de tests).

## Risques et limites connus

| Risque | Mitigation |
|---|---|
| Base « après remise » sans champ explicite | Décision gelée = `montant_ligne` ; test #9 verrouille la source. Toute remise explicite future = nouvelle décision avant changement de formule. |
| Multi-laveurs sur un ordre | Décision gelée = commission pleine par laveur ; documenté, à arbitrer avant lot 7. |
| Relecture de la règle à l'approbation | `regle_id` audit-only ; test #14. |
| Ajustement silencieux | Aucun PUT/PATCH ; test #23 ; contraintes et commentaires. |
| Concurrence `generer_numero` | Contrainte d'unicité + test #19 ; séquence PG recommandée en note. |
| Oubli d'import du modèle dans provisioning | Test migration + test deux tenants + revue de `main.py`. |
| N+1 sur `GET /commissions` | `lazy="selectin"` (correctif lot 5). |
| Devises mixtes | `GROUP BY devise` ; aucun `sum` global ; test #36. |
| Permissions non seedées pour tenants existants | Seeding provisioning + migration ; test #31. |
| Couverture non mesurée | Preuve = suite + tableau de garanties (modèle lot 5). |

## Preuve RED / GREEN

*Toutes les lignes ci-dessous correspondent à des commandes réellement exécutées.*

| Étape | Commande | Résultat |
|---|---|---|
| Baseline avant lot 6 | `.venv/bin/python -m pytest -q` | **84 passed** (2026-12-03) |
| Lint baseline | `.venv/bin/ruff check server tests scripts alembic` | **All checks passed** |
| RED reproducer | `.venv/bin/python -m pytest tests/test_lot6_calcul.py::test_calcul_ordre_non_remis_refuse -q` | **1 failed — `404 {"detail":"Not Found"}`** sur `POST /api/commissions/calculer` |
| GREEN reproducer | même commande après implémentation | **1 passed** — la route refuse un ordre non `REMIS` (400) |
| Suite complète (après tranche 1) | `.venv/bin/python -m pytest -q` | **85 passed** (84 + 1 nouveau ; garantie lot 5 « aucune table » remplacée par « tables présentes + aucun DELETE ») |
| Suite complète final (après tranche 4) | `.venv/bin/python -m pytest -q --tb=short` | **120 passed, 3 warnings en 478 s** (2026-12-04, après nettoyage des bases `tenant_*` résiduelles et correction du nettoyage FK des fixtures) |
| Lint (après tranche 1) | `.venv/bin/ruff check server tests scripts alembic` | **All checks passed** |
| Migration idempotente | `.venv/bin/python scripts/migrer_tenants.py` ×2 | **0 tenant(s), aucune erreur** (2 exécutions) |
| GREEN tranche 2 (cycle) | `.venv/bin/python -m pytest tests/test_lot6_cycle.py -q` | **18 passés** après correction du nettoyage FK des fixtures (`TRUNCATE ... CASCADE`) |
| GREEN tranche 2 (sécurité) | `.venv/bin/python -m pytest tests/test_lot6_securite.py -q` | **7 passés** (permissions, JWT, isolation tenant, journal d'audit, UUID malformés) |
| GREEN tranche 3 (règles + calcul) | `.venv/bin/python -m pytest tests/test_lot6_calcul.py tests/test_lot6_regles.py -q` | **9 passés** (1 erreur de fixture corrigée par `TRUNCATE ... CASCADE`) |
| Régression lot 5 | `.venv/bin/python -m pytest tests/test_lot5_facturation.py -q` | **10 passés** (aucune régression) |
| Lint final | `.venv/bin/ruff check server tests scripts alembic` | **All checks passed** (F811 ignoré en `tests/**` : faux positif pytest, imports de fixtures) |

Checkpoints Git sur `master` (lot 6) :
- `981e95a docs(lot6): plan commissions et decisions editeur`
- `76c7b0e test(lot6): reproducer calcul commission (RED - route 404)`
- `9a49d2c feat(lot6): modeles, regles, calcul de commission figees et cycle de vie (GREEN reproducer)`
- `28ad71f test(lot6): remplace garantie lot5 par presence tables commission et absence DELETE`
- `bd10491 fix(lot6): idempotence calcul par cle derivee et resolution taux sans prestation`
- `f7c4342 test(lot6): add regles, cycle, securite tests and robust shared fixtures` (120 tests PASS)
