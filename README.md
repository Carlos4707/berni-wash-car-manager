# Berni-Wash Car Manager

Backend de gestion pour centres de lavage automobile, developed by BERNIWEGI TECHNOLOGY.

> **Projet en cours de développement — ne pas utiliser en production.**
> L'API FastAPI et les lots 1 à 8 sont implémentés et testés. L'application graphique,
> les rapports avancés, les notifications et le mode hors ligne ne sont pas encore
> livrés. Voir [État du développement](#état-du-développement).

[![Statut](https://img.shields.io/badge/statut-en%20d%C3%A9veloppement-orange)](https://github.com/Carlos4707/berni-wash-car-manager)
[![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![SQLAlchemy](https://img.shields.io/badge/ORM-SQLAlchemy-D71F00)](https://www.sqlalchemy.org/)
[![Alembic](https://img.shields.io/badge/Migrations-Alembic-6BA81E)](https://alembic.sqlalchemy.org/)

[Présentation](#1.Présentation)  [Architecture](2.Architecture)  [Fonctionnalités](#3.Fonctionnalités)  [Installation](#4.Installation)  [État du développement](5.Etat-du-développement)  [Feuille de route](#6.Feuille-de-route)

## Présentation

Berni-Wash Car Manager est un outil de gestion destiné aux centres de lavage automobile.
Il couvre les besoins courants d'un centre : clients et véhicules, prestations et tarifs,
ordres de lavage, facturation, caisse et commissions des laveurs.

Le projet est conçu comme une plateforme SaaS multi-entreprises : chaque entreprise
dispose de sa propre base PostgreSQL et plusieurs postes peuvent travailler sur les
mêmes données. L'accès et les permissions sont contrôlés côté serveur.

À ce stade, le dépôt contient l'API et les règles métier correspondant aux lots 1 à 8.
Le client desktop et le mode hors ligne ne sont pas encore implémentés.

## Pourquoi ce projet

Un centre de lavage doit suivre bien plus que le nettoyage d'un véhicule : identifier
les clients et leurs véhicules, connaître les tarifs, enregistrer les arrivées, suivre
l'avancement des lavages, affecter les tâches, contrôler la remise des véhicules,
conserver un historique et protéger les données de chaque entreprise.

Le projet réunit progressivement ces besoins dans un seul outil.

## À qui s'adresse le logiciel

- Propriétaires de centres : vue structurée de l'activité.
- Gérants : organisation des équipes et suivi des ordres.
- Caissiers et comptables : facturation et suivi financier.
- Laveurs : connaissance des véhicules et des tâches attribuées.
- Développeurs : contribution à une base Python modulaire.

## Fonctionnalités

La distinction est faite entre ce qui est dans le dépôt et ce qui reste à construire.

### Entreprises et isolation des données

Le backend comprend un registre central des entreprises, la génération de clés
entreprise, le provisionnement d'une base dédiée, l'activation des machines et le
contrôle du nombre de postes autorisés.

Quotas prévus au niveau du forfait :

| Forfait | Machines |
|---|---:|
| Basic | 1 |
| Standard | 3 |
| Pro | 5 |
| Enterprise | Selon contrat |

La clé entreprise rattache une installation à une entreprise ; elle ne remplace pas
les identifiants individuels des employés.

### Employés et accès

Compte administrateur initial, création et authentification des employés, hachage
Argon2id, jetons JWT, rôles et permissions vérifiés côté serveur, journal d'audit.

Rôles prévus : administrateur, gérant, caissier, laveur, superviseur, comptable.
Les droits effectifs dépendent des permissions attribuées.

### Clients et véhicules

Enregistrement de clients particuliers ou professionnels, recherche, association de
plusieurs véhicules, suivi de la plaque, de la marque, du modèle, de la catégorie et de
la couleur, changement de propriétaire et historique des propriétaires.

### Catalogue et tarifs

Catégories de véhicules, prestations avec description et durée indicative, tarifs par
catégorie et gestion des devises. L'entreprise configure son catalogue : lavage
extérieur, lavage intérieur, lavage complet, nettoyage des sièges, nettoyage moteur,
detailing, etc. Aucun catalogue commercial n'est préchargé.

### Ordres de lavage

Création et consultation des ordres, lignes de prestation avec prix figé à la création,
affectation de plusieurs employés, historique des états, ticket de dépôt, code de
remise à usage unique vérifié avant la remise du véhicule, annulation motivée.

Les transitions sont contrôlées par le backend :

```mermaid
flowchart TD
    A["Arrivée du véhicule"] --> B["Enregistrement de l'ordre"]
    B --> C["En attente"]
    C --> D["Lavage en cours"]
    D --> E["Contrôle qualité"]
    E --> F["Prêt à récupérer"]
    F --> G["Vérification du code de remise"]
    G --> H["Véhicule remis au client"]
    B -.-> X["Annulation motivée"]
    C -.-> X
    D -.-> X
```

### Facturation, caisse et commissions (lots 5 et 6)

Factures avec prix et taxes figés, validation explicite séparée de la réalisation du
lavage, immutabilité des factures validées, paiements complets ou partiels, acomptes,
reçus, avoirs, remboursements, sessions de caisse, dépenses, comptage, écarts et
rapports groupés par devise.

Le lot 6 ajoute les commissions des laveurs : règles de taux hiérarchiques
(service + laveur, puis individuel, puis général), calcul figé ligne par ligne sur la
base TTC après remise d'un ordre remis, cycle
`CALCULEE → A_APPROUVER → APPROUVEE → PAYEE`, annulation et ajustement avec motif,
idempotence, journalisation, contrôle de devise et rapport minimal par laveur.

Le lot 7 ajoute les paiements d'abonnement : webhooks AvadaPay signés en HMAC et
idempotents, paiements manuels, renouvellement indépendant par achat, consentement
explicite pour l'automatique, réconciliation par devise, avertissement en cas de
capacité dépassée (sans révocation de poste) et partage des commissions par rôle/tâche.

Le lot 8 ajoute l'internationalisation : catalogues en français, anglais, kiswahili
et kirundi avec repli sur le français, servis au client par l'API (le client
n'embarque aucun fichier de traduction et remplit son cache local via le lot 9), trois
langues choisies par employé (interface, notifications, documents), devise
configurable par entreprise sans conversion rétroactive, et mises à jour vérifiées
par signature HMAC et somme de contrôle avec approbation de l'utilisateur (jamais
forcée).

Les bases de calcul et les règles ont été validées par l'éditeur : voir
[DECISION_COMMISSION.md](docs/DECISION_COMMISSION.md) et
[DECISION_LOT7.md](docs/DECISION_LOT7.md).
AvadaPay n'est pas connecté en production : les tests utilisent un secret injecté,
aucun appel réel n'est effectué.

Le lot 9 ajoute le moteur local et la synchronisation multiposte : une base SQLite
par poste (jamais partagée sur le réseau), une file d'attente durable dont les
opérations sont atomiques avec la modification métier, l'idempotence côté serveur,
le protocole push/pull avec checkpoints, la détection et la résolution des conflits
(serveur autorité sur les opérations financières, jamais « dernier enregistrement
gagne »), le mode hors ligne limité à 120 heures et le remplissage du cache i18n
sans embarquer de traductions côté client. L'interface PySide6 reste au lot 11.

### Pas encore livré

- Rapports financiers avancés et statistiques détaillées.
- Intégration AvadaPay en environnement sandbox avec de vraies clés.
- Relecture légale et financière des traductions (catalogues marqués `revue: false`).
- Notifications aux clients.
- Application desktop PySide6 (lot 11).
- Notifications clients et assistance centralisée.
- Mises à jour logicielles et assistance centralisée.

## Architecture

```mermaid
flowchart TB
    subgraph ENTREPRISES["Entreprises clientes"]
        PC1["Poste 1"]
        PC2["Poste 2"]
        PC3["Poste 3"]
        LOCAL1[("SQLite local - lot 9")]
        LOCAL2[("SQLite local - lot 9")]
        PC1 --- LOCAL1
        PC2 --- LOCAL2
    end

    API["API FastAPI<br/>Authentification - Permissions - Règles métier"]
    REG[("Registre central<br/>Entreprises - Clés - Machines")]
    subgraph TENANTS["Données isolées par entreprise"]
        DB1[("PostgreSQL<br/>Entreprise A")]
        DB2[("PostgreSQL<br/>Entreprise B")]
    end

    PC1 -->|"HTTPS / JWT"| API
    PC2 -->|"HTTPS / JWT"| API
    PC3 -->|"HTTPS / JWT"| API
    API --> REG
    REG --> DB1
    REG --> DB2
```

Le schéma montre l'architecture visée. Le moteur SQLite local et la synchronisation
sont implémentés côté API/client Python (lot 9) ; seule l'interface graphique PySide6
reste à construire (lot 11). Le registre et les bases PostgreSQL restent la source
centrale faisant autorité.

Chaque entreprise a sa propre base. Le registre permet au serveur de retrouver le tenant
de l'entreprise authentifiée. Les clients ne se connectent jamais directement aux bases.

```mermaid
sequenceDiagram
    participant P as Poste utilisateur
    participant A as API FastAPI
    participant R as Registre central
    participant T as Base de l'entreprise

    P->>A: Requête HTTPS + JWT
    A->>R: Identifier le tenant
    R-->>A: Informations du tenant
    A->>T: Opération autorisée
    T-->>A: Résultat
    A-->>P: Réponse API
```

Technologies utilisées : Python, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Pydantic,
Argon2id, JWT/PyJWT, Pytest et Ruff. PySide6 et SQLite sont prévus pour les étapes
ultérieures.

## Organisation du dépôt

```text
berni-wash-car-manager/
├── server/
│   ├── api/        # saas, employes, clients, catalogue, ordres,
│   │               # facturation, caisse, commissions, paiements, partage,
│   │               # i18n, mises_a_jour, deps
│   ├── core/       # database, tenant_db, security
│   ├── models/     # registre, tenant_base, finance, commission,
│   │               # paiement_abonnement, partage_commission,
│   │               # localisation, mise_a_jour
│   ├── i18n/       # catalogues fr/en/sw/rn et résolution avec repli
│   ├── schemas/    # ordre, facturation, caisse, commission, saas,
│   │               # i18n, mise_a_jour
│   ├── services/   # provisioning, activation, finance, commission,
│   │               # paiement_abonnement, partage_commission, mise_a_jour
│   ├── config.py
│   └── main.py
├── alembic/        # migrations
├── docs/           # cahier des charges, décisions, preuves TDD
├── scripts/        # migrer_tenants.py, empecher_veille.sh
├── tests/          # tests automatisés
├── client/         # futur client desktop
├── shared/
├── alembic.ini
├── pyproject.toml
├── requirements.txt
└── README.md
```

## État du développement

Le projet avance par lots.

| Lot | Contenu | État |
|---|---|---|
| 0 | Audit et architecture | Réalisé |
| 1 | Registre, entreprises, provisioning, machines | Implémenté |
| 2 | Employés, authentification, rôles, audit | Implémenté |
| 3 | Clients, véhicules, catalogue, tarifs | Implémenté |
| 4 | Ordres, affectations, états, remise | Implémenté |
| 5 | Facturation, caisse, finances | Implémenté |
| 6 | Commissions des laveurs et rapport minimal | Implémenté |
| 7 | Abonnements, extensions, paiements AvadaPay, partage | Implémenté |
| 8 | Internationalisation (devises, 4 langues, mises à jour) | Implémenté |
| 9 | SQLite locale et synchronisation | Implémenté (192 tests) |
| 10 | Assistance, supervision, sauvegardes | Implémenté (225 tests) |
| 11 | Recette finale et distributions Windows/Linux | Implémenté (247 tests, recette Windows à faire par le collègue) |

La suite de tests couvre 247 tests (lots 1 à 11) et `ruff check` ne signale aucune
erreur (dernière vérification : 2026-12-05). Les preuves TDD sont dans
[PLAN_LOT5_FINANCES.md](docs/PLAN_LOT5_FINANCES.md),
[PLAN_LOT6_COMMISSIONS.md](docs/PLAN_LOT6_COMMISSIONS.md),
[PLAN_LOT7_ABONNEMENTS_PAIEMENTS.md](docs/PLAN_LOT7_ABONNEMENTS_PAIEMENTS.md),
[PLAN_LOT8_I18N.md](docs/PLAN_LOT8_I18N.md),
[PLAN_LOT9_SQLITE_SYNC.md](docs/PLAN_LOT9_SQLITE_SYNC.md),
[PLAN_LOT10.md](docs/PLAN_LOT10.md) et
[PLAN_LOT11_GUI_DISTRIBUTIONS.md](docs/PLAN_LOT11_GUI_DISTRIBUTIONS.md).

**Lot 10 :** assistance centralisée (tickets, états, escalade), diagnostic support
expurgé (liste blanche, aucun secret), supervision lecture seule des tenants et
des pools, sauvegardes `pg_dump` par tenant avec restauration sur base de test
uniquement. Décisions gelées : [DECISION_LOT10.md](docs/DECISION_LOT10.md).

**Lot 11 :** GUI PySide6 (login, état de synchronisation, cache i18n servi via API,
support/diagnostic), session JWT en mémoire, correctifs du contrat de synchronisation,
packaging Linux et Windows. PySide6 figé en 6.12.1 (`requirements-gui.txt`).
Le build Windows et sa recette restent **à exécuter par le collègue sur son poste**
([LOT11_RECETTE_WINDOWS.md](docs/LOT11_RECETTE_WINDOWS.md)) : les tests locaux Linux
ne prouvent pas l'acceptation sur Windows. Décisions : [DECISION_LOT11.md](docs/DECISION_LOT11.md).

Points encore ouverts : intégration AvadaPay en sandbox, relecture des traductions,
rapports avancés, conversion de devises, notifications, client graphique PySide6 et
règles fiscales. Attention : les tests créent des bases PostgreSQL `tenant_*`
résiduelles ; un nettoyage manuel périodique est nécessaire (voir `CLAUDE.md` §5 et
`docs/LOT9_INCIDENT_POSTGRES.md`).

## Installation

Cette procédure concerne le backend API uniquement.

Prérequis : Python 3.10+, PostgreSQL, Git.

```bash
git clone https://github.com/Carlos4707/berni-wash-car-manager.git
cd berni-wash-car-manager
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Sous Windows PowerShell, remplacer l'activation par :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Créer la base centrale et un utilisateur dédié, en adaptant le mot de passe :

```sql
CREATE USER berniwash_app WITH PASSWORD 'REMPLACER_PAR_UN_SECRET_SOLIDE';
CREATE DATABASE berniwash_manager OWNER berniwash_app;
```

Le service doit aussi pouvoir créer les bases des entreprises. Les droits nécessaires
doivent être limités à ce qui est strictement requis.

Créer un fichier `.env` à la racine :

```dotenv
APP_NAME="Berni-Wash Manager"
APP_ENV=development
DEBUG=false

DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=berniwash_manager
DB_USER=berniwash_app
DB_PASSWORD=REMPLACER_PAR_LE_MOT_DE_PASSE_POSTGRESQL

SECRET_KEY=REMPLACER_PAR_UNE_CLE_ALEATOIRE_LONGUE
JWT_ALGORITHM=HS256
JWT_EXPIRATION_MINUTES=480

TENANT_DB_PREFIX=tenant_
```

Générer la clé secrète avec :

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Ne jamais publier le fichier `.env`, les mots de passe ou les clés.

Démarrer l'API :

```bash
python -m uvicorn server.main:app --reload
```

Points d'accès en développement :

| Ressource | Adresse |
|---|---|
| Santé | http://127.0.0.1:8000/health |
| Swagger | http://127.0.0.1:8000/docs |
| ReDoc | http://127.0.0.1:8000/redoc |

Ne pas exposer ce serveur de développement sur Internet.

## Tests et qualité

Les tests utilisent pytest, FastAPI TestClient et PostgreSQL. Préparer une base de
test isolée avant de les lancer.

```bash
pytest -v
ruff check .
```

La suite couvre le provisionnement, les quotas, l'isolation des tenants,
l'authentification, les rôles et permissions, les clients, les véhicules, le catalogue,
les ordres, la facturation, la caisse, les commissions, les webhooks signés, les
paiements, le partage, les traductions, les devises, les mises à jour et la sécurité
financière.

Ne jamais exécuter les tests sur une base contenant des données réelles : les fixtures
effectuent des opérations de nettoyage. Les bases `tenant_*` résiduelles doivent être
supprimées manuellement en développement.

## Sécurité

- Mots de passe hachés avec Argon2id.
- Authentification par JWT et permissions vérifiées côté serveur.
- Isolation des données par entreprise.
- Accès aux bases PostgreSQL réservé au backend.
- Validation des entrées et journalisation des événements.
- Secrets fournis par variables d'environnement.
- Migrations suivies avec Alembic.

Ces mécanismes ne remplacent pas un audit de sécurité complet avant la mise en
production.

## Feuille de route

1. ~~Assistance, supervision et sauvegardes (lot 10)~~ — livré.
2. Application desktop PySide6 utilisant l'API et les catalogues de traduction (lot 11).
3. Intégration AvadaPay en sandbox et paiements automatiques vérifiés.
4. Notifications aux clients et assistance centralisée.
5. Rapports avancés et rapprochements financiers.
6. Relecture légale et financière des traductions.
7. Sauvegardes, supervision, audit de sécurité et distributions Windows/Linux.

## Documentation

Le contexte persistant pour les sessions de développement est dans [CLAUDE.md](CLAUDE.md).

Documents de référence :

- [Cahier des charges V3](docs/BERNI-WASH_MANAGER_CAHIER_DES_CHARGES_V3.md)
- [Audit de l'existant](docs/AUDIT_DE_L_EXISTANT.md)
- [README de continuité](docs/BERNI-WASH_MANAGER_README_CONTINUITE.md)
- [Plan de corrections et lot 3](docs/PLAN_CORRECTIONS_ET_LOT3.md)
- [Preuve TDD du lot 5](docs/PLAN_LOT5_FINANCES.md)
- [Preuve TDD du lot 6](docs/PLAN_LOT6_COMMISSIONS.md)
- [Décisions du lot 7](docs/DECISION_LOT7.md)
- [Preuve TDD du lot 7](docs/PLAN_LOT7_ABONNEMENTS_PAIEMENTS.md)
- [Décisions du lot 8](docs/DECISION_LOT8.md)
- [Preuve TDD du lot 8](docs/PLAN_LOT8_I18N.md)
- [Cahier technique du lot 9](docs/LOT9_README_Berni_Wash_Manager.md)
- [Décisions du lot 9](docs/DECISION_LOT9.md)
- [Audit du lot 9](docs/LOT9_AUDIT.md)
- [Preuve TDD du lot 9](docs/PLAN_LOT9_SQLITE_SYNC.md)
- [Incident PostgreSQL résolu](docs/LOT9_INCIDENT_POSTGRES.md)
- [Décision sur la base des commissions](docs/DECISION_COMMISSION.md)

## Contribution

Les contributions et suggestions sont bienvenues.

1. Forker le dépôt et créer une branche dédiée.
2. Respecter l'architecture et les conventions existantes.
3. Ajouter ou mettre à jour les tests.
4. Vérifier le code avec `ruff check .`.
5. Ouvrir une Pull Request avec une description claire.

Toute modification touchant à l'isolation des entreprises, à l'authentification, aux
données financières ou aux migrations doit être accompagnée de tests.

## BERNIWEGI TECHNOLOGY

BERNIWEGI TECHNOLOGY développe des outils Python pour des usages professionnels et
quotidiens. Berni-Wash Car Manager est le produit consacré à la gestion des centres de
lavage automobile.

- Éditeur : BERNIWEGI TECHNOLOGY
- Dépôt : [github.com/Carlos4707/berni-wash-car-manager](https://github.com/Carlos4707/berni-wash-car-manager)
- Profil : [Carlos4707](https://github.com/Carlos4707)

## Licence

Aucune licence open source n'est déclarée. Les conditions de réutilisation, de
modification et de distribution doivent être précisées par l'éditeur avant toute
publication sous licence.
