"""Lee y escribe archivos .ras de Max Payne 2 (version 1.2), solo biblioteca estandar.

Formato (deducido de rl.dll/rasmaker.exe de Remedy y comprobado con los .ras del juego):
  0  "RAS\\0"   4  semilla (int32)
  8  cifrado con la semilla (36 bytes): n_archivos, n_carpetas, largo tabla archivos, largo tabla carpetas, 1.2f,
     crc cabecera (44 bytes en claro, con este campo a 0), crc tabla archivos, crc tabla carpetas, 4
 44  tabla de archivos (cifrada): nombre\\0 + 6 int32 (tamano, tamano guardado, 0, carpeta, 0 = sin comprimir, 3) + SYSTEMTIME
     tabla de carpetas (cifrada): ruta\\0 + SYSTEMTIME;  despues, los datos seguidos en el orden de la tabla
"""
import struct
import zlib

VERSION = 1.2


def _claves(n, semilla):
    k = semilla or 1
    for i in range(n):
        c = abs(k) // 177 * (1 if k >= 0 else -1)
        k = (k * 171 - c * 30269 + 2 ** 31) % 2 ** 32 - 2 ** 31
        yield i % 5, (i + 3) * 6 & 255, k & 255


def descifrar(b, semilla):
    return bytes(((((x << r | x >> 8 - r) & 255) ^ m) + k) & 255 for x, (r, m, k) in zip(b, _claves(len(b), semilla)))


def cifrar(b, semilla):
    out = bytearray()
    for x, (r, m, k) in zip(b, _claves(len(b), semilla)):
        x = ((x - k) & 255) ^ m
        out.append((x >> r | x << 8 - r) & 255)
    return bytes(out)


def leer_indice(ruta):
    """[{ruta, offset, tam, guardado, metodo, crc, campos}] comprobando los tres CRC del indice."""
    with open(ruta, "rb") as f:
        cab = f.read(44)
        if cab[:4] != b"RAS\0":
            raise ValueError("no es un .ras")
        sem = struct.unpack_from("<i", cab, 4)[0]
        claro = descifrar(cab[8:], sem)
        nf, nd, lf, ld = struct.unpack_from("<4I", claro)
        ver, = struct.unpack_from("<f", claro, 16)
        c0, c1, c2, _ = struct.unpack_from("<4I", claro, 20)
        if abs(ver - VERSION) > 1e-6:
            raise ValueError("version %r" % ver)
        cero = cab[:8] + claro[:20] + bytes(4) + claro[24:]
        tf, td = descifrar(f.read(lf), sem), descifrar(f.read(ld), sem)
    if (zlib.crc32(cero), zlib.crc32(tf), zlib.crc32(td)) != (c0, c1, c2):
        raise ValueError("CRC del indice no coincide")
    carpetas, p = [], 0
    for _ in range(nd):
        e = td.index(b"\0", p)
        carpetas.append(td[p:e].decode("latin-1"))
        p = e + 17
    out, p, off = [], 0, 44 + lf + ld
    for _ in range(nf):
        e = tf.index(b"\0", p)
        campos = struct.unpack_from("<6I", tf, e + 1)
        out.append({"ruta": carpetas[campos[3]] + tf[p:e].decode("latin-1"), "offset": off, "tam": campos[0],
                    "guardado": campos[1], "campos": campos, "fecha": tf[e + 25:e + 41]})
        off += campos[1]
        p = e + 41
    return out


def escribir(ruta, archivos, semilla=0x4D503231, fecha=(2026, 12, 3, 23, 0, 0, 0, 0)):
    """Crea un .ras sin comprimir. archivos = [(ruta con barras \\ que empieza por \\, bytes), ...]."""
    f_ = struct.pack("<8H", *fecha)
    carpetas = set()
    for r, _ in archivos:
        partes = r.split("\\")[1:-1]
        for i in range(len(partes) + 1):
            carpetas.add("\\" + "".join(p + "\\" for p in partes[:i]))
    carpetas = sorted(carpetas)
    td = b"".join(c.encode("latin-1") + b"\0" + f_ for c in carpetas)
    tf = b"".join(r.rsplit("\\", 1)[1].encode("latin-1") + b"\0"
                  + struct.pack("<6I", len(d), len(d), 0, carpetas.index(r.rsplit("\\", 1)[0] + "\\"), 0, 3) + f_
                  for r, d in archivos)
    pre = b"RAS\0" + struct.pack("<i", semilla)
    ints = struct.pack("<4If", len(archivos), len(carpetas), len(tf), len(td), VERSION)
    crcs = struct.pack("<3I", zlib.crc32(tf), zlib.crc32(td), 4)
    crc0 = zlib.crc32(pre + ints + bytes(4) + crcs)
    with open(ruta, "wb") as f:
        f.write(pre + cifrar(ints + struct.pack("<I", crc0) + crcs, semilla) + cifrar(tf, semilla) + cifrar(td, semilla))
        for _, d in archivos:
            f.write(d)
    return ruta
