# LOT9_AUDIT.md — Audit initial du dépôt (Lot 9)

**Produit :** Berni-Wash Manager — BERNIWEGI TECHNOLOGY
**Date :** 2026-12-04
**Branche :** `master` (commit `bb61afc` : `docs(lot9): plan SQLite/sync et decisions editeur en attente validation` — non poussé)
**Statut :** ⚠️ **AUDIT FACTUEL — AUCUN CODE MODIFIÉ, AUCUNE DÉCISION TRANCHÉE.**
**Méthode :** lecture directe du code source et des 17 documents de `docs/`. Aucun test exécuté lors de l'audit statique ; la baseline est exécutée séparément et consignée dans `PLAN_LOT9_SQLITE_SYNC.md` §9.

> Ce document répond aux exigences du §3 de `LOT9_README_Berni_Wash_Manager.md`.
> Il décrit **ce qui existe réellement**, pas ce qui est prévu. Aucune recommendation
> technique ici ne devient une décision métier sans validation de l'éditeur.

---

## Conclusion liminaire

Le Lot 9 n'existe **que sur papier**. Trois documents le décrivent
(`DECISION_LOT9.md`, `PLAN_LOT9_SQLITE_SYNC.md`, `LOT9_README_Berni_Wash_Manager.md`),
mais **aucun modèle, aucune table, aucune route, aucun service, aucun test de
synchronisation et aucun livrable d'architecture n'existe dans le code**.

Les cinq décisions `D2.1` à `D2.5` de `docs/DECISION_LOT9.md` sont toutes **décochées**
→ **blocage explicite** : aucune ligne de résolution de conflit financier ne peut être
écrite avant validation de `D2.1` (`CLAUDE.md` §5, `DECISION_LOT9.md` l.8-10), au même
titre que les commissions au lot 5 et la conversion de devises au lot 8.

Le seul lien code → lot 9 est le docstring de `hash_catalogue()` dans
`server/i18n/catalogues.py` : le client comparera ce hash au sien pour remplir son
cache local au lot 9. Ce mécanisme serveur est déjà livré au lot 8 ; le consommateur
côté client n'existe pas encore.

---

## 1. Arborescence pertinente du dépôt

| Répertoire | Contenu réel |
|---|---|
| `server/api/` | 12 modules + `deps.py` : `saas.py` (5,3 Ko), `employes.py` (10,1), `catalogue.py` (4,5), `clients.py` (5,0), `ordres.py` (9,3), `facturation.py` (22,0), `caisse.py` (13,3), `commissions.py` (15,5), `paiements.py` (7,4), `partage.py` (3,9), `i18n.py` (5,6), `mises_a_jour.py` (3,3), `deps.py` (4,5). |
| `server/models/` | `base.py`, `registre.py` (16,4 Ko), `tenant_base.py` (17,4), `finance.py` (17,7), `commission.py` (12,4), `paiement_abonnement.py` (5,5), `partage_commission.py` (3,0), `localisation.py` (2,4), `mise_a_jour.py` (2,8). **Aucun `synchronisation.py`.** |
| `server/core/` | `database.py` (42 l.), `tenant_db.py` (73 l.), `security.py` (62 l.). |
| `server/services/` | `finance.py` (10,6 Ko), `commission.py` (12,3), `activation.py` (18,3), `provisioning.py` (11,8), `paiement_abonnement.py`, `partage_commission.py`, `mise_a_jour.py`, `permissions_finance.py`, `permissions_lot6.py`, `permissions_lot8.py`. **Aucun `synchronisation.py`, aucun `permissions_lot9.py`.** |
| `server/i18n/` | `catalogues.py` + `fr.json`, `en.json`, `sw.json`, `rn.json`. **Aucun fichier de traduction côté client.** |
| `server/schemas/` | 9 schémas dont `i18n.py`, `mise_a_jour.py`. **Aucun `sync.py`.** |
| `client/` | **Un seul fichier** : `client/__init__.py` (48 octets, commentaire `# Berni-Wash Manager — Client desktop PySide6`). Aucun sous-package `local/` ni `protocole/`. |
| `shared/` | `enums.py` (100 l.) : enums SaaS/abonnement + `ROLES_AUTORISES`, `QUOTAS_FORFAIT`, `Produit`. **Aucun enum de synchronisation.** |
| `tests/` | 22 fichiers `test_*.py` + `lot6_fixtures.py` (4,2 Ko). **Aucun `test_lot9_*`, aucun `lot9_fixtures.py`.** |
| `alembic/versions/` | 2 fichiers seulement (54 l. et 33 l.), base centrale uniquement. |
| `scripts/` | `migrer_tenants.py` (84 l.), `empecher_veille.sh`. |
| `docs/` | 17 documents, dont les 3 du Lot 9 et `AUDIT_DE_L_EXISTANT.md` (ancien prototype CustomTkinter/SQLite, sans rapport avec le code actuel). |

