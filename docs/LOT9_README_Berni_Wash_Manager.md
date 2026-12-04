# BERNI-WASH MANAGER --- LOT 9

## Cahier technique d'implémentation : SQLite locale, synchronisation multiposte, mode hors ligne et résolution des conflits

**Produit :** Berni-Wash Manager\
**Éditeur :** BERNIWEGI TECHNOLOGY\
**Client desktop :** Python / PySide6\
**API métier :** Python / FastAPI\
**Base centrale métier :** PostgreSQL, une base dédiée par entreprise
(tenant)\
**Base locale :** SQLite, une base indépendante sur chaque ordinateur\
**Public cible :** OpenCode et ses agents ECC (Explore, Code,
Test/Review ou rôles équivalents)\
**Statut :** spécification technique de travail pour implémenter le Lot
9. Les décisions déjà validées du cahier des charges V3.0 sont
obligatoires. Les propositions techniques ajoutées ici sont des
recommandations d'implémentation à valider avec le code réel avant tout
changement.

------------------------------------------------------------------------

# 0. Instructions impératives aux agents

Ce document complète, sans remplacer, les documents de référence :

1.  `BERNI-WASH_MANAGER_CAHIER_DES_CHARGES_V3.md`
2.  `BERNI-WASH_MANAGER_README_CONTINUITE.md`

Avant de coder :

-   Lire intégralement ces deux documents.
-   Explorer le dépôt réel : structure, modèles, migrations, services,
    API, interface PySide6, tests, configuration et dépendances.
-   Identifier ce qui existe réellement et ce qui est seulement prévu.
-   Ne pas supposer qu'un module, une table, une API ou une fonction
    existe.
-   Établir un rapport d'audit et une proposition d'intégration
    minimale.
-   Travailler sur une branche dédiée et une copie/base de test.
-   Faire une sauvegarde avant toute migration ou modification de
    données.
-   Préserver les fonctions existantes, les données, les API publiées et
    la compatibilité du portail BERNIWEGI TECHNOLOGY V2.
-   Ne jamais exécuter une initialisation, une migration destructive ou
    un test de synchronisation contre la production.
-   Ne jamais supprimer un prototype, une table, une route, un
    historique ou une donnée sans décision explicite.
-   Ne jamais déclarer une fonction terminée ou un test réussi sans
    preuve d'exécution.
-   Ne jamais placer de secrets, mots de passe, jetons ou clés dans le
    dépôt, les logs ou les rapports.

**Règle de progression :** petits changements, tests ciblés, revue,
validation, puis étape suivante. Ne pas lancer une réécriture globale du
projet.

## 0.1 Travail attendu des agents ECC

Les rôles exacts dépendent de l'installation ECC disponible. À défaut de
rôles prédéfinis, répartir le travail ainsi :

-   **Explore / Architecte :** audit du dépôt, cartographie des flux,
    dépendances, contrats API et proposition d'architecture.
-   **Backend :** stockage local, schéma de synchronisation, endpoints
    FastAPI, validation et transactions PostgreSQL.
-   **Desktop :** intégration PySide6, accès SQLite, synchronisation en
    arrière-plan et affichage de l'état.
-   **Security :** revue des mots de passe, jetons, secrets locaux,
    autorisations hors ligne, isolation tenant et journaux.
-   **Test / QA :** tests unitaires, intégration, multipostes, pannes
    réseau, concurrence, sécurité et non-régression.
-   **Reviewer :** revue indépendante des migrations, transactions,
    conflits financiers, sécurité et compatibilité.

Un agent ne doit pas modifier simultanément les mêmes fichiers qu'un
autre sans coordination. Chaque agent doit communiquer les fichiers
touchés, les hypothèses et les tests réalisés.

------------------------------------------------------------------------

# 1. Objectifs du Lot 9

Construire un moteur fiable permettant à chaque poste Berni-Wash de :

1.  travailler sur sa propre base SQLite ;
2.  consulter les données déjà synchronisées même sans Internet ;
3.  créer les opérations hors ligne explicitement autorisées ;
4.  conserver durablement les opérations locales en attente ;
5.  envoyer ces opérations à l'API FastAPI dès qu'une connexion est
    disponible ;
6.  recevoir les changements enregistrés par les autres postes de la
    même entreprise ;
7.  éviter qu'une même opération soit appliquée plusieurs fois ;
8.  détecter les modifications concurrentes ;
9.  protéger les données financières contre les écrasements silencieux ;
10. afficher clairement l'état de synchronisation à l'utilisateur ;
11. reprendre après fermeture inattendue, panne, redémarrage ou perte de
    réseau ;
12. maintenir l'isolation stricte entre les entreprises.

## 1.1 Hors périmètre

Le Lot 9 ne doit pas :

-   remplacer PostgreSQL par SQLite comme base centrale ;
-   permettre au client desktop de se connecter directement à PostgreSQL
    ;
-   partager un fichier SQLite entre plusieurs ordinateurs sur un
    partage réseau ;
-   réécrire le portail Flask/SQLite BERNIWEGI V2 ;
-   modifier sans nécessité le système commercial des clés, abonnements
    et machines ;
-   implémenter un paiement automatique ;
-   définir à lui seul les règles métier encore ouvertes, notamment le
    calcul des commissions ;
-   transformer les opérations financières en simples modifications de
    lignes synchronisées par écrasement.

------------------------------------------------------------------------

# 2. Architecture cible

``` text
                    SERVEUR BERNI-WASH
             ┌─────────────────────────────┐
             │       API FastAPI           │
             │ Authentification / RBAC     │
             │ Validation / Idempotence    │
             │ Synchronisation / conflits  │
             └──────────────┬──────────────┘
                            │ HTTPS
             ┌──────────────▼──────────────┐
             │ PostgreSQL du tenant        │
             │ Source centrale faisant     │
             │ autorité                    │
             └──────────────▲──────────────┘
                            │
               Synchronisation bidirectionnelle
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
┌───────▼────────┐  ┌───────▼────────┐  ┌───────▼────────┐
│ Poste A        │  │ Poste B        │  │ Poste C        │
│ PySide6        │  │ PySide6        │  │ PySide6        │
│ SQLite locale  │  │ SQLite locale  │  │ SQLite locale  │
│ Outbox / Inbox │  │ Outbox / Inbox │  │ Outbox / Inbox │
└────────────────┘  └────────────────┘  └────────────────┘
```

