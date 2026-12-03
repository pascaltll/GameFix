"""Motor de GameFix: recetas → plan de archivos → aplicar (con copia de lo que se sustituye) → deshacer.

Reglas:
- Nunca se borra un archivo original del juego: antes de sustituirlo se copia a backups/<receta>/ (solo la primera vez).
- Deshacer devuelve los originales y quita solo los archivos que puso GameFix y que siguen intactos (si el usuario los
  cambió, se dejan y se avisa).
- Si el archivo de destino ya es idéntico al del parche (parche puesto a mano antes, como Dead Space), no se toca: se
  «adopta» y se anota como añadido por el parche.
- No se parchea con el juego abierto.
"""
import fnmatch
import json
import os
import shutil
import tempfile
import time
import zipfile

from . import paths, sources, steam


class FixError(Exception):
    pass


# ---------- recetas ----------

REQUIRED = ("id", "name", "game", "appid", "source", "install")


def validate_recipe(r: dict) -> list:
    """Puro (probado): lista de errores de una receta (vacía si está bien)."""
    errs = ["falta «%s»" % k for k in REQUIRED if k not in r]
    if errs:
        return errs
    if not isinstance(r["install"], list) or not r["install"]:
        errs.append("«install» debe ser una lista con pasos")
    for i, st in enumerate(r.get("install") or []):
        if not isinstance(st, dict) or "from" not in st:
            errs.append("paso %d sin «from»" % (i + 1))
            continue
        to = str(st.get("to", ""))
        if to.startswith("/") or ".." in to.replace("\\", "/").split("/"):
            errs.append("paso %d: destino fuera de la carpeta del juego" % (i + 1))
    if r["source"].get("type") not in ("local", "github-release"):
        errs.append("fuente desconocida")
    return errs


def load_recipes() -> dict:
    out = {}
    for d in paths.recipes_dirs():
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(".json"):
                continue
            try:
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    r = json.load(fh)
            except (OSError, ValueError) as e:
                paths.log("receta ilegible", f, e)
                continue
            errs = validate_recipe(r)
            if errs:
                paths.log("receta con errores", f, "; ".join(errs))
                continue
            out[r["id"]] = r
    return out


# ---------- estado ----------

def _state_path():
    return os.path.join(paths.state_dir(), "applied.json")


