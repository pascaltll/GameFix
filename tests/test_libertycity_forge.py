"""0.9.0: libertycity.net como fuente de mods de GTA y juegos de Forgeinator fuera de los arreglos."""
from gamefix import mods, steam


def test_codigo_de_juego_en_libertycity():
    assert mods.libertycity_game("Grand Theft Auto III") == "gta3"
    assert mods.libertycity_game("Grand Theft Auto: Vice City") == "vc"
    assert mods.libertycity_game("Grand Theft Auto: San Andreas") == "sa"
    assert mods.libertycity_game("Grand Theft Auto V") == "gta5"
    assert mods.libertycity_game("Dead Space") is None
    assert mods.libertycity_game("Grand Theft Auto: Vice City Stories") is None        # otro juego (PSP), sin mods en esa web
    assert mods.libertycity_game("Grand Theft Auto Vice City Stories") is None
    assert mods.libertycity_game("Grand Theft Auto Vice City") == "vc"
    assert mods.libertycity_game("Grand Theft Auto IV") is None
    assert mods.libertycity_game("Grand Theft Auto III – The Definitive Edition") is None


def test_leer_la_respuesta_de_libertycity():
    d = {"ok": True, "results": [
        {"id": 91934, "title": "GTA III: Widescreen Fix", "game": "gta3", "description": "HUD sin estirar.", "image": "https://x/i.webp",
         "size": "7.35 MB", "installs": 283, "downloads": 41421, "rating": 9.8, "rating_votes": 171, "auto_install": True,
         "page": "https://es.libertycity.net/files/file91934.html"},
        {"id": 5, "title": "Sin enlace", "game": "gta3", "page": ""}]}
    (m,) = mods.parse_libertycity(d)
    assert m["source"] == "libertycity" and m["id"] == "91934" and m["name"] == "GTA III: Widescreen Fix"
    assert m["url"].endswith("file91934.html") and m["downloads"] == 41421 and m["likes"] == 171
    assert m["kind"] == "arreglo" and m["summary"] == "HUD sin estirar." and m["image"] == "https://x/i.webp"


def test_error_de_libertycity_no_se_traga():
    try:
        mods.parse_libertycity({"ok": False, "error": "rate limit"})
    except mods.ModsError as e:
        assert "rate limit" in str(e)
    else:
        raise AssertionError("debía fallar")


def test_juego_de_forgeinator_por_su_acceso():
    assert steam.is_forge({"exe": '"/var/home/bazzite/Games/launcher/shortcuts/dusklight.sh"'})
    assert steam.is_forge({"exe": "/home/x/Games/launcher/shortcuts/albs.sh"})
    assert not steam.is_forge({"exe": '"/usr/bin/lutris"'})
    assert not steam.is_forge({})
