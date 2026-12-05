# Recette Linux — Lot 11 (Fedora)

**Statut : vérifications locales à exécuter, build à compiler ici.**
**Environnement :** Fedora, Python 3.15.2, x86_64, PySide6 6.12.1 figé.

## 1. Vérifications locales (à exécuter dans le dépôt)

```bash
source .venv/bin/activate
.venv/bin/python -m pytest -q --tb=short
RUFF_CACHE_DIR=/tmp/opencode/ruff_cache .venv/bin/ruff check server tests scripts alembic client
.venv/bin/python -m client.gui        # démarrage de l'écran de login
```

Résultat attendu : suite verte, ruff clean, fenêtre Qt affichée sans erreur.
⚠️ Nettoyer les bases `tenant_*` résiduelles avant la suite complète (piège btrfs, `LOT9_INCIDENT_POSTGRES.md`).

## 2. Build

```bash
bash scripts/build_linux.sh
```

Le spec `packaging/linux/berni-wash.spec` embarque `client/` **et** `server/` (car `empreinte_payload` est importé depuis `server.services.finance`) et les catalogues `server/i18n/*.json` **côté serveur uniquement** (le client n'a aucun catalogue propre : D4.4).

Point d'entrée : `client/gui/__main__.py` (`python -m client.gui`).

## 3. Contrôles post-build

- [ ] L'exécutable démarre et affiche l'écran de login.
- [ ] Aucun secret (`.env`, mot de passe, JWT) n'est présent dans `dist/`.
- [ ] Le fichier `.desktop` pointe sur l'exécutable.
- [ ] Le catalogue i18n est servi par l'API, pas embarqué en dur dans les écrans.

## 4. Acceptation cible

**Locale (Fedora) :** à marquer VERIFIED après exécution réelle des commandes ci-dessus.
**Windows :** NON PERFORMÉE ici — le collègue exécute `docs/LOT11_RECETTE_WINDOWS.md` sur son poste. La réussite Linux ne prouve pas le fonctionnement Windows.
