#!/usr/bin/env bash
# Uso: tools/empaquetar.sh [version]           → dist/gamefix-<version>.zip (estable: QAM la actualiza desde las releases)
#      tools/empaquetar.sh --dev N [version]   → dist/gamefix-dev-<version>-dev.N.zip (canal de desarrollo, «GameFix Dev»)
# Deja también dist/SHA256SUMS y el .sha256 de cada zip.
set -e
cd "$(dirname "$0")/.."
DEV=""
if [ "$1" = "--dev" ]; then DEV="$2"; shift 2; [ -n "$DEV" ] || { echo "falta el número: --dev N" >&2; exit 2; }; fi
V="${1:-$(sed -n 's/^__version__ = "\(.*\)"/\1/p' gamefix/__init__.py)}"
mkdir -p dist
if [ -n "$DEV" ]; then N="gamefix-dev-$V-dev.$DEV"; ID=gamefix-dev; NAME="GameFix Dev"; GROUP="Desarrollo"; VER="$V-dev.$DEV"
else N="gamefix-$V"; ID=gamefix; NAME="GameFix"; GROUP="Juegos"; VER="$V"; fi
rm -f "dist/$N.zip"
TMP="$(mktemp -d)"; mkdir "$TMP/$ID"
cp -r LICENSE README.md CHANGELOG.md install.sh bin gamefix recipes tests "$TMP/$ID/"
python3 - "$TMP/$ID/qam-app.json" "$ID" "$NAME" "$GROUP" "$VER" "$DEV" <<'PY'
import json, sys
out, app_id, name, group, ver, dev = sys.argv[1:]
m = {
    "schema": 1, "id": app_id, "name": name, "version": ver, "group": group,
    "description": ("Canal de desarrollo de GameFix." if dev else "Parches y arreglos de juegos de Steam con un toque, con copia y deshacer."),
    "launch": "bin/gamefix", "launch_options": "", "install": "install.sh",
    "data_dirs": ["~/.config/gamefix", "~/.local/share/gamefix", "~/.local/state/gamefix", "~/.cache/gamefix"],
    "keep": [], "status": "bin/gamefix --qam-status",
    "actions": [{"label": "Aplicar pendientes", "args": "aplicar-pendientes"}],
    "min_qam_rail": "0.51.0",
}
if not dev:
    m["update"] = {"provider": "github-release", "repo": "pascaltll/GameFix", "asset": "gamefix-[0-9]*.zip",
                   "checksum": "SHA256SUMS", "channel": "stable"}
json.dump(m, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
find "$TMP" -name __pycache__ -prune -exec rm -rf {} +
(cd "$TMP" && zip -qr "$OLDPWD/dist/$N.zip" "$ID")
(cd dist && sha256sum "$N.zip" > "$N.zip.sha256" && sha256sum gamefix*.zip > SHA256SUMS)
rm -rf "$TMP"
echo "dist/$N.zip"
