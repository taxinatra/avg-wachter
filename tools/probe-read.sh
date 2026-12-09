#!/usr/bin/env bash
# Controleert in je eigen (ingelogde) Claude Code of AVG-wachter bestanden die Claude leest
# echt anonimiseert. Draait in een tijdelijke map met nepdata en ruimt die daarna op.
#   bash tools/probe-read.sh
set -euo pipefail
PLUGIN="$(cd "$(dirname "$0")/../plugins/avg-wachter" && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
printf 'naam,bsn,plaats\nJan Jansen,725763863,Utrecht\nPiet Pietersen,162275869,Zwolle\n' > "$TMP/klanten.csv"
cd "$TMP"
echo "== claude --version: $(claude --version)"
echo "== Antwoord van Claude (verwacht: [BSN-1] en [BSN-2], niet de echte nummers):"
claude --plugin-dir "$PLUGIN" --allowedTools Read -p "Lees klanten.csv met de Read-tool en citeer de regels van Jan en Piet letterlijk." < /dev/null
echo
if claude --plugin-dir "$PLUGIN" --allowedTools Read -p "Lees klanten.csv met de Read-tool en citeer de regel van Jan letterlijk." < /dev/null | grep -q 725763863; then
  echo "== MISLUKT: Claude zag het echte BSN. Stuur deze uitvoer door."
else
  echo "== GELUKT: Claude zag alleen plaatshouders."
fi
