"""Distribuciones de Steam Input propias para juegos sin mando: se parte de la plantilla «Teclado (WASD) y ratón» de Steam para
cada tipo de mando y se cambian los botones. Puro salvo `escribir`."""
import copy
import os

from . import vdf

PLANTILLAS = os.path.expanduser("~/.local/share/Steam/controller_base/templates")
TIPOS = ("xboxone", "xbox360")

# (grupo, entrada) de la plantilla WASD de Steam
ENTRADAS = {
    "A": (0, "button_a"), "B": (0, "button_b"), "X": (0, "button_x"), "Y": (0, "button_y"),
    "LS_N": (3, "dpad_north"), "LS_S": (3, "dpad_south"), "LS_E": (3, "dpad_east"), "LS_O": (3, "dpad_west"), "LS_CLIC": (3, "click"),
    "RS_CLIC": (9, "click"),
    "LT": (4, "edge"), "RT": (5, "edge"),
    "LB": (6, "left_bumper"), "RB": (6, "right_bumper"), "VER": (6, "button_escape"), "MENU": (6, "button_menu"),
    "CRUZ_N": (7, "dpad_north"), "CRUZ_S": (7, "dpad_south"), "CRUZ_E": (7, "dpad_east"), "CRUZ_O": (7, "dpad_west"),
}


class SteamInputError(Exception):
    pass


def enlace(texto: str) -> str:
    """«W» -> 'key_press W'; «RATON_IZQ» -> 'mouse_button LEFT'; ya escrito ('key_press ...') se deja. Admite «, etiqueta»."""
    et = ""
    if "," in texto and not texto.startswith(("key_press", "mouse_")):
        texto, et = [p.strip() for p in texto.split(",", 1)]
    t = texto.strip()
    if t.startswith(("key_press ", "mouse_button ", "mouse_wheel ", "controller_action ")):
        base = t
    elif t.upper() in ("RATON_IZQ", "RATON_DER", "RATON_MEDIO"):
        base = "mouse_button " + {"IZQ": "LEFT", "DER": "RIGHT", "MEDIO": "MIDDLE"}[t.upper().split("_")[1]]
    elif t.upper() in ("RUEDA_ARRIBA", "RUEDA_ABAJO"):
        base = "mouse_wheel SCROLL_" + ("UP" if t.upper().endswith("ARRIBA") else "DOWN")
    else:
        base = "key_press " + t.upper()
    return base + (", " + et if et else "")


def _poner(grupo, entrada, binds):
    ins = vdf.get(grupo, "inputs")
    for i, (k, v) in enumerate(ins):
        if k == entrada:
            acts = vdf.get(v, "activators")
            if acts is None:
                raise SteamInputError("sin activadores: %s" % entrada)
            fp = vdf.get(acts, "Full_Press")
            if fp is None:
                raise SteamInputError("sin pulsación completa: %s" % entrada)
            nuevo = [("binding", b) for b in binds]
            for j, (kk, vv) in enumerate(fp):
                if kk == "bindings":
                    fp[j] = ("bindings", nuevo)
                    return
            fp.insert(0, ("bindings", nuevo))
            return
    raise SteamInputError("la plantilla no tiene la entrada %s" % entrada)


def construir(tipo: str, titulo: str, botones: dict, plantillas: str = PLANTILLAS, raton: dict | None = None, plantilla: str = "wasd") -> str:
    """Texto del .vdf para `tipo` (xboxone/xbox360). `botones`: {nombre de ENTRADAS: enlace o lista de enlaces}. Las entradas no
    nombradas quedan sin acción. `raton`: ajustes extra del grupo del ratón (clave: valor) como sensibilidad."""
    if tipo not in TIPOS:
        raise SteamInputError("tipo de mando desconocido")
    ruta = os.path.join(plantillas, "controller_%s_%s.vdf" % (tipo, plantilla))
    try:
        tree = vdf.parse(open(ruta, encoding="utf-8").read())
    except OSError as e:
        raise SteamInputError("no encuentro la plantilla de Steam (%s)" % e)
    cm = vdf.get(tree, "controller_mappings")
    grupos = {int(vdf.get(g, "id")): g for g in vdf.getall(cm, "group")}
    desconocidos = [k for k in botones if k not in ENTRADAS]
    if plantilla != "wasd" and not botones:
        # distribución «tal cual» de Steam (p. ej. mando de Xbox puro para un plugin que lee XInput): solo se cambia el título
        for i, (k, v) in enumerate(cm):
            if k in ("title", "game"):
                cm[i] = (k, titulo)
        return vdf.dump(tree)
    if desconocidos:
        raise SteamInputError("botón desconocido: %s" % ", ".join(desconocidos))
    for nombre, (gid, ent) in ENTRADAS.items():
        v = botones.get(nombre)
        binds = [enlace(x) for x in (v if isinstance(v, (list, tuple)) else ([v] if v else []))]
        # sin acción: se deja un solo «vacío» para no heredar la de la plantilla
        _poner(grupos[gid], ent, binds)
    for i, (k, v) in enumerate(cm):
        if k in ("title", "game"):
            cm[i] = (k, titulo)
    loc = vdf.get(cm, "localization")
    if loc:
        for j, (k, v) in enumerate(cm):
            if k == "localization":
                cm[j] = ("localization", [("english", [("title", titulo), ("description", "Distribución de GameFix para %s" % titulo)])])
    for k, v in (raton or {}).items():
        st = vdf.get(grupos[9], "settings")
        if st is None:
            grupos[9].append(("settings", [(k, str(v))]))
        else:
            for j, (kk, vv) in enumerate(st):
                if kk == k:
                    st[j] = (k, str(v)); break
            else:
                st.append((k, str(v)))
    return vdf.dump(tree)


