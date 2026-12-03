"""Pruebas del motor con un Steam falso (carpeta temporal): nunca se tocan juegos reales."""
import json
import os
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gamefix import engine, sources, steam  # noqa: E402


@pytest.fixture
def mundo(tmp_path, monkeypatch):
    root = tmp_path / "Steam"
    game = root / "steamapps" / "common" / "Juego"
    game.mkdir(parents=True)
    (root / "steamapps" / "libraryfolders.vdf").write_text('"libraryfolders"\n{\n "0"\n {\n  "path"  "%s"\n }\n}\n' % root)
    (root / "steamapps" / "appmanifest_123.acf").write_text('"AppState"\n{\n "appid" "123"\n "name" "Juego"\n "installdir" "Juego"\n}\n')
    (game / "Juego.exe").write_bytes(b"exe")
    (game / "d3d9.dll").write_bytes(b"ORIGINAL")
    (game / "Main").mkdir()
    (game / "Main" / "pak0.pk3").write_bytes(b"pak")
    mods = tmp_path / "mods"
    mods.mkdir()
    with zipfile.ZipFile(mods / "fix.zip", "w") as z:
        z.writestr("top-1.0/d3d9.dll", b"PARCHE")
        z.writestr("top-1.0/nuevo.ini", b"ini")
        z.writestr("top-1.0/Main/extra.pk3", b"pk3")
        z.writestr("top-1.0/Main/vm/a.qvm", b"qvm")
        z.writestr("top-1.0/Docs/leeme.txt", b"doc")
    for v in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
        monkeypatch.setenv(v, str(tmp_path / v.lower()))
    monkeypatch.setenv("GAMEFIX_STEAM_ROOT", str(root))
    cfg = tmp_path / "xdg_config_home" / "gamefix"
    cfg.mkdir(parents=True)
    (cfg / "config.json").write_text(json.dumps({"mods_dirs": [str(mods)]}))
    receta = {"id": "juego-fix", "name": "Fix", "game": "Juego", "appid": 123, "detect": ["Juego.exe"],
              "source": {"type": "local", "file": "fix.zip"}, "strip": "top-*",
              "vars": {"main": {"candidates": ["main", "Main"], "contains": "pak0.pk3"}},
              "install": [{"from": "*.dll"}, {"from": "*.ini"}, {"from": "Main/**", "to": "{main}"}]}
    return {"game": game, "receta": receta, "root": root}


def test_parsers():
    assert steam.parse_library_paths('"path"  "/a/b"\n"path" "/c"') == ["/a/b", "/c"]
    m = steam.parse_acf('"appid" "17470"\n"name" "Dead Space (2008)"\n"installdir" "Dead Space"')
    assert m["installdir"] == "Dead Space" and m["appid"] == "17470"


def test_validate_recipe():
    assert engine.validate_recipe({"id": "x"})
    ok = {"id": "x", "name": "n", "game": "g", "appid": 1, "source": {"type": "local", "file": "f"}, "install": [{"from": "a"}]}
    assert engine.validate_recipe(ok) == []
    bad = dict(ok, install=[{"from": "a", "to": "../fuera"}])
    assert engine.validate_recipe(bad)


def test_plan(mundo):
    g = mundo["game"]
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        engine._extract(str(g.parent.parent.parent.parent / "mods" / "fix.zip"), tmp)
        plan = engine.build_plan(mundo["receta"], engine._src_root(mundo["receta"], tmp), str(g))
    dsts = sorted(d for _s, d in plan)
    assert dsts == ["Main/extra.pk3", "Main/vm/a.qvm", "d3d9.dll", "nuevo.ini"]  # Docs no se copia


def test_aplicar_y_deshacer(mundo):
    g, r = mundo["game"], mundo["receta"]
    assert engine.status(r)["state"] == "sin_aplicar"
    rep = engine.apply(r)
    assert sorted(rep["copied"]) == ["Main/extra.pk3", "Main/vm/a.qvm", "d3d9.dll", "nuevo.ini"]
    assert rep["backed_up"] == ["d3d9.dll"]
    assert (g / "d3d9.dll").read_bytes() == b"PARCHE"
    assert engine.status(r)["state"] == "aplicado"
    # aplicar otra vez no vuelve a guardar el parche como «original»
    engine.apply(r)
    undo = engine.undo(r)
    assert undo["restored"] == ["d3d9.dll"]
    assert (g / "d3d9.dll").read_bytes() == b"ORIGINAL"
    assert not (g / "nuevo.ini").exists() and not (g / "Main" / "extra.pk3").exists()
    assert (g / "Main" / "pak0.pk3").exists()
    assert engine.status(r)["state"] == "sin_aplicar"


def test_cambiado_por_el_usuario_se_deja(mundo):
    g, r = mundo["game"], mundo["receta"]
    engine.apply(r)
    (g / "nuevo.ini").write_bytes(b"mi ajuste")
    assert engine.status(r)["state"] == "modificado"
    undo = engine.undo(r)
    assert undo["kept_changed"] == ["nuevo.ini"]
    assert (g / "nuevo.ini").read_bytes() == b"mi ajuste"


def test_ya_puesto_a_mano_se_adopta(mundo):
    g, r = mundo["game"], mundo["receta"]
    (g / "d3d9.dll").write_bytes(b"PARCHE")
    (g / "nuevo.ini").write_bytes(b"ini")
    (g / "Main" / "extra.pk3").write_bytes(b"pk3")
    (g / "Main" / "vm").mkdir()
    (g / "Main" / "vm" / "a.qvm").write_bytes(b"qvm")
    assert engine.status(r)["state"] == "ya_puesto"
    rep = engine.apply(r)
    assert rep["copied"] == [] and rep["backed_up"] == []
    assert engine.status(r)["state"] == "aplicado"


def test_restos_sin_juego_no_cuentan(mundo):
    g, r = mundo["game"], mundo["receta"]
    (g / "Juego.exe").unlink()
    st = engine.status(r)
    assert st["state"] == "no_instalado" and "Juego.exe" in st["why"]
    with pytest.raises(engine.FixError):
        engine.apply(r)


def test_zip_con_ruta_peligrosa(tmp_path):
    z = tmp_path / "malo.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("../../fuera.txt", b"x")
    with pytest.raises(engine.FixError):
        engine._extract(str(z), str(tmp_path / "out"))


def test_sha_local_distinto(mundo):
    r = dict(mundo["receta"], source={"type": "local", "file": "fix.zip", "sha256": "0" * 64})
    with pytest.raises(sources.SourceError):
        engine.apply(r)


def test_pick_asset():
    a = [{"name": "iortcw-1.51c-linux-x86_64.zip"}, {"name": "iortcw-1.51c-win-x64.zip"}]
    assert sources.pick_asset(a, "iortcw-*-win-x64.zip")["name"] == "iortcw-1.51c-win-x64.zip"
    assert sources.pick_asset(a, "nada*") is None


def test_recetas_incluidas_son_validas():
    d = os.path.join(os.path.dirname(__file__), "..", "recipes")
    for f in os.listdir(d):
        with open(os.path.join(d, f), encoding="utf-8") as fh:
            assert engine.validate_recipe(json.load(fh)) == [], f