Fichiers LOT 9 attendus et **absents** : `LOT9_AUDIT.md` (ce document le crée),
`LOT9_ARCHITECTURE.md`, `LOT9_API_CONTRACT.md`, `LOT9_SECURITY.md`,
`LOT9_TEST_REPORT.md`, `LOT9_DECISIONS_OPEN.md`.

## 2. Version Python et dépendances

- `pyproject.toml` (17 l.) : **uniquement** la configuration pytest (`testpaths`,
  `asyncio_mode = auto`) et ruff (`ignore = ["B008"]`, `F811` ignoré dans `tests/**`).
  Aucun `[project]`, aucune dépendance déclarée, aucun `requires-python`.
- `requirements.txt` (15 l.) : `fastapi>=0.115`, `uvicorn[standard]>=0.30`,
  `sqlalchemy>=2.0`, `alembic>=1.13`, `psycopg[binary]>=3.1`, `pydantic[email]>=2.7`,
  `pydantic-settings>=2.2`, `python-dotenv>=1.0`, `argon2-cffi>=23.1`, `pyjwt>=2.8`,
  `httpx>=0.27`, `pytest>=8`, `pytest-asyncio>=0.23`, `ruff>=0.4`, **`pyside6>=6.6`**.
- Versions réellement installées dans `.venv` : **Python 3.15.2**, SQLAlchemy 2.1.9,
  Alembic 1.20.1, argon2-cffi 25.1.0, PyJWT 2.15.1, Pydantic 2.14.4,
  pydantic-settings 2.16.3, pytest 9.2.0, pytest-asyncio 1.5.0, FastAPI 0.165.0,
  httpx 0.29.0, psycopg 3.3.9, ruff 0.17.6, uvicorn 0.55.0.
- **Absents :** `aiosqlite` (non déclaré, non installé). Le module stdlib `sqlite3`
  3.54.1 est disponible et suffisant pour un moteur synchrone. **`PySide6` est
  déclaré mais non installé** : tout travail GUI au lot 9 exigerait une installation
  et un nouveau plan (décision `D2.4`).
- `.gitignore` ignore déjà `*.sqlite3` et `*.db` : les bases locales ne seront pas
  versionnées.

## 3. Architecture actuelle (serveur et API)

`server/main.py` (128 l.) enregistre 12 routers : `saas`, `employes`, `catalogue`,
`clients`, `ordres`, `facturation`, `caisse`, `commissions`, `paiements`, `partage`,
`i18n`, `mises_a_jour`. Endpoint santé `GET /health`.

`lifespan` (l.68-89) : **uniquement** `Base.metadata.create_all(bind=central_engine)`
pour le registre ; à l'arrêt `dispose_all_tenant_engines()` puis
`central_engine.dispose()`. Les imports `noqa: F401` couvrent `localisation`,
`mise_a_jour`, `paiement_abonnement`, `partage_commission`, `registre` ; `finance`,
`commission` et `tenant_base` arrivent via `deps.py`.

`server/core/database.py` : `central_engine` (`pool_pre_ping=True`, `pool_size=10`,
`max_overflow=20`), `CentralSessionLocal`, `get_central_db()` générateur
`try/finally db.close()`.

`server/core/tenant_db.py` : cache `_tenant_engines: dict[str, Engine]` protégé par
`Lock`, `get_tenant_engine(db_name)` (`postgresql+psycopg`, `pool_size=5`,
`max_overflow=10`), `get_tenant_session()` générateur `try/finally`,
`dispose_all_tenant_engines()`.

**Deux métadonnées déclaratives distinctes et incompatibles :**
- `Base` (`server/models/base.py`) → registre central ;
- `TenantBase` (`server/models/tenant_base.py`) → base PostgreSQL de chaque entreprise.

