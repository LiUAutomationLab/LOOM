"""Measure local MT roof evaluation and lossless preview transport; no geometry laws."""
import gzip
import json
from pathlib import Path
import time

from mt_call_cache import clear, reuse_calls, cache_info
from mt_source_document import patch_parameters
from studio_source_editing import authored_workspace
from studio_transport import shared_workspace

ROOT = Path(__file__).resolve().parent
LIBRARY = ROOT / 'model_library'
MODEL = 'User Library/SaddleRoof/SaddleRoof.mt'


def measure(divisions):
    source = patch_parameters((LIBRARY / MODEL).read_text(encoding='utf8'), [
        {'source_symbol': 'uDivisions', 'default_value': divisions},
        {'source_symbol': 'vDivisions', 'default_value': divisions}])
    clear()
    rows = []
    previous = None
    for mode in ['cold_call_reuse', 'warm_call_reuse']:
        start = time.perf_counter()
        with reuse_calls():
            workspace = authored_workspace(LIBRARY, MODEL, source)
        elapsed = time.perf_counter() - start
        if workspace['compilation_error'] or workspace.get('evaluation_error') or workspace['warnings']:
            raise ValueError(str(workspace['warnings']))
        wire = workspace['wireframe']
        if previous is not None and previous != wire:
            raise ValueError('Call reuse changed native geometry or trace')
        previous = wire
        start = time.perf_counter()
        shared = json.dumps(shared_workspace(workspace), separators=(',', ':')).encode('utf8')
        packed = gzip.compress(shared)
        rows.append({'mode': mode, 'workspace_seconds': elapsed,
                     'sharing_and_gzip_seconds': time.perf_counter() - start,
                     'shared_json_bytes': len(shared), 'gzip_bytes': len(packed),
                     'source_request_bytes': len(json.dumps({'source_path': MODEL, 'source': source}).encode('utf8')),
                     'native_results': len(wire['meshes']),
                     'native_solids': sum('volume' in m for m in wire['meshes']),
                     'preview_vertices': sum(len(m['vertices']) for m in wire['meshes']),
                     'preview_triangles': sum(len(m['triangles']) for m in wire['meshes']),
                     'call_stats': workspace.get('evaluation_stats', []), 'reuse_cache': cache_info()})
    return {'u_divisions': divisions, 'v_divisions': divisions, 'runs': rows}


if __name__ == '__main__':
    report = {'basis': 'Local Python/Open CASCADE run; not end-to-end UI latency or a Rhino speed comparison.',
              'native_geometry_and_trace_identical_on_reuse': True, 'cases': [measure(4), measure(8)]}
    (ROOT / 'output/saddle-roof-performance.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    print(json.dumps(report, indent=2))
