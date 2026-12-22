"""Rutas «@wine/…» de las recetas: archivos dentro del prefijo de Wine del juego (ajustes que no están en su carpeta)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gamefix import engine  # noqa: E402

GD = "/home/u/.local/share/Steam/steamapps/common/Juego"


class WineIniTest(unittest.TestCase):
    def test_ruta_del_prefijo(self):
        self.assertEqual(engine.abs_path(GD, "@wine/Documents/J/settings.ini", 12150),
                         "/home/u/.local/share/Steam/steamapps/compatdata/12150/pfx/drive_c/users/steamuser/Documents/J/settings.ini")

    def test_ruta_normal_no_cambia(self):
        self.assertEqual(engine.abs_path(GD, "scripts/a.ini", 12150), GD + "/scripts/a.ini")

    def test_arriba_sigue_prohibido(self):
        with self.assertRaises(engine.FixError):
            engine._safe_rel("@wine/../../etc/passwd")

    def test_recetas_de_max_payne_2_validas_y_excluyentes(self):
        rs = engine.load_recipes()
        for rid in ("mp2-res-1080p", "mp2-res-900p", "mp2-res-720p", "mp2-textures-media", "mp2-textures-baja"):
            self.assertEqual(engine.validate_recipe(rs[rid]), [], rid)
        self.assertIn("mp2-res-900p", rs["mp2-res-720p"]["conflicts"])


if __name__ == "__main__":
    unittest.main()
