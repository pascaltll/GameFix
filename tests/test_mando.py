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
                        self.assertIn(v[lg].replace("&", "&amp;"), s)

    def test_texto_se_escapa(self):
        d = {"titulo": {"es": "<T>"}, "subtitulo": {"es": "a&b"}, "botones": {"A": {"es": "<x> & y"}}}
        s = mando.svg(d, "es"); ET.fromstring(s)
        self.assertNotIn("<x>", s)

    def test_sin_colores_chillones_de_la_base(self):
        s = mando.svg(mando.cargar(self.datos()[0]), "es")
        self.assertIn(".fil4,.fil5,.fil6,.fil7{fill:#c9d0da}", s)  # letras A/B/X/Y en gris claro

    def test_cabe_en_pantalla(self):
        for k, (ax, ay), lado, ly, via in mando.LLAMADAS:
            x, y = mando.Q(ax, ay)
            self.assertTrue(0 < x < mando.W and 0 < y < mando.H, k)
            self.assertTrue(0 < ly < mando.H, k)


if __name__ == "__main__":
    unittest.main()
