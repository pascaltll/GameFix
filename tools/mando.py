#!/usr/bin/env python3
"""Genera el dibujo del mando para un juego: SVG, PNG y TGA con alfa (el que lee el mod dentro del juego).
Uso: mando.py controles/6850.json --lang es --out salida.svg [--png salida.png] [--tga salida.tga] [--fondo transparente|oscuro]
El dibujo en sí está en gamefix/mando.py (el plugin lo usa tal cual, sin herramientas externas)."""
import argparse, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gamefix import mando as M

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("json"); ap.add_argument("--lang", default="es"); ap.add_argument("--out", default="/dev/null")
    ap.add_argument("--png"); ap.add_argument("--tga"); ap.add_argument("--fondo", default="transparente", choices=["transparente", "oscuro"])
    ap.add_argument("--preset", help="id de una configuración de presets"); ap.add_argument("--solo", action="store_true", help="solo mando y etiquetas, fondo transparente")
    ap.add_argument("--mod", help="carpeta del juego: escribe h2e_pad_<configuración>_<idioma>.tga de todas las configuraciones e idiomas")
    a = ap.parse_args(); d = M.cargar(a.json)
    if a.mod:
        import tempfile
        ids = [p["id"] for p in d.get("presets", [])] or [None]
        with tempfile.TemporaryDirectory() as t:
            for i in ids:
                for lg in ("es", "en"):
                    dd = M.con_preset(d, i); sv = os.path.join(t, "x.svg"); pn = os.path.join(t, "x.png")
                    open(sv, "w", encoding="utf-8").write(M.svg(dd, lg, solo=True, tema='claro'))
                    w, h = M.SOLO[2], M.SOLO[3]
                    subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", pn, sv], check=True)
                    png_a_tga(pn, os.path.join(a.mod, f"h2e_pad_{i or 'standard'}_{lg}.tga"))
        return
    dd = M.con_preset(d, a.preset)
    open(a.out, "w", encoding="utf-8").write(M.svg(dd, a.lang, a.fondo, a.solo))
    if a.png or a.tga:
        png = a.png or a.out + ".png"
        w, h = (M.SOLO[2], M.SOLO[3]) if a.solo else (1920, 1080)
        subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", png, a.out], check=True)
        if a.tga: png_a_tga(png, a.tga)

def png_a_tga(png, tga):
    """TGA 32 bits con RLE (origen arriba a la izquierda, BGRA): el mod lo lee sin librerías."""
    from PIL import Image
    im = Image.open(png).convert("RGBA"); w, h = im.size; px = im.tobytes()
    out = bytearray(bytes([0, 0, 10, 0, 0, 0, 0, 0, 0, 0, 0, 0]) + w.to_bytes(2, "little") + h.to_bytes(2, "little") + bytes([32, 0x28]))
    for y in range(h):
        row = [px[(y * w + x) * 4:(y * w + x) * 4 + 4] for x in range(w)]; row = [bytes((p[2], p[1], p[0], p[3])) for p in row]
        x = 0
        while x < w:
            n = 1
            while x + n < w and n < 128 and row[x + n] == row[x]: n += 1
            if n > 1: out += bytes([0x80 | (n - 1)]) + row[x]; x += n; continue
            s = x; x += 1
            while x < w and x - s < 128 and (x + 1 >= w or row[x] != row[x + 1]): x += 1
            out += bytes([x - s - 1]) + b"".join(row[s:x])
    open(tga, "wb").write(out)

if __name__ == "__main__": main()
