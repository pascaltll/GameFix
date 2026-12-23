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
import hashlib
import subprocess
import zipfile

from . import generadores, ini, paths, sources, steam, steaminput


class FixError(Exception):
    pass


# ---------- recetas ----------

REQUIRED = ("id", "name", "game", "appid")
CATEGORIES = ("graficos", "controles", "estabilidad", "motor", "rendimiento", "audio", "contenido")
COMPAT = ("funciona", "parcial", "sin_probar", "no_funciona")


def validate_recipe(r: dict) -> list:
    """Puro (probado): lista de errores de una receta (vacía si está bien). Una receta puede copiar archivos (`install` +
    `source`), editar .ini (`ini`) y/o pedir opciones de lanzamiento (`launch_options`); al menos una de las tres."""
    errs = ["falta «%s»" % k for k in REQUIRED if k not in r]
    if errs:
        return errs
    if not (r.get("install") or r.get("ini") or r.get("launch_options") or r.get("patch") or r.get("generate") or r.get("steaminput")):
        return ["la receta no hace nada (ni «install», ni «ini», ni «patch», ni «generate», ni «steaminput», ni «launch_options»)"]
    si = r.get("steaminput")
    if si is not None:
        if not isinstance(si, dict) or not isinstance(si.get("botones"), dict) or not si.get("titulo"):
            errs.append("«steaminput» necesita «titulo» y «botones»")
        else:
            bad = [k for k in si["botones"] if k not in steaminput.ENTRADAS]
            if bad:
                errs.append("steaminput: botón desconocido: %s" % ", ".join(bad))
    for i, g_ in enumerate(r.get("generate") or []):
        if not isinstance(g_, dict) or g_.get("type") not in generadores.GENERADORES:
            errs.append("generate %d: generador desconocido" % (i + 1))
        elif g_.get("as") is not None and (not str(g_["as"]) or "/" in str(g_["as"]) or "\\" in str(g_["as"]) or str(g_["as"]) in (".", "..")):
            errs.append("generate %d: «as» debe ser un nombre de archivo" % (i + 1))
    if r.get("install") is not None and (not isinstance(r["install"], list) or not r["install"]):
        errs.append("«install» debe ser una lista con pasos")
    if r.get("install") and not isinstance(r.get("source"), dict):
        errs.append("«install» necesita «source»")
    for i, st in enumerate(r.get("install") or []):
        if not isinstance(st, dict) or "from" not in st:
            errs.append("paso %d sin «from»" % (i + 1))
            continue
        to = str(st.get("to", ""))
        if st.get("as") is not None:
            a = str(st["as"])
            if not a or "/" in a or "\\" in a or a in (".", "..") or any(c in str(st["from"]) for c in "*?["):
                errs.append("paso %d: «as» debe ser un nombre de archivo y solo vale con un «from» sin comodines" % (i + 1))
        if to.startswith("/") or ".." in to.replace("\\", "/").split("/"):
            errs.append("paso %d: destino fuera de la carpeta del juego" % (i + 1))
        base = os.path.basename(str(st["from"]).replace("\\", "/"))
        if "*" not in base and "." in base and os.path.basename(to.replace("\\", "/").rstrip("/")) == base:
            errs.append("paso %d: «to» es una CARPETA de destino, no el nombre del archivo (usa «.» para la raíz del juego): «%s» crearía una carpeta llamada «%s»" % (i + 1, to, base))
    if r.get("source") and r["source"].get("type") not in ("local", "github-release", "url"):
        errs.append("fuente desconocida")
    if r.get("source", {}).get("only") is not None and not (isinstance(r["source"]["only"], list) and r["source"]["only"]):
        errs.append("«source.only» debe ser una lista de archivos")
    if r.get("source", {}).get("type") == "url" and not (str(r["source"].get("url", "")).startswith("https://")
                                                         and len(str(r["source"].get("sha256", ""))) == 64):
        errs.append("fuente «url»: hace falta https y «sha256»")
    if r.get("category") and r["category"] not in CATEGORIES:
        errs.append("categoría desconocida: %s" % r["category"])
    c = r.get("compat")
    if c is not None and (not isinstance(c, dict) or c.get("status") not in COMPAT):
        errs.append("«compat.status» debe ser uno de: %s" % ", ".join(COMPAT))
    for i, e in enumerate(r.get("ini") or []):
        if not isinstance(e, dict) or not all(k in e for k in ("file", "key", "value")):
            errs.append("ini %d: hacen falta «file», «key» y «value»" % (i + 1))
            continue
        f = str(e["file"])
        if f.startswith("/") or ".." in f.replace("\\", "/").split("/"):
            errs.append("ini %d: archivo fuera de la carpeta del juego" % (i + 1))
    for i, e in enumerate(r.get("patch") or []):
        errs += ["patch %d: %s" % (i + 1, m) for m in _patch_errors(e)]
    lo = r.get("launch_options")
    if lo is not None and (not isinstance(lo, str) or "%command%" not in lo):
        errs.append("«launch_options» debe incluir %command%")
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


