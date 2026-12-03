#!/usr/bin/env bash
# Instala un zip de GameFix en QAM Rail desde la terminal, con la misma tubería que «Instalar desde .zip»:
# prepara aparte, cambia la carpeta (la anterior queda en qam-apps/.previous/), ejecuta install.sh y, si falla, vuelve atrás.
# Uso: tools/instalar.sh dist/gamefix-dev-0.1.0-dev.1.zip      (o --dev N: empaqueta e instala ese número)
#      tools/instalar.sh --ultimo                                     (el zip más reciente de dist/)
# Si la app estaba abierta, la cierra antes y la vuelve a abrir después (en ventana).
set -e
# Ruta del zip relativa a donde se llamó (antes de cambiar de carpeta).
case "$1" in ""|--*) ;; *) [ -f "$1" ] && set -- "$(realpath "$1")" "${@:2}";; esac
cd "$(dirname "$0")/.."
REPO="$PWD"
if [ "$1" = "--dev" ]; then ZIP="$(bash tools/empaquetar.sh --dev "$2" | tail -1)"
elif [ "$1" = "--ultimo" ] || [ -z "$1" ]; then ZIP="$(ls -t dist/gamefix*.zip | head -1)"
else ZIP="$1"; fi
[ -f "$ZIP" ] || { echo "No encuentro $ZIP" >&2; exit 2; }
ZIP="$(realpath "$ZIP")"
QR=""
for d in "$HOME/homebrew/plugins/qam-rail-dev" "$HOME/homebrew/plugins/qam-rail"; do [ -f "$d/py_modules/qam_pipeline.py" ] && { QR="$d"; break; }; done
[ -n "$QR" ] || { echo "No encuentro QAM Rail instalado (py_modules/qam_pipeline.py)" >&2; exit 2; }
SET="$HOME/homebrew/settings/$(basename "$QR")"
echo "Instalando $(basename "$ZIP") con $(basename "$QR")…"
python3 -I - "$ZIP" "$HOME/homebrew/qam-apps" "$QR/py_modules" "$SET/apps.json" <<'PY'
import json, os, shlex, subprocess, sys, time
zip_path, apps_dir, mods, reg_path = sys.argv[1:]
sys.path.insert(0, mods)
import qam_apps, qam_pipeline
staged = qam_pipeline.stage_zip(zip_path, apps_dir, None, None, None, os.path.expanduser("~"))
man, chk = staged["manifest"], staged["check"]
if chk["errors"]:
    sys.exit("manifiesto con errores: " + "; ".join(chk["errors"]))
app_id = man["id"]
had_prev = os.path.isdir(os.path.join(apps_dir, app_id))
dest = os.path.join(apps_dir, app_id)
was_open = False
if had_prev and os.path.isfile(os.path.join(dest, "launcher.sh")):
    r = subprocess.run(["bash", os.path.join(dest, "launcher.sh"), "status"], capture_output=True, text=True, timeout=15)
    was_open = r.returncode == 0 and '"vista": true' in (r.stdout or "")
    subprocess.run(["bash", os.path.join(dest, "launcher.sh"), "stop"], capture_output=True, timeout=30)
new = qam_pipeline.commit(staged, apps_dir)
try:
    if new.get("install") and os.path.isfile(os.path.join(new["path"], new["install"])):
        print(f"  ejecutando {new['install']}…")
        p = subprocess.run(["bash", os.path.join(new["path"], new["install"])], cwd=new["path"], capture_output=True, text=True, timeout=600)
        with open(os.path.join(new["path"], "qam-install.log"), "w", encoding="utf-8") as fh:
            fh.write(p.stdout + p.stderr)
        if p.returncode != 0:
            raise RuntimeError(f"install.sh falló ({p.returncode}): {(p.stdout + p.stderr).strip()[-300:]}")
except Exception as e:
    back = qam_apps.discard_new(apps_dir, app_id, had_prev)
    sys.exit(f"ERROR: {e}\n  vuelto a {back.get('version') if back else 'nada (era la primera vez)'}")
qam_apps.finish_install(apps_dir, app_id)
try:
    with open(reg_path, encoding="utf-8") as fh:
        reg = json.load(fh)
except (OSError, ValueError):
    reg = {}
reg.setdefault(app_id, {}).update({"path": new["path"], "version": new.get("version"), "installed_at": time.time(),
                                   "source": os.path.basename(zip_path), "sha256": staged["verify"].get("sha256"), "last_error": None})
os.makedirs(os.path.dirname(reg_path), exist_ok=True)
with open(reg_path, "w", encoding="utf-8") as fh:
    json.dump(reg, fh, ensure_ascii=False, indent=1)
print(f"  listo: {new.get('name')} {new.get('version')} en {new['path']}" + (" (la anterior quedó en .previous/)" if had_prev else ""))
if was_open:
    subprocess.run(["bash", os.path.join(new["path"], "launcher.sh"), "open"], capture_output=True, timeout=60)
    print("  estaba abierta: vuelta a abrir")
PY
