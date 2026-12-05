# Recette Windows — Lot 11 (à exécuter par le collègue)

**Statut : CONFIGURATION FOURNIE — BUILD ET TESTS NON EXÉCUTÉS ICI.**
**Environnement cible :** poste Windows du collègue intégré au projet.

## 1. Pourquoi ce document existe

Le propriétaire travaille sur Fedora/Linux et ne peut pas compiler la version Windows. Le code GUI est partagé et identique des deux côtés ; seuls les fichiers de build diffèrent. **La réussite des tests sur Linux n'établit pas l'acceptation sur Windows** : celle-ci doit être exécutée sur le poste Windows.

## 2. Commandes (PowerShell, sur le poste Windows)

```powershell
python -m venv .venv-build
.\.venv-build\Scripts\python -m pip install -r requirements.txt -r requirements-gui.txt
.\.venv-build\Scripts\python -m pytest -q --tb=short
.\.venv-build\Scripts\python -m client.gui
.\scripts\build_windows.ps1
```

Version figée : `pyside6==6.12.1` (`requirements-gui.txt`), identique à Linux (D4.5).

## 3. Contrôles à réaliser sur place

- [ ] L'exécutable `dist/berni-wash-manager-windows/berni-wash-manager.exe` démarre.
- [ ] L'écran de login s'affiche avec les libellés du catalogue i18n (aucune chaîne codée en dur).
- [ ] Aucun secret ni JWT n'est écrit sur disque ni affiché (D4.2/D4.6).
- [ ] La connexion à l'API distante fonctionne avec le certificat TLS du serveur.
- [ ] Le bouton support crée un ticket via `/api/support/tickets` et affiche le diagnostic expurgé.
- [ ] Aucun installateur n'est utilisé (décision D4.5) : distribution par dossier `dist/`.

## 4. Compte-rendu attendu

Remplir ici par le collègue, avec commandes et sorties réelles :

| Étape | Commande | Résultat |
|---|---|---|
| Tests | `python -m pytest -q` | *à remplir sur Windows* |
| Démarrage GUI | `python -m client.gui` | *à remplir sur Windows* |
| Build | `./scripts/build_windows.ps1` | *à remplir sur Windows* |
| Acceptation cible | contrôles §3 | **NON PERFORMÉE ici** |

> Ne pas annoncer la version Windows livrée sans ces preuves exécutées sur le poste Windows.
