"""Drilling: the holes a part records, the standard drills, and the hole table, hole check, G-code and Excellon file made from them.

Every hole made by the Hole wizard or a tapped hole leaves a **hole record** on the solid (`holes`), as ports and decals do: where it starts on the face, which way it goes
into the material, its kind (simple, counterbore, countersink, tapped), diameter, depth (0 is through), the thread, the fit, and the distance from its axis to the nearest edge of
the face it was made in (the face's outline and any hole already in it). Booleans and joint poses carry the records along and move them with the part.

A record also lists the **operations** that make the hole, in order: drill, then ream, counterbore, countersink or tap. The table, the check and the G-code all read that list,
so a new kind of hole is a new entry in it and nothing else changes.

The tables are spec packs (`Standard Library/Specs`, with the user's own added from `User Library/Specs`): `drills.json` (the standard drills by system), `hole_fits.json` (clearance
and reamed fits with their tolerance bands and the drill allowance) and `machining.json` (speeds and feeds by material)."""
from __future__ import annotations

import csv
import io
import math

from mtstudio.kernel.geometry_specs import _pack

OPS = ('spot', 'drill', 'ream', 'counterbore', 'countersink', 'tap')


# ---------------------------------------------------------------- the standard drills
def drills():
    """Every standard drill as (system, name, diameter in mm), from the drills pack."""
    return [(system, name, float(mm)) for system, entry in _pack('drills.json').items() for name, mm in (entry.get('drills') or {}).items()]


def nearest_drill(diameter_mm, systems=('metric',)):
    """The standard drill nearest a diameter in the given systems: (system, name, diameter mm, difference mm)."""
    pool = [row for row in drills() if row[0] in systems]
    if not pool:
        raise ValueError(f"No drills in the system(s) {', '.join(systems)}: the drills pack lists {', '.join(_pack('drills.json'))}")
    best = min(pool, key=lambda row: abs(row[2] - diameter_mm))
    return (*best, best[2] - diameter_mm)


