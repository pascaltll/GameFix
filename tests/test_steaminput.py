import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gamefix import steaminput as si, vdf

BASE = '"controller_config"\n{\n\t"1"\n\t{\n\t\t"autosave"\t\t"1"\n\t}\n\t"6850"\n\t{\n\t\t"template"\t\t"x.vdf"\n\t}\n}\n'


class VdfTest(unittest.TestCase):
    def test_ida_y_vuelta(self):
        t = vdf.parse('\ufeff"a"\n{\n"b" "c d"\n"e"\n{\n"f" "g"\n}\n"b" "otra"\n}\n')
        self.assertEqual(vdf.parse(vdf.dump(t)), t)
        self.assertEqual(vdf.getall(vdf.get(t, "a"), "b"), ["c d", "otra"])


class EnlaceTest(unittest.TestCase):
    def test_formas(self):
        self.assertEqual(si.enlace("w"), "key_press W")
        self.assertEqual(si.enlace("SPACE, Acción"), "key_press SPACE, Acción")
        self.assertEqual(si.enlace("RATON_IZQ"), "mouse_button LEFT")
        self.assertEqual(si.enlace("RUEDA_ARRIBA"), "mouse_wheel SCROLL_UP")
        self.assertEqual(si.enlace("key_press F5"), "key_press F5")


class ConfigsetTest(unittest.TestCase):
    def test_poner_y_quitar_nuevo(self):
        n = si.poner_en_configset(BASE, "6860")
        self.assertIn('"6860"', n)
        self.assertEqual(si.quitar_de_configset(n, "6860", None), BASE)

    def test_poner_y_devolver_existente(self):
        antes = si._bloque(BASE, "6850").group(0)
        n = si.poner_en_configset(BASE, "6850")
        self.assertIn("autosave", n.split('"6850"')[1])
        self.assertEqual(si.quitar_de_configset(n, "6850", antes), BASE)


class ColocarTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.cfg = os.path.join(self.d, "config")
        os.makedirs(self.cfg)
        for t in si.TIPOS:
            open(os.path.join(self.cfg, "configset_controller_%s.vdf" % t), "w").write(BASE)
        self.b = os.path.join(self.d, "copias")
        self.tpl = os.path.join(self.d, "tpl")
        os.makedirs(self.tpl)
        # plantilla mínima con la misma forma que la de Steam
        src = os.path.expanduser(si.PLANTILLAS)
        self.hay = os.path.isfile(os.path.join(src, "controller_xboxone_wasd.vdf"))

    def test_aplicar_y_deshacer(self):
        if not self.hay:
            self.skipTest("sin plantillas de Steam en este equipo")
        ent = si.aplicar(6860, "Prueba", {"A": "ESCAPE", "RT": "RATON_IZQ"}, self.b, base=self.cfg)
        f = os.path.join(self.cfg, "6860", "controller_xboxone.vdf")
        self.assertTrue(os.path.isfile(f))
        self.assertIn("key_press ESCAPE", open(f).read())
        self.assertIn('"6860"', open(os.path.join(self.cfg, "configset_controller_xbox360.vdf")).read())
        si.deshacer(6860, ent, self.b)
        self.assertFalse(os.path.exists(f))
        self.assertEqual(open(os.path.join(self.cfg, "configset_controller_xbox360.vdf")).read(), BASE)

    def test_respeta_si_lo_cambiaste(self):
        if not self.hay:
            self.skipTest("sin plantillas de Steam en este equipo")
        ent = si.aplicar(6860, "Prueba", {"A": "ESCAPE"}, self.b, base=self.cfg)
        f = os.path.join(self.cfg, "6860", "controller_xboxone.vdf")
        open(f, "a").write("\n// tocado\n")
        h = si.deshacer(6860, ent, self.b)
        self.assertTrue(os.path.exists(f))
        self.assertTrue([x for x in h if x.startswith("conservado")])

    def test_boton_desconocido(self):
        if not self.hay:
            self.skipTest("sin plantillas de Steam en este equipo")
        with self.assertRaises(si.SteamInputError):
            si.construir("xboxone", "x", {"ZZ": "W"})


if __name__ == "__main__":
    unittest.main()


class PlantillaSinCambiosTest(unittest.TestCase):
    def test_gamepad_tal_cual(self):
        if not os.path.isfile(os.path.join(os.path.expanduser(si.PLANTILLAS), "controller_xboxone_gamepad_joystick.vdf")):
            self.skipTest("sin plantillas de Steam en este equipo")
        t = si.construir("xboxone", "Titulo X", {}, plantilla="gamepad_joystick")
        self.assertIn("Titulo X", t)
        self.assertNotIn("key_press W", t)
