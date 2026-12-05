# Décisions Lot 11 — Recette finale, GUI PySide6 et distributions

**Statut : VALIDÉ PAR L'ÉDITEUR (BERNIWEGI TECHNOLOGY) le 2026-12-05.**
**Références :** CDC V3 §10 (mises à jour), §11 (multilingue), §16 (lot 11 recette/distributions), §17.8 (politique d'urgence ouverte) ; `DECISION_LOT9.md` D2.4 (GUI au lot 11), D2.3 (JWT en mémoire), D2.5 (aucune donnée financière en clair côté client) ; `DECISION_LOT10.md` (diagnostic expurgé) ; `LOT10_AUDIT.md` ; `CLAUDE.md` §2/§3/§5.

> Décisions gelées avant toute ligne de code. Le lot 11 reste **en cours de développement** : aucun test GUI n'est encore exécuté, aucune distribution n'est encore compilée.

## D4.1 — Périmètre du lot 11

- [x] **A — GUI + correctifs de contrat + recette (choix retenu).**
  1. Corriger en TDD les divergences entre `client/` (lot 9) et l'API : détection de révocation, `machine_id`, `horodatage_client`, transport du JWT.
  2. Construire le GUI PySide6 **cross-plateforme partagé** : session en mémoire, transport HTTP, cache i18n vérifié par hash, état de synchronisation, écran de login et écran principal,accès au support/diagnostic expurgé.
  3. Recette finale locale (Linux Fedora) et configuration de packaging **Linux ici / Windows chez le collègue**.
- [ ] B — GUI seul, sans correctifs de contrat (rejeté : synchronisation non fonctionnelle).

**Répartition des responsabilités :** le propriétaire travaille sur **Fedora/Linux** et ne peut pas compiler Windows ; son collègue, intégré au projet, travaille sur **Windows**. Le code GUI commun est identique des deux côtés ; seuls les scripts/configs de build diffèrent. La réussite des tests locaux sur Linux **ne prouve pas** le fonctionnement sur Windows : l'acceptation sur poste cible Windows reste à faire par le collègue.

**Exclu explicitement :** envoi effectif d'e-mails/SMS, app mobile client (dialogue socratique différé), modification des routes `/api/saas/*` publiques, écriture financière directe côté client (D2.1 : autorité serveur), chiffrement SQLite (D2.3 = A), politique d'urgence pour mise à jour critique (CDC §17.8 : décision ouverte, non inventée), installateur Windows sans décision complémentaire.

## D4.2 — Session et transport JWT

- [x] **A — Session en mémoire + `TransportHttp` (choix retenu).**
  - Une `SessionMemoire` conserve le JWT, l'`identifiant_installation` et le `machine_id` **uniquement dans des variables Python** : jamais dans SQLite, jamais dans un fichier de configuration, jamais dans un log.
  - `TransportHttp` ajoute l'en-tête `Bearer` à chaque appel et n'écrit jamais le token sur disque.
  - L'interface `Transport.appeler(methode, chemin, corps)` du lot 9 reste inchangée (aucune rupture de contrat) : c'est l'objet transport qui porte la session.
  - À la déconnexion, la session est effacée en mémoire ; les opérations `sync_operations` non résolues ne sont jamais supprimées.

## D4.3 — Correctifs de contrat avant le GUI

- [x] **A — Corriger en TDD avant le GUI (choix retenu).**
  - `client/protocole/sync.py::reconnecter` teste `machine_active`, champ inexistant dans `VerificationResponse` : utiliser `valide` et/ou `statut_machine` (valeurs réelles : `statut_machine`, `valide`, `jours_restants`). Une machine révocation doit interrompre le push sans effacer la file.
  - `POST /api/sync/push` exige `machine_id` et `horodatage_client` sur chaque opération ; `creer_operation` produit `created_at_utc` et pas de `machine_id` → mapping explicite au moment du push, sans réécrire l'historique local.
  - `GET /api/sync/pull` exige `machine_id` ; `tirer()` doit le transmettre depuis la session.
  - Aucune modification des routes serveur published : les correctifs sont côté client uniquement.

## D4.4 — Internationalisation du GUI

- Catalogue **jamais embarqué** dans l'exécutable : `GET /api/i18n/manifeste` (public, avant login) fournit langues + hash ; `GET /api/i18n/catalogue/{langue}/contenu` (JWT) fournit messages + hash vérifié ; remplissage de `cache_i18n` (table locale du lot 9) ; repli `fr` si hash invalide ou langue inconnue.
- Aucune chaîne codée en dur dans les écrans : toutes passent par le catalogue.
- 4 langues : `fr`, `en`, `sw`, `rn`.

## D4.5 — Dépendance et packaging

- [x] **A — Figer PySide6 6.12.1 (choix retenu).**
  - `requirements-gui.txt` : `pyside6==6.12.1` (version disponible sur PyPI pour Python 3.15/x86_64, vérifiée le 2026-12-05). Même version sur Linux et Windows.
  - Outil de packaging proposé : **PyInstaller** (non encore installé, à valider à l'installation) ; point d'entrée `client/gui/__main__.py` ; l'exécutable doit embarquer `client/` **et** `server/` (car `client/local/operations.py` importe `server.services.finance.empreinte_payload`).
  - Linux : `scripts/build_linux.sh`, `packaging/linux/berni-wash.spec`, `.desktop` — compilés et testés ici (Fedora).
  - Windows : `packaging/windows/berni-wash.spec`, `scripts/build_windows.ps1` — **fournis en configuration**, compilés et testés par le collègue sur Windows ; aucun installateur (`installer.iss`) sans décision explicite.

## D4.6 — Sécurité du GUI (contraintes non négociables)

- JWT en mémoire uniquement (D4.2) ; aucun secret ni clé entreprise complète dans les logs, l'interface ou un rapport de diagnostic.
- Diagnostic support affiché uniquement depuis le schéma expurgé `DiagnosticReponse` (liste blanche du lot 10) : aucun champ brut, aucune stack trace.
- Aucune donnée financière sensible en clair côté client (D2.5) : le GUI n'affiche que ce que l'API renvoie et n'écrit jamais de paiement/facture/commission directement en SQLite.
- Mises à jour : le GUI peut afficher versions/notes et enregistrer une décision via `/api/mises-a-jour/*` ; **aucune installation forcée**, même critique (politique d'urgence = décision ouverte CDC §17.8).

*Signature / date de validation éditeur : BERNIWEGI TECHNOLOGY — 2026-12-05 (choix A aux quatre questions posées).*