def wine_root(game_dir: str, appid) -> str:
    """Carpeta del usuario dentro del prefijo de Wine/Proton del juego (donde guardan sus ajustes muchos juegos de Windows)."""
    return os.path.join(game_dir.split("/steamapps/common/")[0], "steamapps", "compatdata", str(appid), "pfx",
                        "drive_c", "users", "steamuser")


def abs_path(game_dir: str, rel: str, appid) -> str:
    """Ruta real de un archivo de la receta: relativa a la carpeta del juego, o «@wine/…» dentro del prefijo de Wine."""
    if rel.startswith("@wine/"):
        return os.path.join(wine_root(game_dir, appid), rel[len("@wine/"):])
    return os.path.join(game_dir, rel)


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
            if st.get("as") and len(hits) == 1:
                sub = str(st["as"])
            dst = _safe_rel((to + "/" + sub) if to else sub)
            plan.append((os.path.join(src_root, rel), dst))
    seen, out = set(), []
    for s, d in plan:
        if d.lower() not in seen:
            seen.add(d.lower())
            out.append((s, d))
    return out


SEVENZ_MAGIC = b"7z\xbc\xaf\x27\x1c"
SEVENZ_TOOLS = ("7z", "7zz", "7za", "7zr")


def is_7z(path: str) -> bool:
    try:
        with open(path, "rb") as fh:
            return fh.read(6) == SEVENZ_MAGIC
    except OSError:
        return False


def is_archive(path: str) -> bool:
    return zipfile.is_zipfile(path) or is_7z(path)


def _extract_7z(path: str, dest: str, only=None):
    """.7z con la herramienta del sistema (Python no sabe leerlo). Solo los archivos pedidos si se indican (los paquetes de
    idiomas pesan cientos de MB). Después se comprueba que nada quedó fuera de la carpeta ni es un enlace."""
    tool = next((shutil.which(t) for t in SEVENZ_TOOLS if shutil.which(t)), None)
    cmd = None
    if tool:
        cmd = [tool, "x", "-y", "-bso0", "-bsp0", "-o" + dest, path] + [str(o) for o in (only or [])]
    elif shutil.which("bsdtar"):
        cmd = ["bsdtar", "-xf", path, "-C", dest] + [str(o) for o in (only or [])]
    if not cmd:
        raise FixError("Este parche viene en .7z y falta una herramienta para abrirlo (7z, 7zz, 7za o bsdtar)")
    for o in only or []:
        _safe_rel(str(o))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise FixError("No pude abrir el .7z: %s" % (r.stderr or r.stdout).strip()[-200:])
    root = os.path.realpath(dest)
    for d, dirs, files in os.walk(dest):
        for n in dirs + files:
            f = os.path.join(d, n)
            if os.path.islink(f) or not os.path.realpath(f).startswith(root + os.sep):
                raise FixError("El .7z trae un enlace o una ruta fuera de la carpeta: «%s»" % n)


def _extract(zpath: str, dest: str, only=None):
    if is_7z(zpath):
        return _extract_7z(zpath, dest, only)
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


def _patch_errors(e) -> list:
    """Puro (probado): errores de una entrada «patch». Dos formas: {file, offset, expect, replace} (bytes en hexadecimal) o
    {file, offset, length, expect_sha256, replace}, que no guarda bytes del original (solo su huella)."""
    if isinstance(e, dict) and "derive" in e:
        errs = []
        if e["derive"] not in generadores.PARCHES:
            errs.append("«derive» desconocido")
        if not all(k in e for k in ("file", "offset", "length", "expect_sha256", "marca")):
            errs.append("«derive» necesita «file», «offset», «length», «expect_sha256» y «marca»")
        else:
            f = str(e["file"])
            if f.startswith("/") or f.startswith("@") or ".." in f.replace("\\", "/").split("/"):
                errs.append("archivo fuera de la carpeta del juego")
            try:
                if int(str(e["offset"]), 0) < 0 or int(e["length"]) <= 0:
                    errs.append("«offset» o «length» no válidos")
            except (ValueError, TypeError):
                errs.append("«offset» o «length» no son números")
            if len(str(e["expect_sha256"])) != 64:
                errs.append("«expect_sha256» debe ser un SHA-256 en hexadecimal")
        return errs
    if not isinstance(e, dict) or not all(k in e for k in ("file", "offset", "replace")) or not ("expect" in e or "expect_sha256" in e):
        return ["hacen falta «file», «offset», «replace» y «expect» (o «expect_sha256» con «length»)"]
    errs = []
    f = str(e["file"])
    if f.startswith("/") or f.startswith("@") or ".." in f.replace("\\", "/").split("/"):
        errs.append("archivo fuera de la carpeta del juego")
    try:
        off = int(str(e["offset"]), 0)
        if off < 0:
            errs.append("«offset» negativo")
    except ValueError:
        errs.append("«offset» no es un número (usa 0x… o decimal)")
    try:
        b = bytes.fromhex(str(e["replace"]))
        if "expect" in e:
            a = bytes.fromhex(str(e["expect"]))
            if not a or len(a) != len(b):
                errs.append("«expect» y «replace» deben tener los mismos bytes (y no estar vacíos)")
            elif a == b:
                errs.append("«expect» y «replace» son iguales")
        else:
            h = str(e["expect_sha256"]).lower()
            if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
                errs.append("«expect_sha256» debe ser un SHA-256 en hexadecimal")
            if int(e.get("length", -1)) != len(b) or not b:
                errs.append("«length» debe ser igual a los bytes de «replace»")
    except (ValueError, TypeError):
        errs.append("«expect», «replace» y «length» no son válidos (hexadecimal / número)")
    return errs