Un modèle `SyncOperation` dans `TenantBase` n'apparaîtra **pas** dans le
`create_all` central de `main.py` ; un modèle dans `Base` finirait dans le registre
et casserait l'isolation. Le plan prévoit les tables sync « dans chaque base tenant »
→ `TenantBase`, mais `device_state` s'appuie sur `Machine` du registre. **Emplacement
à trancher explicitement avant de toucher `main.py`, `provisioning.py` et
`migrer_tenants.py`.**

## 4. Système actuel d'accès aux bases

`server/api/deps.py` :
- `bearer_scheme = HTTPBearer(auto_error=False)` ; `get_db()` → `get_central_db()`.
- `get_current_employe(...)` est un **générateur** rendant `(Employe, Session, Tenant)` :
  le `tenant_id` vient du **JWT (`payload["tenant_id"]`)**, jamais du corps, et est
  validé contre le registre central (`etat_provisionnement == "pret"`). L'employé est
  recherché dans la base tenant avec `actif == True`.
- Fermeture garantie : `finally: tenant_db.close(); tenant_gen.close()` (l.94-96).
  C'est le point de branchement obligatoire des routes `/api/sync/*`.
- `exiger_permission(db, employe, code)` (l.99-131) : court-circuite
  `Administrateur`/`Gérant`, sinon vérifie `Permission` + `RolePermission`, 403 sinon.
- ⚠️ **Le JWT ne contient pas de `machine_id`** (`employes.py` l.263-267 : `sub`,
  `code`, `tenant_id`). Le `machine_id` issu de `/api/saas/activate` devra être
  fourni par le client puis **revérifié côté serveur** contre la table `machines`
  du registre. Aucune dépendance FastAPI ne le fait aujourd'hui.

## 5. Modèles métier existants

Tous utilisent `sqlalchemy.dialects.postgresql.UUID(as_uuid=True)`, `id = uuid4()` et
des horodatages `DateTime(timezone=True)`. **Aucun modèle n'a de champ `version` /
`base_version`** — le contrôle optimiste prévu au lot 9 nécessitera une migration
additive ou un watermark serveur (décision `D2.1`).

| Fichier | Classes | Champs clés pour le lot 9 |
|---|---|---|
| `registre.py` (central) | `Entreprise`, `CleEntreprise`, `Tenant`, `Abonnement`, `Extension`, `Machine`, `JournalActivation` | `Tenant.nom_base`, `version_schema`, `etat_provisionnement` ; `Machine.identifiant_installation`, `statut`, `date_derniere_verification`, `date_revocation` ; empreinte matérielle **hachée SHA-256** dans le journal. `CleEntreprise.__repr__` masque la clé. |
| `tenant_base.py` (tenant) | `ParametresEntreprise`, `InfoTenantVersion`, `Role`, `Permission`, `RolePermission`, `Employe`, `JournalAudit`, `CategorieVehicule`, `Client`, `Vehicule`, `HistoriqueProprietaire`, `Prestation`, `Tarif`, `Ordre`, `LigneOrdre`, `AffectationOrdre`, `HistoriqueOrdre` | `Employe.password_hash` (Argon2id), `actif` ; `Tarif.prix` + `devise` ; `Ordre.etat`, `total`, `devise`, `ticket_depot`, `code_remise`, transitions ; `JournalAudit.correlation_id`, `identifiant_installation`. |
| `finance.py` (tenant) | `Facture`, `LigneFacture`, `HistoriqueFacture`, `Paiement`, `Recu`, `Avoir`, `Remboursement`, `SessionCaisse`, `MouvementCaisse`, `Depense` + enums | `cle_idempotence` **UNIQUE**, `empreinte_request`, `devise`, `solde_credit_client`, `date_validation`. `reference_externe` jamais persistée par les routes. |
| `commission.py` (tenant) | `RegleCommission`, `Commission`, `HistoriqueCommission`, `AjustementCommission`, `PaiementCommission` + enums et `TRANSITIONS_COMMISSION` | `Commission.cle_idempotence` **non unique** (unicité métier portée par `uq_commission_ligne_laveur`) ; taux/base/montant figés ; motif obligatoire sur ANNULEE/AJUSTEE. |
| `paiement_abonnement.py` (central) | `PaiementAbonnement`, `EvenementWebhook`, `ReconciliationAbonnement` | `cle_idempotence` UNIQUE, `empreinte_request`, `devise`, `reference_hash`, `evenement_id` UNIQUE, `charge_hash`, `signature_verifiee`. |
| `partage_commission.py` (tenant) | `PartCommission`, `ReglePartageCommission` | `pourcentage` 0-100, `montant`, `devise`, `cle_idempotence` UNIQUE. |
| `localisation.py` (tenant) | `Langue`, `PreferenceLangue`, `DeviseEntreprise` | 3 langues par employé, devise BIF par défaut. |
| `mise_a_jour.py` (central) | `VersionLogiciel`, `ApprobationMiseAJour` | `version`, `signature`, `somme_checksum`, `critique`, `version_minimale`, décision idempotente. |

