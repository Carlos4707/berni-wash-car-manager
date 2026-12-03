<div align="center">

# BERNI-WASH CAR MANAGER

### La plateforme de gestion intelligente des centres de lavage automobile

**Un projet de BERNIWEGI TECHNOLOGY**

> ## 🚧 PROJET EN COURS DE DÉVELOPPEMENT
>
> **Ce logiciel n'est pas encore terminé.** Le backend (API FastAPI) et les lots 1 à 6
> sont implémentés et testés, mais l'application graphique, les rapports avancés, les
> notifications, le mode hors ligne et l'internationalisation ne sont pas encore livrés.
> **Ne l'utilisez pas en production.** Voir [l'état du développement](#-état-du-développement).

[![Statut](https://img.shields.io/badge/statut-en%20d%C3%A9veloppement-orange?style=for-the-badge)](https://github.com/Carlos4707/berni-wash-car-manager)
[![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![SQLAlchemy](https://img.shields.io/badge/ORM-SQLAlchemy-D71F00)](https://www.sqlalchemy.org/)
[![Alembic](https://img.shields.io/badge/Migrations-Alembic-6BA81E)](https://alembic.sqlalchemy.org/)
[![License](https://img.shields.io/badge/License-Not%20specified-lightgrey)](#licence)

**Centraliser. Organiser. Contrôler. Développer.**

[Présentation](#-présentation) •
[Architecture](#-architecture-technique) •
[Fonctionnalités](#-fonctionnalités) •
[Installation](#-installation-pour-les-développeurs) •
[Feuille de route](#-feuille-de-route)

</div>

---

## 📌 Présentation

**BERNI-WASH CAR MANAGER** est un logiciel de gestion destiné aux centres de lavage automobile. Il est développé par **BERNIWEGI TECHNOLOGY** pour aider les professionnels du lavage à organiser leurs opérations, suivre leurs clients et leurs véhicules, gérer les prestations et contrôler le travail effectué par leurs équipes.

Le projet est conçu comme une plateforme **SaaS multi-entreprises et multipostes** : plusieurs entreprises pourront utiliser le même service, chacune dans un environnement de données strictement séparé. Plusieurs ordinateurs d'une même entreprise pourront travailler sur les mêmes informations.

L'objectif est de faire évoluer la gestion quotidienne d'un centre de lavage vers un système centralisé, traçable, sécurisé et configurable.

> **État du projet :** 🚧 **en cours de développement — non prêt pour la production.** Le dépôt contient une API FastAPI, les briques métier des lots 1 à 6 (registre, employés, clients, catalogue, ordres de lavage, facturation, caisse et commissions des laveurs). L'application graphique desktop, les rapports avancés, les notifications et la synchronisation hors ligne font partie des étapes à venir. Voir [l'état réel des fonctionnalités](#-état-du-développement).

## 🎯 Pourquoi ce projet ?

Un centre de lavage doit gérer bien plus que le simple nettoyage d'un véhicule. Il doit notamment pouvoir :

- identifier ses clients et retrouver leurs véhicules ;
- connaître les prestations proposées et leurs tarifs ;
- enregistrer chaque véhicule à son arrivée ;
- suivre l'avancement de chaque lavage ;
- affecter les tâches aux employés ;
- contrôler la remise du véhicule à son propriétaire ;
- conserver un historique fiable des opérations ;
- protéger les données de chaque entreprise.

BERNI-WASH CAR MANAGER vise à réunir progressivement ces besoins dans un seul outil.

## 👥 À qui s'adresse le logiciel ?

- **Propriétaires de centres de lavage** : disposer d'une vue structurée de l'activité.
- **Gérants et responsables** : organiser les équipes et suivre les ordres de lavage.
- **Caissiers et comptables** : disposer, à terme, d'un suivi financier et d'une facturation centralisés.
- **Laveurs** : connaître les véhicules et les tâches qui leur sont attribués.
- **Développeurs** : contribuer à une architecture Python modulaire et documentée.

## ✨ Fonctionnalités

Les fonctionnalités sont présentées en distinguant ce qui est déjà implémenté dans le dépôt de ce qui reste à construire.

### 1. Gestion des entreprises et isolation des données

Le backend dispose d'un registre central des entreprises et d'un mécanisme de provisionnement de bases de données dédiées.

- Création et enregistrement d'une entreprise.
- Génération et gestion d'une clé entreprise.
- Provisionnement d'un espace de données dédié.
- Activation et vérification des ordinateurs.
- Contrôle du nombre de machines autorisées selon le forfait.
- Séparation des données entre les entreprises.

**Quotas prévus dans le modèle d'abonnement :**

| Forfait | Nombre de machines |
|---|---:|
| Basic | 1 |
| Standard | 3 |
| Pro | 5 |
| Enterprise | Selon contrat |

Une clé entreprise sert à rattacher une installation à une entreprise. Elle ne remplace pas les identifiants personnels d'un employé.

### 2. Gestion des employés et des accès

Le backend comprend les premières fonctions d'administration des employés et d'authentification.

- Création du compte administrateur initial.
- Création et authentification des employés.
- Hachage des mots de passe avec Argon2id.
- Authentification par jeton JWT.
- Rôles et permissions contrôlés côté serveur.
- Journalisation des événements d'audit.

Les rôles métier prévus comprennent notamment l'administrateur, le gérant, le caissier, le laveur, le superviseur et le comptable. Les droits effectifs dépendent de la configuration et des permissions attribuées.

### 3. Gestion des clients et des véhicules

Les premières routes API de ce module sont présentes.

- Enregistrement des clients particuliers et professionnels.
- Recherche de clients.
- Association de plusieurs véhicules à un client.
- Informations du véhicule : plaque, marque, modèle, catégorie et couleur.
- Changement de propriétaire d'un véhicule.
- Historique des propriétaires successifs.

### 4. Catalogue des prestations et tarifs

Le catalogue permet de structurer les services proposés par un centre de lavage.

- Catégories de véhicules.
- Création des prestations.
- Description et durée indicative des prestations.
- Tarifs associés aux prestations et aux catégories de véhicules.
- Gestion des devises dans les tarifs.

Exemples de prestations que l'entreprise pourra configurer : lavage extérieur, lavage intérieur, lavage complet, nettoyage des sièges, nettoyage moteur ou detailing. Ces exemples décrivent le domaine fonctionnel ; ils ne constituent pas un catalogue commercial préchargé garanti.

### 5. Ordres de lavage et suivi opérationnel

Le dépôt contient les premières fonctions API de gestion des ordres de lavage.

- Création et consultation des ordres.
- Association d'un client et d'un véhicule.
- Ajout de lignes de prestations et de prix.
- Conservation du prix appliqué au moment de la création de l'ordre.
- Affectation de plusieurs employés à un ordre.
- Historique des changements d'état.
- Ticket de dépôt.
- Code de remise à usage unique.
- Vérification du code avant la remise du véhicule.
- Annulation avec motif.

**Cycle opérationnel représenté :**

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

Les transitions sont contrôlées par le backend. Un ordre ne peut pas passer directement de l'arrivée à la remise sans suivre les étapes autorisées.

### 6. Modules prévus pour les prochaines étapes

Les éléments suivants appartiennent à la vision fonctionnelle du produit, mais ne doivent pas être considérés comme déjà livrés :

- Rapports financiers et statistiques d'activité avancés (le rapport minimal des commissions est livré).
- Partage/pro-rata des commissions entre plusieurs laveurs (décision produit à prendre avant le lot 7).
- Notifications au client lorsque son véhicule est prêt.
- Application desktop avec interface PySide6.
- Base SQLite locale sur chaque poste.
- Synchronisation des données entre les postes et le serveur.
- Mode de travail hors ligne et résolution des conflits.
- Interface multilingue : français, anglais, kiswahili et kirundi.
- Mises à jour logicielles avec vérification et approbation de l'utilisateur.
- Assistance et supervision centralisées.

---

## 🏗️ Architecture technique

Le projet sépare le serveur, les données, les modèles métier et le futur client desktop.

### Vue d'ensemble de l'architecture cible

```mermaid
flowchart TB
    subgraph ENTREPRISES["Entreprises clientes"]
        PC1["Poste 1"]
        PC2["Poste 2"]
        PC3["Poste 3"]
        LOCAL1[("SQLite local - futur")]
        LOCAL2[("SQLite local - futur")]
        PC1 --- LOCAL1
        PC2 --- LOCAL2
    end

    API["API centrale FastAPI<br/>Authentification - Permissions - Règles métier"]
    REG[("Registre central<br/>Entreprises - Clés - Machines - Abonnements")]
    subgraph TENANTS["Données métier isolées"]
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

**Important :** le schéma présente l'architecture visée. À ce stade, le client desktop et les bases SQLite locales avec leur mécanisme de synchronisation ne sont pas encore implémentés. Le backend et le registre PostgreSQL constituent la partie actuellement développée.

### Principe du multi-tenant

Chaque entreprise possède son propre espace de données. Le registre central permet au serveur de retrouver le tenant correspondant à l'entreprise authentifiée.

```mermaid
sequenceDiagram
    participant P as Poste utilisateur
    participant A as API FastAPI
    participant R as Registre central
    participant T as Base de l'entreprise

    P->>A: Requête HTTPS + JWT
    A->>R: Identifier le tenant
    R-->>A: Informations du tenant
    A->>T: Exécuter l'opération autorisée
    T-->>A: Résultat
    A-->>P: Réponse API
```

Les clients ne doivent jamais se connecter directement aux bases PostgreSQL. Les autorisations et l'accès aux données sont contrôlés par le serveur.

### Technologies utilisées

| Technologie | Rôle |
|---|---|
| Python | Langage principal |
| FastAPI | API HTTP et logique serveur |
| PostgreSQL | Stockage central |
| SQLAlchemy | Modélisation et accès aux données |
| Alembic | Migrations de schéma |
| Pydantic | Validation des données |
| Argon2id | Hachage des mots de passe |
| JWT / PyJWT | Authentification par jetons |
| PySide6 | Technologie prévue pour le client desktop |
| SQLite | Stockage local prévu pour le mode hors ligne |
| Pytest | Tests automatisés |
| Ruff | Vérification et qualité du code |

## 📂 Organisation du dépôt

```text
berni-wash-car-manager/
│
├── server/
│   ├── api/
│   │   ├── saas.py          # Entreprises et activation SaaS
│   │   ├── employes.py      # Employés et authentification
│   │   ├── clients.py       # Clients et véhicules
│   │   ├── catalogue.py     # Catégories, prestations et tarifs
│   │   ├── ordres.py        # Ordres de lavage
│   │   ├── facturation.py   # Factures, paiements, avoirs, remboursements
│   │   ├── caisse.py        # Sessions, mouvements, dépenses, rapports
│   │   ├── commissions.py   # Règles, calcul et cycle de vie (lot 6)
│   │   └── deps.py          # Dépendances et contrôle des accès
│   │
│   ├── core/
│   │   ├── database.py      # Connexion au registre central
│   │   ├── tenant_db.py     # Connexions aux bases des entreprises
│   │   └── security.py      # Fonctions de sécurité
│   │
│   ├── models/
│   │   ├── registre.py      # Modèles du registre central
│   │   ├── tenant_base.py   # Modèles métier des entreprises (lots 1-4)
│   │   ├── finance.py       # Facturation et caisse (lot 5)
│   │   └── commission.py    # Règles et commissions figées (lot 6)
│   │
│   ├── schemas/             # Schémas et validation Pydantic
│   │   ├── ordre.py         # Schémas des ordres (lot 4)
│   │   ├── facturation.py   # Schémas financiers (lot 5)
│   │   ├── caisse.py        # Schémas de caisse (lot 5)
│   │   └── commission.py    # Schémas des commissions (lot 6)
│   │
│   ├── services/            # Provisionnement, activation, règles financières
│   ├── config.py            # Configuration serveur
│   └── main.py              # Point d'entrée FastAPI
│
├── client/                  # Futur client desktop
├── shared/                  # Éléments communs
├── alembic/                 # Migrations de base de données
├── tests/                   # Tests automatisés
├── scripts/                 # Scripts d'administration
├── docs/                    # Cahier des charges et audits
├── alembic.ini
├── pyproject.toml
├── requirements.txt
└── README.md
```

## 🚦 État du développement

Le projet avance par lots afin de valider progressivement les fondations avant d'ajouter les modules financiers et la synchronisation.

| Lot | Contenu | État indiqué dans le dépôt |
|---|---|---|
| 0 | Audit et architecture | Réalisé |
| 1 | Registre, entreprises, provisioning, machines | Implémenté |
| 2 | Employés, authentification, rôles et audit | Implémenté |
| 3 | Clients, véhicules, catalogue et tarifs | Implémenté |
| 4 | Ordres, affectations, états et remise | Implémenté |
| 5 | Facturation, caisse, finances (commissions exclues) | Implémenté |
| 6 | Commissions des laveurs et rapport minimal | Implémenté |
| 7 | Abonnements, extensions et paiements avancés | À développer |
| 8 | Mises à jour et langues | À développer |
| 9 | SQLite locale et synchronisation | À développer |
| 10 | Assistance, supervision et sauvegardes | À développer |
| 11 | Recette finale et distributions Windows/Linux | À développer |

Le dépôt contient des tests automatisés pour les fondations, les employés, le catalogue, les ordres, la facturation, la caisse, les commissions et la sécurité financière. La suite couvre **120 tests (lots 1 à 6)** et le contrôle Ruff ne signale aucune erreur (dernière vérification : 2026-12-04). Le lot 5 ajoute explicitement : factures avec prix et taxes figés, transitions contrôlées, immutabilité des factures validées, paiements complets/partiels et acomptes, reçus, avoirs, remboursements, sessions de caisse, dépenses justifiées, comptage et écarts, rapports groupés par devise, journalisation et idempotence des opérations financières. Le lot 6 ajoute : règles de taux hiérarchiques, calcul figé et idempotent, cycle de vie complet, ajustements tracés, contrôle de devise et rapport minimal par laveur.

**Commissions (CDC V3 §7.4) :** la base de calcul est **validée par l'éditeur : TTC, après remise, sur prestation effectuée** (voir [décision](docs/DECISION_COMMISSION.md)). Le lot 6 implémente : règles de taux (hiérarchie service+laveur > individuel > général), calcul figé ligne par ligne, cycle `CALCULEE → A_APPROUVER → APPROUVEE → PAYEE`, annulation/ajustement avec motif, idempotence, journalisation, contrôle de devise, et rapport minimal par laveur et par devise. Le partage entre laveurs et le paiement effectif (AvadaPay) relèvent du lot 7.

### Points fonctionnels volontairement non présentés comme terminés

- Les commissions des laveurs sont calculées et suivies, mais le partage entre plusieurs laveurs affectés à un même ordre reste à arbitrer (lot 7).
- La facturation de base est livrée, mais la gestion financière complète (rapports avancés, conversion de devises) ne l'est pas encore.
- Les notifications client ne sont pas encore livrées.
- Le client graphique PySide6 et la synchronisation SQLite ne sont pas encore livrés.
- Les règles fiscales, les prestataires de paiement et certaines règles de fonctionnement hors ligne restent à définir.

---

## 💻 Installation pour les développeurs

> Cette procédure concerne le **backend API**. Elle ne permet pas encore d'installer une application desktop complète.

### Prérequis

- Python 3.10 ou supérieur (version compatible avec les dépendances du projet).
- PostgreSQL.
- Git.
- Un terminal.

### 1. Récupérer le projet

```bash
git clone https://github.com/Carlos4707/berni-wash-car-manager.git
cd berni-wash-car-manager
```

### 2. Créer un environnement virtuel

Linux / macOS :

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Installer les dépendances

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Préparer PostgreSQL

Créer une base centrale et un utilisateur dédié. Exemple à adapter à ton installation PostgreSQL :

```sql
CREATE USER berniwash_app WITH PASSWORD 'REMPLACER_PAR_UN_SECRET_SOLIDE';
CREATE DATABASE berniwash_manager OWNER berniwash_app;
```

Le service doit également pouvoir créer et gérer les bases dédiées aux entreprises. Les droits PostgreSQL nécessaires au provisionnement doivent être configurés de façon sécurisée pour l'environnement choisi.

### 5. Configurer les variables d'environnement

Créer un fichier `.env` à la racine du projet :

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

Générer une clé secrète avec Python :

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Utiliser une valeur différente et robuste pour le mot de passe PostgreSQL. Ne jamais publier le fichier `.env`, les mots de passe ou les clés dans GitHub.

### 6. Démarrer l'API

Depuis la racine du projet :

```bash
python -m uvicorn server.main:app --reload
```

Lorsque le serveur démarre correctement, les points d'accès de développement sont :

| Ressource | Adresse |
|---|---|
| Vérification de santé | http://127.0.0.1:8000/health |
| Documentation Swagger | http://127.0.0.1:8000/docs |
| Documentation ReDoc | http://127.0.0.1:8000/redoc |

Ne pas exposer directement ce serveur de développement sur Internet. Une configuration de production doit notamment prévoir HTTPS, la gestion des secrets, les sauvegardes, les permissions PostgreSQL et une politique de journalisation adaptée.

## 🧪 Tests et qualité du code

Les tests se trouvent dans le dossier `tests/`.

Ils utilisent notamment `pytest`, `FastAPI TestClient` et PostgreSQL. Préparer une base de test isolée et configurer les variables d'environnement avant de les lancer.

Exécuter la suite :

```bash
pytest -v
```

Vérifier le code avec Ruff :

```bash
ruff check .
```

Les tests couvrent notamment :

- le provisionnement des entreprises ;
- l'activation des machines et les quotas ;
- l'isolation des tenants ;
- la création et l'authentification des employés ;
- les rôles, permissions et contrôles JWT ;
- les clients, les véhicules et le catalogue ;
- les ordres de lavage, les transitions et la remise du véhicule.

Ne jamais exécuter les tests sur une base contenant des données réelles : certaines fixtures effectuent des opérations de nettoyage.

## 🔐 Sécurité et protection des données

La sécurité est un principe central du projet.

- Mots de passe hachés avec Argon2id.
- Authentification des employés par JWT.
- Vérification des permissions côté serveur.
- Isolation des données par entreprise.
- Accès aux bases PostgreSQL réservé au backend.
- Validation des données reçues par l'API.
- Journalisation des événements importants.
- Secrets configurés par variables d'environnement.
- Migrations de schéma suivies avec Alembic.

La sécurité doit continuer à être renforcée et testée avant toute mise en production. La présence d'un mécanisme de sécurité dans le code ne remplace pas un audit complet ni une configuration correcte du serveur.

## 🗺️ Feuille de route

Les prochaines étapes visent à compléter le cycle de gestion d'un centre de lavage :

1. **Lot 7 — Abonnements et paiements avancés** : partage des commissions entre laveurs et intégration de prestataires (AvadaPay recommandé).
2. **Rapports avancés** : statistiques d'activité et rapprochements financiers détaillés.
3. **Notifications** : informer les clients lorsque leur véhicule est prêt.
5. **Application desktop** : interface PySide6 pour les utilisateurs du centre.
6. **Mode hors ligne** : stockage SQLite local et synchronisation contrôlée.
7. **Internationalisation** : français, anglais, kiswahili et kirundi.
8. **Mises à jour** : téléchargement vérifié, notes de version et approbation de l'utilisateur.
9. **Déploiement** : sauvegardes, supervision, tests de sécurité et distributions Windows/Linux.

## 📚 Documentation du projet

Le contexte persistant pour les sessions de développement est dans [`CLAUDE.md`](CLAUDE.md).

Les documents de référence sont disponibles dans ce dossier [`docs/`](docs/) :

- [Cahier des charges consolidé V3.0](docs/BERNI-WASH_MANAGER_CAHIER_DES_CHARGES_V3.md)
- [Audit de l'ancien projet](AUDIT_DE_L_EXISTANT.md)
- [README de continuité](BERNI-WASH_MANAGER_README_CONTINUITE.md)
- [Plan de corrections et développement](PLAN_CORRECTIONS_ET_LOT3.md)
- [Plan et preuve TDD du lot 5](docs/PLAN_LOT5_FINANCES.md)
- [Plan et preuve TDD du lot 6](docs/PLAN_LOT6_COMMISSIONS.md)
- [Décision — base de calcul des commissions](docs/DECISION_COMMISSION.md)

Ces documents détaillent les décisions d'architecture, les règles métier, les fonctionnalités attendues et les étapes de développement.

## 🤝 Contribution

Les contributions et suggestions sont les bienvenues.

Pour proposer une évolution :

1. Forker le dépôt.
2. Créer une branche dédiée à la modification.
3. Respecter l'architecture et les conventions existantes.
4. Ajouter ou mettre à jour les tests.
5. Vérifier le code avec `ruff check .`.
6. Ouvrir une Pull Request avec une description claire du changement.

Toute modification touchant à l'isolation des entreprises, à l'authentification, aux données financières ou aux migrations doit être accompagnée de tests adaptés.

## 🏢 À propos de BERNIWEGI TECHNOLOGY

**BERNIWEGI TECHNOLOGY** est une initiative de développement logiciel orientée vers la création de solutions Python utiles aux activités professionnelles et à la vie quotidienne.

BERNI-WASH CAR MANAGER est le produit consacré à la gestion des centres de lavage automobile.

- **Éditeur :** BERNIWEGI TECHNOLOGY
- **Dépôt :** [github.com/Carlos4707/berni-wash-car-manager](https://github.com/Carlos4707/berni-wash-car-manager)
- **Profil GitHub :** [Carlos4707](https://github.com/Carlos4707)

## 📄 Licence

Aucune licence open source n'est actuellement déclarée dans le dépôt. Les conditions de réutilisation, de modification et de distribution devront être précisées par l'éditeur avant toute publication sous licence.

---

<div align="center">

**BERNI-WASH CAR MANAGER**

*Une gestion mieux organisée. Des opérations mieux suivies. Des entreprises mieux outillées.*

Développé avec soin par **BERNIWEGI TECHNOLOGY**.

</div>