Principes obligatoires :

-   Chaque ordinateur possède sa propre base SQLite locale.
-   SQLite n'est jamais un fichier partagé sur le réseau.
-   Tous les postes passent par FastAPI/HTTPS.
-   Aucun client desktop ne reçoit les identifiants PostgreSQL.
-   Chaque requête est rattachée à un tenant déterminé et validé côté
    serveur.
-   Une entreprise ne reçoit jamais les opérations ou données d'une
    autre entreprise.
-   PostgreSQL est la référence centrale lorsque le serveur est
    accessible.
-   La synchronisation est bidirectionnelle : opérations locales vers
    serveur, changements serveur vers poste.
-   La connexion réseau peut être absente temporairement sans perdre les
    opérations locales autorisées.

## 2.1 Flux général d'une opération

1.  L'utilisateur réalise une action dans l'application.
2.  L'application vérifie les autorisations locales disponibles et les
    limites hors ligne.
3.  Une transaction SQLite enregistre l'opération métier locale et son
    événement Outbox.
4.  L'interface confirme l'enregistrement local en indiquant, si
    nécessaire, « En attente de synchronisation ».
5.  Le moteur transmet l'opération à FastAPI lorsque la connexion est
    disponible.
6.  Le serveur authentifie l'utilisateur, valide le tenant, les
    permissions, le schéma et les règles métier.
7.  Le serveur applique l'opération dans une transaction PostgreSQL et
    enregistre son résultat/idempotence.
8.  Le serveur répond avec un accusé de réception et, si nécessaire,
    l'état canonique.
9.  Le client marque l'opération locale comme acceptée ou en conflit.
10. Le client récupère les changements distants depuis son dernier
    checkpoint.
11. Le client applique ces changements localement de manière
    transactionnelle.

------------------------------------------------------------------------

# 3. Audit préalable du dépôt

Avant toute implémentation, produire `LOT9_AUDIT.md` avec :

-   arborescence pertinente du dépôt ;
-   version Python et dépendances ;
-   architecture actuelle desktop et API ;
-   système actuel d'accès aux bases ;
-   modèles métier existants ;
-   tables et migrations existantes ;
-   mécanisme actuel d'authentification ;
-   gestion des rôles et permissions ;
-   routes API existantes et contrats consommés ;
-   mécanisme de configuration et de stockage des secrets ;
-   tests existants et résultats réellement exécutés ;
-   fonctions déjà présentes pouvant être réutilisées ;
-   risques de compatibilité ;
-   liste des fichiers qui seraient ajoutés ou modifiés.

Ne pas créer un deuxième système de connexion ou une deuxième couche ORM
si le projet possède déjà une architecture réutilisable. Adapter le Lot
9 au code réel.

------------------------------------------------------------------------

# 4. Conception de la base SQLite locale

## 4.1 Fichier et emplacement

Le fichier SQLite doit être propre à l'installation et au tenant. Le
chemin exact doit respecter les conventions de l'OS et celles déjà
utilisées par l'application.

Recommandations :

-   Linux : répertoire de données applicatives de l'utilisateur, avec
    permissions restrictives.
-   Windows : répertoire de données applicatives de l'utilisateur, avec
    ACL restrictives.
-   Ne pas stocker la base dans le dossier d'installation du programme
    si celui-ci peut être remplacé lors d'une mise à jour.
-   Ne pas stocker la base dans un dossier public ou partagé.
-   Ne jamais inclure la base de production dans Git, un paquet de
    distribution ou un rapport de diagnostic.
-   Ne jamais utiliser un chemin fixe partagé entre plusieurs
    entreprises sur la même machine sans séparation par
    installation/tenant.

Prévoir une stratégie explicite pour les sauvegardes locales, la
restauration et les migrations de schéma.

## 4.2 Configuration SQLite recommandée

Évaluer et configurer, selon la version SQLite et le contexte :

-   `PRAGMA foreign_keys = ON` ;
-   `PRAGMA journal_mode = WAL` si compatible avec le système de
    fichiers et le cycle de sauvegarde ;
-   `PRAGMA busy_timeout` avec une valeur raisonnable ;
-   transactions explicites ;
-   index sur les colonnes de recherche et de synchronisation ;
-   fermeture propre des connexions ;
-   sauvegarde via l'API de backup SQLite ou une méthode compatible WAL,
    pas par copie naïve du seul fichier `.db` pendant son utilisation.

Les valeurs exactes doivent être testées sur Linux et Windows. Ne pas
activer un réglage sans comprendre ses conséquences.

## 4.3 Tables techniques locales minimales

Les noms sont indicatifs et doivent être adaptés au schéma réel sans
doublonner les tables existantes.

### `sync_outbox`

File des opérations locales à envoyer.

Champs recommandés :

-   `id` : identifiant local ;
-   `operation_id` : UUID global, unique ;
-   `tenant_id` ;
-   `device_id` ;
-   `actor_user_id` ;
-   `entity_type` ;
-   `entity_id` ;
-   `operation_type` ;
-   `payload_json` ;
-   `base_version` ou `base_revision` ;
-   `created_at_utc` ;
-   `status` : `pending`, `in_flight`, `accepted`, `conflict`,
    `rejected` ;
-   `attempt_count` ;
-   `next_attempt_at` ;
-   `last_error_code` ;
-   `server_result_version` ;
-   `acknowledged_at_utc`.

Contraintes :

-   `operation_id` unique ;
-   pas de suppression d'une opération en attente avant résolution ;
-   payload validé et versionné ;
-   erreurs techniques expurgées des secrets.

### `sync_inbox`

Journal des changements distants reçus.

Champs recommandés :

-   `change_id` ;
-   `tenant_id` ;
-   `server_sequence` ou curseur serveur ;
-   `entity_type` ;
-   `entity_id` ;
-   `entity_version` ;
-   `change_type` ;
-   `payload_json` ou représentation nécessaire ;
-   `received_at_utc` ;
-   `applied_at_utc` ;
-   `status`.

Un `change_id` ou numéro de séquence doit permettre d'éviter d'appliquer
deux fois le même changement.

### `sync_checkpoints`

Progression de synchronisation par flux.

Champs recommandés :

-   `stream_name` ;
-   `last_server_cursor` ;
-   `last_success_at_utc` ;
-   `updated_at_utc`.

Le checkpoint ne doit avancer qu'après l'application locale réussie de
tous les changements couverts par ce checkpoint.