## 6. Tables et migrations existantes

- `alembic/env.py` : **base centrale uniquement** (`target_metadata = Base.metadata`,
  URL `settings.central_database_url`). Aucune config Alembic pour les bases tenant
  ni pour SQLite.
- `alembic/versions/46ace11ee075...initial_schema_lots_1_and_2.py` : `upgrade()`
  additive/idempotente (`inspector.get_table_names()` + `create_all(checkfirst=True)`),
  `downgrade()` ne supprime rien.
- `alembic/versions/2026_12_03_0001_lot5_finance.py` (rév. `7f3a91c2d405`) :
  `upgrade()` ne fait que `return` (traçage de version).
- `server/services/provisioning.py::appliquer_schema_tenant(nom_base)` (l.77-108) :
  importe `commission`, `finance`, `tenant_base`, puis `TenantBase.metadata.create_all`.
  Seed `assurer_permissions_finance`, `assurer_permissions_lot6`,
  `assurer_permissions_lot8`. **Point d'insertion critique : ajouter
  `import server.models.synchronisation` avant le `create_all`, sinon les tables
  sync ne seraient créées que pour les nouveaux tenants.**
- `scripts/migrer_tenants.py` : importe `commission`, `finance`, `tenant_base`,
  `create_all(checkfirst=True)`, colonnes additives lot 5 et seeds lot5/lot6.
  **Divergence : n'appelle pas `assurer_permissions_lot8`.** Même insertion à prévoir
  pour les tenants existants.

Aucune migration destructive : c'est une règle gelée du dépôt.

## 7. Mécanisme d'authentification

- **Login** `POST /api/tenant/login` (`employes.py` l.228-286) : résolution du tenant
  par `cle_entreprise`, `Employe` par `code_employe` + `actif`, `verify_password`
  Argon2id, JWT signé. **Tout échec est journalisé**, y compris code inconnu.
  `finally: tenant_db.close()`. Aucun rate limiting visible.
- **Bootstrap admin** `POST /api/tenant/bootstrap/admin` : autorisé uniquement si
  aucun employé n'existe, avec la clé entreprise comme secret d'enrôlement.
- **JWT** : HS256, `jwt_expiration_minutes = 480` (8 h), `sub` = `employe.id`,
  `tenant_id`, `code`. Aucun refresh token, aucune révocation, pas de `machine_id`.
- **Activation** `POST /api/saas/activate` → `activer_machine(...)` (`activation.py`
  l.130-381) : vérifie clé, entreprise, abonnement `ACTIF`/`GRACE`, capacité forfait
  + extensions, quota par produit, provisionnement `PRET`. Idempotent pour la même
  installation + empreinte, hachée avant journalisation.
  ⚠️ `ActivationResponse.nom_base` est `Field(default=None, exclude=True)`
  (`schemas/saas.py` l.59-62) : **le nom de base technique n'est jamais exposé au
  client — à préserver intact**.
- **Vérification** `POST /api/saas/verify` → `verifier_machine(...)` (l.384-515) :
  statut, `jours_restants`, **avertissement si capacité dépassée sans jamais
  révoquer** (décision lot 7 gelée). C'est le point de détection de révocation à
  appeler à chaque reconnexion selon le plan.

## 8. Rôles et permissions

- `ROLES_AUTORISES` (`shared/enums.py` l.75-83) : Administrateur, Gérant, Caissier,
  Comptable, Laveur, Responsable qualité, Superviseur.
- Tables `Role`, `Permission`, `RolePermission` (tenant), `exiger_permission()`
  (`deps.py`).
