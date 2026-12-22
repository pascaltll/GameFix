"""Archivos que GameFix fabrica en el equipo del usuario al aplicar una receta (clave `generate`), porque llevan arte del juego
y no se pueden publicar. Cada generador escribe un archivo en `out_dir` y devuelve su nombre. Sin dependencias fuera de la biblioteca estándar."""
import hashlib
import os
import zlib

DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")

# Fondo «Menu_bg_Generic.tga» (640x480, 24 bits, 921644 bytes) dentro de x_english.ras de Max Payne 1 (Steam): sin comprimir.
MP1_FONDO = {"archivo": "x_english.ras", "offset": 223990920, "largo": 921644,
             "sha256": "ab9636e85a6ce834f66844d91a84e1ebbaf4cd6f9a17ce90909df7af0384b9b1"}
ANCHO, ALTO = 640, 480


class GeneradorError(Exception):
    pass


def mezclar_capa(tga: bytes, capa_bgra: bytes) -> bytes:
    """Puro (probado): pone la capa BGRA (de arriba abajo, 640x480) sobre un TGA de 24 bits sin comprimir (de abajo arriba,
    origen abajo-izquierda). Mezcla normal con el alfa de la capa; no toca la cabecera ni el pie del TGA."""
    if len(capa_bgra) != ANCHO * ALTO * 4:
        raise GeneradorError("la capa no mide 640x480")
    if len(tga) < 18 + ANCHO * ALTO * 3 or tga[2] != 2 or tga[16] != 24 or tga[17] & 0x20 or tga[12:16] != b"\x80\x02\xe0\x01":
        raise GeneradorError("el fondo no es un TGA de 640x480, 24 bits, sin comprimir")
    out = bytearray(tga)
    for y in range(ALTO):
        fila = 18 + (ALTO - 1 - y) * ANCHO * 3  # la fila 0 de la capa es la de arriba: en el TGA es la última
        c = y * ANCHO * 4
        for x in range(ANCHO):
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


GENERADORES = {"mp1-mando-ras": mp1_mando_ras}


def generar(nombre: str, game_dir: str, out_dir: str, como: str = "") -> str:
    fn = GENERADORES.get(nombre)
    if not fn:
        raise GeneradorError("generador desconocido: %s" % nombre)
    return fn(game_dir, out_dir, como) if como else fn(game_dir, out_dir)
