"""Copying solids without copying their preview meshes or their build specs.

A solid carries its mesh as two long number lists (`vertices`, `triangles`). They are built once, when the solid is
made, and never changed afterwards, so copies share them. Copying the meshes at every cached lookup, material assignment
and module call took more than half the time of evaluating a bicycle.

Its `build` spec (the recipe the kernel builds it from: an op with its numbers and the specs of the solids it was made
from) is shared the same way. Code that makes a new solid makes a new spec ({**spec, 'x': ...} or a fresh dict around
spec_of(solid)); nothing writes into one it was given. Copying them was 0.4 s of a 4.7 s bicycle edit, since a spec holds
the specs of all its parts. Everything else in a solid is copied as deeply as before.

MT_GUARD_SHARED=1 makes every shared spec read-only (ReadOnlyDict/ReadOnlyList), so a test run shows any code that writes
into one: it raises SharedSpecWritten, and the place is also written to stderr in case the error is swallowed.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy

import os
import sys
import traceback

SHARED_MESH_KEYS = frozenset({'vertices', 'triangles'})
SHARED_SOLID_KEYS = frozenset({'vertices', 'triangles', 'build'})
DEFERRED_MESH = 'mesh_deferred'      # key of a solid made without its preview mesh; the value is the mesh quality it will be made at

_SCALARS = frozenset({str, int, float, bool, type(None)})
GUARD = os.environ.get('MT_GUARD_SHARED') == '1'


def shared_keys(value: dict) -> frozenset:
    """The keys of a dict whose values copies share: a solid's mesh lists and, when it is a kernel record (a solid, surface or shown mesh: a
    build spec beside its bounds, with or without its mesh), its spec. A 'build' key in any other dict is copied as before."""
    if 'build' in value and 'bounds' in value:
        if GUARD:
            value['build'] = read_only(value['build'])
        return SHARED_SOLID_KEYS
    return SHARED_MESH_KEYS


def copy_solid(value):
    if isinstance(value, dict):
        shared = shared_keys(value)
        return {key: item if key in shared or type(item) in _SCALARS else copy_solid(item) for key, item in value.items()}
    if isinstance(value, list):
        return [item if type(item) in _SCALARS else copy_solid(item) for item in value]
    if isinstance(value, tuple):
        return tuple(copy_solid(item) for item in value)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return deepcopy(value)


# While a model is evaluated, solids are made without their preview meshes and only the shown ones are meshed at the end
# (geometry_kernel.native_solid and realize_mesh). Kept here, away from Open CASCADE, so turning it on loads nothing.
DEFER_MESH = ContextVar('defer_mesh', default=False)


# ---------------------------------------------------------------- the guard (MT_GUARD_SHARED=1, for test runs only)
class SharedSpecWritten(TypeError):
    pass


def _refuse(self, *args, **kwargs):
    message = 'a shared build spec was written to (make a new spec instead: {**spec, ...})'
    sys.stderr.write('MT_GUARD_SHARED: ' + message + '\n' + ''.join(traceback.format_stack(limit=8)))
    raise SharedSpecWritten(message)


class ReadOnlyDict(dict):
    __setitem__ = __delitem__ = update = setdefault = pop = popitem = clear = __ior__ = _refuse

    def __reduce__(self):            # pickles (and copies) as a plain dict
        return dict, (dict(self),)

    def __deepcopy__(self, memo):
        from copy import deepcopy
        return deepcopy(dict(self), memo)


class ReadOnlyList(list):
    __setitem__ = __delitem__ = append = extend = insert = pop = remove = sort = reverse = clear = __iadd__ = __imul__ = _refuse

    def __reduce__(self):
        return list, (list(self),)

    def __deepcopy__(self, memo):
        from copy import deepcopy
        return deepcopy(list(self), memo)


def read_only(value):
    if type(value) is ReadOnlyDict or type(value) is ReadOnlyList:
        return value
    if isinstance(value, dict):
        return ReadOnlyDict({key: read_only(item) for key, item in value.items()})
    if isinstance(value, list):
        return ReadOnlyList(read_only(item) for item in value)
    return value


@contextmanager
def mesh_deferral():
    token = DEFER_MESH.set(True)
    try:
        yield
    finally:
        DEFER_MESH.reset(token)