def _patch_bytes(e) -> tuple:
    """(desplazamiento, bytes originales o None, bytes nuevos, huella SHA-256 de los originales o None)."""
    exp = bytes.fromhex(str(e["expect"])) if "expect" in e else None
    sha = str(e["expect_sha256"]).lower() if "expect_sha256" in e else None
    return int(str(e["offset"]), 0), exp, bytes.fromhex(str(e["replace"])), sha


def _concrete(e: dict, original: bytes) -> dict:
    """Un parche `derive` se calcula con los bytes originales del equipo (el repositorio no lleva texto del juego): devuelve
    la entrada con `replace` ya puesto, o la misma entrada si no era derivada."""
    if "derive" not in e:
        return e
    try:
        new = generadores.PARCHES[e["derive"]](original, str(e.get("fondo") or ""))
    except generadores.GeneradorError as ex:
        raise FixError(str(ex))
    return dict(e, replace=new.hex())


def _derive_state(e: dict, path: str):
    """'otra' | 'original' | 'puesto' | 'anterior' según los bytes que hay hoy en el archivo. 'anterior' = lo puso una versión
    previa de la receta (clave opcional «marcas_previas»): se puede actualizar o deshacer con la copia de seguridad."""
    cur = _read_at(path, int(str(e["offset"]), 0), int(e["length"]))
    if str(e["marca"]).encode("utf-8") in cur:
        return "puesto", cur
    if hashlib.sha256(cur).hexdigest() == str(e["expect_sha256"]).lower():
        return "original", cur
    if any(str(m).encode("utf-8") in cur for m in e.get("marcas_previas") or []):
        return "anterior", cur
    return "otra", cur


def _derive_original(e: dict, bdir: str, rel: str):
    """Bytes originales de un parche `derive` en la copia de seguridad, o None si no está o no es la buena."""
    b = os.path.join(bdir, rel)
    if not os.path.isfile(b):
        return None
    orig = _read_at(b, int(str(e["offset"]), 0), int(e["length"]))
    return orig if hashlib.sha256(orig).hexdigest() == str(e["expect_sha256"]).lower() else None


def _read_at(path: str, off: int, n: int) -> bytes:
    with open(path, "rb") as fh:
        fh.seek(off)
        return fh.read(n)


def _write_at(path: str, off: int, data: bytes) -> None:
    """Cambia unos bytes sin dejar el archivo a medias: copia, edita la copia y la pone en su sitio."""
    tmp = path + ".gamefix-tmp"
    shutil.copy2(path, tmp)
    with open(tmp, "r+b") as fh:
        fh.seek(off)
        fh.write(data)
    os.replace(tmp, path)


def _generated_plan(recipe: dict, gd: str, tmp: str) -> list:
    """Fabrica en `tmp` los archivos de `generate` (arte del juego + dibujo propio, que no se publica) y los devuelve como
    (origen, destino relativo al juego), igual que `build_plan`."""
    out = []
    for g_ in recipe.get("generate") or []:
        d = os.path.join(tmp, "__generado__")
        os.makedirs(d, exist_ok=True)
        try:
            p = generadores.generar(g_["type"], gd, d, str(g_.get("as") or ""))
        except generadores.GeneradorError as e:
            raise FixError(str(e))
        to = _safe_rel(str(g_.get("to", ""))) if g_.get("to") else ""
        name = os.path.basename(p)
        out.append((p, _safe_rel((to + "/" + name) if to else name)))
    return out


