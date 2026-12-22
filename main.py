"""GameFix · backend del plugin de Decky. Corre como el usuario (sin la marca «root»): los juegos son suyos.

Todo el trabajo lo hace el motor (`gamefix/`), el mismo que usa la terminal (`bin/gamefix`). Las órdenes que tocan disco
(hashes, zips, descargas) van en un hilo para no frenar a Decky.
"""
import asyncio
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import decky  # noqa: E402

# Decky puede arrancar el backend con otro HOME: los datos del usuario (XDG) van siempre a su casa real.
_home = getattr(decky, "DECKY_USER_HOME", "") or os.environ.get("HOME", "")
if _home:
    os.environ["HOME"] = _home
    for var, sub in (("XDG_CONFIG_HOME", ".config"), ("XDG_DATA_HOME", ".local/share"),
                     ("XDG_STATE_HOME", ".local/state"), ("XDG_CACHE_HOME", ".cache")):
        if not os.environ.get(var, "").startswith(_home):
            os.environ[var] = os.path.join(_home, sub)

from gamefix import __version__, clouds, engine, mando, mods, paths, progress, saves, sources, steam  # noqa: E402


def _row(r: dict) -> dict:
    s = engine.status(r)
    s.update({"description": r.get("description", ""), "notes": r.get("notes", ""), "name": r["name"],
              "source": (r.get("source") or {}).get("type"), "links": r.get("links", []), "requires": r.get("requires", []),
              "source_detail": _source_text(r)})
    return s


def _source_text(r: dict) -> str:
    src = r.get("source") or {}
    t = src.get("type")
    if t == "github-release":
        return "GitHub %s%s" % (src["repo"], (" · " + src["tag"]) if src.get("tag") else "")
    if t == "url":
        return "%s%s" % (src["url"].split("/")[2], (" · v" + src["version"]) if src.get("version") else "")
    if t == "local":
        return "zip local: %s" % src.get("file", "")
    return "sin archivos (solo ajustes)"


def _lista() -> dict:
    rs = engine.load_recipes()
    # 0.4.0: por juego (los que piden atención primero) y, dentro de cada juego, en orden de carga
    games = {}
    forge = steam.forge_appids()  # 0.9.0: los juegos de Forgeinator quedan fuera de los arreglos
    for r in rs.values():
        if str(r["appid"]) in forge:
            continue
        games.setdefault(str(r["appid"]), []).append(r)
    order = {"modificado": 0, "sin_aplicar": 1, "ya_puesto": 2, "aplicado": 3, "no_instalado": 9}
    blocks = []
    for appid, lst in games.items():
        rws = [_row(r) for r in engine.load_order(lst)]
        for i, x in enumerate(rws):
            x["order"] = i + 1
        blocks.append((min(order.get(x["state"], 5) for x in rws), rws[0]["game"].lower(), rws))
    blocks.sort(key=lambda b: (b[0], b[1]))
    rows = [x for b in blocks for x in b[2]]
    return {"version": __version__, "fixes": rows, "mods_dirs": paths.load_config().get("mods_dirs", [])}


def _run(fn, rid: str, prueba: bool) -> dict:
    r = engine.load_recipes().get(rid)
    if not r:
        return {"ok": False, "error": "No existe la receta «%s»" % rid}
    try:
        rep = fn(r, dry_run=bool(prueba))
        return {"ok": True, "report": rep, "status": _row(r)}
    except (engine.FixError, sources.SourceError) as e:
        paths.log("error", rid, e)
        return {"ok": False, "error": str(e)}
    except Exception as e:  # noqa: BLE001 — nunca dejar el panel sin respuesta
        paths.log("error inesperado", rid, repr(e))
        decky.logger.exception("GameFix %s", rid)
        return {"ok": False, "error": "Error inesperado: %s" % e}


def _recipe_saves(appid: str) -> list | None:
    out = []
    for r in engine.load_recipes().values():
        if str(r["appid"]) == str(appid):
            out += r.get("saves") or []
    return out or None


