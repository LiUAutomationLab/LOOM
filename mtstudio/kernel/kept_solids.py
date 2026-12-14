"""Meshed primitives kept on disk beside the kernel's built solids, so a restarted server reads them back instead of building them.

The extrusions, cylinders, spheres, lofts and faces made straight from their numbers (geometry_extrusion, geometry_curves_solids,
geometry_backend, geometry_surfaces_curves) were kept only in memory (lru_cache). The kernel's own solids were already on disk
(geometry_kernel._solid_cached), so after a restart a Bicycle read its booleans and moves back from disk but built and meshed its
244 extrusions and 594 cylinders again with Open CASCADE: 6.6 s of the first evaluation.

Each of these meshes with fixed settings (not the display quality), so its arguments decide it completely; the store is filed under the
version of the kernel code (content_version('kernel')), so changing how any of them is built starts a new folder. The arguments are
tuples of numbers and flags, whose repr is exact. What is stored is the plain result dict (mesh lists, bounds, volume), the same
value the builder returns; an error is raised again each time, never stored.

The store and its naming are solid_store.remembered's, which the cylinder, sphere and extrusion call themselves (written in another session at
the same time as this): this decorator is that call for the builders that take their arguments as they are (loft, planar and patch faces).
Both on one builder stored everything twice under the same name."""
from __future__ import annotations

from functools import wraps


def kept_on_disk(kind: str):
    """Decorate a builder whose result depends only on its (hashable, number-only) arguments: read it from the solid store first,
    and write what it builds there. Place it under the @lru_cache, so memory is still asked first."""
    def decorate(build):
        @wraps(build)
        def kept(*args, **options):
            from mtstudio.kernel.solid_store import remembered
            key = (args, sorted(options.items())) if options else args
            return remembered(kind, key, lambda: build(*args, **options))
        kept.built = build      # the builder itself, for tests that compare the stored value with a fresh one
        return kept
    return decorate
