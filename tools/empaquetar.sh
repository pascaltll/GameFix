#!/usr/bin/env bash
# Uso: tools/empaquetar.sh [version]   → out/GameFix-<version>.zip (plugin de Decky) + out/SHA256SUMS
# Compila el panel (pnpm build) y mete motor, recetas y backend. Sin node_modules ni pruebas.
set -e
cd "$(dirname "$0")/.."
V="${1:-$(sed -n 's/^__version__ = "\(.*\)"/\1/p' gamefix/__init__.py)}"
python3 - "$V" <<'PY'
import json, sys
p = json.load(open("package.json")); p["version"] = sys.argv[1]
json.dump(p, open("package.json", "w"), indent=2); open("package.json", "a").write("\n")
PY
pnpm run -s build >/dev/null
mkdir -p out
N="GameFix-$V"
rm -f "out/$N.zip"
TMP="$(mktemp -d)"; mkdir "$TMP/GameFix"
cp -r plugin.json package.json main.py LICENSE README.md CHANGELOG.md gamefix recipes bin "$TMP/GameFix/"
mkdir "$TMP/GameFix/dist" && cp dist/index.js "$TMP/GameFix/dist/"
find "$TMP" -name __pycache__ -prune -exec rm -rf {} +
(cd "$TMP" && zip -qr "$OLDPWD/out/$N.zip" GameFix)
(cd out && sha256sum "$N.zip" > "$N.zip.sha256" && sha256sum GameFix-*.zip > SHA256SUMS)
rm -rf "$TMP"
echo "out/$N.zip"
