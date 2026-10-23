# %% Serve only generated teaching assets on loopback
"""The Python/JSON/browser boundary; rendering lives in viewer.js."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import html
import json
import shutil
import threading
import uuid


class LocalViewer:
    def __init__(self, teaching_root):
        root = Path(teaching_root)
        three = root / "node_modules" / "three"
        if not (three / "build" / "three.module.js").is_file():
            raise RuntimeError("Run npm.cmd ci in the teaching folder first")
        self.root = root / "generated" / "viewers" / uuid.uuid4().hex
        vendor = self.root / "vendor"
        vendor.mkdir(parents=True)
        for name in ("three.module.js", "three.core.js"):
            shutil.copy2(three / "build" / name, vendor / name)
        shutil.copy2(three / "examples" / "jsm" / "controls" / "OrbitControls.js", vendor / "OrbitControls.js")
        self.script = (root / "core" / "viewer.js").read_text(encoding="utf-8")
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(self.root)))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"
        self.closed = False


# %% Serialize evaluated models, not Python objects or executable source expressions
    def show(self, wireframe, title="Teaching model", alternatives=()):
        if self.closed:
            raise RuntimeError("Create a new LocalViewer after closing it")
        folder = self.root / uuid.uuid4().hex
        folder.mkdir()
        models = [{"title": title, "wireframe": wireframe}, *alternatives]
        (folder / "models.json").write_text(json.dumps(models, allow_nan=False), encoding="utf-8")
        (folder / "viewer.js").write_text(self.script, encoding="utf-8")
        page = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>__TITLE__</title>
<style>
body{margin:0;background:#f7f9f9;color:#203c36;font:14px system-ui,sans-serif}
header,footer{padding:12px 16px} h1{font-size:19px;margin:0 0 8px}
p{margin:5px 0} #scene{height:410px;width:100%} canvas{display:block;touch-action:none}
button{float:right} select,button{padding:5px} footer{overflow-wrap:anywhere;border-top:1px solid #ccd}
</style>
<script type="importmap">{"imports":{"three":"/vendor/three.module.js"}}</script>
</head><body><header><button id="stop">Stop viewer</button><h1>__TITLE__</h1>
<select id="models" aria-label="Choose evaluated model"></select><p id="status">Loading…</p>
<p>Drag: orbit · scroll: zoom · right-drag: pan · click: select · Ctrl/Cmd-click: toggle</p>
<p>Model Z is up. Axis colours: red = model X; green = model Z; blue = −model Y.</p>
</header><div id="scene" aria-label="Interactive teaching wireframe"></div>
<footer>Selected IDs: <span id="selection">No selection</span></footer>
<script type="module" src="./viewer.js"></script></body></html>"""
        (folder / "index.html").write_text(page.replace("__TITLE__", html.escape(title)), encoding="utf-8")
        return f"{self.base_url}/{folder.name}/index.html"

    def close(self):
        if not self.closed:
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(timeout=2)
            self.closed = True
