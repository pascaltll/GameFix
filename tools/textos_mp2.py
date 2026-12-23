#!/usr/bin/env python3
"""Regenera recipes/12150-mp2-textos-mando.json (avisos de Max Payne 2 con los botones del mando). Solo LEE la carpeta del juego.
Uso: python3 tools/textos_mp2.py "<carpeta con el MP2_English.ras original>"
La receta no lleva texto del juego: solo desplazamiento, largo, huella del original y el texto nuevo (propio)."""
import hashlib
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from gamefix import ras  # noqa: E402

MUERTE = "Pulsa A para volver a la partida guardada."
AVISOS = {  # stringtable.txt: [CLAVE] String = "…";
    "HUDPRINT_PRESS_F9_TO_LOAD": MUERTE, "HUDPRINT_PRESS_USE_TO_LOAD": MUERTE,
    "QuickLoadQueryText": "Cruceta abajo: cargar.  B: cancelar.",
    "TIP_PAUSECAMERA": "Consejo: pulsa Menu para salir.",
    "TIP_SNIPER": "Consejo: deja pulsado Y para acercar la mira del fusil.",
    "TIP_PAINKILLER": "Consejo: pulsa B para tomar calmantes.",
    "TIP_EXAMINE": "Consejo: pulsa Y para usar o examinar objetos.",
    "TIP_SHOOTDODGE": "Consejo: mueve el stick y pulsa RB para lanzarte.",
    "TIP_BULLETTIME": "Consejo: pulsa LT para el tiempo bala.",
    "TIP_DODGE": "Consejo: pulsa A y mueve el stick para rodar."}
CRUCETA = "Cruceta izquierda o derecha: "
MENU = {  # stringdefines.h: #define CLAVE "…"
    "GCID_READSTORY": "Leer historia", "GCID_READSTORY_TIP": "Lee la historia que llevas jugada",
    "GCID_QUICKSAVE": "Guardar (View)", "GCID_QUICKSAVE_TIP": "Guardado rapido. En la partida: boton View",
    "GCID_QUICKLOAD": "Cargar (abajo)", "GCID_QUICKLOAD_TIP": "Carga la ultima partida. Jugando: cruceta abajo",
    "GCID_TEXTUREMIPMAP_TIP": CRUCETA + "nitidez de las texturas", "GCID_GAMMACONTROL_TIP": CRUCETA + "brillo",
    "GCID_MUSICVOLUME_TIP": CRUCETA + "musica", "GCID_EFFECTSVOLUME_TIP": CRUCETA + "efectos"}


def cambios(ruta_ras):
    ind = {e["ruta"].rsplit("\\", 1)[1].lower(): e for e in ras.leer_indice(ruta_ras)}
    out = []
    for archivo, textos, antes in (("stringtable.txt", AVISOS, "[%s]"), ("stringdefines.h", MENU, "#define %s\t")):
        with open(ruta_ras, "rb") as f:
            f.seek(ind[archivo]["offset"])
            d = f.read(ind[archivo]["tam"])
        for clave, texto in textos.items():
            t = (antes % clave).encode()
            assert d.count(t) == 1, clave
            i = d.index(b'"', d.index(t))
            j = d.index(b'"', i + 1) + 1
            fin = b""
            if d[j:j + 1] == b";":
                j, fin = j + 1, b";"
            viejo, nuevo = d[i:j], b'"' + texto.encode("ascii") + b'"' + fin
            assert b"\n" not in viejo and len(nuevo) <= len(viejo), (clave, len(nuevo), len(viejo))
            out.append({"file": "MP2_English.ras", "offset": hex(ind[archivo]["offset"] + i), "length": len(viejo),
                        "expect_sha256": hashlib.sha256(viejo).hexdigest(), "replace": nuevo.ljust(len(viejo)).hex()})
    return out


if __name__ == "__main__":
    p = os.path.join(RAIZ, "recipes", "12150-mp2-textos-mando.json")
    r = json.load(open(p, encoding="utf-8"))
    r["patch"] = cambios(os.path.join(sys.argv[1], "MP2_English.ras"))
    with open(p, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("escrito", p, len(r["patch"]), "cambios")
