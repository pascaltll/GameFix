import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gamefix import engine, ini  # noqa: E402
from test_engine import mundo  # noqa: E402,F401  (misma carpeta de pruebas)

TXT = "; comentario\r\n[Main]\r\nResX = 640 ; ancho\r\nResY=480\r\n\r\n[Otro]\r\nResX=1\r\n"


def test_ini_get_set_conserva_estilo():
    assert ini.get(TXT, "main", "resx") == "640"
    t = ini.set_(TXT, "Main", "ResX", "1280")
    assert "ResX = 1280 ; ancho\r\n" in t and "[Otro]\r\nResX=1" in t and t.startswith("; comentario\r\n")
    t = ini.set_(t, "Main", "Vsync", "1")
    assert ini.get(t, "Main", "Vsync") == "1" and t.index("Vsync=1") < t.index("[Otro]")
    t = ini.set_(t, "Nueva", "A", "b")
    assert ini.get(t, "Nueva", "A") == "b"
    assert ini.set_("", "", "K", "v").startswith("K=v")


def test_merge_launch():
    w = 'WINEDLLOVERRIDES="dinput8=n,b" %command%'
    assert engine.merge_launch("", w) == w
    assert engine.merge_launch("gamemoderun %command% -fs", w) == 'WINEDLLOVERRIDES="dinput8=n,b" gamemoderun %command% -fs'
    assert engine.merge_launch("-novid", w) == 'WINEDLLOVERRIDES="dinput8=n,b" %command% -novid'
    assert engine.merge_launch(w, w) == w
    assert engine.merge_launch("", "%command% -windowed") == "%command% -windowed"


def test_validacion_ini_y_lanzamiento():
    base = {"id": "x", "name": "n", "game": "g", "appid": 1}
    assert engine.validate_recipe(base)  # no hace nada
    assert engine.validate_recipe(dict(base, launch_options="-sin-command"))
    assert engine.validate_recipe(dict(base, launch_options="%command% -x")) == []
    assert engine.validate_recipe(dict(base, ini=[{"file": "../a.ini", "key": "k", "value": 1}]))


def test_ini_del_juego_aplicar_y_deshacer(mundo):  # noqa: F811
    g = mundo["game"]
    (g / "juego.ini").write_text("[Video]\nWidth=640\nOtra=1\n")
    r = {"id": "solo-ini", "name": "Res", "game": "Juego", "appid": 123, "detect": ["Juego.exe"],
         "ini": [{"file": "juego.ini", "section": "Video", "key": "Width", "value": "1280"}],
         "launch_options": "%command% -windowed"}
    pre = engine.apply(r, dry_run=True)
    assert pre["ini_changes"][0]["old"] == "640" and "Width=640" in (g / "juego.ini").read_text()
    engine.apply(r)
    assert "Width=1280" in (g / "juego.ini").read_text()
    assert engine.status(r)["state"] == "aplicado"
    engine.set_launch(r, "-novid", engine.merge_launch("-novid", r["launch_options"]))
    rep = engine.undo(r)
    assert rep["restored"] == ["juego.ini"] and rep["launch_restore"] == "-novid"
    assert (g / "juego.ini").read_text() == "[Video]\nWidth=640\nOtra=1\n"


def test_ini_tocado_despues_solo_vuelven_nuestras_claves(mundo):  # noqa: F811
    g = mundo["game"]
    (g / "juego.ini").write_text("[Video]\nWidth=640\nOtra=1\n")
    r = {"id": "solo-ini", "name": "Res", "game": "Juego", "appid": 123, "detect": ["Juego.exe"],
         "ini": [{"file": "juego.ini", "section": "Video", "key": "Width", "value": "1280"}]}
    engine.apply(r)
    (g / "juego.ini").write_text("[Video]\nWidth=1280\nOtra=5\n")  # el usuario cambia otra clave
    rep = engine.undo(r)
    assert rep["ini_reverted"] == ["juego.ini"]
    t = (g / "juego.ini").read_text()
    assert "Width=640" in t and "Otra=5" in t


def test_ini_que_trae_el_parche(mundo):  # noqa: F811
    g, r = mundo["game"], dict(mundo["receta"])
    r["ini"] = [{"file": "nuevo.ini", "section": "S", "key": "Fps", "value": "60", "create": True}]
    pre = engine.apply(r, dry_run=True)
    assert pre["ini_changes"] and not (g / "nuevo.ini").exists()
    engine.apply(r)
    assert ini.get((g / "nuevo.ini").read_text(), "S", "Fps") == "60"
    assert engine.status(r)["state"] == "aplicado"
    engine.undo(r)
    assert not (g / "nuevo.ini").exists()


def test_requires_otra_receta(mundo, monkeypatch):  # noqa: F811
    base = dict(mundo["receta"])
    hija = {"id": "hija", "name": "Hija", "game": "Juego", "appid": 123, "detect": ["Juego.exe"], "requires": ["juego-fix"],
            "ini": [{"file": "otro.ini", "section": "A", "key": "b", "value": "1", "create": True}]}
    monkeypatch.setattr(engine, "load_recipes", lambda: {"juego-fix": base, "hija": hija})
    assert engine.status(hija)["requires_missing"] == ["juego-fix"]
    import pytest
    with pytest.raises(engine.FixError):
        engine.apply(hija)
    engine.apply(base)
    engine.apply(hija)
    assert engine.status(hija)["state"] == "aplicado"
