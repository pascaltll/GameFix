"""Nubes para las copias de partidas, con rclone (Google Drive, Dropbox, OneDrive, WebDAV/Nextcloud, SFTP, SMB…).

GameFix usa su propio archivo de rclone (~/.config/gamefix/rclone.conf, permisos 600): no toca el del usuario. Las
contraseñas las guarda rclone ofuscadas; GameFix nunca las escribe en el registro. Solo se usa `rclone copy` (nunca sync,
nunca delete): subir no borra nada en la nube y traer no borra nada aquí.
"""
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid

from . import paths

REMOTE_DIR = "GameFix/partidas"
PROVIDERS = {
    "drive": {"name": "Google Drive", "oauth": True, "params": {"scope": "drive.file"}},
    "dropbox": {"name": "Dropbox", "oauth": True, "params": {}},
    "onedrive": {"name": "OneDrive", "oauth": True, "params": {}},
    "webdav": {"name": "WebDAV / Nextcloud", "oauth": False,
               "fields": [["url", "Dirección (https://…/remote.php/dav/files/usuario)"], ["user", "Usuario"], ["pass", "Contraseña", "secret"]],
               "params": {"vendor": "other"}},
    "sftp": {"name": "SFTP (servidor SSH)", "oauth": False,
             "fields": [["host", "Servidor"], ["user", "Usuario"], ["pass", "Contraseña", "secret"], ["port", "Puerto (22)"]], "params": {}},
    "smb": {"name": "Carpeta de red (SMB)", "oauth": False,
            "fields": [["host", "Servidor"], ["user", "Usuario"], ["pass", "Contraseña", "secret"], ["share", "Carpeta compartida"]], "params": {}},
}
SECRET_KEYS = {"pass", "token", "password"}
_JOBS: dict = {}


class CloudError(Exception):
    pass


def rclone() -> str | None:
    cands = [shutil.which("rclone"), "/home/linuxbrew/.linuxbrew/bin/rclone", os.path.expanduser("~/.local/bin/rclone"),
             os.path.join(paths.data_dir(), "bin", "rclone"), "/usr/bin/rclone"]
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def conf_path() -> str:
    return os.path.join(paths.config_dir(), "rclone.conf")


def _run(args: list, timeout: int = 60, input_: str | None = None) -> subprocess.CompletedProcess:
    exe = rclone()
    if not exe:
        raise CloudError("Falta rclone (instálalo con «brew install rclone»)")
    os.makedirs(paths.config_dir(), exist_ok=True)
    if not os.path.exists(conf_path()):
        open(conf_path(), "a").close()
    os.chmod(conf_path(), 0o600)
    env = dict(os.environ, RCLONE_CONFIG=conf_path())
    try:
        return subprocess.run([exe, *args, "--config", conf_path()], capture_output=True, text=True, timeout=timeout, env=env, input=input_)
    except subprocess.TimeoutExpired as e:
        raise CloudError("rclone tardó demasiado") from e


def _clean_err(txt: str) -> str:
    """Último error legible de rclone, sin rutas largas."""
    lines = [l for l in (txt or "").splitlines() if "ERROR" in l or "Failed" in l or "error" in l.lower()]
    msg = (lines[-1] if lines else (txt or "").strip().splitlines()[-1:] or ["error desconocido"])
    msg = msg if isinstance(msg, str) else msg[0]
    return re.sub(r"^\S+ \S+ (ERROR|NOTICE) *: *", "", msg)[:200]


