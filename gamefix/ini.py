"""Editar claves de un .ini sin tocar el resto (comentarios, orden, espacios, mayúsculas y finales de línea se conservan).

Muchos .ini de juegos y wrappers (dxwrapper.ini, WidescreenFix.ini…) no son INI estándar: claves repetidas, comentarios con
';' o '#', secciones con espacios. Por eso no se usa configparser: se edita línea a línea.
"""
import re

_SEC = re.compile(r"^\s*\[([^\]]*)\]\s*$")


def _key_re(key: str):
    return re.compile(r"^(\s*)(" + re.escape(key) + r")(\s*=\s*|\s+)(.*?)(\s*)$", re.IGNORECASE)


def _split(text: str):
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl)
    return lines, nl


def get(text: str, section: str, key: str):
    """Valor de `key` en `section` ('' = antes de la primera sección), o None si no está."""
    lines, _ = _split(text)
    cur = ""
    kr = _key_re(key)
    for ln in lines:
        m = _SEC.match(ln)
        if m:
            cur = m.group(1).strip()
            continue
        if cur.lower() == section.lower():
            km = kr.match(ln)
            if km and not ln.lstrip().startswith((";", "#")):
                v = km.group(4)
                for c in (" ;", "\t;", " #", "\t#"):  # comentario al final de la línea
                    if c in v:
                        v = v.split(c, 1)[0]
                return v.strip()
    return None


def set_(text: str, section: str, key: str, value: str) -> str:
    """Pone key=value en la sección (la crea si falta). Respeta el estilo de la línea existente y lo que haya tras el valor."""
    lines, nl = _split(text)
    cur, sec_found, last_in_sec = "", section == "", None
    kr = _key_re(key)
    for i, ln in enumerate(lines):
        m = _SEC.match(ln)
        if m:
            cur = m.group(1).strip()
            if cur.lower() == section.lower():
                sec_found, last_in_sec = True, i
            continue
        if cur.lower() == section.lower():
            if ln.strip():
                last_in_sec = i
            km = kr.match(ln)
            if km and not ln.lstrip().startswith((";", "#")):
                old = km.group(4)
                tail = ""
                for c in (" ;", "\t;", " #", "\t#"):
                    if c in old:
                        tail = c + old.split(c, 1)[1]
                        break
                lines[i] = km.group(1) + km.group(2) + km.group(3) + str(value) + tail
                return nl.join(lines)
    new = "%s=%s" % (key, value)
    if not sec_found:
        while lines and lines[-1] == "":
            lines.pop()
        if lines:
            lines.append("")
        lines += ["[%s]" % section, new, ""]
        return nl.join(lines)
    if last_in_sec is None:  # sección global vacía: arriba del todo
        lines.insert(0, new)
    else:
        lines.insert(last_in_sec + 1, new)
    return nl.join(lines)


def read(path: str) -> str:
    with open(path, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def write(path: str, text: str, like: str | None = None):
    """Escribe con la codificación del original (utf-8 con BOM si lo tenía; si no, cp1252, la de los juegos de Windows)."""
    bom = False
    if like:
        try:
            with open(like, "rb") as fh:
                bom = fh.read(3) == b"\xef\xbb\xbf"
        except OSError:
            pass
    data = text.encode("utf-8-sig" if bom else "cp1252", errors="replace")
    with open(path, "wb") as fh:
        fh.write(data)
