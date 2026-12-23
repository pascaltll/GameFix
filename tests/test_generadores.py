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
    def test_menu_mp2_igual_largo_y_con_fondo(self):
        orig = b"Name = GCID_MOUSESETTINGS;\r\n" + b"x" * 5000
        new = g.mp2_menu_mando(orig, "bitmaps\\Menu_bg_Ma169.tga")
        self.assertEqual(len(new), len(orig))
        self.assertIn(b'Background = "bitmaps\\Menu_bg_Ma169.tga";', new)
        for ident in (b"MENUID_SLIDER_MOUSE_X", b"MENUID_SLIDER_MOUSE_Y", b"MENUID_TOGGLE_INVERT_MOUSE"):
            self.assertEqual(new.count(ident), 1)  # los de joystick no afectan a la cámara
        self.assertNotIn(b"JOYSTICK", new)
        self.assertEqual(new.count(b"{") - new.count(b"}"), 1)  # el bloque «Controles» lo cierra lo que sigue en el archivo
        self.assertLess(max(len(ln) for ln in new.split(b"\r\n")), 160)

    def test_ayuda_mp2(self):
        orig = b'\t\tToolTip = GCID_HELPSCREEN_TIP;\r\n\t\tBackground = BG_BITMAP_HELPSCREEN;\r\n\t\tName = "";\r\n\t\tID = 0;\r\n'
        new = g.mp2_ayuda_mando(orig, "bitmaps\\A9.tga")
        self.assertEqual(len(new), len(orig))
        self.assertIn(b'Background = "bitmaps\\A9.tga";', new)
        with self.assertRaises(g.GeneradorError):
            g.mp2_ayuda_mando(b"otra cosa", "x")

    def test_menu_mp2_no_cabe(self):
        with self.assertRaises(g.GeneradorError):
            g.mp2_menu_mando(b"GCID_MOUSESETTINGS;\r\n")

    def test_menu_mp2_region_equivocada(self):
        with self.assertRaises(g.GeneradorError):
            g.mp2_menu_mando(b"nada" * 500)

    def test_recetas_mp2_conjunto_coherente(self):
        rs = engine.load_recipes()
        ids = {"mp2-mando-moderno", "mp2-mando-asi", "mp2-textos-mando", "mp2-menu-169", "mp2-menu-mando"}
        self.assertTrue(ids <= set(rs))
        for i in ids:
            self.assertFalse(set(rs[i].get("conflicts") or []) & ids)
            self.assertTrue(set(rs[i]["requires"]) <= set(rs))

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


class MaxPayne1Test(unittest.TestCase):
    def test_menu_mando(self):
        orig = b"\t\t\t[Menu]\r\nname = GCID_MOUSESETTINGS;\r\n/*\r\n// ADVANCED SETTINGS IS GONE\r\n" + b"x" * 1800 + b"*/"
        new = g.mp1_menu_mando(orig)
        self.assertEqual(len(new), len(orig))
        for ident in (b"MENUID_SLIDER_MOUSE_X", b"MENUID_SLIDER_MOUSE_Y", b"MENUID_TOGGLE_INVERT_MOUSE;", b"MENUID_TOGGLE_INVERT_MOUSEWHEEL",
                      b"MENUID_SLIDER_JOYSTICK"):
            self.assertEqual(new.count(ident), 1)
        self.assertNotIn(b"INVERT_JOYSTICK", new)  # ese ajuste no hace nada
        self.assertEqual(new.count(b"{"), new.count(b"}"))
        self.assertNotIn(b"*/", new)
        with self.assertRaises(g.GeneradorError):
            g.mp1_menu_mando(b"nada" * 500)

    def textos(self, relleno=90):
        return b"\r\n".join([b'[OTRO]\tString = "igual";'] + [b'[%s]\t\tString = "%s"; // c' % (k.encode(), b"#" * relleno) for k in g.MP1_TEXTOS_MANDO])

    def test_textos_mando(self):
        orig = self.textos()
        new = g.mp1_textos_mando(orig)
        self.assertEqual([len(x) for x in new.split(b"\r\n")], [len(x) for x in orig.split(b"\r\n")])
        self.assertNotIn(b"#", new)
        self.assertIn(b'[OTRO]\tString = "igual";', new)
        self.assertIn("última partida".encode("latin-1"), new)

    def test_textos_que_no_caben_o_faltan(self):
        with self.assertRaises(g.GeneradorError):
            g.mp1_textos_mando(self.textos(5))
        with self.assertRaises(g.GeneradorError):
            g.mp1_textos_mando(b"\r\n".join(self.textos().split(b"\r\n")[:-1]))

    def test_recetas_mp1_conjunto_coherente(self):
        rs = engine.load_recipes()
        ids = {"mp1-widescreenfix", "mp1-espanol", "mp1-mando-moderno", "mp1-mando-asi", "mp1-textos-mando", "mp1-menu-mando"}
        self.assertTrue(ids <= set(rs))
        for i in ids:
            self.assertFalse(set(rs[i].get("conflicts") or []) & ids)
            self.assertTrue(set(rs[i].get("requires") or []) <= set(rs))
        teclas = {(e["section"], e["key"]): e["value"] for e in rs["mp1-mando-moderno"]["ini"]}
        self.assertEqual(teclas["CustomMapper:Main", "ButtonB"], "Keyboard(Tab)")
        self.assertEqual(teclas["CustomMapper:Pause", "ButtonB"], "Keyboard(Esc)")
        self.assertEqual(teclas["CustomMapper:Pause", "ButtonBack"], "Keyboard(F9)")  # lo que dice QuickLoadQueryText
        for m in ("Main", "Pause"):  # al morir se pide «Usar»
            self.assertEqual(teclas["CustomMapper:" + m, "ButtonY"], "Keyboard(E)")


import struct  # noqa: E402


if __name__ == "__main__":
    unittest.main()


class RasTest(unittest.TestCase):
    def test_ida_y_vuelta(self):
        from gamefix import ras
        with tempfile.TemporaryDirectory() as d:
            p = ras.escribir(os.path.join(d, "x.ras"), [("\\data\\a.txt", b"hola"), ("\\data\\menu\\b.tga", b"12345")])
            ind = {e["ruta"]: e for e in ras.leer_indice(p)}
            with open(p, "rb") as f:
                b = f.read()
            e = ind["\\data\\menu\\b.tga"]
            self.assertEqual(b[e["offset"]:e["offset"] + e["tam"]], b"12345")
            self.assertEqual(len(ind), 2)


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
