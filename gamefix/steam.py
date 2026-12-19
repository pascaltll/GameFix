"""Encontrar juegos de Steam por su appid: bibliotecas (libraryfolders.vdf) y appmanifest_<appid>.acf.

Sin recorrer el disco con `find` (el script antiguo de Dead Space tardaba): solo se leen los manifiestos de Steam.
Si el juego ya no figura en Steam pero su carpeta sigue (p. ej. RTCW), se busca por `installdir` en steamapps/common.
"""
import os
import re

_PATH_RE = re.compile(r'"path"\s+"((?:[^"\\]|\\.)*)"')
_KV_RE = re.compile(r'"(\w+)"\s+"((?:[^"\\]|\\.)*)"')


def steam_roots(env=None):
    """Carpetas raíz de Steam posibles (la primera que exista manda). GAMEFIX_STEAM_ROOT las sustituye (pruebas)."""
    env = os.environ if env is None else env
    if env.get("GAMEFIX_STEAM_ROOT"):
        return [env["GAMEFIX_STEAM_ROOT"]]
    h = os.path.expanduser("~")
    cands = [os.path.join(h, ".local/share/Steam"), os.path.join(h, ".steam/steam"), os.path.join(h, ".steam/root"),
             os.path.join(h, ".var/app/com.valvesoftware.Steam/.local/share/Steam")]
    out, seen = [], set()
    for c in cands:
        if os.path.isdir(c):
            r = os.path.realpath(c)
            if r not in seen:
                seen.add(r)
                out.append(c)
    return out


def parse_library_paths(text: str) -> list:
    """Puro (probado): rutas de biblioteca de un libraryfolders.vdf."""
    return [p.replace("\\\\", "\\") for p in _PATH_RE.findall(text or "")]


def parse_acf(text: str) -> dict:
    """Puro (probado): claves de primer nivel útiles de un appmanifest (appid, name, installdir, StateFlags…)."""
    out = {}
    for k, v in _KV_RE.findall(text or ""):
        out.setdefault(k, v)
    return out


def libraries(env=None) -> list:
    libs, seen = [], set()
    for root in steam_roots(env):
        cand = [root]
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        try:
            with open(vdf, encoding="utf-8", errors="replace") as fh:
                cand += parse_library_paths(fh.read())
        except OSError:
            pass
        for lib in cand:
            if os.path.isdir(os.path.join(lib, "steamapps")):
                r = os.path.realpath(lib)
                if r not in seen:
                    seen.add(r)
                    libs.append(lib)
    return libs


def find_game(appid, installdir_hint: str = "", env=None) -> dict | None:
    """{appid, name, dir, in_steam} o None. Primero por appmanifest; si no, por el nombre de carpeta (juego ya no listado)."""
    libs = libraries(env)
    for lib in libs:
        acf = os.path.join(lib, "steamapps", "appmanifest_%s.acf" % appid)
        try:
            with open(acf, encoding="utf-8", errors="replace") as fh:
                m = parse_acf(fh.read())
        except OSError:
            continue
        d = os.path.join(lib, "steamapps", "common", m.get("installdir", ""))
        if m.get("installdir") and os.path.isdir(d):
            return {"appid": str(appid), "name": m.get("name") or "", "dir": d, "in_steam": True}
    if installdir_hint:
        for lib in libs:
            d = os.path.join(lib, "steamapps", "common", installdir_hint)
            if os.path.isdir(d):
                return {"appid": str(appid), "name": "", "dir": d, "in_steam": False}
    return None


def game_running(game_dir: str) -> bool:
    """¿Algún proceso usa la carpeta del juego? (no se parchea con el juego abierto)."""
    gd = os.path.realpath(game_dir)
    win = [p.replace("/", "\\") for p in (gd, game_dir)]  # Proton: Z:\var\home\…\Dead Space.exe
    me = str(os.getpid())
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or pid == me:
            continue
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as fh:
                cmd = fh.read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if gd in cmd or game_dir in cmd or any(w in cmd for w in win):
            return True
    return False


FORGE_EXE = re.compile(r"/Games/launcher/shortcuts/[^/]+\.sh$")


def is_forge(shortcut: dict) -> bool:
    """Puro (probado): ¿este acceso de Steam es un juego de Forgeinator? Su acceso lanza `Games/launcher/shortcuts/<id>.sh`."""
    return bool(FORGE_EXE.search((shortcut.get("exe") or "").strip('"')))


def forge_appids(env=None) -> set:
    """appid de los accesos que son juegos de Forgeinator."""
    return {a for a, sc in shortcuts(env).items() if is_forge(sc)}


def shortcuts(env=None) -> dict:
    """Juegos que no son de Steam (accesos de shortcuts.vdf del usuario más reciente): {appid: {name, exe, startdir}}."""
    import glob
    import struct
    best = None
    for root in steam_roots(env):
        for f in glob.glob(os.path.join(root, "userdata", "*", "config", "shortcuts.vdf")):
            if best is None or os.path.getmtime(f) > os.path.getmtime(best):
                best = f
    if not best:
        return {}
    try:
        with open(best, "rb") as fh:
            data = fh.read()
    except OSError:
        return {}
    return parse_shortcuts(data)


def parse_shortcuts(data: bytes) -> dict:
    """Puro (probado): lector mínimo del shortcuts.vdf binario (appid, AppName, Exe, StartDir de cada acceso)."""
    import struct
    out = {}
    starts = [m.start() for m in re.finditer(rb"\x02appid\x00", data, re.I)]
    for i, st in enumerate(starts):
        blk = data[st:starts[i + 1] if i + 1 < len(starts) else len(data)]
        m = re.match(rb"\x02appid\x00(.{4})", blk, re.S | re.I)
        if not m:
            continue
        def txt(key):
            mm = re.search(rb"\x01" + key + rb"\x00([^\x00]*)\x00", blk, re.I)
            return mm.group(1).decode("utf-8", "replace") if mm else ""
        appid = struct.unpack("<I", m.group(1))[0]
        out[str(appid)] = {"name": txt(b"AppName"), "exe": txt(b"Exe"), "startdir": txt(b"StartDir")}
    return out