def drill_chart():
    """CSV of every standard drill with its diameter in mm and inches."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['system', 'drill', 'diameter_mm', 'diameter_in'])
    for system, name, mm in drills():
        writer.writerow([system, name, f'{mm:.3f}', f'{mm / 25.4:.4f}'])
    return out.getvalue().encode('utf-8')


# ---------------------------------------------------------------- fits and machining data
def fit_info(name, nominal_mm=0.0):
    """The fit named in the hole_fits pack: its kind (clearance or reamed) and, for a reamed fit, the tolerance (micrometres) and the drill allowance (mm) for the size.
    `tolerance` is the width of the band, `lower` and `upper` its ends (micrometres from the nominal size). The ends come from the ISO 286 table (kernel/tolerances.py), so every
    class works at every size up to 500 mm; a band written in the pack goes first. A size past the last band took the last band, which is too tight (audit DM-096)."""
    fits = _pack('hole_fits.json')
    key = str(name or 'normal').strip()
    if key not in fits:
        raise ValueError(f"fit must be one of: {', '.join(fits)}")
    entry = fits[key]
    info = {'name': key, 'kind': entry.get('kind', 'clearance'), 'grade': entry.get('grade', ''), 'tolerance': 0.0, 'allowance': 0.0}
    if info['kind'] == 'reamed':
        from mtstudio.kernel.tolerances import CLASS, iso_286
        bands = sorted((float(upper), values) for upper, values in (entry.get('bands') or {}).items())
        values = next((v for u, v in bands if nominal_mm <= u), None)
        own = {3: 0.1, 6: 0.2, 10: 0.3, 18: 0.4, 30: 0.5, 50: 0.8, 80: 1.0}
        info['allowance'] = float(values[1]) if values else next((left for top, left in own.items() if nominal_mm <= top), 1.5)
        if values:
            info['lower'], info['upper'] = 0.0, float(values[0])
        elif CLASS.match(key) and nominal_mm > 0:
            info['lower'], info['upper'] = (value * 1e6 for value in iso_286(key, nominal_mm / 1000))
        elif not CLASS.match(key):
            raise ValueError(f'fit {key} has no tolerance band for {nominal_mm:g} mm in the hole_fits pack')
        info['tolerance'] = info.get('upper', 0.0) - info.get('lower', 0.0)
    return info


def machining(material):
    """Speeds and feeds for a material name: the first machining pack entry whose name appears in it, else the default."""
    pack = _pack('machining.json')
    text = str(material or '').lower()
    for key, entry in pack.items():
        if key != 'default' and key.lower() in text:
            return {**pack['default'], **entry}
    return dict(pack['default'])


def build_operations(kind, diameter, nominal, fit, depth, thread='', cbore=None, csink=None, point=None, pitch=0.0, spot=None):
    """The operations that make a hole, in order (all lengths in metres): an optional spot drill (its angle in degrees), the drill (a reamed hole is drilled under size), then what
    finishes it."""
    info = fit_info(fit, nominal * 1000) if fit else {'kind': 'clearance', 'allowance': 0.0, 'name': ''}
    angle = float(point) if point and str(point) != 'flat' else None
    if info['kind'] == 'reamed' and kind in ('simple', 'counterbore', 'countersink'):
        ops = [{'op': 'drill', 'diameter': nominal - info['allowance'] / 1000, 'depth': depth, 'point': angle},
               {'op': 'ream', 'diameter': nominal, 'depth': depth, 'tolerance': info['name']}]
    else:
        ops = [{'op': 'drill', 'diameter': diameter, 'depth': depth, 'point': angle}]
    if spot:   # a spot drill of the drill's diameter, a shallow dimple so the drill does not wander
        ops.insert(0, {'op': 'spot', 'diameter': ops[0]['diameter'], 'depth': 0.15 * ops[0]['diameter'], 'angle': float(spot)})
    if kind == 'tapped':
        ops.append({'op': 'tap', 'diameter': nominal, 'depth': depth, 'thread': thread, 'pitch': pitch})
    elif kind == 'counterbore' and cbore:
        ops.append({'op': 'counterbore', 'diameter': cbore[0], 'depth': cbore[1]})
    elif kind == 'counterdrill' and cbore:   # a bigger drill to the counterbore's depth, its point left as the step (PF-006)
        ops.append({'op': 'drill', 'diameter': cbore[0], 'depth': cbore[1], 'point': 118.0})
    elif kind == 'countersink' and csink:
        ops.append({'op': 'countersink', 'diameter': csink, 'depth': 0.0, 'angle': 90.0})
    return ops


# ---------------------------------------------------------------- the hole records
def add_record(result, solid_spec, at, facing=None, **info):
    """Append a hole record to a result solid: the point carried onto the face, the way in, and the distance from the axis to the nearest edge of that face."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_frame import _end_face
    from mtstudio.kernel.geometry_hardware import _hole_start
    from mtstudio.kernel.geometry_kernel import build_shape
    base = build_shape(solid_spec)
    face, normal = _end_face(base, list(at), facing)
    start = _hole_start(face, normal, list(at))
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*start)).Vertex()
    edge_distance = math.inf
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        measure = BRepExtrema_DistShapeShape(vertex, TopoDS.Edge(explorer.Current()))
        if measure.IsDone():
            edge_distance = min(edge_distance, measure.Value())
        explorer.Next()
    direction = [-float(c) for c in normal]
    record = {'position': [float(c) for c in start], 'direction': direction, 'edge': edge_distance if math.isfinite(edge_distance) else 0.0, 'thickness': _thickness(base, start, direction, result.get('holes') or []), **info}
    if record.get('slot'):   # a slot: where its two end centres are, in the world
        slot = dict(record['slot'])
        u = slot_axis(direction, slot['angle'])
        half = (slot['length'] - record['diameter']) / 2
        slot['a'] = [p - c * half for p, c in zip(record['position'], u)]
        slot['b'] = [p + c * half for p, c in zip(record['position'], u)]
        record['slot'] = slot
    from mtstudio.kernel.geometry_exchange_tools import _hole_callout_text
    record['callout'] = _hole_callout_text(record)      # what the 3D view writes beside it (audit DM-145): the words of the STEP file's callout
    result['holes'] = [*(result.get('holes') or []), record]
    return result


