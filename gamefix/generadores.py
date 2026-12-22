"""Archivos que GameFix fabrica en el equipo del usuario al aplicar una receta (clave `generate`), porque llevan arte del juego
y no se pueden publicar. Cada generador escribe un archivo en `out_dir` y devuelve su nombre. Sin dependencias fuera de la biblioteca estándar."""
import hashlib
import os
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


MP2_FONDO = {"archivo": "MP2_Data.ras", "offset": 284679274, "largo": 262272,
             "sha256": "bf40045cda28891ea176d1245abc7678e7fc604aeebfc1d52c91716423eadbc3"}


def mp2_mando_ras(game_dir: str, out_dir: str, nombre: str = "MP2_Mando.ras") -> str:
    """MP2_Mando.ras: `\\data\\menu\\bitmaps\\Menu_bg_Mando.tga` (1024x512) = fondo genérico del menú de MP2 + dibujo del mando."""
    src = os.path.join(game_dir, MP2_FONDO["archivo"])
    if not os.path.isfile(src):
        raise GeneradorError("falta %s en el juego" % MP2_FONDO["archivo"])
    with open(src, "rb") as f:
        f.seek(MP2_FONDO["offset"])
        dds = f.read(MP2_FONDO["largo"])
    if len(dds) != MP2_FONDO["largo"] or hashlib.sha256(dds).hexdigest() != MP2_FONDO["sha256"]:
        raise GeneradorError("el fondo del menú no es el esperado (otra versión del juego): no se genera")
    ancho, alto, bgr = decodificar_dxt1(dds)
    with open(os.path.join(DATOS, "mp2-capa.z"), "rb") as f:
        capa = zlib.decompress(f.read())
    with open(os.path.join(DATOS, "mp2-mando-cabecera.bin"), "rb") as f:
        cab = f.read()
    tga = mezclar_capa(tga_desde_bgr(ancho, alto, bgr), capa, ancho, alto)
    destino = os.path.join(out_dir, nombre)
    with open(destino, "wb") as f:
        f.write(cab + tga)
    return destino


def copia_datos(game_dir: str, out_dir: str, como: str) -> str:
    """Copia un archivo propio de GameFix (carpeta `datos/`, p. ej. un plugin compilado por nosotros) a `out_dir`."""
    nombre = os.path.basename(como)
    origen = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos", nombre)
    if nombre != como or not os.path.isfile(origen):
        raise GeneradorError("no existe el archivo propio: %s" % como)
    destino = os.path.join(out_dir, nombre)
    shutil.copyfile(origen, destino)
    return destino


GENERADORES = {"mp1-mando-ras": mp1_mando_ras, "mp2-mando-ras": mp2_mando_ras, "copia-datos": copia_datos}


def generar(nombre: str, game_dir: str, out_dir: str, como: str = "") -> str:
    fn = GENERADORES.get(nombre)
    if not fn:
        raise GeneradorError("generador desconocido: %s" % nombre)
    return fn(game_dir, out_dir, como) if como else fn(game_dir, out_dir)


# ---------- parches derivados (clave `derive` de `patch`): el texto nuevo se calcula con los bytes del juego del usuario ----------

MANDO_MENU = (b'\t\t\t[Menu]\r\n\t\t\t{\r\n\t\t\t\t[Properties]\r\n\t\t\t\tname = "Mando";\r\n'
              b'\t\t\t\tToolTip = "Ajustes del mando: velocidad del stick e invertir el eje vertical";\r\n\t\t\t\theadline = "MANDO";\r\n\r\n'
              b'\t\t\t\t[Slider]\r\n\t\t\t\tName = "Velocidad del stick ";\r\n\t\t\t\tToolTip = "Velocidad de giro de la camara con el stick derecho";\r\n'
              b'\t\t\t\tID = MENUID_SLIDER_JOYSTICK;\r\n\t\t\t\tTicks =\t25;\r\n\r\n'
              b'\t\t\t\t[Toggle]\r\n\t\t\t\tName = "Invertir eje Y del stick";\r\n\t\t\t\tToolTip = "Invierte la mirada vertical con el stick derecho";\r\n'
              b'\t\t\t\tID = MENUID_TOGGLE_INVERT_JOYSTICK;\r\n\r\n'
              b'\t\t\t\t[Back]\r\n\t\t\t\tName = GCID_BACK;\r\n\t\t\t\tToolTip = GCID_BACK_TIP;\r\n\t\t\t\tid = 0;\r\n\t\t\t}\r\n\r\n')


def minificar_guion(texto: bytes) -> bytes:
    """Puro (probado): quita sangrías y líneas en blanco de un guion de menú (el analizador no las necesita) para hacer sitio."""
    out = []
    for ln in texto.replace(b"\r\n", b"\n").split(b"\n"):
        ln = ln.strip()
        if ln:
            out.append(ln)
    return b"\r\n".join(out) + b"\r\n"


def mp2_menu_mando(original: bytes, fondo: str = "") -> bytes:
    """Región de menu.txt de Max Payne 2 (desde «Begin Configure Controls» hasta justo antes del submenú «Restaurar»): se
    minifica y se le añade el submenú «Mando» al final (tras el del ratón); el resultado mide lo mismo que el original (relleno
    de espacios al final, que el analizador ignora)."""
    if b"GCID_MOUSESETTINGS" not in original or b"RESTOREDEFAULTS" in original:
        raise GeneradorError("la región del menú no es la esperada")
    mando = minificar_guion(MANDO_MENU)
    if fondo:
        mando = mando.replace(b'headline = "MANDO";\r\n', b'headline = "MANDO";\r\nBackground = "' + fondo.encode() + b'";\r\n', 1)
    nuevo = minificar_guion(original) + mando
    if len(nuevo) > len(original):
        raise GeneradorError("el menú nuevo no cabe (%d de %d bytes)" % (len(nuevo), len(original)))
    relleno = len(original) - len(nuevo)
    nuevo += (b" " * (relleno - 2) + b"\r\n") if relleno >= 2 else b" " * relleno
    assert len(nuevo) == len(original)
    return nuevo


PARCHES = {"mp2-menu-mando": mp2_menu_mando}
