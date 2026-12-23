#!/usr/bin/env python3
"""Descarga mods de Nexus Mods con una cuenta gratuita (slow download) sin abrir el navegador de Steam.
Usa el Chromium de Playwright (venv del servicio local) con un perfil propio que guarda la sesión.
La primera vez (o si caduca) importa las cookies de nexusmods.com del navegador de Steam; si aun así pide inicio de sesión
o captcha, con --visible abre la ventana para resolverlo a mano y la descarga se captura sola.
  nexus_descarga.py archivos <juego> <mod>            lista los archivos del mod (file_id, nombre)
  nexus_descarga.py bajar <juego> <mod> <file_id>     descarga a ~/.local/share/gamefix/mods
  nexus_descarga.py buscar <juego> "<texto>"          busca mods del juego (nombre, id, URL)
Opciones: --visible (ventana real para login/captcha; por defecto xvfb), --salida DIR.
Nunca imprime cookies ni credenciales. Ver .claude/skills/nexus-descarga/SKILL.md."""
import hashlib, os, re, shutil, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path
VENV = Path.home() / "Games/local-catalog-service/.venv/bin/python"
if Path(sys.prefix).resolve() != VENV.parent.parent.resolve() and VENV.exists() and "NEXUS_EN_VENV" not in os.environ:   # Playwright vive en el venv del servicio local
    os.environ["NEXUS_EN_VENV"] = "1"
    args = [str(VENV), __file__] + sys.argv[1:]
    if "--visible" not in sys.argv and not os.environ.get("DISPLAY_NEXUS_REAL"):
        args = ["xvfb-run", "-a"] + args
    os.execvp(args[0], args)
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
PERFIL = Path.home() / ".cache/catalog-service/nexus-profile-prueba-propio"
COOKIES = Path.home() / ".local/share/Steam/config/htmlcache/Default/Cookies"
DESTINO = Path.home() / ".local/share/gamefix/mods"
KEY = hashlib.pbkdf2_hmac("sha1", b"peanuts", b"saltysalt", 1, 16)

def _cookies():
    def dec(blob, host):
        if blob[:3] != b"v10": return None
        p = subprocess.run(["openssl", "enc", "-d", "-aes-128-cbc", "-K", KEY.hex(), "-iv", (b" " * 16).hex()], input=blob[3:], capture_output=True)
        if p.returncode: return None
        v = p.stdout
        if v[:32] == hashlib.sha256(host.encode()).digest(): v = v[32:]
        try: return v.decode()
        except UnicodeDecodeError: return None
    if not COOKIES.exists(): return []
    t = tempfile.mktemp(); shutil.copy(COOKIES, t); out = []
    try:
        for host, name, path, exp, sec, ho, ss, blob in sqlite3.connect(t).execute("select host_key,name,path,expires_utc,is_secure,is_httponly,samesite,encrypted_value from cookies where host_key like '%nexusmods.com'"):
            v = dec(bytes(blob), host)
            if v is None: continue
            d = {"name": name, "value": v, "domain": host, "path": path, "secure": bool(sec), "httpOnly": bool(ho), "sameSite": {0: "None", 1: "Lax", 2: "Strict"}.get(ss, "Lax")}
            if exp: d["expires"] = exp / 1e6 - 11644473600
            if d["sameSite"] == "None" and not d["secure"]: d["sameSite"] = "Lax"
            out.append(d)
    finally: os.remove(t)
    return out

def _contexto(p, visible):
    PERFIL.mkdir(parents=True, exist_ok=True); os.chmod(PERFIL, 0o700)
    chrome = sorted(Path.home().glob(".cache/ms-playwright/chromium-*/chrome-linux*/chrome"))[-1]
    ctx = p.chromium.launch_persistent_context(str(PERFIL), headless=False, accept_downloads=True, executable_path=str(chrome), viewport={"width": 1280, "height": 900},
                                               args=["--no-sandbox", "--disable-dev-shm-usage"], ignore_default_args=["--enable-automation"])
    try: ctx.add_cookies(_cookies())
    except Exception: pass
    return ctx

