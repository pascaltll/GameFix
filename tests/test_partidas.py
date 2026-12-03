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
Con Nube:
  cloud:
    steam: true
  files:
    <base>/s:
      tags:
        - save
  steam:
    id: 777
Solo Nombre™:
  files:
    <home>/.solo:
      tags:
        - save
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


def test_nube_y_nombres():
    games, names = saves.parse_manifest_full(MANIFEST.splitlines(True))
    assert games["777"]["cloud_steam"] and not games["123"]["cloud_steam"]
    assert names[saves.norm_name("solo nombre")]["files"][0]["path"] == "<home>/.solo"
    assert names[saves.norm_name("JUEGO")] == "123"


def test_accesos_no_steam():
    import struct
    from gamefix import steam

    def entry(appid, name, exe, sd):
        return (b"\x00" + b"0" + b"\x00" + b"\x02appid\x00" + struct.pack("<I", appid) + b"\x01AppName\x00" + name + b"\x00"
                + b"\x01Exe\x00" + exe + b"\x00\x01StartDir\x00" + sd + b"\x00\x08")
    data = b"\x00shortcuts\x00" + entry(3000000001, b"Uno", b'"/a/uno.sh"', b"/a/") + entry(3000000002, "Dos™".encode(), b"/b", b"/b") + b"\x08\x08"
    sc = steam.parse_shortcuts(data)
    assert sc["3000000001"] == {"name": "Uno", "exe": '"/a/uno.sh"', "startdir": "/a/"}
    assert sc["3000000002"]["name"] == "Dos™"


def test_forgeinator(tmp_path):
    root = tmp_path / "Games" / "launcher"
    (root / "shortcuts").mkdir(parents=True)
    (root / "games").mkdir()
    (root / "games" / "juego.toml").write_text('id = "juego"\ninstall_dir = "%s"\npreserve = ["saves/", "memcards/", "savedata_backups/", "config.ini", "cache/"]\n' % (tmp_path / "j"))
    base, rs = saves.forgeinator_rules({"exe": '"%s"' % (root / "shortcuts" / "juego.sh")})
    assert base == str(tmp_path / "j") and rs == ["<base>/saves", "<base>/memcards"]


def test_carpeta_elegida(partidas, tmp_path):
    d = tmp_path / "mis-partidas"
    d.mkdir()
    (d / "a.sav").write_text("x")
    saves.set_custom("4000000000", str(d))
    st = saves.status("4000000000", cfg=None)
    assert st["source"] == "elegida" and len(st["files"]) == 1
    with pytest.raises(saves.SaveError):
        saves.set_custom("4000000000", os.path.expanduser("~"))
    saves.set_custom("4000000000", "")
    assert saves.status("4000000000")["custom"] == []
