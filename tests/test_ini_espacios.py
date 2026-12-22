import unittest
from gamefix import ini


class T(unittest.TestCase):
    def test_clave_con_espacio_como_hitman2(self):
        t = "DefaultScene=AllLevels/Logos.gms\nResolution 800x600\nColorDepth 32\n"
        self.assertEqual(ini.get(t, "", "Resolution"), "800x600")
        self.assertEqual(ini.set_(t, "", "Resolution", "1920x1080"),
                         "DefaultScene=AllLevels/Logos.gms\nResolution 1920x1080\nColorDepth 32\n")

    def test_no_confunde_prefijos(self):
        t = "ResolutionScale 2\nResolution 800x600\n"
        self.assertEqual(ini.get(t, "", "Resolution"), "800x600")
        self.assertEqual(ini.get(t, "", "ResolutionScale"), "2")

    def test_igual_sigue_igual(self):
        t = "[A]\nKey = 1 ; nota\nOther=2\n"
        self.assertEqual(ini.set_(t, "A", "Key", "5"), "[A]\nKey = 5 ; nota\nOther=2\n")
        self.assertEqual(ini.get(t, "A", "Other"), "2")

    def test_no_toca_comentarios(self):
        t = "; Resolution 640x480\nResolution 800x600\n"
        self.assertEqual(ini.get(t, "", "Resolution"), "800x600")


if __name__ == "__main__":
    unittest.main()