def _apply_patches(recipe, gd, files, prev, bdir, report, dry_run):
    """Parches binarios: solo si en el desplazamiento están justo los bytes esperados (o ya los nuevos). Antes del primer
    cambio guarda el archivo original entero."""
    edits = recipe.get("patch") or []
    if not edits:
        return
    prev_files = {f["path"]: f for f in prev.get("files", [])}
    by_path = {f["path"]: f for f in files}
    todo = []
    for e in edits:
        rel = _safe_rel(str(e["file"]))
        dst = os.path.join(gd, rel)
        if not os.path.isfile(dst):
            raise FixError("No existe «%s» en el juego" % rel)
        if "derive" in e:
            est, cur0 = _derive_state(e, dst)
            if est == "otra":
                raise FixError("«%s» no tiene el contenido esperado: es otra versión del archivo y no se toca" % rel)
            if est == "puesto":
                report["patch_same"].append("%s @%s" % (rel, e["offset"]))
                continue
            if est == "anterior":
                orig = _derive_original(e, bdir, rel)
                if orig is None:
                    raise FixError("«%s» lleva una versión anterior de este parche y falta la copia del original: no se toca" % rel)
                e = dict(_concrete(e, orig), expect=cur0.hex())
                e.pop("expect_sha256", None)
            else:
                e = _concrete(e, cur0)
        off, exp, rep, sha = _patch_bytes(e)
        cur = _read_at(dst, off, len(rep))
        if cur == rep:
            report["patch_same"].append("%s @0x%X" % (rel, off))
        elif (exp is not None and cur == exp) or (sha and hashlib.sha256(cur).hexdigest() == sha):
            report["patch_changes"].append({"file": rel, "offset": "0x%X" % off, "old": exp.hex(" ") if exp is not None and len(exp) <= 16 else "(%d bytes, huella %s…)" % (len(cur), (sha or hashlib.sha256(cur).hexdigest())[:12]),
                                            "new": rep.hex(" ") if len(rep) <= 16 else "(%d bytes nuevos)" % len(rep)})
            todo.append((rel, dst, off, rep))
        else:
            raise FixError("«%s» @0x%X no tiene los bytes esperados: es otra versión del archivo y no se toca" % (rel, off))
    if dry_run:
        return
    for rel, dst, off, rep in todo:
        entry = by_path.get(rel)
        if entry is None:
            prevf = prev_files.get(rel)
            entry = {"path": rel, "sha256": "", "had_original": True, "patch": True}
            b = os.path.join(bdir, rel)
            if not prevf and not os.path.exists(b):
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(dst, b)
                report["backed_up"].append(rel)
            files.append(entry)
            by_path[rel] = entry
        entry["patch"] = True
        _write_at(dst, off, rep)
    for rel in {r for r, _, _, _ in todo} | {str(e["file"]) for e in edits}:
        rel = _safe_rel(rel)
        if rel in by_path and by_path[rel].get("patch"):
            by_path[rel]["sha256"] = sources.sha256(os.path.join(gd, rel))
        elif rel not in by_path:  # ya estaba parcheado a mano: se anota para poder ver si cambia
            files.append({"path": rel, "sha256": sources.sha256(os.path.join(gd, rel)), "had_original": False, "patch": True, "manual": True})
            by_path[rel] = files[-1]


def _apply_steaminput(recipe, prev, bdir, report, dry_run):
    si = recipe.get("steaminput")
    if not si:
        return prev.get("steaminput") or []
    try:
        ent = steaminput.aplicar(recipe["appid"], si["titulo"], si["botones"], bdir, prev.get("steaminput"), dry_run, si.get("raton"), plantilla=si.get("plantilla", "wasd"))
    except steaminput.SteamInputError as e:
        raise FixError(str(e))
    report["steaminput"] = [os.path.basename(e["ruta"]) for e in ent if e["clase"] == "layout"]
    return ent


def _patch_present(recipe: dict, game_dir: str) -> bool:
    try:
        for e in recipe.get("patch") or []:
            p = os.path.join(game_dir, _safe_rel(str(e["file"])))
            if "derive" in e:
                if not os.path.isfile(p) or _derive_state(e, p)[0] != "puesto":
                    return False
                continue
            off, _exp, rep, _sha = _patch_bytes(e)
            if not os.path.isfile(p) or _read_at(p, off, len(rep)) != rep:
                return False
        return True
    except (FixError, OSError, KeyError, ValueError):
        return False


