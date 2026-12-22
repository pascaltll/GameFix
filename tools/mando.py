#!/usr/bin/env python3
"""Genera el dibujo del mando para un juego: SVG, PNG y TGA con alfa (el que lee el mod dentro del juego).
Uso: mando.py controles/6850.json --lang es --out salida.svg [--png salida.png] [--tga salida.tga] [--fondo transparente|oscuro]
El dibujo en sí está en gamefix/mando.py (el plugin lo usa tal cual, sin herramientas externas)."""
import argparse, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gamefix import mando as M

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("json"); ap.add_argument("--lang", default="es"); ap.add_argument("--out", required=True)
    ap.add_argument("--png"); ap.add_argument("--tga"); ap.add_argument("--fondo", default="transparente", choices=["transparente", "oscuro"])
    a = ap.parse_args(); d = M.cargar(a.json)
    open(a.out, "w", encoding="utf-8").write(M.svg(d, a.lang, a.fondo))
    if a.png or a.tga:
        png = a.png or a.out + ".png"
        subprocess.run(["rsvg-convert", "-w", "1920", "-h", "1080", "-o", png, a.out], check=True)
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
