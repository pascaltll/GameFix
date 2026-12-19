"""GameFix · mods de la comunidad: busca los mods de un juego en varias fuentes a la vez y los junta en una lista.

Fuentes (solo lectura de datos públicos, sin cuenta):
- Nexus Mods: su API GraphQL v2 pública (nombre, resumen, descargas, apoyos, categoría).
- GameBanana: su API v11 pública.
- libertycity.net (solo GTA III, Vice City, San Andreas y V): su API JSON pública de búsqueda (`/agent/search`, sin clave,
  pensada para programas). Sus descargas (`/go/`) las prohíbe su robots.txt y su instalador es solo de Windows: aquí
  solo se busca y se enlaza a la página del mod.
- ModDB: la primera página de /games/<juego>/mods (su robots.txt permite esas páginas; no se usa su buscador ni sus
  descargas, que robots.txt prohíbe).
La descarga NO se automatiza: se abre la página del mod (Nexus exige su web o una cuenta Premium para descargar por
programa, y ModDB prohíbe descargas automáticas). Lo que se prueba y funciona pasa a ser una receta curada, con su
descarga verificada por sha256, que sí se instala sola.

Qué juego es cada cosa en cada web sale de la base de datos (db/juegos.json, de gamefix-db) o se averigua por nombre y
se guarda en caché.
"""
from __future__ import annotations

import concurrent.futures
import html
import json
import os
import re
import time
import urllib.parse
import urllib.request

from . import paths

UA = "GameFix (Decky plugin; https://github.com/pascaltll/GameFix)"
CACHE_TTL = 6 * 3600
NEXUS_GQL = "https://api.nexusmods.com/v2/graphql"
GB_API = "https://gamebanana.com/apiv11"
MODDB = "https://www.moddb.com"
LC = "https://es.libertycity.net"

SOURCES = {
    "nexus": {"name": "Nexus Mods", "color": "#d98f40"},
    "gamebanana": {"name": "GameBanana", "color": "#f5c542"},
    "moddb": {"name": "ModDB", "color": "#e04b4b"},
    "libertycity": {"name": "LibertyCity", "color": "#5fb878"},
}

# Qué clase de cambio es, para no tener que distinguir «parche» de «mod»: todo es una mejora del juego con su clase.
KIND_WORDS = [
    ("arreglo", r"fix|patch|crash|widescreen|fps|compat|bug|stabil|launcher|limit|asi loader|silentpatch|parche|arreglo"),
    ("graficos", r"texture|hd|graphic|visual|shader|reshade|enb|light|model|remaster|4k|upscal|weather|textura"),
    ("controles", r"control|gamepad|xinput|camera|mouse|keyboard|input"),
    ("interfaz", r"\bui\b|hud|interface|menu|radar|font|icon|map|interfaz"),
    ("audio", r"audio|sound|music|radio|voice|sonido"),
    ("idioma", r"translat|traduc|spanish|español|language|idioma|subtit"),
    ("contenido", r"mission|misi[oó]n|coche|veh[ií]culo|arma|car|vehicle|weapon|skin|ped|map|mod pack|total conversion|campaign|character|player"),
]
KIND_TEXT = {"arreglo": "Arreglo", "graficos": "Gráficos y texturas", "controles": "Controles", "interfaz": "Interfaz",
             "audio": "Audio", "idioma": "Idioma", "contenido": "Contenido nuevo", "otro": "Otro"}


class ModsError(Exception):
    pass


def kind_of(name: str, summary: str = "", category: str = "") -> str:
    """Puro (probado): clase de cambio a partir de la categoría de la web y, si no dice nada, del nombre/resumen."""
    for text in (category, name + " " + summary):
        t = (text or "").lower()
        for k, rx in KIND_WORDS:
            if re.search(rx, t):
                return k
    return "otro"


def clean_name(n: str) -> str:
    """Puro (probado): nombre para buscar el juego en las webs: sin «(2008)», ™, ®."""
    return re.sub(r"\s+", " ", re.sub(r"\(.*?\)|\[.*?\]|[™®©]", " ", n or "")).strip()


def norm(n: str) -> str:
    n = (n or "").lower()
    n = re.sub(r"\b(v|ver|version)\s*\d+(\.\d+)*\w*", " ", n)  # «v1.1», «version 2»
    n = re.sub(r"\(.*?\)|\[.*?\]", " ", n)
    return re.sub(r"[^a-z0-9]+", "", n)


