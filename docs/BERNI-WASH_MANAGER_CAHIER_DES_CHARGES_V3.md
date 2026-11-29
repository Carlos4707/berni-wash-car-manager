# BERNI-WASH MANAGER
## Cahier des charges fonctionnel et technique — Version consolidée 3.0

**Éditeur :** BERNIWEGI TECHNOLOGY  
**Produit :** Berni-Wash Manager  
**Domaine :** gestion des entreprises de lavage automobile  
**Client desktop :** Python / PySide6  
**API métier :** Python / FastAPI  
**Base centrale métier :** PostgreSQL, une base dédiée par entreprise  
**Base locale :** SQLite sur chaque ordinateur  
**Langues initiales :** français, anglais, swahili (Kiswahili), kirundi (Ikirundi)  
**Statut :** spécification consolidée à partir du cahier V2.0 et des décisions validées. Les fonctions nouvelles sont des exigences à construire, pas des fonctions réputées déjà livrées.

---

## 0. Objet et vocabulaire

BERNIWEGI TECHNOLOGY est l'éditeur de plusieurs produits logiciels. Berni-Wash Manager est le produit spécialisé dans le lavage automobile.

- **Compte entreprise BERNIWEGI TECHNOLOGY :** compte commercial central qui détient l'entreprise cliente, sa clé, ses abonnements, extensions, paiements et utilisateurs délégués.
- **Clé entreprise :** secret/identifiant permettant d'associer une installation au compte et au tenant. Elle ne remplace jamais l'authentification d'un employé.
- **Tenant :** périmètre d'une entreprise cliente.
- **Base centrale :** base PostgreSQL dédiée à cette entreprise.
- **Machine :** ordinateur activé pour le produit.
- **Employé :** compte métier créé dans l'environnement Berni-Wash de l'entreprise.
- **Extension :** achat qui ajoute de la capacité machine et possède sa propre échéance.
- **Profil central entreprise :** identité commune réutilisable par les produits BERNIWEGI TECHNOLOGY.

## 1. Vision et principes

Plusieurs entreprises indépendantes utilisent le même SaaS, chacune avec ses données, son personnel, ses clients, ses véhicules, ses tarifs, ses factures, ses finances et sa personnalisation.

Objectifs :
1. gérer l'activité opérationnelle d'un centre de lavage ;
2. partager les mêmes données entre plusieurs ordinateurs d'une entreprise ;
3. fonctionner temporairement sans Internet ;
4. isoler strictement les entreprises ;
5. laisser chaque entreprise configurer ses règles métier sans modifier le code ;
6. réutiliser les services communs de BERNIWEGI TECHNOLOGY ;
7. préserver la compatibilité avec les clients et API déjà publiés.

## 2. Architecture générale

### 2.1 Composants

- **Portail BERNIWEGI TECHNOLOGY V2 :** Flask/SQLite, comptes, entreprises, clés, abonnements SaaS, paiements déclaratifs, administration et API existantes.
- **Services centraux communs à construire/étendre :** registre des entreprises et clés, provisioning des bases, profil central, abonnements/extensions, machines, mises à jour et assistance.
- **API Berni-Wash :** FastAPI, authentification, autorisations, règles métier et synchronisation.
- **Client desktop :** PySide6.
- **Stockage central métier :** PostgreSQL, une base dédiée par entreprise.
- **Stockage local :** SQLite sur chaque ordinateur.

### 2.2 Parcours d'une entreprise

1. L'entreprise crée son compte chez BERNIWEGI TECHNOLOGY.
2. Le portail crée l'entité entreprise et sa clé.
3. Le provisioning crée automatiquement une base PostgreSQL dédiée, avec un nom technique stable et aléatoire (ex. `tenant_8f31a92c`), jamais le nom commercial.
4. Le registre central associe entreprise, tenant, produit, clé, base et état de provisionnement.
5. À l'installation ou première configuration, l'application demande la clé entreprise.
6. Le serveur valide la clé, le produit, l'abonnement, le quota et la machine, puis rattache l'installation au tenant.
7. L'employé s'authentifie séparément avec ses propres identifiants métier.
8. Les postes passent par l'API HTTPS. Aucun client ne se connecte directement à PostgreSQL.
9. Chaque poste possède une base SQLite locale et synchronise ses opérations avec la base centrale.

### 2.3 Règles impératives

