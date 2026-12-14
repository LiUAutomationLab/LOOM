"""Bent tube and pipe: a round tube along a polyline with a bend of one radius at each interior point, and the bend data a tube bender reads.

For each bend the table gives the straight length before it (L, between the previous bend's end and this bend's start), the rotation of its plane about
the tube from the previous bend's (R, signed, 0 for the first) and the bend angle (A), plus the developed length (straights + R * angle at the centre
line). All three are unchanged by moving the tube, so the record lives in the part's `Tube bends` property as text."""
from __future__ import annotations

import math


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _add(a, b):
    return [x + y for x, y in zip(a, b)]


def _mul(k, v):
    return [k * x for x in v]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(v):
    n = math.sqrt(_dot(v, v))
    return [x / n for x in v]


def _angle(a, b):
    """The angle between two unit vectors, accurate near 0 and near pi (acos of a dot product loses it: collinear points gave noise corners)."""
    c = _cross(a, b)
    return math.atan2(math.sqrt(_dot(c, c)), _dot(a, b))


def corner_radii(points, radius):
    """One bend radius per interior corner: `radius` is a number (every corner) or a list with one value per interior corner (a shorter list repeats its last)."""
    corners = max(0, len(points) - 2)
    if isinstance(radius, (list, tuple)):
        values = [float(r) for r in radius]
        if not values:
            raise ValueError('radii needs at least one radius')
        return [values[min(i, len(values) - 1)] for i in range(corners)]
    return [float(radius)] * corners


def layout(points, radius):
    """The tube's centre line: ([('line', a, b) | ('arc', a, mid, b)], bends, end straight), a bend being {'angle', 'length', 'rotation', 'radius'}.
    `radius` is one number for every corner or a list with one radius per interior corner."""
    if len(points) < 2:
        raise ValueError('A tube needs at least two points')
    radii = corner_radii(points, radius)
    dirs, lengths = [], []
    for a, b in zip(points, points[1:]):
        d = _sub(b, a)
        n = math.sqrt(_dot(d, d))
        if n < 1e-9:
            raise ValueError('Two points in a row are the same')
        dirs.append(_mul(1 / n, d))
        lengths.append(n)
    back = [0.0] * len(points)   # how far each interior corner's bend reaches back along each leg
    for i in range(1, len(points) - 1):
        theta = _angle(dirs[i - 1], dirs[i])
        if theta > math.pi - 1e-6:
            raise ValueError('The tube doubles back on itself at a point')
        back[i] = radii[i - 1] * math.tan(theta / 2) if theta > 1e-9 else 0.0
    for i in range(len(dirs)):
        if back[i] + back[i + 1] > lengths[i] + 1e-9:
            raise ValueError(f'The bends at points {i + 1} and {i + 2} overlap: the straight between them is shorter than their reach ({(back[i] + back[i + 1]) * 1000:.1f} mm)')
    pieces, bends = [], []
    cursor = points[0]
    previous_normal = None
    straight = 0.0
    for i in range(1, len(points) - 1):
        theta = _angle(dirs[i - 1], dirs[i])
        if theta <= 1e-9:
            continue
        enter = _sub(points[i], _mul(back[i], dirs[i - 1]))
        leave = _add(points[i], _mul(back[i], dirs[i]))
        pieces.append(('line', cursor, enter))
        straight += math.dist(cursor, enter)
        across = _unit(_sub(dirs[i], _mul(_dot(dirs[i], dirs[i - 1]), dirs[i - 1])))
        radius_here = radii[i - 1]
        centre = _add(enter, _mul(radius_here, across))
        mid = _add(centre, _mul(radius_here, _unit(_sub(_add(enter, leave), _mul(2, centre)))))
        pieces.append(('arc', enter, mid, leave))
        normal = _unit(_cross(dirs[i - 1], dirs[i]))
        rotation = 0.0
        if previous_normal is not None:
            rotation = math.atan2(_dot(_cross(previous_normal, normal), dirs[i - 1]), _dot(previous_normal, normal))
        bends.append({'length': straight, 'rotation': rotation, 'angle': theta, 'radius': radius_here})
        straight = 0.0
        previous_normal = normal
        cursor = leave
    pieces.append(('line', cursor, points[-1]))
    straight += math.dist(cursor, points[-1])
    return pieces, bends, straight


