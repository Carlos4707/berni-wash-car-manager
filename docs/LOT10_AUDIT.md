# LOT10_AUDIT.md — Audit initial du dépôt (Lot 10)

**Produit :** Berni-Wash Manager — BERNIWEGI TECHNOLOGY
**Date :** 2026-12-05
**Branche :** `master` (tête `97f5333` : `docs: dialogue socratique differe pour la conception app client mobile`)
**Statut :** ⚠️ **AUDIT FACTUEL — AUCUNE LIGNE DE CODE MODIFIÉE, AUCUN TEST EXÉCUTÉ.**
**Méthode :** lecture directe du code source, des 20 documents de `docs/` et recherche grep. Les décisions du lot 10 sont consignées séparément dans `DECISION_LOT10.md` (validées par l'éditeur le 2026-12-05).

> Ce document décrit **ce qui existe réellement**, pas ce qui est prévu. Aucune recommandation ici ne devient une décision métier sans la validation déjà enregistrée dans `DECISION_LOT10.md`.

---

## Conclusion liminaire

Le Lot 10 n'existe **que sur papier et en décisions**. Aucun modèle, aucune table, aucune route, aucun service, aucun script ni aucun test d'assistance, de supervision ou de sauvegarde n'existe dans le code.

Les seules occurrences de « support » dans le code sont trois messages utilisateur (`server/services/activation.py` l.272, l.337, l.473 : « Contactez le support »). Les occurrences de « ticket » concernent le ticket de dépôt du lot 4 (`ticket_depot`, `code_remise`), sans rapport avec l'assistance.

Toutes les briques de lecture nécessaires existent déjà : `JournalAudit` (tenant), `JournalActivation` (registre), `Machine.date_derniere_verification`, `Tenant.version_schema`, `DeviceState` (lot 9), `Abonnement`/`Extension`, pools SQLAlchemy, `get_current_employe`/`exiger_permission`, `Settings.__repr__` masquant les secrets, et la boucle `migrer_tenants.py` réutilisable pour la sauvegarde. Le lot 10 doit **réutiliser**, pas recréer.

---

## 1. État du dépôt au moment de l'audit

- Arbre de travail propre (`git status --short` vide) ; branche `master`.
- Derniers commits : `97f5333` (dialogue socratique différé), `5763c4a` (intention app mobile), `23560f1` (README lot 9), `8629d93` (preuve lot 9).
- Lots 0-9 livrés et vérifiés : **192 tests PASS** (2026-12-05, `192 passed, 6 warnings en 483,43 s`, exit 0), `ruff check` clean (`docs/PLAN_LOT9_SQLITE_SYNC.md` §9).
- Le dépôt reste **en cours de développement, non prêt pour la production** (`CLAUDE.md` §1, §8).

## 2. Arborescence pertinente

| Répertoire | Contenu réel (fichiers `.py`) |
|---|---|
| `server/api/` | 15 fichiers : `saas`, `employes`, `catalogue`, `clients`, `ordres`, `facturation`, `caisse`, `commissions`, `paiements`, `partage`, `i18n`, `mises_a_jour`, `sync`, `deps`, `__init__`. |
| `server/models/` | `base.py` (Base centrale), `registre.py`, `tenant_base.py` (TenantBase), `finance`, `commission`, `paiement_abonnement`, `partage_commission`, `localisation`, `mise_a_jour`, `synchronisation`. |
| `server/schemas/` | 11 fichiers dont `saas.py`, `sync.py`, `mise_a_jour.py`. |
| `server/services/` | 13 fichiers dont `activation.py`, `provisioning.py`, `finance.py`, `synchronisation.py`, `permissions_finance.py`, `permissions_lot6.py`, `permissions_lot8.py`. |
| `server/core/` | `database.py`, `tenant_db.py`, `security.py`. |
| `client/` | `__init__.py`, `local/` (`base`, `schema`, `operations`, `etat`, `i18n_cache` selon lot 9), `protocole/` (`sync`, `transport`). Aucun GUI PySide6. |
| `scripts/` | **2 fichiers seulement** : `migrer_tenants.py` (2 660 o), `empecher_veille.sh` (749 o). |
| `tests/` | 28 fichiers `.py`, dont 7 fichiers `test_lot9_*`, `lot6_fixtures.py`, `lot9_fixtures.py`. Aucun `test_lot10_*`. |
| `alembic/versions/` | 2 migrations (lots 1-2 et lot 5). Aucune migration pour les lots 6-9. |
| `shared/` | `__init__.py`, `enums.py` (3 550 o). |
| `docs/` | 20 documents, dont `DECISION_LOT10.md` créé par cet audit. |

## 3. Deux métadonnées distinctes (contrainte d'emplacement)

- `server/models/base.py` : `class Base(DeclarativeBase)` → registre central. Utilisée par `registre.py`, `localisation.py`, `mise_a_jour.py`, `paiement_abonnement.py` et `server/main.py:81` (`Base.metadata.create_all(bind=central_engine)`).
- `server/models/tenant_base.py:35` : `class TenantBase(DeclarativeBase)` → base PostgreSQL de chaque entreprise.
- **Conséquence lot 10 (D3.2) :** `TicketSupport` et `JournalActionSupport` appartiennent à `Base` (central) ; aucune table support dans `TenantBase`, sinon `create_all` central ne les créerait pas et l'isolation serait ambiguë.

## 4. Journaux existants réutilisables

### `JournalAudit` — `server/models/tenant_base.py:155-176` (tenant)
Table `journal_audit` : `id` (UUID pk), `employe_id` (UUID nullable), `identifiant_installation` (String 128), `date_heure` (DateTime tz), `action`, `objet` (String 128), `valeur_avant`, `valeur_apres`, `motif` (Text), `resultat` (String 32), `correlation_id` (String 64). Docstring : « Journal d'audit anti-fraude (CDC V3 §13) ».

### `JournalActivation` — `server/models/registre.py:376-413` (central)
Table `journal_activations` : `id`, `machine_id` (FK), `entreprise_id` (FK), `action` (Enum `ActionJournalActivation`), `resultat` (Enum `ResultatAction`), `details`, `identifiant_installation`, `empreinte_materielle`, `date` (DateTime tz). Relation `machine`. `__repr__` masque la clé.

⚠️ Aucun de ces journaux n'a d'acteur « agent support » ni de `correlation_id` central pour `JournalActivation` : le lot 10 ajoute son propre journal d'action support (insert-only) plutôt que de modifier ces modèles gelés.

## 5. Modèles machine / tenant / licence — sources du diagnostic

- `Entreprise` (`registre.py:55`) : `id`, `nom_commercial`, `raison_sociale`, `email_proprietaire` (unique), `telephone_proprietaire`, `statut`, `date_creation`, `date_modification`.
- `Tenant` (`registre.py:157`) : `id`, `entreprise_id`, `produit`, `nom_base` (unique), `etat_provisionnement`, `version_schema`, dates. ⚠️ `nom_base` ne doit jamais être exposé en clair au diagnostic (D3.5).
- `Machine` (`registre.py:314`) : `id`, `entreprise_id`, `tenant_id`, `identifiant_installation`, `empreinte_materielle`, `nom_poste`, `statut` (`StatutMachine`), `date_activation`, `date_derniere_verification`, `date_revocation`. ⚠️ `empreinte_materielle` est brute en base : la masquer/tronquer dans le diagnostic ; le portail V2 la hache avant journalisation (`activation.py`).
- `Abonnement` / `Extension` (`registre.py:210` / `:263`) : `statut` (`StatutAbonnement` : ACTIF/GRACE/SUSPENDU/EXPIRE/ANNULE), `date_echeance`, `machines_autorisees` / `machines_supplementaires`, `renouvellement_auto`.
- `DeviceState` (modèle tenant du lot 9) : `derniere_sync`, `derniere_verification`, `date_expiration_autorisation` (D2.2 = 120 h), `statut`, `operations_en_attente`. Le lire via une session tenant fermée en `finally`.

## 6. Services et routes existants

- `server/services/activation.py` : `activer_machine(...)` (l.130), `verifier_machine(...)` (l.384) — met à jour `Machine.date_derniere_verification`. À réutiliser en lecture seule pour « dernier contact » ; ne pas appeler depuis le diagnostic (les routes `/api/saas/*` sont publiques et utilisent la clé entreprise).
- `server/services/provisioning.py` : `creer_base_tenant(nom_base)` (l.53), `appliquer_schema_tenant(nom_base)` (l.77), `provisionner_entreprise(...)` (l.112, idempotent, reprise si `ECHEC`). Point d'extension si une nouvelle table centrale doit être créée : `main.py` uniquement (Base).
- `server/api/saas.py` : `POST /api/saas/entreprise`, `POST /api/saas/activate`, `POST /api/saas/verify` — **routes publiques de licence**, aucun JWT/permission. À préserver intactes (CDC §15, compatibilité portail V2).
- `server/api/deps.py` : `get_db()` (central), `get_current_employe()` (générateur yield `(Employe, Session, Tenant)`, JWT, tenant `pret`, session tenant fermée dans `finally` l.94-96), `exiger_permission(db, employe, code)` (court-circuit Admin/Gérant, 403 sinon).
- `server/main.py` : 13 routers enregistrés, `/health`, `Base.metadata.create_all` au démarrage, `dispose_all_tenant_engines()` à l'arrêt.

## 7. Pools, configuration, secrets

- `server/core/database.py` : `central_engine` `pool_pre_ping=True`, `pool_size=10`, `max_overflow=20` ; `get_central_db()` ferme dans `finally`.
- `server/core/tenant_db.py` : cache `_tenant_engines` protégé par `Lock`, `get_tenant_engine(nom)` `pool_size=5`, `max_overflow=10`, `get_tenant_session(nom)` ferme dans `finally`, `dispose_*` disponibles.
- `server/config.py` : champs `app_name`, `app_env`, `db_*`, `secret_key`, `jwt_*`, `tenant_db_prefix`, `avadapay_webhook_secret`, `version_signature_secret` ; validateur `_secrets_non_vides` ; `__repr__` masque les secrets (l.87-94). **Aucun champ backup/rétention/supervision** à ce jour.
- Aucun secret en dur trouvé dans le code ; `.env` non versionné et ignoré.

## 8. Enums et permissions

- `shared/enums.py` : `StatutEntreprise`, `StatutCle`, `EtatProvisionnement`, `StatutMachine`, `TypeForfait`, `StatutAbonnement`, `ActionJournalActivation`, `ResultatAction`, `ROLES_AUTORISES` (7 rôles métier), `QUOTAS_FORFAIT`, `Produit`, `EtatOperationSync`, `StatutDevice`, `DUREE_HORS_LIGNE_HEURES = 120`.
- **Aucun enum ticket/support/backup.** `ROLES_AUTORISES` ne contient ni agent support ni technicien → D3.3 retient des permissions additionnelles (`support:read`, `support:write`, `support:escalade`, `supervision:read`, `sauvegarde:read`) dans le mécanisme `Permission`/`RolePermission` existant.
- Seeds existants : `permissions_finance.py`, `permissions_lot6.py`, `permissions_lot8.py`. ⚠️ `scripts/migrer_tenants.py` n'appelle pas `assurer_permissions_lot8` (divergence documentée au lot 9) : à ne pas aggraver.

## 9. Recherche grep — ce qui manque

Commande (lecture seule, hors `.venv`/`__pycache__`/`.git`) :
```
grep -rniE 'support|assistance|supervision|sauvegarde|backup|restauration|ticket' --exclude-dir=.venv --exclude-dir=__pycache__ --exclude-dir=.git .
```

Résultat : **aucun fichier ni route** nommé support/assistance/supervision/backup. Uniquement :
- 3 messages « Contactez le support » dans `activation.py` ;
- `ticket_depot` / `code_remise` du lot 4 (sans rapport) ;
- occurrences dans les documents de spécification only (`CDC V3` §8/§12/§13/§15/§18, `LOT9_README` §11.6/§16, `LOT9_INCIDENT_POSTGRES` procédure manuelle).

→ Le lot 10 est une création, pas une extension de code existant.

## 10. Environnement PostgreSQL — état observé et risque

Commandes de lecture (exécutées) :
```bash
pg_isready -h 127.0.0.1 -p 5432
systemctl is-active postgresql
PGPASSWORD=$(grep -i '^db_password' .env | cut -d= -f2-) psql -h 127.0.0.1 -p 5432 \
  -U "$(grep -i '^db_user' .env | cut -d= -f2-)" -d postgres -Atc \
  "select count(*) from pg_database where datname like 'tenant_%';"
```

Observations réelles :
- `systemctl is-active postgresql` → **active** (processus `postgres -D /var/lib/pgsql/data` présent).
- `pg_isready -h 127.0.0.1 -p 5432` → **« pas de réponse »** de façon intermittente : le service est actif mais n'écoute pas durablement sur TCP (socket UNIX fonctionnel).
- Une requête psql a tout de même renvoyé **156 bases `tenant_*` résiduelles**, conformément à l'avertissement `CLAUDE.md` §1 et `LOT9_INCIDENT_POSTGRES.md` (piège btrfs/ENOSPC).

**Aucun test n'a été lancé lors de cet audit.** Avant la première suite complète du lot 10 : nettoyage manuel des bases `tenant_*` (`DROP DATABASE ... WITH (FORCE)`), comme après le lot 9. Ne jamais lancer de tests sur une base contenant des données réelles.

## 11. Risques et contraintes identifiés

1. **Emplacement des modèles** : une table support dans `TenantBase` ne serait pas créée par `main.py` et casserait la lecture « un agent voit plusieurs entreprises » (D3.2 = central).
2. **Routes `/api/saas/*` publiques** : ne pas y toucher ; le diagnostic doit lire le registre via `get_db()` et la session centrale du JWT, pas appeler `/api/saas/verify` avec une clé entreprise.
3. **Expurgation** : `Machine.empreinte_materielle`, `Tenant.nom_base`, `CleEntreprise.cle`, `Employe.password_hash`, `DeviceState` payload et `JournalActivation.details` sont des sources de fuite potentielles → schéma de réponse en liste blanche (D3.5).
4. **Sessions tenant** : toute lecture `DeviceState`/`JournalAudit` doit ouvrir via `get_tenant_session(nom_base)` et fermer dans un `finally` ; ne jamais conserver la session au-delà de la requête.
5. **Sauvegarde** : `pg_dump` doit lire les identifiants depuis l'environnement du sous-processus, sans les journaliser ; la cible de restauration doit être explicitement une base de test (`D3.4`).
6. **Absence de migration Alembic pour les lots 6-9** : le chemin réel de création des tables est `create_all` + `migrer_tenants.py` ; ne pas introduire de migration destructive.
7. **Permissions** : `exiger_permission` court-circuite Admin/Gérant ; un agent support sans code dédié reçoit 403 — à tester explicitement.
8. **Dette PostgreSQL** : 156 bases résiduelles + service TCP instable → bloque toute exécution de suite complète tant que non résolu.
9. **Périmètre mobile** : `LOT_CLIENT_MOBILE_PAIEMENT.md` reste hors lot 10 (dialogue socratique différé) ; ne pas embarquer de code mobile.

## 12. Fichiers envisagés (proposition, non créés par cet audit)

```
docs/DECISION_LOT10.md          # CE DOCUMENT (créé)
docs/LOT10_AUDIT.md             # CE DOCUMENT
docs/PLAN_LOT10.md              # plan + preuve TDD (à écrire)
server/models/support.py        # TicketSupport, JournalActionSupport (Base centrale)
server/schemas/support.py       # CreerTicketRequest, TicketResponse, DiagnosticReponse (liste blanche)
server/services/support.py      # creer_ticket, changer_etat, construire_diagnostic, journaliser
server/api/support.py           # router /api/support (JWT + permissions)
server/api/supervision.py       # router /api/supervision (lecture seule, admin)
server/main.py                  # MODIFICATION additive : imports + 2 routers
shared/enums.py                 # MODIFICATION additive : enums support/supervision
server/config.py                # MODIFICATION additive : rétention/chemin sauvegarde (pas de secret)
scripts/sauvegarder_tenants.py  # pg_dump par tenant, SHA-256, rétention
scripts/restaurer_tenant.py     # restauration base de test uniquement
tests/test_lot10_support.py
tests/test_lot10_diagnostic_expurge.py
tests/test_lot10_supervision.py
tests/test_lot10_sauvegarde.py
```

Aucun de ces fichiers de code n'est créé par cet audit.

---

**Fin de l'audit initial.** Le lot 10 n'est pas livré : aucune route, aucun modèle, aucun test, aucune preuve d'exécution. Les décisions D3.1-D3.5 sont gelées dans `DECISION_LOT10.md` ; la séquence TDD et la preuve RED/GREEN seront consignées dans `PLAN_LOT10.md` au fur et à mesure de l'exécution réelle.