def slot_axis(normal, angle):
    """The unit direction a slot runs in, in the plane of the face with this normal: the world X (Y when the face is nearly perpendicular to X) projected onto the face, turned by `angle` radians about the normal."""
    n = [float(c) for c in normal]
    length = math.sqrt(sum(c * c for c in n))
    n = [c / length for c in n]
    ref = [1.0, 0.0, 0.0] if abs(n[0]) < 0.9 else [0.0, 1.0, 0.0]
    d = sum(a * b for a, b in zip(ref, n))
    x = [a - d * b for a, b in zip(ref, n)]
    xl = math.sqrt(sum(c * c for c in x))
    x = [c / xl for c in x]
    y = [n[1] * x[2] - n[2] * x[1], n[2] * x[0] - n[0] * x[2], n[0] * x[1] - n[1] * x[0]]
    return [math.cos(angle) * a + math.sin(angle) * b for a, b in zip(x, y)]


def _in_a_hole(point, holes):
    """True when `point` lies inside the body of one of the recorded holes (its axis, radius and depth; a through hole is taken as long as the part)."""
    for h in holes:
        axis = h.get('direction')
        if not axis:
            continue
        along = sum((p - o) * a for p, o, a in zip(point, h['position'], axis))
        reach = h.get('depth') or h.get('thickness') or 1e3
        across = math.sqrt(max(0.0, sum(((p - o) - along * a) ** 2 for p, o, a in zip(point, h['position'], axis))))
        if -1e-6 <= along <= reach + 1e-6 and across <= _widest(h) / 2 + 1e-6:
            return True
    return False


def _thickness(shape, start, direction, holes=()):
    """How far a drill goes through the part from `start` along `direction` before it leaves it (the real distance, along a tilted axis too), or None when the line finds no exit.
    The drill carries on across a gap only when another recorded hole explains it (a cross hole): a pocket or slot of any other kind ends the part there."""
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    try:
        finder = IntCurvesFace_ShapeIntersector()
        finder.Load(shape, 1e-6)
        finder.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*direction)), 1e-5, 1e3)
        crossings = sorted(finder.WParameter(i) for i in range(1, finder.NbPnt() + 1) if finder.WParameter(i) > 1e-5)
    except Exception:   # a shape the intersector cannot take: the callers fall back to the bounding box
        return None
    if not crossings:
        return None
    end, i = crossings[0], 1
    while i + 1 < len(crossings) and _in_a_hole([c + d * (end + crossings[i]) / 2 for c, d in zip(start, direction)], holes):   # the gap is a recorded cross hole: the drill carries on through the wall beyond
        end, i = crossings[i + 1], i + 2
    return end


# ---------------------------------------------------------------- reading the records
def _parts(meshes):
    rows = []
    for index, mesh in enumerate(meshes):
        holes = mesh.get('holes')
        if holes:
            rows.append((str(mesh.get('label') or mesh.get('output_port') or f'part {index + 1}'), mesh, holes))
    if not rows:
        raise ValueError('The model has no recorded holes: make holes with Drilling > Hole wizard, Tapped hole or a hole series')
    return rows


def _widest(hole):
    return max(hole['diameter'], (hole.get('cbore') or [0.0])[0], hole.get('csink') or 0.0, hole.get('nearSink') or 0.0, hole.get('farSink') or 0.0)


def _operations(hole):
    """The operations of a hole; a record written before operations were kept gets the plain drill."""
    return hole.get('operations') or [{'op': 'drill', 'diameter': hole['diameter'], 'depth': hole.get('depth', 0.0), 'point': None}]


def _drill_of(hole):
    return next(op for op in _operations(hole) if op['op'] == 'drill')


def _drill_for(hole):
    return nearest_drill(_drill_of(hole)['diameter'] * 1000)


def _operations_text(hole):
    parts = []
    for op in _operations(hole):
        d = f"{op['diameter'] * 1000:.3g}"
        parts.append({'drill': f'drill {d}', 'ream': f"ream {d} {op.get('tolerance', '')}".strip(), 'counterbore': f"counterbore {d} x {op.get('depth', 0) * 1000:g}",
                      'countersink': f'countersink {d}', 'tap': f"tap {op.get('thread', '')}".strip(), 'spot': f"spot {d} {op.get('angle', 90):g}"}[op['op']])
    return ' > '.join(parts)


