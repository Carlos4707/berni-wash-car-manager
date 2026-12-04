#!/usr/bin/env bash
# Empêche la mise en veille / l'extinction de la machine pendant les sessions de travail.
# Utilise systemd-inhibit (Wayland/X11) : aucun réglage permanent n'est modifié.
# Arrêt : tuer le processus (pkill -f "systemd-inhibit.*Berni-Wash") ou Ctrl-C.

set -euo pipefail

RAISON="Berni-Wash — session de développement en cours"
MODE="${1:-}"

if [ "$MODE" = "--stop" ]; then
    pkill -f "systemd-inhibit.*$RAISON" || true
    echo "Surveillance anti-veille arrêtée."
    exit 0
fi

echo "Anti-veille actif : $RAISON"
echo " Pour arrêter : $0 --stop"

exec systemd-inhibit \
    --what="sleep:shutdown:idle" \
    --who="Berni-Wash" \
    --why="$RAISON" \
    --mode=block \
    bash -c 'while true; do sleep 60; done'
