import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gamefix import engine  # noqa: E402
from test_engine import mundo  # noqa: E402,F401


def _hija(**kw):
    r = {"id": "hija", "name": "Hija", "game": "Juego", "appid": 123, "detect": ["Juego.exe"],
         "ini": [{"file": "otro.ini", "section": "A", "key": "b", "value": "1", "create": True}]}
    r.update(kw)
    return r


def test_orden_de_carga():
    a = {"id": "a", "name": "Zeta"}
    b = {"id": "b", "name": "Alfa", "requires": ["a"]}
    c = {"id": "c", "name": "Beta", "requires": ["b"]}
    assert [r["id"] for r in engine.load_order([c, b, a])] == ["a", "b", "c"]


def test_no_se_deshace_si_otro_depende(mundo, monkeypatch):  # noqa: F811
    base, hija = mundo["receta"], _hija(requires=["juego-fix"])
    monkeypatch.setattr(engine, "load_recipes", lambda: {"juego-fix": base, "hija": hija})
    engine.apply(base)
    engine.apply(hija)
    with pytest.raises(engine.FixError, match="Hija"):
        engine.undo(base)
    rel = engine.relations(base, {"juego-fix": base, "hija": hija})
    assert rel["required_by"] == [{"id": "hija", "name": "Hija", "applied": True}]
    engine.undo(hija)
    engine.undo(base)


def test_conflicto_declarado(mundo, monkeypatch):  # noqa: F811
    base, otra = mundo["receta"], _hija(id="otra", conflicts=["juego-fix"])
    monkeypatch.setattr(engine, "load_recipes", lambda: {"juego-fix": base, "otra": otra})
    engine.apply(base)
    with pytest.raises(engine.FixError, match="Choca"):
        engine.apply(otra)
    assert engine.relations(base, {"juego-fix": base, "otra": otra})["conflicts"][0]["id"] == "otra"


def test_archivo_de_otro_parche(mundo, monkeypatch, tmp_path):  # noqa: F811
    import zipfile
    base = mundo["receta"]
    mods = tmp_path / "mods"
    with zipfile.ZipFile(mods / "otro.zip", "w") as z:
        z.writestr("d3d9.dll", b"DISTINTO")
    with zipfile.ZipFile(mods / "igual.zip", "w") as z:
        z.writestr("d3d9.dll", b"PARCHE")
        z.writestr("extra.txt", b"x")
    otra = {"id": "otra", "name": "Otra", "game": "Juego", "appid": 123, "detect": ["Juego.exe"],
            "source": {"type": "local", "file": "otro.zip"}, "install": [{"from": "*.dll"}]}
    igual = dict(otra, id="igual", name="Igual", source={"type": "local", "file": "igual.zip"},
                 install=[{"from": "*.dll"}, {"from": "*.txt"}])
    monkeypatch.setattr(engine, "load_recipes", lambda: {"juego-fix": base, "otra": otra, "igual": igual})
    engine.apply(base)
    with pytest.raises(engine.FixError, match="no son compatibles"):
        engine.apply(otra)
    engine.apply(igual)  # trae el mismo archivo: se comparte
    rep = engine.undo(igual)
    assert rep["kept_shared"] == ["d3d9.dll"] and (mundo["game"] / "d3d9.dll").read_bytes() == b"PARCHE"


def test_opiniones(mundo):  # noqa: F811
    assert engine.set_report("juego-fix", "funciona", "bien")["result"] == "funciona"
    assert engine.status(mundo["receta"])["report"]["note"] == "bien"
    engine.set_report("juego-fix", "")
    assert engine.status(mundo["receta"])["report"] == {}


def test_fuente_url_exige_hash():
    base = {"id": "x", "name": "n", "game": "g", "appid": 1, "install": [{"from": "a"}]}
    assert engine.validate_recipe(dict(base, source={"type": "url", "url": "https://e.com/a.zip"}))
    assert engine.validate_recipe(dict(base, source={"type": "url", "url": "http://e.com/a.zip", "sha256": "0" * 64}))
    assert engine.validate_recipe(dict(base, source={"type": "url", "url": "https://e.com/a.zip", "sha256": "0" * 64})) == []


def test_reaplicar_ini_no_pierde_la_vuelta_atras(mundo):  # noqa: F811
    r = _hija()
    r["ini"][0].pop("create")
    p = mundo["game"] / "otro.ini"
    p.write_text("[A]\nb=0\n")
    engine.apply(r)
    engine.apply(r)
    engine.undo(r)
    assert p.read_text() == "[A]\nb=0\n"