def hole_table(meshes):
    """CSV: every hole of every part with its place (mm), way in, kind, size, diameter, depth, thread, fit, the drill for it, the operations that make it and the nearest inch drill."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['part', 'hole', 'kind', 'size', 'diameter_mm', 'depth_mm', 'x_mm', 'y_mm', 'z_mm', 'direction', 'thread', 'fit', 'metric_drill', 'drill_diff_mm', 'inch_drill', 'operations',
                     'counterbore', 'countersink', 'edge_mm', 'slot_mm'])
    for name, mesh, holes in _parts(meshes):
        for k, h in enumerate(holes, 1):
            metric, inch = _drill_for(h), nearest_drill(_drill_of(h)['diameter'] * 1000, ('number', 'letter', 'fractional'))
            cbore = f"{h['cbore'][0] * 1000:g} x {h['cbore'][1] * 1000:g}" if h.get('cbore') else ''
            csink = f"{h['csink'] * 1000:g}" if h.get('csink') else ''
            fit = h.get('fit') or ''
            writer.writerow([name, k, h['kind'], h.get('size', ''), f"{h['diameter'] * 1000:.3f}", f"{h['depth'] * 1000:g}" if h.get('depth') else 'through', *(f'{c * 1000:.3f}' for c in h['position']),
                             ' '.join(f'{c + 0.0:.3f}' for c in h['direction']), h.get('thread', ''), fit if fit not in ('normal', 'close') else '', metric[1], f'{metric[3]:+.3f}', inch[1],
                             _operations_text(h), cbore, csink, f"{h['edge'] * 1000:.2f}", f"{h['slot']['length'] * 1000:g}" if h.get('slot') else ''])
    return out.getvalue().encode('utf-8')


def _is_sleeve(mesh, hole):
    """Whether the hole is the bore of a round part (a threaded insert, a bush): its thin wall is the part itself, not a hole placed too near an edge."""
    from mtstudio.kernel.geometry_kernel import shape_of
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.gp import gp_Lin, gp_Dir, gp_Pnt
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    if not hole.get('direction') or not mesh.get('build'):
        return False
    line = gp_Lin(gp_Pnt(*hole['position']), gp_Dir(*hole['direction']))
    try:
        walk, outer, corners = TopExp_Explorer(shape_of(mesh), TopAbs_FACE), 0.0, mesh['bounds']
    except (ValueError, KeyError):
        return False
    while walk.More():
        surface = BRepAdaptor_Surface(occ_face(walk.Current()))
        walk.Next()
        if surface.GetType() == GeomAbs_Cylinder:
            cylinder = surface.Cylinder()
            if cylinder.Axis().Direction().IsParallel(line.Direction(), 1e-6) and line.Distance(cylinder.Location()) < 1e-6 and cylinder.Radius() > hole['diameter'] / 2 + 1e-6:
                outer = max(outer, cylinder.Radius())
    if not outer:
        return False
    size = sorted(corners[i + 3] - corners[i] for i in range(3))      # the outside is that round and nothing wider (a flange up to half as wide again)
    return any(abs(a - b) <= 0.02 * a and a <= 3.0 * outer for a, b in zip(size, size[1:]))


def hole_check(meshes):
    """CSV: run, check, status, detail for every hole: edge distance, spacing between holes of a part, depth to diameter, thread engagement of a blind tapped hole, a drill that exists,
    and the allowance a reamer has to take."""
    rows = []
    for name, mesh, holes in _parts(meshes):
        for k, h in enumerate(holes, 1):
            label, d, wide = f'{name} hole {k}', h['diameter'], _widest(h)
            edge = h['edge']
            if edge <= wide / 2 + 1e-4:
                rows.append([label, 'edge', 'fail', f'the {wide * 1000:g} mm hole is {edge * 1000:.1f} mm from the edge: it breaks out'])
            elif edge < 1.5 * wide - 1e-4 and _is_sleeve(mesh, h):
                rows.append([label, 'edge', 'ok', f'the bore of a sleeve with a {(edge - wide / 2) * 1000:.1f} mm wall'])
            elif edge < 1.5 * wide - 1e-4:
                rows.append([label, 'edge', 'warn', f'{edge * 1000:.1f} mm from the nearest edge, under 1.5 x the {wide * 1000:g} mm diameter ({1.5 * wide * 1000:.1f} mm)'])
            else:
                rows.append([label, 'edge', 'ok', f'{edge * 1000:.1f} mm from the nearest edge'])
            thick = h.get('thickness')
            if h.get('depth') and thick and h['depth'] > thick + 1e-4:
                rows.append([label, 'depth', 'fail', f"the hole is {h['depth'] * 1000:g} mm deep but the part is only {thick * 1000:.1f} mm thick there: it breaks through the far side"])
            elif h.get('depth'):
                ratio = h['depth'] / d
                if ratio > 10:
                    rows.append([label, 'depth', 'fail', f'{ratio:.1f} diameters deep: needs a gun drill, not a twist drill'])
                elif ratio > 4:
                    rows.append([label, 'depth', 'warn', f'{ratio:.1f} diameters deep: peck the drill and clear the chips'])
                else:
                    rows.append([label, 'depth', 'ok', f'{ratio:.1f} diameters deep'])
                nominal = h.get('nominal')
                if h['kind'] == 'tapped' and nominal and h['depth'] < 1.5 * nominal:
                    rows.append([label, 'thread', 'warn', f"a blind tapped hole {h['depth'] * 1000:g} mm deep holds under 1.5 x its {nominal * 1000:g} mm diameter of thread"])
            elif thick:
                ratio = thick / d
                rows.append([label, 'depth', 'fail' if ratio > 10 else 'warn' if ratio > 4 else 'ok', f'through {thick * 1000:.1f} mm of material, {ratio:.1f} diameters' + (': needs a gun drill' if ratio > 10 else ': peck the drill' if ratio > 4 else '')])
            drill_op = _drill_of(h)
            drill = nearest_drill(drill_op['diameter'] * 1000)
            if abs(drill[3]) > 0.05:
                rows.append([label, 'drill', 'warn', f"no standard drill for {drill_op['diameter'] * 1000:.2f} mm: nearest {drill[1]} is {drill[3]:+.2f} mm; drill under size and ream or bore"])
            else:
                rows.append([label, 'drill', 'ok', f'{drill[1]} drill'])
            ream = next((op for op in _operations(h) if op['op'] == 'ream'), None)
            if ream:
                left = (ream['diameter'] - drill[2] / 1000) * 1000
                usual = 0.05 <= left <= 1.6
                rows.append([label, 'ream', 'ok' if usual else 'warn', f"{ream.get('tolerance', '')} reamed from the {drill[1]} drill leaves {left:.2f} mm to ream" + ('' if usual else ': outside the usual 0.05 to 1.6 mm')])
            for j, other in enumerate(holes[:k - 1], 1):
                gap = math.dist(h['position'], other['position'])
                if gap < 1e-6:
                    continue
                if gap < (_widest(h) + _widest(other)) / 2 - 1e-6:
                    rows.append([label, 'spacing', 'fail', f'overlaps hole {j}: {gap * 1000:.1f} mm between centres'])
                elif gap < 2 * max(_widest(h), _widest(other)) - 1e-6:
                    rows.append([label, 'spacing', 'warn', f'{gap * 1000:.1f} mm from hole {j}, under two diameters between centres'])
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['hole', 'check', 'status', 'detail'])
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')


# ---------------------------------------------------------------- setups: the part turned so a face is on top
def _frame(axis):
    """An orthonormal frame (e1, e2, axis) with the axis as the new +Z: for +Z it is the world frame. The program X and Y are along e1 and e2."""
    def cross(a, b):
        return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    reference = [0.0, 1.0, 0.0] if abs(axis[1]) < 0.9 else [1.0, 0.0, 0.0]
    e1 = cross(reference, axis)
    norm = math.sqrt(sum(c * c for c in e1))
    e1 = [c / norm for c in e1]
    return e1, cross(axis, e1), list(axis)


def _setups(holes):
    """Group holes by the way they go in: a list of (axis pointing out of the material, [(number, hole), ...]), the top (+Z) first."""
    groups = {}
    for k, h in enumerate(holes, 1):
        key = tuple(round(-c + 0.0, 3) for c in h['direction'])
        groups.setdefault(key, []).append((k, h))
    return sorted(groups.items(), key=lambda item: (item[0] != (0.0, 0.0, 1.0), item[0]))


def _extent_along(bounds, axis):
    corners = [(x, y, z) for x in (bounds[0], bounds[3]) for y in (bounds[1], bounds[4]) for z in (bounds[2], bounds[5])]
    return min(sum(a * c for a, c in zip(axis, corner)) for corner in corners)


def _local(frame, point):
    return [sum(a * b for a, b in zip(axis, point)) for axis in frame]


def _tool_key(op):
    return (OPS.index(op['op']), round(op['diameter'], 6), op.get('thread', ''), op.get('angle', 0.0))


def _tool_name(op):
    d = op['diameter'] * 1000
    return {'spot': f"spot drill {d:.3g} mm {op.get('angle', 90):g} deg", 'drill': f'drill {d:.3g} mm', 'ream': f"reamer {d:.3g} mm {op.get('tolerance', '')}".strip(), 'counterbore': f'counterbore {d:.3g} mm',
            'countersink': f"countersink {d:.3g} mm {op.get('angle', 90):g} deg", 'tap': f"tap {op.get('thread', '')} ({d:.3g} mm)".strip()}[op['op']]


def _spindle_feed(op, data, library):
    """(spindle rpm, feed mm per minute) for an operation: the machining pack by material, the spindle held to the tool's own limit."""
    d = op['diameter'] * 1000
    kind = op['op']
    rate = {'drill': data['drill_speed'], 'ream': data['ream_speed'], 'tap': data['tap_speed']}.get(kind, data['cut_speed'])
    spindle = 1000 * rate / (math.pi * max(d, 0.5))
    if library['max_rpm'] and spindle > library['max_rpm']:
        spindle = library['max_rpm']
    per_rev = data['ream_feed'] if kind == 'ream' else (data['feed_per_rev'] if d <= 8 else data['feed_per_rev_large'] * d)
    if kind == 'tap':
        return spindle, spindle * op.get('pitch', 0) * 1000
    return spindle, spindle * per_rev


