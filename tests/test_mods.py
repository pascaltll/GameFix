from gamefix import mods


def test_clase_de_cambio():
    assert mods.kind_of("Widescreen Fix") == "arreglo"
    assert mods.kind_of("GTA 3 HD PACK", "", "Models and Textures") == "graficos"
    assert mods.kind_of("Algo", "Traducción al español") == "idioma"
    assert mods.kind_of("Zzz") == "otro"


def test_juntar_el_mismo_mod_de_varias_webs():
    a = {"source": "nexus", "id": "1", "name": "SilentPatch v1.1", "url": "n", "downloads": 100, "likes": 5}
    b = {"source": "moddb", "id": "silentpatch", "name": "SilentPatch", "url": "m", "downloads": 0, "likes": 0}
    c = {"source": "gamebanana", "id": "9", "name": "Otro mod", "url": "g", "downloads": 0, "likes": 1}
    out = mods.merge([b, c, a])
    assert [o["name"] for o in out] == ["SilentPatch v1.1", "Otro mod"]
    assert out[0]["also"] == [{"source": "moddb", "url": "m", "id": "silentpatch"}]


def test_mismo_nombre_misma_web_no_se_pierde():
    a = {"source": "nexus", "id": "1", "name": "HD", "url": "1", "downloads": 2, "likes": 0}
    b = {"source": "nexus", "id": "2", "name": "HD", "url": "2", "downloads": 1, "likes": 0}
    assert len(mods.merge([a, b])) == 2


def test_slugs_de_moddb():
    assert mods.moddb_slugs("Grand Theft Auto III") == ["grand-theft-auto-iii", "grand-theft-auto-3"]
    assert mods.moddb_slugs("Dead Space") == ["dead-space"]


def test_leer_pagina_de_moddb():
    page = '''<div class="row rowcontent rowreleased1 clear">
<a href="/mods/coche" title="Coche" class="image"><img src="https://media.moddb.com/x.png" alt="Coche" /></a>
<div class="content"><h4><a href="/mods/coche">Coche &amp; m&aacute;s</a></h4>
<span class="date"><time datetime="2026-11-01T20:21:38+00:00">Nov 1 2026</time></span>
<p>Cambia el <b>Banshee</b> por un coche clásico.</p>		</div>
	</div>'''
    (m,) = mods.parse_moddb(page)
    assert m["name"] == "Coche & más" and m["url"] == "https://www.moddb.com/mods/coche"
    assert m["summary"] == "Cambia el Banshee por un coche clásico." and m["updated"] > 0 and m["kind"] == "contenido"


def test_nombre_para_buscar():
    assert mods.clean_name("Dead Space (2008)") == "Dead Space"
    assert mods.clean_name("God of War® III ™") == "God of War III"