def load_state() -> dict:
    try:
        with open(_state_path(), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_state(st: dict):
    os.makedirs(paths.state_dir(), exist_ok=True)
    tmp = _state_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(st, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, _state_path())


# ---------- plan ----------

def resolve_vars(recipe: dict, game_dir: str) -> dict:
    """Variables de destino, p. ej. {main}: la subcarpeta que contiene pak0.pk3 (main, Main o MAIN según la copia)."""
    out = {}
    for name, spec in (recipe.get("vars") or {}).items():
        val = None
        for cand in spec.get("candidates", []):
            if os.path.exists(os.path.join(game_dir, cand, spec.get("contains", ""))):
                val = cand
                break
        if val is None:
            if spec.get("default") is not None:
                val = spec["default"]
            else:
                raise FixError("No encuentro la carpeta «%s» en el juego (¿es la carpeta correcta?)" % name)
        out[name] = val
    return out


def _safe_rel(p: str) -> str:
    p = p.replace("\\", "/").lstrip("/")
    parts = [x for x in p.split("/") if x not in ("", ".")]
    if ".." in parts:
        raise FixError("ruta peligrosa en el parche: " + p)
    return "/".join(parts)


def build_plan(recipe: dict, src_root: str, game_dir: str) -> list:
    """Lista de (origen absoluto, destino relativo al juego). Un `from` con * copia todos los archivos que encajen
    (`**` = también subcarpetas, conservando la estructura bajo la parte fija)."""
    vars_ = resolve_vars(recipe, game_dir)
    plan = []
    all_files = []
    for root, _dirs, files in os.walk(src_root):
        for f in files:
            all_files.append(os.path.relpath(os.path.join(root, f), src_root).replace(os.sep, "/"))
    all_files.sort()
    for st in recipe["install"]:
        pat = st["from"]
        to = _safe_rel(str(st.get("to", "")).format(**vars_)) if st.get("to") else ""
        hits = []
        if any(c in pat for c in "*?["):
            fixed = pat.split("*")[0].rsplit("/", 1)[0] if "/" in pat.split("*")[0] else ""
            for rel in all_files:
                ok = fnmatch.fnmatch(rel, pat) if "**" in pat else (fnmatch.fnmatch(rel, pat) and rel.count("/") == pat.count("/"))
                if ok:
                    sub = rel[len(fixed) + 1:] if fixed else rel
                    if "**" not in pat:
                        sub = os.path.basename(rel)
                    hits.append((rel, sub))
        elif pat in all_files:
            hits.append((pat, os.path.basename(pat)))
        if not hits and not st.get("optional"):
            raise FixError("El parche no trae «%s» (¿archivo distinto al esperado?)" % pat)
        for rel, sub in hits:
            dst = _safe_rel((to + "/" + sub) if to else sub)
            plan.append((os.path.join(src_root, rel), dst))
    seen, out = set(), []
    for s, d in plan:
        if d.lower() not in seen:
            seen.add(d.lower())
            out.append((s, d))
    return out


def _extract(zpath: str, dest: str):
    with zipfile.ZipFile(zpath) as z:
        for m in z.infolist():
            name = _safe_rel(m.filename)
            if not name or m.is_dir():
                continue
            target = os.path.join(dest, name)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(m) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


def _src_root(recipe: dict, tmp: str) -> str:
    strip = recipe.get("strip")  # carpeta superior del zip a saltar (admite *): «iortcw-*-win-x64»
    if strip:
        for d in sorted(os.listdir(tmp)):
            if fnmatch.fnmatch(d, strip) and os.path.isdir(os.path.join(tmp, d)):
                return os.path.join(tmp, d)
        raise FixError("El parche no tiene la carpeta «%s»" % strip)
    return tmp


# ---------- acciones ----------

def find(recipe: dict):
    """(juego, motivo). Una carpeta sin los archivos de `detect` no cuenta como instalada (Steam desinstaló el juego y
    quedaron restos de un parche, como RTCW)."""
    g = steam.find_game(recipe["appid"], recipe.get("installdir", ""))
    if not g:
        return None, "%s no está instalado" % recipe["game"]
    for f in recipe.get("detect") or []:
        if not os.path.exists(os.path.join(g["dir"], f)):
            return None, "%s no está instalado (en su carpeta falta «%s»)" % (recipe["game"], f)
    return g, ""


def locate(recipe: dict) -> dict:
    g, why = find(recipe)
    if not g:
        raise FixError(why)
    return g


def apply(recipe: dict, dry_run: bool = False, cfg: dict | None = None) -> dict:
    cfg = cfg or paths.load_config()
    g = locate(recipe)
    gd = g["dir"]
    if not dry_run and steam.game_running(gd):
        raise FixError("Cierra %s antes de parchearlo" % recipe["game"])
    src = sources.resolve(recipe["source"], cfg)
    st = load_state()
    prev = st.get(recipe["id"]) or {}
    prev_files = {f["path"]: f for f in prev.get("files", [])}
    bdir = os.path.join(paths.backups_dir(), recipe["id"])
    with tempfile.TemporaryDirectory(prefix="gamefix-") as tmp:
        if zipfile.is_zipfile(src["path"]):
            _extract(src["path"], tmp)
        else:
            shutil.copy2(src["path"], os.path.join(tmp, os.path.basename(src["path"])))
        plan = build_plan(recipe, _src_root(recipe, tmp), gd)
        report = {"recipe": recipe["id"], "game_dir": gd, "dry_run": dry_run, "copied": [], "same": [], "backed_up": []}
        files = []
        for s, rel in plan:
            dst = os.path.join(gd, rel)
            h_new = sources.sha256(s)
            exists = os.path.isfile(dst)
            same = exists and sources.sha256(dst) == h_new
            ours = rel in prev_files
            original = exists and not same and not ours
            entry = {"path": rel, "sha256": h_new, "had_original": bool(prev_files.get(rel, {}).get("had_original"))}
            if original:
                entry["had_original"] = True
                report["backed_up"].append(rel)
                if not dry_run:
                    b = os.path.join(bdir, rel)
                    if not os.path.exists(b):  # la primera copia es la buena (la original)
                        os.makedirs(os.path.dirname(b), exist_ok=True)
                        shutil.copy2(dst, b)
            if same:
                report["same"].append(rel)
            else:
                report["copied"].append(rel)
                if not dry_run:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    tmpdst = dst + ".gamefix-tmp"
                    shutil.copy2(s, tmpdst)
                    os.replace(tmpdst, dst)
            files.append(entry)
    if not dry_run:
        st[recipe["id"]] = {"version": src.get("version") or recipe.get("version", ""), "source_sha256": src["sha256"],
                            "game_dir": gd, "applied_at": int(time.time()), "files": files}
        save_state(st)
        paths.log("aplicado", recipe["id"], "en", gd, "copiados=%d iguales=%d respaldados=%d"
                  % (len(report["copied"]), len(report["same"]), len(report["backed_up"])))
    return report


def undo(recipe: dict, dry_run: bool = False) -> dict:
    st = load_state()
    rec = st.get(recipe["id"])
    if not rec:
        raise FixError("%s no tiene este parche aplicado por GameFix" % recipe["game"])
    gd = rec["game_dir"]
    if not dry_run and steam.game_running(gd):
        raise FixError("Cierra %s antes de deshacer el parche" % recipe["game"])
    bdir = os.path.join(paths.backups_dir(), recipe["id"])
    report = {"recipe": recipe["id"], "restored": [], "removed": [], "kept_changed": [], "missing_backup": []}
    for f in rec["files"]:
        dst = os.path.join(gd, f["path"])
        cur = sources.sha256(dst) if os.path.isfile(dst) else None
        if f.get("had_original"):
            b = os.path.join(bdir, f["path"])
            if os.path.isfile(b):
                report["restored"].append(f["path"])
                if not dry_run:
                    shutil.copy2(b, dst)
            else:
                report["missing_backup"].append(f["path"])
        elif cur is None:
            continue
        elif cur == f["sha256"]:
            report["removed"].append(f["path"])
            if not dry_run:
                os.remove(dst)
        else:
            report["kept_changed"].append(f["path"])
    if not dry_run:
        if not report["missing_backup"]:
            del st[recipe["id"]]
            save_state(st)
            if os.path.isdir(bdir):  # las copias ya volvieron a su sitio: se apartan (no se borran) por si acaso
                shutil.move(bdir, bdir + ".deshecho-" + time.strftime("%Y%m%d-%H%M%S"))
        paths.log("deshecho", recipe["id"], json.dumps(report, ensure_ascii=False))
    return report


def _offline_source(recipe: dict, cfg: dict):
    """Fuente sin usar la red: el zip local o lo que ya haya en la caché de descargas. None si no hay."""
    src = recipe["source"]
    try:
        if src["type"] == "local":
            return sources.resolve(src, cfg)
        cdir = os.path.join(paths.cache_dir(), "downloads", src["repo"].replace("/", "_"))
        cached = sorted(f for f in os.listdir(cdir) if fnmatch.fnmatch(f, src["asset"])) if os.path.isdir(cdir) else []
        if cached:
            p = os.path.join(cdir, cached[-1])
            return {"path": p, "version": "", "sha256": sources.sha256(p)}
    except (sources.SourceError, OSError):
        pass
    return None


def already_present(recipe: dict, game_dir: str, cfg: dict | None = None) -> bool:
    """¿Están ya en el juego todos los archivos del parche, idénticos? (puesto a mano antes de GameFix)."""
    src = _offline_source(recipe, cfg or paths.load_config())
    if not src:
        return False
    try:
        with tempfile.TemporaryDirectory(prefix="gamefix-") as tmp:
            if not zipfile.is_zipfile(src["path"]):
                return False
            _extract(src["path"], tmp)
            plan = build_plan(recipe, _src_root(recipe, tmp), game_dir)
            return bool(plan) and all(os.path.isfile(os.path.join(game_dir, d))
                                      and sources.sha256(os.path.join(game_dir, d)) == sources.sha256(s) for s, d in plan)
    except (FixError, OSError, zipfile.BadZipFile):
        return False


def status(recipe: dict) -> dict:
    """Estado: no_instalado | sin_aplicar | ya_puesto (idéntico, puesto a mano) | aplicado | modificado (cambiado desde que se aplicó)."""
    out = {"id": recipe["id"], "name": recipe["name"], "game": recipe["game"], "appid": str(recipe["appid"])}
    rec = load_state().get(recipe["id"])
    g, why = find(recipe)
    out["installed"] = bool(g)
    if not g:
        out["why"] = why
    out["in_steam"] = bool(g and g["in_steam"])
    if g:
        out["game_dir"] = g["dir"]
    if rec:
        bad = [f["path"] for f in rec["files"]
               if not os.path.isfile(os.path.join(rec["game_dir"], f["path"]))
               or sources.sha256(os.path.join(rec["game_dir"], f["path"])) != f["sha256"]]
        out["state"] = "modificado" if bad else "aplicado"
        out["changed"] = bad
        out["version"] = rec.get("version", "")
        out["applied_at"] = rec.get("applied_at")
    else:
        out["state"] = ("ya_puesto" if already_present(recipe, g["dir"]) else "sin_aplicar") if g else "no_instalado"
    return out
