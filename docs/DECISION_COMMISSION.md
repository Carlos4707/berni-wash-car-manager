# Décision — Base de calcul des commissions des laveurs

**Statut :** validé par l'éditeur (BERNIWEGI TECHNOLOGY) le 2026-12-03.
**Référence :** CDC V3 §7.4 (« Décision encore ouverte : base de calcul »).
**Portée :** lot 6 — calcul et suivi des commissions.

## Décision

La commission d'un laveur est calculée sur la base suivante :

| Axe | Valeur retenue |
|---|---|
| Assiette | **TTC** (montant de la ligne facture, taxes incluses) |
| Remise | **après remise** (le montant réellement facturé au client) |
| Déclencheur | **prestation effectuée** (ordre `REMIS`) |

Formule : `commission = montant_ligne_TTC_apres_remise × taux_appliqué`.

## Justification

- **TTC** : le laveur est rémunéré sur ce que le client paie réellement, taxes comprises.
- **Après remise** : une remise commerciale décidée par l'entreprise ne doit pas gonfler la commission ; la commission suit la recette effective.
- **Prestation effectuée** : le lavage est un travail réalisé ; le laveur doit être crédité quand l'ordre passe `REMIS`, indépendamment du retard de paiement du client. Le recouvrement est une affaire de facturation (lot 5), pas de paie.

## Règles associées (déjà validées au CDC V3 §7.4)

Hiérarchie des taux, du plus spécifique au plus général :

1. taux spécifique **service + laveur** ;
2. taux **individuel** dans la fiche du laveur ;
3. taux **général** par défaut.

Le **taux, la base et le montant doivent être figés au moment du calcul**, exactement comme `LigneFacture` fige `libelle`, `prix_unitaire` et `taux_taxe` (lot 5). Aucune relecture d'une règle modifiée ultérieurement.

États d'une commission : `CALCULEE` → `A_APPROUVER` → `APPROUVEE` → `PAYEE`, plus `ANNULEE`/`AJUSTEE` avec motif obligatoire. Ajustement via un historique, jamais par modification silencieuse.

## Conséquences pour le lot 6

- Aucune commission ne doit être calculée tant que l'ordre n'est pas `REMIS`.
- Une annulation d'ordre, un avoir ou un remboursement (lot 5) doit generated un ajustement de commission tracé — pas une suppression.
- Les montants sont arrondis ligne par ligne (cohérent avec `calculer_ligne` dans `server/services/finance.py`).
- Chaque calcul est idempotent (clé unique) et journalisé dans `JournalAudit`.
- Aucune commission n'est additionnée à une devise différente : une commission porte la devise de la facture d'origine.

## Ce qui n'est pas couvert par cette décision

- Le **taux** exact (pourcentage) reste configurable par entreprise : aucun chiffre n'est imposé ici.
- Le mode de **paiement de la commission au laveur** (espèces, virement, mobile money) relève du lot 7.
- L'internationalisation des libellés de commissions relève du lot 8.
