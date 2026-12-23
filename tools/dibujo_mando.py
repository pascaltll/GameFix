#!/usr/bin/env python3
"""Dibuja la capa transparente «mando con etiquetas» de un juego y la guarda en gamefix/datos/<nombre>-capa.z
(BGRA, de arriba abajo, comprimida con zlib). Solo se usa al desarrollar (necesita Pillow y Noto Sans Condensed).
La capa es dibujo propio; el fondo del juego NO se guarda aquí: GameFix lo lee de la instalación del usuario.
Uso: python3 tools/dibujo_mando.py <juego>   (juegos: mp2, mp2-ayuda)"""
import os
import sys
import zlib
from PIL import Image, ImageDraw, ImageFont

DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gamefix", "datos")
FUENTE = "/usr/share/fonts/google-noto/NotoSans-Condensed%s.ttf"

MP2 = dict(izq=[("LT", ["Tiempo bala"]), ("LB", ["Siguiente", "arma"]), ("LS", ["Mover", "clic: agacharse"]), ("DP", ["Armas", "abajo: cargar"])],
           der=[("RT", ["Disparar"]), ("RB", ["Lanzarse", "(+ dirección)"]), ("RS", ["Mirar", "clic: golpe"])],
           botones=[("Y", "Usar · zoom"), ("X", "Recargar"), ("B", "Calmantes"), ("A", "Saltar")],
           leyenda=["Cruceta: arriba pistolas · der. escopetas · izq. subfusiles", "Cruceta abajo: carga rápida · Al morir, A carga",
                    "View: guardado rápido · Menú: menú del juego"])

JUEGOS = {
    # canvas = área visible con la proporción con la que el juego estira el fondo; out = tamaño del archivo del fondo
    # Max Payne 2 muestra su textura de 1024x512 en 640x480 unidades: el lienzo es 4:3 para que el mando no salga estirado.
    "mp2": dict(canvas=(1280, 960), out=(1024, 512), panel=(716, 150, 1264, 700), k=0.82, fs=19, hueco=168, **MP2),
    "mp2-ayuda": dict(canvas=(1280, 960), out=(1024, 512), panel=(80, 80, 1200, 890), k=1.75, fs=31, hueco=172, ky=1.8, cy=335, **dict(
        MP2, leyenda=["Cruceta: arriba pistolas · derecha escopetas · izquierda subfusiles", "Cruceta abajo: carga rápida · Al morir, A carga la partida",
                      "View: guardado rápido · Menú: menú del juego · B: volver"])),
}


