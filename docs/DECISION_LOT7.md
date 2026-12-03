# Décisions — Lot 7 : abonnements, extensions et paiements

**Statut :** validé par l'éditeur (BERNIWEGI TECHNOLOGY) le 2026-12-04.
**Références :** CDC V3 §5 (abonnements, forfaits, extensions), §17 (décisions ouvertes),
décision lot 6 (partage des commissions reporté).
**Portée :** lot 7.

## 1. Prestataire de paiement

Le prestataire retenu est **AvadaPay**.

- Les identifiants (clé API, secret webhook) sont fournis par variables d'environnement
  (`.env`), jamais codés en dur ni journalisés.
- Tout webhook est vérifié par signature HMAC avant traitement.
- Chaque événement de paiement est idempotent : un même événement reçu deux fois ne
  crée qu'un seul paiement et qu'un seul renouvellement.
- La réconciliation compare les paiements enregistrés aux événements reçus ; un écart
  est journalisé sans jamais valider un renouvellement sur une confirmation incertaine.
- Le paiement manuel reste le mode par défaut ; le renouvellement automatique est
  facultatif, configurable par achat (forfait ou extension), avec consentement explicite.
- Aucun renouvellement n'est validé avant confirmation fiable du paiement.

## 2. Extension expirée avec trop de machines actives

Règle retenue : **avertissement seulement**.

- Aucune machine n'est désactivée automatiquement.
- Le dépassement de capacité fait l'objet d'un avertissement journalisé et renvoyé
  par l'API de vérification/activation.
- Les nouvelles activations restent bloquées tant que la capacité effective est
  insuffisante (comme déjà implémenté dans `server/services/activation.py`).
- Une procédure de régularisation manuelle est laissée à l'éditeur ; le lot 7 ne
  coupe pas l'accès d'un poste déjà activé.

## 3. Partage des commissions entre laveurs

Règle retenue : **partage par rôle/tâche configurable par entreprise**.

- Une entreprise configure des parts (en pourcentage) par rôle/tâche pour le partage
  d'une commission entre les employés affectés à un ordre.
- La somme des parts configurées doit être égale à 100 ; une configuration invalide
  est refusée (422) et jamais appliquée.
- Le partage s'applique au **montant figé** calculé au lot 6 : il ne modifie jamais
  la base de calcul, le taux ou le montant d'origine d'une commission.
- Chaque part porte sa devise (celle de la commission d'origine) ; aucune addition
  de devises différentes n'est effectuée.
- Le partage est tracé dans l'historique de la commission avec un motif explicite.
- La règle de partage s'applique au moment du calcul explicite (lot 6) ; elle ne
  réécrit pas une commission déjà calculée.
- À défaut de configuration, le comportement gelé du lot 6 reste inchangé :
  commission pleine par laveur affecté.

## 4. Périmètre du lot 7

Livré :

- Modèles de paiements d'abonnement, d'événements webhook AvadaPay et de
  réconciliation, dans la base centrale.
- Configuration du renouvellement automatique par achat, avec consentement explicite.
- Vérification HMAC des webhooks, idempotence par identifiant d'événement,
  journalisation et réconciliation.
- Avertissement de dépassement de capacité lorsqu'une extension expire.
- Règles de partage des commissions par rôle/tâche et calcul des parts.
- Routes API dédiées, permissions, tests TDD et preuve de vérification.

Exclu volontairement :

- Intégration d'autres prestataires que AvadaPay (lot ultérieur).
- Règles fiscales et numérotation par pays (décision ouverte §17.6).
- Internationalisation des libellés (lot 8).
- Chiffrement des clés locales et mode hors ligne (lot 9).
- Suspension automatique d'un poste déjà activé (refusée en §2).
