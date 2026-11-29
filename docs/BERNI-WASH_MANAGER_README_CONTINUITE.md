# BERNI-WASH MANAGER — README de continuité

> Guide de reprise pour le propriétaire, les développeurs et une nouvelle conversation IA. Lire ce fichier et le cahier des charges V3.0 avant de proposer du code.

## 1. Vision
BERNIWEGI TECHNOLOGY édite plusieurs logiciels. Berni-Wash Manager est le SaaS du domaine du lavage automobile. Le compte entreprise BERNIWEGI est commercial ; les employés Berni-Wash sont des utilisateurs métier distincts créés dans la base de leur entreprise.

## 2. Décisions validées
- Une base PostgreSQL dédiée par entreprise, créée automatiquement lors de la création/provisionnement du compte entreprise.
- Nom de base technique généré, jamais le nom commercial.
- Clé entreprise pour rattacher les installations ; elle ne remplace pas l'authentification employé.
- FastAPI/HTTPS comme seul accès des clients aux bases PostgreSQL.
- SQLite locale sur chaque ordinateur ; chaque poste a sa propre copie de travail, pas de fichier partagé sur réseau.
- Synchronisation de toutes les machines avec la base centrale de la même entreprise.
- Le gérant peut utiliser le poste du comptable en ouvrant sa propre session et retrouve les données selon ses droits.
- Quotas : Basic 1 machine, Standard 3, Pro 5, Enterprise selon contrat.
- Forfait principal et plusieurs extensions cumulables ; chaque achat possède sa propre échéance.
- Paiement manuel par défaut ; automatique facultatif, avec consentement, configuré séparément pour chaque achat.
- Échec du paiement automatique : notification et possibilité de payer manuellement.
- Rappels J-7 et délai de grâce de cinq jours, hérités du portail V2, à appliquer à chaque droit.
- Compte commercial : propriétaire principal + utilisateurs délégués ; le propriétaire peut révoquer/supprimer un délégué et ne peut pas être supprimé par lui.
- E-mail et téléphone vérifiés du propriétaire.
- Profil central entreprise partagé entre les logiciels BERNIWEGI : nom, raison sociale, logo, slogan, adresse, contacts, données fiscales/commerciales.
- Paramètres métier Berni-Wash configurables par l'administrateur, sans modifier le schéma SQL.
- Commissions laveurs : taux général, taux individuel et taux par service (choix C). Priorité recommandée : spécifique service/laveur, puis individuel, puis général.
- Mises à jour de chaque logiciel avec approbation utilisateur, vérification cryptographique, notes de version et sauvegarde.
- Langues initiales : français, anglais, swahili, kirundi ; chaque employé choisit individuellement.
- Assistance multicanale : espace client, e-mail, téléphone, tout centralisé ; secrétaire/agent avec diagnostic limité, escalade vers technicien.

## 3. Ce qui existe déjà dans BERNIWEGI TECHNOLOGY V2
Le README du dépôt `Carlos4707/Berniwegi-Technology`, branche `Berniwegi-Technology`, décrit un portail Flask/SQLite avec comptes personnels/entreprise, clé entreprise, abonnements SaaS par projet, gestion des machines, paiements déclaratifs/manuels, rappels J-7, délai de grâce de cinq jours, tour de contrôle, audit et API SaaS :
- `POST /api/saas/activate`
- `POST /api/saas/verify`

Il documente aussi les API desktop historiques :
- `POST /api/desktop/login`
- `POST /api/desktop/lookup`
- `POST /api/desktop/activate`
- `POST /api/desktop/verify`
- `POST /api/verify_license`
- `GET /api/check_update`

**Important :** le README V2 dit que les paiements sont déclaratifs/manuels et qu'il n'existe pas d'intégration automatique de transfert/encaissement. Le paiement automatique est une évolution à construire, pas une fonction existante.