def _installed() -> dict:
    out = {}
    for lib in steam.libraries():
        d = os.path.join(lib, "steamapps")
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            if n.startswith("appmanifest_") and n.endswith(".acf"):
                try:
                    with open(os.path.join(d, n), encoding="utf-8", errors="replace") as fh:
                        m = steam.parse_acf(fh.read())
                except OSError:
                    continue
                if m.get("appid"):
                    out[m["appid"]] = m.get("name") or m["appid"]
    return out


def _partidas_juegos() -> dict:
    """0.7.0: solo juegos que lo necesitan. De Steam: instalados cuyas partidas se conocen y que NO guardan en Steam
    Cloud. Que no son de Steam: todos los accesos (si no se sabe dónde guardan, se puede elegir la carpeta). Más los que
    ya tienen copias aunque ya no estén o tengan nube."""
    idx = saves.load_index()
    inst = _installed()
    shorts = steam.shortcuts()
    rec = {str(r["appid"]): r["game"] for r in engine.load_recipes().values() if r.get("saves")}
    custom = paths.load_config().get("partidas_rutas") or {}
    pdir = os.path.join(paths.data_dir(), "partidas")
    with_backups = set(os.listdir(pdir)) if os.path.isdir(pdir) else set()
    games = []
    for a, nm in inst.items():
        known = a in idx or a in rec or a in custom
        cloud = bool((idx.get(a) or {}).get("cloud_steam")) and a not in rec and a not in custom
        if (known and not cloud) or a in with_backups:
            nm = nm if nm and not str(nm).startswith("appid_") else (rec.get(a) or (idx.get(a) or {}).get("name") or a)
            games.append({"appid": a, "name": nm, "kind": "steam", "installed": True, "cloud": cloud, "known": known})
    for a, sc in shorts.items():
        games.append({"appid": a, "name": sc.get("name") or a, "kind": "otro", "installed": True, "cloud": False,
                      "forge": steam.is_forge(sc),
                      "known": True if (steam.is_forge(sc) and saves.forge_card(a)) else None})
        if games[-1]["forge"]:
            games[-1]["kind"] = "forge"
    seen = {g["appid"] for g in games}
    for a in with_backups - seen:
        bs = saves.list_backups(a)
        games.append({"appid": a, "name": (bs[0].get("game") if bs else "") or a, "kind": "steam", "installed": False, "cloud": False, "known": True})
    for g in games:
        bs = saves.list_backups(g["appid"]) if g["appid"] in with_backups else []
        g["backups"], g["last"] = len(bs), (bs[0]["at"] if bs else 0)
    games.sort(key=lambda g: ({"steam": 0, "forge": 1}.get(g["kind"], 2), not g["installed"], -g["last"], g["name"].lower()))
    cfg = paths.load_config()
    return {"games": games, "manifest": bool(saves.manifest_path()), "auto": cfg.get("partidas_auto", True),
            "mirror": cfg.get("partidas_espejo", ""), "clouds": clouds.enabled()}


TOOLS = re.compile(r"^(proton|steam linux runtime|steamworks|steamvr)|redistributable", re.I)


def _mods_juegos() -> dict:
    """Juegos de Steam instalados (sin Proton ni runtimes): primero los que tienen ficha en la base de datos o recetas."""
    rec: dict = {}
    for r in engine.load_recipes().values():
        rec[str(r["appid"])] = rec.get(str(r["appid"]), 0) + 1
    games = []
    for a, nm in _installed().items():
        if not nm or str(nm).startswith("appid_") or TOOLS.search(str(nm)):
            continue
        games.append({"appid": a, "name": nm, "db": bool(mods.db_entry(a)), "recipes": rec.get(a, 0)})
    games.sort(key=lambda g: (not g["db"], not g["recipes"], g["name"].lower()))
    return {"games": games}


