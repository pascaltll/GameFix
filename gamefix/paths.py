"""Rutas (XDG, fuera de la carpeta del programa: QAM la sustituye entera al actualizar), configuración y registro."""
import json
import os
import time

APP = "gamefix"


def _xdg(var, default):
    return os.path.join(os.environ.get(var) or os.path.expanduser(default), APP)


def config_dir():
    return _xdg("XDG_CONFIG_HOME", "~/.config")


def data_dir():
    return _xdg("XDG_DATA_HOME", "~/.local/share")


def state_dir():
    return _xdg("XDG_STATE_HOME", "~/.local/state")


def cache_dir():
    return _xdg("XDG_CACHE_HOME", "~/.cache")


def backups_dir():
    return os.path.join(data_dir(), "backups")


def plugin_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def recipes_dirs():
    """Recetas incluidas en el programa + las del usuario (las del usuario ganan si comparten id)."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [os.path.join(here, "recipes"), os.path.join(config_dir(), "recipes")]


DEFAULT_CONFIG = {
    # Carpetas donde buscar los .zip de parches locales (los que no se pueden descargar de GitHub).
    "mods_dirs": ["~/Nextcloud/Emulation/ISO/Mods", "~/.local/share/gamefix/mods"],
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(os.path.join(config_dir(), "config.json"), encoding="utf-8") as fh:
            user = json.load(fh)
        if isinstance(user, dict):
            cfg.update(user)
    except (OSError, ValueError):
        pass
    return cfg


def log(*parts):
    """Registro siempre (gamefix.log en el estado XDG); nunca rompe por no poder escribir."""
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(p) for p in parts)
    try:
        os.makedirs(state_dir(), exist_ok=True)
        p = os.path.join(state_dir(), "gamefix.log")
        if os.path.exists(p) and os.path.getsize(p) > 1_000_000:
            os.replace(p, p + ".old")
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def set_config(key: str, value) -> None:
    """Cambia una sola clave del config.json del usuario (sin copiar los valores por defecto al archivo)."""
    p = os.path.join(config_dir(), "config.json")
    try:
        with open(p, encoding="utf-8") as fh:
            user = json.load(fh)
        if not isinstance(user, dict):
            user = {}
    except (OSError, ValueError):
        user = {}
    user[key] = value
    os.makedirs(config_dir(), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(user, fh, ensure_ascii=False, indent=2)
    os.replace(p + ".tmp", p)