def valid_name(name: str) -> bool:
    return bool(re.match(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,30}$", name or ""))


# ---------- estado ----------

def _state_path():
    return os.path.join(paths.state_dir(), "nubes.json")


def _load_state() -> dict:
    try:
        with open(_state_path(), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _set_state(name: str, **kw):
    st = _load_state()
    st.setdefault(name, {}).update(kw, at=int(time.time()))
    os.makedirs(os.path.dirname(_state_path()), exist_ok=True)
    with open(_state_path() + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(st, fh, ensure_ascii=False, indent=1)
    os.replace(_state_path() + ".tmp", _state_path())


def enabled() -> list:
    return list(paths.load_config().get("partidas_nubes") or [])


def set_enabled(name: str, on: bool) -> list:
    cur = [n for n in enabled() if n != name]
    if on:
        cur.append(name)
    paths.set_config("partidas_nubes", cur)
    return cur


def remotes() -> list:
    """Nubes configuradas en GameFix: [{name, type, provider, enabled, last}]."""
    if not rclone():
        return []
    p = _run(["config", "dump"], timeout=20)
    try:
        d = json.loads(p.stdout or "{}")
    except ValueError:
        d = {}
    st, en = _load_state(), set(enabled())
    out = []
    for name, cfg in d.items():
        t = cfg.get("type", "")
        out.append({"name": name, "type": t, "provider": PROVIDERS.get(t, {}).get("name", t), "enabled": name in en,
                    "where": cfg.get("url") or cfg.get("host") or "", "last": st.get(name, {}),
                    "own_client": bool(cfg.get("client_id"))})
    return sorted(out, key=lambda r: r["name"].lower())


def info() -> dict:
    exe = rclone()
    ver = ""
    if exe:
        try:
            ver = (_run(["version"], timeout=10).stdout.splitlines() or [""])[0]
        except CloudError:
            pass
    return {"rclone": bool(exe), "version": ver, "remotes": remotes() if exe else [],
            "providers": [{"id": k, "name": v["name"], "oauth": v["oauth"], "fields": v.get("fields", [])} for k, v in PROVIDERS.items()]}


# ---------- crear / probar / quitar ----------

def create(kind: str, name: str, fields: dict) -> dict:
    """Nube con formulario (WebDAV, SFTP, SMB). La contraseña la ofusca rclone (--obscure)."""
    prov = PROVIDERS.get(kind)
    if not prov or prov["oauth"]:
        raise CloudError("Tipo de nube no válido aquí")
    if not valid_name(name):
        raise CloudError("Nombre no válido (letras, números, - y _)")
    if any(r["name"] == name for r in remotes()):
        raise CloudError("Ya existe una nube con ese nombre")
    args = ["config", "create", name, kind]
    params = dict(prov["params"])
    for f in prov.get("fields", []):
        v = str(fields.get(f[0], "")).strip()
        if v:
            params[f[0]] = v
    if kind == "webdav" and ("nextcloud" in params.get("url", "") or "remote.php" in params.get("url", "")):
        params["vendor"] = "nextcloud"
    for k, v in params.items():
        args.append("%s=%s" % (k, v))
    p = _run(args + ["--obscure", "--non-interactive"], timeout=30)
    if p.returncode != 0:
        raise CloudError(_clean_err(p.stderr))
    paths.log("nubes: creada", name, kind)  # sin parámetros: pueden llevar la contraseña
    t = test(name)
    if t["ok"]:
        set_enabled(name, True)
    return t


def test(name: str) -> dict:
    p = _run(["mkdir", "%s:%s" % (name, REMOTE_DIR)], timeout=40)
    if p.returncode != 0:
        msg = _clean_err(p.stderr)
        _set_state(name, ok=False, msg="No conecta: " + msg)
        return {"ok": False, "msg": "No conecta: " + msg}
    _set_state(name, ok=True, msg="Conectada")
    return {"ok": True, "msg": "Conectada"}


def delete(name: str) -> dict:
    """Quita la nube de GameFix (lo que ya se subió se queda en la nube)."""
    p = _run(["config", "delete", name], timeout=20)
    set_enabled(name, False)
    paths.log("nubes: quitada", name)
    return {"ok": p.returncode == 0}


# ---------- OAuth (Drive, Dropbox, OneDrive) ----------

OAUTH_TIMEOUT = 600  # 0.7.1: el inicio de sesión espera 10 min aunque el panel se cierre (el navegador de Steam lo cierra)


def oauth_start(kind: str, name: str, client: dict | None = None, replace: bool = False) -> dict:
    """Lanza `rclone authorize`: abre un servidor local (127.0.0.1:53682) y devuelve la dirección para iniciar sesión.
    Al terminar el inicio de sesión, crea la nube con el token. El panel consulta oauth_status(job)."""
    prov = PROVIDERS.get(kind)
    if not prov or not prov["oauth"]:
        raise CloudError("Tipo de nube no válido")
    if not valid_name(name):
        raise CloudError("Nombre no válido (letras, números, - y _)")
    if not replace and any(r["name"] == name for r in remotes()):
        raise CloudError("Ya existe una nube con ese nombre")
    params = dict(prov["params"])
    cid, csec = ((client or {}).get("client_id") or "").strip(), ((client or {}).get("client_secret") or "").strip()
    if cid or csec:
        if kind != "drive":
            raise CloudError("El client_id propio solo está preparado para Google Drive")
        if not re.fullmatch(r"[\w.-]+\.apps\.googleusercontent\.com", cid) or not re.fullmatch(r"[\w-]{10,}", csec):
            raise CloudError("Client ID o secreto no válidos (el ID termina en .apps.googleusercontent.com)")
        params.update(client_id=cid, client_secret=csec)
    exe = rclone()
    if not exe:
        raise CloudError("Falta rclone")
    for j in _JOBS.values():  # solo un inicio de sesión a la vez (el puerto 53682 es fijo)
        if j["state"] == "esperando":
            j["proc"].terminate()
            j["state"] = "cancelado"
    args = [exe, "authorize", kind]
    if params:  # 0.6.1: las opciones (scope de Drive, client_id) van ya al pedir permiso
        args.append(_blob(params))
    paths.log("nubes: inicio de sesión", kind, name, "(opciones: %s)" % ", ".join(params) if params else "",
              "reconectar" if replace else "")  # solo los nombres de las opciones: nunca el secreto
    proc = subprocess.Popen(args + ["--auth-no-open-browser"], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, env=dict(os.environ, RCLONE_CONFIG=conf_path()))
    job = uuid.uuid4().hex[:10]
    _JOBS[job] = {"state": "esperando", "url": "", "proc": proc, "msg": "", "name": name, "kind": kind}

    def expire():
        if _JOBS[job]["state"] == "esperando":
            paths.log("nubes: inicio de sesión caducado (10 min)", kind, name)
            proc.terminate()
            _JOBS[job].update(state="error", msg="Pasaron 10 minutos sin terminar el inicio de sesión")
    timer = threading.Timer(OAUTH_TIMEOUT, expire)
    timer.daemon = True
    timer.start()
    t0 = time.time()
    out = []

    def reader():
        for line in proc.stdout:
            out.append(line)
            m = re.search(r"(http://127\.0\.0\.1:53682/auth\?state=\S+)", line)
            if m and not _JOBS[job]["url"]:
                _JOBS[job]["url"] = m.group(1)
        proc.wait()
        txt = "".join(out)
        token = parse_authorize_output(txt)
        paths.log("nubes: rclone authorize terminó", kind, "código", proc.returncode, "permiso recibido" if token else "sin permiso",
                  "" if token else _clean_err(txt))
        if proc.returncode == 0 and token:
            timer.cancel()
            extra = {}
            if kind == "onedrive":  # 0.7.2: sin drive_id/drive_type rclone no abre OneDrive (su asistente los pregunta)
                try:
                    extra = onedrive_drive(token)
                except (OSError, ValueError, KeyError) as e:
                    paths.log("nubes: no se pudo saber la unidad de OneDrive", type(e).__name__)
            args = ["config", "create", name, kind, "token=" + token] + ["%s=%s" % kv for kv in {**params, **extra}.items()]
            p = _run(args + ["--non-interactive"], timeout=60)
            if p.returncode == 0:
                r = test(name)
                if r["ok"]:
                    set_enabled(name, True)
                _JOBS[job].update(state="listo" if r["ok"] else "error", msg=r["msg"])
                paths.log("nubes: conectada" if r["ok"] else "nubes: guardada pero la prueba falló", name, kind, r["msg"])
            else:
                _JOBS[job].update(state="error", msg=_clean_err(p.stderr))
                paths.log("nubes: no se pudo guardar la nube", name, _JOBS[job]["msg"])
        elif _JOBS[job]["state"] == "esperando":
            _JOBS[job].update(state="error", msg=_clean_err(txt) or "Inicio de sesión cancelado")
    threading.Thread(target=reader, daemon=True).start()
    while not _JOBS[job]["url"] and time.time() - t0 < 15 and proc.poll() is None:
        time.sleep(0.2)
    if not _JOBS[job]["url"]:
        raise CloudError("rclone no dio la dirección para iniciar sesión")
    return {"job": job, "url": _JOBS[job]["url"]}


def onedrive_drive(token: str, fetch=None) -> dict:
    """{drive_id, drive_type} de la unidad principal (Microsoft Graph /me/drive), con el token recién recibido."""
    acc = json.loads(token)["access_token"]
    if fetch is None:
        import urllib.request
        from . import sources

        def fetch(url, headers):
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, context=sources._ssl_context(), timeout=20) as r:
                return json.load(r)
    d = fetch("https://graph.microsoft.com/v1.0/me/drive", {"Authorization": "Bearer " + acc})
    if not re.fullmatch(r"[\w!.-]+", d["id"]) or d["driveType"] not in ("personal", "business", "documentLibrary"):
        raise ValueError("respuesta inesperada")
    return {"drive_id": d["id"], "drive_type": d["driveType"]}


def _blob(params: dict) -> str:
    """Opciones para `rclone authorize <backend> <blob>`: JSON en base64 URL sin relleno (lo que espera rclone)."""
    import base64
    return base64.urlsafe_b64encode(json.dumps(params, separators=(",", ":")).encode()).decode().rstrip("=")


def parse_authorize_output(txt: str) -> str | None:
    """Puro (probado): el token entre «--->» y «<---End paste». rclone lo da en JSON o, con opciones, en base64 con
    {"token": "..."} dentro. Devuelve el token como texto JSON, o None."""
    import base64
    m = re.search(r"--->\s*(.+?)\s*<---", txt or "", re.S)
    if not m:
        return None
    raw = m.group(1).strip()
    cands = [raw]
    try:
        cands.append(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode())
    except (ValueError, UnicodeDecodeError):
        pass
    for c in cands:
        try:
            d = json.loads(c)
        except ValueError:
            continue
        if isinstance(d, dict) and "access_token" in d:
            return json.dumps(d, separators=(",", ":"))
        if isinstance(d, dict) and isinstance(d.get("token"), str) and "access_token" in d["token"]:
            return d["token"]
        if isinstance(d, dict) and isinstance(d.get("token"), dict):
            return json.dumps(d["token"], separators=(",", ":"))
    return None


def oauth_status(job: str) -> dict:
    j = _JOBS.get(job)
    if not j:
        return {"state": "desconocido"}
    return {"state": j["state"], "msg": j["msg"], "name": j["name"]}


def oauth_cancel(job: str) -> dict:
    j = _JOBS.get(job)
    if j and j["state"] == "esperando":
        paths.log("nubes: inicio de sesión cancelado por el usuario", j.get("kind", ""), j["name"])
        j["proc"].terminate()
        j["state"] = "cancelado"
    return {"ok": True}


def oauth_pending() -> dict:
    """El inicio de sesión que sigue esperando (para que el panel lo retome al volver del navegador)."""
    for job, j in _JOBS.items():
        if j["state"] == "esperando":
            return {"job": job, "url": j["url"], "name": j["name"], "kind": j.get("kind", "")}
    return {}


# ---------- subir / traer ----------

def upload_file(zpath: str, appid: str, names: list | None = None) -> dict:
    out = {}
    for name in names if names is not None else enabled():
        p = _run(["copy", zpath, "%s:%s/%s" % (name, REMOTE_DIR, appid)], timeout=300)
        ok = p.returncode == 0
        msg = "Subida %s" % os.path.basename(zpath) if ok else "Error al subir: " + _clean_err(p.stderr)
        _set_state(name, ok=ok, msg=msg)
        out[name] = {"ok": ok, "msg": msg}
        paths.log("nubes:", name, msg)
    return out


def upload_async(zpath: str, appid: str):
    if enabled() and rclone():
        threading.Thread(target=lambda: _safe(upload_file, zpath, appid), daemon=True).start()


def _safe(fn, *a):
    try:
        return fn(*a)
    except CloudError as e:
        paths.log("nubes: error", e)


def sync_up(name: str, local_dir: str) -> dict:
    """Sube todas las copias locales que falten (copy: no borra nada)."""
    p = _run(["copy", local_dir, "%s:%s" % (name, REMOTE_DIR)], timeout=900)
    ok = p.returncode == 0
    msg = "Todas las copias subidas" if ok else "Error al subir: " + _clean_err(p.stderr)
    _set_state(name, ok=ok, msg=msg)
    paths.log("nubes:", name, msg)
    return {"ok": ok, "msg": msg}


def sync_down(name: str, local_dir: str) -> dict:
    """Trae de la nube las copias que no estén aquí (p. ej. tras reinstalar). No borra ni sobrescribe nada local."""
    os.makedirs(local_dir, exist_ok=True)
    p = _run(["copy", "%s:%s" % (name, REMOTE_DIR), local_dir, "--ignore-existing", "--include", "*/*.zip"], timeout=900)
    ok = p.returncode == 0
    msg = "Copias de la nube traídas" if ok else "Error al traer: " + _clean_err(p.stderr)
    _set_state(name, ok=ok, msg=msg)
    paths.log("nubes:", name, msg)
    return {"ok": ok, "msg": msg}
