"""File-backed MT Studio. No databases, model services or external importers."""
from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from kg2_methods import compile_catalog, parse_mt
from mt_class_extraction import extract_class
from mt_composite_recipe import instantiate_composite
from mt_source_document import content_hash, read_source
from studio_library import library_inventory, library_source, source_path
from studio_library_workspace import evaluate_library_workspace
from studio_source_editing import SOURCE_LOCK, authored_workspace, project_source, save_source

ROOT = Path(__file__).resolve().parent


def create_file(root: Path, relative: str, source: str) -> dict:
    root = root.resolve()
    requested = Path(relative)
    path = (root / requested).resolve()
    if not relative or requested.is_absolute() or requested.drive or not path.is_relative_to(root) or path.suffix != '.mt':
        raise ValueError('Choose a relative .mt path inside the library')
    record = parse_mt(path, root, source=source)
    if path.stem != record['name']:
        raise ValueError('The filename must match the MT class name')
    with SOURCE_LOCK:
        if path.exists(): raise ValueError('That MT file already exists; no file was overwritten')
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('x', encoding='utf-8', newline='') as handle: handle.write(source)
        try:
            workspace = authored_workspace(root, relative)
            if workspace['entry'].get('parse_error'): raise ValueError(workspace['entry']['parse_error'])
            if workspace.get('compilation_error'): raise ValueError(workspace['compilation_error'])
            if workspace['catalog']['problems']: raise ValueError('; '.join(workspace['catalog']['problems']))
            return workspace
        except Exception:
            if path.is_file() and content_hash(read_source(path)) == content_hash(source): path.unlink()
            raise


def extract_and_save(root: Path, payload: dict) -> dict:
    with SOURCE_LOCK:
        origin = source_path(root, payload['source_path'])
        expected_hash = payload['content_hash']
        if content_hash(read_source(origin)) != expected_hash:
            raise ValueError('The MT file changed on disk. Reload or reconcile it before extracting.')
        catalog = compile_catalog(root)
        catalog['catalog_revision_id'] = 0
        result = extract_class(root, payload, catalog)
        created = create_file(root, result['source_path'], result['source'])
        new_path = source_path(root, result['source_path'])
        try:
            result['recipe']['catalog_revision_id'] = 0
            projected = project_source(root, {**payload, 'geometry': result['geometry'],
                                              'recipe': result['recipe'], 'catalog': created['catalog']})
            if projected.get('compilation_error'):
                raise ValueError(projected['compilation_error'])
            workspace = save_source(root, payload['source_path'], projected['source'], expected_hash,
                                    node_positions=payload.get('node_positions'))
        except Exception:
            if content_hash(read_source(origin)) == expected_hash and new_path.is_file() and content_hash(read_source(new_path)) == content_hash(result['source']):
                new_path.unlink()
            raise
        return {'source_path': result['source_path'], 'root_object_id': result['root_object_id'],
                'input_ports': result['input_ports'], 'output_ports': result['output_ports'],
                'workspace': workspace}


class StudioHandler(BaseHTTPRequestHandler):
    library_root = ROOT / 'model_library'
    static_root = ROOT / 'ui' / 'dist'

    def json_response(self, value, status=HTTPStatus.OK):
        body = json.dumps(value, allow_nan=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get('Content-Length', '0'))
        if length < 0 or length > 2_000_000: raise ValueError('Request must be at most 2 MB')
        def invalid_constant(value): raise ValueError('JSON values must be finite')
        value = json.loads(self.rfile.read(length), parse_constant=invalid_constant)
        if not isinstance(value, dict): raise ValueError('Request must be a JSON object')
        return value

    def do_GET(self):
        route = urlparse(self.path)
        try:
            if route.path == '/api/library':
                self.json_response({'entries': library_inventory(self.library_root)})
            elif route.path in {'/api/library/source', '/api/library/workspace'}:
                relative = parse_qs(route.query).get('path', [''])[0]
                result = library_source(self.library_root, relative) if route.path.endswith('/source') else authored_workspace(self.library_root, relative)
                self.json_response(result)
            elif route.path.startswith('/api/'):
                self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)
            else:
                self.serve_static(route.path)
        except (ValueError, KeyError, OSError) as error:
            self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)

    def do_POST(self):
        route = urlparse(self.path).path
        allowed = {'/api/library/edit', '/api/library/project', '/api/library/save', '/api/library/evaluate',
                   '/api/library/create', '/api/library/classes/extract', '/api/model/expand-composite'}
        if route not in allowed:
            self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)
            return
        try:
            payload = self.read_json()
            if route == '/api/library/edit':
                result = authored_workspace(self.library_root, payload['source_path'], payload['source'])
                if result.get('compilation_error'): raise ValueError(result['compilation_error'])
            elif route == '/api/library/project':
                result = project_source(self.library_root, payload)
            elif route == '/api/library/save':
                result = save_source(self.library_root, payload['source_path'], payload['source'], payload['content_hash'], node_positions=payload.get('node_positions'))
            elif route == '/api/library/evaluate':
                result = evaluate_library_workspace(self.library_root, payload)
            elif route == '/api/library/create':
                result = create_file(self.library_root, payload['source_path'], payload['source'])
            elif route == '/api/library/classes/extract':
                result = extract_and_save(self.library_root, payload)
            else:
                catalog = compile_catalog(self.library_root)
                catalog['catalog_revision_id'] = 0
                result = {'recipe': instantiate_composite(payload['geometry'], payload['recipe'], catalog, payload['method_instance_id'], self.library_root)}
            self.json_response(result)
        except (ValueError, KeyError, OSError) as error:
            self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)

    def do_PUT(self):
        self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)

    do_DELETE = do_PUT

    def serve_static(self, route):
        root = self.static_root.resolve()
        path = (root / (unquote(route).lstrip('/') or 'index.html')).resolve()
        if not path.is_relative_to(root):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if not path.is_file(): path = root / 'index.html'
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, 'Build the UI first')
            return
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header('Content-Type', mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=3031)
    parser.add_argument('--static', type=Path, default=ROOT / 'ui' / 'dist')
    parser.add_argument('--library-root', type=Path, default=ROOT / 'model_library')
    args = parser.parse_args()
    StudioHandler.library_root = args.library_root.resolve()
    StudioHandler.static_root = args.static.resolve()
    print(f'MT-only Studio running at http://{args.host}:{args.port}', flush=True)
    ThreadingHTTPServer((args.host, args.port), StudioHandler).serve_forever()


if __name__ == '__main__': main()
