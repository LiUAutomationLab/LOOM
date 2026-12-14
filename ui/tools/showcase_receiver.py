"""A local-only receiver for bakeShowcase.js: the browser posts a picture (or the index) and this writes it into ui/public/thumbs or ui/public/showcase."""
import base64, os, re
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'public')
for d in ('thumbs', 'showcase'):
    os.makedirs(os.path.join(ROOT, d), exist_ok=True)

class Handler(BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')

    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.end_headers()

    def do_GET(self):   # serves bakeShowcase.js, so it can be loaded with one line instead of pasted
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bakeShowcase.js')
        if self.path.split('?')[0] != '/bakeShowcase.js' or not os.path.exists(script):
            self.send_response(404); self._cors(); self.end_headers(); return
        data = open(script, 'rb').read()
        self.send_response(200); self._cors(); self.send_header('Content-Type', 'text/javascript'); self.end_headers(); self.wfile.write(data)

    def do_POST(self):
        query = parse_qs(urlparse(self.path).query)
        name = re.sub(r'[^A-Za-z0-9_-]', '', query.get('name', [''])[0])
        folder = query.get('dir', ['thumbs'])[0]
        body = self.rfile.read(int(self.headers.get('Content-Length', 0))).decode('utf-8', 'ignore')
        if folder not in ('thumbs', 'showcase') or not name:
            self.send_response(400); self._cors(); self.end_headers(); return
        if query.get('kind', [''])[0] == 'json':
            data = body.encode('utf-8'); target = os.path.join(ROOT, folder, name + '.json')
        else:
            match = re.match(r'data:image/jpeg;base64,(.+)$', body)
            if not match:
                self.send_response(400); self._cors(); self.end_headers(); return
            data = base64.b64decode(match.group(1)); target = os.path.join(ROOT, folder, name + '.jpg')
        with open(target, 'wb') as handle:
            handle.write(data)
        self.send_response(200); self._cors(); self.end_headers(); self.wfile.write(str(len(data)).encode())

    def log_message(self, *args):
        pass

HTTPServer(('127.0.0.1', 3091), Handler).serve_forever()
