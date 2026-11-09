"""Read-only wing/rib evaluation and transport timings, independent of the browser.

Run before/after changes with --output output/wing-preview-before.json, etc.
Native imports and the unchanged wing are warmed; MT call reuse is disabled so
the comparison measures new rib geometry rather than an already cached result.
"""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import time
import statistics
from unittest.mock import patch

from mt_call_cache import reuse_calls
from studio_configuration import parameter_default_span
from studio_source_editing import authored_workspace
from studio_transport import shared_workspace

ROOT = Path(__file__).resolve().parent
MODEL = 'User Library/SplineWing/WingWithRibsScripted.mt'


def measure(count, deferred=True):
    source = (ROOT / 'model_library' / MODEL).read_text(encoding='utf8')
    _, start, end = parameter_default_span(source, 'ribCount')
    source = source[:start] + 'default ' + str(count) + source[end:]
    import geometry_mesh
    import geometry_plane_clip
    from mt_compute import ComputeRuntime
    original_init=ComputeRuntime.__init__
    def initialize(runtime,*args,**kwargs):
        return original_init(runtime,*args,**{**kwargs,'defer_solid_previews':deferred})
    functions = {}
    def timed(function, name):
        def run(*args, **kwargs):
            started = time.perf_counter()
            try:
                return function(*args, **kwargs)
            finally:
                row = functions.setdefault(name, {'calls': 0, 'inclusive_seconds': 0})
                row['calls'] += 1
                row['inclusive_seconds'] += time.perf_counter() - started
        return run
    start_time = time.perf_counter()
    with ExitStack() as stack, reuse_calls(False):
        stack.enter_context(patch.object(ComputeRuntime,'__init__',initialize))
        for module, names in [(geometry_mesh, ['solid_mesh', 'tessellate_solid', 'materialize_solid']),
                              (geometry_plane_clip, ['clip_solid_by_plane'])]:
            for name in names:
                if hasattr(module, name):
                    stack.enter_context(patch.object(module, name, timed(getattr(module, name), module.__name__ + ':' + name)))
        result = authored_workspace(ROOT / 'model_library', MODEL, source)
    elapsed = time.perf_counter() - start_time
    if result.get('evaluation_error') or result.get('compilation_error'):
        raise ValueError(result.get('evaluation_error') or result['compilation_error'])
    start_time = time.perf_counter()
    payload = json.dumps(shared_workspace(result), separators=(',', ':')).encode('utf8')
    transport_time = time.perf_counter() - start_time
    meshes = result['wireframe']['meshes']
    return {'rib_count': count, 'mode': 'deferred' if deferred else 'eager', 'evaluation_seconds': elapsed,
            'transport_encoding_seconds': transport_time, 'response_bytes': len(payload),
            'mesh_count': len(meshes), 'triangles': sum(len(m['triangles']) for m in meshes),
            'geometry_functions': functions,
            'solids': [{'id': m['id'], **{key: m[key] for key in ['volume', 'area', 'bounds', 'face_count']}}
                       for m in meshes]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--counts', nargs='+', type=int, default=[6, 12])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--compare', action='store_true', help='Alternate eager reference and deferred evaluation of identical MT')
    parser.add_argument('--repeat', type=int, default=1)
    args = parser.parse_args()
    with reuse_calls(False):
        authored_workspace(ROOT / 'model_library', 'User Library/SplineWing/SplineWing.mt')
    rows = []
    for count in args.counts:
        for trial in range(args.repeat):
            for deferred in ([False,True] if trial%2==0 else [True,False]) if args.compare else [True]:
                row = measure(count,deferred)
                rows.append(row)
                print(json.dumps({key: value for key, value in row.items() if key != 'solids'}), flush=True)
    medians=[{'rib_count':count,'mode':mode,
              'evaluation_seconds':statistics.median(r['evaluation_seconds'] for r in rows if r['rib_count']==count and r['mode']==mode)}
             for count in args.counts for mode in sorted({r['mode'] for r in rows})]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({'conditions': 'Warm native imports/wing; no MT call reuse; inclusive function timings overlap; browser not measured',
                                     'medians':medians,'cases': rows}, indent=2), encoding='utf8')
