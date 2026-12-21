import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sys, time, json
sys.dont_write_bytecode = True
from paths import LOOM, MODELS
from pathlib import Path
import pathlib
from kg2_methods import compile_catalog
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
ROOT = MODELS
def catalog(paths=None):
    t=time.time(); c=compile_catalog(ROOT) ; return c, time.time()-t
def evaluate(cat, name, **inputs):
    m = method_class(cat, name)
    types = {r['name']: r['type'] for r in m['method_signature']['value_inputs']}
    rt = ComputeRuntime(cat)
    res = rt.call(m, {k: wrap(v, types[k]) for k, v in inputs.items()}, 'preview')
    return plain(res), rt.trace