def _apply_ini(recipe, gd, plan, files, prev, bdir, report, dry_run):
    """Ediciones de .ini, después de copiar los archivos. Si el .ini lo trae el parche, se edita la copia ya puesta (en una
    prueba, la del parche). Si es del juego, se guarda el original entero antes del primer cambio. Devuelve lo cambiado con
    su valor anterior (para deshacer clave a clave si el usuario tocó el archivo después)."""
    edits = recipe.get("ini") or []
    if not edits:
        return prev.get("ini") or []
    vars_ = resolve_vars(recipe, gd)
    planned = {d: s_ for s_, d in plan}
    by_path = {f["path"]: f for f in files}
    prev_log = {(e["file"], e["section"].lower(), e["key"].lower()): e for e in prev.get("ini") or []}
    log = []
    texts = {}
    for e in edits:
        rel = _safe_rel(str(e["file"]).format(**vars_))
        dst = abs_path(gd, rel, recipe.get("appid"))
        if rel not in texts:
            if dry_run and rel in planned:
                texts[rel] = ini.read(planned[rel])
            elif os.path.isfile(dst):
                texts[rel] = ini.read(dst)
            elif e.get("create"):
                texts[rel] = ""
            else:
                raise FixError("No existe «%s» en el juego (¿falta arrancarlo una vez para que lo cree?)" % rel)
        sec, key, val = str(e.get("section", "")), str(e["key"]), str(e["value"]).format(**vars_)
        old = ini.get(texts[rel], sec, key)
        pk = (rel, sec.lower(), key.lower())
        before = prev_log[pk]["old"] if pk in prev_log else old  # el valor original es el de antes de GameFix
        log.append({"file": rel, "section": sec, "key": key, "old": before, "new": val})
        if old == val:
            report["ini_same"].append("%s [%s] %s=%s" % (rel, sec, key, val))
            continue
        report["ini_changes"].append({"file": rel, "section": sec, "key": key, "old": old, "new": val})
        texts[rel] = ini.set_(texts[rel], sec, key, val)
    if dry_run:
        return log
    for rel, text in texts.items():
        dst = abs_path(gd, rel, recipe.get("appid"))
        if not any(c["file"] == rel for c in report["ini_changes"]):
            prevf = next((f for f in prev.get("files", []) if f["path"] == rel), None)
            if prevf and rel not in by_path:  # reaplicar sin cambios: se conserva lo anotado, o deshacer no lo devolvería
                by_path[rel] = dict(prevf)
                files.append(by_path[rel])
            continue
        entry = by_path.get(rel)
        if entry is None:  # .ini del juego (no del parche): se guarda el original antes de tocarlo
            existed = os.path.isfile(dst)
            prevf = {f["path"]: f for f in prev.get("files", [])}.get(rel)
            entry = {"path": rel, "sha256": "", "had_original": bool(prevf["had_original"]) if prevf else existed, "ini": True}
            if existed and not prevf:
                b = os.path.join(bdir, rel)
                if not os.path.exists(b):
                    os.makedirs(os.path.dirname(b), exist_ok=True)
                    shutil.copy2(dst, b)
                report["backed_up"].append(rel)
            files.append(entry)
            by_path[rel] = entry
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".gamefix-tmp"
        ini.write(tmp, text, like=dst if os.path.isfile(dst) else None)
        os.replace(tmp, dst)
        entry["sha256"] = sources.sha256(dst)
    # los .ini ya con los valores pedidos también se anotan con su hash actual (para «modificado»)
    for rel in texts:
        if rel in by_path and not by_path[rel]["sha256"]:
            by_path[rel]["sha256"] = sources.sha256(abs_path(gd, rel, recipe.get("appid")))
    return log


