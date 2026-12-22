import http.server, os, tempfile, threading, time, unittest
from gamefix import paths, progress, sources


class T(unittest.TestCase):
    def setUp(self):
        progress.clear()

    def test_ciclo(self):
        j = progress.start("a.zip", "x", 1000)
        progress.update(j, 250)
        s = progress.snapshot()[0]
        self.assertEqual((s["state"], s["done"], s["progress"]), ("running", 250, 0.25))
        progress.finish(j)
        self.assertEqual(progress.snapshot()[0]["state"], "completed")
        self.assertEqual(progress.snapshot(time.time() + 100), [])       # ya no se enseña

    def test_fallo_visible_mas_tiempo(self):
        j = progress.start("b", "", 0)
        progress.finish(j, "sin red")
        self.assertEqual(len(progress.snapshot(time.time() + 15)), 1)
        self.assertEqual(progress.snapshot(time.time() + 15)[0]["error"], "sin red")
        self.assertEqual(progress.snapshot(time.time() + 30), [])

    def test_velocidad_y_tiempo_restante(self):
        j = progress.start("c", "", 10_000)
        progress.update(j, 0)
        time.sleep(0.9)
        progress.update(j, 4_000)
        s = progress.snapshot()[0]
        self.assertGreater(s["bps"], 1000)
        self.assertIsNotNone(s["eta"])

    def test_sin_total_no_divide(self):
        j = progress.start("d", "", 0)
        progress.update(j, 500)
        s = progress.snapshot()[0]
        self.assertIsNone(s["progress"]); self.assertIsNone(s["eta"])

    def test_tope_de_trabajos(self):
        for i in range(30):
            progress.start("t%d" % i)
        self.assertLessEqual(len(progress.snapshot()), 12)

    def test_download_url_informa(self):
        d = tempfile.mkdtemp(); data = os.urandom(300_000)
        open(os.path.join(d, "f.bin"), "wb").write(data)
        h = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=d, **k))
        threading.Thread(target=h.serve_forever, daemon=True).start()
        old_get = sources._get
        try:
            import urllib.request
            sources._get = lambda url, timeout=20, pinned=False: urllib.request.urlopen(url, timeout=5)
            os.environ["GAMEFIX_TEST_CACHE"] = d
            import hashlib
            want = hashlib.sha256(data).hexdigest()
            dest = sources.url_cache_path("http://127.0.0.1:%d/f.bin" % h.server_address[1])
            if os.path.exists(dest): os.remove(dest)
            r = sources.download_url("http://127.0.0.1:%d/f.bin" % h.server_address[1], want)
            self.assertEqual(r["sha256"], want)
            s = progress.snapshot()[0]
            self.assertEqual((s["state"], s["done"], s["total"]), ("completed", 300_000, 300_000))
            os.remove(dest)
        finally:
            sources._get = old_get; h.shutdown()


if __name__ == "__main__":
    unittest.main()