def merge(items: list) -> list:
    """Puro (probado): junta el mismo mod publicado en varias webs (mismo nombre normalizado). El primero de cada grupo
    (por popularidad) queda como principal y los demás van en `also`."""
    groups: dict[str, dict] = {}
    order = []
    for it in sorted(items, key=lambda x: -(x.get("downloads") or 0) - 50 * (x.get("likes") or 0)):
        k = norm(it["name"]) or it["source"] + str(it["id"])
        if k in groups and it["source"] not in {groups[k]["source"], *[a["source"] for a in groups[k]["also"]]}:
            groups[k]["also"].append({"source": it["source"], "url": it["url"], "id": it["id"]})
            continue
        if k in groups:
            k = k + "#" + it["source"] + str(it["id"])
        groups[k] = dict(it, also=[])
        order.append(k)
    return [groups[k] for k in order]


# ---------- red ----------

def _get(url: str, data: bytes | None = None, headers: dict | None = None, timeout: int = 20) -> bytes:
    from . import sources
    h = {"User-Agent": UA, "Accept": "application/json, text/html"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout, context=sources._ssl_context()) as r:
        return r.read(4 * 1024 * 1024)


def _json(url: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    return json.loads(_get(url, data, {"Content-Type": "application/json"} if data else None))


# ---------- Nexus ----------

def nexus_game(name: str) -> str | None:
    q = 'query($n:String!){ games(filter:{name:{value:$n, op:MATCHES}}, count:10){ nodes{ name domainName } } }'
    d = _json(NEXUS_GQL, {"query": q, "variables": {"n": name}})
    nodes = ((d.get("data") or {}).get("games") or {}).get("nodes") or []
    for g in nodes:
        if norm(g["name"]) == norm(name):
            return g["domainName"]
    return None


def nexus_mods(domain: str, count: int = 40) -> list:
    q = ('query($d:String!,$c:Int!){ mods(filter:{gameDomainName:{value:$d}}, sort:{endorsements:{direction:DESC}}, count:$c)'
         '{ totalCount nodes{ modId name summary version endorsements downloads updatedAt author thumbnailUrl modCategory{name} } } }')
    d = _json(NEXUS_GQL, {"query": q, "variables": {"d": domain, "c": count}})
    if d.get("errors"):
        raise ModsError("Nexus: " + str(d["errors"][0].get("message", ""))[:120])
    out = []
    for m in ((d.get("data") or {}).get("mods") or {}).get("nodes") or []:
        cat = (m.get("modCategory") or {}).get("name") or ""
        out.append({"source": "nexus", "id": str(m["modId"]), "name": m["name"], "summary": m.get("summary") or "",
                    "url": "https://www.nexusmods.com/%s/mods/%s" % (domain, m["modId"]), "author": m.get("author") or "",
                    "version": m.get("version") or "", "downloads": m.get("downloads") or 0, "likes": m.get("endorsements") or 0,
                    "updated": _ts(m.get("updatedAt")), "category": cat, "image": m.get("thumbnailUrl") or "",
                    "kind": kind_of(m["name"], m.get("summary") or "", cat)})
    return out


# ---------- LibertyCity (mods de GTA) ----------

LC_GAMES = [("gta5", r"grand theft auto (v|5)\b"), ("sa", r"grand theft auto:? san andreas"),
            ("vc", r"grand theft auto:? vice city\b(?!\s+stories)"), ("gta3", r"grand theft auto (iii|3)\b")]


def libertycity_game(name: str) -> str | None:
    """Puro (probado): código del juego en libertycity.net (gta3, vc, sa, gta5), o None si no es de los suyos. Las
    ediciones «Definitive» son otro juego y no se mezclan."""
    n = clean_name(name).lower()
    if "definitive" in n:
        return None
    for code, rx in LC_GAMES:
        if re.search(rx, n):
            return code
    return None


def _int(v) -> int:
    try:
        return int(v or 0)
    except (TypeError, ValueError, OverflowError):
        return 0


def parse_libertycity(d: dict) -> list:
    """Puro (probado): la respuesta de /agent/search como lista de mods del formato común."""
    if not isinstance(d, dict):
        raise ModsError("LibertyCity: respuesta no válida")
    if not d.get("ok"):
        raise ModsError("LibertyCity: " + str(d.get("error") or d.get("message") or "respuesta no válida")[:120])
    out = []
    for m in d.get("results") if isinstance(d.get("results"), list) else []:
        if not isinstance(m, dict) or not m.get("page") or m.get("id") is None:
            continue
        name = html.unescape(str(m.get("title") or ""))
        summ = html.unescape(str(m.get("description") or ""))[:300]
        out.append({"source": "libertycity", "id": str(m["id"]), "name": name, "summary": summ, "url": m["page"], "author": "",
                    "version": "", "downloads": _int(m.get("downloads")), "likes": _int(m.get("rating_votes")),
                    "updated": 0, "category": "", "image": m.get("image") or "", "size": m.get("size") or "",
                    "rating": m.get("rating") or 0, "kind": kind_of(name, summ, "")})
    return out


def libertycity_mods(code: str, count: int = 25) -> list:
    q = urllib.parse.urlencode({"game": code, "sort": "popular", "limit": min(count, 25)})
    return parse_libertycity(json.loads(_get(LC + "/agent/search?" + q)))


# ---------- GameBanana ----------

def gamebanana_game(name: str) -> int | None:
    u = GB_API + "/Util/Search/Results?" + urllib.parse.urlencode({"_sModelName": "Game", "_sSearchString": name, "_nPerpage": 15})
    for r in _json(u).get("_aRecords") or []:
        if norm(r.get("_sName", "")) == norm(name):
            return int(r["_idRow"])
    return None


def gamebanana_mods(gid: int, pages: int = 2) -> list:
    out = []
    for page in range(1, pages + 1):
        u = "%s/Game/%d/Subfeed?_nPage=%d&_csvModelInclusions=Mod" % (GB_API, gid, page)
        d = _json(u)
        for r in d.get("_aRecords") or []:
            cat = (r.get("_aRootCategory") or {}).get("_sName") or ""
            img = ""
            media = (r.get("_aPreviewMedia") or {}).get("_aImages") or []
            if media:
                img = media[0].get("_sBaseUrl", "") + "/" + media[0].get("_sFile220", media[0].get("_sFile", ""))
            out.append({"source": "gamebanana", "id": str(r["_idRow"]), "name": r.get("_sName", ""), "summary": "",
                        "url": r.get("_sProfileUrl", ""), "author": (r.get("_aSubmitter") or {}).get("_sName", ""),
                        "version": r.get("_sVersion") or "", "downloads": 0, "likes": r.get("_nLikeCount") or 0,
                        "views": r.get("_nViewCount") or 0, "updated": r.get("_tsDateUpdated") or r.get("_tsDateModified") or 0,
                        "category": cat, "image": img, "kind": kind_of(r.get("_sName", ""), "", cat)})
        if (d.get("_aMetadata") or {}).get("_bIsComplete"):
            break
    return out


# ---------- ModDB ----------

ROMAN = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6"}


def moddb_slugs(name: str) -> list:
    """Puro (probado): slugs probables de ModDB («Grand Theft Auto III» → grand-theft-auto-iii, grand-theft-auto-3)."""
    base = re.sub(r"[^a-z0-9]+", "-", (name or "").lower().replace("&", "and")).strip("-")
    alt = "-".join(ROMAN.get(w, w) for w in base.split("-"))
    return list(dict.fromkeys([base, alt]))


def moddb_game(name: str) -> str | None:
    for s in moddb_slugs(name):
        try:
            _get("%s/games/%s" % (MODDB, s), timeout=15)
            return s
        except OSError:
            continue
    return None


def parse_moddb(page: str) -> list:
    """Puro (probado): mods de una página /games/<slug>/mods de ModDB."""
    out = []
    for blk in re.findall(r'<div class="row rowcontent[^"]*">(.*?)</p>\s*</div>', page, re.S):
        m = re.search(r'<h4><a href="(/mods/[^"]+)">([^<]+)</a>', blk)
        if not m:
            continue
        img = re.search(r'<img src="([^"]+)"', blk)
        t = re.search(r'<time datetime="([^"]+)"', blk)
        p = re.search(r"<p>(.*?)$", blk, re.S)
        name = html.unescape(m.group(2)).strip()
        summary = html.unescape(re.sub(r"<[^>]+>", "", p.group(1) if p else "")).strip()
        out.append({"source": "moddb", "id": m.group(1).rsplit("/", 1)[-1], "name": name, "summary": summary,
                    "url": MODDB + m.group(1), "author": "", "version": "", "downloads": 0, "likes": 0,
                    "updated": _ts(t.group(1) if t else ""), "category": "", "image": img.group(1) if img else "",
                    "kind": kind_of(name, summary)})
    return out


def moddb_mods(slug: str) -> list:
    return parse_moddb(_get("%s/games/%s/mods" % (MODDB, slug)).decode("utf-8", "replace"))


# ---------- juntar ----------

def _ts(iso: str | None) -> int:
    if not iso:
        return 0
    try:
        from datetime import datetime
        return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())
    except ValueError:
        return 0


