# Décisions Lot 9 — SQLite locale et synchronisation

**Statut : EN ATTENTE DE VALIDATION DE L'ÉDITEUR (BERNIWEGI TECHNOLOGY).**
**Date :** 2026-12-04.
**Références :** CDC V3 §5.5 (l.175), §9 (l.228-238), §14 (l.272), §17 (l.312-318), §19 ;
`CLAUDE.md` §2, §3, §5 ; `DECISION_LOT8.md` (cache i18n côté client).

> **⚠️ Règle d'or : aucune ligne de logique de résolution de conflit financier
> ne sera écrite avant validation de la décision D2.1.** Même principe que
> les commissions au lot 5 et la conversion de devises au lot 8.

## D2.1 — Stratégie de résolution de conflits (BLOQUANTE, CDC §236)

### Recommandation (à valider, pas retenue par défaut)

| Classe d'opération | Règle proposée |
|---|---|
| Factures, paiements, remboursements, avoirs, commissions, mouvements de caisse | **Serveur fait autorité.** Le push est rejoué via les routes lot 5/6/7 avec la clé d'idempotence du client ; le serveur applique ses règles figées et renvoie l'état final. Aucun écrasement d'une valeur locale. |
| Ordres / lavages et transitions | **Horodatage + version logique** : conflit si `(version, horodatage)` divergent ; version la plus haute gagne, à version égale le serveur fait autorité. |
| Clients / véhicules / catalogue | **Horodatage + version** ; conflit non résolu → file d'attente + intervention utilisateur. |
| Tout conflit non résolu | **Jamais de fusion silencieuse** : ligne `sync_operations` en état `CONFLIT`, visible via `GET /api/sync/etat`, décision `ACCEPTER_REJOUER` / `ABANDONNER` tracée dans `JournalAudit`. |

Justification : CDC §236 interdit explicitement « dernier enregistrement gagne » pour les opérations financières ; `CLAUDE.md` §5 interdit de coder une règle financière non validée.

- [ ] **A — Stratégie ci-dessus validée** (serveur autorité sur le financier, version+horodatage ailleurs, file d'attente)
- [ ] **B — Autre stratégie (à préciser) :** ______________________________________________
- [ ] **C — Reporter la résolution au lot 10** ; le lot 9 ne fait que détecter et journaliser

## D2.2 — Durée maximale de fonctionnement hors ligne (CDC §17.4, §175)

- [ ] **A — 24 h** (recommandation : une journée de travail, reconnexion quotidienne)
- [ ] **B — 72 h**
- [ ] **C — Jusqu'à la prochaine connexion, sans limite** (⚠️ contredit §175 « durée de validité limitée »)
- [ ] **D — Autre : ______ heures**

> Le poste révoqué est détecté dès reconnexion via `/api/saas/verify` ; aucune révocation locale, aucun effacement de la base SQLite (CDC §238).

## D2.3 — Chiffrement SQLite et protection des clés locales (CDC §17.7)

- [ ] **A — Pas de chiffrement au lot 9** ; droits filesystem, aucun mot de passe en clair, JWT en mémoire uniquement (recommandation : minimal, testable, réversible)
- [ ] **B — Chiffrement AES** avec clé dérivée de l'empreinte matérielle (à spécifier : algo, gestion de clé, perte de clé)
- [ ] **C — Chiffrement différé, décision séparée avant lot 11**

## D2.4 — Périmètre GUI

- [ ] **A — Confirmer : pas de PySide6 au lot 9, GUI au lot 11** (recommandation, `client/` est vide)
- [ ] **B — Inclure un GUI minimal dès le lot 9** (nécessite un nouveau plan)

## D2.5 — Données locales (non bloquant)

Recommandation : schéma réduit = `clients`, `vehicules`, `categories_vehicules`, `prestations`, `tarifs`, `employes` (lecture seule), `ordres`, `lignes_ordre`, `affectations_ordre`, `historique_statuts`, `parametres`, `cache_i18n`, `sync_operations`, `sync_checkpoints`, `device_state_local`. **Aucune donnée financière sensible (paiements, commissions, remboursements) stockée en clair côté client** : accès via API en ligne uniquement.

- [ ] **A — Schéma réduit ci-dessus validé**
- [ ] **B — Inclure un cache financier local (à préciser) : ______**

## Conséquences du choix

| Décision | Si non validée |
|---|---|
| D2.1 = B ou C | Les tranches 3 et 5 du plan sont réécrites avant codage. La détection/journalisation (tranche 3) reste commune. |
| D2.2 non validée | Aucune durée max hardcodée ; le champ `date_expiration_autorisation` n'est pas créé. |
| D2.3 = B | Nouvelle décision requise avant tout chiffrement (sauvegarde obligatoire). |
| D2.4 = B | Nouveau plan GUI, ressources et critères d'acceptation complémentaires. |

*Signature / date de validation éditeur : ______________________________________________*