def apply(recipe: dict, dry_run: bool = False, cfg: dict | None = None) -> dict:
    cfg = cfg or paths.load_config()
    g = locate(recipe)
    gd = g["dir"]
    if not dry_run and steam.game_running(gd):
        raise FixError("Cierra %s antes de parchearlo" % recipe["game"])
    miss = missing_requires(recipe)
    if miss:
        names = [(load_recipes().get(m) or {}).get("name", m) for m in miss]
        raise FixError("Antes hay que aplicar: %s" % ", ".join(names))
    clash = active_conflicts(recipe)
    if clash:
        raise FixError("Choca con %s, que está aplicado: deshazlo antes" % ", ".join(_names(clash)))
    src = sources.resolve(recipe["source"], cfg) if recipe.get("install") else {"path": "", "version": "", "sha256": ""}
    st = load_state()
    prev = st.get(recipe["id"]) or {}
    prev_files = {f["path"]: f for f in prev.get("files", [])}
    bdir = os.path.join(paths.backups_dir(), recipe["id"])
    with tempfile.TemporaryDirectory(prefix="gamefix-") as tmp:
        if src["path"] and is_archive(src["path"]):
            _extract(src["path"], tmp, (recipe.get("source") or {}).get("only"))
        elif src["path"]:
            shutil.copy2(src["path"], os.path.join(tmp, os.path.basename(src["path"])))
        plan = build_plan(recipe, _src_root(recipe, tmp), gd) if recipe.get("install") else []
        plan = plan + _generated_plan(recipe, gd, tmp)
        report = {"recipe": recipe["id"], "game_dir": gd, "dry_run": dry_run, "copied": [], "same": [], "backed_up": [],
                  "ini_changes": [], "ini_same": [], "patch_changes": [], "patch_same": [], "launch_options": recipe.get("launch_options") or ""}
        files = []
        owners = files_owned_by_others(recipe["id"], gd)
        for s_, rel in plan:
            if rel in owners and sources.sha256(os.path.join(gd, rel)) != sources.sha256(s_):
                raise FixError("«%s» ya lo puso %s y este parche trae otro distinto: no son compatibles"
                               % (rel, _names([owners[rel]])[0]))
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
        ini_log = _apply_ini(recipe, gd, plan, files, prev, bdir, report, dry_run)
        _apply_patches(recipe, gd, files, prev, bdir, report, dry_run)
        si_log = _apply_steaminput(recipe, prev, bdir, report, dry_run)
    if not dry_run:
        st[recipe["id"]] = {"steaminput": si_log, "version": src.get("version") or recipe.get("version", ""), "source_sha256": src["sha256"],
                            "game_dir": gd, "applied_at": int(time.time()), "files": files, "ini": ini_log,
                            "launch": prev.get("launch")}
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
    deps = [rid for rid, r in load_recipes().items() if recipe["id"] in (r.get("requires") or []) and rid in st]
    if deps:
        raise FixError("%s lo necesita: deshazlo antes" % ", ".join(_names(deps)))
    shared = files_owned_by_others(recipe["id"], gd)
    bdir = os.path.join(paths.backups_dir(), recipe["id"])
    report = {"recipe": recipe["id"], "restored": [], "removed": [], "kept_changed": [], "missing_backup": []}
    def revert_keys(f, dst):
        text = ini.read(dst)
        for e in rec.get("ini") or []:
            if e["file"] == f["path"] and e.get("old") is not None:
                text = ini.set_(text, e["section"], e["key"], e["old"])
        ini.write(dst, text, like=dst)

    if rec.get("steaminput"):
        report["steaminput_undone"] = steaminput.deshacer(recipe["appid"], rec["steaminput"], bdir, dry_run)

    for f in rec["files"]:
        dst = abs_path(gd, f["path"], recipe.get("appid"))
        cur = sources.sha256(dst) if os.path.isfile(dst) else None
        if f.get("patch"):
            # parche binario: se devuelven solo esos bytes, en su sitio (el resto del archivo puede ser de una actualización)
            if cur is None:
                continue
            for e in recipe.get("patch") or []:
                if _safe_rel(str(e["file"])) != f["path"]:
                    continue
                if "derive" in e:
                    orig = _derive_original(e, bdir, f["path"])
                    if orig is None:
                        report["missing_backup"].append(f["path"])
                        continue
                    est, puesto = _derive_state(e, dst)
                    # lo puso una versión anterior de la receta: se devuelve igual
                    e = dict(e, replace=puesto.hex(), expect=orig.hex()) if est == "anterior" else dict(_concrete(e, orig), expect=orig.hex())
                    e.pop("expect_sha256", None)
                off, exp, rep, sha = _patch_bytes(e)
                now = _read_at(dst, off, len(rep))
                if exp is None:  # solo se guardó la huella: los bytes originales están en la copia de seguridad
                    b = os.path.join(bdir, f["path"])
                    exp = _read_at(b, off, len(rep)) if os.path.isfile(b) else None
                    if exp is None or hashlib.sha256(exp).hexdigest() != sha:
                        report["missing_backup"].append(f["path"])
                        continue
                if now == rep:
                    report.setdefault("patch_reverted", []).append("%s @0x%X" % (f["path"], off))
                    if not dry_run:
                        _write_at(dst, off, exp)
                elif now != exp:
                    report["kept_changed"].append(f["path"])
            continue
        if f.get("ini") and cur is not None and cur != f["sha256"]:
            # .ini del juego que tocaste después: solo vuelven nuestras claves; lo demás que cambiaste se queda
            report.setdefault("ini_reverted", []).append(f["path"])
            if not dry_run:
                revert_keys(f, dst)
        elif f.get("had_original"):
            b = os.path.join(bdir, f["path"])
            if os.path.isfile(b):
                report["restored"].append(f["path"])
                if not dry_run:
                    shutil.copy2(b, dst)
            else:
                report["missing_backup"].append(f["path"])
        elif cur is None:
            continue
        elif f["path"] in shared:
            report.setdefault("kept_shared", []).append(f["path"])  # también es de otro parche aplicado
        elif cur == f["sha256"]:
            report["removed"].append(f["path"])
            if not dry_run:
                os.remove(dst)
        else:
            report["kept_changed"].append(f["path"])
    launch = rec.get("launch") or {}
    if launch.get("set"):
        report["launch_restore"] = launch.get("previous", "")
        report["launch_set"] = launch["set"]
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
        if src["type"] == "url":
            p = sources.url_cache_path(src["url"])
            return {"path": p, "version": src.get("version", ""), "sha256": src["sha256"]} if os.path.isfile(p) and sources.sha256(p) == src["sha256"] else None
        cdir = os.path.join(paths.cache_dir(), "downloads", src["repo"].replace("/", "_"))
        cached = sorted(f for f in os.listdir(cdir) if fnmatch.fnmatch(f, src["asset"])) if os.path.isdir(cdir) else []
        if cached:
            p = os.path.join(cdir, cached[-1])
            return {"path": p, "version": "", "sha256": sources.sha256(p)}
    except (sources.SourceError, OSError):
        pass
    return None


