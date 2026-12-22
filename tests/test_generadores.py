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


if __name__ == "__main__":
    unittest.main()
