"""Groove and plug welds (design tools audit WD-002, 2026-12-08: only fillet welds could be modelled).

Groove weld (grooveWeld, Weldments > Groove weld)
    Two plates butted edge to edge, welded in the groove between them: a click on the plates' top face (`face`, on `solid`) gives the side the
    groove opens to, and `path` is the seam along that face. The section is a single-V groove of included `angle` (0: a square groove) over
    `depth` (0: the whole plate, to the face opposite the clicked one), `rootGap` wide at the root, with a cap `reinforcement` high above the face.

Plug weld (plugWeld, Weldments > Plug weld)
    A round hole in the top plate filled with weld metal: a click `at` the hole's centre on the plate's top face, `diameter` across and `depth`
    deep (0: the plate's thickness at the click, to the face opposite it).

Each is its own solid carrying Weld type (groove or plug), Weld size, Weld length and Process, so Weld table lists it by type and Weld check
leaves the fillet leg rules out for it.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_kernel import _routing


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _add(*vectors):
    return [sum(values) for values in zip(*vectors)]


def _mul(k, a):
    return [k * x for x in a]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(a):
    length = math.sqrt(_dot(a, a))
    return [x / length for x in a]


def _thickness_below(solid, click, normal, name):
    """How far the clicked flat face is from the nearest flat face of the same part facing the other way: the plate's thickness there."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from mtstudio.kernel.geometry_kernel import _face_normal, build_shape, spec_of
    best, explorer = None, TopExp_Explorer(build_shape(spec_of(solid)), TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        explorer.Next()
        other = _face_normal(face)
        if other is None or _dot(other, normal) > -0.999:
            continue
        location = BRepAdaptor_Surface(face).Plane().Location()
        gap = _dot(_sub(click, [location.X(), location.Y(), location.Z()]), normal)
        if gap > 1e-7 and (best is None or gap < best):
            best = gap
    if best is None:
        raise ValueError(f'{name}: the part has no flat face opposite the one clicked, so its thickness is unknown: give depth')
    return best


def _finish(solid, raw, kind, size, length):
    from mtstudio.kernel.geometry_frame import _mm
    from mtstudio.kernel.geometry_kernel import op_assign_material
    solid['properties'] = {'Weld type': kind, 'Weld size': f'{_mm(size)} mm', 'Weld length': f'{length * 1000:.1f} mm',
                           'Process': str(raw.get('process') or 'MAG').strip() or 'MAG'}
    material = str(raw.get('material') or '').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def op_groove_weld(raw):
    from mtstudio.kernel.geometry_frame import _clicked_flat_face, _mm
    from mtstudio.kernel.geometry_kernel import _line, _num, native_solid
    start, end = (list(p) for p in _line(raw['path'], 'path'))
    direction = _unit(_sub(end, start))
    click, up, on_plane, _ = _clicked_flat_face(raw['solid'], raw['face'], 'face', 'a groove weld')
    if abs(_dot(direction, up)) > 1e-3:
        raise ValueError('path: the seam must lie along the clicked face (the line rises out of it)')
    shift = _dot(_sub(on_plane, start), up)      # the seam drawn a little off the face: brought onto it
    start, end = _add(start, _mul(shift, up)), _add(end, _mul(shift, up))
    depth = _num(raw.get('depth', 0.0), 'depth', nonnegative=True) or _thickness_below(raw['solid'], click, up, 'face')
    angle = _num(raw.get('angle', math.radians(60.0)), 'angle', nonnegative=True)      # an Angle arrives in radians
    if angle >= math.radians(150):
        raise ValueError('angle: a groove opens less than 150 degrees')
    gap = _num(raw.get('rootGap', 0.0), 'rootGap', nonnegative=True)
    cap = _num(raw.get('reinforcement', 0.0), 'reinforcement', nonnegative=True)
    if angle == 0 and gap == 0:
        raise ValueError('A square groove (angle 0) needs a root gap to fill')
    across = _unit(_cross(direction, up))
    bottom, top = gap / 2, gap / 2 + depth * math.tan(angle / 2)
    points = [_add(start, _mul(-depth, up), _mul(-bottom, across)), _add(start, _mul(-depth, up), _mul(bottom, across)),
              _add(start, _mul(top, across))]
    if cap > 0:
        points.append(_add(start, _mul(cap, up)))
    points.append(_add(start, _mul(-top, across)))
    if bottom == 0:
        points = points[1:]
    loop = [{'kind': 'line', 'a': points[i], 'b': points[(i + 1) % len(points)]} for i in range(len(points))]
    solid = native_solid({'op': 'sketch_extrude', 'loops': [loop], 'normal': direction, 'vector': _sub(end, start)})
    kind = f'groove {round(math.degrees(angle), 3):g} deg V' if angle > 0 else 'groove square'
    solid = _finish(solid, raw, kind, depth, math.dist(start, end))
    solid['properties']['Groove'] = f'{round(math.degrees(angle), 3):g} deg, root gap {_mm(gap)} mm' + (f', cap {_mm(cap)} mm' if cap else '')
    return solid


def op_plug_weld(raw):
    from mtstudio.kernel.geometry_frame import _clicked_flat_face
    from mtstudio.kernel.geometry_kernel import _num, native_solid
    click, up, on_plane, _ = _clicked_flat_face(raw['solid'], raw['at'], 'at', 'a plug weld')
    centre = _add(click, _mul(_dot(_sub(on_plane, click), up), up))      # on the face's plane
    diameter = _num(raw.get('diameter', 0.012), 'diameter', positive=True)
    depth = _num(raw.get('depth', 0.0), 'depth', nonnegative=True) or _thickness_below(raw['solid'], centre, up, 'at')
    solid = native_solid({'op': 'cylinder', 'start': _add(centre, _mul(-depth, up)), 'end': centre, 'radius': diameter / 2})
    return _finish(solid, raw, 'plug', diameter, depth)


KERNEL_OPS = {
    'grooveWeld': ({'path': 'Line', 'solid': 'Solid', 'face': 'Point', 'depth': 'Length', 'angle': 'Angle', 'rootGap': 'Length', 'reinforcement': 'Length',
                    'process': 'String', 'material': 'String'}, {'solid': 'Solid'},
                   _routing('path', 'solid', 'face', 'depth', 'angle', 'rootGap', 'reinforcement', 'process', 'material'), op_groove_weld,
                   'Groove weld between two butted plates: a single-V (or square) section along the seam, the plate thickness deep, with a root gap and cap'),
    'plugWeld': ({'solid': 'Solid', 'at': 'Point', 'diameter': 'Length', 'depth': 'Length', 'process': 'String', 'material': 'String'}, {'solid': 'Solid'},
                 _routing('solid', 'at', 'diameter', 'depth', 'process', 'material'), op_plug_weld,
                 'Plug weld: a round hole through the top plate filled with weld metal, at a click on its face'),
}