- Ne pas utiliser le nom commercial comme nom technique de base.
- Ne jamais exposer les identifiants PostgreSQL au client.
- La clé seule ne donne pas accès aux données métier.
- Ne pas confondre compte commercial et compte employé.
- Ne jamais mélanger les données de deux entreprises.
- Le registre central conserve les métadonnées de routage/provisionnement ; les données métier restent dans la base tenant.
- Les secrets ne doivent pas apparaître dans les journaux.

## 3. Compte entreprise, clé et machines

### 3.1 Provisionnement

La création du compte entreprise déclenche :
- création de l'entité entreprise ;
- génération de la clé entreprise ;
- création de la base dédiée ;
- application des migrations initiales ;
- création de la configuration initiale ;
- association entreprise ↔ tenant ↔ base ↔ produit ;
- journalisation du résultat.

Le provisioning doit être idempotent et récupérable en cas d'échec. Une entreprise ne doit pas être annoncée comme prête tant que toutes les étapes obligatoires n'ont pas réussi.

### 3.2 Clé entreprise

La clé identifie l'entreprise et permet l'enrôlement d'une installation. Le serveur vérifie toujours le produit, l'abonnement, les quotas et le statut. La clé ne constitue pas à elle seule une preuve permanente d'abonnement actif et ne remplace pas le mot de passe employé.

### 3.3 Machines

Chaque poste possède un identifiant d'installation et une empreinte matérielle/UUID robuste. Le système permet :
- enregistrement, renommage et consultation ;
- révocation, remplacement et transfert contrôlés ;
- contrôle de capacité ;
- historique des activations ;
- gestion des réinstallations et changements matériels.

Un UUID matériel seul n'est pas une protection inviolable : ajouter des contrôles serveur et une procédure de récupération.

## 4. Comptes commerciaux et employés

### 4.1 Propriétaire commercial

Le compte entreprise BERNIWEGI TECHNOLOGY possède un propriétaire principal, obligatoirement associé à une adresse e-mail vérifiée et à un numéro de téléphone vérifié. Ces coordonnées servent à la récupération, aux alertes, aux notifications et à l'assistance.

### 4.2 Utilisateurs délégués du compte commercial

Le propriétaire peut créer des utilisateurs délégués, attribuer des permissions, les modifier, suspendre ou supprimer leur accès. Permissions possibles :
- consulter les abonnements ;
- gérer les renouvellements ;
- consulter/gérer les paiements ;
- gérer les machines ;
- consulter les factures et transactions.

Le propriétaire ne peut pas être supprimé ou remplacé par un délégué. La révocation invalide les sessions. L'historique des opérations du délégué est conservé.

### 4.3 Employés Berni-Wash

Les employés sont créés par l'administrateur métier dans la base de l'entreprise. Ils ne sont pas des comptes globaux BERNIWEGI TECHNOLOGY.

Rôles initiaux : Propriétaire/Administrateur, Responsable/Gérant, Caissier, Laveur, Superviseur, Comptable.

L'identification demandée est **nom, postnom et mot de passe**. Il faudra prévoir un identifiant interne/code employé pour distinguer les homonymes. Les mots de passe sont hachés ; les autorisations sont contrôlées côté serveur.

Un gérant qui utilise le poste du comptable ferme la session du comptable puis ouvre la sienne. Il retrouve les données de l'entreprise selon ses propres permissions.

## 5. Abonnements, forfaits et extensions

### 5.1 Quotas initiaux

| Forfait | Ordinateurs autorisés |
|---|---:|
| Basic | 1 |
| Standard | 3 |
| Pro | 5 |
| Enterprise | Selon contrat |

### 5.2 Achats multiples

Une entreprise peut avoir un forfait principal et plusieurs extensions actives pour le même SaaS. Exemple : Standard 3 + extension 2 + extension 2 = 7 machines autorisées tant que tous les droits sont actifs.

Le forfait peut accorder des fonctionnalités ; une extension ajoute uniquement de la capacité, sauf décision commerciale explicite contraire.

**Évolution nécessaire du portail :** le README V2 décrit actuellement un abonnement par entreprise et par SaaS, sans abonnements concurrents au même SaaS. Le modèle devra évoluer sans perdre les données existantes pour gérer un forfait principal et plusieurs extensions.

### 5.3 Renouvellement indépendant

Chaque forfait/extension possède sa propre période, échéance, prix, devise, statut, historique et mode de renouvellement. Le renouvellement d'un achat ne modifie pas les échéances des autres.

### 5.4 Paiement manuel et automatique