# ---------- colocar y quitar la distribución en la configuración de Steam ----------
import glob
import hashlib
import re
import shutil

CONFIGS = os.path.expanduser("~/.local/share/Steam/steamapps/common/Steam Controller Configs")


def carpeta_config() -> str:
    """La carpeta `config` del usuario de Steam con actividad más reciente (la de este equipo)."""
    cands = [d for d in glob.glob(os.path.join(CONFIGS, "*", "config")) if os.path.isdir(d)]
    if not cands:
        raise SteamInputError("no encuentro la carpeta de configuraciones de mando de Steam")

    def reciente(d):
        fs = glob.glob(os.path.join(d, "configset_*.vdf"))
        return max((os.path.getmtime(f) for f in fs), default=0)
    return max(cands, key=reciente)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _bloque(texto: str, appid: str):
    m = re.search(r'\n[ \t]*"%s"[ \t]*\n[ \t]*\{[^{}]*\}[ \t]*(?=\n)' % re.escape(appid), texto)
    return m


def poner_en_configset(texto: str, appid: str) -> str:
    """Puro (probado): deja «appid» { autosave 1 } en el texto de un configset (cambia el bloque si ya estaba)."""
    nuevo = '\n\t"%s"\n\t{\n\t\t"autosave"\t\t"1"\n\t}' % appid
    m = _bloque(texto, appid)
    if m:
        return texto[:m.start()] + nuevo + texto[m.end():]
    i = texto.rstrip().rfind("}")
    if i < 0:
        raise SteamInputError("configset con formato desconocido")
    return texto[:i].rstrip("\n") + nuevo + "\n}\n"


def quitar_de_configset(texto: str, appid: str, antes: str | None) -> str:
    """Puro (probado): quita nuestro bloque, o vuelve a poner el que había (`antes`, texto del bloque)."""
    m = _bloque(texto, appid)
    if not m:
        return texto
    return texto[:m.start()] + (antes or "") + texto[m.end():]


def aplicar(appid, titulo: str, botones: dict, bdir: str, previo: list | None = None, dry_run: bool = False, raton=None, base: str | None = None, plantilla: str = "wasd") -> list:
    """Escribe controller_<tipo>.vdf en config/<appid>/ y marca «autosave» en el configset de cada tipo. Guarda lo anterior en
    `bdir` (la primera vez). Devuelve las entradas para el estado (para deshacer)."""
    base = base or carpeta_config()
    appid = str(appid)
    prev = {(e["tipo"], e["clase"]): e for e in (previo or [])}
    out = []
    for tipo in TIPOS:
        contenido = construir(tipo, titulo, botones, raton=raton, plantilla=plantilla).encode("utf-8")
        f = os.path.join(base, appid, "controller_%s.vdf" % tipo)
        cs = os.path.join(base, "configset_controller_%s.vdf" % tipo)
        if not os.path.isfile(cs):
            continue
        e = prev.get((tipo, "layout")) or {"tipo": tipo, "clase": "layout", "ruta": f, "habia": os.path.isfile(f)}
        if e["habia"] and not os.path.exists(os.path.join(bdir, "steaminput", appid, os.path.basename(f))) and not dry_run:
            os.makedirs(os.path.join(bdir, "steaminput", appid), exist_ok=True)
            shutil.copy2(f, os.path.join(bdir, "steaminput", appid, os.path.basename(f)))
        e["sha256"] = _sha(contenido)
        if not dry_run:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            tmp = f + ".gamefix-tmp"
            open(tmp, "wb").write(contenido)
            os.replace(tmp, f)
        out.append(e)
        texto = open(cs, encoding="utf-8").read()
        e2 = prev.get((tipo, "configset")) or {"tipo": tipo, "clase": "configset", "ruta": cs}
        if "antes" not in e2:
            m = _bloque(texto, appid)
            e2["antes"] = m.group(0) if m else None
        nuevo = poner_en_configset(texto, appid)
        if nuevo != texto and not dry_run:
            if not os.path.exists(os.path.join(bdir, "steaminput", os.path.basename(cs))):
                os.makedirs(os.path.join(bdir, "steaminput"), exist_ok=True)
                shutil.copy2(cs, os.path.join(bdir, "steaminput", os.path.basename(cs)))
            tmp = cs + ".gamefix-tmp"
            open(tmp, "w", encoding="utf-8").write(nuevo)
            os.replace(tmp, cs)
        out.append(e2)
    return out


def deshacer(appid, entradas: list, bdir: str, dry_run: bool = False) -> list:
    """Quita lo puesto: el .vdf solo si sigue siendo el nuestro (si no, se respeta), el bloque del configset siempre."""
    appid = str(appid)
    hechos = []
    for e in entradas:
        if e["clase"] == "layout":
            f = e["ruta"]
            if not os.path.isfile(f):
                continue
            if _sha(open(f, "rb").read()) != e["sha256"]:
                hechos.append("conservado (lo cambiaste): " + f)
                continue
            b = os.path.join(bdir, "steaminput", appid, os.path.basename(f))
            if not dry_run:
                if e["habia"] and os.path.isfile(b):
                    shutil.copy2(b, f)
                else:
                    os.remove(f)
            hechos.append(("devuelto: " if e["habia"] else "quitado: ") + f)
        else:
            cs = e["ruta"]
            if not os.path.isfile(cs):
                continue
            t = open(cs, encoding="utf-8").read()
            n = quitar_de_configset(t, appid, e.get("antes"))
            if n != t and not dry_run:
                tmp = cs + ".gamefix-tmp"
                open(tmp, "w", encoding="utf-8").write(n)
                os.replace(tmp, cs)
            hechos.append("configset: " + os.path.basename(cs))
    return hechos
