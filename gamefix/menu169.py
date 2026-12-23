"""Menú de Max Payne 2 a pantalla completa 16:9 y páginas de mando.

Piezas:
  1. MP2_Menu169.ras: fondos de 2048x1024 que cubren 856x480 unidades del juego (x de -108 a 748), fabricados en el equipo con
     los DDS del propio juego. Solo biblioteca estándar.
  2. menu.txt (MP2_Data.ras): los seis #define de fondos pasan a «...169.tga» (mismo largo, nada se mueve).
  3. X_BasicModesMFC.dll: los fondos cuyo nombre acaba en «9.xxx» se dibujan a 856x480 desde x=-108; el resto, como siempre.
  4. MP2_Mando.ras: los fondos de las páginas «Mando» y «How to Play», con el dibujo propio del mando sobre el fondo genérico.
"""
import hashlib
import math
import os
import struct
import zlib

from . import ras
from .generadores import DATOS, GeneradorError, decodificar_dxt1, tga_desde_bgr

W, H = 2048, 1024              # tamano de los fondos nuevos
X0, ANCHO_U, ALTO_U = -108.0, 856.0, 480.0   # zona que cubren, en unidades del juego (640x480 centradas)
SW, SH = 1024, 512             # DDS originales: 640x480 unidades
ARTE_Y0, ARTE_Y1 = 43, 468     # filas con dibujo (el resto son las franjas negras que trae el propio DDS)
BARRA = "\\data\\menu\\bitmaps\\"

# nombre original -> (archivo que lo lleva, nombre nuevo del mismo largo)
FONDOS = {
    "Mainmenu": ("MP2_Data.ras", "Menu_bg_Mainm169.tga"),
    "Generic": ("MP2_Data.ras", "Menu_bg_Gene169.tga"),
    "Crosshairs": ("MP2_Data.ras", "Menu_bg_Crossha169.tga"),
    "LoadSave": ("MP2_Data.ras", "Menu_bg_LoadS169.tga"),
    "Quit": ("MP2_Data.ras", "Menu_bg_Q169.tga"),
    "Help": ("MP2_English.ras", "Menu_bg_H169.tga"),
}
# páginas de mando (MP2_Mando.ras): nombre del fondo -> dibujo propio (datos/)
PAGINAS_MANDO = {"Menu_bg_Ma169.tga": "mp2-capa.z", "Menu_bg_Ay169.tga": "mp2-ayuda-capa.z"}
SHA = {
    "Mainmenu": "a0f3786ab08635a7abc93525439ba2ab476d69c27bfc34e7fca7c11515047264", "Generic": "bf40045cda28891ea176d1245abc7678e7fc604aeebfc1d52c91716423eadbc3",
    "Crosshairs": "328c6e7caa791e846ad6281fb81517a48017a4d9ac187d2d204299b7b26a8d2f", "LoadSave": "c2840a680d901cc50b0f1540d96fe921c2f8b30fd111f14626d1de8e1f820e57", "Quit": "576f77cd9c6e9fd04aaed25f8e6dd283193c08457dd633d14da210c78cd78a04", "Help": "6fbf9813cf150846d165c0d91905360c43e5903b92fabc8e54c185472c1767a1",
}


# ---------- imagen: lista de filas de bytes, `c` canales por pixel ----------

def _catmull(t):
    t = abs(t)
    return 1.5 * t ** 3 - 2.5 * t ** 2 + 1 if t < 1 else (-0.5 * t ** 3 + 2.5 * t ** 2 - 4 * t + 2 if t < 2 else 0.0)


def _pesos(n_out, n_in, pos):
    """Para cada pixel de salida, los 4 de entrada (repitiendo el borde) y su peso. pos(i) = coordenada de entrada."""
    for i in range(n_out):
        p = pos(i)
        b = math.floor(p)
        yield [(min(max(b + k, 0), n_in - 1), _catmull(p - b - k)) for k in (-1, 0, 1, 2)]