def _cache_path(appid: str) -> str:
    return os.path.join(paths.cache_dir(), "mods", "%s.json" % re.sub(r"\D", "", str(appid)))


def db_entry(appid: str) -> dict:
    """Ficha del juego en la base de datos (ids en cada web, mods curados)."""
    for f in (os.path.join(paths.plugin_dir(), "db", "juegos.json"), os.path.join(paths.data_dir(), "db", "juegos.json")):
        try:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh).get(str(appid))
            if d:
                return d
        except (OSError, ValueError):
            continue
    return {}


def resolve(appid: str, name: str, known: dict | None = None) -> dict:
    """ids del juego en cada web: los de la base de datos y, si faltan, averiguados por nombre."""
    ids = dict((db_entry(appid).get("fuentes") or {}))
    ids.update({k: v for k, v in (known or {}).items() if v})
    finders = {"nexus": nexus_game, "gamebanana": gamebanana_game, "moddb": moddb_game, "libertycity": libertycity_game}
    q = clean_name(name)
    for k, fn in finders.items():
        if not ids.get(k):
            try:
                ids[k] = fn(q)
            except (OSError, ValueError) as e:
                paths.log("mods: no se pudo buscar el juego en", k, type(e).__name__)
                ids[k] = None
    return ids


def search(appid: str, name: str, refresh: bool = False) -> dict:
    """{items, sources:{fuente:{ok,count,msg,url}}, ids, at}. Caché de 6 h por juego."""
    cp = _cache_path(appid)
    if not refresh:
        try:
            with open(cp, encoding="utf-8") as fh:
                c = json.load(fh)
            if time.time() - c.get("at", 0) < CACHE_TTL:
                return c
        except (OSError, ValueError):
            pass
    prev = {}
    try:
        with open(cp, encoding="utf-8") as fh:
            prev = json.load(fh).get("ids") or {}
    except (OSError, ValueError):
        pass
    ids = resolve(appid, name, prev)
    jobs = {"nexus": (nexus_mods, ids.get("nexus")), "gamebanana": (gamebanana_mods, ids.get("gamebanana")),
            "moddb": (moddb_mods, ids.get("moddb")), "libertycity": (libertycity_mods, ids.get("libertycity"))}
    page = {"nexus": "https://www.nexusmods.com/%s/mods/", "gamebanana": "https://gamebanana.com/games/%s",
            "moddb": MODDB + "/games/%s/mods", "libertycity": LC + "/files/%s/"}
    items, st = [], {}
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        fut = {k: ex.submit(fn, arg) for k, (fn, arg) in jobs.items() if arg}
        for k, (_fn, arg) in jobs.items():
            if not arg:
                if k != "libertycity":  # solo existe para GTA: en los demás juegos no se enseña
                    st[k] = {"ok": False, "count": 0, "msg": "No encontré el juego en esta web"}
                continue
            try:
                got = fut[k].result(timeout=40)
                items += got
                st[k] = {"ok": True, "count": len(got), "url": page[k] % arg}
            except (OSError, ValueError, ModsError, concurrent.futures.TimeoutError) as e:
                st[k] = {"ok": False, "count": 0, "msg": str(e)[:140] or type(e).__name__, "url": page[k] % arg}
    curated = {u for r in (db_entry(appid).get("curados") or []) for u in r.get("enlaces", [])}
    out = merge(items)
    for it in out:
        it["curated"] = it["url"] in curated or any(a["url"] in curated for a in it["also"])
    res = {"items": out, "sources": st, "ids": ids, "at": int(time.time()), "name": name}
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    with open(cp + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(res, fh)
    os.replace(cp + ".tmp", cp)
    paths.log("mods: búsqueda", appid, name, ", ".join("%s=%s" % (k, v["count"]) for k, v in st.items()), "→", len(out), "mods")
    return res