### `device_state`

État local du poste.

Champs recommandés :

-   `device_id` ;
-   `tenant_id` ;
-   `installation_id` ;
-   `last_successful_sync_at_utc` ;
-   `last_server_contact_at_utc` ;
-   `local_schema_version` ;
-   `server_schema_compatibility` ;
-   `device_status`.

Ne pas utiliser une empreinte matérielle seule comme sécurité
inviolable. Respecter le mécanisme d'enrôlement et de révocation prévu
dans le système central.

### `sync_conflicts`

Registre des conflits non résolus.

Champs recommandés :

-   `conflict_id` ;
-   `operation_id` ;
-   `tenant_id` ;
-   `entity_type` ;
-   `entity_id` ;
-   `conflict_code` ;
-   `local_snapshot` ;
-   `server_snapshot` ;
-   `detected_at_utc` ;
-   `resolution_status` ;
-   `resolved_by` ;
-   `resolved_at_utc` ;
-   `resolution_reason`.

Protéger les snapshots : ils peuvent contenir des données personnelles
ou financières. Ne pas les exposer dans les logs.

## 4.4 Intégrité des opérations

Une action métier et son insertion dans `sync_outbox` doivent être
effectuées dans **la même transaction SQLite**.

Exemple conceptuel :

``` python
with db.transaction():
    save_local_business_change(...)
    insert_outbox_operation(...)
```

Il est interdit d'enregistrer la modification métier puis de créer
l'élément Outbox dans une deuxième transaction indépendante : un crash
entre les deux ferait perdre la synchronisation de l'action.

------------------------------------------------------------------------

# 5. Outbox / Inbox : comportement détaillé

## 5.1 Outbox

L'Outbox est la file durable des opérations produites par le poste.

Cycle de vie :

``` text
pending
   │
   ▼
in_flight
   ├── serveur confirme ──> accepted
   ├── conflit métier ────> conflict
   ├── rejet définitif ───> rejected
   └── panne réseau ──────> pending (avec retry)
```

Règles :

-   Charger les opérations dans un ordre stable.
-   Envoyer par lots de taille limitée.
-   Ne pas envoyer deux fois en parallèle la même opération.
-   Réessayer les erreurs réseau et erreurs temporaires avec backoff
    exponentiel et jitter.
-   Respecter `Retry-After` lorsqu'il est fourni.
-   Ne pas réessayer indéfiniment les erreurs définitives (validation,
    permission, version incompatible).
-   Garder une trace locale des rejets et expliquer à l'utilisateur quoi
    faire.
-   Ne pas marquer une opération `accepted` avant un accusé serveur
    fiable.
-   Après timeout, considérer que le résultat est inconnu : renvoyer
    avec le même `operation_id`, jamais créer un nouvel identifiant pour
    la même action.

## 5.2 Inbox

L'Inbox reçoit les changements validés par le serveur.

Règles :

-   récupérer les changements après le dernier curseur validé ;
-   vérifier tenant, format, version et intégrité ;
-   dédupliquer avec `change_id` ou séquence serveur ;
-   appliquer les changements dans une transaction locale ;
-   mettre à jour le checkpoint dans la même transaction que
    l'application des changements ;
-   si l'application échoue, ne pas avancer le checkpoint ;
-   rendre l'application idempotente.

## 5.3 Ordre de synchronisation

Ordre recommandé :

1.  vérifier l'identité, le tenant, l'état du poste et la compatibilité
    ;
2.  envoyer les opérations Outbox ;
3.  traiter les accusés et conflits ;
4.  récupérer les changements Inbox ;
5.  appliquer les changements ;
6.  mettre à jour les checkpoints ;
7.  mettre à jour l'état affiché dans l'interface.

Le serveur peut imposer un ordre différent pour des raisons métier ; le
contrat final doit être documenté.

------------------------------------------------------------------------

# 6. Identifiants, versions et horodatages

Chaque opération doit inclure au minimum :

-   identifiant unique global ;
-   tenant ;
-   poste ;
-   utilisateur ;
-   date/heure UTC ;
-   type d'opération ;
-   type et identifiant de l'objet métier ;
-   version de base connue par le client ;
-   version du contrat/payload.

Recommandations :

-   UUID généré côté client pour `operation_id`.
-   UUID stable pour `device_id`, provisionné lors de l'enrôlement.
-   Horodatages stockés en UTC, affichés dans le fuseau local.
-   Ne jamais utiliser l'horloge du poste comme seule autorité pour
    l'ordre financier.
-   Le serveur attribue une version ou séquence canonique.
-   Versionner les payloads et les endpoints.
-   Refuser proprement une version de payload inconnue ; ne pas ignorer
    silencieusement les champs obligatoires.

L'horodatage client est une information d'audit, pas une preuve que
l'opération a été acceptée à cette heure par le serveur.

------------------------------------------------------------------------

# 7. API FastAPI de synchronisation

Les routes ci-dessous sont des propositions de contrat, pas des routes
déclarées comme existantes. Les agents doivent d'abord inspecter les
routes actuelles et réutiliser/versionner les contrats sans casser les
clients publiés.

Exemple de routes possibles :

``` text
POST /api/v1/sync/push
GET  /api/v1/sync/pull?cursor=<opaque_cursor>&limit=<n>
POST /api/v1/sync/ack
GET  /api/v1/sync/status
```

Une API push/pull combinée est également possible si elle simplifie les
échanges sans nuire à la clarté des transactions.

## 7.1 Push

Le client transmet un lot d'opérations.

Le serveur doit, pour chaque opération :

1.  authentifier la session employé ;
2.  identifier le tenant à partir du contexte d'installation/session
    côté serveur ;
3.  vérifier que le poste est enrôlé, autorisé et non révoqué ;
4.  vérifier que l'utilisateur appartient au tenant et possède la
    permission ;
5.  vérifier la clé d'idempotence ;
6.  valider la taille, le type, le schéma et les champs ;
7.  vérifier la version de base ;
8.  appliquer les règles métier ;
9.  enregistrer l'opération et son résultat dans la même transaction ;
10. retourner un résultat explicite.

Ne jamais faire confiance au `tenant_id`, `actor_user_id`, rôle,
permission ou statut envoyés dans le JSON du client. Les comparer au
contexte authentifié ou les dériver côté serveur.

## 7.2 Pull

Le serveur renvoie uniquement les changements du tenant authentifié.

