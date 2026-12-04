# Décisions Lot 9 — SQLite locale et synchronisation

**Statut : VALIDÉ PAR L'ÉDITEUR (BERNIWEGI TECHNOLOGY) le 2026-12-04.**
**Date :** 2026-12-04.
**Références :** CDC V3 §5.5 (l.175), §9 (l.228-238), §14 (l.272), §17 (l.312-318), §19 ;
`CLAUDE.md` §2, §3, §5 ; `DECISION_LOT8.md` (cache i18n côté client).

> **✅ Règle d'or levée : D2.1 validée (option A) le 2026-12-04.**
> La logique de résolution de conflits peut être écrite conformément à
> l'option A retenue ci-dessous (serveur autorité sur le financier, jamais
> « dernier enregistrement gagne »). Même discipline TDD que les lots 5-8.

## D2.1 — Stratégie de résolution de conflits (BLOQUANTE, CDC §236)

### Recommandation (à valider, pas retenue par défaut)

| Classe d'opération | Règle proposée |
|---|---|
| Factures, paiements, remboursements, avoirs, commissions, mouvements de caisse | **Serveur fait autorité.** Le push est rejoué via les routes lot 5/6/7 avec la clé d'idempotence du client ; le serveur applique ses règles figées et renvoie l'état final. Aucun écrasement d'une valeur locale. |
| Ordres / lavages et transitions | **Horodatage + version logique** : conflit si `(version, horodatage)` divergent ; version la plus haute gagne, à version égale le serveur fait autorité. |
| Clients / véhicules / catalogue | **Horodatage + version** ; conflit non résolu → file d'attente + intervention utilisateur. |
| Tout conflit non résolu | **Jamais de fusion silencieuse** : ligne `sync_operations` en état `CONFLIT`, visible via `GET /api/sync/etat`, décision `ACCEPTER_REJOUER` / `ABANDONNER` tracée dans `JournalAudit`. |

Justification : CDC §236 interdit explicitement « dernier enregistrement gagne » pour les opérations financières ; `CLAUDE.md` §5 interdit de coder une règle financière non validée.

- [x] **A — Stratégie ci-dessus validée** (serveur autorité sur le financier, version+horodatage ailleurs, file d'attente)
- [ ] **B — Autre stratégie (à préciser) :** ______________________________________________
- [ ] **C — Reporter la résolution au lot 10** ; le lot 9 ne fait que détecter et journaliser

## D2.2 — Durée maximale de fonctionnement hors ligne (CDC §17.4, §175)

- [ ] **A — 24 h** (recommandation initiale : une journée de travail, reconnexion quotidienne)
- [ ] **B — 72 h**
- [ ] **C — Jusqu'à la prochaine connexion, sans limite** (⚠️ contredit §175 « durée de validité limitée »)
- [x] **D — Autre : 120 heures (5 jours)** — choix de l'éditeur du 2026-12-04.

> **Décision retenue : 120 h.** Le champ `date_expiration_autorisation` est créé et
> calculé à partir de la dernière vérification serveur réussie (`/api/saas/verify`),
> avec tolérance d'horloge documentée. Au-delà de 120 h sans contact serveur, les
> opérations locales sensibles sont bloquées ; la consultation des données déjà
> synchronisées reste disponible. Le poste révoqué est détecté dès reconnexion via
> `/api/saas/verify` ; aucune révocation locale, aucun effacement de la base SQLite
> (CDC §238).

## D2.3 — Chiffrement SQLite et protection des clés locales (CDC §17.7)

- [x] **A — Pas de chiffrement au lot 9** ; droits filesystem, aucun mot de passe en clair, JWT en mémoire uniquement (recommandation : minimal, testable, réversible)
- [ ] **B — Chiffrement AES** avec clé dérivée de l'empreinte matérielle (à spécifier : algo, gestion de clé, perte de clé)
- [ ] **C — Chiffrement différé, décision séparée avant lot 11**

## D2.4 — Périmètre GUI

- [x] **A — Confirmer : pas de PySide6 au lot 9, GUI au lot 11** (recommandation, `client/` est vide)
- [ ] **B — Inclure un GUI minimal dès le lot 9** (nécessite un nouveau plan)

## D2.5 — Données locales (non bloquant)

Recommandation : schéma réduit = `clients`, `vehicules`, `categories_vehicules`, `prestations`, `tarifs`, `employes` (lecture seule), `ordres`, `lignes_ordre`, `affectations_ordre`, `historique_statuts`, `parametres`, `cache_i18n`, `sync_operations`, `sync_checkpoints`, `device_state_local`. **Aucune donnée financière sensible (paiements, commissions, remboursements) stockée en clair côté client** : accès via API en ligne uniquement.

- [x] **A — Schéma réduit ci-dessus validé**
- [ ] **B — Inclure un cache financier local (à préciser) : ______**

## Conséquences du choix

| Décision | Si non validée |
|---|---|
| D2.1 = B ou C | Les tranches 3 et 5 du plan sont réécrites avant codage. La détection/journalisation (tranche 3) reste commune. |
| D2.2 non validée | Aucune durée max hardcodée ; le champ `date_expiration_autorisation` n'est pas créé. |
| D2.3 = B | Nouvelle décision requise avant tout chiffrement (sauvegarde obligatoire). |
| D2.4 = B | Nouveau plan GUI, ressources et critères d'acceptation complémentaires. |

**Conséquences des choix retenus :**

- **D2.1 = A** → la tranche 3 (détection + résolution des conflits) peut être codée :
  serveur autorité sur les opérations financières (rejeu via les routes lots 5/6/7
  avec la clé d'idempotence du client), version + horodatage pour les ordres,
  clients, véhicules et catalogue, conflits non résolus en état `CONFLIT` visibles
  via `GET /api/sync/etat` et décision tracée dans `JournalAudit`.
- **D2.2 = D (120 h)** → le champ `date_expiration_autorisation` est créé dans
  `device_state` (serveur) et `device_state_local` (client), calculé depuis la
  dernière vérification serveur réussie. Aucune révocation locale, aucun effacement
  de SQLite. Test #24 du plan (`test_lot9_hors_ligne.py`) devient non conditionnel.
- **D2.3 = A** → aucun chiffrement applicatif au lot 9 ; permissions filesystem
  restrictives, `WAL`, aucun mot de passe en clair, JWT en mémoire uniquement.
- **D2.4 = A** → lot 9 « moteur » sans PySide6 ; GUI au lot 11 (D2.4 du CDC V3).
- **D2.5 = A** → schéma local réduit ; aucune donnée financière sensible (paiements,
  commissions, remboursements) stockée en clair côté client, accès en ligne uniquement.

*Signature / date de validation éditeur : BERNIWEGI TECHNOLOGY — 2026-12-04 (choix D2.2 = 120 h communiqué par le propriétaire du produit).*
