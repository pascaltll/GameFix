#!/usr/bin/env python3
"""Recorre la pantalla actual de Hitman: Codename 47 con las órdenes `nav l/r/u/d` del plugin c47-pad (Debug=1) y anota
qué control queda señalado tras cada movimiento (c47-pad-nav.log, líneas «intento id=… SEÑALADO»).
Solo mueve el foco: no pulsa A ni B. Informa de controles que no se alcanzan con ninguna dirección.
Uso: c47_nav_recorrido.py [--pasos N]   (el juego debe estar abierto en la pantalla a revisar, sin usar el mando a la vez)."""
import os, re, sys, time, collections
G = os.path.expanduser("~/.local/share/Steam/steamapps/common/Hitman Codename 47/scripts")
ORD, NAV = os.path.join(G, "c47-pad-orden.txt"), os.path.join(G, "c47-pad-nav.log")
def orden(t, espera=1.8):
    open(ORD, "w").write(t + "\n"); time.sleep(espera)
def lineas(): return open(NAV, errors="replace").read().splitlines() if os.path.exists(NAV) else []
def señalado(desde):
    ids = []
    for l in lineas()[desde:]:
        m = re.search(r"intento id=(\d+) .*SEÑALADO", l)
        if m: ids.append(int(m.group(1)))
    return ids[-1] if ids else None
pasos = int(sys.argv[sys.argv.index("--pasos") + 1]) if "--pasos" in sys.argv else 8
orden("navinfo", 2.5)
info = [l for l in lineas() if re.search(r"tipo=\d+ id=\d+", l)][-12:]
ctrl = {}
for l in info:
    m = re.search(r"id=(\d+) «([^»]*)» centro=\(([\d.]+),([\d.]+)\).*?(INALCANZABLE)?\s*$", l)
    if m: ctrl[int(m.group(1))] = (m.group(2), float(m.group(3)), float(m.group(4)), bool(m.group(5)))
print("controles detectados:", {k: v[0:1] + ((v[1], v[2]),) + (("INALCANZABLE",) if v[3] else ()) for k, v in ctrl.items()})
vistos, trans = set(), collections.defaultdict(dict)
actual = None
for d in "rrrrlllluuuuddddrdrdludl"[:max(pasos, 4) * 3]:
    n0 = len(lineas()); orden("nav " + d)
    nuevo = señalado(n0)
    if nuevo is not None:
        if actual is not None: trans[actual][d] = nuevo
        actual = nuevo; vistos.add(nuevo)
print("alcanzados con la cruceta:", sorted(vistos))
print("transiciones (desde: {dir: hacia}):", {k: v for k, v in trans.items()})
faltan = [k for k in ctrl if k not in vistos]
print("NO alcanzados:", faltan or "ninguno")
