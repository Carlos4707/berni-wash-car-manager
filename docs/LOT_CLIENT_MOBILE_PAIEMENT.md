# Application mobile client — Berni-Wash (projet à venir, hors lot 9/10/11)

**Statut : IDÉE PRODUIT À VALIDER — AUCUN CODE, AUCUN TEST, AUCUNE DÉCISION GELÉE.**
**Date :** 2026-12-05 (décision de direction du propriétaire du produit).
**Éditeur :** BERNIWEGI TECHNOLOGY.

> Ce document est un **réceptacle d'intention**. Il sera transformé en plan TDD
> et en décisions formelles le moment venu. Ne pas le présenter comme livré.

## 1. Décision de direction (2026-12-05)

Le propriétaire du produit a décidé de **remplacer l'e-mail et les notifications
WhatsApp destinés au client par une application mobile côté client**.

Objectif : au lieu d'attendre un message, le client ouvre l'app et **paie
directement depuis son téléphone**. Le backend garde une place dédiée pour ce
flux (voir §4).

Conséquence immédiate : ce document est créé maintenant, mais le travail
commencera **après le lot 10** (et probablement après le lot 11). La prochaine
session reprend d'abord le lot 10.

## 2. Pourquoi ce changement

| Avant (prévu au CDC V3 §7.7) | Après (décision 2026-12-05) |
|---|---|
| Notification interne + e-mail quand l'ordre passe `PRÊT_À_RÉCUPÉRER` | L'app client affiche l'état et propose le paiement |
| WhatsApp / SMS envisagés ensuite | Supprimés au profit de l'app |
| Paiement au comptoir / caisse du centre | Paiement depuis le téléphone du client |
| Client informé passivement | Client devient actif (voit, paie, récupère) |

Valeur attendue : moins d'appels et de messages pour le centre, moins d'attente
pour le client, et un paiement tracé dans le système financier existant (lot 5)
au lieu d'un simple « notification ».

## 3. Périmètre pressenti (À VALIDER, pas gelé)

### Côté application mobile (Flutter / Dart — à confirmer)

- Connexion du client (compte client lié à un tenant, **distinct du compte employé**).
- Consultation de ses ordres de lavage et de leur état (`ARRIVÉ` → `REMIS`).
- Notification push quand l'ordre est prêt (à arbitrer : FCM / APNs / autre).
- **Paiement depuis l'app** : reprise du prestataire retenu au lot 7 (**AvadaPay**),
  webhooks HMAC vérifiés, idempotence, devise de la facture (jamais de somme
  multi-devises — règle d'or).
- Code de remise à usage unique (lot 4) affiché dans l'app au lieu d'être
  communiqué par e-mail.
- Cache local minimal pour consultation hors ligne (à arbitrer avec D2.2 = 120 h).

### Côté backend (place réservée, pas encore de code)

- Nouveau router/client d'API dédié au **compte client** (JWT client ≠ JWT employé).
- Nouvelles routes de paiement client pointing vers les services financiers
  existants (`server/services/finance.py`, `server/api/facturation.py`, lot 5).
- Réutilisation de `Paiement` / `Facture` / `Recu` / `JournalAudit` du lot 5 :
  **aucune écriture financière directe depuis le mobile**, tout passe par l'API.
- Réutilisation du registre AvadaPay du lot 7 (webhook HMAC + `cle_idempotence`).
- Évolution possible du cache i18n (lot 8/9) : l'app client aura aussi besoin
  des 4 langues, servies par `/api/i18n/*`, sans embarquer de catalogues.

## 4. Place réservée côté backend (à créer quand le projet démarrera)

```
server/api/client_mobile.py        # router /api/client (JWT client)
server/schemas/client_mobile.py    # schémas de commande/paiement client
server/services/paiement_client.py # orchestration paiement via AvadaPay + lot 5
server/models/client_mobile.py     # si de nouvelles tables sont réellement nécessaires
shared/enums.py                    # ajouts additifs (StatutPaiementClient, etc.)
tests/test_client_mobile_*.py      # TDD RED → GREEN → refactor
docs/DECISION_CLIENT_MOBILE.md     # décisions à valider par l'éditeur
docs/PLAN_CLIENT_MOBILE.md         # plan + preuve TDD (modèle lot 9)
```

⚠️ **Interdictions gelées à respecter** (héritées des lots 5-9) :
- facture validée immuable, correction uniquement par avoir ;
- un lavage réalisé n'est pas une recette encaissée (facture en `BROUILLON`,
  validation explicite) ;
