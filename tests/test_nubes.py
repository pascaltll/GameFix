"""Nubes con un servidor WebDAV de verdad (rclone serve webdav en 127.0.0.1): crear, subir, traer, quitar."""
import os
import socket
import subprocess
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gamefix import clouds, paths  # noqa: E402

pytestmark = pytest.mark.skipif(not clouds.rclone(), reason="sin rclone")


def _port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture
def dav(tmp_path, monkeypatch):
    for v in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
        monkeypatch.setenv(v, str(tmp_path / v.lower()))
    srv = tmp_path / "servidor"
    srv.mkdir()
    port = _port()
    p = subprocess.Popen([clouds.rclone(), "serve", "webdav", str(srv), "--addr", "127.0.0.1:%d" % port, "--user", "u", "--pass", "clave"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    yield {"url": "http://127.0.0.1:%d" % port, "srv": srv, "tmp": tmp_path}
    p.terminate()


def test_webdav_completo(dav):
    r = clouds.create("webdav", "casa", {"url": dav["url"], "user": "u", "pass": "clave"})
    assert r["ok"], r
    conf = open(clouds.conf_path()).read()
    assert "clave" not in conf  # ofuscada
    assert oct(os.stat(clouds.conf_path()).st_mode & 0o777) == "0o600"
    assert clouds.enabled() == ["casa"]
    z = dav["tmp"] / "20261204-010101-manual.zip"
    z.write_bytes(b"zip")
    assert clouds.upload_file(str(z), "12100")["casa"]["ok"]
    assert (dav["srv"] / "GameFix" / "partidas" / "12100" / z.name).read_bytes() == b"zip"
    local = dav["tmp"] / "local"
    assert clouds.sync_down("casa", str(local))["ok"]
    assert (local / "12100" / z.name).exists()
    rs = clouds.remotes()
    assert rs[0]["name"] == "casa" and rs[0]["enabled"] and rs[0]["last"]["ok"]
    assert "clave" not in open(os.path.join(paths.state_dir(), "gamefix.log")).read() if os.path.exists(os.path.join(paths.state_dir(), "gamefix.log")) else True
    clouds.delete("casa")
    assert clouds.remotes() == [] and clouds.enabled() == []


def test_contrasena_mala(dav):
    r = clouds.create("webdav", "mal", {"url": dav["url"], "user": "u", "pass": "otra"})
    assert not r["ok"] and "No conecta" in r["msg"]
    assert clouds.enabled() == []


def test_nombres():
    assert clouds.valid_name("gdrive_1") and not clouds.valid_name("a b") and not clouds.valid_name("../x")


def test_salida_de_authorize():
    import base64
    import json
    tok = {"access_token": "a", "token_type": "Bearer", "refresh_token": "r", "expiry": "2026-12-04T03:00:00Z"}
    plain = "x\nPaste the following into your remote machine --->\n%s\n<---End paste\n" % json.dumps(tok)
    assert json.loads(clouds.parse_authorize_output(plain))["refresh_token"] == "r"
    blob = base64.urlsafe_b64encode(json.dumps({"token": json.dumps(tok)}).encode()).decode().rstrip("=")
    assert json.loads(clouds.parse_authorize_output("--->\n%s\n<---End paste" % blob))["access_token"] == "a"
    assert clouds.parse_authorize_output("Error: algo") is None
    assert clouds._blob({"scope": "drive.file"}) == base64.urlsafe_b64encode(b'{"scope":"drive.file"}').decode().rstrip("=")


def test_client_id_propio_se_valida(monkeypatch):
    monkeypatch.setattr(clouds, "remotes", lambda: [])
    monkeypatch.setattr(clouds, "rclone", lambda: "/bin/false")
    for bad in ({"client_id": "x", "client_secret": "GOCSPX-abcdefghij"}, {"client_id": "1-a.apps.googleusercontent.com", "client_secret": "no"}):
        with pytest.raises(clouds.CloudError):
            clouds.oauth_start("drive", "gdrive", bad)
    with pytest.raises(clouds.CloudError):
        clouds.oauth_start("onedrive", "od", {"client_id": "1-a.apps.googleusercontent.com", "client_secret": "GOCSPX-abcdefghij"})
    assert clouds.oauth_pending() == {} or clouds.oauth_pending().get("job")


def test_unidad_de_onedrive():
    seen = {}

    def fetch(url, headers):
        seen.update(url=url, auth=headers["Authorization"])
        return {"id": "ABC123!x", "driveType": "personal"}
    assert clouds.onedrive_drive('{"access_token":"t"}', fetch) == {"drive_id": "ABC123!x", "drive_type": "personal"}
    assert seen == {"url": "https://graph.microsoft.com/v1.0/me/drive", "auth": "Bearer t"}
    with pytest.raises(ValueError):
        clouds.onedrive_drive('{"access_token":"t"}', lambda u, h: {"id": "a b; rm", "driveType": "personal"})
