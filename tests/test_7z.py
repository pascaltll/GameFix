"""Soporte de .7z en el motor: abrir solo lo pedido, renombrar al copiar («as»), rutas seguras."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gamefix import engine  # noqa: E402

TOOL = next((shutil.which(t) for t in engine.SEVENZ_TOOLS if shutil.which(t)), None)


class SevenZTest(unittest.TestCase):
    def test_validacion_as(self):
        base = {"id": "x", "name": "x", "game": "x", "appid": 1, "source": {"type": "local", "file": "a"}}
        ok = dict(base, install=[{"from": "a.mpm", "as": "a.ras"}])
        self.assertEqual(engine.validate_recipe(ok), [])
        for mal in ({"from": "a.mpm", "as": "x/a.ras"}, {"from": "*.mpm", "as": "a.ras"}, {"from": "a.mpm", "as": ".."}):
            self.assertTrue(engine.validate_recipe(dict(base, install=[mal])), mal)

    def test_plan_renombra(self):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "a.mpm"), "wb").write(b"x")
        plan = engine.build_plan({"install": [{"from": "a.mpm", "as": "a.ras"}], "appid": 1}, d, "/g")
        self.assertEqual([p[1] for p in plan], ["a.ras"])

    def test_magia(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "a.7z")
        open(p, "wb").write(engine.SEVENZ_MAGIC + b"resto")
        self.assertTrue(engine.is_7z(p) and engine.is_archive(p))
        open(p, "wb").write(b"PK")
        self.assertFalse(engine.is_7z(p))

    @unittest.skipUnless(TOOL, "no hay herramienta 7z")
    def test_extrae_solo_lo_pedido(self):
        d = tempfile.mkdtemp()
        for n in ("a.mpm", "b.mpm"):
            open(os.path.join(d, n), "w").write(n)
        z = os.path.join(d, "p.7z")
        subprocess.run([TOOL, "a", "-bso0", "-bsp0", z, os.path.join(d, "a.mpm"), os.path.join(d, "b.mpm")], check=True)
        # 7z guarda rutas relativas al cwd: se prueba con nombres planos
        z2 = os.path.join(d, "q.7z")
        subprocess.run([TOOL, "a", "-bso0", "-bsp0", z2, "a.mpm", "b.mpm"], check=True, cwd=d)
        out = tempfile.mkdtemp()
        engine._extract(z2, out, ["a.mpm"])
        self.assertEqual(sorted(os.listdir(out)), ["a.mpm"])


if __name__ == "__main__":
    unittest.main()
