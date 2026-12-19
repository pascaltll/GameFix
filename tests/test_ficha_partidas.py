"""0.10.0 · GameFix lee el campo `saves` de la ficha de Forgeinator (marcadores <dir>, <prefix>, ~ y exclusiones)."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gamefix import mods, saves, steam  # noqa: E402
from test_engine import mundo  # noqa: E402,F401


def test_expandir_marcadores(tmp_path):
    base = str(tmp_path / "juego")
    s = {"paths": ["<dir>/saves", "~/.config/X/saves", "<prefix>/drive_c/users/steamuser/AppData/Local/X"], "prefix": "<dir>/../proton-prefix",
         "exclude": ["cache"]}
    pats, ex = saves.ficha_rules(s, base)
    assert pats == ["<base>/saves", "~/.config/X/saves", str(tmp_path / "proton-prefix") + "/drive_c/users/steamuser/AppData/Local/X"]
    assert ex == ["cache"]


def test_sin_prefijo_se_salta_lo_que_lo_pide(tmp_path):
    pats, _ = saves.ficha_rules({"paths": ["<prefix>/a", "<dir>/b"]}, str(tmp_path))
    assert pats == ["<base>/b"]


def test_la_ficha_es_de_otro_programa_se_desconfia(tmp_path):
    malo = {"paths": ["/etc/passwd", "<dir>/../../etc", "~/../otro/x", "<dir>/ok", "<home>/x", "<abs>/y", "", 5, "<dir>/a/../b"],
            "prefix": "/tmp/fuera"}
    pats, _ = saves.ficha_rules(malo, str(tmp_path))
    assert pats == ["<base>/ok"]


def test_secretos_nunca_aunque_la_ficha_no_los_excluya():
    for n in ("ryunet_online.key", "ryunet_online_keys.txt", "player-key.json", "x.pem", "mi-token.json"):
        assert saves.is_excluded(n, []), n
    assert saves.is_excluded("logs/a.txt", ["logs"]) and saves.is_excluded("a/Cache/b", ["cache"])
    assert not saves.is_excluded("card1.mcd", ["cache"])


def test_buscar_la_ficha_por_appid(tmp_path, monkeypatch):
    f = tmp_path / "juegos.json"
    f.write_text(json.dumps({"v": 1, "games": [{"key": "forgeinator:a", "steam_appid": 4294967291, "saves": {"paths": ["<dir>/saves"]}},
                                                {"key": "forgeinator:b", "steam_appid": 7}]}), encoding="utf-8")
    monkeypatch.setenv("HUB_JUEGOS", str(f))
    assert saves.forge_card("4294967291")["paths"] == ["<dir>/saves"]
    assert saves.forge_card("7") is None and saves.forge_card("999") is None
    monkeypatch.setenv("HUB_JUEGOS", str(tmp_path / "no-existe.json"))
    assert saves.forge_card("4294967291") is None


def _mundo(tmp_path, monkeypatch, ficha):
    root = tmp_path / "Games" / "launcher"
    (root / "shortcuts").mkdir(parents=True)
    (root / "games").mkdir()
    g = tmp_path / "juego"
    (g / "saves").mkdir(parents=True)
    (g / "saves" / "card1.mcd").write_text("tarjeta")
    (g / "saves" / "ryunet_online.key").write_text("SECRETO")
    (g / "saves" / "cache").mkdir()
    (g / "saves" / "cache" / "x.bin").write_text("x")
    home = tmp_path / "home"
    (home / ".config" / "X" / "saves").mkdir(parents=True)
    (home / ".config" / "X" / "saves" / "s1.sav").write_text("s")
    (root / "games" / "j.toml").write_text('id = "j"\ninstall_dir = "%s"\npreserve = []\n' % g, encoding="utf-8")
    exe = '"%s"' % (root / "shortcuts" / "j.sh")
    monkeypatch.setattr(steam, "shortcuts", lambda env=None: {"4294967291": {"name": "J", "exe": exe, "startdir": str(g)}})
    monkeypatch.setattr(steam, "find_game", lambda *a, **k: None)
    monkeypatch.setenv("HOME", str(home))
    f = tmp_path / "juegos.json"
    f.write_text(json.dumps({"v": 1, "games": [{"key": "forgeinator:j", "steam_appid": 4294967291, "saves": ficha}]}), encoding="utf-8")
    monkeypatch.setenv("HUB_JUEGOS", str(f))
    return g, home


def test_recorrido_completo_con_la_ficha(tmp_path, monkeypatch):
    g, home = _mundo(tmp_path, monkeypatch, {"paths": ["<dir>/saves", "~/.config/X/saves"], "exclude": ["cache"]})
    r = saves.collect("4294967291")
    assert r["source"] == "forgeinator" and r["known"]
    names = sorted(os.path.basename(p) for p, _m in r["files"])
    assert names == ["card1.mcd", "s1.sav"]                       # sin la clave ni la caché
    assert all("SECRETO" not in open(p).read() for p, _m in r["files"])
    marks = {os.path.basename(p): m for p, m in r["files"]}
    assert marks["card1.mcd"] == "<base>/saves/card1.mcd" and marks["s1.sav"] == "<xdgConfig>/X/saves/s1.sav"


def test_sin_ficha_sigue_el_toml(tmp_path, monkeypatch):
    g, _ = _mundo(tmp_path, monkeypatch, {"paths": []})
    monkeypatch.setenv("HUB_JUEGOS", str(tmp_path / "nada.json"))
    (tmp_path / "Games" / "launcher" / "games" / "j.toml").write_text('id = "j"\ninstall_dir = "%s"\npreserve = ["saves/"]\n' % g, encoding="utf-8")
    r = saves.collect("4294967291")
    assert r["source"] == "forgeinator" and sorted(os.path.basename(p) for p, _m in r["files"]) == ["card1.mcd"]


def test_el_estado_dice_que_es_de_forge_y_cuantas_rutas_declara(tmp_path, monkeypatch):
    _mundo(tmp_path, monkeypatch, {"paths": ["<dir>/saves", "~/.config/X/saves", "<dir>/noexiste"], "exclude": []})
    st = saves.status("4294967291")
    assert st["forge"] is True and st["declared"] == 3 and st["source"] == "forgeinator" and st["known"]


def test_un_juego_que_no_es_de_forge_no_lleva_la_marca(tmp_path, monkeypatch):
    _mundo(tmp_path, monkeypatch, {"paths": ["<dir>/saves"]})
    monkeypatch.setattr(steam, "shortcuts", lambda env=None: {"4294967291": {"name": "J", "exe": '"/usr/bin/otro"', "startdir": str(tmp_path / "juego")}})
    st = saves.status("4294967291")
    assert st["forge"] is False and st["declared"] == 0


def test_copiar_perder_y_restaurar_un_juego_de_forge(tmp_path, monkeypatch, mundo):  # noqa: F811
    g, home = _mundo(tmp_path, monkeypatch, {"paths": ["<dir>/saves", "~/.config/X/saves"], "exclude": ["cache"]})
    r = saves.backup("4294967291", "manual")
    assert r["ok"] and r["files"] == 2
    import zipfile
    with zipfile.ZipFile(os.path.join(saves.backups_dir("4294967291"), r["id"] + ".zip")) as z:
        nombres = " ".join(z.namelist())
        assert "ryunet_online.key" not in nombres and "cache" not in nombres.lower()
        assert all(b"SECRETO" not in z.read(n) for n in z.namelist())
    (g / "saves" / "card1.mcd").write_text("perdida")
    (home / ".config" / "X" / "saves" / "s1.sav").unlink()
    import time
    time.sleep(1.1)
    out = saves.restore("4294967291", r["id"])
    assert out["ok"] and (g / "saves" / "card1.mcd").read_text() == "tarjeta"
    assert (home / ".config" / "X" / "saves" / "s1.sav").read_text() == "s"
    assert (g / "saves" / "ryunet_online.key").read_text() == "SECRETO"   # lo que no se copia, tampoco se toca


import pytest  # noqa: E402


@pytest.mark.parametrize("nombre", ["Juego [USA]", "Juego ñandú ✓", "a?b"])
def test_carpeta_con_caracteres_de_comodin(tmp_path, monkeypatch, nombre):
    g, home = _mundo(tmp_path, monkeypatch, {"paths": ["<dir>/saves"]})
    nuevo = tmp_path / nombre
    g.rename(nuevo)
    (tmp_path / "Games" / "launcher" / "games" / "j.toml").write_text('id = "j"\ninstall_dir = "%s"\npreserve = []\n' % nuevo, encoding="utf-8")
    r = saves.collect("4294967291")
    assert sorted(os.path.basename(p) for p, _m in r["files"]) == ["card1.mcd"]


@pytest.mark.parametrize("pat", ["<dir>/", "<dir>/*", "<dir>/.", "~/", "~/*", "~/.config", "~/.local/share", "~/.local/share/*", "~/Documentos", "<dir>", "~", "<prefix>/"])
def test_rutas_amplias_de_la_ficha_se_rechazan(tmp_path, pat):
    pats, _ = saves.ficha_rules({"paths": [pat, "<dir>/saves"], "prefix": "<dir>/proton-prefix"}, str(tmp_path))
    assert pats == ["<base>/saves"]


@pytest.mark.parametrize("n", ["credentials.json", "secret.txt", "password.txt", ".env", "auth.json", "cookies.sqlite", "id_rsa", "oauth_token"])
def test_mas_secretos_nunca(n):
    assert saves.is_excluded(n, []), n


def test_partidas_con_nombre_parecido_a_un_secreto_se_copian():
    for n in ("Secret of Mana.srm", "secret_of_evermore.sav", "Authentic.sav", "passwordless.sav"):
        assert not saves.is_excluded(n, []), n


@pytest.mark.parametrize("c", [None, 5, "x", [], [[]], {"paths": 1.5}, {"paths": [None, 3, {"a": 1}]}, {"paths": ["<dir>/saves"], "exclude": 1.5},
                               {"prefix": float("nan"), "paths": ["<prefix>/x"]}])
def test_ficha_corrupta_no_rompe(tmp_path, c):
    pats, ex = saves.ficha_rules(c, str(tmp_path))
    assert isinstance(pats, list) and isinstance(ex, list)
    assert saves.is_excluded("a/b", 5) is False


@pytest.mark.parametrize("d", [None, [], [[]], "x", 5, {"ok": True, "results": 5}, {"ok": True, "results": [None, 3, [], {"page": "u"}]},
                               {"ok": True, "results": [{"page": "u", "id": 1, "downloads": "mucho", "rating_votes": [1]}]}])
def test_libertycity_respuesta_rara(d):
    try:
        out = mods.parse_libertycity(d)
    except mods.ModsError:
        return
    assert isinstance(out, list) and all(m["downloads"] == 0 for m in out)
