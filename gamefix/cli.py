"""gamefix — parches y arreglos de juegos de Steam con un toque (app de QAM Rail).

  gamefix lista                     recetas y estado de cada juego
  gamefix aplicar <id> [--prueba]   aplica un parche (con --prueba solo dice lo que haría)
  gamefix deshacer <id> [--prueba]  devuelve los archivos originales
  gamefix aplicar-pendientes        aplica todos los parches de juegos instalados que falten
  gamefix --qam-status              una línea JSON para QAM Rail
"""
import json
import sys

from . import __version__, engine, paths, sources

LABEL = {"no_instalado": "juego no instalado", "sin_aplicar": "sin aplicar", "ya_puesto": "ya puesto a mano («aplicar» lo adopta sin copiar nada)", "aplicado": "aplicado",
         "modificado": "aplicado, pero con archivos cambiados"}


def _rows():
    rs = engine.load_recipes()
    return rs, [engine.status(r) for r in rs.values()]


def cmd_lista(_args):
    _rs, rows = _rows()
    if not rows:
        print("No hay recetas.")
        return 0
    for s in rows:
        extra = " (fuera de la biblioteca de Steam)" if s["installed"] and not s["in_steam"] else ""
        print("%-28s %-22s %s%s" % (s["id"], s["game"], LABEL.get(s["state"], s["state"]), extra))
    return 0


def _report(rep: dict, verbo: str):
    pre = "[prueba] " if rep.get("dry_run") else ""
    for k, txt in (("copied", "copiado"), ("same", "ya igual"), ("backed_up", "original guardado"),
                   ("restored", "original devuelto"), ("removed", "quitado"), ("kept_changed", "cambiado por ti: se deja"),
                   ("missing_backup", "FALTA la copia del original")):
        for p in rep.get(k, []):
            print("  %s%-24s %s" % (pre, txt, p))
    for c in rep.get("ini_changes", []):
        print("  %s%-24s %s [%s] %s: %s → %s" % (pre, "ajuste .ini", c["file"], c["section"], c["key"], c["old"], c["new"]))
    for c in rep.get("patch_changes", []):
        print("  %s%-24s %s @%s: %s → %s" % (pre, "parche binario", c["file"], c["offset"], c["old"], c["new"]))
    for c in rep.get("patch_same", []):
        print("  %s%-24s %s" % (pre, "parche ya puesto", c))
    for c in rep.get("patch_reverted", []):
        print("  %s%-24s %s" % (pre, "bytes devueltos", c))
    for c in rep.get("ini_same", []):
        print("  %s%-24s %s" % (pre, "ajuste ya puesto", c))
    for p in rep.get("ini_reverted", []):
        print("  %s%-24s %s" % (pre, "claves devueltas", p))
    if rep.get("launch_options"):
        print("  Opciones de lanzamiento (ponlas en Steam › Propiedades, o aplica desde el panel de GameFix): %s" % rep["launch_options"])
    if rep.get("launch_set"):
        print("  Opciones de lanzamiento anteriores (vuelve a ponerlas en Steam si las cambió GameFix): %r" % rep.get("launch_restore", ""))
    print(pre + verbo)


def _one(args, fn, verbo):
    if not args:
        print("Falta el id de la receta (mira «gamefix lista»).", file=sys.stderr)
        return 2
    rs = engine.load_recipes()
    r = rs.get(args[0])
    if not r:
        print("No existe la receta «%s»." % args[0], file=sys.stderr)
        return 2
    try:
        rep = fn(r, dry_run="--prueba" in args)
    except (engine.FixError, sources.SourceError) as e:
        paths.log("error", args[0], e)
        print("No se pudo: %s" % e, file=sys.stderr)
        return 1
    _report(rep, ("Así quedaría %s." % r["game"]) if rep.get("dry_run") else verbo % r["game"])
    return 0


def cmd_aplicar(args):
    return _one(args, engine.apply, "Listo: parche aplicado en %s.")


def cmd_deshacer(args):
    return _one(args, engine.undo, "Listo: %s vuelve a su estado original.")


def cmd_pendientes(_args):
    rs, rows = _rows()
    rc = 0
    pend = [s for s in rows if s["state"] == "sin_aplicar"]
    if not pend:
        print("No hay parches pendientes.")
    for s in pend:
        print("== %s" % s["game"])
        rc = max(rc, cmd_aplicar([s["id"]]))
    return rc


def qam_status():
    try:
        _rs, rows = _rows()
    except Exception as e:  # noqa: BLE001 — QAM necesita siempre una línea JSON
        print(json.dumps({"version": __version__, "error": str(e)}))
        return 0
    pend = [s for s in rows if s["state"] == "sin_aplicar"]
    mod = [s for s in rows if s["state"] == "modificado"]
    notices = []
    if pend:
        notices.append({"id": "pendientes", "title": "%d parche(s) sin aplicar" % len(pend),
                        "text": ", ".join(s["game"] for s in pend[:4]), "level": "info", "action": "aplicar-pendientes"})
    if mod:
        notices.append({"id": "modificados", "title": "%d juego(s) con el parche cambiado" % len(mod),
                        "text": ", ".join(s["game"] for s in mod[:4]) + " (¿una actualización de Steam?)", "level": "aviso"})
    print(json.dumps({"version": __version__, "running": False, "notices": notices[:3],
                      "fixes": [{k: s.get(k) for k in ("id", "game", "state")} for s in rows]}, ensure_ascii=False))
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "ayuda"):
        print(__doc__.strip())
        return 0
    if argv[0] == "--qam-status":
        return qam_status()
    if argv[0] in ("--version", "version"):
        print(__version__)
        return 0
    cmds = {"lista": cmd_lista, "list": cmd_lista, "aplicar": cmd_aplicar, "apply": cmd_aplicar,
            "deshacer": cmd_deshacer, "undo": cmd_deshacer, "aplicar-pendientes": cmd_pendientes}
    fn = cmds.get(argv[0])
    if not fn:
        print("Orden desconocida: %s\n\n%s" % (argv[0], __doc__.strip()), file=sys.stderr)
        return 2
    paths.log("orden", " ".join(argv))
    return fn(argv[1:])


if __name__ == "__main__":
    sys.exit(main())
