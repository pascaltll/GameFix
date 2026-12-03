#!/usr/bin/env bash
# Instala el plugin en Decky: tools/instalar.sh [out/GameFix-X.zip]  (por defecto el más nuevo de out/)
# Guarda la copia anterior en ~/homebrew/gamefix-backups/, copia con sudo y reinicia Decky (plugin_loader) una vez.
# Lo ejecuta el usuario: pide la contraseña de sudo.
set -euo pipefail
cd "$(dirname "$0")/.."
ZIP="${1:-$(ls -t out/GameFix-*.zip 2>/dev/null | head -1)}"
[ -f "$ZIP" ] || { echo "No encuentro el zip (empaqueta con tools/empaquetar.sh)" >&2; exit 2; }
DEST="$HOME/homebrew/plugins/GameFix"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
unzip -q "$ZIP" -d "$TMP"
[ -f "$TMP/GameFix/plugin.json" ] || { echo "El zip no tiene GameFix/plugin.json" >&2; exit 2; }
if [ -d "$DEST" ]; then
  B="$HOME/homebrew/gamefix-backups/$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$B" && cp -r "$DEST" "$B/" && echo "Copia de la versión anterior: $B"
fi
sudo mkdir -p "$DEST"
sudo cp -r "$TMP/GameFix/." "$DEST/"
echo "Instalado $(basename "$ZIP") en $DEST. Reiniciando Decky…"
sudo sh -c 'k=/sys/fs/cgroup/system.slice/plugin_loader.service/cgroup.kill; systemctl stop plugin_loader; [ -e $k ] && echo 1 > $k; sleep 1; systemctl start plugin_loader'
echo "Listo. GameFix aparece en la columna de plugins del QAM."