- Paiement manuel par défaut.
- Paiement automatique facultatif, avec consentement explicite.
- Configuration du renouvellement automatique individuellement pour chaque forfait/extension.
- En cas d'échec du prélèvement : notification, journalisation et possibilité de payer manuellement.
- Aucun renouvellement n'est validé avant confirmation fiable du paiement.
- Le client peut désactiver l'automatique et revenir au manuel.

**État actuel du portail V2 :** les paiements sont déclaratifs/manuels ; aucune intégration automatique de transfert/encaissement n'est documentée. L'automatique est donc à développer avec un prestataire, webhooks vérifiés, idempotence et réconciliation.

### 5.5 Rappels et délai de grâce

Conserver les règles existantes du portail V2 et les appliquer à chaque achat :
- rappel préventif J-7 ;
- cinq jours calendaires de grâce après échéance ;
- pendant la grâce, les machines déjà activées continuent, mais aucune nouvelle activation ;
- après la grâce, accès SaaS suspendu jusqu'au renouvellement ;
- une annulation administrative peut provoquer une suspension immédiate.

À définir avant codage : si une extension expire alors que trop de machines sont actives, prévoir avertissement et procédure de régularisation. Ne pas désactiver arbitrairement des postes sans politique définie. Le mode hors ligne doit respecter une durée de validité limitée.

## 6. Profil central et personnalisation multi-produits

Une entreprise configure une seule fois :
- nom commercial et raison sociale ;
- logo et slogan ;
- adresse et coordonnées ;
- informations fiscales/commerciales ;
- devise et préférences communes.

Le profil est rattaché au compte entreprise BERNIWEGI TECHNOLOGY et réutilisable par les produits autorisés par la clé/abonnement. Il est distinct des bases métier. Les logiciels le récupèrent par API et conservent un cache local pour le mode hors ligne. Les modifications sont propagées à la prochaine synchronisation.

Les paramètres propres à Berni-Wash restent dans sa base : établissements, prestations, catégories de véhicules, tarifs, commissions, taxes, factures, imprimantes et notifications.

## 7. Modules fonctionnels

### 7.1 Clients et véhicules
Clients particuliers/professionnels ; nom, téléphone, e-mail, adresse ; recherche ; plusieurs véhicules par propriétaire ; plaque, marque, modèle, catégorie, couleur, observations ; historique des lavages et des propriétaires ; clients occasionnels.

### 7.2 Prestations et tarifs
Prestations standard et personnalisées : lavage extérieur, intérieur, complet, moteur, sièges/tapis, polissage, cire, detailing. Tarifs selon catégorie de véhicule, service et éventuellement établissement. Les prix utilisés dans une vente sont figés dans l'historique.

### 7.3 Ordres de lavage
États : ARRIVÉ, EN_ATTENTE, EN_COURS, CONTRÔLE_QUALITÉ, PRÊT_À_RÉCUPÉRER, REMIS, ANNULÉ. Chaque ordre contient client, véhicule, services, prix, employés affectés, dates et historique. Plusieurs employés peuvent participer. Prévoir ticket de dépôt et code à usage unique pour la remise si retenu.

### 7.4 Commissions laveurs — choix C validé
Le système propose :
- taux général par défaut ;
- taux individuel dans la fiche du laveur ;
- taux spécifique par type de service.

Priorité recommandée : règle spécifique service/laveur, puis taux individuel, puis taux général. Conserver le taux, la base et le montant au moment du calcul.

**Décision encore ouverte :** base de calcul (HT/TTC, avant/après remise, prestation effectuée ou paiement encaissé). Ne pas coder le calcul financier avant validation. États possibles : calculée, à approuver, approuvée, payée, annulée/ajustée avec motif.

### 7.5 Facturation et paiements
Factures/tickets, paiements complets ou partiels, acomptes, compléments, espèces, mobile money, cartes, virements selon configuration, reçus, soldes, remboursements et avoirs autorisés. Une facture validée n'est jamais effacée silencieusement. Numéros uniques par entreprise/établissement. Un lavage réalisé n'est pas automatiquement une recette encaissée.

### 7.6 Caisse et finances
Ouverture/fermeture, fonds initial, encaissements, dépenses et justificatifs, comptage réel, solde théorique, écarts et rapports. Suivre recettes, dépenses, remboursements, soldes clients, commissions dues/approuvées/payées. Devise initiale proposée : BIF, configurable. Ne pas additionner des devises différentes sans conversion explicite et datée.

### 7.7 Notifications
Quand un lavage passe à PRÊT_À_RÉCUPÉRER, notifier le propriétaire du véhicule par notification interne et e-mail si configuré. SMS/WhatsApp pourront venir ensuite. L'envoi ne bloque pas le lavage ; tentatives et échecs sont suivis.

