import os
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gamefix import saves  # noqa: E402
from test_engine import mundo  # noqa: E402,F401

MANIFEST = '''Juego:
  files:
    "<winDocuments>/Juego Saves/save*.dat":
      tags:
        - save
      when:
        - os: windows
    <winDocuments>/Juego Saves/opciones.ini:
      tags:
        - config
    "<home>/.juego":
      when:
        - os: linux
  installDir:
    Juego: {}
  steam:
    id: 123
Otro: Juego's:
  id:
    steamExtra:
      - 999
  files:
    <base>/save:
      tags:
        - save
'''


def test_parse_manifest():
    idx = saves.parse_manifest(MANIFEST.splitlines(True))
    j = idx["123"]
    assert j["name"] == "Juego" and j["dirs"] == ["Juego"]
    assert j["files"][0] == {"path": "<winDocuments>/Juego Saves/save*.dat", "tags": ["save"], "os": ["windows"]}
    assert j["files"][1]["path"] == "<winDocuments>/Juego Saves/opciones.ini"
    assert idx["999"]["files"][0]["path"] == "<base>/save"


@pytest.fixture
def partidas(mundo, tmp_path):  # noqa: F811
    m = tmp_path / "manifest.yaml"
    m.write_text(MANIFEST)
    pfx = mundo["root"] / "steamapps" / "compatdata" / "123" / "pfx"
    d = pfx / "drive_c" / "users" / "steamuser" / "Documents" / "Juego Saves"
    d.mkdir(parents=True)
    (d / "save1.dat").write_bytes(b"uno")
    (d / "opciones.ini").write_text("a=1")
    (d / "otra.txt").write_text("no")
    return {"cfg": {"ludusavi_manifest": str(m)}, "dir": d}


def test_copia_igual_y_restaurar(partidas):
    cfg, d = partidas["cfg"], partidas["dir"]
    st = saves.status("123", cfg=cfg)
    assert st["source"] == "ludusavi" and [f["name"] for f in st["files"]] == [
        "<winDocuments>/Juego Saves/opciones.ini", "<winDocuments>/Juego Saves/save1.dat"]
    r = saves.backup("123", "manual", cfg=cfg)
    assert r["ok"] and r["files"] == 2
    assert saves.backup("123", "al-salir", cfg=cfg)["same"]
    (d / "save1.dat").write_bytes(b"perdida")
    import time
    time.sleep(1.1)  # ids por segundo
    saves.restore("123", r["id"], cfg=cfg)
    assert (d / "save1.dat").read_bytes() == b"uno"
    bs = saves.list_backups("123")
    assert [b["reason"] for b in bs] == ["antes-de-restaurar", "manual"]  # lo de antes de restaurar también se guardó
    with zipfile.ZipFile(os.path.join(saves.backups_dir("123"), bs[0]["id"] + ".zip")) as z:
        assert z.read("<winDocuments>/Juego Saves/save1.dat") == b"perdida"


def test_juego_sin_datos(partidas):
    r = saves.backup("555", cfg=partidas["cfg"])
    assert not r["ok"] and not r["known"]


def test_receta_manda(partidas):
    st = saves.status("123", recipe_saves=["<winDocuments>/Juego Saves/otra.txt"], cfg=partidas["cfg"])
    assert st["source"] == "receta" and [f["name"] for f in st["files"]] == ["<winDocuments>/Juego Saves/otra.txt"]


def test_marcadores_seguros():
    ph = {"<base>": "/juego"}
    assert saves._from_marker("<base>/../fuera", ph) is None
    assert saves._from_marker("<base>/a/b", ph) == "/juego/a/b"
    assert saves._to_marker("/juego/a/b", ph) == "<base>/a/b"
