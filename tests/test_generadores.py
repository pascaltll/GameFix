import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gamefix import engine, generadores as g


def tga(color=(10, 20, 30)):
    return b"\0\0\2" + b"\0" * 9 + b"\x80\x02\xe0\x01\x18\x00" + bytes(color) * (640 * 480) + b"\0" * 26


class MezclaTest(unittest.TestCase):
    def capa(self, x, y, bgra):
        c = bytearray(640 * 480 * 4)
        c[(y * 640 + x) * 4:(y * 640 + x) * 4 + 4] = bytes(bgra)
        return bytes(c)

    def test_opaco_y_orientacion(self):
        out = g.mezclar_capa(tga(), self.capa(5, 0, (1, 2, 3, 255)))  # fila de ARRIBA de la capa = ÚLTIMA fila del TGA
        p = 18 + 479 * 640 * 3 + 5 * 3
        self.assertEqual(out[p:p + 3], bytes((1, 2, 3)))
        self.assertEqual(out[18:21], bytes((10, 20, 30)))  # nada más cambió
        self.assertEqual(len(out), len(tga()))
        self.assertEqual(out[-26:], b"\0" * 26)

    def test_medio_transparente(self):
        out = g.mezclar_capa(tga((100, 100, 100)), self.capa(0, 479, (200, 200, 200, 128)))
        self.assertEqual(out[18:21], bytes((150, 150, 150)))  # fila de abajo de la capa = primera del TGA

    def test_rechaza_otro_formato(self):
        with self.assertRaises(g.GeneradorError):
            g.mezclar_capa(b"x" * 1000, bytes(640 * 480 * 4))


class RecetaTest(unittest.TestCase):
    def test_validacion(self):
        r = {"id": "x", "name": "x", "game": "x", "appid": 1, "generate": [{"type": "mp1-mando-ras", "as": "A.ras"}]}
        ok = [e for e in engine.validate_recipe(dict(r, description="d")) if "generate" in e]
        self.assertEqual(ok, [])
        self.assertTrue([e for e in engine.validate_recipe(dict(r, generate=[{"type": "nada"}])) if "generate" in e])

    def test_sin_fondo_no_genera(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(g.GeneradorError):
                g.generar("mp1-mando-ras", d, d)

    def test_otro_fondo_no_genera(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "x_english.ras"), "wb") as f:
                f.write(b"\0" * (g.MP1_FONDO["offset"] + g.MP1_FONDO["largo"]))
            with self.assertRaises(g.GeneradorError):
                g.generar("mp1-mando-ras", d, d)


class DerivadosTest(unittest.TestCase):
    def test_minificar(self):
        self.assertEqual(g.minificar_guion(b"\t\ta = 1;\r\n\r\n   \r\n\t\t\tb = 2; \r\n"), b"a = 1;\r\nb = 2;\r\n")

    def test_menu_mp2_igual_largo_y_con_fondo(self):
        orig = (b"\t\t\t[Menu]\r\n\t\t\t{\r\n" + b"\t\t\t\tName = GCID_MOUSESETTINGS;\r\n\r\n" * 3 + b"\t\t\t\t[Back]\r\n" + b"\t\t\t\t\t\t\r\n" * 80 + b"\t\t\t}\r\n")
        new = g.mp2_menu_mando(orig, "bitmaps\\Menu_bg_Mando.tga")
        self.assertEqual(len(new), len(orig))
        self.assertIn(b"Velocidad del stick", new)
        self.assertIn(b'Background = "bitmaps\\Menu_bg_Mando.tga";', new)
        self.assertIn(b"MENUID_TOGGLE_INVERT_JOYSTICK", new)

    def test_menu_mp2_no_cabe(self):
        with self.assertRaises(g.GeneradorError):
            g.mp2_menu_mando(b"GCID_MOUSESETTINGS;\r\n")

    def test_menu_mp2_region_equivocada(self):
        with self.assertRaises(g.GeneradorError):
            g.mp2_menu_mando(b"nada" * 500)

    def test_dxt1(self):
        # un bloque 4x4 con colores 0xF800 (rojo) y 0x001F (azul); todos los índices 0 = rojo puro
        cab = bytearray(128)
        cab[:4] = b"DDS "
        cab[12:20] = struct.pack("<II", 4, 4)
        cab[84:88] = b"DXT1"
        dds = bytes(cab) + struct.pack("<HHI", 0xF800, 0x001F, 0)
        w, h, bgr = g.decodificar_dxt1(dds)
        self.assertEqual((w, h), (4, 4))
        self.assertEqual(bgr[:3], bytes((0, 0, 255)))

    def test_tga_orden_de_filas(self):
        bgr = bytes((1, 1, 1)) * 2 + bytes((9, 9, 9)) * 2  # ancho 2, alto 2: arriba=1, abajo=9
        t = g.tga_desde_bgr(2, 2, bgr)
        self.assertEqual(t[18:21], bytes((9, 9, 9)))  # la primera fila del TGA es la de abajo


import struct  # noqa: E402


if __name__ == "__main__":
    unittest.main()


class CopiaDatosTest(unittest.TestCase):
    def test_copia_un_archivo_propio(self):
        import tempfile
        d = tempfile.mkdtemp()
        p = g.copia_datos("", d, "c47-pad.ini")
        self.assertTrue(os.path.isfile(p))
        self.assertIn("[PAD]", open(p).read())

    def test_rechaza_rutas_y_desconocidos(self):
        import tempfile
        d = tempfile.mkdtemp()
        for malo in ("../x", "no-existe.asi"):
            with self.assertRaises(g.GeneradorError):
                g.copia_datos("", d, malo)