- Seeds idempotents : `permissions_finance.py` (16 codes lot 5),
  `permissions_lot6.py` (9 codes commissions), `permissions_lot8.py` (langues/devise,
 seedé au provisioning mais **pas** par `migrer_tenants.py`).
- **Aucun `permissions_lot9.py`, aucun code `sync:*`.**

## 9. Routes API existantes et contrats consommés

| Prefix | Routes |
|---|---|
| `/api/saas` | `POST /entreprise`, `/activate`, `/verify`, `/webhooks/avadapay`, `/paiements`, `/renouvellement-auto` ; `GET /reconciliation`. |
| `/api/tenant` | `POST /bootstrap/admin`, `/employes`, `/login`. |
| `/api/catalogue` | `POST|GET /categories`, `/prestations`, `/tarifs`. |
| `/api/clients` | `POST|GET ""`, `/vehicules`, `GET /{client_id}/vehicules`, `PATCH /vehicules/{id}/proprietaire`, `GET /vehicules/{id}/proprietaires`. |
| `/api/ordres` | `POST|GET ""`, `GET /{id}`, `PATCH /{id}/etat`, `POST /{id}/remise`, `POST|GET /{id}/affectations`, `GET /{id}/historique`. |
| `/api` (facturation) | `POST|GET /factures`, `GET /factures/{id}`, `/valider`, `/annuler`, `/historique`, `/solde`, `POST|GET /paiements`, `/recu`, `POST|GET /avoirs`, `/remboursements`. |
| `/api` (caisse) | `POST|GET /caisse/sessions`, `/session-active`, `/depenses`, `/mouvements`, `/fermer`, `GET /finances/rapport-caisse`. |
| `/api` (commissions) | `POST|GET /regles-commission`, `POST /commissions/calculer`, `GET /commissions`, `/{id}`, `/historique`, `/soumettre|approuver|annuler|payer|ajuster`, `GET /finances/commissions`. |
| `/api` (partage) | `POST|GET /regles-partage-commission`, `POST /commissions/{id}/partager`. |
| `/api/i18n` | **`GET /manifeste` (public, sans JWT)** ; `GET /catalogue/{langue}` (JWT, métadonnées) ; **`GET /catalogue/{langue}/contenu` (JWT, hash + messages)** ; `POST|GET /preferences-langue` ; `GET|PUT /devise-entreprise`. |
| `/api/mises-a-jour` | `POST ""`, `GET ""`, `/verifier`, `/decision`. |
| Global | `GET /health`. |

**Aucune route `/api/sync/*` ni `/api/v1/sync/*`.** Path params métier typés `UUID`
→ 422 sur identifiant malformé. Les routes i18n `[{langue}]` sont du texte libre
validé (`404` si langue inconnue).

## 10. Configuration et stockage des secrets

`.env` (non versionné, ignoré) contient `APP_NAME`, `APP_ENV`, `DB_HOST`, `DB_PORT`,
`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `SECRET_KEY`. `Settings` charge aussi
`avadapay_webhook_secret` et `version_signature_secret` (optionnels, absents du
`.env` → HMAC mises à jour et webhook AvadaPay inopérants en l'état ; les tests
injectent un secret de test par `monkeypatch`).

`Settings.__repr__` est explicite et n'expose que 8 champs non sensibles avec
`secrets=<masqués>` : **ne jamais restaurer un `repr` Pydantic par défaut** (piège
documenté, traceback du 2026-12-04). Aucun secret en dur trouvé dans le code source.

## 11. Tests existants et résultats réellement exécutés

22 fichiers, **156 définitions `def test_`** décomptées statiquement — c'est le nombre
annoncé par `PLAN_LOT9_SQLITE_SYNC.md`, tandis que `CLAUDE.md` annonce 150 (à corriger).
Répartition : lot1 15, lot2 1, lot3 11, lot4 9, lot5 39, corrections 9, lot6 36,
lot7 13, lot8 23.

**Fixtures** (`tests/lot6_fixtures.py`) : `client` = `TestClient` **sans lifespan**
(pour éviter le `central_engine.dispose()` de shutdown), `_nettoyer` autouse **après**
le test, `contexte` (entreprise → bootstrap admin → login → client → catégorie →
véhicule → prestation). Le nettoyage tenant utilise bien :
`TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE` construit depuis
`TenantBase.metadata.sorted_tables`, puis `dispose_all_tenant_engines()`.

**Aucun test exécuté lors de cet audit statique.** La baseline réelle est exécutée
séparément et consignée dans `PLAN_LOT9_SQLITE_SYNC.md` §9 avec la commande et la
sortie. Aucune affirmation « tous les tests passent » sans cette preuve.

⚠️ Ne jamais exécuter les tests sur une base contenant des données réelles
(`CLAUDE.md` §5). Les fixtures nettoient les tables mais **pas** les bases `tenant_*`
résiduelles (nettoyage manuel périodique en dev).

## 12. Fonctions existantes réutilisables (signatures exactes)

`server/services/finance.py` :
```python
def transaction(tdb: Session, action: str) -> None
def verifier_idempotence(tdb: Session, modele: Any, cle: str, empreinte: str) -> Any | None
def empreinte_payload(donnees: dict) -> str          # SHA-256, exclut reference_externe
def exiger_meme_devise(devise_facture: str, devise_operation: str) -> None
def journaliser(tdb: Session, *, employe_id, action, objet, valeur_avant=None,
                valeur_apres=None, motif=None, resultat="SUCCES", correlation_id=None) -> None