## 4. Évolutions à apporter au portail V2
1. Faire évoluer le modèle qui prévoit actuellement un abonnement par entreprise et par SaaS vers forfait principal + plusieurs extensions.
2. Relier la clé entreprise au tenant Berni-Wash, à sa base PostgreSQL et à ses machines.
3. Ajouter le provisioning automatisé et idempotent des bases.
4. Ajouter le profil central entreprise partagé entre produits.
5. Ajouter les utilisateurs délégués et leurs permissions.
6. Ajouter un prestataire de paiement automatique, consentement par achat, webhooks et réconciliation.
7. Ajouter le support multicanal, les agents, techniciens et diagnostics limités.
8. Ajouter un système de mises à jour signées et approuvées.
9. Préserver les contrats API desktop/SaaS, ou les versionner.
10. Migrer sans supprimer clés, abonnements, machines, paiements et journaux historiques.

## 5. Évolutions à construire pour Berni-Wash
- Client PySide6 et API FastAPI.
- Provisioning PostgreSQL par entreprise.
- Authentification employés, rôles et permissions.
- Profil central entreprise et cache local.
- Clients, véhicules, catégories, prestations, tarifs.
- Ordres de lavage et affectations.
- Facturation, paiements, caisse, dépenses, commissions.
- Notifications de fin de lavage.
- Journal d'audit.
- SQLite locale, outbox/inbox et synchronisation.
- Mises à jour approuvées.
- Traductions français/anglais/swahili/kirundi.
- Diagnostic support limité.

## 6. Questions ouvertes — ne pas inventer
1. Base de calcul des commissions : HT/TTC, avant/après remise, prestation réalisée ou paiement encaissé.
2. Conduite si une extension expire et que le nombre de machines dépasse la capacité restante.
3. Identifiant employé pour distinguer les homonymes.
4. Durée maximale hors ligne après expiration/révocation.
5. Prestataire de paiement automatique.
6. Règles fiscales et facturation selon les pays.
7. Chiffrement SQLite et gestion des clés.
8. Politique d'urgence pour mises à jour critiques.

## 7. Ordre de travail recommandé
1. Auditer le dépôt Berni-Wash réel : fichiers, architecture, dépendances, prototypes, schéma, tests.
2. Auditer le portail BERNIWEGI V2 : `init_db.py`, `api_saas.py`, `api_licence.py`, modèles, routes entreprise et tests.
3. Documenter les contrats API et la compatibilité avec les applications desktop déjà publiées.
4. Valider les questions ouvertes qui touchent les finances et l'identité.
5. Concevoir registre central et provisioning PostgreSQL.
6. Construire un premier parcours vertical : création entreprise → base → activation machine → login employé → opération → synchronisation.
7. Ajouter les modules métier et tests progressivement.
8. Ajouter abonnements/extensions et paiements.
9. Ajouter langues, mises à jour, assistance et mode hors ligne complet.
10. Tester sécurité, isolation, synchronisation, sauvegarde/restauration et distributions.

## 8. Message à copier dans une nouvelle conversation

> Nous travaillons sur Berni-Wash Manager, un SaaS de BERNIWEGI TECHNOLOGY. Lis d'abord `BERNI-WASH_MANAGER_README_CONTINUITE.md` et le cahier des charges V3.0. Le portail BERNIWEGI TECHNOLOGY V2 existe déjà en Flask/SQLite : ne le réécris pas et préserve ses API, clés, abonnements, paiements, historiques et règle de grâce de cinq jours. Berni-Wash doit utiliser FastAPI, PostgreSQL avec une base par entreprise et SQLite locale par poste avec synchronisation. Respecte les décisions validées et les questions encore ouvertes. Avant de coder, inspecte le dépôt réel, propose un plan minimal, travaille sur une copie et une base de test, sauvegarde avant migration, ne supprime rien et avance une étape à la fois. Ne prétends jamais qu'une fonction existe ou qu'un test passe sans l'avoir vérifié.

## 9. Discipline technique
- Inspecter le code avant modification.
- Travailler sur copie et base isolée.
- Ne jamais lancer l'initialisation contre la production.
- Migrations additives, sauvegardées et testées.
- Préserver les API des logiciels publiés.
- Ne jamais exposer secrets, mots de passe ou clés.
- Tester l'isolation entre deux tenants.
- Tester factures, paiements, commissions et synchronisations.
- Modifier le minimum nécessaire.
- Expliquer les commandes une par une en français clair.
- Valider les décisions structurantes avant implémentation.

**Fin du README de continuité.**
