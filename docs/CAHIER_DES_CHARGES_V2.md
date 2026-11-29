# BERNI-WASH MANAGER
## Cahier des charges fonctionnel et technique — V2.0

**Développeur :** BERNIWEGI TECHNOLOGY  
**Produit :** Berni-Wash Manager  
**Plateforme initiale :** Fedora Linux  
**Interface :** PySide6  
**Backend :** Python / FastAPI  
**Base de données centrale :** PostgreSQL  
**Stratégie :** Online d'abord, Offline avant publication.

---

# 1. VISION DU PRODUIT

Berni-Wash Manager est un logiciel commercial destiné aux entreprises de lavage automobile.

Plusieurs entreprises indépendantes doivent pouvoir utiliser le même logiciel, chacune avec ses propres données, son personnel, ses clients, ses véhicules, ses finances et sa personnalisation.

BERNIWEGI TECHNOLOGY est uniquement le développeur et l'éditeur du logiciel. Son identité ne doit pas être imposée aux entreprises clientes.

# 2. PERSONNALISATION DES ENTREPRISES

Chaque entreprise configure :
- Son nom commercial et sa raison sociale.
- Son propre logo et son slogan.
- Son adresse et ses coordonnées.
- Ses informations fiscales et commerciales.
- Sa devise.
- Ses paramètres de facturation et de fonctionnement.

Cette identité apparaît sur l'accueil, les factures, les reçus et les documents générés.

Chaque entreprise doit avoir une personnalisation indépendante.

# 3. COMPTES CLIENTS ET LICENCES

Une entreprise possède un compte client unique auprès de BERNIWEGI TECHNOLOGY.

Ce compte peut générer plusieurs clés de licence.

Règles :
- Une clé autorise un ordinateur.
- Chaque ordinateur possède un UUID ou identifiant matériel robuste.
- Une clé est liée à un seul ordinateur.
- Plusieurs clés peuvent appartenir au même compte client.
- Tous les postes activés sont rattachés à la même entreprise.
- Le système doit permettre de consulter les activations, les postes et leur état.
- Les transferts, révocations et remplacements de machines doivent être contrôlés.

Une simple vérification de la longueur d'une clé ne constitue pas une validation de licence.

# 4. ARCHITECTURE MULTI-ENTREPRISES ET MULTIPOSTES

Architecture cible :
- Application de bureau PySide6.
- Backend central FastAPI.
- Base de données PostgreSQL.
- Communication sécurisée HTTPS.
- Accès à la base exclusivement par l'API.
- Authentification et permissions contrôlées côté serveur.
- Isolation stricte des données par entreprise.

Plusieurs ordinateurs d'une même entreprise doivent pouvoir travailler simultanément sur les mêmes données.

Une entreprise ne doit jamais pouvoir consulter ou modifier les données d'une autre entreprise.

# 5. COMPTES EMPLOYÉS ET PERMISSIONS

Chaque employé possède son propre compte utilisateur dans la base de données de son entreprise.

Rôles initiaux :
- Propriétaire / Administrateur.
- Responsable / Gérant.
- Caissier.
- Laveur.
- Superviseur.
- Comptable.

Les permissions doivent être configurables : consultation, création, modification, validation, annulation, remboursement, exportation et administration.

Le propriétaire est l'administrateur principal et possède une visibilité complète sur les activités de son entreprise.

Les employés peuvent se connecter sur les postes autorisés de leur entreprise avec leurs propres identifiants.

Les mots de passe doivent être hachés avec un algorithme sécurisé. Les permissions sont vérifiées côté serveur.

# 6. SURVEILLANCE ET PRÉVENTION DES FRAUDES

Le propriétaire doit pouvoir consulter toutes les activités des employés et des postes.

Un journal d'audit doit enregistrer :
- L'utilisateur.
- L'entreprise.
- L'ordinateur utilisé.
- La date et l'heure.
- L'action réalisée.
- L'objet concerné.
- Les anciennes et nouvelles valeurs pertinentes.
- Le motif des annulations et remboursements.
- Le résultat de l'opération.

Les actions du propriétaire et des administrateurs sont également enregistrées.

Les employés ne peuvent pas effacer leurs propres traces.

Le journal doit être protégé contre les modifications et suppressions ordinaires, avec des mécanismes de détection d'altération.

Le propriétaire dispose de filtres par employé, ordinateur, date et type d'opération.

# 7. CLIENTS ET VÉHICULES

Gestion des clients particuliers et professionnels :
- Nom, téléphone, email et adresse.
- Recherche par nom, téléphone ou immatriculation.
- Plusieurs véhicules par propriétaire.
- Plaque, marque, modèle, catégorie, couleur et observations.
- Historique des lavages.
- Historique des propriétaires.

Les clients occasionnels doivent également être pris en charge.

# 8. PRESTATIONS ET TARIFS

L'administrateur peut créer, modifier et désactiver des prestations.

Exemples :
- Lavage extérieur.
- Lavage intérieur.
- Lavage complet.
- Nettoyage moteur.
- Nettoyage des sièges et tapis.
- Polissage.
- Cire et detailing.

Les tarifs peuvent varier selon la catégorie de véhicule.

Les prix appliqués à une vente doivent être conservés dans son historique, même si les tarifs changent ultérieurement.

# 9. ORDRES DE LAVAGE

Chaque visite crée un ordre de lavage unique.

États :
1. ARRIVÉ.
2. EN_ATTENTE.
3. EN_COURS.
4. CONTRÔLE_QUALITÉ.
5. PRÊT_À_RÉCUPÉRER.
6. REMIS.
7. ANNULÉ.