Le curseur doit être opaque ou signé et contrôlé côté serveur. Le client
ne peut pas demander librement les changements d'un autre tenant.

Réponse conceptuelle :

``` json
{
  "items": [],
  "next_cursor": "opaque-cursor",
  "has_more": false,
  "server_time": "2026-01-01T12:00:00Z"
}
```

Ne pas utiliser cet exemple comme contrat final sans l'adapter au
projet.

## 7.3 Réponse par opération

Chaque opération doit obtenir un résultat explicite, par exemple :

-   `accepted` ;
-   `already_processed` ;
-   `conflict` ;
-   `rejected_validation` ;
-   `rejected_permission` ;
-   `unsupported_version` ;
-   `retryable_error`.

Ne pas renvoyer de stack trace, SQL, secret, token ou détail interne à
l'utilisateur.

## 7.4 Transactions serveur

La création de l'enregistrement d'idempotence et l'application métier
doivent être atomiques.

Si l'application métier échoue, le serveur ne doit pas conserver une
fausse confirmation de succès.

Le traitement de chaque opération ou lot doit définir précisément son
unité transactionnelle. Une erreur sur un élément ne doit pas conduire à
annoncer que tout le lot a été accepté.

------------------------------------------------------------------------

# 8. Idempotence et prévention des doublons

Scénario obligatoire : le client envoie une opération, le serveur la
valide, mais la réponse se perd. Le client ne sait pas si l'opération a
été appliquée.

Comportement attendu :

-   le client renvoie exactement le même `operation_id` ;
-   le serveur retrouve le résultat déjà enregistré ;
-   le serveur retourne le résultat précédent ;
-   aucune deuxième facture, aucun deuxième paiement et aucun deuxième
    mouvement de caisse ne sont créés.

Prévoir une table serveur de registre des opérations reçues, par tenant,
avec contrainte d'unicité sur la clé d'idempotence appropriée.

La portée de l'unicité doit empêcher les collisions inter-tenants et les
réutilisations malveillantes. Le serveur doit aussi vérifier que le
contenu associé à une clé déjà vue correspond à la même opération ; même
clé avec payload différent = rejet et alerte d'intégrité.

Ne pas se contenter d'une déduplication en mémoire.

------------------------------------------------------------------------

# 9. Stratégie de conflits

## 9.1 Règle générale

Ne jamais appliquer une stratégie globale « dernier enregistrement gagne
».

Les conflits doivent être traités selon le type d'objet et les règles
métier. Le serveur est l'autorité finale pour les écritures centrales,
mais cela ne signifie pas qu'il peut écraser silencieusement une
opération locale.

## 9.2 Classification recommandée

  -----------------------------------------------------------------------
  Type de donnée                      Politique recommandée
  ----------------------------------- -----------------------------------
  Préférences d'affichage non         Résolution simple documentée,
  critiques                           éventuellement dernière version
                                      serveur

  Notes descriptives                  Comparaison de versions et choix
                                      explicite si nécessaire

  Fiche client                        Fusion contrôlée champ par champ ou
                                      conflit à résoudre

  Véhicule                            Comparaison de versions ; préserver
                                      historique

  Ordre de lavage                     Transitions d'état validées côté
                                      serveur ; historiser les
                                      transitions

  Tarif                               Versionner ; ne jamais recalculer
                                      une ancienne vente avec un nouveau
                                      tarif

  Facture validée                     Immutable ; correction par
                                      avoir/annulation autorisée et
                                      auditée

  Paiement                            Écriture financière append-only ;
                                      pas d'écrasement

  Remboursement                       Opération dédiée, autorisée,
                                      auditée et idempotente

  Caisse                              Mouvements append-only ; clôture
                                      contrôlée

  Commission                          Préserver calcul, approbation et
                                      paiement ; règles validées
                                      obligatoires

  Notification                        Déduplication et suivi des
                                      tentatives
  -----------------------------------------------------------------------

Cette table est une recommandation technique à confronter aux règles
métier existantes. Les règles fiscales, de commissions et de facturation
non décidées ne doivent pas être inventées par les agents.

## 9.3 Contrôle optimiste de version

Pour les objets modifiables, utiliser une version de base :

-   le client a lu la version 7 ;
-   un autre poste a enregistré la version 8 ;
-   le premier poste tente de modifier en indiquant `base_version = 7` ;
-   le serveur constate que la version courante est 8 ;
-   il renvoie un conflit au lieu d'écraser la version 8.

Le client doit conserver le contexte local, afficher le conflit et
permettre une résolution conforme aux permissions et aux règles métier.

## 9.4 Opérations financières

Les factures validées, paiements, remboursements, mouvements de caisse
et commissions doivent être modélisés comme des événements/opérations
métier contrôlés, et non comme de simples remplacements de lignes.

Exigences :

-   identifiant d'opération unique ;
-   idempotence côté serveur ;
-   autorisation vérifiée côté serveur ;
-   transaction PostgreSQL ;
-   référence à l'opération d'origine si correction ;
-   audit de l'auteur, du poste, de la date et du motif ;
-   interdiction de supprimer silencieusement un enregistrement
    financier validé ;
-   règles de correction conformes au métier et aux règles fiscales qui
    restent à définir.

------------------------------------------------------------------------

# 10. Mode hors connexion

## 10.1 Fonctions autorisées

Le client doit pouvoir :

-   consulter les données déjà synchronisées ;
-   créer les opérations explicitement autorisées hors ligne ;
-   enregistrer les opérations dans SQLite ;
-   afficher les opérations en attente ;
-   poursuivre le travail local après une coupure ;
-   reprendre automatiquement la synchronisation après reconnexion.

Les actions disponibles hors ligne doivent dépendre des permissions
mises en cache, de leur date d'expiration et de la politique serveur.

## 10.2 Actions sensibles

Par défaut, bloquer ou exiger une autorisation hors ligne spécifique
pour les actions qui peuvent provoquer un risque financier ou de
sécurité, notamment :

-   création ou modification de permissions ;
-   création/suppression d'employés ;
-   changement des paramètres de sécurité ;
-   remboursement ;
-   annulation financière ;
-   validation définitive de facture si le modèle métier l'interdit hors
    ligne ;
-   clôture de caisse si les contrôles requis ne sont pas disponibles ;
-   changements de tarifs ;
-   opérations d'administration tenant.

La liste définitive doit être décidée par domaine métier. Ne pas
inventer une règle fiscale ou financière.

