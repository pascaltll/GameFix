"""Parches binarios («patch»): solo con los bytes esperados, copia del original, deshacer en su sitio."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gamefix import engine  # noqa: E402

PARCHE = {"file": "a.dll", "offset": "0x4", "expect": "83e00f", "replace": "909090"}


class ValidacionTest(unittest.TestCase):
    def test_entrada_valida(self):
        self.assertEqual(engine._patch_errors(PARCHE), [])

    def test_errores(self):
        for mal in ({"file": "a"}, dict(PARCHE, offset="x"), dict(PARCHE, replace="9090"), dict(PARCHE, expect="zz"),
                    dict(PARCHE, file="../a"), dict(PARCHE, replace="83e00f"), dict(PARCHE, file="@wine/a")):
            self.assertTrue(engine._patch_errors(mal), mal)

    def test_receta_con_solo_patch_es_valida(self):
        r = {"id": "x", "name": "x", "game": "x", "appid": 1, "patch": [PARCHE]}
        self.assertEqual(engine.validate_recipe(r), [])

    def test_receta_real(self):
        r = engine.load_recipes()["mp1-jpeg-ryzen"]
        self.assertEqual(engine.validate_recipe(r), [])


class BytesTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.d = tempfile.mkdtemp()
        self.p = os.path.join(self.d, "a.dll")
        open(self.p, "wb").write(b"ABCD\x83\xe0\x0fXYZ")

    def test_escribe_y_devuelve(self):
        off, exp, rep, _sha = engine._patch_bytes(PARCHE)
        engine._write_at(self.p, off, rep)
        self.assertEqual(open(self.p, "rb").read(), b"ABCD\x90\x90\x90XYZ")
        self.assertTrue(engine._patch_present({"patch": [PARCHE]}, self.d))
        engine._write_at(self.p, off, exp)
        self.assertEqual(open(self.p, "rb").read(), b"ABCD\x83\xe0\x0fXYZ")
        self.assertFalse(engine._patch_present({"patch": [PARCHE]}, self.d))

    def test_no_toca_si_los_bytes_no_son(self):
        open(self.p, "wb").write(b"ABCD\x01\x02\x03XYZ")
        rep = {"patch_changes": [], "patch_same": [], "backed_up": []}
        with self.assertRaises(engine.FixError):
            engine._apply_patches({"patch": [PARCHE]}, self.d, [], {}, os.path.join(self.d, "b"), rep, False)
        self.assertEqual(open(self.p, "rb").read(), b"ABCD\x01\x02\x03XYZ")

    def test_aplica_con_copia_y_es_idempotente(self):
        rep = {"patch_changes": [], "patch_same": [], "backed_up": []}
        files = []
        b = os.path.join(self.d, "b")
        engine._apply_patches({"patch": [PARCHE]}, self.d, files, {}, b, rep, False)
        self.assertEqual(open(self.p, "rb").read(), b"ABCD\x90\x90\x90XYZ")
        self.assertEqual(open(os.path.join(b, "a.dll"), "rb").read(), b"ABCD\x83\xe0\x0fXYZ")
        self.assertTrue(files[0]["patch"] and files[0]["had_original"])
        rep2 = {"patch_changes": [], "patch_same": [], "backed_up": []}
        engine._apply_patches({"patch": [PARCHE]}, self.d, [], {"files": files}, b, rep2, False)
        self.assertEqual(rep2["patch_same"], ["a.dll @0x4"])

    def test_prueba_no_escribe(self):
        rep = {"patch_changes": [], "patch_same": [], "backed_up": []}
        engine._apply_patches({"patch": [PARCHE]}, self.d, [], {}, os.path.join(self.d, "b"), rep, True)
        self.assertEqual(open(self.p, "rb").read(), b"ABCD\x83\xe0\x0fXYZ")
        self.assertEqual(len(rep["patch_changes"]), 1)


class HuellaTest(unittest.TestCase):
    """Parche por huella: la receta no guarda bytes del original, solo su SHA-256; deshacer lee la copia de seguridad."""

    def setUp(self):
        import hashlib
        import tempfile
        self.d = tempfile.mkdtemp()
        self.g = os.path.join(self.d, "juego")
        os.makedirs(self.g)
        self.p = os.path.join(self.g, "a.ras")
        self.orig = b"AAAA" + b"viejo-bloque" + b"ZZZZ"
        open(self.p, "wb").write(self.orig)
        self.e = {"file": "a.ras", "offset": "0x4", "length": 12, "expect_sha256": hashlib.sha256(b"viejo-bloque").hexdigest(),
                  "replace": b"nuevo-bloque".hex()}
        self.b = os.path.join(self.d, "copias")

    def test_validacion(self):
        self.assertEqual(engine._patch_errors(self.e), [])
        self.assertTrue(engine._patch_errors(dict(self.e, length=5)))
        self.assertTrue(engine._patch_errors(dict(self.e, expect_sha256="abc")))

    def test_aplica_con_copia(self):
        rep = {"patch_changes": [], "patch_same": [], "backed_up": []}
        files = []
        engine._apply_patches({"patch": [self.e]}, self.g, files, {}, self.b, rep, False)
        self.assertEqual(open(self.p, "rb").read(), b"AAAAnuevo-bloqueZZZZ")
        self.assertEqual(open(os.path.join(self.b, "a.ras"), "rb").read(), self.orig)
        self.assertTrue(files[0]["patch"])
        self.assertNotIn("viejo", str(rep["patch_changes"]))

    def test_rechaza_otra_version(self):
        open(self.p, "wb").write(b"AAAA" + b"otro-bloque!" + b"ZZZZ")
        rep = {"patch_changes": [], "patch_same": [], "backed_up": []}
        with self.assertRaises(engine.FixError):
            engine._apply_patches({"patch": [self.e]}, self.g, [], {}, self.b, rep, False)
        self.assertEqual(open(self.p, "rb").read(), b"AAAA" + b"otro-bloque!" + b"ZZZZ")


class DerivadoAnteriorTest(unittest.TestCase):
    """Un parche `derive` puesto por una versión anterior de la receta se actualiza o se deshace con la copia de seguridad."""

    def setUp(self):
        import hashlib
        import tempfile
        from unittest import mock
        self.d = tempfile.mkdtemp()
        self.g, self.b = os.path.join(self.d, "juego"), os.path.join(self.d, "copias")
        os.makedirs(self.g)
        os.makedirs(self.b)
        self.p = os.path.join(self.g, "a.ras")
        open(self.p, "wb").write(b"AAAAmarca-vieja!ZZZZ")
        open(os.path.join(self.b, "a.ras"), "wb").write(b"AAAAtexto-juego!ZZZZ")
        self.e = {"file": "a.ras", "offset": "0x4", "length": 12, "expect_sha256": hashlib.sha256(b"texto-juego!").hexdigest(),
                  "derive": "prueba", "marca": "MARCA-nueva", "marcas_previas": ["marca-vieja"]}
        m = mock.patch.dict(engine.generadores.PARCHES, {"prueba": lambda orig, fondo: b"MARCA-nueva!"})
        m.start()
        self.addCleanup(m.stop)

    def aplicar(self, bdir):
        rep = {"patch_changes": [], "patch_same": [], "backed_up": []}
        engine._apply_patches({"patch": [self.e]}, self.g, [], {"files": [{"path": "a.ras"}]}, bdir, rep, False)

    def test_actualiza(self):
        self.aplicar(self.b)
        self.assertEqual(open(self.p, "rb").read(), b"AAAAMARCA-nueva!ZZZZ")
        self.assertEqual(open(os.path.join(self.b, "a.ras"), "rb").read(), b"AAAAtexto-juego!ZZZZ")

    def test_sin_copia_no_toca(self):
        with self.assertRaises(engine.FixError):
            self.aplicar(os.path.join(self.d, "nada"))
        self.assertEqual(open(self.p, "rb").read(), b"AAAAmarca-vieja!ZZZZ")


if __name__ == "__main__":
    unittest.main()