def dibujar(nombre):
    c = JUEGOS[nombre]
    W, H = c["canvas"]
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    def f(n, b=False):
        return ImageFont.truetype(FUENTE % ("Bold" if b else "Medium"), n)
    fs = c["fs"]
    fl, fb = f(fs), f(fs, True)
    LINE = (214, 214, 208, 255)
    DIM = (150, 150, 146, 255)
    TXT = (232, 230, 222, 255)
    x0, y0, x1, y1 = c["panel"]
    d.rounded_rectangle((x0, y0, x1, y1), 18, fill=(6, 8, 10, 150), outline=(120, 120, 116, 160), width=2)
    cx = (x0 + x1) // 2
    d.text((cx, y0 + 12), "MANDO", font=f(fs + 5, True), fill=TXT, anchor="ma")
    cy = y0 + c.get("cy", 250)
    ky = c.get("ky", 1)  # separación vertical de los rótulos
    k = c["k"]
    P = lambda x, y: (cx + x * k, cy + y * k)
    R = lambda a, b, cc, dd: (cx + a * k, cy + b * k, cx + cc * k, cy + dd * k)
    Wd = max(2, round(3 * k))
    BODY = (24, 25, 27, 255)
    d.rounded_rectangle(R(-150, -62, 150, 62), int(48 * k), fill=BODY, outline=LINE, width=Wd)
    for gx in (-112, 112):
        d.ellipse(R(gx - 52, 10, gx + 52, 112), fill=BODY, outline=LINE, width=Wd)
    d.rounded_rectangle(R(-146, -58, 146, 58), int(44 * k), fill=BODY)
    for gx in (-112, 112):
        d.ellipse(R(gx - 49, 13, gx + 49, 109), fill=BODY)
    d.rounded_rectangle(R(-146, -58, 146, 40), int(44 * k), fill=BODY)
    for sx in (-1, 1):
        a = sx * 100
        d.rounded_rectangle(R(a - 34, -108, a + 34, -72), int(12 * k), fill=(34, 35, 38, 255), outline=LINE, width=Wd)
        d.rounded_rectangle(R(a - 48, -66, a + 48, -52), int(7 * k), fill=(34, 35, 38, 255), outline=LINE, width=Wd)

    def stick(x, y, r=27):
        d.ellipse(R(x - r, y - r, x + r, y + r), fill=(12, 12, 13, 255), outline=LINE, width=Wd)
        d.ellipse(R(x - r + 9, y - r + 9, x + r - 9, y + r - 9), outline=DIM, width=2)
    stick(-92, -14)
    stick(34, 44)
    dx, dy = -34, 44
    for a in ((dx - 8, dy - 27, dx + 8, dy + 27), (dx - 27, dy - 8, dx + 27, dy + 8)):
        d.rounded_rectangle(R(*a), 3, fill=(12, 12, 13, 255), outline=LINE, width=2)
    d.rectangle(R(dx - 6, dy - 25, dx + 6, dy + 25), fill=(12, 12, 13, 255))
    d.rectangle(R(dx - 25, dy - 6, dx + 25, dy + 6), fill=(12, 12, 13, 255))
    COL = {"Y": (190, 170, 70), "X": (80, 120, 180), "B": (180, 80, 70), "A": (90, 150, 90)}
    bx, by = 92, -14
    for l, (ox, oy) in (("Y", (0, -25)), ("X", (-25, 0)), ("B", (25, 0)), ("A", (0, 25))):
        d.ellipse(R(bx + ox - 14, by + oy - 14, bx + ox + 14, by + oy + 14), fill=(18, 18, 20, 255), outline=COL[l] + (255,), width=Wd)
        d.text(P(bx + ox, by + oy), l, font=f(max(11, int(16 * k + 3)), True), fill=COL[l] + (255,), anchor="mm")
    for x in (-16, 16):
        d.ellipse(R(x - 7, -21, x + 7, -7), fill=(18, 18, 20, 255), outline=LINE, width=2)
    lh = fs + 4
    L = cx - c.get("hueco", 150) * k - 8
    Rr = cx + c.get("hueco", 150) * k + 8
    ANCLA = {"LT": P(-100, -90), "LB": P(-146, -59), "LS": P(-100, -14), "DP": P(dx - 24, dy + 4),
             "RT": P(100, -90), "RB": P(146, -59), "RS": P(60, 44)}
    Y = {"LT": -150, "LB": -92, "LS": -26, "DP": 52, "RT": -150, "RB": -92, "RS": 62}

    def etiqueta(clave, lineas, lado):
        yy = cy + Y[clave] * ky
        for i, t in enumerate(lineas):
            d.text((L if lado == "l" else Rr, yy + i * lh), t, font=fb if i == 0 else fl, fill=TXT, anchor="ra" if lado == "l" else "la")
        ex = L + 4 if lado == "l" else Rr - 4
        d.line([(ex, yy + lh // 2 + 2), ANCLA[clave]], fill=DIM, width=2)
    for cl, ls in c["izq"]:
        etiqueta(cl, ls, "l")
    for cl, ls in c["der"]:
        etiqueta(cl, ls, "r")
    # lista de botones de cara, a la derecha, entre RB y RS
    by0 = cy - 44 * ky
    for i, (l, t) in enumerate(c["botones"]):
        yy = by0 + i * (lh - 1)
        d.text((Rr, yy), l, font=fb, fill=COL[l] + (255,))
        d.text((Rr + fs + 1, yy), t, font=fl, fill=TXT)
    # leyenda inferior
    ly = cy + 175 * ky
    d.line((x0 + 22, ly, x1 - 22, ly), fill=(120, 120, 116, 150), width=1)
    for i, t in enumerate(c["leyenda"]):
        d.text((x0 + 22, ly + 14 + i * (lh + 4)), t, font=fl, fill=(206, 204, 196, 255))
    ow, oh = c["out"]
    small = ov.convert("RGBa").resize((ow, oh), Image.LANCZOS).convert("RGBA")
    raw = bytearray()
    for r, g, b, a in small.getdata():
        raw += bytes((b, g, r, a))
    os.makedirs(DATOS, exist_ok=True)
    ruta = os.path.join(DATOS, "%s-capa.z" % nombre)
    open(ruta, "wb").write(zlib.compress(bytes(raw), 9))
    # vista previa para revisar (sobre gris), fuera del repositorio
    vista = Image.new("RGBA", (W, H), (60, 60, 62, 255))
    vista.alpha_composite(ov)
    vista.convert("RGB").save(os.environ.get("VISTA", "/tmp/vista-%s.png" % nombre))
    print("escrito", ruta, len(raw), "->", os.path.getsize(ruta))


if __name__ == "__main__":
    dibujar(sys.argv[1] if len(sys.argv) > 1 else "mp2")