## 10.3 Expiration et révocation

Le cahier des charges laisse ouverte la durée maximale de fonctionnement
hors ligne après expiration ou révocation.

Les agents doivent :

-   rechercher les mécanismes existants d'abonnement, activation et
    vérification ;
-   proposer une politique documentée avec durée, tolérance d'horloge et
    comportement à expiration ;
-   distinguer perte temporaire d'Internet, expiration d'abonnement et
    révocation de machine ;
-   ne pas inventer une durée finale ;
-   faire valider la décision avant de l'implémenter ;
-   prévoir un accès de consultation/restauration des données locales
    selon la politique commerciale et légale, sans contourner une
    révocation.

Une révocation ne peut être connue du poste isolé qu'à sa prochaine
communication serveur. Le risque résiduel doit être expliqué et limité
par une durée de validité hors ligne.

------------------------------------------------------------------------

# 11. Authentification, mots de passe et sécurité

Cette section est obligatoire. Les agents doivent auditer le mécanisme
existant et le renforcer sans casser les comptes déjà créés.

## 11.1 Séparation des identités

Respecter les identités distinctes prévues dans le cahier des charges :

-   compte commercial BERNIWEGI TECHNOLOGY ;
-   clé entreprise pour l'enrôlement et le rattachement ;
-   compte employé Berni-Wash pour la connexion métier ;
-   poste/machine enrôlé.

La clé entreprise ne remplace jamais le login et le mot de passe de
l'employé.

## 11.2 Stockage des mots de passe

Règles obligatoires :

-   Ne jamais stocker un mot de passe en clair.
-   Ne jamais stocker un mot de passe réversible.
-   Ne jamais écrire un mot de passe dans un log, une exception, un
    fichier de configuration ou une sauvegarde en clair.
-   Ne jamais transmettre un mot de passe dans une URL ou un paramètre
    de query string.
-   Ne jamais synchroniser le mot de passe d'un employé dans les tables
    métier SQLite.
-   Ne jamais envoyer un hash de mot de passe au poste comme substitut
    d'authentification.
-   Ne pas utiliser MD5, SHA-1 ou SHA-256 seul pour stocker des mots de
    passe.
-   Utiliser une fonction de hachage dédiée aux mots de passe, avec sel
    unique et paramètres de coût adaptés.

Choix recommandé : **Argon2id**, via une bibliothèque maintenue et
reconnue, si compatible avec l'environnement de déploiement. À défaut,
utiliser scrypt ou bcrypt correctement configuré. Les paramètres doivent
être calibrés sur le matériel cible et documentés.

Le serveur conserve le hash et le sel gérés par la bibliothèque. Lors
d'une connexion, vérifier le mot de passe avec la fonction de
vérification de la bibliothèque, jamais en comparant des hashes
fabriqués manuellement.

Prévoir une politique de migration progressive des hashes anciens si le
projet en possède : vérifier le mot de passe avec l'ancien mécanisme,
puis re-hasher avec le nouvel algorithme après authentification réussie.
Ne jamais réinitialiser ou supprimer les comptes existants sans plan.

## 11.3 Règles de mot de passe

Recommandations à implémenter et documenter :

-   privilégier des phrases de passe longues ;
-   accepter les espaces et caractères Unicode ;
-   autoriser les gestionnaires de mots de passe et le collage ;
-   ne pas imposer de règles arbitraires de composition qui rendent les
    mots de passe difficiles à retenir ;
-   imposer une longueur minimale robuste, par exemple 12 caractères si
    les contraintes produit le permettent ;
-   fixer une longueur maximale raisonnable afin d'éviter les abus de
    ressources ;
-   ne pas tronquer silencieusement les mots de passe ;
-   ne pas obliger à changer périodiquement un mot de passe sans indice
    de compromission ou exigence réglementaire ;
-   bloquer les mots de passe courants/compromis si une solution locale
    adaptée est disponible ;
-   vérifier le mot de passe côté serveur ;
-   ne pas révéler si un nom d'utilisateur existe lors d'une erreur de
    connexion.

La longueur minimale et les règles définitives doivent être alignées
avec le système de comptes existant et validées avant migration.

## 11.4 Authentification et sessions

-   Authentifier les employés via FastAPI/HTTPS.
-   Vérifier côté serveur le statut du compte, le tenant, le poste et
    les permissions.
-   Utiliser des sessions/tokens de durée limitée.
-   Prévoir rotation et révocation des refresh tokens si le système en
    utilise.
-   Stocker les tokens dans le coffre de secrets du système lorsque
    disponible (ex. trousseau Linux, gestionnaire d'identifiants
    Windows), sinon dans un stockage protégé par les permissions OS et
    un chiffrement approprié.
-   Ne jamais enregistrer un token dans SQLite en clair si une solution
    de stockage sécurisé est disponible.
-   Ne jamais intégrer une clé secrète globale dans l'exécutable
    desktop.
-   Ne pas confondre une clé publique d'identification et un secret
    d'authentification.
-   À la déconnexion, supprimer/révoquer les éléments locaux selon la
    politique de session ; ne pas supprimer les opérations Outbox non
    résolues.
-   En cas de perte ou révocation du poste, invalider les sessions dès
    que le serveur est informé.

Les agents doivent vérifier les mécanismes de session existants et
proposer un contrat compatible avant de créer un nouveau système.

## 11.5 Cache des permissions hors ligne

Le cache local des permissions doit être :

-   minimal ;
-   rattaché à un utilisateur, tenant et poste précis ;
-   daté et versionné ;
-   limité dans le temps ;
-   invalidé dès que le serveur annonce une révocation ou un changement
    ;
-   inutilisable pour ouvrir une session d'un autre employé ;
-   protégé contre la modification triviale.

Un rôle ou une permission envoyé par le client n'est jamais une preuve
d'autorisation. Le serveur revérifie toute opération reçue.

## 11.6 Protection de SQLite et des sauvegardes

Le cahier des charges laisse le choix du chiffrement à valider. Les
agents doivent auditer les options compatibles avec les plateformes
ciblées.

Exigences :

-   permissions de fichiers restrictives ;
-   répertoires non accessibles aux autres comptes locaux ;
-   sauvegardes protégées comme la base ;
-   clés de chiffrement hors du dépôt et hors du fichier SQLite ;
-   ne pas embarquer une clé maîtresse identique dans tous les clients ;
-   rotation/récupération des clés documentée ;
-   ne pas prétendre qu'un chiffrement protège contre un administrateur
    local malveillant ayant accès à une session déverrouillée ;