## 8. PostgreSQL dédié par entreprise

Une base PostgreSQL distincte par entreprise sur le serveur central. Avantages : isolation, sauvegarde/restauration par tenant, export/migration plus simple.

Contraintes : provisioning automatisé, migrations appliquées à toutes les bases, supervision, pool de connexions, limites de ressources, sauvegardes indépendantes, rotation des secrets et restauration testée.

Le registre central associe `tenant_id`, identifiant de base, état de provisionnement, version de schéma et métadonnées de connexion protégées. Les secrets ne sont jamais transmis au client.

## 9. SQLite locale et synchronisation multiposte

Chaque ordinateur possède sa propre base SQLite locale. Ce n'est pas un fichier partagé sur le réseau. PostgreSQL est la source centrale faisant autorité lorsque la connexion est disponible.

Connecté : envoi des opérations, réception des changements des autres postes, état de synchronisation visible.

Hors connexion : consultation des données déjà synchronisées, création d'opérations permises, file d'attente durable, indication des opérations en attente et limites sur les actions sensibles.

Chaque opération possède un identifiant unique/idempotency key, tenant, poste, utilisateur, horodatage, type et version. Le serveur reconnaît les doublons, applique transactionnellement, détecte les conflits et renvoie l'état final. Ne jamais utiliser simplement « dernier enregistrement gagne » pour factures, paiements, remboursements ou commissions.

Protéger SQLite et les sauvegardes locales ; ne pas stocker de mot de passe en clair ; protéger tokens et clés ; limiter la durée des autorisations hors ligne ; révoquer les postes perdus dès reconnexion.

## 10. Mises à jour avec approbation

Chaque logiciel BERNIWEGI TECHNOLOGY vérifie les versions et présente à l'utilisateur la nouvelle version, les notes et prérequis. L'utilisateur accepte, refuse ou diffère l'installation. Le programme télécharge via HTTPS, vérifie signature et somme de contrôle, sauvegarde les données locales, vérifie la compatibilité, installe et teste le redémarrage.

Prévoir retour arrière lorsque sûr, déploiement progressif, versions minimales supportées et compatibilité API. Les migrations serveur sont distinctes des mises à jour desktop et ne doivent jamais supprimer les données. Une mise à jour critique de sécurité doit être signalée clairement ; la politique d'urgence reste à définir.

## 11. Multilingue

Langues initiales :
- français ;
- anglais ;
- swahili (Kiswahili) ;
- kirundi (Ikirundi).

Chaque employé choisit sa langue indépendamment des autres. Séparer langue d'interface, langue des notifications, langue des documents et formats régionaux. Toutes les chaînes doivent utiliser des catalogues de traduction, jamais être codées directement dans les écrans. Ajouter de nouvelles langues sans refonte. Les traductions légales/financières doivent être relues.

## 12. Assistance centralisée

Canaux : espace client, e-mail et téléphone. Les appels sont consignés par l'agent avec un résumé. Toutes les demandes arrivent dans un tableau de bord unique.

États : nouvelle, en cours, en attente client, escaladée, résolue, fermée.

Rôles futurs : administrateur principal, secrétaire/agent d'assistance, technicien. L'agent peut consulter un diagnostic limité : version, dernier contact, état de synchronisation, licence/abonnement, poste et journaux expurgés. Il répond aux demandes simples et escalade les incidents. Pas d'accès par défaut aux mots de passe, secrets ou données métier complètes.

## 13. Audit et sécurité

Journaliser entreprise, utilisateur, poste, session, date/heure, action, objet, valeurs avant/après utiles, motif d'annulation/remboursement, résultat et identifiant de corrélation. Les employés ne peuvent pas effacer leurs traces. Auditer également les administrateurs et agents.

HTTPS, hashage robuste, contrôle serveur des permissions, limitation des tentatives, sessions sécurisées, validation serveur, secrets hors dépôt, sauvegardes testées, moindre privilège et isolation des tenants.

## 14. Modèle de données indicatif

Tables possibles dans chaque base entreprise : `employes`, `roles`, `permissions`, `role_permissions`, `etablissements`, `parametres_entreprise`, `clients`, `vehicules`, `categories_vehicules`, `prestations`, `tarifs`, `ordres_lavage`, `ordre_lignes`, `affectations_employes`, `historique_statuts`, `factures`, `lignes_facture`, `paiements`, `remboursements`, `avoirs`, `sessions_caisse`, `mouvements_caisse`, `depenses`, `regles_commission`, `commissions`, `paiements_commission`, `notifications`, `journal_audit`, `sync_operations`, `sync_checkpoints`, `device_state`.

