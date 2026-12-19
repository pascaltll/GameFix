"""Copias de las partidas de los juegos de Steam (muchos juegos antiguos no tienen Steam Cloud y, con Proton, la partida
vive dentro de compatdata/<appid>, que Steam borra al desinstalar).

Dónde guarda cada juego: la receta (`saves`) o la base de datos de Ludusavi (manifest.yaml, si está instalado), que se
convierte una vez en un índice JSON por id de Steam. Las copias son zips en ~/.local/share/gamefix/partidas/<appid>/ con
las rutas guardadas en forma de marcador (<winDocuments>/…), para restaurarlas aunque cambie la biblioteca o el prefijo.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import time
import zipfile

from . import paths, steam

INDEX_VERSION = 2
KEEP_AUTO = 15  # copias automáticas que se guardan por juego (las manuales no se borran nunca)
MAX_TOTAL = 512 * 1024 * 1024
META = "gamefix-partidas.json"
REASONS = {"manual": "Copia manual", "al-salir": "Al cerrar el juego", "antes-de-parche": "Antes de un parche",
           "antes-de-restaurar": "Antes de restaurar otra"}

MANIFEST_CANDIDATES = (
    "~/.var/app/com.github.mtkennerly.ludusavi/config/ludusavi/manifest.yaml",
    "~/.config/ludusavi/manifest.yaml",
)


class SaveError(Exception):
    pass


# ---------- índice de Ludusavi ----------

def manifest_path(cfg: dict | None = None) -> str | None:
    cands = ([(cfg or {}).get("ludusavi_manifest")] if (cfg or {}).get("ludusavi_manifest") else []) + list(MANIFEST_CANDIDATES)
    for c in cands:
        p = os.path.expanduser(c)
        if os.path.isfile(p):
            return p
    return None


def _unq(s: str) -> str:
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
        s = s[1:-1]
        s = s.replace("''", "'") if s and "'" in s else s
    return s


def parse_manifest(lines) -> dict:
    """Puro (probado): del manifest.yaml de Ludusavi saca, por id de Steam, {name, files:[{path, tags, os}], dirs}.
    Lector por sangría que solo entiende lo que hace falta (no es YAML general, pero el manifest siempre tiene esta forma)."""
    return parse_manifest_full(lines)[0]


def norm_name(n: str) -> str:
    """Nombre comparable: sin mayúsculas, signos ni marcas (™ ®), «and»/«&» iguales."""
    n = (n or "").lower().replace("&", " and ").replace("™", "").replace("®", "")
    return re.sub(r"[^a-z0-9]+", "", n)


def parse_manifest_full(lines) -> tuple[dict, dict]:
    """(por id de Steam, por nombre normalizado). En «por nombre» va el id de Steam si lo tiene (para no duplicar) o la
    entrada entera. Cada entrada lleva `cloud_steam` (el juego guarda en Steam Cloud)."""
    out, names = {}, {}
    name, entry, block, cur_file, sub = None, None, None, None, None

    def flush():
        if not (name and entry and entry["files"]):
            return
        e = {"name": name, "files": entry["files"], "dirs": entry["dirs"], "cloud_steam": entry["cloud_steam"]}
        for sid in entry["steam"]:
            out[str(sid)] = e
        names.setdefault(norm_name(name), str(entry["steam"][0]) if entry["steam"] else e)

    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        ind = len(line) - len(line.lstrip(" "))
        txt = line.strip()
        if ind == 0:
            flush()
            name = _unq(txt[:-1]) if txt.endswith(":") else None
            entry = {"files": [], "dirs": [], "steam": [], "cloud_steam": False}
            block = cur_file = sub = None
            continue
        if entry is None:
            continue
        if ind == 2:
            block = txt[:-1] if txt.endswith(":") else txt.split(":")[0]
            cur_file = sub = None
            continue
        if block == "files":
            if ind == 4 and txt.endswith(":"):
                cur_file = {"path": _unq(txt[:-1]), "tags": [], "os": []}
                entry["files"].append(cur_file)
                sub = None
            elif ind == 4 and txt.endswith("{}"):
                cur_file = {"path": _unq(txt[:-3].rstrip(":").strip()), "tags": [], "os": []}
                entry["files"].append(cur_file)
            elif cur_file is not None and ind == 6:
                sub = txt[:-1] if txt.endswith(":") else None
            elif cur_file is not None and ind >= 8 and txt.startswith("- "):
                item = txt[2:].strip()
                if sub == "tags":
                    cur_file["tags"].append(item)
                elif sub == "when" and item.startswith("os:"):
                    cur_file["os"].append(item.split(":", 1)[1].strip())
        elif block == "cloud" and ind == 4 and txt.replace(" ", "") == "steam:true":
            entry["cloud_steam"] = True
        elif block == "steam" and ind == 4 and txt.startswith("id:"):
            entry["steam"].append(txt.split(":", 1)[1].strip())
        elif block == "id" and ind == 4 and txt.startswith("steamExtra"):
            sub = "steamExtra"
        elif block == "id" and sub == "steamExtra" and ind >= 6 and txt.startswith("- "):
            entry["steam"].append(txt[2:].strip())
        elif block == "installDir" and ind == 4:
            entry["dirs"].append(_unq(txt.rsplit(":", 1)[0]))
    flush()
    return out, names


def load_index(cfg: dict | None = None) -> dict:
    mp = manifest_path(cfg)
    if not mp:
        return {}
    cache = os.path.join(paths.cache_dir(), "partidas-indice.json")
    st = os.stat(mp)
    key = "%d:%d:%d:%s" % (INDEX_VERSION, int(st.st_mtime), st.st_size, mp)
    if _MEM.get("key") == key:
        return _MEM["games"]
    games, names = _load_index_disk(mp, cache, key)
    _MEM.update(key=key, games=games, names=names)
    return games


def load_names(cfg: dict | None = None) -> dict:
    load_index(cfg)
    return _MEM.get("names") or {}


def by_name(name: str, cfg: dict | None = None) -> dict | None:
    """Entrada de Ludusavi para un juego por su nombre (juegos que no son de Steam)."""
    hit = load_names(cfg).get(norm_name(name))
    if isinstance(hit, str):
        return load_index(cfg).get(hit)
    return hit


_MEM: dict = {}


def _load_index_disk(mp: str, cache: str, key: str) -> dict:
    try:
        with open(cache, encoding="utf-8") as fh:
            d = json.load(fh)
        if d.get("key") == key:
            return d["games"], d["names"]
    except (OSError, ValueError, KeyError):
        pass
    t0 = time.time()
    with open(mp, encoding="utf-8", errors="replace") as fh:
        games, names = parse_manifest_full(fh)
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache + ".tmp", "w", encoding="utf-8") as fh:
        json.dump({"key": key, "games": games, "names": names}, fh)
    os.replace(cache + ".tmp", cache)
    paths.log("partidas: índice de Ludusavi creado", len(games), "juegos en %.1fs" % (time.time() - t0))
    return games, names


# ---------- rutas ----------

def prefix_dir(appid: str, game_dir: str | None) -> str | None:
    """Carpeta pfx de Proton del juego (en su biblioteca o en cualquier otra)."""
    cands = []
    if game_dir:
        cands.append(os.path.join(game_dir.split("/steamapps/common/")[0], "steamapps", "compatdata", str(appid), "pfx"))
    cands += [os.path.join(lib, "steamapps", "compatdata", str(appid), "pfx") for lib in steam.libraries()]
    for c in cands:
        if os.path.isdir(c):
            return c
    return None


def placeholders(appid: str, game_dir: str | None, pfx: str | None) -> dict:
    home = os.path.expanduser("~")
    ph = {"<storeGameId>": str(appid), "<storeUserId>": "*", "<xdgData>": os.environ.get("XDG_DATA_HOME") or home + "/.local/share",
          "<xdgConfig>": os.environ.get("XDG_CONFIG_HOME") or home + "/.config"}
    if game_dir:
        ph["<base>"] = game_dir
        ph["<root>"] = game_dir.split("/steamapps/common/")[0]
        ph["<game>"] = os.path.basename(game_dir)
    if pfx:
        u = os.path.join(pfx, "drive_c", "users", "steamuser")
        ph.update({"<home>": u, "<winDocuments>": u + "/Documents", "<winAppData>": u + "/AppData/Roaming",
                   "<winLocalAppData>": u + "/AppData/Local", "<winLocalAppDataLow>": u + "/AppData/LocalLow",
                   "<winPublic>": os.path.join(pfx, "drive_c", "users", "Public"),
                   "<winProgramData>": os.path.join(pfx, "drive_c", "ProgramData"), "<winDir>": os.path.join(pfx, "drive_c", "windows")})
    else:
        ph["<home>"] = home
    return ph


SAVE_LIKE = re.compile(r"(save|memcard|user_?data|profile)", re.I)
NOT_SAVE = re.compile(r"(backup|\.bak|cache|shader|log)", re.I)


def forgeinator_rules(shortcut: dict) -> tuple[str, list]:
    """(carpeta base, rutas de partidas) de un juego de Forgeinator: su toml (install_dir y `preserve`, solo lo que parece
    de partidas: saves/, memcards/, savedata/…)."""
    exe = (shortcut.get("exe") or "").strip('"')
    m = re.search(r"/Games/launcher/shortcuts/([^/]+)\.sh$", exe)
    if not m:
        return "", []
    toml = os.path.join(os.path.dirname(os.path.dirname(exe)), "games", m.group(1) + ".toml")
    try:
        with open(toml, encoding="utf-8") as fh:
            txt = fh.read()
    except OSError:
        return "", []
    md = re.search(r'^install_dir\s*=\s*"([^"]+)"', txt, re.M)
    base = os.path.expanduser(md.group(1)) if md else ""
    mp = re.search(r"^preserve\s*=\s*\[(.*?)\]", txt, re.M | re.S)
    items = re.findall(r'"([^"]+)"', mp.group(1)) if mp else []
    return base, ["<base>/" + i.rstrip("/") for i in items if SAVE_LIKE.search(i) and not NOT_SAVE.search(i) and ".." not in i]


# ---------- ficha de Forgeinator (contrato de partidas, docs/contrato-partidas.md) ----------

# Nunca se copia ni se sube a una nube en los juegos de Forgeinator, lo diga o no su ficha (la escribe otro programa).
NEVER = ["*.key", "*keys*.txt", "player-key.json", "ryunet_online*", "*.pem", "*.p12", "*.pfx", "*token*", "*oauth*",
         "credentials*", "secrets*", "secret.*", "client_secret*", "*.secret", "*password*.txt", "*password*.json", ".env", ".env.*",
         "auth*.json", "cookies*", "id_rsa*", "id_ed25519*",
         "cache", "shaders", "logs", "*.log", "Partition*.img", "*.iso", "*.z64", "*.o2r"]   # («*secret*» a secas no: «Secret of Mana.srm» es una partida)


def is_excluded(rel: str, extra=()) -> bool:
    """Puro (probado): ¿esta ruta (o alguna carpeta suya) cae en las exclusiones? Se compara cada trozo, sin mayúsculas."""
    import fnmatch
    extra = extra if isinstance(extra, (list, tuple)) else []
    pats = [p.lower() for p in list(NEVER) + [x for x in extra if isinstance(x, str)]]
    return any(fnmatch.fnmatch(part.lower(), p) for part in str(rel).replace("\\", "/").split("/") for p in pats)


def too_broad(rest: str, depth: int) -> bool:
    """Puro (probado): ¿la ruta tras el marcador es tan amplia que copiaría media carpeta? Hacen falta `depth` trozos literales
    al principio (sin comodines ni «.»): `<dir>/saves` vale; `<dir>/*`, `<dir>/.` o `~/.config` no."""
    lit = 0
    for x in [y for y in rest.split("/") if y]:
        if x == "." or re.search(r"[*?\[]", x):
            break
        lit += 1
    return lit < depth


def ficha_path() -> str:
    return os.environ.get("HUB_JUEGOS") or os.path.expanduser("~/.local/share/forgeinator/juegos.json")


def forge_card(appid: str) -> dict | None:
    """El campo `saves` que Forgeinator declara para este acceso de Steam (su ficha compartida), o None."""
    try:
        with open(ficha_path(), encoding="utf-8") as fh:
            games = json.load(fh).get("games") or []
        want = int(appid) & 0xFFFFFFFF
        for g in games:
            if int(g.get("steam_appid", -1)) & 0xFFFFFFFF == want:
                s = g.get("saves")
                return s if isinstance(s, dict) and s.get("paths") else None
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return None


def ficha_rules(card: dict, base: str) -> tuple[list, list]:
    """Puro (probado): (patrones en nuestros marcadores, exclusiones) a partir del campo `saves`. La ficha es de otro programa:
    solo valen rutas que empiecen por <dir>, <prefix> o ~ y sin «..»; el prefijo, solo como <dir>/… o <dir>/../proton-prefix."""
    if not isinstance(card, dict):
        return [], []
    pfx = None
    mp = card.get("prefix")
    if isinstance(mp, str) and re.match(r"^<dir>(/\.\.)?/proton-prefix$", mp) and base:
        pfx = os.path.normpath(mp.replace("<dir>", base))
    out = []
    for p in (card.get("paths") if isinstance(card.get("paths"), (list, tuple)) else []):
        if not isinstance(p, str) or ".." in p.split("/"):
            continue
        if p.startswith("<dir>/") and not too_broad(p[6:], 1):
            out.append("<base>" + p[len("<dir>"):])
        elif p.startswith("~/") and not too_broad(p[2:], 3 if p[2:].startswith(".local/") else 2):
            out.append(p)
        elif p.startswith("<prefix>/") and pfx and not too_broad(p[9:], 1):
            out.append(glob.escape(pfx) + p[len("<prefix>"):])
    ex = [x for x in (card.get("exclude") if isinstance(card.get("exclude"), (list, tuple)) else []) if isinstance(x, str)]
    return out, ex


def custom_rules(appid: str, cfg: dict | None = None) -> list:
    return list(((cfg or paths.load_config()).get("partidas_rutas") or {}).get(str(appid)) or [])


def rules(appid: str, recipe_saves: list | None = None, cfg: dict | None = None, shortcut: dict | None = None) -> tuple[str, list]:
    """(origen, [patrones con marcadores]) de las partidas de un juego: tu carpeta elegida, la receta, Forgeinator o
    Ludusavi (por id de Steam o, para juegos que no son de Steam, por nombre)."""
    mine = custom_rules(appid, cfg)
    if mine:
        return "elegida", mine
    if recipe_saves:
        return "receta", list(recipe_saves)
    if shortcut:
        _base, fr = forgeinator_rules(shortcut)
        card = forge_card(appid) if _base or fr else None
        if card:
            fpats, _ex = ficha_rules(card, _base)
            if fpats:
                return "forgeinator", fpats
        if fr:
            return "forgeinator", fr
        g = by_name(shortcut.get("name", ""), cfg)
    else:
        g = load_index(cfg).get(str(appid))
    if not g:
        return "", []
    return "ludusavi", [f for f in g["files"] if not f["tags"] or "save" in f["tags"] or "config" in f["tags"]]


def has_steam_cloud(appid: str, cfg: dict | None = None) -> bool:
    g = load_index(cfg).get(str(appid))
    return bool(g and g.get("cloud_steam"))


def _game(appid: str):
    """(carpeta del juego, datos del acceso si no es de Steam)."""
    g = steam.find_game(appid)
    if g:
        return g["dir"], None, g["name"]
    sc = steam.shortcuts().get(str(appid))
    if sc:
        base, _ = forgeinator_rules(sc)
        d = base or (sc.get("startdir") or "").strip('"') or None
        return (d if d and os.path.isdir(d) else None), sc, sc.get("name", "")
    return None, None, ""


def collect(appid: str, recipe_saves: list | None = None, cfg: dict | None = None) -> dict:
    """{source, files:[(ruta real, nombre con marcador)], game_dir, proton, known, shortcut}. Solo archivos que existen."""
    gd, sc, gname = _game(appid)
    pfx = prefix_dir(appid, gd if not sc else None)
    ph = placeholders(appid, gd, pfx)
    src, rs = rules(appid, recipe_saves, cfg, sc)
    fex = []
    if src == "forgeinator" and sc:
        card = forge_card(appid)
        fex = ficha_rules(card, forgeinator_rules(sc)[0])[1] if card else []
    want_os = "windows" if pfx else "linux"
    found, seen = [], set()
    for r in rs:
        pat, oses = (r, []) if isinstance(r, str) else (r["path"], r.get("os") or [])
        if oses and want_os not in oses:
            continue
        if any(m in pat for m in re.findall(r"<[A-Za-z]+>", pat) if m not in ph):
            continue  # marcador que aquí no existe (p. ej. registro de Windows)
        real = (glob.escape(os.path.expanduser("~")) + pat[1:]) if pat.startswith("~/") else os.path.expanduser(pat)
        for k in sorted(ph, key=len, reverse=True):
            real = real.replace(k, glob.escape(ph[k]))   # un nombre como «Juego [USA]» no es un conjunto de letras
        for hit in glob.glob(real):
            items = [hit] if os.path.isfile(hit) else [os.path.join(dp, f) for dp, _d, fs in os.walk(hit) for f in fs]
            for p in items:
                if p in seen or not os.path.isfile(p):
                    continue
                if src == "forgeinator" and is_excluded(os.path.basename(hit) + "/" + os.path.relpath(p, hit) if os.path.isdir(hit) else os.path.basename(p), fex):
                    continue
                seen.add(p)
                found.append((p, _to_marker(p, ph)))
    found.sort(key=lambda x: x[1])
    return {"source": src, "files": found, "game_dir": gd, "proton": bool(pfx), "known": bool(rs), "name": gname,
            "shortcut": bool(sc), "forge": bool(sc) and steam.is_forge(sc), "declared": len(rs) if src == "forgeinator" else 0}


def _to_marker(p: str, ph: dict) -> str:
    """Ruta real → la misma con el marcador más específico delante (lo que va dentro del zip)."""
    best = None
    for k, v in ph.items():
        if k in ("<storeGameId>", "<storeUserId>", "<game>"):
            continue
        if p == v or p.startswith(v.rstrip("/") + "/"):
            if best is None or len(v) > len(ph[best]):
                best = k
    return (best + p[len(ph[best]):]) if best else "<abs>" + p


def _from_marker(name: str, ph: dict) -> str | None:
    m = re.match(r"^(<[A-Za-z]+>)(.*)$", name)
    if not m:
        return None
    if m.group(1) == "<abs>":
        return m.group(2)
    base = ph.get(m.group(1))
    if not base:
        return None
    rest = m.group(2)
    if ".." in rest.split("/"):
        return None
    return base + rest


# ---------- copias ----------

def backups_dir(appid: str) -> str:
    return os.path.join(paths.data_dir(), "partidas", str(appid))


def _digest(files) -> str:
    h = hashlib.sha256()
    for p, name in files:
        h.update(name.encode())
        with open(p, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 16), b""):
                h.update(b)
    return h.hexdigest()


def list_backups(appid: str) -> list:
    out = []
    d = backups_dir(appid)
    for f in sorted(glob.glob(os.path.join(d, "*.zip")), reverse=True):
        try:
            with zipfile.ZipFile(f) as z:
                meta = json.loads(z.read(META))
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            continue
        meta["id"] = os.path.basename(f)[:-4]
        meta["size"] = os.path.getsize(f)
        meta["reason_text"] = REASONS.get(meta.get("reason", ""), meta.get("reason", ""))
        out.append(meta)
    return out


def backup(appid: str, reason: str = "manual", recipe_saves: list | None = None, cfg: dict | None = None, force: bool = False) -> dict:
    """Copia las partidas. Sin cambios desde la última copia → no se repite (salvo force)."""
    c = collect(appid, recipe_saves, cfg)
    if not c["files"]:
        return {"ok": False, "empty": True, "known": c["known"],
                "msg": "No hay partidas guardadas" if c["known"] else "No sé dónde guarda este juego sus partidas"}
    total = sum(os.path.getsize(p) for p, _ in c["files"])
    if total > MAX_TOTAL:
        raise SaveError("Las partidas ocupan %d MB: demasiado para una copia" % (total // 1048576))
    dig = _digest(c["files"])
    prev = list_backups(appid)
    if prev and prev[0].get("digest") == dig and not force:
        return {"ok": True, "same": True, "id": prev[0]["id"], "msg": "Sin cambios desde la última copia"}
    d = backups_dir(appid)
    os.makedirs(d, exist_ok=True)
    bid = time.strftime("%Y%m%d-%H%M%S") + "-" + re.sub(r"[^a-z-]", "", reason)
    meta = {"appid": str(appid), "game": c["name"], "reason": reason, "at": int(time.time()), "digest": dig,
            "source": c["source"], "files": [{"name": n, "size": os.path.getsize(p), "mtime": int(os.path.getmtime(p))} for p, n in c["files"]]}
    tmp = os.path.join(d, bid + ".zip.tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for p, n in c["files"]:
            z.write(p, n)
        z.writestr(META, json.dumps(meta, ensure_ascii=False, indent=1))
    os.replace(tmp, os.path.join(d, bid + ".zip"))
    paths.log("partidas: copia", appid, reason, "%d archivos" % len(c["files"]), bid)
    _prune(appid)
    _mirror(appid, os.path.join(d, bid + ".zip"), cfg)
    try:  # nubes (rclone), en segundo plano: no frena la copia ni el cierre del juego
        from . import clouds
        clouds.upload_async(os.path.join(d, bid + ".zip"), str(appid))
    except Exception as e:  # noqa: BLE001
        paths.log("partidas: no se pudo pedir la subida a la nube", e)
    return {"ok": True, "id": bid, "files": len(c["files"]), "msg": "Copia hecha: %d archivo(s)" % len(c["files"])}


def _prune(appid: str):
    autos = [b for b in list_backups(appid) if b.get("reason") != "manual"]
    for b in autos[KEEP_AUTO:]:
        src = os.path.join(backups_dir(appid), b["id"] + ".zip")
        old = os.path.join(paths.data_dir(), "partidas-antiguas", str(appid))
        os.makedirs(old, exist_ok=True)
        shutil.move(src, os.path.join(old, b["id"] + ".zip"))  # se apartan, no se borran
        paths.log("partidas: apartada", appid, b["id"])


def _mirror(appid: str, zpath: str, cfg: dict | None):
    """Copia también a otra carpeta (p. ej. Nextcloud), si está configurada: sobrevive a reinstalar el sistema."""
    m = (cfg or paths.load_config()).get("partidas_espejo")
    if not m:
        return
    try:
        dst = os.path.join(os.path.expanduser(m), str(appid))
        os.makedirs(dst, exist_ok=True)
        shutil.copy2(zpath, dst)
    except OSError as e:
        paths.log("partidas: no se pudo copiar al espejo", e)


def restore(appid: str, bid: str, recipe_saves: list | None = None, cfg: dict | None = None) -> dict:
    """Vuelve a poner las partidas de una copia. Antes copia lo que haya ahora (nada se pierde)."""
    if not re.match(r"^[0-9]{8}-[0-9]{6}-[a-z-]+$", bid):
        raise SaveError("Copia desconocida")
    z_path = os.path.join(backups_dir(appid), bid + ".zip")
    if not os.path.isfile(z_path):
        raise SaveError("No encuentro esa copia")
    gd, sc, _n = _game(appid)
    if gd and steam.game_running(gd):
        raise SaveError("Cierra el juego antes de restaurar la partida")
    pfx = prefix_dir(appid, gd if not sc else None)
    ph = placeholders(appid, gd, pfx)
    with zipfile.ZipFile(z_path) as z:
        names = [n for n in z.namelist() if n != META]
        plan = [(n, _from_marker(n, ph)) for n in names]
        missing = [n for n, p in plan if not p]
        if missing:
            raise SaveError("No sé dónde va %s (¿falta el prefijo de Proton? arranca el juego una vez)" % missing[0])
        pre = backup(appid, "antes-de-restaurar", recipe_saves, cfg)
        for n, p in plan:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with z.open(n) as src, open(p + ".gamefix-tmp", "wb") as dst:
                shutil.copyfileobj(src, dst)
            os.replace(p + ".gamefix-tmp", p)
    paths.log("partidas: restaurada", appid, bid, "%d archivos" % len(plan))
    return {"ok": True, "restored": len(plan), "previous": pre.get("id")}


def status(appid: str, recipe_saves: list | None = None, cfg: dict | None = None) -> dict:
    c = collect(appid, recipe_saves, cfg)
    bs = list_backups(appid)
    cur = _digest(c["files"]) if c["files"] else ""
    return {"appid": str(appid), "known": c["known"], "source": c["source"], "proton": c["proton"], "shortcut": c["shortcut"],
            "cloud_steam": (not c["shortcut"]) and has_steam_cloud(appid, cfg), "custom": custom_rules(appid, cfg),
            "game_dir": c["game_dir"] or "", "forge": c["forge"], "declared": c["declared"],
            "files": [{"name": n, "size": os.path.getsize(p), "mtime": int(os.path.getmtime(p))} for p, n in c["files"]],
            "backups": bs, "up_to_date": bool(bs) and bs[0].get("digest") == cur and bool(cur),
            "manifest": bool(manifest_path(cfg))}


def set_custom(appid: str, path: str) -> dict:
    """Carpeta de partidas elegida por el usuario para un juego ("" la quita). Se guarda en config.json."""
    cur = dict(paths.load_config().get("partidas_rutas") or {})
    if path:
        p = os.path.realpath(os.path.expanduser(path))
        if not os.path.isdir(p) or p in ("/", os.path.realpath(os.path.expanduser("~"))):
            raise SaveError("Elige una carpeta concreta (no la raíz ni toda tu carpeta personal)")
        cur[str(appid)] = [p]
    else:
        cur.pop(str(appid), None)
    paths.set_config("partidas_rutas", cur)
    paths.log("partidas: carpeta elegida", appid, path or "(quitada)")
    return {"ok": True, "custom": cur.get(str(appid), [])}