def generer_numero(tdb: Session, prefixe: str, modele: Any, champ: str) -> str
def calculer_ligne(ligne: dict) -> tuple[float, float, float]
def calculer_totaux(lignes: list[dict]) -> tuple[float, float, float]
def exiger_ordre_remis(tdb: Session, ordre_id: Any) -> Ordre
```
`CHAUX_EXCLUES_EMPREINTE = frozenset({"reference_externe"})`. `verifier_idempotence`
lève **409** si empreinte absente ou différente, renvoie l'objet si identique,
`None` si clé inconnue : contrat « DOUBLON / CONFLIT » directement réutilisable.

`server/core/security.py` : `hash_password`, `verify_password`,
`create_access_token`, `decode_access_token`.

`server/i18n/catalogues.py` : `LANGUES = ("fr","en","sw","rn")`, `meta`, `keys`,
`messages`, `hash_catalogue` (SHA-256 sur messages triés, **prévu pour le cache lot 9**),
`traduire(langue, cle, **params)` avec repli `fr` puis clé.

`server/services/mise_a_jour.py` : `verifier(version, signature_fournie, somme_fournie)`
(HMAC + SHA-256 en `compare_digest`), `enregistrer_approbation`, `exiger_version`.

`server/services/activation.py` : `activer_machine(...)`, `verifier_machine(...)`.

`server/services/provisioning.py` : `appliquer_schema_tenant(nom_base)`,
`creer_base_tenant(nom_base)`, `provisionner_entreprise(db, ...)`.

`server/api/deps.py` : `get_current_employe`, `exiger_permission`, `get_db`.

## 13. Risques de compatibilité identifiés

1. **Deux métadonnées distinctes** : placer `SyncOperation`/`DeviceState` dans la
   mauvaise `Base` casse l'isolation ou rend les tables invisibles au `create_all`.
   Décision d'emplacement à trancher avant tout code.
2. **Imports manquants** : `appliquer_schema_tenant()` et `migrer_tenants.py` devront
   importer le nouveau module ; `main.py` seulement si le modèle est dans `Base`.
3. **Non-portabilité PostgreSQL → SQLite** : `postgresql.UUID`, `Enum(name=...)`,
   `Index(postgresql_where=...)` et `CheckConstraint` ne sont pas portables tels quels.
   Le schéma local doit être indépendant (pas de réutilisation directe des classes ORM).
4. **`Commission.cle_idempotence` non unique** : ne pas durcir sans décision ; unicité
   métier déjà portée par `uq_commission_ligne_laveur`.
5. **Aucun champ `version`** : contrôle optimiste à concevoir (décision `D2.1`).
6. **JWT sans `machine_id`** : accepter un `machine_id` client sans vérification
   permettrait un accès inter-postes → revérification serveur obligatoire.
7. **Alembic central uniquement** : une révision Alembic ne créerait rien dans les
   tenants existants ; `migrer_tenants.py` reste le chemin réel.
8. **Décisions bloquantes non validées** : codifier la résolution de conflits
   financiers violerait `CLAUDE.md` §5 et `DECISION_LOT9.md` l.8-10.
9. **Dépendances** : `aiosqlite` absent, `PySide6` non installé → le lot « moteur »
   peut utiliser `sqlite3` stdlib ; tout GUI exige décision `D2.4` et nouveau plan.
10. **Divergence seed lot 8** : `migrer_tenants.py` n'appelle pas
    `assurer_permissions_lot8` ; à corriger ou à prendre en compte pour les tenants
    existants.

## 14. Fichiers qui seraient ajoutés ou modifiés (proposition, non validée)

Selon `PLAN_LOT9_SQLITE_SYNC.md` §3.2 (périmètre « moteur », sans GUI) :

```
server/models/synchronisation.py      # SyncOperation, SyncCheckpoint, DeviceState
server/schemas/sync.py
server/services/synchronisation.py    # fonctions < 50 lignes
server/api/sync.py                    # router /api/sync
server/main.py                        # MODIFICATION additive (import + router si Base)
shared/enums.py                       # MODIFICATION additive (enums sync)
client/__init__.py                    # exports
client/local/{__init__,schema,base,operations,etat,i18n_cache}.py
client/protocole/{sync,transport}.py
server/services/provisioning.py       # MODIFICATION : import modèle + seed permissions
scripts/migrer_tenants.py            # MODIFICATION : import modèle + seed
tests/lot9_fixtures.py
tests/test_lot9_{modele_local,file_attente,api_sync,conflits,hors_ligne}.py
docs/LOT9_ARCHITECTURE.md, LOT9_API_CONTRACT.md, LOT9_SECURITY.md,
docs/LOT9_TEST_REPORT.md, LOT9_DECISIONS_OPEN.md
```

Aucun de ces fichiers n'est créé par cet audit, hormis le présent `LOT9_AUDIT.md`.

---

## 15. Décisions à valider avant tout changement de code

Reprise exacte de `docs/DECISION_LOT9.md` (toutes cases décochées à ce jour) :

| # | Sujet | Recommandation du plan | État |
|---|---|---|---|
| **D2.1** | Stratégie de résolution de conflits | Serveur autorité sur le financier ; version+horodatage ailleurs ; conflit non résolu → file d'attente tracée. **Jamais « dernier gagne ».** | ⛔ **BLOQUANT** — à valider |
| **D2.2** | Durée max hors ligne | 24 h (ou 72 h / autre). Aucune limite hardcodée avant validation. | ⛔ à valider |
| **D2.3** | Chiffrement SQLite | Pas de chiffrement au lot 9 ; droits filesystem, JWT en mémoire. | ⛔ à valider |
| **D2.4** | Périmètre GUI | Confirmer : pas de PySide6 au lot 9, GUI au lot 11. | ⛔ à valider |
| **D2.5** | Données locales | Schéma réduit, aucune donnée financière sensible en clair côté client. | ⛔ à valider |

**Décision technique complémentaire à trancher :** emplacement de
`SyncOperation`/`SyncCheckpoint`/`DeviceState` (`TenantBase` vs `Base`) et politique
d'identification machine (`machine_id` absent du JWT).

---

## 16. Plan d'intégration minimal proposé (phase A → B)

1. **Phase A (en cours)** — audit et conception : ce document + validation des
   décisions D2.1–D2.5 par l'éditeur. Condition de sortie : **audit approuvé, aucun
   changement destructif, aucun code modifié**.
2. **Phase B** — fondations SQLite (tests RED puis GREEN) : module client `sqlite3`,
   schéma réduit, atomicité métier + outbox dans la même transaction, reprise après
   crash, sauvegarde/restauration démontrée.
3. **Phase C** — modèles serveur + routes sync, idempotence et isolation tenant.
4. **Phase D** — inbox, checkpoints, scénario deux postes.
5. **Phase E** — détection/journalisation des conflits (après D2.1 uniquement).
6. **Phase F** — hors ligne et sécurité (après D2.2/D2.3).
7. **Phase G** — interface/documentation/recette (GUI = lot 11 si D2.4 = A).

Chaque tranche : RED → commit `test:` → GREEN → commit `fix:` → refactor → commit,
preuve TDD dans `PLAN_LOT9_SQLITE_SYNC.md` §9, vérification finale
`.venv/bin/python -m pytest -q` et `.venv/bin/ruff check server tests scripts alembic`.

---

**Fin de l'audit initial.** Aucun élément du Lot 9 n'est déclaré livré : le code
n'existe pas, les décisions ne sont pas validées, aucun test Lot 9 n'a été exécuté.