Chaque ordre contient :
- Le client et son véhicule.
- Les prestations et leurs prix.
- Les employés affectés.
- Les dates et heures.
- L'historique des changements d'état.

Plusieurs employés peuvent participer à un lavage.

Un ticket de dépôt doit pouvoir être imprimé.

La remise du véhicule peut être sécurisée par un code à usage unique.

# 10. FACTURATION ET PAIEMENTS

Fonctionnalités :
- Factures et tickets.
- Paiements complets et partiels.
- Acomptes et compléments.
- Espèces, mobile money, cartes et virements.
- Reçus.
- Soldes restant dus.
- Remboursements et avoirs autorisés.
- Historique des transactions.

Une facture validée ne doit jamais être effacée silencieusement.

Les numéros de facture doivent être uniques par entreprise et établissement.

Un lavage réalisé ne constitue pas automatiquement une recette encaissée : seuls les paiements confirmés alimentent les recettes encaissées.

# 11. CAISSE ET FINANCES

Gestion de caisse :
- Ouverture et fermeture de session.
- Fonds initial.
- Encaissements.
- Dépenses et justificatifs.
- Comptage réel.
- Comparaison avec le solde théorique.
- Justification des écarts.
- Rapports par période, employé et poste.

Gestion financière :
- Recettes.
- Dépenses.
- Remboursements.
- Soldes clients.
- Commissions des employés.
- Commissions dues, approuvées et payées.
- Rapports financiers.

La devise initiale proposée est le BIF, avec possibilité de configuration.

# 12. NOTIFICATIONS

Lorsque le lavage passe à l'état PRÊT_À_RÉCUPÉRER, le propriétaire du véhicule doit être averti.

Canaux initiaux :
- Notifications internes.
- Email lorsque configuré.

SMS et WhatsApp pourront être ajoutés ultérieurement.

L'envoi d'une notification ne doit pas bloquer le lavage. Les messages doivent être suivis et réessayés en cas d'échec.

# 13. ADMINISTRATION

Le propriétaire peut gérer :
- L'identité visuelle de l'entreprise.
- Les employés et permissions.
- Les prestations et tarifs.
- Les moyens de paiement.
- Les paramètres de caisse.
- Les informations de facturation.
- Les notifications.
- Les imprimantes.
- Les sauvegardes.
- Les rapports.
- Les postes connectés.
- Le journal d'activité.

# 14. ARCHITECTURE TECHNIQUE

**Client :** PySide6.  
**Serveur :** FastAPI.  
**Base centrale :** PostgreSQL.  
**ORM :** SQLAlchemy.  
**Migrations :** Alembic.  
**Communication :** API sécurisée HTTPS.  
**Services de fond :** notifications, emails, exports et sauvegardes.

Les clients ne doivent jamais accéder directement à PostgreSQL.

# 15. STRATÉGIE ONLINE PUIS OFFLINE

## Phase A — Online

Développer d'abord toutes les fonctionnalités avec connexion au serveur central :
- Entreprises et licences.
- Authentification et permissions.
- Clients et véhicules.
- Lavages.
- Facturation.
- Caisse et finances.
- Notifications.
- Administration et audit.

## Phase B — Offline

Après validation complète de la version Online, intégrer avant publication :
- Base de données locale.
- Fonctionnement temporaire sans Internet.
- File d'attente des opérations.
- Synchronisation au retour de la connexion.
- Détection des doublons.
- Résolution des conflits.
- Gestion sécurisée des licences hors ligne.

L'architecture initiale doit faciliter cette extension.

# 16. PLAN DE DÉVELOPPEMENT

**Lot 0 :** Audit et fondations du projet.  
**Lot 1 :** Serveur, entreprises, licences, utilisateurs et permissions.  
**Lot 2 :** Interface principale PySide6.  
**Lot 3 :** Clients, véhicules et prestations.  
**Lot 4 :** Ordres et suivi des lavages.  
**Lot 5 :** Facturation, caisse et finances.  
**Lot 6 :** Notifications, administration et surveillance.  
**Lot 7 :** Tests de sécurité et version Online.  
**Lot 8 :** Intégration et tests Offline.  
**Lot 9 :** Préparation des distributions Linux et Windows.

Chaque lot doit être testé et validé avant de passer au suivant.

# 17. CRITÈRES D'ACCEPTATION

- Les données de deux entreprises sont strictement isolées.
- Un compte client peut activer plusieurs ordinateurs avec des clés individuelles.
- Une licence ne peut pas être utilisée sur une autre machine.
- Plusieurs postes d'une entreprise partagent les mêmes données.
- Chaque employé possède son propre compte et ses permissions.
- Le propriétaire peut surveiller toutes les activités.
- Les opérations financières sont traçables.
- Les annulations et remboursements sont contrôlés.
- Les opérations simultanées conservent la cohérence des données.
- Le mode Offline est testé avant publication.

# 18. RÈGLES DE CONDUITE DU PROJET

- Ne jamais supprimer les anciens prototypes.
- Sauvegarder avant toute migration.
- Construire par modules.
- Tester les opérations financières sensibles.
- Vérifier les permissions côté serveur.
- Ne jamais mélanger les données des entreprises.
- Documenter les décisions techniques.
- Faire valider les grandes étapes par le propriétaire du projet.

---

**Document de référence : Berni-Wash Manager — Cahier des charges V2.0**  
**Développeur : BERNIWEGI TECHNOLOGY**