- aucune addition de devises différentes sans conversion explicite et datée ;
- aucun secret dans le code, les logs ou l'app (clés AvadaPay en `.env`) ;
- isolation stricte des tenants ;
- idempotence et `JournalAudit.correlation_id` sur toute opération financière.

## 5. Questions ouvertes (À VALIDER, ne pas inventer)

1. Modèle d'authentification du client : code client + mot de passe ? lien avec
   le `Client` du lot 3 ? (CDC V3 §4.3 parle d'un identifiant employé pour les
   homonymes — problème similaire côté client.)
2. Prestataire de paiement : AvadaPay (lot 7) ou un prestataire spécifique
   mobile money (MTN MoMo / Airtel Money) ?
3. Qui porte les frais de transaction : le centre ou le client ?
4. Notification push : FCM/APNs (donc dépendance Google/Apple) ou simple
   polling dans l'app ?
5. Le paiement dans l'app remplace-t-il la caisse du centre (lot 5) ou
   l'alimente-t-il comme un moyen de paiement supplémentaire ?
6. Durée de conservation du code de remise et comportement hors ligne.
7. Licence / monétisation : l'app client est-elle gratuite pour le client
   (incluse dans l'abonnement du centre) ou avec clé de déverrouillage ?

## 6. Ce que ce document N'EST PAS

- Ce n'est **pas** un lot implémenté : aucun code, aucun test, aucune route.
- Ce n'est **pas** une décision gelée : les 7 questions ci-dessus restent ouvertes.
- Ce n'est **pas** le lot 10 (assistance, supervision, sauvegardes), qui reste
  la prochaine étape du développement.

## 7. Méthode de travail future : dialogue socratique (décision du 2026-12-05)

Le propriétaire du produit a demandé que **la conception de l'app client mobile
se fasse plus tard par la méthode socratique**. Concrètement, quand ce projet
sera ouvert (après les lots 10 et 11) :

- je ne présenterai **pas** de solution toute faite ni de recommandation
  arrangée d'avance ;
- je poserai des **questions ciblées, une à la fois**, pour faire émerger le
  besoin réel, les contraintes et les arbitrages (qui paie, combien, pourquoi,
  qu'est-ce qui se passe si…);
- l'objectif est que **le propriétaire trouve lui-même les réponses** et que
  les décisions gelées dans `DECISION_CLIENT_MOBILE.md` portent sa conviction,
  pas ma suggestion ;
- chaque réponse donnera lieu à une contre-question (« êtes-vous sûr ? »,
  « que se passe-t-il si le réseau tombe ? », « qui supporte les frais ? »)
  avant d'être écrite ;
- ce n'est qu'après ce dialogue que seront écrits le plan TDD et le code.

⚠️ Rappel : ce dialogue **n'aura pas lieu maintenant**. La prochaine session
commence par le **lot 10**. Ce paragraphe est une instruction différée, pas une
tâche à exécuter immédiatement.

**Prochaine action réelle :** lot 10 d'abord. Ensuite seulement, ouvrir ce
document, tenir le dialogue socratique, valider les décisions, écrire
`docs/DECISION_CLIENT_MOBILE.md` et `docs/PLAN_CLIENT_MOBILE.md`, puis démarrer
le TDD.
