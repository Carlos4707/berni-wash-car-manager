#!/usr/bin/env bash
# Build Linux (Lot 11) — exécuté sur Fedora par le propriétaire du projet.
# Aucun secret, aucun mot de passe : tout est lu depuis .env au runtime.
set -euo pipefail

RACINE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RACINE"

if [[ ! -f .env ]]; then
  echo "ERREUR : .env absent (secrets d'exécution, non versionné)." >&2
  exit 1
fi

python3 -m venv .venv-build
.venv-build/bin/python -m pip install --upgrade pip
.venv-build/bin/python -m pip install -r requirements.txt -r requirements-gui.txt
.venv-build/bin/python -m pip install pyinstaller

.venv-build/bin/pyinstaller \
  --clean --noconfirm \
  --paths "$RACINE" \
  packaging/linux/berni-wash.spec

echo "Build Linux terminé dans dist/ (à tester sur le poste Fedora)."
