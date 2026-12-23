"""Archivos que GameFix fabrica en el equipo del usuario al aplicar una receta (clave `generate`), porque llevan arte del juego
y no se pueden publicar. Cada generador escribe un archivo en `out_dir` y devuelve su nombre. Sin dependencias fuera de la biblioteca estándar."""
import hashlib
import os
import re
import shutil
import struct
import zlib

DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")

# Fondo «Menu_bg_Generic.tga» (640x480, 24 bits, 921644 bytes) dentro de x_english.ras de Max Payne 1 (Steam): sin comprimir.
MP1_FONDO = {"archivo": "x_english.ras", "offset": 223990920, "largo": 921644,
             "sha256": "ab9636e85a6ce834f66844d91a84e1ebbaf4cd6f9a17ce90909df7af0384b9b1"}
ANCHO, ALTO = 640, 480


class GeneradorError(Exception):
    pass


def mezclar_capa(tga: bytes, capa_bgra: bytes, ancho: int = ANCHO, alto: int = ALTO) -> bytes:
    """Puro (probado): pone la capa BGRA (de arriba abajo, 640x480) sobre un TGA de 24 bits sin comprimir (de abajo arriba,
    origen abajo-izquierda). Mezcla normal con el alfa de la capa; no toca la cabecera ni el pie del TGA."""
    if len(capa_bgra) != ancho * alto * 4:
        raise GeneradorError("la capa no mide %dx%d" % (ancho, alto))
    if len(tga) < 18 + ancho * alto * 3 or tga[2] != 2 or tga[16] != 24 or tga[17] & 0x20 or tga[12:16] != struct.pack("<HH", ancho, alto):
        raise GeneradorError("el fondo no es un TGA de %dx%d, 24 bits, sin comprimir" % (ancho, alto))
    out = bytearray(tga)
    for y in range(alto):
        fila = 18 + (alto - 1 - y) * ancho * 3  # la fila 0 de la capa es la de arriba: en el TGA es la última
        c = y * ancho * 4
        for x in range(ancho):
            q = c + x * 4
            a = capa_bgra[q + 3]
            if a:
                p = fila + x * 3
                if a == 255:
                    out[p:p + 3] = capa_bgra[q:q + 3]
                else:
                    ia = 255 - a
                    out[p] = (out[p] * ia + capa_bgra[q] * a + 127) // 255
                    out[p + 1] = (out[p + 1] * ia + capa_bgra[q + 1] * a + 127) // 255
                    out[p + 2] = (out[p + 2] * ia + capa_bgra[q + 2] * a + 127) // 255
    return bytes(out)


def mp1_mando_ras(game_dir: str, out_dir: str, nombre: str = "MP1_Mando.ras") -> str:
    """MP1_Mando.ras: archivo .ras con `\\data\\menu\\bitmaps\\Menu_bg_Mando.tga` = fondo genérico del menú + dibujo del mando.
    La cabecera (207 bytes, con el índice de un único archivo de 921644 bytes sin comprimir) viene hecha con rasmaker de Remedy."""
    src = os.path.join(game_dir, MP1_FONDO["archivo"])
    if not os.path.isfile(src):
        raise GeneradorError("falta %s en el juego" % MP1_FONDO["archivo"])
    with open(src, "rb") as f:
        f.seek(MP1_FONDO["offset"])
        tga = f.read(MP1_FONDO["largo"])
    if len(tga) != MP1_FONDO["largo"] or hashlib.sha256(tga).hexdigest() != MP1_FONDO["sha256"]:
        raise GeneradorError("el fondo del menú no es el esperado (otra versión del juego): no se genera")
    with open(os.path.join(DATOS, "mp1-mando-capa.z"), "rb") as f:
        capa = zlib.decompress(f.read())
    with open(os.path.join(DATOS, "mp1-mando-cabecera.bin"), "rb") as f:
        cab = f.read()
    destino = os.path.join(out_dir, nombre)
    with open(destino, "wb") as f:
        f.write(cab + mezclar_capa(tga, capa))
    return destino


