# Décisions Lot 8 — Internationalisation

**Statut : EN ATTENTE DE VALIDATION DE L'ÉDITEUR (BERNIWEGI TECHNOLOGY).**
**Date :** 2026-12-04.
**Références :** CDC V3 §7.6, §11, §17.6 ; `CLAUDE.md` §2 et §5.

## 1. Décision structurante : conversion de devises

### Recommandation

**Ne pas implémenter la conversion de devises au lot 8.** Créer uniquement un
registre de taux de change **daté** (`taux_change`) qui rend la conversion
explicite *possible* plus tard, sans jamais l'appliquer automatiquement.

### Justification

- Le CDC V3 §17.6 classe la conversion de devises comme **décision ouverte**.
- La règle d'or gelée (CDC §7.6, `CLAUDE.md` §2) exige une conversion
  **explicite et datée** : un registre daté en est le prérequis minimal.
- Le projet a déjà appliqué ce principe au lot 5 (commissions exclues tant
  que leur base n'était pas validée) et au lot 6 : **aucun calcul financier
  n'est codé avant validation de sa base par l'éditeur** (`CLAUDE.md` §5).
- `exiger_meme_devise` reste inchangé : toute opération en devise différente
  continue d'être refusée.

### Conséquence concrète

| Si l'éditeur… | Action |
|---|---|
| **Valide la recommandation** | Tranche 5 du plan : registre `taux_change` daté, idempotent, lecture seule. Aucune route lot 5/6/7 ne l'utilise. |
| **Refuse le registre** | Tranche 5 supprimée ; lot 8 limité aux tranches 0-4 (langue, traductions, formatage, devise configurable). |
| **Veut activer la conversion** | Nouveau lot séparé avec décision explicite : sens du taux, date de référence, arrondi, source. Hors du lot 8. |

**⚠️ Aucune ligne de code de la tranche 5 ne sera écrite avant cette validation.**

## 2. Décisions de conception non bloquantes (déjà cohérentes avec le codebase)

| Sujet | Décision |
|---|---|
| Stockage préférences | Clés `i18n.*` dans `parametres_entreprise` (table existante). Aucune nouvelle table, aucun `ALTER TABLE`, aucun `default="BIF"` modifié. |
| Langues | `fr`, `en`, `sw`, `rn`. Résolution : employé > entreprise > `fr`. |
| Catalogue | JSON par langue dans `server/locales/`, même jeu de clés dans les 4 langues, surcharge par tenant. |
| Devise par défaut | Configurable par entreprise via clé `i18n.devise_par_defaut` ; `BIF` reste fallback historique. |
| Formatage | Fonctions pures, code ISO toujours renvoyé avec le texte, aucune addition multi-devises. |
| Client desktop | Non livré au lot 8 (lot 9+). Le lot 8 fournit uniquement les fondations serveur. |

## 3. Validation

- [ ] **Décision §1 validée par l'éditeur** (cocher la case retenue ci-dessous).
- [ ] Traductions `sw` et `rn` relues par l'éditeur (CDC §11) — hors lot 8 technique.

### Choix de l'éditeur (à cocher)

- [ ] **A — Registre de taux daté uniquement, sans conversion** (recommandé)
- [ ] **B — Aucun registre de taux au lot 8**
- [ ] **C — Conversion explicite activée dès le lot 8** (nécessite un lot séparé et une décision complémentaire)

*Signature / date : ______________________________________________*
