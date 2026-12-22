#!/usr/bin/env python3
"""Banco de pruebas de Hitman: Codename 47 (plugin c47-pad.asi): prueba rápida, con veredicto automático.

Uso:  python3 tools/c47_banco.py [--asi RUTA] [--ini CLAVE=VALOR ...] [--ordenes "tecla 28;teclaex 80"] [--cierra] [--captura NOMBRE]
Hace: (1) se niega si el juego ya está abierto; (2) copia el .asi y fija el ini (Debug=1) en la carpeta del juego;
(3) lanza el juego por Steam y manda Esc hasta que el menú dibuja su vista 4:3 (marca en la sonda); (4) captura la pantalla de gamescope
y mide el cuadro de arte del menú; (5) imprime VEREDICTO (ancho/alto del arte frente a lo esperado); (6) con --cierra cierra el juego.
Solo teclea Esc y las órdenes que pidas en ESTE juego (lanzado por el banco). Requiere xdotool y PIL. No guarda lo que escribe el usuario.
"""
import argparse, os, re, shutil, subprocess, sys, time
from pathlib import Path

JUEGO = Path.home() / ".local/share/Steam/steamapps/common/Hitman Codename 47"
SCR = JUEGO / "scripts"
CAP = Path(os.environ.get("C47_CAPTURAS", str(Path.home() / ".cache/c47-banco")))


def abierto():
    return subprocess.run(["pgrep", "-f", "AppId=6900|Hitman.Exe"], capture_output=True).stdout.strip() != b""


def captura(nombre):
    CAP.mkdir(parents=True, exist_ok=True)
    png = Path("/tmp/gamescope.png"); png.unlink(missing_ok=True)
    subprocess.run(["xprop", "-root", "-f", "GAMESCOPECTRL_REQUEST_SCREENSHOT", "32c", "-set", "GAMESCOPECTRL_REQUEST_SCREENSHOT", "1"],
                   env={**os.environ, "DISPLAY": ":0"}, capture_output=True)
    for _ in range(12):
        time.sleep(0.6)
        if png.exists() and png.stat().st_size > 0:
            break
    time.sleep(0.4)
    from PIL import Image
    im = Image.open(png).convert("RGB"); dest = CAP / f"{nombre}.png"; im.save(dest)
    return im, dest


def medir_arte(im):
    """Caja del arte blanco del menú: columnas/filas con muchos píxeles casi blancos."""
    w, h = im.size; px = im.convert("L").load()
    cols = [x for x in range(w) if sum(1 for y in range(h // 6, h * 5 // 6, 4) if px[x, y] > 225) > 0.35 * (h * 4 // 6 // 4)]
    rows = [y for y in range(h) if sum(1 for x in range(w // 4, w * 3 // 4, 4) if px[x, y] > 225) > 0.25 * (w // 2 // 4)]
    if not cols or not rows:
        return None
    return min(cols), max(cols), min(rows), max(rows)


def medir_contenido(im):
    """Caja de todo lo que no es negro (el menú ocupa solo el centro si está recortado)."""
    w, h = im.size; px = im.convert("L").load()
    cols = [x for x in range(w) if any(px[x, y] > 24 for y in range(0, h, 6))]
    return (min(cols), max(cols)) if cols else None


def xd(*a):
    subprocess.run(["xdotool", *a], env={**os.environ, "DISPLAY": ":0"}, capture_output=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asi", default=str(Path(__file__).resolve().parents[1] / "asi/c47-pad/c47-pad.asi"))
    ap.add_argument("--ini", action="append", default=[], help="CLAVE=VALOR en [PAD] de scripts/c47-pad.ini")
    ap.add_argument("--ordenes", default="", help="órdenes del plugin separadas por ';' (p. ej. 'tecla 28;teclaex 80')")
    ap.add_argument("--cierra", action="store_true")
    ap.add_argument("--captura", default="banco")
    ap.add_argument("--espera", type=int, default=100)
    a = ap.parse_args()
    if abierto():
        sys.exit("PARADO: Codename 47 ya está abierto (no toco una sesión en marcha).")
    shutil.copy2(a.asi, SCR / "c47-pad.asi")
    ini = {"Enabled": "1", "LookSpeed": "14", "CursorSpeed": "25", "DeadzonePercent": "22", "MenuFit": "1", "Debug": "1"}
    for kv in a.ini:
        k, v = kv.split("=", 1); ini[k] = v
    (SCR / "c47-pad.ini").write_text("[PAD]\n" + "".join(f"{k}={v}\n" for k, v in ini.items()))
    for f in SCR.glob("c47-pad*.log"):
        f.unlink()
    t0 = time.time()
    subprocess.Popen(["systemd-run", "--user", "--collect", "--quiet", "steam", "steam://rungameid/6900"])
    sonda = SCR / "c47-pad-sonda.log"; listo = False
    time.sleep(8)
    relanzado = False
    while time.time() - t0 < a.espera:
        if not relanzado and time.time() - t0 > 28 and not abierto():   # Steam a veces ignora el primer arranque tras cerrar el juego
            subprocess.Popen(["systemd-run", "--user", "--collect", "--quiet", "steam", "steam://rungameid/6900"]); relanzado = True
        if subprocess.run(["pgrep", "-f", "Hitman.Exe"], capture_output=True).stdout.strip():   # solo teclea Esc si el juego está en marcha (no en la interfaz de Steam)
            xd("key", "Escape")
        time.sleep(1.5)
        if sonda.exists() and "glViewport nuevo (320,120" in sonda.read_text(errors="ignore"):
            listo = True; break
    if not listo:
        print("VEREDICTO: NO LLEGÓ AL MENÚ en", a.espera, "s"); sys.exit(2)
    print(f"menú alcanzado en {time.time() - t0:.0f} s"); time.sleep(4)
    ordenes = [o for o in a.ordenes.split(";") if o.strip()]
    for o in ordenes:
        (SCR / "c47-pad-orden.txt").write_text(o.strip() + "\n"); time.sleep(3.5)
    im, dest = captura(a.captura)
    caja = medir_arte(im)
    cont = medir_contenido(im)
    if cont:
        print(f"contenido no negro: x {cont[0]}-{cont[1]} ({cont[1] - cont[0] + 1} px de {im.size[0]})")
    if caja:
        x0, x1, y0, y1 = caja; print(f"arte: x {x0}-{x1} ({x1 - x0 + 1} px) y {y0}-{y1} ({y1 - y0 + 1} px) en {im.size[0]}x{im.size[1]} → {dest}")
        ok = (x1 - x0 + 1) >= 900
        print("VEREDICTO:", "AMPLIADO (≥900 px de ancho)" if ok else "SIN AMPLIAR")
    else:
        print("VEREDICTO: no se detectó el arte (¿transición?) →", dest)
    if a.cierra:
        for p in subprocess.run(["pgrep", "-f", "reaper SteamLaunch AppId=6900"], capture_output=True, text=True).stdout.split():
            subprocess.run(["kill", "-TERM", p])
        time.sleep(8); subprocess.run(["pkill", "-KILL", "-f", "AppId=6900"])


if __name__ == "__main__":
    main()