def _abrir(pg, url, visible):
    pg.goto(url, wait_until="domcontentloaded", timeout=60000); time.sleep(6)
    for _ in range(100 if visible else 1):   # login o captcha: esperar a que el usuario lo resuelva en la ventana visible
        t = pg.title().lower()
        if "just a moment" in t or "log in" in t or "sign in" in t or "attention required" in t:
            if not visible: sys.exit("NEXUS PIDE LOGIN O CAPTCHA: repetir con --visible para resolverlo a mano (la sesión queda guardada)")
            print("esperando a que resuelvas el login/captcha en la ventana…", flush=True); time.sleep(6)
        else: return
    sys.exit("no se resolvió el login/captcha a tiempo")

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--") and x != str(DESTINO)]
    visible = "--visible" in sys.argv; destino = DESTINO
    if "--salida" in sys.argv: destino = Path(sys.argv[sys.argv.index("--salida") + 1]); a.remove(str(destino)) if str(destino) in a else None
    if len(a) < 3: sys.exit(__doc__)
    cmd, juego = a[0], a[1]
    with sync_playwright() as p:
        ctx = _contexto(p, visible)
        try:
            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            if cmd == "buscar":
                _abrir(pg, f"https://www.nexusmods.com/{juego}/search/?gsearch={a[2].replace(' ', '%20')}&gsearchtype=mods", visible); time.sleep(4)
                for x in pg.evaluate("""() => [...document.querySelectorAll('a[href*="/mods/"]')].map(e => [(e.innerText||'').trim().replace(/\\s+/g,' ').slice(0,70), e.href.split('?')[0]])"""):
                    if x[0] and re.search(r"/mods/\d+$", x[1]): print(x[1].split("/")[-1].rjust(6), x[0], x[1])
            elif cmd == "archivos":
                _abrir(pg, f"https://www.nexusmods.com/{juego}/mods/{a[2]}?tab=files", visible); time.sleep(3)
                for x in pg.evaluate("""() => [...document.querySelectorAll('[data-id], a[href*="file_id"]')].map(e => [e.getAttribute('data-id') || (e.href.match(/file_id=(\\d+)/)||[])[1], (e.innerText||e.id||'').trim().replace(/\\s+/g,' ').slice(0,70)])"""):
                    if x[0]: print(x[0], x[1])
            elif cmd == "bajar":
                _abrir(pg, f"https://www.nexusmods.com/{juego}/mods/{a[2]}?tab=files&file_id={a[3]}", visible)
                slow = pg.get_by_role("button", name=re.compile(r"slow download", re.I)).or_(pg.get_by_role("link", name=re.compile(r"slow download", re.I)))
                if not slow.count(): sys.exit("no hay botón «Slow download» (¿archivo o login?): ver la captura en ~/qam-capturas/nexus-archivo.png") if pg.screenshot(path=str(Path.home() / "qam-capturas/nexus-archivo.png")) is not None or True else 0
                try:
                    with pg.expect_download(timeout=420000) as dl:
                        slow.first.click(); time.sleep(3)
                        est = pg.get_by_role("button", name=re.compile(r"standard download", re.I))   # archivos de más de 500 MB: diálogo «descarga reanudable / estándar»
                        if est.count(): est.first.click()
                except PWTimeout:
                    (Path.home() / "qam-capturas").mkdir(exist_ok=True); pg.screenshot(path=str(Path.home() / "qam-capturas/nexus-timeout.png")); sys.exit("tiempo agotado esperando la descarga; captura en ~/qam-capturas/nexus-timeout.png")
                destino.mkdir(parents=True, exist_ok=True); d = dl.value; dest = destino / d.suggested_filename; d.save_as(dest)
                print("DESCARGADO", dest, dest.stat().st_size, "bytes sha256", hashlib.sha256(dest.read_bytes()).hexdigest())
            else: sys.exit(__doc__)
        except PWTimeout as e: sys.exit("tiempo agotado: " + str(e)[:100])
        finally: ctx.close()
main()