def bent_tube(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, op_assign_material
    points = [list(_point(p, 'points')) for p in raw.get('points') or []]
    diameter = _num(raw['diameter'], 'diameter', positive=True)
    wall = _num(raw.get('wall', 0.0), 'wall', nonnegative=True)
    radii_raw = raw.get('radii') or []
    radius = _num(raw['radius'], 'radius', positive=True)
    radii = [_num(r, 'radii', positive=True) for r in radii_raw] if radii_raw else None
    if wall >= diameter / 2:
        raise ValueError('The wall must be thinner than the tube radius (wall < diameter / 2)')
    if min(radii or [radius]) < diameter / 2:
        raise ValueError(f'The bend radius ({min(radii or [radius]) * 1000:g} mm) is tighter than the tube radius ({diameter * 500:g} mm): the tube would fold on itself')
    pieces, bends, last = layout(points, radii or radius)
    solid = native_solid({'op': 'bent_tube', 'points': points, 'diameter': diameter, 'wall': wall, 'radius': radius, 'radii': radii})
    developed = sum(math.dist(p[1], p[2]) for p in pieces if p[0] == 'line') + sum(b['radius'] * b['angle'] for b in bends)
    rows = [f"{b['length'] * 1000:.2f},{math.degrees(b['rotation']):.2f},{math.degrees(b['angle']):.2f},{b['radius'] * 1000:.2f}" for b in bends]
    name = f'Tube {diameter * 1000:g}' + (f' x {wall * 1000:g}' if wall else '')
    solid['properties'] = {'Stock': name, 'Cut length': f'{developed * 1000:.1f} mm', 'Tube bends': ';'.join(rows), 'Tube end': f'{last * 1000:.2f} mm', 'Bends': str(len(bends))}
    material = str(raw.get('material') or '').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def _make_bent_tube(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt
    pieces, _, _ = layout(s['points'], s.get('radii') or s['radius'])
    spine = BRepBuilderAPI_MakeWire()
    for piece in pieces:
        if piece[0] == 'line':
            if math.dist(piece[1], piece[2]) < 1e-7:   # a bend that starts where the last one ends (or at a port) leaves no straight
                continue
            spine.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*piece[1]), gp_Pnt(*piece[2])).Edge())
        else:
            arc = GC_MakeArcOfCircle(gp_Pnt(*piece[1]), gp_Pnt(*piece[2]), gp_Pnt(*piece[3])).Value()
            spine.Add(BRepBuilderAPI_MakeEdge(arc).Edge())
    first = _unit(_sub(s['points'][1], s['points'][0]))
    origin = gp_Pnt(*s['points'][0])
    outer = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(origin, gp_Dir(*first)), s['diameter'] / 2)).Edge()).Wire()
    face = BRepBuilderAPI_MakeFace(outer)
    if s['wall'] > 0:   # one annulus face (the bore is a circle turned the other way), swept once: no boolean
        inner = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(origin, gp_Dir(*[-c for c in first])), s['diameter'] / 2 - s['wall'])).Edge()).Wire()
        face.Add(inner)
    return BRepOffsetAPI_MakePipe(spine.Wire(), face.Face()).Shape()


def tube_bends(meshes):
    """CSV: one row per bend of every bent tube: the straight before it (length), the rotation of its plane from the last bend's, the bend angle and the
    radius, in millimetres and degrees, then the straight at the end, and the developed (cut) length of each tube."""
    import csv
    import io
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['part', 'bend', 'length_mm', 'rotation_deg', 'angle_deg', 'radius_mm', 'developed_mm'])
    found = False
    for index, mesh in enumerate(meshes):
        props = mesh.get('properties') or {}
        if 'Tube bends' not in props:
            continue
        found = True
        part = str(mesh.get('label') or mesh.get('output_port') or f'tube {index + 1}')
        rows = [row.split(',') for row in props['Tube bends'].split(';') if row]
        for number, row in enumerate(rows, 1):
            writer.writerow([part, number, *row, props.get('Cut length', '').replace(' mm', '') if number == len(rows) else ''])
        writer.writerow([part, 'end', props.get('Tube end', '').replace(' mm', ''), '', '', '', ''])
    if not found:
        raise ValueError('The model has no bent tubes: add Weldments > Bent tube')
    return out.getvalue().encode('utf-8')
