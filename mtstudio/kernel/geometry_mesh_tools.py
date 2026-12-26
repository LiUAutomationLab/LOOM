"""Mesh tools, as the mesh workspaces of other CAD programs: a solid tessellated into a mesh, meshes combined (union, difference,
intersection), reduced (simplified to a tolerance), smoothed (Taubin, so the shape does not shrink), remeshed to an even edge length, and cut
by a plane with the cut capped. They work on the mesh values InsertMesh gives and on each other's results; ConvertMesh makes a solid of any
closed one. Booleans, simplification, remeshing and the plane cut use manifold3d (exact on closed meshes); smoothing is done here.

A mesh value keeps a recipe (`surface_spec`) that rebuilds its triangles: a mesh file (geometry_mesh_import), a solid tessellated
({'kind': 'mesh_solid'}) or one of these tools applied to other recipes ({'kind': 'mesh_op'}); recipes are rebuilt once and remembered.
"""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np

COMBINE = ('union', 'difference', 'intersection')


def mesh_of(recipe):
    """(vertices, triangles) of a mesh recipe, as lists."""
    vertices, triangles = _mesh_cached(json.dumps(recipe, sort_keys=True))
    return [list(v) for v in vertices], [list(t) for t in triangles]


@lru_cache(maxsize=64)
def _mesh_cached(key):
    recipe = json.loads(key)
    kind = recipe.get('kind')
    if kind == 'mesh_file':
        from mtstudio.kernel.geometry_mesh_import import _mesh_of
        vertices, triangles = _mesh_of(recipe)
        return tuple(map(tuple, vertices)), tuple(map(tuple, triangles))
    if kind == 'mesh_solid':
        from mtstudio.kernel.geometry_kernel import build_shape
        from mtstudio.kernel.geometry_mesh import solid_mesh
        result = solid_mesh(build_shape(recipe['solid']), deflection=recipe['deflection'], angular=recipe['angular'])
        vertices, triangles = _welded(np.asarray(result['vertices'], float), np.asarray(result['triangles'], int))
        return tuple(map(tuple, vertices.tolist())), tuple(map(tuple, triangles.tolist()))
    if kind == 'mesh_op':
        inputs = [mesh_of(r) for r in recipe['inputs']]
        if recipe['op'] not in OPERATIONS:      # the scan tools add theirs (geometry_scan_tools)
            from mtstudio.kernel import geometry_scan_tools  # noqa: F401
        vertices, triangles = OPERATIONS[recipe['op']](inputs, recipe)
        return tuple(map(tuple, np.asarray(vertices, float).tolist())), tuple(map(tuple, np.asarray(triangles, int).tolist()))
    raise ValueError(f'Not a mesh: {kind!r}')


def _welded(vertices, triangles, tolerance=1e-9):
    """Vertices at the same place merged (a tessellation gives each face its own), unused ones dropped, degenerate triangles removed."""
    keys = np.round(vertices / max(tolerance, 1e-12)).astype(np.int64)
    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.reshape(-1)
    merged = vertices[first]
    tris = inverse[triangles]
    keep = (tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])
    return merged, tris[keep]


def _manifold(mesh):
    import manifold3d as m
    vertices, triangles = mesh
    welded = _welded(np.asarray(vertices, float), np.asarray(triangles, int))
    shape = m.Manifold(m.Mesh(vert_properties=np.asarray(welded[0], np.float32), tri_verts=np.asarray(welded[1], np.uint32)))
    if shape.status() != m.Error.NoError:
        raise ValueError('This mesh is not closed and manifold (every edge shared by two triangles), which combine, reduce, remesh and plane cut need')
    return shape


def _back(shape):
    out = shape.to_mesh()
    vertices, triangles = np.asarray(out.vert_properties)[:, :3].astype(float), np.asarray(out.tri_verts).astype(int)
    if len(triangles) == 0:
        raise ValueError('The result is empty')
    return vertices, triangles


def _combine(inputs, recipe):
    import manifold3d as m
    first, *rest = [_manifold(mesh) for mesh in inputs]
    for other in rest:
        first = {'union': first + other, 'difference': first - other, 'intersection': first ^ other}[recipe['how']]
    return _back(first)


def _reduce(inputs, recipe):
    return _back(_manifold(inputs[0]).simplify(recipe['tolerance']))


def _remesh(inputs, recipe):
    return _back(_manifold(inputs[0]).refine_to_length(recipe['length']))


def _plane_cut(inputs, recipe):
    normal, origin = np.asarray(recipe['normal'], float), np.asarray(recipe['origin'], float)
    normal = normal / np.linalg.norm(normal)
    return _back(_manifold(inputs[0]).trim_by_plane(tuple(normal), float(np.dot(normal, origin))))