def _mezcla(lineas, pw):
    (a, wa), (b, wb), (c, wc), (d, wd) = pw
    return bytes([0 if v < 0 else 255 if v > 255 else int(v) for v in
                  [p * wa + q * wb + r * wc + s * wd + .5 for p, q, r, s in zip(lineas[a], lineas[b], lineas[c], lineas[d])]])


def redimensionar(filas, c, w, h, px, py):
    """Bicubico (Catmull-Rom). px/py: de pixel de salida a coordenada de entrada."""
    w0 = len(filas[0]) // c
    alto0 = len(filas)
    plano = b"".join(filas)
    cols = [b"".join(plano[x * c + k::w0 * c] for k in range(c)) for x in range(w0)]
    nuevas = [_mezcla(cols, pw) for pw in _pesos(w, w0, px)]
    out = bytearray(w * alto0 * c)
    for x, col in enumerate(nuevas):
        for k in range(c):
            out[x * c + k::w * c] = col[k * alto0:(k + 1) * alto0]
    f = [bytes(out[y * w * c:(y + 1) * w * c]) for y in range(alto0)]
    return [_mezcla(f, pw) for pw in _pesos(h, alto0, py)]


def _u(x):
    """Pixel de salida -> unidades del juego (eje x)."""
    return X0 + (x + .5) * ANCHO_U / W


def llenar(arte, recorte):
    """El dibujo (sin sus franjas) a todo el ancho sin estirar; sobra alto y se recorta (recorte: 0 = todo de abajo, 1 = de arriba)."""
    ancho = len(arte[0]) // 3
    esc = ANCHO_U / (ancho / (SW / 640))                       # unidades nuevas por unidad vieja
    alto_u = len(arte) * (480 / SH) * esc
    sobra = (alto_u - ALTO_U) * recorte
    return redimensionar(arte, 3, W, H, lambda x: (x + .5) * ancho / W - .5,
                         lambda y: ((y + .5) * ALTO_U / H + sobra) / esc / (480 / SH) - .5)


def ampliar_izquierda(arte, n, y_libre, x_src=130):
    """Continua el dibujo n pixeles por la izquierda con textura del propio dibujo (columnas desde x_src), fundida en el borde y
    cada vez mas oscura hacia fuera. En las filas del titulo (< y_libre) sale de las filas de debajo, para no repetir letras."""
    out = []
    for y, f in enumerate(arte):
        alt = arte[2 * y_libre - y] if y < y_libre else f
        tira = bytearray(n * 3)
        for s in range(n):                                    # s = distancia al borde original
            t = min(s / 24, 1)
            luz = 1 - .6 * s / n
            for k in range(3):
                tira[(n - 1 - s) * 3 + k] = int((f[s * 3 + k] * (1 - t) + alt[(x_src + n - s) * 3 + k] * t) * luz + .5)
        out.append(bytes(tira) + f)
    return out