def _has_cloud(appid: str) -> bool:
    """Juego de Steam con Steam Cloud y sin carpeta elegida ni receta: Steam ya guarda sus partidas."""
    return saves.has_steam_cloud(appid) and not saves.custom_rules(appid) and not _recipe_saves(appid)


def _save_call(fn, *a):
    try:
        return fn(*a)
    except (saves.SaveError, clouds.CloudError) as e:
        paths.log("partidas/nubes:", getattr(fn, "__name__", "?"), e)
        return {"ok": False, "msg": str(e)}
    except Exception as e:  # noqa: BLE001
        paths.log("partidas: error inesperado", repr(e))
        decky.logger.exception("GameFix partidas")
        return {"ok": False, "msg": "Error inesperado: %s" % e}


class Plugin:
    async def lista(self) -> dict:
        return await asyncio.to_thread(_lista)

    async def aplicar(self, rid: str, prueba: bool = False) -> dict:
        paths.log("panel: aplicar", rid, "(prueba)" if prueba else "")
        if not prueba:  # copia de las partidas antes de tocar el juego (si sabe dónde están)
            r = engine.load_recipes().get(rid)
            if r:
                await asyncio.to_thread(_save_call, saves.backup, str(r["appid"]), "antes-de-parche", _recipe_saves(str(r["appid"])))
        return await asyncio.to_thread(_run, engine.apply, rid, prueba)

    async def deshacer(self, rid: str, prueba: bool = False) -> dict:
        paths.log("panel: deshacer", rid, "(prueba)" if prueba else "")
        return await asyncio.to_thread(_run, engine.undo, rid, prueba)

    async def lanzamiento(self, rid: str, current: str = "") -> dict:
        """Opciones de lanzamiento a poner (las de la receta combinadas con las que ya tiene el juego). Las anota para deshacer."""
        def go():
            r = engine.load_recipes().get(rid)
            if not r or not r.get("launch_options"):
                return {"ok": False, "error": "La receta no pide opciones de lanzamiento"}
            value = engine.merge_launch(current or "", r["launch_options"])
            try:
                engine.set_launch(r, current or "", value)
            except engine.FixError as e:
                return {"ok": False, "error": str(e)}
            return {"ok": True, "value": value, "appid": int(r["appid"])}
        return await asyncio.to_thread(go)

    async def opinar(self, rid: str, result: str, note: str = "") -> dict:
        """Tu resultado con un parche en este equipo (funciona | problemas | "" para borrarlo)."""
        return await asyncio.to_thread(engine.set_report, rid, result, note)

    # ---- partidas ----
    async def partidas_juegos(self) -> dict:
        return await asyncio.to_thread(_save_call, _partidas_juegos)

    async def partidas(self, appid: str) -> dict:
        return await asyncio.to_thread(_save_call, saves.status, str(appid), _recipe_saves(str(appid)))

    async def partidas_copia(self, appid: str, reason: str = "manual") -> dict:
        if reason == "al-salir" and not paths.load_config().get("partidas_auto", True):
            return {"ok": False, "msg": "copias automáticas desactivadas"}
        if reason == "al-salir" and await asyncio.to_thread(_has_cloud, str(appid)):
            return {"ok": False, "msg": "el juego guarda en Steam Cloud"}
        return await asyncio.to_thread(_save_call, saves.backup, str(appid), reason if reason in saves.REASONS else "manual",
                                       _recipe_saves(str(appid)))

    async def partidas_restaurar(self, appid: str, bid: str) -> dict:
        paths.log("panel: restaurar partida", appid, bid)
        return await asyncio.to_thread(_save_call, saves.restore, str(appid), bid, _recipe_saves(str(appid)))

    async def partidas_carpeta(self, appid: str, path: str) -> dict:
        return await asyncio.to_thread(_save_call, saves.set_custom, str(appid), path or "")

    async def partidas_auto(self, on: bool) -> dict:
        def go():
            paths.set_config("partidas_auto", bool(on))
            return {"ok": True, "auto": bool(on)}
        return await asyncio.to_thread(_save_call, go)

    # ---- nubes (rclone) ----
    async def nubes(self) -> dict:
        return await asyncio.to_thread(_save_call, clouds.info)

    async def nube_crear(self, kind: str, name: str, fields: dict) -> dict:
        paths.log("panel: crear nube", kind, name)  # sin los campos: llevan la contraseña
        return await asyncio.to_thread(_save_call, clouds.create, kind, name, fields or {})

    async def nube_probar(self, name: str) -> dict:
        return await asyncio.to_thread(_save_call, clouds.test, name)

    async def nube_quitar(self, name: str) -> dict:
        return await asyncio.to_thread(_save_call, clouds.delete, name)

    async def nube_activar(self, name: str, on: bool) -> dict:
        return await asyncio.to_thread(_save_call, lambda: {"ok": True, "enabled": clouds.set_enabled(name, bool(on))})

    async def nube_oauth(self, kind: str, name: str, client: dict | None = None, replace: bool = False) -> dict:
        return await asyncio.to_thread(_save_call, clouds.oauth_start, kind, name, client or {}, bool(replace))

    async def mods_buscar(self, appid: str, name: str, refresh: bool = False) -> dict:
        def run():
            if str(appid) in steam.forge_appids():
                return {"ok": False, "msg": "Los juegos de Forgeinator no usan arreglos ni mods de GameFix por ahora."}
            try:
                r = dict(mods.search(str(appid), name, bool(refresh)))
            except (OSError, ValueError, mods.ModsError) as e:
                paths.log("mods: error al buscar", appid, e)
                return {"ok": False, "msg": str(e)}
            r["db"] = mods.db_entry(str(appid))
            return r
        return await asyncio.to_thread(run)

    async def mods_juegos(self) -> dict:
        return await asyncio.to_thread(_mods_juegos)

    async def nube_oauth_pendiente(self) -> dict:
        return clouds.oauth_pending()

    async def nube_oauth_estado(self, job: str) -> dict:
        return clouds.oauth_status(job)

    async def nube_oauth_cancelar(self, job: str) -> dict:
        return clouds.oauth_cancel(job)

    async def nube_subir_todo(self, name: str) -> dict:
        return await asyncio.to_thread(_save_call, clouds.sync_up, name, os.path.join(paths.data_dir(), "partidas"))

    async def nube_traer(self, name: str) -> dict:
        return await asyncio.to_thread(_save_call, clouds.sync_down, name, os.path.join(paths.data_dir(), "partidas"))

    async def controles(self, appid: str, lang: str = "es") -> dict:
        """Dibujo del mando con las acciones de un juego (SVG), si hay datos en controles/<appid>.json."""
        def _hacer() -> dict:
            if not re.fullmatch(r"\d{1,10}", str(appid)):
                return {"ok": False, "error": "appid no válido"}
            f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "controles", f"{appid}.json")
            if not os.path.isfile(f):
                return {"ok": False, "error": "sin datos de controles"}
            try:
                d = mando.cargar(f)
                lg = lang if lang in d.get("titulo", {}) else "es"
                return {"ok": True, "svg": mando.svg(d, lg, "oscuro"), "juego": d.get("juego", "")}
            except Exception as e:  # datos mal escritos: se anota, no se rompe el panel
                paths.log("controles: error", appid, repr(e))
                return {"ok": False, "error": "datos de controles ilegibles"}
        return await asyncio.to_thread(_hacer)

    async def descargas(self) -> list:
        return progress.snapshot()

    async def log(self, text: str) -> None:
        paths.log("panel:", str(text)[:300])

    async def _main(self):
        paths.log("plugin cargado", __version__)
        decky.logger.info("GameFix %s cargado", __version__)

    async def _unload(self):
        pass
