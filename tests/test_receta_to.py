import unittest
from gamefix import engine


def rec(to):
    return {"id": "x", "name": "x", "game": "x", "appid": 1, "detect": ["a.exe"], "description": "d", "notes": "n",
            "source": {"type": "local", "file": "d3d8.dll"}, "install": [{"from": "d3d8.dll", "to": to}]}


class T(unittest.TestCase):
    def test_to_con_el_nombre_del_archivo_se_rechaza(self):
        self.assertTrue(any("CARPETA" in e for e in engine.validate_recipe(rec("d3d8.dll"))))

    def test_punto_y_subcarpetas_valen(self):
        self.assertEqual(engine.validate_recipe(rec(".")), [])
        self.assertEqual(engine.validate_recipe(rec("scripts")), [])

    def test_todas_las_recetas_del_repo_siguen_validas(self):
        for rid, r in engine.load_recipes().items():
            self.assertEqual(engine.validate_recipe(r), [], rid)


if __name__ == "__main__":
    unittest.main()