def _bottom(hole, op, z, floor):
    """The depth (mm, in the setup's frame) a tool goes to from the hole's top at z: a countersink to its width, a counterbore to its depth, the rest to the hole's depth or through the part
    (its measured thickness, else the bounding box) and 0.3 diameters more."""
    d = op['diameter'] * 1000
    depth = op.get('depth') or 0.0
    if op['op'] == 'countersink':
        return z - max(0.0, (d - hole['diameter'] * 1000) / 2)
    if op['op'] == 'counterbore':
        return z - depth * 1000
    through = (z - hole['thickness'] * 1000) if hole.get('thickness') else floor
    return z - depth * 1000 if depth else through - 0.3 * d


def hole_gcode(meshes):
    """G-code (millimetres, absolute) for the holes of each part, one setup per way the holes go in (the part turned so that face is on top; the program is in that turned frame). One tool
    per operation and size, drills first, then reamers, counterbores, countersinks and taps; G81 (G83 peck over three diameters deep), G85 ream, G82 counterbore and countersink with a dwell,
    G84 tap. Speeds and feeds come from the machining pack for the part's material: check them for your machine."""
    lines = ['(Drilling from the hole records. Speeds and feeds from the machining pack: check them for the machine.)', 'G21 G90 G17 G54']
    for name, mesh, holes in _parts(meshes):
        data = machining(mesh.get('material'))
        bounds = mesh.get('bounds') or [0.0] * 6
        lines.append(f'(PART {name}: {data.get("note", "")})')
        for number, (axis, members) in enumerate(_setups(holes), 1):
            frame = _frame(list(axis))
            if axis != (0.0, 0.0, 1.0):
                lines.append(f'(SETUP {number}: put the face whose outward normal is {axis[0]:.3f} {axis[1]:.3f} {axis[2]:.3f} on top: X along {" ".join(f"{c:.3f}" for c in frame[0])}, '
                             f'Y along {" ".join(f"{c:.3f}" for c in frame[1])}; zero on the part)')
            else:
                lines.append(f'(SETUP {number}: top face up)')
            floor = _extent_along(bounds, axis) * 1000   # the bounding box, used when a hole has no measured thickness
            numbers = _tool_numbers(plan_tools(members))
            plan = {}
            for k, h in members:
                for op in _operations(h):
                    plan.setdefault(_tool_key(op), (op, []))[1].append((k, h, op))
            for key in sorted(plan):
                op, uses = plan[key]
                library = numbers[key]
                d = op['diameter'] * 1000
                kind = op['op']
                spindle, feed = _spindle_feed(op, data, library)
                lines += [f"T{library['number']} M6 ({_tool_name(op)}{'' if library['known'] else ': not in the tool library'})"]
                if library.get('length'):
                    lines.append(f"G43 H{library['offset']} Z10 (tool length {library['length']:g} mm)")
                lines += [f'S{spindle:.0f} M3', 'G0 Z10']
                if library['life'] and len(uses) > library['life']:
                    lines.append(f"(WARNING: {len(uses)} holes with a tool good for {library['life']}: change it part-way)")
                minutes = _cutting_minutes(uses, frame, floor, spindle, feed, op)
                if library['life_minutes'] and minutes > library['life_minutes']:
                    lines.append(f"(WARNING: about {minutes:.1f} minutes of cutting with a tool good for {library['life_minutes']:g}: change it part-way)")
                remaining, cursor = list(uses), (0.0, 0.0)
                while remaining:
                    item = min(remaining, key=lambda m: math.dist(cursor, _local(frame, m[1]['position'])[:2]))
                    remaining.remove(item)
                    k, h, step = item
                    x, y, z = (c * 1000 for c in _local(frame, h['position']))
                    cursor = (x / 1000, y / 1000)
                    bottom = _bottom(h, step, z, floor)
                    note = f"hole {k} {h['kind']} {h.get('size', '')}".strip()
                    if h.get('slot'):
                        note += f" SLOT {h['slot']['length'] * 1000:g} long: only its centre is drilled here, route the slot"
                    if kind == 'tap':
                        cycle = f"G84 F{feed:.0f}"
                    elif kind == 'ream':
                        cycle = f'G85 F{feed:.0f}'
                    elif kind in ('counterbore', 'countersink'):
                        cycle = f"G82 P{library['dwell'] or 0.5:g} F{feed:.0f}"
                    elif (z - bottom) / d > 3:
                        cycle = f"G83 Q{library['peck'] or d:g} F{feed:.0f}"
                    else:
                        cycle = f'G81 F{feed:.0f}'
                    head, _, rest = cycle.partition(' ')
                    lines.append(f'{head} X{x:.3f} Y{y:.3f} Z{bottom:.3f} R{z + 2:.3f} {rest} ({note})')
                lines += ['G80', 'G0 Z50']
    lines += ['M30']
    return (chr(10).join(lines) + chr(10)).encode('utf-8')


