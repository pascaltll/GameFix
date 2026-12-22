"""Registro de descargas en curso (en memoria, un solo proceso). El panel lo consulta cada segundo para dibujar la
tarjeta de progreso. No guarda nada en disco ni datos del usuario: solo título, bytes y estado."""
from __future__ import annotations

import threading
import time

_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}
_SEQ = [0]
DONE_S, FAIL_S = 12.0, 20.0        # cuánto sigue visible una descarga terminada / fallida
_MAX = 12


def start(title: str, source: str = "", total: int = 0) -> str:
    with _LOCK:
        _SEQ[0] += 1
        jid = "d%d" % _SEQ[0]
        now = time.time()
        _JOBS[jid] = {"id": jid, "title": str(title)[:80], "source": str(source)[:30], "state": "running", "done": 0,
                      "total": max(0, int(total or 0)), "t0": now, "t": now, "last": (now, 0), "bps": 0.0, "error": ""}
        for k in sorted(_JOBS, key=lambda k: _JOBS[k]["t0"])[:-_MAX]:
            _JOBS.pop(k, None)
        return jid


def update(jid: str, done: int, total: int | None = None) -> None:
    now = time.time()
    with _LOCK:
        j = _JOBS.get(jid)
        if not j:
            return
        j["done"] = int(done)
        if total:
            j["total"] = int(total)
        t0, b0 = j["last"]
        if now - t0 >= 0.8:            # velocidad suavizada: mezcla con la anterior para que no salte
            inst = (done - b0) / (now - t0)
            j["bps"] = inst if not j["bps"] else 0.6 * j["bps"] + 0.4 * inst
            j["last"] = (now, int(done))
        j["t"] = now


def finish(jid: str, error: str = "") -> None:
    with _LOCK:
        j = _JOBS.get(jid)
        if j:
            j["state"] = "failed" if error else "completed"
            j["error"] = str(error)[:120]
            j["t"] = time.time()


def snapshot(now: float | None = None) -> list[dict]:
    """Descargas a mostrar: las activas y las terminadas hace poco. Sin rutas ni nada más que lo dibujable."""
    now = now or time.time()
    out = []
    with _LOCK:
        for j in sorted(_JOBS.values(), key=lambda j: j["t0"]):
            if j["state"] == "running":
                pass
            elif now - j["t"] > (DONE_S if j["state"] == "completed" else FAIL_S):
                continue
            total, done = j["total"], j["done"]
            eta = (total - done) / j["bps"] if j["state"] == "running" and total and j["bps"] > 0 and total >= done else None
            out.append({"id": j["id"], "title": j["title"], "source": j["source"], "state": j["state"], "done": done,
                        "total": total, "progress": (done / total) if total else None, "bps": int(j["bps"]),
                        "eta": None if eta is None else int(eta), "error": j["error"]})
    return out


def clear() -> None:
    with _LOCK:
        _JOBS.clear()