-   utiliser une bibliothèque éprouvée si chiffrement applicatif ou
    SQLite chiffré retenu ;
-   tester la restauration avec chiffrement activé.

Ne pas inventer une solution cryptographique maison. Le choix du
mécanisme et de la gestion des clés doit faire l'objet d'une décision
validée.

## 11.7 HTTPS et API

-   HTTPS obligatoire en production.
-   Vérifier les certificats TLS ; ne jamais désactiver la validation
    TLS en production.
-   Ne pas accepter de certificats arbitraires ou auto-signés sans
    mécanisme explicite de confiance.
-   Appliquer des délais d'attente réseau.
-   Limiter la taille des payloads et lots.
-   Valider strictement les entrées côté serveur.
-   Limiter les tentatives d'authentification et les abus de
    synchronisation.
-   Contrôler les permissions pour chaque opération, pas seulement à la
    connexion.
-   Protéger les endpoints contre les accès inter-tenant.
-   Ne pas exposer les identifiants PostgreSQL.

## 11.8 Journaux et données personnelles

Les logs peuvent contenir des identifiants techniques, mais jamais :

-   mot de passe ;
-   hash de mot de passe ;
-   access token ou refresh token ;
-   clé entreprise complète ;
-   secret de chiffrement ;
-   chaîne de connexion PostgreSQL ;
-   payload complet de facture/paiement si non nécessaire ;
-   données personnelles non nécessaires au diagnostic.

Prévoir masquage, rotation et durée de conservation des logs. Les
diagnostics envoyés au support doivent être expurgés.

------------------------------------------------------------------------

# 12. Isolation multi-tenant

L'isolation est une exigence critique.

-   Le tenant est déterminé par le contexte d'authentification et le
    registre central, pas par une valeur librement choisie par le
    client.
-   La connexion PostgreSQL utilisée par l'API doit être celle du tenant
    validé.
-   Toutes les requêtes, opérations Outbox et changements Inbox doivent
    être liés au bon tenant.
-   Les contraintes et requêtes doivent éviter les références croisées
    entre tenants.
-   Un curseur de synchronisation d'un tenant ne doit pas fonctionner
    sur un autre.
-   Les caches doivent inclure le tenant dans leur clé.
-   Les journaux doivent identifier le tenant sans révéler les secrets.
-   Tester systématiquement deux tenants A et B : aucun échange de
    données n'est permis.

Le client ne doit jamais pouvoir changer le `tenant_id` d'une opération
pour l'appliquer à une autre entreprise.

------------------------------------------------------------------------

# 13. Interface PySide6

L'interface doit rendre l'état compréhensible sans exposer les détails
techniques.

États recommandés :

-   **Connecté --- synchronisé**
-   **Synchronisation en cours**
-   **Hors connexion**
-   **X opérations en attente**
-   **Conflit à résoudre**
-   **Synchronisation refusée**
-   **Session expirée**
-   **Poste révoqué**
-   **Mise à jour de la base locale nécessaire**

Comportement :

-   Afficher la dernière synchronisation réussie.
-   Afficher le nombre d'opérations en attente.
-   Montrer les erreurs utiles et une action possible.
-   Ne pas afficher de stack trace à l'utilisateur.
-   Ne pas bloquer l'interface pendant un appel réseau.
-   Exécuter la synchronisation dans un worker/service asynchrone adapté
    à PySide6.
-   Éviter deux synchronisations concurrentes sur la même base.
-   Permettre une relance manuelle si approprié.
-   Ne pas laisser croire qu'une opération est enregistrée sur le
    serveur tant qu'elle est seulement locale.

Une opération enregistrée localement peut être confirmée à l'utilisateur
comme « enregistrée sur cet ordinateur --- en attente de synchronisation
», pas comme « synchronisée ».

------------------------------------------------------------------------

# 14. Résilience, reprises et pannes

Tester et traiter :

-   coupure Internet avant l'envoi ;
-   coupure pendant l'envoi ;
-   serveur qui applique l'opération mais réponse perdue ;
-   arrêt brutal de l'application ;
-   redémarrage du poste ;
-   arrêt pendant l'application d'un lot Inbox ;
-   disque plein ;
-   base SQLite verrouillée ou corrompue ;
-   expiration de session ;
-   révocation de machine ;
-   changement de version du schéma ;
-   changement de mot de passe ;
-   heure système incorrecte ;
-   serveur temporairement indisponible.

Règles :

-   aucune opération Outbox ne disparaît silencieusement ;
-   une reprise réutilise le même `operation_id` ;
-   un checkpoint ne progresse qu'après commit local ;
-   les erreurs temporaires sont réessayées avec délai ;
-   les erreurs définitives sont exposées clairement ;
-   une base corrompue déclenche une procédure de récupération, pas une
    réinitialisation automatique destructive ;
-   aucune migration locale ne supprime des données sans sauvegarde et
    stratégie de retour arrière.

------------------------------------------------------------------------

# 15. Migrations et compatibilité de schéma

-   Utiliser le système de migrations déjà présent dans le dépôt.
-   Distinguer les migrations PostgreSQL serveur des migrations SQLite
    locales.
-   Versionner le schéma local.
-   Vérifier la compatibilité API/payload.
-   Prévoir une migration additive lorsque possible.
-   Sauvegarder avant migration locale.
-   Tester migration depuis chaque version réellement supportée.
-   Ne jamais supposer que tous les postes seront mis à jour
    simultanément.
-   Prévoir une politique de versions minimales et une erreur explicite
    pour les clients trop anciens.
-   Ne jamais faire dépendre une mise à jour desktop de la suppression
    de données locales.

Les migrations serveur et desktop doivent être coordonnées, mais ne
doivent pas être confondues.

------------------------------------------------------------------------

# 16. Sauvegarde et restauration locale

La sauvegarde locale doit préserver :

-   données métier non synchronisées ;
-   Outbox ;
-   Inbox nécessaire ;
-   checkpoints ;
-   état de l'appareil ;
-   informations de version nécessaires à la reprise.

Règles :

