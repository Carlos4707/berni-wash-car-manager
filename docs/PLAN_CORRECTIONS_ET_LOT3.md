# Plan : Corrections + Lot 3

## Phase A — Corrections (avant Lot 3)

### A1. Sécurité authentification (CRITIQUE)
- [ ] Ajouter `get_current_employe` dans `server/api/deps.py` (HTTPBearer + decode JWT + résolution tenant).
- [ ] Protéger `POST /api/tenant/employes` avec le JWT (plus la clé en body, pas en query string).
- [ ] Valider `role_nom` contre une liste blanche de rôles.
- [ ] Auditer les échecs de login même si le code n'existe pas.
- [ ] Ne pas exposer `str(exc)` au client.
- [ ] Tests : JWT absent/invalide → 401, rôle invalide → 400, audit échec inconnu.

### A2. Provisionnement récupérable (HAUTE)
- [ ] Sur idempotence avec `etat=ECHEC`, relancer les étapes manquantes.
- [ ] Tests : retry après échec schéma.

### A3. Quota par produit (HAUTE)
- [ ] Filtrer `_compter_machines_actives` par produit.
- [ ] Tests : consommation séparée par produit.

### A4. Configuration (HAUTE)
- [ ] Valider `secret_key` et `db_password` non vides au démarrage (sauf en test).

### A5. Qualité / dette (MOYENNE)
- [ ] `Session.get()` au lieu de `Query.get()`.
- [ ] Cache engines thread-safe + `dispose_all` au shutdown.
- [ ] Messages d'erreur génériques (pas de `str(exc)`).
- [ ] `EmailStr` pour les e-mails, enum au lieu de chaîne pour l'état.
- [ ] Corriger les 13 erreurs Ruff.
- [ ] Nettoyage des bases tenant dans les fixtures de test.

## Phase B — Lot 3 : Clients, Véhicules, Catégories, Prestations, Tarifs

### B1. Modèles tenant (`server/models/tenant_base.py`)
- [ ] `CategorieVehicule`, `Client` (particulier/professionnel), `Vehicule`, `Prestation`, `Tarif`, `HistoriteurVehicule`.
- [ ] Prix figés dans l'historique des ventes (Lot 4/5, mais prévoir le champ).

### B2. Schémas Pydantic (`server/schemas/client.py`, `prestation.py`)
- [ ] CRUD clients, véhicules, catégories, prestations, tarifs.

### B3. Services (`server/services/catalogue.py`)
- [ ] Logique métier : un client peut avoir plusieurs véhicules, tarif par catégorie/établissement.

### B4. API (`server/api/clients.py`, `catalogue.py`)
- [ ] Routes protégées par JWT, avec vérification de permissions.

### B5. Tests TDD
- [x] Unit + intégration pour chaque entité, isolation entre tenants, 80%+ couverture.

## Phase C — Lot 4 (terminé le 02/12/2026)
- [x] Modèles : Ordre, LigneOrdre (prix figé), AffectationOrdre, HistoriqueOrdre, EtatOrdre + transitions.
- [x] API : création, lecture, changement d'état validé, annulation motivée, remise par code à usage unique, affectations multiples, historique.
- [x] Ticket de dépôt et code à usage unique générés via `secrets`.
- [x] 9 tests TDD (RED puis GREEN). 41 tests au total.
- [x] Lint Ruff : 0 erreur.
- [ ] NON FAIT volontairement : calcul des commissions (CDC V3 §7.4 — base de calcul non validée).

## Règles
- TDD : test RED → implémentation GREEN → refactor.
- Ne rien supprimer, migrations additives.
- Chaque lot validé avant le suivant.