def _ini_present(recipe: dict, game_dir: str) -> bool:
    try:
        vars_ = resolve_vars(recipe, game_dir)
        for e in recipe.get("ini") or []:
            p = abs_path(game_dir, _safe_rel(str(e["file"]).format(**vars_)), recipe.get("appid"))
            if not os.path.isfile(p) or ini.get(ini.read(p), str(e.get("section", "")), str(e["key"])) != str(e["value"]).format(**vars_):
                return False
        return True
    except (FixError, OSError, KeyError):
        return False


def already_present(recipe: dict, game_dir: str, cfg: dict | None = None) -> bool:
    """¿Está ya todo el parche en el juego (archivos idénticos y valores de .ini)? (puesto a mano antes de GameFix)."""
    if not _patch_present(recipe, game_dir):
        return False
    if recipe.get("generate"):
        try:
            with tempfile.TemporaryDirectory(prefix="gamefix-") as tmp:
                if not all(os.path.isfile(os.path.join(game_dir, d)) and sources.sha256(os.path.join(game_dir, d)) == sources.sha256(s_)
                           for s_, d in _generated_plan(recipe, game_dir, tmp)):
                    return False
        except (FixError, OSError):
            return False
    if not recipe.get("install"):
        return bool(recipe.get("ini") or recipe.get("patch") or recipe.get("generate")) and _ini_present(recipe, game_dir)
    if not _ini_present(recipe, game_dir):
        return False
    src = _offline_source(recipe, cfg or paths.load_config())
    if not src:
        return False
    try:
        with tempfile.TemporaryDirectory(prefix="gamefix-") as tmp:
            if not zipfile.is_zipfile(src["path"]):
                return False  # los .7z (paquetes grandes) no se abren solo para ver el estado
            _extract(src["path"], tmp)
            plan = build_plan(recipe, _src_root(recipe, tmp), game_dir)
            return bool(plan) and all(os.path.isfile(os.path.join(game_dir, d))
                                      and sources.sha256(os.path.join(game_dir, d)) == sources.sha256(s) for s, d in plan)
    except (FixError, OSError, zipfile.BadZipFile):
        return False


def set_launch(recipe: dict, previous: str, value: str) -> None:
    """Anota las opciones de lanzamiento que puso el panel (y las que había antes, para deshacer)."""
    st = load_state()
    rec = st.get(recipe["id"])
    if not rec:
        raise FixError("Aplica primero el parche")
    old = rec.get("launch") or {}
    rec["launch"] = {"previous": old.get("previous", previous) if old.get("set") else previous, "set": value}
    save_state(st)
    paths.log("lanzamiento", recipe["id"], "antes=%r ahora=%r" % (rec["launch"]["previous"], value))


def merge_launch(current: str, wanted: str) -> str:
    """Puro (probado): combina las opciones que ya tiene el juego con las de la receta. Lo de la receta antes de %command%
    va delante; lo de después, detrás; lo que ya estuviera se conserva. Si ya está todo, no cambia nada."""
    cur = (current or "").strip()
    pre, _, post = wanted.partition("%command%")
    pre, post = pre.strip(), post.strip()
    if (not pre or pre in cur) and (not post or post in cur) and ("%command%" in cur or not cur):
        return cur or wanted.strip()
    if "%command%" in cur:
        cpre, _, cpost = cur.partition("%command%")
    else:
        cpre, cpost = "", cur  # sin %command%, Steam las pone como argumentos del juego
    parts = [p for p in (pre if pre not in cpre else "", cpre.strip(), "%command%", cpost.strip(), post if post not in cpost else "") if p]
    return " ".join(parts)


