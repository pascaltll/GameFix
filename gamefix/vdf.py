"""Lector y escritor mínimo del formato KeyValues de Valve (los .vdf de Steam Input). Un nodo es una lista de pares (clave, valor)
donde valor es str o lista; se conserva el orden y las claves repetidas."""


def parse(text: str):
    text = text.lstrip("\ufeff")
    i, n = 0, len(text)

    def tok():
        nonlocal i
        while i < n:
            c = text[i]
            if c in " \t\r\n":
                i += 1
            elif text.startswith("//", i):
                while i < n and text[i] != "\n":
                    i += 1
            else:
                break
        if i >= n:
            return None
        c = text[i]
        if c in "{}":
            i += 1
            return c
        if c == '"':
            i += 1
            out = []
            while i < n and text[i] != '"':
                if text[i] == "\\" and i + 1 < n:
                    out.append({"n": "\n", "t": "\t", "\\": "\\", '"': '"'}.get(text[i + 1], text[i + 1]))
                    i += 2
                else:
                    out.append(text[i])
                    i += 1
            i += 1
            return ("s", "".join(out))
        j = i
        while j < n and text[j] not in ' \t\r\n{}"':
            j += 1
        s = text[i:j]
        i = j
        return ("s", s)

    def block():
        items = []
        while True:
            t = tok()
            if t is None or t == "}":
                return items
            if not isinstance(t, tuple):
                raise ValueError("vdf: se esperaba una clave")
            k = t[1]
            v = tok()
            if v == "{":
                items.append((k, block()))
            elif isinstance(v, tuple):
                items.append((k, v[1]))
            else:
                raise ValueError("vdf: valor inesperado tras «%s»" % k)
    return block()


def dump(items, indent=0) -> str:
    pad = "\t" * indent
    out = []
    for k, v in items:
        if isinstance(v, list):
            out.append('%s"%s"\n%s{\n%s%s}\n' % (pad, k, pad, dump(v, indent + 1), pad))
        else:
            out.append('%s"%s"\t\t"%s"\n' % (pad, k, str(v).replace("\\", "\\\\").replace('"', '\\"')))
    return "".join(out)


def get(items, key, default=None):
    for k, v in items:
        if k == key:
            return v
    return default


def getall(items, key):
    return [v for k, v in items if k == key]
