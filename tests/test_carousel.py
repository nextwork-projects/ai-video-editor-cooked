#!/usr/bin/env python3
"""Make carousel on the review page: /carousel/health and /carousel against a fake Carousels app.

    python3 tests/test_carousel.py

No network: both servers run on 127.0.0.1 on free ports, in a temp folder.
"""
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="carousel_test_"))
os.environ["HOME"] = os.environ["AI_EDITOR_HOME"] = str(TMP / "home")   # never Max's real library
sys.path.insert(0, str(ROOT / "plugins" / "ai-editor" / "lib" / "ai_editor"))
import review  # noqa: E402

GOT, OPENED = [], []
review.open_url = OPENED.append   # no carousels:// opened on the test machine


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body):
        b = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self.reply(200, {"ok": True}) if self.path == "/api/health" else self.reply(404, {})

    def do_POST(self):
        assert self.path == "/api/start-video" and self.headers.get("X-Carousels") == "1", (self.path, dict(self.headers))
        GOT.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        if GOT[-1]["slug"] == "bad":
            return self.reply(400, {"error": "no frames"})
        self.reply(200, {"slug": GOT[-1]["slug"], "url": f"carousels://open?c={GOT[-1]['slug']}&v=edit"})


def serve(handler):
    s = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def call(srv, path, body=None):
    url = f"http://127.0.0.1:{srv.server_address[1]}{path}?t=tok"
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def edit(name, files):
    f = TMP / "edits" / name
    (f / "review").mkdir(parents=True)
    for n in files:
        (f / n).write_bytes(b"x")
    d = {"stage": "edit", "round": 2, "name": "My edit", "events": [], "comments": [],
         "video": str(f / "review" / "v-edit2.mp4"), "transcript": str(f / "words.json")}
    (f / "review.json").write_text(json.dumps(d), encoding="utf-8")
    return f, serve(review.make_handler(f, "tok"))


def main():
    fake = serve(Fake)
    os.environ["COOKED_CAROUSELS_URL"] = f"http://127.0.0.1:{fake.server_address[1]}"

    # the clean cut and its words, even with a render on the page (a render has captions burned in)
    f, srv = edit("talk", ["review/v-edit2.mp4", "words.json", "cut.mp4"])
    assert call(srv, "/carousel/health") == (200, {"ok": True})
    code, j = call(srv, "/carousel", {})
    assert code == 200 and j["url"] == "carousels://open?c=talk&v=edit", (code, j)
    assert GOT[-1] == {"video": str((f / "cut.mp4").resolve()), "words": str((f / "words.json").resolve()),
                       "title": "My edit", "slug": "talk", "source": "cooked", "edit": str(f.resolve())}, GOT[-1]
    assert OPENED == ["carousels://open?c=talk&v=edit"], OPENED

    # cut.mp4 and no words.json: null
    f, srv2 = edit("cutonly", ["cut.mp4"])
    assert call(srv2, "/carousel", {})[0] == 200
    assert GOT[-1]["video"] == str((f / "cut.mp4").resolve()) and GOT[-1]["words"] is None and GOT[-1]["slug"] == "cutonly", GOT[-1]

    # the app says no: its error reaches the page
    _, srv3 = edit("bad", ["cut.mp4"])
    assert call(srv3, "/carousel", {}) == (502, {"error": "no frames"})

    # the app is not running: the button hides, and a press says why
    fake.shutdown()
    fake.server_close()
    assert call(srv, "/carousel/health") == (200, {"ok": False})
    code, j = call(srv, "/carousel", {})
    assert code == 503 and j["error"] == "Carousels app is not running.", (code, j)
    assert len(OPENED) == 2
    for s in (srv, srv2, srv3):
        s.shutdown()
    print("test_carousel ok")


if __name__ == "__main__":
    main()