-   sauvegarde cohérente avec WAL ;
-   chiffrement/protection selon la décision retenue ;
-   rotation des sauvegardes ;
-   contrôle de l'espace disque ;
-   test périodique de restauration ;
-   ne pas inclure de secrets non nécessaires ;
-   après restauration, vérifier l'identité du tenant et du poste ;
-   ne pas rejouer aveuglément une Outbox si l'état serveur est inconnu
    : utiliser l'idempotence ;
-   un poste réinstallé ou remplacé doit suivre une procédure
    d'enrôlement contrôlée.

------------------------------------------------------------------------

# 17. Tests obligatoires

Aucun Lot 9 ne peut être déclaré terminé sans preuves de tests.

## 17.1 Tests unitaires

-   création d'une opération Outbox ;
-   atomicité métier + Outbox ;
-   déduplication Inbox ;
-   validation de payload ;
-   transitions d'état Outbox ;
-   gestion des checkpoints ;
-   génération et validation des UUID ;
-   gestion des erreurs réseau ;
-   retry/backoff ;
-   comparaison de versions ;
-   détection de conflit ;
-   vérification de mot de passe ;
-   absence de mot de passe en clair dans SQLite et logs ;
-   protection des tokens ;
-   validation des permissions.

## 17.2 Tests d'intégration API + PostgreSQL + SQLite

-   push d'une opération valide ;
-   pull des changements distants ;
-   opération dupliquée ;
-   même clé d'idempotence avec payload différent ;
-   timeout après commit serveur ;
-   transaction serveur annulée ;
-   session expirée ;
-   utilisateur sans permission ;
-   machine révoquée ;
-   tenant incorrect ;
-   payload invalide ;
-   version API incompatible ;
-   lots partiellement valides selon le contrat retenu.

## 17.3 Tests multipostes

Scénario minimal :

1.  créer une entreprise de test ;
2.  enrôler deux postes A et B ;
3.  connecter un employé autorisé sur chaque poste ;
4.  synchroniser les deux postes ;
5.  créer un client sur A ;
6.  vérifier que B reçoit le client ;
7.  couper Internet sur A ;
8.  créer un ordre de lavage sur A si cette action est autorisée ;
9.  vérifier qu'il reste dans l'Outbox ;
10. reconnecter A ;
11. vérifier l'acceptation serveur ;
12. vérifier que B reçoit l'ordre ;
13. vérifier qu'aucun doublon n'est créé.

## 17.4 Tests de conflits

-   deux postes modifient la même fiche ;
-   deux postes changent une même transition d'ordre ;
-   deux postes tentent une action financière concurrente ;
-   une version ancienne tente d'écraser une version récente ;
-   un paiement est envoyé deux fois ;
-   un remboursement est rejoué ;
-   une facture validée est modifiée ;
-   une résolution de conflit est autorisée ou refusée selon le rôle.

Résultat attendu : aucune perte silencieuse, aucun doublon financier et
un état final auditable.

## 17.5 Tests de sécurité

-   connexion avec mauvais mot de passe ;
-   compte désactivé ;
-   tentative de brute force ;
-   session expirée ;
-   token révoqué ;
-   token absent ou malformé ;
-   accès au tenant B avec session du tenant A ;
-   modification du `tenant_id` dans le payload ;
-   utilisateur sans permission ;
-   machine révoquée ;
-   inspection des logs à la recherche de secrets ;
-   inspection de SQLite à la recherche de mots de passe en clair ;
-   contrôle des permissions de fichiers ;
-   validation TLS ;
-   payload trop grand ou malformé ;
-   rejeu d'une opération ;
-   tentative de réutiliser une clé d'idempotence avec un autre contenu.

## 17.6 Tests de non-régression

-   login employé existant ;
-   rôles et permissions ;
-   modules clients/véhicules ;
-   ordres de lavage ;
-   facturation ;
-   caisse et finances ;
-   notifications ;
-   activation et vérification des machines ;
-   compatibilité des API historiques du portail ;
-   démarrage et mise à jour du desktop ;
-   fonctionnement Linux et Windows.

Chaque résultat doit mentionner la commande exécutée, l'environnement,
le nombre de tests et les échecs éventuels. Ne jamais écrire « tous les
tests passent » sans sortie réelle.

------------------------------------------------------------------------

# 18. Critères d'acceptation du Lot 9

Le Lot 9 est accepté uniquement si :

-   chaque ordinateur possède sa propre base SQLite ;
-   aucun fichier SQLite n'est partagé sur le réseau ;
-   les clients ne se connectent jamais directement à PostgreSQL ;
-   les opérations locales et Outbox sont atomiques ;
-   les opérations en attente survivent à un redémarrage ;
-   la synchronisation push/pull fonctionne ;
-   les changements d'un poste sont reçus par les autres postes
    autorisés ;
-   l'idempotence empêche les doublons après timeout/rejeu ;
-   les conflits sont détectés ;
-   aucun écrasement global « dernier enregistrement gagne » n'est
    utilisé pour les données financières ;
-   les opérations financières sont auditées et corrigées par opérations
    métier adaptées ;
-   les autorisations sont revérifiées côté serveur ;
-   l'isolation tenant est démontrée par tests ;
-   aucun mot de passe n'est stocké en clair ;
-   les secrets ne sont pas exposés dans les logs ;
-   les tokens sont stockés de façon protégée ;
-   le comportement hors ligne et les limites sont documentés ;
-   les erreurs sont compréhensibles dans l'interface ;
-   les migrations locales et serveur sont testées ;
-   sauvegarde et restauration ont été testées ;
-   les tests Linux et Windows requis sont exécutés ;
-   les API existantes restent compatibles ou sont versionnées ;
-   les questions ouvertes sont explicitement listées et non décidées
    arbitrairement.

------------------------------------------------------------------------

# 19. Décisions qui doivent être validées avant finalisation

Les documents de référence laissent ces sujets ouverts. Les agents
doivent produire des propositions, pas prendre une décision silencieuse
:

1.  Durée maximale hors ligne après expiration ou révocation.
2.  Chiffrement SQLite retenu et gestion/récupération des clés.
3.  Durée des access tokens et refresh tokens.
4.  Durée de validité du cache des permissions hors ligne.
5.  Liste finale des opérations autorisées hors ligne par rôle.
6.  Politique de conflit détaillée par entité métier.
7.  Stratégie de reprise après perte ou remplacement d'un ordinateur.
8.  Règles de sauvegarde, rétention et restauration.
9.  Versions minimales desktop/API supportées.
10. Longueur minimale et politique finale de mot de passe, compatibles
    avec le système existant.

