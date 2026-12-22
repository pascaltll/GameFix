"""De dónde sale cada parche: un .zip local (carpetas de mods) o una release de GitHub (descargada y guardada en caché).

Descargas: solo https://github.com / api.github.com, con límite de tiempo y tamaño. La primera descarga fija su SHA-256
en la caché (`lock.json`); si una descarga posterior del mismo archivo no coincide, se rechaza.
"""
import fnmatch
import hashlib
import json
import os
import shutil
import urllib.request

from . import paths, progress

MAX_BYTES = 512 * 1024 * 1024
UA = "GameFix (QAM app)"


class SourceError(Exception):
    pass


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def find_local(name: str, dirs, max_depth: int = 3) -> str | None:
    """Busca un archivo por nombre exacto (o patrón) en las carpetas de mods, sin bajar más de max_depth niveles."""
    for d in dirs:
        base = os.path.expanduser(d)
        if not os.path.isdir(base):
            continue
        depth0 = base.rstrip(os.sep).count(os.sep)
        for root, dirnames, files in os.walk(base):
            if root.count(os.sep) - depth0 >= max_depth:
                dirnames[:] = []
            for f in sorted(files):
                if f == name or fnmatch.fnmatch(f, name):
                    return os.path.join(root, f)
    return None


def pick_asset(assets: list, pattern: str) -> dict | None:
    """Puro (probado): primer asset de una release cuyo nombre encaja con el patrón."""
    for a in assets or []:
        if fnmatch.fnmatch(a.get("name", ""), pattern):
            return a
    return None


def _get(url: str, timeout: int = 20, pinned: bool = False):
    # Sin hash fijado solo GitHub; con hash fijado (fuente «url») vale cualquier https: lo que llegue se comprueba igual.
    if pinned and url.startswith("https://"):
        pass
    elif not (url.startswith("https://api.github.com/") or url.startswith("https://github.com/")
            or url.startswith("https://objects.githubusercontent.com/") or url.startswith("https://release-assets.githubusercontent.com/")):
        raise SourceError("dirección no permitida: " + url)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout, context=_ssl_context())


_CA_BUNDLES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
               "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem", "/etc/ssl/cert.pem")


def _ssl_context():
    """El Python que trae Decky (empaquetado) no sabe dónde están los certificados del sistema: sin esto, toda descarga
    falla con CERTIFICATE_VERIFY_FAILED desde el panel (en la terminal sí iba). Se verifica igual; solo se indica el archivo."""
    import ssl
    paths_ = ssl.get_default_verify_paths()
    if (paths_.cafile and os.path.isfile(paths_.cafile)) or (paths_.capath and os.path.isdir(paths_.capath) and os.listdir(paths_.capath)):
        return ssl.create_default_context()
    for ca in _CA_BUNDLES:
        if os.path.isfile(ca):
            return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


def _lock_path():
    return os.path.join(paths.cache_dir(), "lock.json")