def status(recipe: dict) -> dict:
    """Estado: no_instalado | sin_aplicar | ya_puesto (idéntico, puesto a mano) | aplicado | modificado (cambiado desde que se aplicó)."""
    out = {"id": recipe["id"], "name": recipe["name"], "game": recipe["game"], "appid": str(recipe["appid"]),
           "launch_options": recipe.get("launch_options") or "", "ini": len(recipe.get("ini") or []), "patch": len(recipe.get("patch") or []),
           "category": recipe.get("category", ""), "compat": recipe.get("compat") or {"status": "sin_probar"},
           "report": load_reports().get(recipe["id"]) or {}, "relations": relations(recipe),
           "changes": {"install": len(recipe.get("install") or []), "ini": len(recipe.get("ini") or []), "patch": len(recipe.get("patch") or []),
                       "generate": len(recipe.get("generate") or []), "launch": bool(recipe.get("launch_options"))}}
    rec = load_state().get(recipe["id"])
    g, why = find(recipe)
    out["installed"] = bool(g)
    if not g:
        out["why"] = why
    out["in_steam"] = bool(g and g["in_steam"])
    if g:
        out["game_dir"] = g["dir"]
    if rec:
        # un archivo parcheado puede llevar también bytes de otra receta: cuenta si los nuestros siguen puestos, no su huella
        ours = _patch_present(recipe, rec["game_dir"])
        bad = [f["path"] for f in rec["files"]
               if not os.path.isfile(abs_path(rec["game_dir"], f["path"], recipe.get("appid")))
               or (not ours if f.get("patch") else sources.sha256(abs_path(rec["game_dir"], f["path"], recipe.get("appid"))) != f["sha256"])]
        out["state"] = "modificado" if bad else "aplicado"
        out["changed"] = bad
        out["version"] = rec.get("version", "")
        out["applied_at"] = rec.get("applied_at")
        out["launch"] = rec.get("launch") or {}
    else:
        out["state"] = ("ya_puesto" if already_present(recipe, g["dir"]) else "sin_aplicar") if g else "no_instalado"
    missing = missing_requires(recipe)
    if missing and not rec:
        out["requires_missing"] = missing
    return out


def missing_requires(recipe: dict) -> list:
    """Recetas que deben estar aplicadas antes (p. ej. el cargador de .asi que trae otra receta)."""
    st = load_state()
    return [r for r in recipe.get("requires") or [] if r not in st]


def _names(ids) -> list:
    rs = load_recipes()
    return [(rs.get(i) or {}).get("name", i) for i in ids]


def files_owned_by_others(rid: str, game_dir: str) -> dict:
    """Archivos que otras recetas aplicadas pusieron en la misma carpeta de juego → id de la receta."""
    out = {}
    for oid, rec in load_state().items():
        if oid != rid and rec.get("game_dir") == game_dir:
            for f in rec.get("files", []):
                if not f.get("ini") and not f.get("patch"):
                    out[f["path"]] = oid
    return out


def active_conflicts(recipe: dict) -> list:
    """Recetas aplicadas que chocan con esta (declarado en cualquiera de las dos)."""
    st, rs = load_state(), load_recipes()
    out = []
    for oid in st:
        if oid == recipe["id"]:
            continue
        other = rs.get(oid) or {}
        if oid in (recipe.get("conflicts") or []) or recipe["id"] in (other.get("conflicts") or []):
            out.append(oid)
    return out


def relations(recipe: dict, all_recipes: dict | None = None) -> dict:
    """Para la interfaz: de qué depende, quién depende de ella, con qué choca y qué archivos comparte (puro sobre estado)."""
    rs = all_recipes or load_recipes()
    st = load_state()
    same = {i: r for i, r in rs.items() if str(r.get("appid")) == str(recipe.get("appid")) and i != recipe["id"]}
    req = [{"id": i, "name": (rs.get(i) or {}).get("name", i), "ok": i in st} for i in recipe.get("requires") or []]
    by = [{"id": i, "name": r["name"], "applied": i in st} for i, r in same.items() if recipe["id"] in (r.get("requires") or [])]
    conf = [{"id": i, "name": r["name"], "applied": i in st} for i, r in same.items()
            if i in (recipe.get("conflicts") or []) or recipe["id"] in (r.get("conflicts") or [])]
    mine = st.get(recipe["id"])
    shared = []
    if mine:
        others = files_owned_by_others(recipe["id"], mine.get("game_dir", ""))
        shared = sorted({f["path"] for f in mine.get("files", []) if f["path"] in others})
    return {"requires": req, "required_by": by, "conflicts": conf, "shared_files": shared}


def load_order(recipes: list) -> list:
    """Puro (probado): ordena las recetas de un juego para que cada una vaya después de las que necesita."""
    by_id = {r["id"]: r for r in recipes}
    out, seen = [], set()

    def visit(r, stack=()):
        if r["id"] in seen or r["id"] in stack:
            return
        for d in r.get("requires") or []:
            if d in by_id:
                visit(by_id[d], stack + (r["id"],))
        seen.add(r["id"])
        out.append(r)
    for r in sorted(recipes, key=lambda x: (len(x.get("requires") or []), x["name"].lower())):
        visit(r)
    return out


def _reports_path():
    return os.path.join(paths.state_dir(), "opiniones.json")


def load_reports() -> dict:
    try:
        with open(_reports_path(), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def set_report(rid: str, result: str, note: str = "") -> dict:
    """Tu resultado con un parche en este equipo: funciona | problemas | (vacío = borrar)."""
    d = load_reports()
    if result in ("funciona", "problemas"):
        d[rid] = {"result": result, "note": note[:300], "at": int(time.time())}
    else:
        d.pop(rid, None)
    os.makedirs(os.path.dirname(_reports_path()), exist_ok=True)
    with open(_reports_path(), "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1)
    paths.log("opinión", rid, result or "(borrada)", note[:80])
    return d.get(rid) or {}
