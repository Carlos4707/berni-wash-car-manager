# BERNI-WASH MANAGER
## Audit technique de l'ancien projet

**Date :** 20 novembre 2026
**Sources :** Berni-Wash-Manager-source.zip
**État :** Audit statique initial

---

## 1. Inventaire des sources

L'archive contient 12 éléments :

- main.py
- main2.py
- main3.py
- config.json
- assets/logos/company_logo.png
- Berni-Wash-Manager_Cahier-des-charges-et-audit-initial.pdf
- app_media/photos/
- app_media/cvs/
- app_media/logos/

Aucune base de données SQLite, aucun requirements.txt, aucun script d'installation et aucun fichier de compilation ne sont présents dans l'archive.

## 2. Technologies observées

Les trois scripts Python utilisent :

- Python
- CustomTkinter
- SQLite
- Tkinter
- Pillow (utilisé directement dans main.py et optionnel dans main2.py)

Aucun backend FastAPI, aucune base PostgreSQL et aucune API réseau ne sont implémentés dans ces scripts.

## 3. Fonctionnalités présentes

Les trois versions comportent des éléments communs :

- Configuration générale.
- Types de véhicules.
- Catalogue de prestations.
- Gestion des rôles sous forme de catalogue.
- Fiches employés.
- Saisie des lavages.
- Caisse et mouvements.
- Tableau de bord.
- Historique d'activité.
- Paramètres d'apparence.
- Vérification locale de licence.

main.py contient également des fonctions d'interface et de configuration supplémentaires, notamment la gestion du logo, le plein écran et le réglage de la taille de police.

## 4. Structure SQLite observée

Les scripts déclarent les tables suivantes :

- config
- vehicule_types
- prestations
- roles
- employes
- lavages
- caisse_mouvements
- historique

Ces tables constituent une base de prototype local. Elles ne fournissent pas à elles seules une architecture multi-entreprises et multipostes.

## 5. Limites fonctionnelles

Les anciens scripts ne fournissent pas un cycle métier complet pour :

- Les comptes clients durables.
- Les fiches véhicules relationnelles.
- Les comptes de connexion individuels des employés.
- Les permissions granulaires vérifiées par serveur.
- Les ordres de lavage avec transitions complètes.
- Les factures et paiements partiels.
- Les remboursements contrôlés.
- Les sessions de caisse et clôtures structurées.
- Les notifications suivies.
- La séparation des données entre entreprises.
- La surveillance centralisée de tous les postes.

## 6. Risques de sécurité et de fiabilité

### Licence
L'identifiant machine des scripts repose sur le nom de la machine et le système. Ce n'est pas une identité matérielle robuste.

La validation locale d'une clé ne remplace pas une validation auprès d'un serveur de licences.

### Authentification
La configuration JSON contient un compte administrateur nommé admin et un hash SHA-256 non salé correspondant au mot de passe admin.

Ce mécanisme est insuffisant pour une application commerciale. Les futurs mots de passe devront être hachés avec un algorithme moderne adapté, par exemple Argon2id.

### Données financières
Le prototype ne sépare pas suffisamment l'enregistrement d'un lavage et la confirmation d'un paiement.

Les recettes encaissées devront provenir exclusivement des paiements confirmés.

### Traçabilité
L'ancien historique est trop limité pour assurer une surveillance anti-fraude complète.

Le futur journal d'audit devra identifier l'utilisateur, l'entreprise, le poste, l'action, la date, l'objet et les changements pertinents.

## 7. Architecture cible retenue

Le nouveau projet repartira sur une architecture séparée :

- Client desktop : PySide6.
- API centrale : FastAPI.
- Base de données : PostgreSQL.
- ORM : SQLAlchemy.
- Migrations : Alembic.
- Communication : HTTPS.
- Isolation stricte par entreprise.
- Authentification et permissions contrôlées côté serveur.

Les postes clients ne devront jamais accéder directement à PostgreSQL.

## 8. Stratégie de développement

Le développement commencera par la version Online.

Le mode Offline sera intégré après validation de la version Online et avant publication commerciale.

L'architecture devra néanmoins permettre l'ajout futur d'une base locale, d'une file d'attente et d'une synchronisation contrôlée.

## 9. Décision concernant l'ancien code

Les anciens scripts sont conservés comme références fonctionnelles.

Ils ne seront pas copiés aveuglément dans la nouvelle architecture.

Aucun ancien fichier ne doit être supprimé ou écrasé.

Les idées et règles métier utiles seront reprises après validation.

## 10. Limites de cet audit

Cet audit repose sur l'inspection statique des trois scripts, du fichier JSON et du PDF fourni.

Les programmes n'ont pas été exécutés dans cet audit.

La base SQLite historique n'était pas fournie. Le comportement réel de certaines fonctions et l'état d'éventuelles données locales restent donc à vérifier si nécessaire.

---

**Conclusion :** l'ancien projet constitue une base de prototype utile, mais le nouveau Berni-Wash Manager doit être construit sur une architecture professionnelle multi-entreprises, multipostes et sécurisée.
