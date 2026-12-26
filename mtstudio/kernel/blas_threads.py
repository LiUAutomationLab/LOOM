"""Small numpy solves on one OpenBLAS thread.

OpenBLAS starts as many threads as the PC has cores for every matrix call. For the small systems the kernel solves (a few hundred rows)
that costs far more than it saves, most of all on a busy PC: the chess knight's SubD smoothing made twelve SVDs of 432 x 576 that took
1.5-3 s each on 20 threads and 0.05-0.1 s on one (speed audit SPD-025, 2026-12-19: SubDFromOutline 22-38 s -> 3 s). The answer is the
same to rounding (the knight's poles agree to 1e-17 m, its volume to 13 digits).

    with one_thread():
        u, s, v = np.linalg.svd(matrix)

The thread count is the whole process's, so it is put back when the last caller leaves. Without numpy's OpenBLAS it does nothing."""
from __future__ import annotations

import contextlib
import threading

_lock = threading.Lock()
_inside = 0
_saved = None
_calls = None       # (set, get) of numpy's OpenBLAS, False when not found


def _find():
    global _calls
    if _calls is None:
        _calls = False
        try:
            import ctypes
            import glob
            import os
            import numpy
            folder = os.path.dirname(os.path.dirname(numpy.__file__))
            for path in glob.glob(os.path.join(folder, 'numpy.libs', '*openblas*')) + glob.glob(os.path.join(os.path.dirname(numpy.__file__), '.libs', '*openblas*')):
                lib = ctypes.CDLL(path)
                for set_name, get_name in (('scipy_openblas_set_num_threads64_', 'scipy_openblas_get_num_threads64_'),
                                           ('openblas_set_num_threads64_', 'openblas_get_num_threads64_'),
                                           ('openblas_set_num_threads', 'openblas_get_num_threads')):
                    if hasattr(lib, set_name) and hasattr(lib, get_name):
                        setter, getter = getattr(lib, set_name), getattr(lib, get_name)
                        setter.argtypes, setter.restype, getter.restype = [ctypes.c_int], None, ctypes.c_int
                        _calls = (setter, getter)
                        return _calls
        except Exception:
            _calls = False
    return _calls


@contextlib.contextmanager
def one_thread():
    global _inside, _saved
    calls = _find()
    if not calls:
        yield
        return
    with _lock:
        if _inside == 0:
            _saved = calls[1]()
            calls[0](1)
        _inside += 1
    try:
        yield
    finally:
        with _lock:
            _inside -= 1
            if _inside == 0 and _saved:
                calls[0](_saved)
