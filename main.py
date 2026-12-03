"""GameFix · backend del plugin de Decky. Corre como el usuario (sin la marca «root»): los juegos son suyos.

Todo el trabajo lo hace el motor (`gamefix/`), el mismo que usa la terminal (`bin/gamefix`). Las órdenes que tocan disco
(hashes, zips, descargas) van en un hilo para no frenar a Decky.
"""
import asyncio
import os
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

from gamefix import __version__, engine, paths, sources  # noqa: E402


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
    for r in rs.values():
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


class Plugin:
    async def lista(self) -> dict:
        return await asyncio.to_thread(_lista)

    async def aplicar(self, rid: str, prueba: bool = False) -> dict:
        paths.log("panel: aplicar", rid, "(prueba)" if prueba else "")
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

    async def log(self, text: str) -> None:
        paths.log("panel:", str(text)[:300])

    async def _main(self):
        paths.log("plugin cargado", __version__)
        decky.logger.info("GameFix %s cargado", __version__)

    async def _unload(self):
        pass