def poner_capa(fondo, capa_bgra_pre):
    """Capa de 1024x512 (color premultiplicado) en el sitio exacto que tenia en 640x480: asi sigue alineada con el texto."""
    capa = redimensionar(capa_bgra_pre, 4, W, H, lambda x: _u(x) * SW / 640 - .5, lambda y: (y + .5) * SH / H - .5)
    out = []
    for y in range(H):
        a = capa[y]
        if not any(a[3::4]):
            out.append(fondo[y])
            continue
        f = bytearray(fondo[y])
        for x in range(W):
            al = a[x * 4 + 3]
            if al and 0 <= _u(x) <= 640:
                for k in range(3):
                    f[x * 3 + k] = min(255, a[x * 4 + k] + f[x * 3 + k] * (255 - al) // 255)
        out.append(bytes(f))
    return out


def capa_miras(cruces, generico):
    """Las nueve miras de ejemplo (pintadas en el fondo original) como capa: lo que cambia respecto al fondo generico."""
    out = []
    for y in range(SH):
        f = bytearray(SW * 4)
        if 140 <= y < 400:
            c, g = cruces[y], generico[y]
            for x in range(455, 510):
                d = max(abs(c[x * 3 + k] - g[x * 3 + k]) for k in range(3))
                al = min(255, max(0, (d - 22) * 8))
                if al:
                    for k in range(3):
                        f[x * 4 + k] = c[x * 3 + k] * al // 255
                    f[x * 4 + 3] = al
        out.append(bytes(f))
    return out


def capa_propia(archivo):
    """Dibujo del mando de GameFix (datos/), premultiplicado."""
    with open(os.path.join(DATOS, archivo), "rb") as f:
        d = bytearray(zlib.decompress(f.read()))
    al = d[3::4]
    for k in range(3):
        d[k::4] = bytes(v * a // 255 for v, a in zip(d[k::4], al))
    return [bytes(d[y * SW * 4:(y + 1) * SW * 4]) for y in range(SH)]


def ayuda(filas):
    """«How to Play»: el esquema entero (tiene rotulos hasta los bordes) centrado; a los lados, el mismo dibujo ampliado y oscurecido."""
    arte = filas
    # muy reducido y vuelto a ampliar = desenfoque barato
    mini = redimensionar([bytes(sum(arte[y + j][(x + i) * 3 + k] for j in range(0, 32, 4) for i in range(0, 32, 4)) // 64
                                for x in range(0, SW, 32) for k in range(3)) for y in range(0, SH, 32)],
                         3, W, H, lambda x: (x + .5) * 32 / W - .5, lambda y: (y + .5) * 16 / H - .5)
    centro = redimensionar(filas, 3, W, H, lambda x: _u(x) * SW / 640 - .5, lambda y: (y + .5) * SH / H - .5)
    out = []
    for y in range(H):
        a, b = centro[y], mini[y]
        f = bytearray(W * 3)
        for x in range(W):
            u = _u(x)
            t = min(max(min(u, 640 - u) / 14, 0), 1)          # borde difuminado de 14 unidades
            for k in range(3):
                f[x * 3 + k] = int(a[x * 3 + k] * t + b[x * 3 + k] * .3 * (1 - t))
        out.append(bytes(f))
    return out


def tga(filas):
    return tga_desde_bgr(W, H, b"".join(filas))


def leer_dds(game_dir, nombre, indices):
    archivo = FONDOS[nombre][0]
    if archivo not in indices:
        p = os.path.join(game_dir, archivo)
        if not os.path.isfile(p):
            raise GeneradorError("falta %s en el juego" % archivo)
        try:
            indices[archivo] = {e["ruta"].lower(): e for e in ras.leer_indice(p)}
        except (ValueError, IndexError, struct.error) as e:
            raise GeneradorError("%s no se puede leer: %s" % (archivo, e))
    e = indices[archivo].get((BARRA + "Menu_bg_%s.dds" % nombre).lower())
    if not e:
        raise GeneradorError("no esta el fondo %s" % nombre)
    with open(os.path.join(game_dir, archivo), "rb") as f:
        f.seek(e["offset"])
        dds = f.read(e["tam"])
    if hashlib.sha256(dds).hexdigest() != SHA[nombre]:
        raise GeneradorError("el fondo %s no es el esperado (otra version del juego): no se genera" % nombre)
    ancho, alto, bgr = decodificar_dxt1(dds)
    return [bgr[y * ancho * 3:(y + 1) * ancho * 3] for y in range(alto)]


def fondos(game_dir):
    ind = {}
    orig = {n: leer_dds(game_dir, n, ind) for n in FONDOS}
    arte = {n: f[ARTE_Y0:ARTE_Y1 + 1] for n, f in orig.items()}
    # Portada: escala 1,2 (alto completo, sin recortar nada) pegada a la derecha; el titulo queda sobre el texto, que no se mueve
    n = round((ANCHO_U / 1.2 - 640) * SW / 640)
    yield FONDOS["Mainmenu"][1], tga(llenar(ampliar_izquierda(arte["Mainmenu"], n, 118), 0))
    gen = llenar(arte["Generic"], .5)
    yield FONDOS["Generic"][1], tga(gen)
    yield FONDOS["Crosshairs"][1], tga(poner_capa(gen, capa_miras(orig["Crosshairs"], orig["Generic"])))
    yield FONDOS["LoadSave"][1], tga(llenar(arte["LoadSave"], .8))
    yield FONDOS["Quit"][1], tga(llenar(arte["Quit"], .8))
    yield FONDOS["Help"][1], tga(ayuda(orig["Help"]))


def mp2_menu169_ras(game_dir, out_dir, nombre="MP2_Menu169.ras"):
    return ras.escribir(os.path.join(out_dir, nombre), [(BARRA + n, d) for n, d in fondos(game_dir)])


def mp2_mando_ras(game_dir, out_dir, nombre="MP2_Mando.ras"):
    """Fondos anchos de las páginas «Mando» y «How to Play»: fondo genérico del juego + dibujo propio."""
    gen = llenar(leer_dds(game_dir, "Generic", {})[ARTE_Y0:ARTE_Y1 + 1], .5)
    return ras.escribir(os.path.join(out_dir, nombre), [(BARRA + n, tga(poner_capa(gen, capa_propia(c)))) for n, c in PAGINAS_MANDO.items()])


# ---------- parches ----------

def mp2_menu169_guion(original, fondo=""):
    """Los seis #define BG_BITMAP_*: cambia los nombres por otros del mismo largo."""
    nuevo = original
    for n, (_, nn) in FONDOS.items():
        viejo = b"\\Menu_bg_%s.dds\"" % n.encode()
        if nuevo.count(viejo) != 1:
            raise GeneradorError("la region del menu no es la esperada")
        nuevo = nuevo.replace(viejo, b"\\" + nn.encode() + b'"')
    assert len(nuevo) == len(original)
    return nuevo


def f32(v):
    return struct.pack("<f", v)


# Funcion de 0x10001180 (carga perezosa del fondo de la pagina), reescrita en sus mismos 112 bytes (97 + 15 de relleno int3).
# La llamada importada queda en el mismo desplazamiento (0x11B9) para que su entrada de .reloc siga valiendo.
CODIGO_DLL = b"".join([
    b"\x56\x8b\xf1",                              # push esi; mov esi,ecx
    b"\x80\xbe\xb1\x01\x00\x00\x00", b"\x75\x62",  # ya cargado -> salir
    b"\x8d\x86\xcb\x01\x00\x00",                  # eax = nombre (std::string: datos o puntero)
    b"\x8b\x50\x10",                              # edx = largo
    b"\x83\x78\x14\x10\x72\x02\x8b\x00",          # si no es corta, eax = [eax]
    b"\x57",                                      # push edi
    b"\x80\x7c\x10\xfb\x39",                      # cmp byte [eax+edx-5],'9'   («...169.tga»)
    b"\x9c",                                      # pushfd
    b"\x6a\x00\x68\x00\x00\x00\x20\x68\x00\x00\x00\x04\x6a\x00",
    b"\x90",
    b"\x8d\x7e\x05\x50\x8b\xcf",                  # edi = sprite; push nombre; ecx = sprite
    b"\xff\x15\x08\xf1\x02\x10",                  # X_AdvSprite::construct
    b"\x8d\x86\x61\x01\x00\x00",                  # eax = &ancho
    b"\xc7\x00" + f32(640), b"\xc7\x40\x04" + f32(480),
    b"\x9d", b"\x75\x0d",                         # popfd; jne normal
    b"\xc7\x00" + f32(ANCHO_U), b"\xc7\x40\x44" + f32(X0),   # ancho y posicion x en pantalla
    b"\x8b\x4e\x01\x8b\x07\x51\x8b\xcf\xff\x50\x08",         # normal: anadir el sprite a la escena
    b"\x5f\x5e\xc3",
])
assert len(CODIGO_DLL) == 112 and CODIGO_DLL.index(b"\xff\x15") == 0x39
