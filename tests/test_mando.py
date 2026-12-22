import glob
import json
import os
import re
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from gamefix import mando  # noqa: E402

CLAVES = {c for c, *_ in mando.LLAMADAS}


class MandoTest(unittest.TestCase):
    def datos(self):
        return sorted(glob.glob(os.path.join(ROOT, "controles", "*.json")))

    def test_hay_datos_y_son_validos(self):
        self.assertTrue(self.datos())
        for f in self.datos():
            d = mando.cargar(f)
            self.assertEqual(os.path.basename(f), f"{d['appid']}.json")
            self.assertTrue(set(d["botones"]) <= CLAVES, f)
            for lg in ("es", "en"):
                self.assertIn(lg, d["titulo"]); self.assertIn(lg, d["subtitulo"])
                for k, v in d["botones"].items():
                    self.assertTrue(v.get(lg), f"{f}: {k} sin texto {lg}")

    def test_svg_bien_formado_y_con_textos(self):
        for f in self.datos():
            d = mando.cargar(f)
            for lg in ("es", "en"):
                for fondo in ("transparente", "oscuro"):
                    s = mando.svg(d, lg, fondo)
                    ET.fromstring(s)  # XML válido
                    for v in d["botones"].values():
                        self.assertIn(v[lg].upper().replace("&", "&amp;"), s)

    def test_texto_se_escapa(self):
        d = {"titulo": {"es": "<T>"}, "subtitulo": {"es": "a&b"}, "botones": {"A": {"es": "<x> & y"}}}
        s = mando.svg(d, "es"); ET.fromstring(s)
        self.assertNotIn("<x>", s)

    def test_sin_colores_chillones_de_la_base(self):
        s = mando.svg(mando.cargar(self.datos()[0]), "es")
        self.assertIn(".fil6{fill:#f1c34b}", s)  # letras A/B/X/Y de colores como en el esquema del pack

    def test_cabe_en_pantalla(self):
        for k, (ax, ay), lado, ly, via in mando.LLAMADAS:
            x, y = mando.Q(ax, ay)
            self.assertTrue(0 < x < mando.W and 0 < y < mando.H, k)
            self.assertTrue(0 < ly < mando.H, k)

    def test_disposiciones_cambian_textos_y_tema_claro(self):
        d = mando.cargar(os.path.join(ROOT, "controles", "6850.json"))
        ids = [p["id"] for p in d["presets"]]
        self.assertEqual(ids, ["standard", "stealth", "southpaw"])
        est = mando.svg(mando.con_preset(d, "standard"), "es", solo=True)
        sig = mando.svg(mando.con_preset(d, "stealth"), "es", solo=True)
        self.assertNotEqual(est, sig)
        self.assertIn("INVENTARIO RÁPIDO", sig)
        claro = mando.svg(mando.con_preset(d, "stealth"), "es", solo=True, tema="claro")
        self.assertIn("#0d0f12", claro)
        self.assertIn("#ffffff", mando.svg(d, "es", solo=True))  # el tema no se filtra a la siguiente llamada
        with self.assertRaises(KeyError):
            mando.con_preset(d, "no-existe")



if __name__ == "__main__":
    unittest.main()
