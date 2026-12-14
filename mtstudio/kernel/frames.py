"""Named coordinate systems on parts (audit PF-038): building the frame record, finding one on the model's bodies, and expressing points,
directions and inertia in it. The record is a port: {'name', 'position', 'direction' (Z), 'xDirection' (X), 'kind': 'csys'}."""
from __future__ import annotations

import math

FRAME_KINDS = ('csys', 'joint')      # a joint origin with an X direction is a full frame too


def _unit(v, what):
    size = math.sqrt(sum(c * c for c in v))
    if size <= 1e-12:
        raise ValueError(f'The {what} of a coordinate system is (0, 0, 0)')
    return [float(c) / size for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def frame_record(name, position, z, x, kind='csys'):
    """The port record of a frame: Z as given, X made square to it (an X along Z is an error), Y follows."""
    z = _unit(z, 'Z axis')
    x = [a - b * _dot(x, z) for a, b in zip(x, z)]
    if math.sqrt(_dot(x, x)) <= 1e-9:
        raise ValueError('The X axis of a coordinate system must not lie along its Z axis')
    x = _unit(x, 'X axis')
    return {'name': name, 'position': [float(c) for c in position], 'direction': z, 'xDirection': x, 'size': 0.0, 'kind': kind, 'standard': '', 'stub': 0.0}


def axes(record):
    """(origin, [X, Y, Z]) of a frame record."""
    z = _unit(record['direction'], 'Z axis')
    x = record.get('xDirection')
    if not x:
        raise ValueError(f"{record.get('name')!r} has no X direction, so it is not a full coordinate system")
    x = _unit(x, 'X axis')
    return list(record['position']), [x, _cross(z, x), z]


def frames_of(meshes):
    """Every named frame on the model's bodies: {name: record}. The first body that carries a name wins."""
    found = {}
    for mesh in meshes or []:
        for port in (mesh.get('ports') if isinstance(mesh, dict) else None) or []:
            if port.get('kind') in FRAME_KINDS and port.get('xDirection') and port.get('name') not in found:
                found[port['name']] = port
    return found


def frame_named(meshes, name):
    found = frames_of(meshes)
    if name in found:
        return found[name]
    known = ', '.join(sorted(found)) or 'none (add one with Coordinate system)'
    raise ValueError(f'The model has no coordinate system called {name!r}. Its coordinate systems: {known}')


def point_in(record, point):
    origin, (x, y, z) = axes(record)
    d = [p - o for p, o in zip(point, origin)]
    return [_dot(d, x), _dot(d, y), _dot(d, z)]


def vector_in(record, vector):
    _, (x, y, z) = axes(record)
    return [_dot(vector, x), _dot(vector, y), _dot(vector, z)]


def inertia_in(record, matrix, mass, centre):
    """An inertia matrix about the centre of mass (world axes) as about the frame's origin along its axes: parallel axes, then turned."""
    origin, rows = axes(record)
    d = [c - o for c, o in zip(centre, origin)]
    square = _dot(d, d)
    shifted = [[matrix[r][c] + mass * ((square if r == c else 0.0) - d[r] * d[c]) for c in range(3)] for r in range(3)]
    return [[sum(rows[i][r] * shifted[r][c] * rows[j][c] for r in range(3) for c in range(3)) for j in range(3)] for i in range(3)]


def trsf_to(record):
    """The Open CASCADE transformation that carries world coordinates into the frame's (the frame becomes the world origin and axes)."""
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
    origin, (x, _y, z) = axes(record)
    trsf = gp_Trsf()
    trsf.SetTransformation(gp_Ax3(gp_Pnt(*origin), gp_Dir(*z), gp_Dir(*x)))
    return trsf


def shapes_in(shapes, record):
    """[(mesh, shape)] carried into the frame's coordinates (the export's `frame` option): the frame's origin and axes become the file's."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    trsf = trsf_to(record)
    return [(mesh, BRepBuilderAPI_Transform(shape, trsf, True).Shape()) for mesh, shape in shapes]