def plan_tools(members):
    """{tool key: operation} for the operations of the holes in a setup."""
    plan = {}
    for k, h in members:
        for op in _operations(h):
            plan.setdefault(_tool_key(op), op)
    return plan


def _tool_numbers(plan):
    """The tool number, length offset and length for each tool of a plan: the tool library (`tools.json`: by tool name, with number, offset and length in mm, and optionally `max_rpm`, `peck`
    in mm, `dwell` in seconds, `life_holes` and `life_minutes`) where it lists the tool, the next free number where it does not."""
    library = _pack('tools.json')
    used = {int(entry['number']) for entry in library.values() if isinstance(entry, dict) and entry.get('number')}
    free = iter(n for n in range(1, 1000) if n not in used)
    out = {}
    for key in sorted(plan):
        entry = library.get(_tool_name(plan[key]))
        if isinstance(entry, dict) and entry.get('number'):
            out[key] = {'number': int(entry['number']), 'offset': int(entry.get('offset') or entry['number']), 'length': float(entry.get('length') or 0.0), 'known': True,
                        'max_rpm': float(entry.get('max_rpm') or 0.0), 'peck': float(entry.get('peck') or 0.0), 'dwell': float(entry.get('dwell') or 0.0), 'life': int(entry.get('life_holes') or 0),
                        'life_minutes': float(entry.get('life_minutes') or 0.0)}
        else:
            out[key] = {'number': next(free), 'offset': 0, 'length': 0.0, 'known': False, 'max_rpm': 0.0, 'peck': 0.0, 'dwell': 0.0, 'life': 0, 'life_minutes': 0.0}
    return out


