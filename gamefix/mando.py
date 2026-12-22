"""Dibujo del mando de Xbox con la acción de cada botón (SVG). Un solo dibujo para la ficha de GameFix y para la imagen
que el mod muestra dentro del juego. Base: mando_xbox_one.svg (CC0, ver MANDO-LICENCIA.txt) recoloreado a una paleta sobria
(grises y un acento ámbar); las llamadas y las paletas traseras se dibujan encima. Solo biblioteca estándar."""
import json
import os
import re
from html import escape

W, H = 1920, 1080
CX, CY, K = 960, 655, 0.673                 # el centro del mando (1027.5, 1081 del SVG base) cae en (CX, CY); K = escala
INK, MUTED, LINE, ACC = "#e8ebf0", "#8f98a6", "#5b6572", "#d9a441"
SX, SY = 1027.5, 1081.0

def Q(sx, sy):
    return CX + K * (sx - SX), CY + K * (sy - SY)

# clave, ancla (coordenadas del SVG base), lado (L/R/T), y de la etiqueta (px absolutos), ruta intermedia (px absolutos)
LLAMADAS = [
    ("LT", (602, 580), "L", 235, None), ("LB", (700, 587), "L", 305, None),
    ("LS", (547, 837), "L", 440, None), ("DPAD", (724, 1114), "L", 600, None), ("BACKL", (565, 1450), "L", 880, None),
    ("RT", (1465, 572), "R", 235, None), ("RB", (1360, 585), "R", 305, None),
    ("X", (1304, 788), "R", 375, "x"), ("Y", (1458, 738), "R", 445, None), ("B", (1562, 837), "R", 515, None),
    ("A", (1458, 940), "R", 585, None), ("RS", (1316, 1125), "R", 670, None), ("BACKR", (1500, 1450), "R", 880, None),
    ("VIEW", (923, 798), "T", 205, None), ("MENU", (1137, 798), "T", 205, None),
]
NOMBRE = {"es": {"DPAD": "CRUCETA", "LS": "L", "RS": "R", "VIEW": "VIEW", "MENU": "MENÚ", "BACKL": "TRASERO IZQ.", "BACKR": "TRASERO DER."},
          "en": {"DPAD": "D-PAD", "LS": "L", "RS": "R", "VIEW": "VIEW", "MENU": "MENU", "BACKL": "BACK LEFT", "BACKR": "BACK RIGHT"}}

ESTILO = (".fil1{fill:#181c22}.fil2{fill:#2a3039}.fil3{fill:#0f1216}.fil4,.fil5,.fil6,.fil7{fill:#c9d0da}"
          ".str0{stroke:#aab3c0}.str1{stroke:#56606d}.str2{stroke:#0b0d10}")

def base():
    t = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mando_xbox_one.svg"), encoding="utf-8").read()
    inner = t[t.index('<g id="Layer_x0020_1">'):t.rindex("</svg>")]
    inner = re.sub(r'<rect class="fil0"[^>]*/>', "", inner)
    return f'<g transform="translate({CX - K * SX:.2f},{CY - K * SY:.2f}) scale({K})">{inner}</g>'

def llamadas(b, lang):
    o = []
    for clave, (ax, ay), lado, ly, via in LLAMADAS:
        if clave not in b:
            continue
        t = b[clave][lang]; apx, apy = Q(ax, ay)
        if lado == "T":
            pts = [(apx, apy), (apx, ly + 42)]
            anc = "end" if clave == "VIEW" else "start"; tx = apx + (-12 if clave == "VIEW" else 12)
            ty1, ty2 = ly, ly + 31
        else:
            colx = CX + (-500 if lado == "L" else 500)
            pts = [(apx, apy)]
            if via == "x": pts.append((apx, ly - 6))
            pts.append((colx, ly - 6))
            anc = "end" if lado == "L" else "start"; tx = colx + (-16 if lado == "L" else 16)
            ty1, ty2 = ly - 14, ly + 18
        o.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2"/>' % (" ".join(f"{x:.1f},{y:.1f}" for x, y in pts), LINE))
        o.append(f'<circle cx="{apx:.1f}" cy="{apy:.1f}" r="5.5" fill="{ACC}"/>')
        if clave.startswith("BACK"):
            o.append(f'<circle cx="{apx:.1f}" cy="{apy:.1f}" r="16" fill="none" stroke="{ACC}" stroke-width="2.5" stroke-dasharray="4 4"/>')
        o.append(f'<text x="{tx:.1f}" y="{ty1:.1f}" text-anchor="{anc}" font-size="19" font-weight="700" letter-spacing="2" fill="{ACC}">{escape(NOMBRE[lang].get(clave, clave))}</text>')
        o.append(f'<text x="{tx:.1f}" y="{ty2:.1f}" text-anchor="{anc}" font-size="30" fill="{INK}">{escape(t)}</text>')
    return "\n".join(o)

def svg(d, lang="es", fondo="transparente"):
    bg = '<rect width="1920" height="1080" fill="#0e1116" fill-opacity="0.97"/>' if fondo == "oscuro" else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="DejaVu Sans, Noto Sans, Arial, sans-serif">
<style>{ESTILO}</style>
{bg}
<text x="960" y="92" text-anchor="middle" font-size="52" font-weight="700" fill="{INK}">{escape(d["titulo"][lang])}</text>
<text x="960" y="136" text-anchor="middle" font-size="24" fill="{MUTED}">{escape(d["subtitulo"][lang])}</text>
<line x1="760" y1="160" x2="1160" y2="160" stroke="{ACC}" stroke-width="2"/>
{base()}
{llamadas(d["botones"], lang)}
</svg>'''

def cargar(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)