Toute décision qui touche les factures, paiements, remboursements,
caisse, commissions ou règles fiscales doit être validée par le
responsable produit avant implémentation.

------------------------------------------------------------------------

# 20. Livrables attendus des agents

À la fin du travail, fournir :

1.  `LOT9_AUDIT.md` --- audit initial du dépôt.
2.  `LOT9_ARCHITECTURE.md` --- architecture réellement retenue et flux.
3.  `LOT9_API_CONTRACT.md` --- contrat exact des endpoints et payloads.
4.  `LOT9_SECURITY.md` --- modèle de menace, mots de passe, tokens,
    SQLite, TLS, tenant.
5.  Migrations PostgreSQL et SQLite.
6.  Services Outbox/Inbox et synchronisation.
7.  Endpoints FastAPI.
8.  Intégration PySide6 et indicateurs d'état.
9.  Tests unitaires, intégration, multipostes, sécurité et
    non-régression.
10. `LOT9_TEST_REPORT.md` --- preuves des tests exécutés.
11. `LOT9_DECISIONS_OPEN.md` --- questions non résolues et décisions
    demandées.
12. Instructions de sauvegarde, restauration et diagnostic.

Les livrables documentaires ne doivent pas prétendre que les fonctions
sont terminées avant vérification du code et des tests.

------------------------------------------------------------------------

# 21. Plan d'exécution recommandé

## Phase A --- Audit et conception

-   Lire les documents de référence.
-   Explorer le dépôt.
-   Cartographier les modèles et flux actuels.
-   Identifier les mécanismes de login, permissions et stockage local.
-   Établir l'architecture minimale compatible.
-   Lister les décisions ouvertes.
-   Faire valider le plan.

**Condition de sortie :** audit et architecture approuvés. Aucun
changement destructif.

## Phase B --- Fondations SQLite

-   créer/adapter la base locale ;
-   mettre en place les migrations ;
-   implémenter les tables techniques ;
-   implémenter l'atomicité métier + Outbox ;
-   tester la reprise après crash.

**Condition de sortie :** tests locaux réussis et
sauvegarde/restauration démontrée.

## Phase C --- API et idempotence

-   concevoir le contrat push/pull ;
-   authentifier et autoriser côté serveur ;
-   implémenter le registre d'idempotence ;
-   appliquer les opérations transactionnellement ;
-   produire les changements serveur ;
-   tester les retries et timeouts.

**Condition de sortie :** aucun doublon après rejeu, isolation tenant
vérifiée.

## Phase D --- Inbox et multiposte

-   récupérer les changements ;
-   dédupliquer ;
-   appliquer transactionnellement ;
-   gérer les checkpoints ;
-   tester deux puis plusieurs postes.

**Condition de sortie :** les changements d'un poste arrivent
correctement aux autres.

## Phase E --- Conflits et finances

-   mettre en place les versions ;
-   classer les conflits par entité ;
-   protéger les opérations financières ;
-   implémenter les résolutions autorisées ;
-   faire revoir les règles par le responsable produit.

**Condition de sortie :** aucune perte silencieuse et audit complet.

## Phase F --- Hors ligne et sécurité

-   appliquer les permissions en cache limitées ;
-   gérer les expirations et révocations selon décisions validées ;
-   protéger mots de passe, tokens, SQLite et sauvegardes ;
-   tester pannes, pertes de poste et réinstallation.

**Condition de sortie :** revue sécurité approuvée et tests de panne
réussis.

## Phase G --- Interface, documentation et recette

-   afficher les états de synchronisation ;
-   fournir les actions de reprise utiles ;
-   tester Linux et Windows ;
-   exécuter la non-régression ;
-   rédiger le rapport de recette ;
-   obtenir la validation finale.

**Condition de sortie :** critères d'acceptation de la section 18 tous
démontrés.

------------------------------------------------------------------------

# 22. Prompt de démarrage à donner à OpenCode / ECC

``` text
Tu dois implémenter le LOT 9 de Berni-Wash Manager à partir de
LOT9_README.md, BERNI-WASH_MANAGER_CAHIER_DES_CHARGES_V3.md
et BERNI-WASH_MANAGER_README_CONTINUITE.md.

RÈGLES ABSOLUES :
1. Lis les trois documents intégralement.
2. Inspecte le dépôt réel avant toute modification.
3. Commence par LOT9_AUDIT.md et un plan d'intégration.
4. Ne code pas avant d'avoir identifié l'architecture existante,
   les modèles, les migrations, les API, le login et les permissions.
5. Préserve les données, les prototypes utiles et les API publiées.
6. Travaille sur une branche et une base de test.
7. Ne touche jamais à la production.
8. Pas de suppression destructive ni de migration non sauvegardée.
9. Chaque opération locale et son événement Outbox doivent être atomiques.
10. Utilise une vraie idempotence serveur.
11. Implémente une synchronisation push/pull avec Inbox, Outbox et
    checkpoints transactionnels.
12. N'utilise jamais « dernier enregistrement gagne » pour les données
    financières.
13. Vérifie tenant, utilisateur, poste et permissions côté serveur.
14. Aucun mot de passe en clair, aucun secret dans les logs, aucun token
    en clair dans SQLite si un stockage sécurisé est disponible.
15. N'invente aucune règle financière ou durée hors ligne encore ouverte.
16. Fais tester Linux et Windows.
17. Ne prétends jamais qu'un test passe sans l'avoir exécuté.
18. Avance phase par phase et demande validation aux décisions structurantes.

Commence uniquement par l'audit. Présente les constats, les risques,
les fichiers concernés, les décisions nécessaires et le plan minimal.
Attends validation avant de modifier le code.
```

------------------------------------------------------------------------

# 23. Références et hiérarchie des exigences

En cas de contradiction :

1.  Les décisions validées du cahier des charges consolidé V3.0
    prévalent pour les exigences métier.
2.  Le README de continuité précise les décisions déjà prises et l'ordre
    de reprise.
3.  Ce document détaille une proposition d'implémentation du Lot 9.
4.  Le code réel et les migrations existantes doivent être inspectés
    avant de choisir les points d'intégration.
5.  Une recommandation technique de ce README ne devient pas une
    décision métier si elle est marquée comme ouverte ou à valider.

**Rappel final :** le Lot 9 est une évolution à construire. Ne déclarer
aucun élément livré sans implémentation vérifiée, tests exécutés et
validation.