Noms et schémas définitifs à concevoir avec clés étrangères, index, contraintes, archivage et tests. Les ventes doivent conserver snapshots des prix, taxes et commissions.

## 15. Compatibilité avec BERNIWEGI TECHNOLOGY V2

Le README V2 existant documente Flask/SQLite, comptes personnels et entreprise, clé entreprise, abonnements SaaS par projet, machines/quota, API `/api/saas/activate` et `/api/saas/verify`, rappels J-7, grâce de cinq jours, paiements déclaratifs/manuels, administration, audit et API desktop historiques.

Évolutions requises :
1. modèle forfait principal + extensions pour un même SaaS ;
2. relation clé ↔ tenant Berni-Wash ↔ base PostgreSQL ↔ machines ;
3. provisioning automatisé ;
4. profil central entreprise partagé ;
5. utilisateurs délégués du compte commercial ;
6. renouvellement automatique optionnel par achat et intégration prestataire ;
7. mises à jour signées et approuvées ;
8. assistance multicanale et rôles support ;
9. compatibilité/versionnement API et migration additive.

Le portail web V2 conserve sa propre SQLite ; les bases métier Berni-Wash sont des bases PostgreSQL séparées. Ne pas confondre les deux.

## 16. Plan de développement

- **Lot 0 :** audit du dépôt Berni-Wash et du portail V2, décisions ouvertes, contrats API.
- **Lot 1 :** registre tenant, clé, provisioning PostgreSQL, activation machine, tests d'isolation.
- **Lot 2 :** employés, rôles, permissions, profil central et audit.
- **Lot 3 :** clients, véhicules, catégories, prestations, tarifs.
- **Lot 4 :** ordres, affectations, états et contrôle qualité.
- **Lot 5 :** facturation, caisse, finances et commissions.
- **Lot 6 :** notifications et rapports.
- **Lot 7 :** abonnements, extensions, renouvellements et paiements.
- **Lot 8 :** mises à jour et quatre langues.
- **Lot 9 :** SQLite locale, synchronisation et conflits.
- **Lot 10 :** assistance, supervision et sauvegardes.
- **Lot 11 :** recette, sécurité et distributions Linux/Windows.

Tester et valider chaque lot avant le suivant.

## 17. Décisions encore ouvertes — ne pas inventer

1. Base de calcul des commissions (HT/TTC, remise, prestation ou encaissement).
2. Que faire si une extension expire et que le nombre de machines dépasse la capacité restante.
3. Identifiant employé en cas d'homonymes.
4. Durée maximale de fonctionnement hors ligne après expiration/révocation.
5. Prestataire de paiement automatique et moyens disponibles.
6. Règles fiscales et numérotation des factures par pays.
7. Chiffrement SQLite et protection des clés locales.
8. Politique de mise à jour urgente pour failles critiques.

## 18. Critères d'acceptation

- compte entreprise créé et base tenant provisionnée de manière idempotente ;
- isolation stricte de deux entreprises ;
- clé entreprise ne remplace pas le login employé ;
- quotas Basic 1, Standard 3, Pro 5, Enterprise contractuel ;
- extensions cumulables et échéances indépendantes ;
- renouvellement manuel par défaut, automatique optionnel par achat ;
- délégué incapable de prendre le contrôle du propriétaire ;
- employés et permissions distincts ;
- postes partageant les données synchronisées ;
- opérations hors ligne idempotentes et conflits financiers contrôlés ;
- profil central réutilisé par les produits autorisés ;
- mises à jour vérifiées et approuvées ;
- langues françaises, anglaises, swahili et kirundi ;
- commissions traçables selon règles validées ;
- factures, paiements et remboursements auditables ;
- assistance centralisée et diagnostic limité ;
- sauvegardes/restaurations testées.

## 19. Règles de conduite

Inspecter le code réel avant toute modification. Ne jamais supprimer les prototypes, données ou historiques sans décision explicite. Sauvegarder avant migration. Utiliser des migrations additives testées. Travailler sur des copies et bases de test. Préserver les API des applications publiées. Ne jamais exposer les secrets. Tester l'isolation, les finances et la synchronisation. Ne pas annoncer une fonction ou un test comme terminé sans vérification réelle. Avancer par petits lots et faire valider les décisions structurantes.

**Référence : Berni-Wash Manager — Cahier des charges consolidé V3.0.**