def _cutting_minutes(uses, frame, floor, spindle, feed, op):
    """Minutes a tool spends cutting for all its uses: each hole's depth over the feed (the rapid moves and the dwell are not counted)."""
    if not feed:
        return 0.0
    total = 0.0
    for k, h, step in uses:
        z = _local(frame, h['position'])[2] * 1000
        total += max(0.0, z - _bottom(h, step, z, floor)) / feed
    return total


def hole_tools(meshes):
    """CSV: every tool the drilling needs, with its number and length offset from the tool library (`tools.json` in Specs, by tool name) or a free number when the library does not list it, how
    many holes it makes and how many minutes it cuts (depth over feed), and whether that is past the life the library gives it."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['part', 'setup', 'tool', 'number', 'operation', 'diameter_mm', 'holes', 'in_library', 'length_mm', 'offset', 'max_rpm', 'life_holes', 'minutes', 'life_minutes', 'status'])
    for name, mesh, holes in _parts(meshes):
        data = machining(mesh.get('material'))
        bounds = mesh.get('bounds') or [0.0] * 6
        for number, (axis, members) in enumerate(_setups(holes), 1):
            frame = _frame(list(axis))
            floor = _extent_along(bounds, axis) * 1000
            plan = plan_tools(members)
            numbers = _tool_numbers(plan)
            uses = {}
            for k, h in members:
                for op in _operations(h):
                    uses.setdefault(_tool_key(op), []).append((k, h, op))
            for key in sorted(plan):
                op, info = plan[key], numbers[key]
                spindle, feed = _spindle_feed(op, data, info)
                minutes = _cutting_minutes(uses[key], frame, floor, spindle, feed, op)
                count = len(uses[key])
                problems = []
                if not info['known']:
                    problems.append('not in the tool library')
                if info['life'] and count > info['life']:
                    problems.append(f"change the tool: {count} holes, life {info['life']}")
                if info['life_minutes'] and minutes > info['life_minutes']:
                    problems.append(f"change the tool: {minutes:.1f} minutes, life {info['life_minutes']:g}")
                writer.writerow([name, number, _tool_name(op), info['number'], op['op'], f"{op['diameter'] * 1000:.3f}", count, 'yes' if info['known'] else 'no',
                                 f"{info['length']:g}" if info['length'] else '', info['offset'] or '', f"{info['max_rpm']:g}" if info['max_rpm'] else '', info['life'] or '', f'{minutes:.2f}',
                                 f"{info['life_minutes']:g}" if info['life_minutes'] else '', '; '.join(problems) or 'ok'])
    return out.getvalue().encode('utf-8')


def _safe(text):
    return ''.join(c if c.isalnum() else '_' for c in str(text)).strip('_') or 'part'


def hole_excellon(meshes):
    """Excellon drill files (metric, millimetres) in a zip: one file for each part and each way its holes go in (two when some are plated: _PTH and _NPTH), with the part turned so that face is on top (the same frame as the G-code):
    one tool per drill diameter and every hole as a position."""
    import zipfile
    files = {}
    for name, mesh, holes in _parts(meshes):
        for number, (axis, members) in enumerate(_setups(holes), 1):
            frame = _frame(list(axis))
            kinds = sorted({bool(h.get('plated')) for k, h in members})
            for plated in kinds:   # plated and non-plated holes are drilled and written separately: two files when a setup has both
                tools = {}
                for k, h in members:
                    if bool(h.get('plated')) == plated:
                        tools.setdefault(round(_drill_for(h)[2], 3), []).append(h)
                function = 'Plated,1,2,PTH' if plated else 'NonPlated,1,2,NPTH'
                lines = ['M48', f'; Excellon drill file: part {name}, setup {number}, face normal {axis[0]:.3f} {axis[1]:.3f} {axis[2]:.3f}', f'; #@! TF.FileFunction,{function}', 'METRIC,TZ', 'FMAT,2']
                numbers = {}
                for tool, diameter in enumerate(sorted(tools), 1):
                    numbers[diameter] = tool
                    lines.append(f'T{tool:02d}C{diameter:.3f}')
                lines.append('%')
                for diameter in sorted(tools):
                    lines.append(f'T{numbers[diameter]:02d}')
                    spots = sorted(((round(x, 6), round(y, 6)) for x, y, _ in (_local(frame, h['position']) for h in tools[diameter] if not h.get('slot'))), key=lambda p: (p[1], p[0]))
                    lines += [f'X{x * 1000:.3f}Y{y * 1000:.3f}' for x, y in spots]
                    for h in tools[diameter]:   # a slot is routed: G85 from one end centre to the other
                        if h.get('slot'):
                            (xa, ya, _), (xb, yb, _) = _local(frame, h['slot']['a']), _local(frame, h['slot']['b'])
                            lines.append(f'X{xa * 1000:.3f}Y{ya * 1000:.3f}G85X{xb * 1000:.3f}Y{yb * 1000:.3f}')
                lines.append('M30')
                suffix = ('_PTH' if plated else '_NPTH') if len(kinds) > 1 else ''
                files[f'{_safe(name)}_setup{number}{suffix}.drl'] = (chr(10).join(lines) + chr(10)).encode('utf-8')
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for filename, data in files.items():
            archive.writestr(filename, data)
    return buffer.getvalue()