def decodificar_dxt1(dds: bytes) -> tuple:
    """Puro (probado): DDS DXT1 (sin mipmaps usados) -> (ancho, alto, bytes BGR de arriba abajo)."""
    if dds[:4] != b"DDS " or dds[84:88] != b"DXT1":
        raise GeneradorError("el fondo no es un DDS DXT1")
    alto, ancho = struct.unpack("<II", dds[12:20])
    datos = dds[128:]
    if len(datos) < ancho * alto // 2:
        raise GeneradorError("DDS incompleto")
    out = bytearray(ancho * alto * 3)
    pos = 0
    for by in range(alto // 4):
        for bx in range(ancho // 4):
            c0, c1, bits = struct.unpack_from("<HHI", datos, pos)
            pos += 8

            def rgb(c):
                return ((c >> 11 & 31) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31)
            a, b = rgb(c0), rgb(c1)
            if c0 > c1:
                tab = [a, b, tuple((2 * a[i] + b[i]) // 3 for i in range(3)), tuple((a[i] + 2 * b[i]) // 3 for i in range(3))]
            else:
                tab = [a, b, tuple((a[i] + b[i]) // 2 for i in range(3)), (0, 0, 0)]
            for py in range(4):
                for px in range(4):
                    r_, g_, b_ = tab[bits >> (2 * (py * 4 + px)) & 3]
                    o = ((by * 4 + py) * ancho + bx * 4 + px) * 3
                    out[o:o + 3] = bytes((b_, g_, r_))
    return ancho, alto, bytes(out)


def tga_desde_bgr(ancho: int, alto: int, bgr_arriba_abajo: bytes) -> bytes:
    """TGA de 24 bits sin comprimir con origen abajo-izquierda (como los del juego)."""
    cab = bytes([0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0]) + struct.pack("<HH", ancho, alto) + bytes([24, 0])
    filas = [bgr_arriba_abajo[y * ancho * 3:(y + 1) * ancho * 3] for y in range(alto)]
    return cab + b"".join(reversed(filas))


def mp2_mando_ras(game_dir: str, out_dir: str, nombre: str = "MP2_Mando.ras") -> str:
    from . import menu169  # aquí dentro: menu169 usa funciones de este módulo
    return menu169.mp2_mando_ras(game_dir, out_dir, nombre)


def mp2_menu169_ras(game_dir: str, out_dir: str, nombre: str = "MP2_Menu169.ras") -> str:
    from . import menu169
    return menu169.mp2_menu169_ras(game_dir, out_dir, nombre)


def copia_datos(game_dir: str, out_dir: str, como: str) -> str:
    """Copia un archivo propio de GameFix (carpeta `datos/`, p. ej. un plugin compilado por nosotros) a `out_dir`."""
    nombre = os.path.basename(como)
    origen = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos", nombre)
    if nombre != como or not os.path.isfile(origen):
        raise GeneradorError("no existe el archivo propio: %s" % como)
    destino = os.path.join(out_dir, nombre)
    shutil.copyfile(origen, destino)
    return destino


GENERADORES = {"mp1-mando-ras": mp1_mando_ras, "mp2-mando-ras": mp2_mando_ras, "mp2-menu169-ras": mp2_menu169_ras, "copia-datos": copia_datos}


def generar(nombre: str, game_dir: str, out_dir: str, como: str = "") -> str:
    fn = GENERADORES.get(nombre)
    if not fn:
        raise GeneradorError("generador desconocido: %s" % nombre)
    return fn(game_dir, out_dir, como) if como else fn(game_dir, out_dir)


# ---------- parches derivados (clave `derive` de `patch`): el texto nuevo se calcula con los bytes del juego del usuario ----------

# Páginas de Opciones › Controles de Max Payne 2 con el reparto de `mp2-mando-moderno`. Sin tildes: la letra del juego no está comprobada.
MP2_MOVIMIENTO = ("Moverse: stick izquierdo", "Mirar: stick derecho", "Saltar: A", "Agacharse: pulsar stick izquierdo", "Usar / zoom: Y",
                  "Calmantes: B", "Guardar partida: View", "Cargar partida: cruceta abajo", "Menu del juego: boton Menu")
MP2_COMBATE = ("Disparar: RT", "Tiempo bala: LT", "Lanzarse: RB y stick izquierdo", "Recargar: X", "Golpe o granada: pulsar stick derecho",
               "Siguiente arma: LB", "Pistolas: cruceta arriba", "Escopetas: cruceta derecha", "Subfusiles: cruceta izquierda")


def _pagina(nombre: str, ayuda: str, cuerpo: list, fondo: str = "") -> list:
    return (["[Menu]", "{", "[Properties]", 'Name = "%s";' % nombre, 'ToolTip = "%s";' % ayuda, 'Headline = "%s";' % nombre.upper()]
            + (['Background = "%s";' % fondo] if fondo else []) + cuerpo + ["[Back]", "Name = GCID_BACK;", "ToolTip = GCID_BACK_TIP;", "ID = 0;", "}"])


def _lista(filas) -> list:
    """Filas de solo lectura: el juego no tiene «texto suelto», así que cada una es un [Back] (como el Sí/No de sus confirmaciones)."""
    return [ln for f in filas for ln in ("[Back]", 'Name = "%s";' % f, 'ToolTip = "A o B: volver";', "ID = 0;")]


def _igual_largo(lineas: list, largo: int) -> bytes:
    """Guion del mismo largo que el original: el sobrante son renglones en blanco al final, que el analizador ignora."""
    nuevo = ("\r\n".join(lineas) + "\r\n").encode("ascii")
    if len(nuevo) > largo:
        raise GeneradorError("el menú nuevo no cabe (%d de %d bytes)" % (len(nuevo), largo))
    linea = b" " * 78 + b"\r\n"  # en renglones cortos, por si el analizador tuviera un límite por línea
    relleno = largo - len(nuevo)
    return nuevo + b" " * (relleno % 80) + linea * (relleno // 80)


def mp2_menu_mando(original: bytes, fondo: str = "") -> bytes:
    """Región de menu.txt de Max Payne 2 (desde «Begin Configure Controls» hasta justo antes del submenú «Restaurar»). Las páginas de
    teclas y la del ratón dejan sitio a «Mando», «Movimiento» y «Combate». Los deslizadores son los del RATÓN del juego porque el
    Widescreen Fix calcula con ellos el stick derecho (los de joystick no hacen nada); por eso sustituyen a la página del ratón."""
    if b"GCID_MOUSESETTINGS" not in original or b"RESTOREDEFAULTS" in original:
        raise GeneradorError("la región del menú no es la esperada")
    ajustes = []
    for tipo, nombre, ayuda, ident in (
            ("Slider", "Giro horizontal", "Cruceta izquierda o derecha: velocidad de la camara a los lados", "MENUID_SLIDER_MOUSE_X"),
            ("Slider", "Giro vertical", "Cruceta izquierda o derecha: velocidad de la camara arriba y abajo", "MENUID_SLIDER_MOUSE_Y"),
            ("Toggle", "Invertir eje Y", "Invierte arriba y abajo en el stick derecho", "MENUID_TOGGLE_INVERT_MOUSE")):
        ajustes += ["[%s]" % tipo, 'Name = "%s";' % nombre, 'ToolTip = "%s";' % ayuda, "ID = %s;" % ident] + (["Ticks = 25;"] if tipo == "Slider" else [])
    return _igual_largo(
        ["// GameFix: controles con mando", "[Menu]", "{", "[Properties]", "Name = GCID_CONTROLS;", 'ToolTip = "Botones y ajustes del mando";', "Headline = GCID_CONTROLSU;"]
        + _pagina("Mando", "Velocidad de la camara, invertir el eje vertical y dibujo del mando", ajustes, fondo)
        + _pagina("Movimiento", "Botones para moverse y acciones", _lista(MP2_MOVIMIENTO))
        + _pagina("Combate", "Botones de armas y tiempo bala", _lista(MP2_COMBATE)), len(original))


def mp2_ayuda_mando(original: bytes, fondo: str = "") -> bytes:
    """Página «How to Play» de menu.txt: mismo bloque con otro fondo (el dibujo del mando en vez del teclado)."""
    viejo = b"BG_BITMAP_HELPSCREEN"
    if not fondo or original.count(viejo) != 1 or b"GCID_HELPSCREEN_TIP" not in original:
        raise GeneradorError("la página de ayuda no es la esperada")
    lineas = [ln.strip() for ln in original.replace(viejo, b'"' + fondo.encode() + b'"').decode("ascii").splitlines() if ln.strip()]
    return _igual_largo(lineas, len(original))


def mp2_menu169_guion(original: bytes, fondo: str = "") -> bytes:
    from . import menu169
    return menu169.mp2_menu169_guion(original, fondo)


def mp1_menu_mando(original: bytes, fondo: str = "") -> bytes:
    """Región de menu.txt de Max Payne 1: la página del ratón y el bloque «ADVANCED SETTINGS» que el juego trae comentado. Queda la página
    del ratón sin «Invertir ratón», que pasa a «Mando»: el Widescreen Fix solo aplica al stick esa inversión (la de joystick no hace nada).
    La velocidad sigue siendo la de joystick, que el juego guarda y el plugin mp1-mando.asi aplica."""
    if b"GCID_MOUSESETTINGS" not in original or b"ADVANCED SETTINGS IS GONE" not in original or not original.endswith(b"*/"):
        raise GeneradorError("la región del menú no es la esperada")

    def ajuste(tipo, nombre, ident, ayuda=""):
        return (["[%s]" % tipo, "Name = %s;" % nombre, "ToolTip = %s;" % (ayuda or nombre + "_TIP"), "ID = %s;" % ident]
                + (["Ticks = 25;"] if tipo == "Slider" else []))
    raton = (["// GameFix: mando v2", "[Menu]", "{", "[Properties]", "Name = GCID_MOUSESETTINGS;", "ToolTip = GCID_MOUSESETTINGS_TIP;",
              "Headline = GCID_MOUSESETTINGSU;"]
             + ajuste("Slider", "GCID_AIMINGHSPEED", "MENUID_SLIDER_MOUSE_X") + ajuste("Slider", "GCID_AIMINGVSPEED", "MENUID_SLIDER_MOUSE_Y")
             + ajuste("Toggle", "GCID_INVERTMOUSEWHEEL", "MENUID_TOGGLE_INVERT_MOUSEWHEEL")
             + ["[Back]", "Name = GCID_BACK;", "ToolTip = GCID_BACK_TIP;", "ID = 0;", "}"])
    mando = (ajuste("Slider", '"Velocidad de la camara "', "MENUID_SLIDER_JOYSTICK", '"Velocidad de giro de la camara con el stick derecho"')
             + ajuste("Toggle", '"Invertir eje Y"', "MENUID_TOGGLE_INVERT_MOUSE", '"Invierte arriba y abajo en el stick derecho y en el raton"'))
    return _igual_largo(raton + _pagina("Mando", "Velocidad de la camara, invertir el eje vertical y dibujo del mando", mando,
                                        "bitmaps\\Menu_bg_Mando.tga"), len(original))


# Avisos y consejos del paquete español de Max Payne 1 con el reparto de `mp1-mando-moderno`: textos propios, por clave. Los consejos de
# F1 y F2 no están: esas teclas no tienen botón.
MP1_TEXTOS_MANDO = {
    "QuickLoadQueryText": "Pulsa View otra vez para cargar, B para cancelar",
    "HUDPRINT_PRESS_USE_TO_LOAD": "Pulsa Y para cargar la última partida guardada.",
    "TIP_SNIPER": "Pista: Mantén pulsado Y para usar la mira del rifle de francotirador.",
    "TIP_PAINKILLER": "Pista: Pulsa B para tomar analgésicos.",
    "TIP_EXAMINE": "Pista: Pulsa Y para usar o examinar objetos interesantes.",
    "TIP_SHOOTDODGE": "Pista: Muévete y pulsa LT para disparar mientras esquivas.",
    "TIP_BULLETTIME": "Pista: Pulsa LT sin moverte para entrar en Tiempo Bala.",
    "TIP_DODGE": "Pista: Pulsa A mientras te mueves para rodar.",
    "STRING_INTRO_TIP_PRESSUSE": "Pista: Pulsa Y para recoger o examinar objetos",
    "STRING_SUBWAY_TIP_QUICKSAVE": "Pista: Pulsa View para guardar",
    "STRING_SUBWAY_TIP_SHOOTDODGE": "Pista: Muévete y pulsa LT para disparar y esquivar",
    "STRING_SUBWAY_SHOOTDODGE": "Pista: Pulsa LT sin moverte para activar o quitar el Tiempo Bala",
    "STRING_SUBWAY_TIP_USE": "Pista: Pulsa Y para recoger objetos",
    "STRING_SUBWAY_TIP_PAINKILLERS": "Pista: Toma analgésicos con B para seguir vivo",
    "TIP_04": "Colócate delante del teléfono y pulsa Y.",
    "TIP_08": "Dispara con RT. Prueba con las cajas.",
    "TIP_09": "Cambia de arma con LB, RB o la cruceta...",
    "TIP_15": "Para disparar y esquivar a la vez, MUÉVETE y pulsa LT",
    "TIP_21": "pulsando LT sin moverse.",
    "TIP_22": "Para volver al tiempo normal, pulsa otra vez LT sin moverte...",
    "TIP_26": "Max salta cuando pulsas A...",
    "TIP_30": "Pulsa View para guardar rápido.",
    "TIP_40": "Pulsa B para tomar analgésicos si te duele algo...",
    "TIP_46": "Con el rifle de francotirador en la mano, pulsa Y para usar la mira...",
    "TIP_48": "Agacharte (clic del stick izquierdo) mejora la precisión.",
    "TIP_53": "Cuando termines, pulsa Menú para volver.",
    "TIP_55": "Elige el rifle de francotirador con LB o RB.",
}


def mp1_textos_mando(original: bytes, fondo: str = "") -> bytes:
    """Tramo de textos de MP1_Full_es-ES.ras (de «QuickLoadQueryText» al último consejo). Cada línea conserva su longitud: lo que
    sobra son espacios detrás del «;»."""
    faltan, out = dict(MP1_TEXTOS_MANDO), []
    for ln in original.split(b"\r\n"):
        m = re.match(rb'^(\[(\w+)\][ \t]*String = ")([^"]*)(";)([^\r\n]*)$', ln)
        t = faltan.pop(m[2].decode(), None) if m else None
        if t is not None:
            b = t.encode("latin-1")
            if len(b) > len(m[3]):
                raise GeneradorError("no cabe el texto «%s» (%d de %d)" % (m[2].decode(), len(b), len(m[3])))
            ln = m[1] + b + m[4] + m[5] + b" " * (len(m[3]) - len(b))
        out.append(ln)
    if faltan:
        raise GeneradorError("faltan textos en el paquete español: %s" % ", ".join(sorted(faltan)))
    return b"\r\n".join(out)


PARCHES = {"mp1-menu-mando": mp1_menu_mando, "mp1-textos-mando": mp1_textos_mando,
           "mp2-menu-mando": mp2_menu_mando, "mp2-ayuda-mando": mp2_ayuda_mando, "mp2-menu-169": mp2_menu169_guion}
