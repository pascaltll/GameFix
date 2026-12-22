"""Dibujo del mando de Xbox con la acción de cada botón (SVG). Un solo dibujo para la ficha de GameFix y para la imagen
que el mod muestra dentro del juego. Base: mando_xbox_one.svg (CC0, ver MANDO-LICENCIA.txt) recoloreado a una paleta sobria
(grises y un acento ámbar); las llamadas y las paletas traseras se dibujan encima. Solo biblioteca estándar."""
import json
import os
import re
from html import escape

W, H = 1920, 1080
CX, CY, K = 960, 655, 0.673                 # el centro del mando (1027.5, 1081 del SVG base) cae en (CX, CY); K = escala
# Estilo de la ficha: el del esquema de mando que trae el pack de Max Payne 2 (ControlScheme.png): fondo gris con grano,
# mando de contorno blanco sin relleno, letras A/B/X/Y de color y etiquetas en mayúsculas.
GRANO = ('<defs><filter id="grano" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="7"/>'
         '<feColorMatrix type="matrix" values="0 0 0 0 .62  0 0 0 0 .62  0 0 0 0 .62  0 0 0 .22 0"/></filter></defs>'
         '<rect width="1920" height="1080" fill="#3b3e42"/><rect width="1920" height="1080" filter="url(#grano)"/>')
ESQUEMA = {
    "INK": "#ffffff", "MUTED": "#d3d6da", "LINE": "#f4f4f4", "ACC": "#ffffff", "UP": True, "FONDO": GRANO,
    "ESTILO": (".fil0,.fil1,.fil2,.fil3{fill:none}.fil4{fill:#6cc070}.fil5{fill:#e2574c}.fil6{fill:#f1c34b}.fil7{fill:#5b9bd5}"
               ".str0,.str1,.str2{stroke:#f4f4f4;stroke-width:3.4}")}
INK, MUTED, LINE, ACC, UP, FONDO, ESTILO = (ESQUEMA[k] for k in ("INK", "MUTED", "LINE", "ACC", "UP", "FONDO", "ESTILO"))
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
        if UP: t = t.upper()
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

def pie(d, lang):
    t = d.get("pie", {}).get(lang)
    if t and UP: t = t.upper()
    return f'<text x="960" y="1030" text-anchor="middle" font-size="24" letter-spacing="1" fill="{MUTED}">{escape(t)}</text>' if t else ""

SOLO = (40, 172, 1860, 818)  # recuadro (x, y, ancho, alto) que contiene mando y etiquetas, para la pantalla del mod

def con_preset(d, preset):
    """Datos del juego con los textos de una configuración (los botones que cambia sustituyen a los base)."""
    if not preset:
        return d
    p = next((x for x in d.get("presets", []) if x["id"] == preset), None)
    if p is None:
        raise KeyError(f"configuración desconocida: {preset}")
    o = dict(d); o["botones"] = {**d["botones"], **p.get("botones", {})}
    return o

CLARO = {  # para el panel claro del menú del juego: tinta oscura, mando oscuro relleno
    "UP": False, "FONDO": "", "INK": "#0d0f12", "MUTED": "#2e3540", "LINE": "#232932", "ACC": "#14171c",
    "ESTILO": (".fil1{fill:#262a31}.fil2{fill:#3a3f48}.fil3{fill:#101216}.fil4,.fil5,.fil6,.fil7{fill:#e6eaf0}"
               ".str0{stroke:#9aa3b0}.str1{stroke:#6c7482}.str2{stroke:#0a0b0d}")}

def svg(d, lang="es", fondo="transparente", solo=False, tema=None):
    """tema="claro": colores para el panel claro del menú del juego (el módulo se restaura al terminar)."""
    if tema:
        g = globals(); guardado = {k: g[k] for k in CLARO}
        g.update(CLARO)
        try: return svg(d, lang, fondo, solo)
        finally: g.update(guardado)
    return _svg(d, lang, fondo, solo)

def _svg(d, lang, fondo, solo):
    bg = FONDO if fondo == "oscuro" else ""
    if solo:
        x, y, w, h = SOLO
        return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" width="{w}" height="{h}" font-family="DejaVu Sans, Noto Sans, Arial, sans-serif">
<style>{ESTILO}</style>
{base()}
{llamadas(d["botones"], lang)}
</svg>'''
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="DejaVu Sans, Noto Sans, Arial, sans-serif">
<style>{ESTILO}</style>
{bg}
<text x="960" y="92" text-anchor="middle" font-size="52" font-weight="700" fill="{INK}">{escape(d["titulo"][lang])}</text>
<text x="960" y="136" text-anchor="middle" font-size="24" fill="{MUTED}">{escape(d["subtitulo"][lang])}</text>
<line x1="760" y1="160" x2="1160" y2="160" stroke="{ACC}" stroke-width="2"/>
{pie(d, lang)}
{base()}
{llamadas(d["botones"], lang)}
</svg>'''

def cargar(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)