def _smooth(inputs, recipe):
    """Taubin smoothing: a shrink step (lambda) then an inflate step (mu) per pass, so noise goes and the volume stays; open edges stay put."""
    vertices, triangles = _welded(np.asarray(inputs[0][0], float), np.asarray(inputs[0][1], int))
    n = len(vertices)
    neighbours = [set() for _ in range(n)]
    edge_count = {}
    for a, b, c in triangles:
        for p, q in ((a, b), (b, c), (c, a)):
            neighbours[p].add(q)
            neighbours[q].add(p)
            key = (min(p, q), max(p, q))
            edge_count[key] = edge_count.get(key, 0) + 1
    fixed = np.zeros(n, bool)
    for (p, q), count in edge_count.items():
        if count == 1:
            fixed[p] = fixed[q] = True
    rows = [list(s) for s in neighbours]
    lam, mu = recipe['strength'], -recipe['strength'] - 0.03
    v = vertices.copy()
    for _ in range(recipe['passes']):
        for factor in (lam, mu):
            mean = np.array([v[r].mean(axis=0) if r else v[i] for i, r in enumerate(rows)])
            step = (mean - v) * factor
            step[fixed] = 0
            v = v + step
    return v, triangles


from mtstudio.kernel.geometry_surface_recipes import kind as _kind


@_kind('mesh_solid')
def _mesh_solid_shape(recipe):
    from mtstudio.kernel.geometry_mesh_import import mesh_shell
    return mesh_shell(*mesh_of(recipe))


@_kind('mesh_op')
def _mesh_op_shape(recipe):
    from mtstudio.kernel.geometry_mesh_import import mesh_shell
    return mesh_shell(*mesh_of(recipe))


OPERATIONS = {'combine': _combine, 'reduce': _reduce, 'remesh': _remesh, 'planeCut': _plane_cut, 'smooth': _smooth}


# ---------------------------------------------------------------- operations
def _recipe(value, what):
    spec = (value or {}).get('surface_spec') if isinstance(value, dict) else None
    if not isinstance(spec, dict) or spec.get('kind') not in ('mesh_file', 'mesh_solid', 'mesh_op'):
        raise ValueError(f'{what} works on a mesh: InsertMesh, MeshFromSolid or another mesh tool gives one')
    return spec


def _value(recipe):
    from mtstudio.kernel.geometry_mesh_import import mesh_value
    vertices, triangles = mesh_of(recipe)
    value = mesh_value(vertices, triangles, recipe)
    value['representation'] = 'mesh' if recipe.get('kind') != 'mesh_file' else value['representation']
    return {'surface': value}


def op_mesh_from_solid(raw):
    from mtstudio.kernel.geometry_kernel import _num, spec_of
    size = _num(raw.get('size') or 0.001, 'size', positive=True)
    angle = _num(raw.get('angle') or 0.35, 'angle', positive=True)
    return _value({'kind': 'mesh_solid', 'solid': spec_of(raw['solid']), 'deflection': size, 'angular': angle})


def op_mesh_combine(raw):
    how = str(raw.get('how') or 'union').strip().lower()
    if how not in COMBINE:
        raise ValueError(f"how must be one of: {', '.join(COMBINE)}")
    meshes = [raw.get('target'), *(raw.get('tools') or [])]
    if isinstance(raw.get('tool'), dict):
        meshes.insert(1, raw['tool'])
    if len(meshes) < 2:
        raise ValueError('Combine needs a target mesh and at least one tool mesh')
    return _value({'kind': 'mesh_op', 'op': 'combine', 'how': how, 'inputs': [_recipe(mesh, 'Mesh combine') for mesh in meshes]})


def op_mesh_reduce(raw):
    from mtstudio.kernel.geometry_kernel import _num
    return _value({'kind': 'mesh_op', 'op': 'reduce', 'tolerance': _num(raw['tolerance'], 'tolerance', positive=True),
                   'inputs': [_recipe(raw['mesh'], 'Mesh reduce')]})


def op_mesh_remesh(raw):
    from mtstudio.kernel.geometry_kernel import _num
    return _value({'kind': 'mesh_op', 'op': 'remesh', 'length': _num(raw['length'], 'length', positive=True), 'inputs': [_recipe(raw['mesh'], 'Remesh')]})


def op_mesh_smooth(raw):
    from mtstudio.kernel.geometry_kernel import _num
    passes = int(round(_num(raw.get('passes') or 10, 'passes', positive=True)))
    strength = _num(raw.get('strength') or 0.5, 'strength', positive=True)
    if strength > 1:
        raise ValueError('strength is 0 to 1')
    return _value({'kind': 'mesh_op', 'op': 'smooth', 'passes': passes, 'strength': strength, 'inputs': [_recipe(raw['mesh'], 'Mesh smooth')]})


def op_mesh_plane_cut(raw):
    plane = raw['plane']
    normal = [float(c) for c in plane['normal']]
    if str(raw.get('keep') or 'above').strip().lower() == 'below':
        normal = [-c for c in normal]
    return _value({'kind': 'mesh_op', 'op': 'planeCut', 'normal': normal, 'origin': [float(c) for c in plane['origin']],
                   'inputs': [_recipe(raw['mesh'], 'Mesh plane cut')]})
