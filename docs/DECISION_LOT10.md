# Décisions Lot 10 — Assistance, supervision et sauvegardes

**Statut : VALIDÉ PAR L'ÉDITEUR (BERNIWEGI TECHNOLOGY) le 2026-12-05.**
**Références :** CDC V3 §8 (l.222-225), §12 (l.256-263), §13 (l.265-270), §15 (compatibilité API), §16/§18 (sauvegardes/restaurations testées) ; `CLAUDE.md` §2/§3/§5 ; `DECISION_LOT9.md` (schéma local réduit, aucun secret en clair).

> Ces décisions sont gelées avant toute ligne de code. Le lot 10 reste **en cours de développement** : aucun test n'est encore exécuté, aucune fonction n'est encore livrée.

## D3.1 — Périmètre du lot 10

- [x] **A — Noyau complet mais outillé (choix retenu).**
  - Tickets d'assistance (canaux espace client / e-mail / téléphone), états, escalade, tableau de bord unique.
  - Diagnostic **limité et expurgé** : version, dernier contact, état de synchronisation, licence/abonnement, poste, journaux expurgés.
  - Supervision **lecture seule** des tenants et des pools (aucune modification d'état, aucune révocation).
  - Scripts `pg_dump` par tenant + restauration **sur base de test uniquement**, avec hash SHA-256 et rétention configurable.
- [ ] B — Assistance seule (supervision et sauvegardes différées).
- [ ] C — Supervision + sauvegardes d'abord (assistance différée).

**Exclu explicitement :** interface PySide6 (lot 11), envoi effectif d'e-mails/SMS, application mobile client (`docs/LOT_CLIENT_MOBILE_PAIEMENT.md`, dialogue socratique différé), modification des routes `/api/saas/*` publiées, suspension automatique d'un poste (lot 7 : avertissement seulement), chiffrement local (lot 9 D2.3 = A), toute règle financière nouvelle.

## D3.2 — Emplacement des tickets et du journal d'action

- [x] **A — Base centrale du registre (choix retenu).**
  - `TicketSupport` et `JournalActionSupport` dans `server/models/support.py` sur `Base` (registre), aux côtés de `Machine` et `JournalActivation`.
  - Motif : un agent support intervient sur plusieurs entreprises ; l'isolation des données métier reste dans les bases `tenant_*`, qui ne reçoivent **aucune** table support.
  - Le diagnostic lit les données tenant via une session ouverte par `get_tenant_session(nom_base)` et **fermée dans un `finally`** ; il n'écrit jamais dans la base tenant.
- [ ] B — Tickets dans chaque base tenant.
- [ ] C — Mixte avec écriture du diagnostic côté tenant.

## D3.3 — Rôles et autorisations support

- [x] **A — Permissions uniquement, pas de nouveaux rôles métier (choix retenu).**
  - `ROLES_AUTORISES` reste inchangé (valeur gelée du lot 2). Les rôles fonctionnels de l'agent support / technicien sont exprimés par des codes de permission dans le mécanisme existant `Permission` / `RolePermission` + `exiger_permission()`.
  - Codes ajoutés de façon additive : `support:read`, `support:write`, `support:escalade`, `supervision:read`, `sauvegarde:read`.
  - Les rôles `Administrateur` et `Gérant` conservent leur court-circuit historique dans `exiger_permission()` ; aucun contournement nouveau.
  - Un agent sans permission reçoit 403 ; un token absent/invalide 401 ; un `ticket_id` malformé 422 (path param typé `UUID`).
- [ ] B — Ajouter `Agent support` / `Technicien` à `ROLES_AUTORISES`.
- [ ] C — Comptes agents globaux hors tenant (nouveau système d'authentification).

## D3.4 — Politique de sauvegarde et restauration

- [x] **A — `pg_dump` par tenant + restauration sur base de test uniquement (choix retenu).**
  - Un script par lot, calqué sur `scripts/migrer_tenants.py` : lit les `Tenant.nom_base` dans le registre, exécute `pg_dump` par base, écrit un fichier daté, calcule un SHA-256, applique une rétention configurable.
  - Identifiants PostgreSQL lus depuis `settings`/`.env` via variables d'environnement du sous-processus : **jamais dans les logs, jamais dans le dépôt, jamais dans un nom de fichier**.
  - La restauration exige une base cible explicitement désignée et refuse la base centrale de production et toute base `tenant_*` non expressément autorisée comme cible de test ; vérification du hash avant restauration ; contrôle de l'identité du tenant et de `InfoTenantVersion` après restauration (`LOT9_README` §16).
  - Aucune restauration sur une base contenant des données réelles sans décision explicite de l'éditeur.
- [ ] B — `pg_dump` central + tenants, procédure documentée sans restauration automatisée.
- [ ] C — Report au lot 11.

## D3.5 — Diagnostic expurgé (contrainte de sécurité, non négociable)

Le `DiagnosticReponse` est un schéma **à champs explicitement limités** (liste blanche) : version du schéma, dernier contact, état de synchronisation, statut/échéance de licence, nom du poste et identifiant d'installation tronqué, extraits de journaux expurgés.

**Ne doivent jamais apparaître** dans une réponse, un log ou un rapport : mot de passe ni hash, jeton, clé entreprise complète, nom de base technique complet, chaîne de connexion PostgreSQL, secret de chiffrement, empreinte matérielle brute, `empreinte_request`, payload financier complet, données métier complètes d'un autre tenant. Aucune stack trace à l'utilisateur.

## Conséquences sur le plan TDD

- Les modèles support appartiennent à `Base` (central) → ils sont créés par `Base.metadata.create_all` dans `server/main.py` ; **aucune table support dans `TenantBase`**.
- Les routes support/supervision sont ajoutées sans modifier les 13 routers existants ni les contrats `/api/saas/*`.
- Aucune règle financière, aucune mutation d'état machine/abonnement, aucune révocation de poste : le lot 10 est lecture seule sur le métier et écriture seule sur les tickets/journaux support.
- Même discipline que les lots 5-9 : tests RED (preuve d'exécution) → commit `test:` → GREEN → commit `fix:` → refactor → commit ; preuve dans `docs/PLAN_LOT10.md`, vérification finale `pytest` + `ruff check`.
- ⚠️ Nettoyage des ~156 bases `tenant_*` résiduelles avant toute suite complète (piège btrfs/ENOSPC, `docs/LOT9_INCIDENT_POSTGRES.md`).

*Signature / date de validation éditeur : BERNIWEGI TECHNOLOGY — 2026-12-05 (choix A aux quatre questions posées).*