def _lock() -> dict:
    try:
        with open(_lock_path(), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _save_lock(d: dict):
    os.makedirs(paths.cache_dir(), exist_ok=True)
    with open(_lock_path(), "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=1)


def github_release(repo: str, pattern: str, tag: str = "", offline_ok: bool = True) -> dict:
    """Descarga (o reutiliza de la caché) el asset de la release. Devuelve {path, version, sha256}."""
    cdir = os.path.join(paths.cache_dir(), "downloads", repo.replace("/", "_"))
    os.makedirs(cdir, exist_ok=True)
    rel = None
    try:
        url = "https://api.github.com/repos/%s/releases/%s" % (repo, ("tags/" + tag) if tag else "latest")
        with _get(url) as r:
            rel = json.load(r)
    except Exception as e:  # noqa: BLE001 — sin red: se usa lo que haya en caché
        cached = sorted(f for f in os.listdir(cdir) if fnmatch.fnmatch(f, pattern))
        if cached and offline_ok:
            p = os.path.join(cdir, cached[-1])
            paths.log("github: sin respuesta (%s); uso la caché %s" % (e, cached[-1]))
            return {"path": p, "version": "", "sha256": sha256(p)}
        raise SourceError("No se pudo consultar GitHub (%s) y no hay copia en caché." % e)
    a = pick_asset(rel.get("assets"), pattern)
    if not a:
        raise SourceError("La release %s de %s no tiene un archivo que encaje con %s" % (rel.get("tag_name"), repo, pattern))
    dest = os.path.join(cdir, a["name"])
    lock = _lock()
    key = "%s/%s" % (repo, a["name"])
    if not os.path.isfile(dest):
        if int(a.get("size") or 0) > MAX_BYTES:
            raise SourceError("Archivo demasiado grande: %s" % a["name"])
        tmp = dest + ".part"
        paths.log("descargando", a["browser_download_url"])
        jid = progress.start(a["name"], "GitHub", int(a.get("size") or 0))
        try:
            with _get(a["browser_download_url"], timeout=60) as r, open(tmp, "wb") as fh:
                n = 0
                for b in iter(lambda: r.read(1 << 16), b""):
                    n += len(b)
                    if n > MAX_BYTES:
                        raise SourceError("Descarga demasiado grande")
                    fh.write(b)
                    progress.update(jid, n)
            os.replace(tmp, dest)
        except BaseException as e:  # noqa: BLE001 — se informa y se vuelve a lanzar
            progress.finish(jid, str(e) or type(e).__name__)
            raise
        progress.finish(jid)
    h = sha256(dest)
    if key in lock and lock[key] != h:
        bad = dest + ".no-coincide"
        shutil.move(dest, bad)
        raise SourceError("La descarga de %s no coincide con la guardada antes (apartada en %s)" % (a["name"], bad))
    lock[key] = h
    _save_lock(lock)
    return {"path": dest, "version": str(rel.get("tag_name") or "").lstrip("v"), "sha256": h}


def resolve(source: dict, cfg: dict) -> dict:
    """Fuente de una receta → {path, version, sha256}. Lanza SourceError con un mensaje para el usuario."""
    kind = source.get("type")
    if kind == "local":
        p = find_local(source["file"], cfg.get("mods_dirs") or [])
        if not p:
            raise SourceError("No encuentro «%s» en las carpetas de mods: %s%s" % (source["file"], ", ".join(cfg.get("mods_dirs") or []),
                              (" · Descárgalo de %s" % source["help"]) if source.get("help") else ""))
        h = sha256(p)
        want = source.get("sha256")
        if want and want != h:
            raise SourceError("«%s» no es el archivo esperado (SHA-256 distinto)" % os.path.basename(p))
        return {"path": p, "version": source.get("version", ""), "sha256": h}
    if kind == "github-release":
        return github_release(source["repo"], source["asset"], source.get("tag", ""))
    if kind == "url":
        return download_url(source["url"], source["sha256"], source.get("version", ""))
    raise SourceError("Tipo de fuente desconocido: %s" % kind)


def url_cache_path(url: str) -> str:
    host = url.split("/")[2].replace(":", "_")
    return os.path.join(paths.cache_dir(), "downloads", "url_" + host, os.path.basename(url.split("?")[0]) or "descarga")


def download_url(url: str, want: str, version: str = "") -> dict:
    """Descarga directa (mods que no están en GitHub). El SHA-256 es obligatorio: si no coincide, se aparta y falla."""
    dest = url_cache_path(url)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if not (os.path.isfile(dest) and sha256(dest) == want):
        tmp = dest + ".part"
        paths.log("descargando", url)
        jid = progress.start(os.path.basename(dest), url.split("/")[2])
        try:
            with _get(url, timeout=60, pinned=True) as r, open(tmp, "wb") as fh:
                try:
                    progress.update(jid, 0, int(r.headers.get("Content-Length") or 0))
                except (TypeError, ValueError):
                    pass
                n = 0
                for b in iter(lambda: r.read(1 << 16), b""):
                    n += len(b)
                    if n > MAX_BYTES:
                        raise SourceError("Descarga demasiado grande")
                    fh.write(b)
                    progress.update(jid, n)
            os.replace(tmp, dest)
        except BaseException as e:  # noqa: BLE001
            progress.finish(jid, str(e) or type(e).__name__)
            raise
        progress.finish(jid)
    h = sha256(dest)
    if h != want:
        bad = dest + ".no-coincide"
        shutil.move(dest, bad)
        raise SourceError("La descarga de %s no es el archivo esperado (SHA-256 distinto; apartada en %s)" % (os.path.basename(dest), bad))
    return {"path": dest, "version": version, "sha256": h}
