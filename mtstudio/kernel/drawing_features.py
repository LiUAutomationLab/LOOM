"""What a part drawing must say: the features of a solid and the quantities that size and place them (MT_DRAWINGS.md §5).

Every evaluated solid keeps its exact build spec (`mesh['build']`): the kernel operations with their evaluated
values, in metres. This module walks that tree (applying transforms) and turns it into features with model
coordinates. A feature lists what the redraw test needs shown on the sheet:

- `coords`: coordinates along the model axes (x, y, z) that must be dimensioned from the datums;
- `holes`, `circles`, `arcs`: round features, with centre, axis and size;
- `notes`: things a note states (sheet thickness, bend radius, fillets);
- `unchecked`: operations this module does not understand; the redraw report names them instead of passing them.

The datums are the part's left, front and bottom faces (smallest x, y and z), so a coordinate's dimension is
its distance from the datum along its axis (ISO 129-1 baseline dimensioning).
"""
import math

AXES = {'x': (1.0, 0.0, 0.0), 'y': (0.0, 1.0, 0.0), 'z': (0.0, 0.0, 1.0)}
TOL = 1e-7   # metres: coordinates closer than this are the same


def _sub(a, b):
    return tuple(p - q for p, q in zip(a, b))


def _dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def _norm(a):
    length = math.sqrt(_dot(a, a))
    return tuple(c / length for c in a) if length > 1e-15 else (0.0, 0.0, 0.0)


# A face tilted no more than this off a principal direction is a mould draft (0.5 to 3 deg), stated in a note, not an inclined
# face that needs a view of its own: a drafted cup asked for views of its ribs and walls, and a table of points for every curved edge of them
DRAFT_LIMIT_DEG = 5.0


def is_draft(normal):
    """True when `normal` is within DRAFT_LIMIT_DEG of a model axis: the face is drafted, not inclined."""
    d = _norm(normal)
    return max(abs(c) for c in d) >= math.cos(math.radians(DRAFT_LIMIT_DEG))


def axis_of(direction):
    """'x', 'y' or 'z' when the direction lies along a model axis, else None."""
    d = _norm(direction)
    for name, unit in AXES.items():
        if abs(abs(_dot(d, unit)) - 1.0) < 1e-6:
            return name
    return None


class _Frame:
    """The transform applied to a sub-tree (an Open CASCADE gp_Trsf), or the identity."""

    def __init__(self, trsf=None):
        self.trsf = trsf

    def point(self, p):
        if self.trsf is None:
            return tuple(float(c) for c in p)
        from OCP.gp import gp_Pnt
        q = gp_Pnt(*p).Transformed(self.trsf)
        return (q.X(), q.Y(), q.Z())

    def vector(self, v):
        if self.trsf is None:
            return tuple(float(c) for c in v)
        from OCP.gp import gp_Vec
        q = gp_Vec(*v).Transformed(self.trsf)
        return (q.X(), q.Y(), q.Z())

    def then(self, spec):
        from mtstudio.kernel.geometry_kernel import _trsf_of
        inner = _trsf_of(spec)
        return _Frame(inner if self.trsf is None else self.trsf.Multiplied(inner))


def _feature(kind, label, **fields):
    return {'kind': kind, 'label': label, 'coords': [], 'holes': [], 'circles': [], 'arcs': [], 'diameters': [], 'notes': [], 'unchecked': [], 'tables': [],
            **fields}


def _box_coords(feature, corner, size):
    centre = [c + s / 2 for c, s in zip(corner, size)]
    for axis, index in (('x', 0), ('y', 1), ('z', 2)):
        for value in (corner[index], corner[index] + size[index]):
            point = list(centre)
            point[index] = value                 # a point on the face, so a section can be cut through the feature
            feature['coords'].append({'axis': axis, 'value': value, 'point': tuple(point)})


def _points_coords(feature, points):
    """Every distinct coordinate of the points along each axis, with a point at that coordinate (for extension lines)."""
    for axis, index in (('x', 0), ('y', 1), ('z', 2)):
        seen = []
        for p in points:
            if all(abs(p[index] - other) > TOL for other in seen):
                seen.append(p[index])
                feature['coords'].append({'axis': axis, 'value': p[index], 'point': tuple(p)})


def _teeth(points, axis):
    """A note for a toothed outline (a sprocket, a gear, a toothed pulley): 'Toothed outline: 50 teeth, tip Ø206.8, root Ø194.2', or ''
    for any other profile. Teeth are the dips of the radius round the outline's centre, equally spaced, at least six of them."""
    if len(points) < 18:
        return ''
    centre = tuple(sum(p[k] for p in points) / len(points) for k in range(3))
    radial = []
    for p in points:
        v = _sub(p, centre)
        along = _dot(v, axis)
        radial.append(math.sqrt(max(_dot(v, v) - along * along, 0.0)))
    tip, root = max(radial), min(radial)
    if tip <= 0 or (tip - root) < 0.02 * tip:
        return ''
    middle = (tip + root) / 2
    n = len(radial)
    dips = sum(1 for k in range(n) if radial[k] < middle <= radial[k - 1])      # entries into a valley, going round the outline
    if dips < 6 or n % dips:            # every tooth drawn with the same number of corners
        return ''
    return f'Toothed outline: {dips} teeth, tip Ø{2 * tip * 1000:.1f}, root Ø{2 * root * 1000:.1f}.'


def _walk(spec, frame, out, counter, sign=1):
    """Append the features of `spec` to `out`; `sign` is -1 inside the tool of a difference (material removed)."""
    op = spec.get('op')
    counter[op] = counter.get(op, 0) + 1
    label = f'{op} {counter[op]}'
    if op == 'boolean':
        kind = spec.get('kind')
        _walk(spec['a'], frame, out, counter, sign)
        if kind == 'difference':
            tool = spec['b']
            if tool.get('op') == 'cylinder':
                start, end = frame.point(tool['start']), frame.point(tool['end'])
                through, depth = _through(spec['a'], tool)
                out.append(_feature('hole', f'hole {sum(1 for f in out if f["kind"] == "hole") + 1}', start=start, end=end,
                                    radius=tool['radius'], axis=_norm(_sub(end, start)), spec=tool, through=through, depth=depth))
            else:
                _walk(tool, frame, out, counter, -1)
        else:
            _walk(spec['b'], frame, out, counter, sign)
        return
    if op == 'transform':
        if spec.get('kind') in ('translate', 'rotate', 'frame', 'place', 'mate'):
            _walk(spec['base'], frame.then(spec), out, counter, sign)
        else:
            feature = _feature('unknown', label)
            feature['unchecked'].append(f'transform of kind {spec.get("kind")!r}')
            out.append(feature)
        return
    if op == 'box':
        corner = frame.point(spec['corner'])
        far = frame.point([c + d for c, d in zip(spec['corner'], (spec['dx'], spec['dy'], spec['dz']))])
        feature = _feature('block' if sign > 0 else 'pocket', label)
        lo, hi = tuple(map(min, corner, far)), tuple(map(max, corner, far))
        _box_coords(feature, lo, _sub(hi, lo))
        out.append(feature)
        return
    if op == 'flange':
        t, r, a, h, w = spec['thickness'], spec['radius'], spec['base'], spec['height'], spec['width']
        o = spec['origin']
        corners = [frame.point((o[0] + dx, o[1] + dy, o[2] + dz)) for dx in (0, a) for dy in (0, w) for dz in (0, h)]
        feature = _feature('sheet-flange', label, thickness=t, radius=r, sheet_thickness=t)
        _points_coords(feature, corners)
        feature['notes'] += [f'Sheet thickness {_mm(t)} mm.', f'Inside bend radius R{_mm(r)}.']
        out.append(feature)
        return
    if op == 'cylinder':
        start, end = frame.point(spec['start']), frame.point(spec['end'])
        if sign < 0:
            out.append(_feature('hole', f'hole {sum(1 for f in out if f["kind"] == "hole") + 1}', start=start, end=end,
                                radius=spec['radius'], axis=_norm(_sub(end, start)), spec=spec))
            return
        if axis_of(_sub(end, start)) is None:        # a boss on an inclined axis: read from the finished faces (the view along its axis)
            feature = _feature('unknown', label)
            feature['unchecked'].append('a cylinder on an inclined axis (no drawing contract yet)')
            out.append(feature)
            return
        feature = _feature('cylinder', label)
        feature['circles'].append({'centre': start, 'axis': _norm(_sub(end, start)), 'radius': spec['radius']})
        _points_coords(feature, [start, end])
        out.append(feature)
        return
    if op == 'revolve':
        start, end = frame.point(spec['axis_start']), frame.point(spec['axis_end'])
        axis = _norm(_sub(end, start))
        feature = _feature('turned' if sign > 0 else 'groove', label, axis=axis, origin=start)
        if abs(spec.get('angle', 2 * math.pi) - 2 * math.pi) > 1e-6:
            feature['unchecked'].append('a partial revolve (its angle is not dimensioned yet)')
        points = []
        if 'profile' in spec:
            points = [frame.point(p) for p in spec['profile']]
        else:
            for loop in spec['loops']:
                for segment in loop:
                    kind = segment.get('kind')
                    if kind == 'line':
                        points += [frame.point(segment['a']), frame.point(segment['b'])]
                    elif kind == 'arc':
                        a, m, b = frame.point(segment['a']), frame.point(segment['m']), frame.point(segment['b'])
                        points += [a, b]
                        centre, radius = _circle_through(a, m, b)
                        if centre is not None:
                            feature['arcs'].append({'centre': centre, 'radius': radius, 'axis': _norm(frame.vector(spec['normal']))})
                    elif kind == 'spline':           # a smooth curve: its fit points become a station table
                        feature['tables'].append({'kind': 'turned', 'axis': axis, 'origin': start,
                                                  'points': [frame.point(p) for p in segment['points']]})
                    else:
                        feature['unchecked'].append(f'{kind} segment of a turned profile (not dimensioned yet)')
        name = axis_of(axis)
        if name is None:                     # read from the finished faces: cylinders, cones, tori and spheres on the inclined axis
            feature['kind'] = 'unknown'
            feature['unchecked'].append('a revolve on an inclined axis (no drawing contract yet)')
        else:
            i = 'xyz'.index(name)
            for p in points:   # every profile vertex: its height along the axis, and its diameter
                along = _dot(_sub(p, start), axis)
                foot = tuple(a + along * d for a, d in zip(start, axis))
                radius = math.sqrt(max(_dot(_sub(p, foot), _sub(p, foot)), 0.0))
                if all(abs(c['value'] - p[i]) > TOL for c in feature['coords']):
                    feature['coords'].append({'axis': name, 'value': p[i], 'point': p, 'via': start})   # via: a point on the axis
                if radius > TOL and all(abs(d['radius'] - radius) > TOL for d in feature['diameters']):
                    feature['diameters'].append({'centre': foot, 'axis': axis, 'radius': radius, 'point': p})
        out.append(feature)
        return
    if op in ('sketch_extrude', 'extrude'):
        feature = _feature('prism' if sign > 0 else 'pocket', label)
        vector = frame.vector(spec['vector'])
        if axis_of(vector) is None or ('normal' in spec and axis_of(frame.vector(spec['normal'])) is None):
            feature['kind'] = 'unknown'      # a sketch on an inclined plane: read from the finished faces
            feature['unchecked'].append(f'{op} on an inclined plane (no drawing contract yet)')
            out.append(feature)
            return
        points = []
        if op == 'extrude':
            points = [frame.point(p) for p in spec['coordinates']]
            teeth = _teeth(points, _norm(vector))
            if teeth:                        # a sprocket or gear: its teeth are a note, not a dimension each (RoadBike cranks, F41)
                feature['notes'].append(teeth)
        else:
            for loop in spec['loops']:
                for segment in loop:
                    kind = segment.get('kind')
                    if kind == 'line':
                        points += [frame.point(segment['a']), frame.point(segment['b'])]
                    elif kind == 'arc':
                        a, m, b = frame.point(segment['a']), frame.point(segment['m']), frame.point(segment['b'])
                        points += [a, b]
                        centre, radius = _circle_through(a, m, b)
                        if centre is not None:
                            feature['arcs'].append({'centre': centre, 'radius': radius, 'axis': _norm(frame.vector(spec['normal']))})
                    elif kind == 'circle':
                        centre = frame.point(segment['center'])
                        target = feature['holes'] if loop is not spec['loops'][0] else feature['circles']
                        target.append({'centre': centre, 'axis': _norm(frame.vector(spec['normal'])), 'radius': segment['radius']})
                    elif kind == 'spline':
                        feature['tables'].append({'kind': 'plane', 'normal': _norm(frame.vector(spec['normal'])),
                                                  'points': [frame.point(p) for p in segment['points']]})
                    else:
                        feature['unchecked'].append(f'{kind} segment of a sketch profile (not dimensioned yet)')
        points += [tuple(p + v for p, v in zip(point, vector)) for point in list(points)]
        _points_coords(feature, points)
        # A circle's centre is located as a centre (from the view looking along its axis), not as an edge coordinate: a circle's drawn edge has a point at its
        # centre's x or y only by the luck of where the curve was sampled, and a hole whose centre fell between samples was left out of the dimensions
        # while the redraw test still said every feature was located (drawing pass 20: holes at x = 10, 30, 15, 35 of a plate had no x dimension).
        normal = _norm(frame.vector(spec['normal'])) if 'normal' in spec else None
        across = axis_of(normal) if normal is not None else None
        for circle in feature['circles'] + feature['holes']:
            ends = [circle['centre'], tuple(c + v for c, v in zip(circle['centre'], vector))]
            for k, axis_name in enumerate('xyz'):
                if across is None or axis_name == across:      # along the extrusion: the plane the circle is on and its far end, plain coordinates
                    for p in ends:
                        feature['coords'].append({'axis': axis_name, 'value': p[k], 'point': tuple(p)})
                else:
                    feature['coords'].append({'axis': axis_name, 'value': circle['centre'][k], 'point': tuple(circle['centre']), 'centre': True, 'centre_axis': normal})
        out.append(feature)
        return
    if op == 'shell':
        _walk(spec['solid'], frame, out, counter, sign)
        feature = _feature('shell', label, thickness=spec['thickness'])
        feature['notes'].append(f'Wall thickness {_mm(spec["thickness"])} mm.')
        out.append(feature)
        return
    if op == 'fastener':   # a standard part: bought, not made, so it is listed rather than dimensioned
        feature = _feature('standard', label)
        feature['notes'].append(f'Standard part: {spec.get("kind", "fastener")} {spec.get("size", "")}x{_mm(spec.get("length", 0))}.'.replace(' x', ''))
        out.append(feature)
        return
    if op == 'edges':
        _walk(spec['solid'], frame, out, counter, sign)
        feature = _feature('edge-finish', label)
        size = _mm(spec['size'])
        feature['notes'].append(f'{"Fillets" if spec.get("kind") == "fillet" else "Chamfers"} {"R" if spec.get("kind") == "fillet" else ""}{size}'
                                f'{" x 45°" if spec.get("kind") == "chamfer" else ""} where shown.')
        out.append(feature)
        return
    if op == 'hole_series':   # one solid for all the holes: each is read as a hole wizard hole in the same solid
        _walk(spec['solid'], frame, out, counter, sign)
        for sub in spec['holes']:
            _hole_feature('hole_wizard', {**sub, 'op': 'hole_wizard', 'solid': spec['solid']}, frame, out)
        return
    if op == 'tapped_series':
        _walk(spec['solid'], frame, out, counter, sign)
        for sub in spec['holes']:
            _hole_feature('tapped_hole', {**sub, 'op': 'tapped_hole', 'solid': spec['solid']}, frame, out)
        return
    if op in ('hole_wizard', 'tapped_hole'):
        _walk(spec['solid'], frame, out, counter, sign)
        _hole_feature(op, spec, frame, out)
        return
    feature = _feature('unknown', label)
    feature['unchecked'].append(f'{op} (no drawing contract yet)')
    out.append(feature)


def _hole_feature(op, spec, frame, out):
    if True:
        at = frame.point(spec['at'])
        normal = _hole_normal(spec)
        axis = frame.vector(tuple(-c for c in normal)) if normal else (0.0, 0.0, -1.0)
        depth = spec.get('depth') or 0.0
        if op == 'tapped_hole':
            callout = _thread_callout(spec)
            radius = None
        else:
            callout, radius = _wizard_callout(spec)
        out.append(_feature('hole', f'hole {sum(1 for f in out if f["kind"] == "hole") + 1}', start=at,
                            end=tuple(a + d * (depth or 0.0) for a, d in zip(at, _norm(axis))), radius=radius, axis=_norm(axis),
                            depth=depth, callout=callout, spec=spec))


def _through(body_spec, tool):
    """(through, depth) of a cylinder cut into the solid `body_spec`: through when the cylinder spans all the material
    met along its axis (the axis line is intersected with the solid), else blind with the depth from where it enters."""
    try:
        from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
        from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
        from mtstudio.kernel.geometry_kernel import build_shape
        body = build_shape(body_spec)
        start, end = tool['start'], tool['end']
        direction = _norm(_sub(end, start))
        length = math.sqrt(_dot(_sub(end, start), _sub(end, start)))
        intersector = IntCurvesFace_ShapeIntersector()
        intersector.Load(body, 1e-7)
        intersector.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*direction)), -1e3, 1e3)
        params = sorted(intersector.WParameter(i) for i in range(1, intersector.NbPnt() + 1))
        if not params:
            return False, length
        inside = [w for w in params if -1e-7 <= w <= length + 1e-7]
        if params[0] >= -1e-7 and params[-1] <= length + 1e-7:
            return True, None
        entry = inside[0] if inside else 0.0
        return False, length - entry
    except Exception:
        return False, None


def _thread_callout(spec):
    """The callout of a tapped hole: metric as M6x1-6H, and for the other families the designation the thread table gives (1/4-20 UNC-2B, G1/4, NPT1/2-14)."""
    from mtstudio.kernel.geometry_thread import FAMILIES, _lookup, thread_spec
    try:
        if _lookup(spec['size'])[1] != 'M':
            return thread_spec(spec['size'], spec.get('pitch', 'coarse'), spec.get('class') or None, internal=True)['designation']
    except ValueError:
        pass
    return f'{spec["size"]}x{spec["pitch"]:g}' + (f'-{spec["class"]}' if spec.get('class') else '')


def _wizard_callout(spec):
    """The ISO callout of a hole-wizard hole and its bore radius: the drill size as made, not the screw it is for
    (a clearance hole for M4 is called out as Ø4.5, ISO 273)."""
    from mtstudio.kernel.geometry_hardware import HOLES
    row = HOLES.get(spec['size'])
    kind = spec.get('kind')
    if row is None:
        return f'{spec["size"]} {kind}', None
    if kind == 'tapped':
        from mtstudio.kernel.geometry_hardware import thread_label
        return thread_label(spec['size'], row[1]), None
    bore = spec.get('bore') or spec.get('diameter') or (row[3] if spec.get('fit') == 'close' else row[4]) / 1000
    text = f'Ø{_mm(bore)}'
    try:
        from mtstudio.kernel.geometry_holes import fit_info
        nominal = spec.get('diameter') or row[0] / 1000
        if fit_info(spec.get('fit'), nominal * 1000)['kind'] == 'reamed':   # a reamed hole is called out by its nominal size and fit: Ø6 H7
            text = f'Ø{_mm(nominal)} {spec["fit"]}'
    except ValueError:
        pass
    if kind == 'counterbore':
        text += f', counterbore Ø{row[5]:g} depth {row[6]:g}'
    elif kind == 'counterdrill':
        text += f', counterdrill Ø{row[5]:g} depth {row[6]:g}'
    elif kind == 'countersink':
        text += f', countersink Ø{row[7]:g} x 90°'
    if spec.get('nearSink'):   # PF-006: the near- and far-side countersinks a hole may carry
        text += f', near countersink Ø{_mm(spec["nearSink"])} x 90°'
    if spec.get('farSink'):
        text += f', far side countersink Ø{_mm(spec["farSink"])} x 90°'
    return text, bore / 2


def hole_table_for(extraction):
    """Tag the holes of a drawing and list them in a table: holes of the same size and depth share a letter (A, B ...), numbered A1, A2 ... when there are several. Each hole feature gets
    its `tag` (drawn beside its centre mark); the table is {'text': True, 'title', 'columns', 'rows'} for the sheet, or None when the part has no holes. Positions are in mm from the datum, along
    the two axes the hole does not go along."""
    holes = [f for f in extraction['features'] if f['kind'] == 'hole']
    if not holes:
        return None
    datum = extraction['datum']
    groups = {}
    for hole in holes:
        head = (hole.get('callout') or (f'\u00d8{_mm(2 * hole["radius"])}' if hole.get('radius') else 'hole')).partition(', ')
        depth = hole.get('depth') or 0.0
        text = head[0] + (f', {head[2]}' if head[2] else '') + (f' depth {_mm(depth)}' if depth else ' THRU')
        groups.setdefault(text, []).append(hole)

    def letters(n):
        out = ''
        while True:
            out = chr(65 + n % 26) + out
            n = n // 26 - 1
            if n < 0:
                return out
    rows = []
    for index, (text, members) in enumerate(groups.items()):
        letter = letters(index)
        for k, hole in enumerate(members, 1):
            hole['tag'] = f'{letter}{k}' if len(members) > 1 else letter
            axis = max(range(3), key=lambda i: abs(hole['axis'][i]))
            if abs(hole['axis'][axis]) > 0.999:
                place = '  '.join(f'{"XYZ"[i]} {(hole["start"][i] - datum[i]) * 1000:.2f}'.replace('.00', '') for i in range(3) if i != axis)
            else:   # an inclined hole: its place across its own axis (U, V in the view square-on to it), and the direction it goes
                from mtstudio.kernel.geometry_holes import _frame, _local
                out_of_part = [-c for c in hole['axis']]
                e1, e2, _ = _frame(out_of_part)
                u, v = _local((e1, e2, out_of_part), [hole['start'][i] - datum[i] for i in range(3)])[:2]
                place = f'U {u * 1000:.2f}  V {v * 1000:.2f}  AXIS {hole["axis"][0]:.2f} {hole["axis"][1]:.2f} {hole["axis"][2]:.2f}'.replace('.00', '')
            rows.append([hole['tag'], text if k == 1 else '"', place])
    return {'text': True, 'title': 'HOLE TABLE', 'columns': ['TAG', 'HOLE', 'POSITION FROM DATUM (mm)'], 'rows': rows, 'feature': 'holes'}


def _hole_normal(spec):
    """The outward normal of the face a wizard or tapped hole starts on."""
    try:
        from mtstudio.kernel.geometry_frame import _end_face
        from mtstudio.kernel.geometry_kernel import build_shape
        _, normal = _end_face(build_shape(spec['solid']), spec['at'], spec.get('facing'))
        return tuple(normal)
    except Exception:
        return None


def _circle_through(a, b, c):
    """Centre and radius of the circle through three points (3D), or (None, None)."""
    ab, ac = _sub(b, a), _sub(c, a)
    n = (ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0])
    nn = _dot(n, n)
    if nn < 1e-24:
        return None, None
    ab2, ac2 = _dot(ab, ab), _dot(ac, ac)
    cross_n_ab = (n[1] * ab[2] - n[2] * ab[1], n[2] * ab[0] - n[0] * ab[2], n[0] * ab[1] - n[1] * ab[0])
    cross_ac_n = (ac[1] * n[2] - ac[2] * n[1], ac[2] * n[0] - ac[0] * n[2], ac[0] * n[1] - ac[1] * n[0])
    offset = tuple((ac2 * p + ab2 * q) / (2 * nn) for p, q in zip(cross_n_ab, cross_ac_n))
    centre = tuple(x + o for x, o in zip(a, offset))
    return centre, math.sqrt(_dot(offset, offset))


def _mm(metres):
    text = f'{metres * 1000:.3f}'.rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def _is_missing_contract(feature):
    return feature['kind'] == 'unknown' and any('no drawing contract' in reason for reason in feature['unchecked'])


def extract(meshes):
    """Features of every solid of a model, with the part's bounding box (the datums are its lower faces).

    A solid whose build tree holds an operation without a drawing contract (sheet-metal strips and bends, trims,
    ...) is measured from its finished geometry instead (`measure`): the faces of the exact shape give the
    positions, holes, bosses and radii, so such a part is still dimensioned in full."""
    features, counter = [], {}
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for mesh in meshes:
        bounds = mesh.get('bounds')
        if bounds:
            lo = [min(lo[i], bounds[i]) for i in range(3)]
            hi = [max(hi[i], bounds[i + 3]) for i in range(3)]
        if 'Weld size' in (mesh.get('properties') or {}):
            continue                 # a weld bead: its symbol and the weld table state it (a lofted bead gave hundreds of ordinates)
        build = mesh.get('build')
        if not build:
            feature = _feature('unknown', mesh.get('label') or 'part')
            feature['unchecked'].append('a part without a build spec (no exact geometry)')
            features.append(feature)
            continue
        local, local_counter = [], dict(counter)
        _walk(build, _Frame(), local, local_counter)
        for f in local:
            if f['kind'] == 'hole':
                f['_build'] = build          # kept so an inclined hole can be looked up in the finished solid
        if any(_is_missing_contract(f) for f in local):
            try:
                from mtstudio.kernel.geometry_kernel import build_shape
                measured = measure(build_shape(build), mesh.get('label') or 'part', mesh.get('sheet'))
            except Exception as error:
                measured = None
                local.append(_feature('unknown', mesh.get('label') or 'part', unchecked=[f'the finished geometry could not be measured ({error})']))
            if measured is not None:
                notes = []
                for f in local:
                    for note in f['notes']:
                        if note not in notes:
                            notes.append(note)
                carried = [t for f in local for t in f['tables']]
                if notes or carried:
                    measured.append(_feature('notes', f'{mesh.get("label") or "part"} notes', notes=notes, tables=carried))
                features.extend(_with_slots(measured, build))
                continue
        counter = local_counter
        features.extend(_with_slots(local, build))
    datum = tuple(lo) if lo[0] < math.inf else (0.0, 0.0, 0.0)
    extent = tuple(hi) if hi[0] > -math.inf else (0.0, 0.0, 0.0)
    tables, shapes = [], {}
    for feature in features:
        if feature['kind'] == 'hole':
            _hole_details(feature, datum, extent)
            if feature.get('needs_aux') and feature.get('_build') is not None:
                _refine_inclined_hole(feature, shapes)
            feature.pop('_build', None)
        for table in feature['tables']:
            tables.append(_station_table(table, datum, len(tables) + 1, feature['label']))
    return {'features': features, 'datum': datum, 'extent': extent, 'tables': tables}


def _with_slots(features, build):
    """The features with the slots of the solid read as slots (drawing_slots.py); only a part with a hole or an arc can have one."""
    if sum((feature['kind'] == 'hole') + len(feature['arcs']) for feature in features) < 1:
        return features
    try:
        from mtstudio.kernel.drawing_slots import read_slots
        from mtstudio.kernel.geometry_kernel import build_shape
        return read_slots(features, build_shape(build))
    except Exception:      # a shape that cannot be read keeps the dimensions of its tools
        return features


def _station_table(table, datum, number, label):
    """A smooth (spline) profile cannot be dimensioned by lines: its fit points are stated as a station table (a block
    on the sheet), each point from the model datum, so the curve can be redrawn through them.
    Returns {'title', 'columns', 'rows', 'feature'}; rows are (a, b) in mm."""
    points = table['points']
    if table['kind'] == 'turned':
        name = axis_of(table['axis'])
        index = 'xyz'.index(name) if name else 0
        rows = []
        for p in points:
            along = _dot(_sub(p, table['origin']), table['axis'])
            foot = tuple(a + along * d for a, d in zip(table['origin'], table['axis']))
            height = p[index] - datum[index] if name else along            # on an inclined axis: along the axis from the profile's start
            rows.append((1000 * height, 2000 * math.sqrt(max(_dot(_sub(p, foot), _sub(p, foot)), 0.0))))
        return {'title': f'CURVED PROFILE {number} (turned, mm)', 'columns': (f'{name} height' if name else 'along axis', 'Ø'), 'rows': rows, 'feature': label}
    if table['kind'] == 'edge':                       # a curved edge of an inclined face: its points in model coordinates
        rows = [tuple(1000 * (p[k] - datum[k]) for k in range(3)) for p in points]
        return {'title': f'CURVED EDGE {number} (mm)', 'columns': ('x', 'y', 'z'), 'rows': rows, 'feature': label}
    name = axis_of(table['normal']) or 'z'
    a, b = [i for i in 'xyz' if i != name]
    ia, ib = 'xyz'.index(a), 'xyz'.index(b)
    rows = [(1000 * (p[ia] - datum[ia]), 1000 * (p[ib] - datum[ib])) for p in points]
    return {'title': f'CURVED PROFILE {number} (mm)', 'columns': (a, b), 'rows': rows, 'feature': label}


CURVE_DEFLECTION = 2e-5          # m: a curved edge is stated as points no further than this from the true curve between them


def _closed(points):
    return math.dist(points[0], points[-1]) < 1e-9


def _sample_curve(curve, first, last):
    """Points along an edge that is neither a line, a circle nor an ellipse, close enough together that the chord is within
    CURVE_DEFLECTION of the curve everywhere (so they state the curve); [] when it cannot be sampled."""
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    try:
        sampler = GCPnts_QuasiUniformDeflection(curve, CURVE_DEFLECTION, first, last)
        if not sampler.IsDone():
            return []
        points = []
        for i in range(1, sampler.NbPoints() + 1):
            q = sampler.Value(i)
            points.append((q.X(), q.Y(), q.Z()))
        return points if len(points) >= 2 else []
    except Exception:
        return []


def _plane_of(surface):
    pl = surface.Plane()
    d = pl.Axis().Direction()
    p = pl.Location()
    return (d.X(), d.Y(), d.Z()), (p.X(), p.Y(), p.Z())


def _edge_faces(shape):
    """Each edge of `shape` with the faces it bounds (an indexed map, Open CASCADE's TopExp.MapShapesAndAncestors)."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import shape_ancestor_map
    found = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, found)
    return found


def _meets_described(edge, face, edge_faces):
    """True when the face on the other side of `edge` is a plane, a cylinder, a cone, a sphere or a torus: the drawing states that
    surface (a coordinate, a Ø or R, a turned profile, a ring's diameters or a fillet's bend radius), so the edge between the two needs
    no table of its own. A free-form face (a loft, a sweep) states nothing, so an edge on one keeps its table."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
    from mtstudio.kernel.occ_compat import occ_face
    if edge_faces is None or not edge_faces.Contains(edge):
        return False
    for other in edge_faces.FindFromKey(edge):
        other = occ_face(other)
        if other.IsSame(face):
            continue
        if BRepAdaptor_Surface(other).GetType() in (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere, GeomAbs_Torus):
            return True
    return False


REVOLVED_STATIONS = 24      # points along the profile of a measured turned face


def _revolved_face_stations(surface, feature):
    """A face swept by turning a curve about an axis (GeomAbs_SurfaceOfRevolution) that no sketch states: its profile, sampled along the
    curve at one turn angle, becomes a station table on the axis, as a sketched revolve's spline is stated. False when the axis is not
    along x, y or z (no drawing contract for that yet)."""
    ax = surface.AxeOfRevolution()
    d = _norm((ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()))
    if axis_of(d) is None:
        return False
    o = (ax.Location().X(), ax.Location().Y(), ax.Location().Z())
    u, v0, v1 = surface.FirstUParameter(), surface.FirstVParameter(), surface.LastVParameter()
    points = []
    for k in range(REVOLVED_STATIONS + 1):
        q = surface.Value(u, v0 + (v1 - v0) * k / REVOLVED_STATIONS)
        points.append((q.X(), q.Y(), q.Z()))
    feature['tables'].append({'kind': 'turned', 'axis': d, 'origin': o, 'points': points})
    return True


def measure(shape, label, sheet=None):
    """Features of a finished solid recognised from its exact faces (the fallback of MT_DRAWINGS.md 5.1):

    - planar faces along an axis give a coordinate each (one per distinct plane), with a point on the face;
    - a full concave cylinder is a hole (through when both ends open into air, else blind with its depth);
      a full convex cylinder is a boss (Ø); a partial cylinder, concave or convex, is a radius (a bend or a fillet);
    - anything else (cones, tori, spheres, spline faces, inclined planes) is named as unchecked, once per kind.
    A sheet-metal record adds the thickness and the inside bend radius as notes."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.BRepGProp import BRepGProp, BRepGProp_Face
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_SurfaceOfRevolution, GeomAbs_Torus
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_FACE, TopAbs_IN
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.occ_compat import occ_edge, occ_face, occ_vertex

    feature = _feature('measured', f'{label} (measured)')
    planes, cylinders, other, rounds, inclined = {}, {}, set(), {}, []
    edge_faces = _edge_faces(shape)
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        explorer.Next()
        surface = BRepAdaptor_Surface(face)
        kind = surface.GetType()
        if kind == GeomAbs_Plane:
            normal, origin = _plane_of(surface)
            name = axis_of(normal)
            props = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, props)
            centre = props.CentreOfMass()
            if name is None:                 # an inclined face: true size in an auxiliary view, its corners as coordinates
                from OCP.BRep import BRep_Tool
                from OCP.BRepAdaptor import BRepAdaptor_Curve
                from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Ellipse, GeomAbs_Line
                from OCP.TopAbs import TopAbs_EDGE, TopAbs_REVERSED
                outward = tuple(-c for c in normal) if face.Orientation() == TopAbs_REVERSED else normal
                corners, round_edges, curved, line_count, ellipses, curves = [], [], False, 0, [], []
                edges = TopExp_Explorer(face, TopAbs_EDGE)
                while edges.More():
                    curve = BRepAdaptor_Curve(occ_edge(edges.Current()))
                    first, last = curve.FirstParameter(), curve.LastParameter()
                    point_at = lambda t: (lambda q: (q.X(), q.Y(), q.Z()))(curve.Value(t))
                    if curve.GetType() == GeomAbs_Line:
                        line_count += 1
                        corners += [point_at(first), point_at(last)]
                    elif curve.GetType() == GeomAbs_Circle:      # a round hole or boss in the face, or an arc of its outline
                        circle = curve.Circle()
                        centre = circle.Location()
                        full = abs(last - first) >= 2 * math.pi - 1e-6
                        round_edges.append({'centre': (centre.X(), centre.Y(), centre.Z()), 'radius': circle.Radius(), 'full': full})
                        if not full:
                            corners += [point_at(first), point_at(last)]
                    elif curve.GetType() == GeomAbs_Ellipse:     # a round hole or boss met at an angle: the rim is an ellipse
                        ellipse = curve.Ellipse()
                        centre, direction = ellipse.Location(), ellipse.XAxis().Direction()
                        full = abs(last - first) >= 2 * math.pi - 1e-6
                        ellipses.append({'centre': (centre.X(), centre.Y(), centre.Z()), 'major': ellipse.MajorRadius(), 'minor': ellipse.MinorRadius(),
                                         'direction': _norm((direction.X(), direction.Y(), direction.Z())), 'full': full})
                        if not full:
                            corners += [point_at(first), point_at(last)]
                    else:                                        # a spline or another curve: stated as points of the curve (a table)
                        points = _sample_curve(curve, first, last)
                        # unless the curve is already stated: the edge of a mould draft, or where this face meets a plane, a
                        # cylinder, a cone, a sphere or a torus (a radius or a turned profile says that surface, and the two
                        # surfaces say the edge). A moulded housing got 83 such tables and they crowded every view off the sheet.
                        if points and (is_draft(normal) or _meets_described(occ_edge(edges.Current()), face, edge_faces)):
                            if not _closed(points):
                                corners += [points[0], points[-1]]
                        elif points:
                            curves.append(points)
                            if not _closed(points):
                                corners += [points[0], points[-1]]
                        else:
                            curved = True
                    edges.Next()
                inclined.append({'normal': _norm(outward), 'points': corners, 'curved': curved, 'round': round_edges, 'lines': line_count,
                                 'ellipses': ellipses, 'curves': curves})
                continue
            index = 'xyz'.index(name)
            value = origin[index]
            key = round(value, 7)
            planes.setdefault((name, key), {'axis': name, 'value': value, 'point': (centre.X(), centre.Y(), centre.Z())})
        elif kind == GeomAbs_Cylinder:
            cyl = surface.Cylinder()
            axis, loc, radius = cyl.Axis(), cyl.Location(), cyl.Radius()
            d = _norm((axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()))
            o = (loc.X(), loc.Y(), loc.Z())
            name = axis_of(d)
            if name is None and next((k for k in range(3) if abs(d[k]) > 1e-9), 0) is not None:   # one sign for an inclined axis
                lead = next(k for k in range(3) if abs(d[k]) > 1e-9)
                if d[lead] < 0:
                    d = tuple(-c for c in d)
            along = _dot(o, d)
            foot = tuple(c - along * u for c, u in zip(o, d))                  # the axis line's point at coordinate 0
            u0, u1, v0, v1 = surface.FirstUParameter(), surface.LastUParameter(), surface.FirstVParameter(), surface.LastVParameter()
            normal, probe, vec = None, gp_Pnt(), gp_Vec()
            BRepGProp_Face(face).Normal((u0 + u1) / 2, (v0 + v1) / 2, probe, vec)
            radial = _sub((probe.X(), probe.Y(), probe.Z()), tuple(f + _dot((probe.X(), probe.Y(), probe.Z()), d) * u for f, u in zip(foot, d)))
            concave = _dot((vec.X(), vec.Y(), vec.Z()), radial) < 0
            key = (name, round(radius, 7), tuple(round(c, 7) for c in foot), concave)
            entry = cylinders.setdefault(key, {'name': name, 'd': d, 'foot': foot, 'radius': radius, 'concave': concave, 'span': 0.0,
                                               'lo': math.inf, 'hi': -math.inf, 'centre': None})
            entry['span'] += abs(u1 - u0)
            entry['lo'], entry['hi'] = min(entry['lo'], along + min(v0, v1)), max(entry['hi'], along + max(v0, v1))
        elif kind in (GeomAbs_Cone, GeomAbs_Sphere, GeomAbs_Torus):
            _round_face(surface, kind, rounds, other)
        elif kind == GeomAbs_SurfaceOfRevolution and _revolved_face_stations(surface, feature):
            pass       # a turned face that no sketch states (a part made from another's inside, a scaled revolve): its profile as a station table
        else:
            name = str(kind).split('.')[-1].replace('GeomAbs_', '')
            other.add({'Cone': 'a conical face', 'Sphere': 'a spherical face', 'Torus': 'a toroidal face'}.get(name, f'a curved face ({name})')
                      + ' (not dimensioned yet)')
    feature['coords'] = list(planes.values())
    feature['inclined'] = inclined
    for face in inclined:
        for points in face['curves']:
            feature['tables'].append({'kind': 'edge', 'points': points})
        if face['curves']:
            feature['notes'].append(f'Curved edge points are joined by a smooth curve (chord error under {CURVE_DEFLECTION * 1000:g} mm).')
    for face in inclined:                    # the corners of a flat-edged inclined face are coordinates of the part like any other
        for p in face['points']:     # (a circle's seam vertex is arbitrary: its centre is located instead)
            for i, axis_name in enumerate('xyz'):
                if (axis_name, round(p[i], 7)) not in planes:
                    planes[(axis_name, round(p[i], 7))] = {'axis': axis_name, 'value': p[i], 'point': p}
                    feature['coords'].append(planes[(axis_name, round(p[i], 7))])
    classifier = BRepClass3d_SolidClassifier()
    holes = []
    for entry in cylinders.values():
        d, name, radius = entry['d'], entry['name'], entry['radius']
        start = tuple(f + entry['lo'] * u for f, u in zip(entry['foot'], d))
        end = tuple(f + entry['hi'] * u for f, u in zip(entry['foot'], d))
        full = entry['span'] >= 2 * math.pi - 1e-6
        mid = tuple((a + b) / 2 for a, b in zip(start, end))
        if full and entry['concave']:                        # a hole: are its two ends open into air?
            ends = []
            for point, sign in ((start, -1), (end, 1)):
                beyond = tuple(c + sign * 2e-5 * u for c, u in zip(point, d))
                classifier.Load(shape)
                classifier.Perform(gp_Pnt(*beyond), 1e-7)
                ends.append(classifier.State() == TopAbs_IN)
            blind_at_start, blind_at_end = ends
            hole = _feature('hole', f'hole {len(holes) + 1}', start=start, end=end, radius=radius, axis=d, spec={'op': 'measured'})
            if blind_at_start and blind_at_end:
                hole['unchecked'].append('a closed internal cavity (not dimensioned yet)')
                hole['through'] = False
            elif not blind_at_start and not blind_at_end:
                hole['through'] = True
            else:                                            # blind: the open end is the entry, the depth runs to the bottom
                hole['through'] = False
                hole['depth'] = math.dist(start, end)
                if not blind_at_end:
                    hole['start'], hole['end'] = end, start   # the axis runs from the entry inwards
                    hole['axis'] = tuple(-c for c in d)
            holes.append(hole)
        elif full:
            feature['circles'].append({'centre': mid, 'axis': d, 'radius': radius})
            if name is None:                 # a boss on an inclined axis: seen square-on in an auxiliary view, located by its end centres
                feature.setdefault('inclined_axes', []).append(d)
                length = math.dist(start, end)
                feature['notes'].append(f'Cylinder Ø{_mm(2 * radius)}, length {_mm(length)} mm, on an inclined axis.')
                for end_centre in (start, end):
                    for k, axis_name in enumerate('xyz'):
                        feature['coords'].append({'axis': axis_name, 'value': end_centre[k], 'point': end_centre, 'centre': True, 'centre_axis': d})
        else:
            if name is None:
                feature.setdefault('inclined_axes', []).append(d)
            if all(abs(a['radius'] - radius) > TOL or not (abs(abs(_dot(_norm(a['axis']), d)) - 1) < 1e-6) for a in feature['arcs']):   # one R per radius and axis
                feature['arcs'].append({'centre': mid, 'radius': radius, 'axis': d})
    _round_features(feature, rounds)
    axes = [*feature.get('inclined_axes', []), *(h['axis'] for h in holes if axis_of(h['axis']) is None)]
    # a round end face (a cone's or a cylinder's disc) is dimensioned by its Ø and centre, not as a face of its own
    feature['inclined'] = [f for f in feature['inclined']
                           if not (f['round'] and not f['lines'] and any(abs(abs(_dot(f['normal'], a)) - 1) < 1e-6 for a in axes))]
    for reason in sorted(other):
        feature['unchecked'].append(reason)
    out = [feature, *holes]
    if sheet:
        t = sheet.get('thickness')
        if t:
            feature['notes'].append(f'Sheet thickness {_mm(t)} mm.')
            feature['sheet_thickness'] = t
        if sheet.get('radius'):
            feature['notes'].append(f'Inside bend radius R{_mm(sheet["radius"])}.')
    return out


def _round_face(surface, kind, rounds, other):
    """Collect a cone, sphere or torus face: what its drawing needs is a diameter or a radius, plus a note."""
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Sphere
    u0, u1, v0, v1 = surface.FirstUParameter(), surface.LastUParameter(), surface.FirstVParameter(), surface.LastVParameter()
    if kind == GeomAbs_Sphere:
        s = surface.Sphere()
        c = s.Location()
        key = ('sphere', round(s.Radius(), 7), tuple(round(x, 7) for x in (c.X(), c.Y(), c.Z())))
        entry = rounds.setdefault(key, {'kind': 'sphere', 'radius': s.Radius(), 'centre': (c.X(), c.Y(), c.Z()), 'u': 0.0, 'v': 0.0})
        entry['u'], entry['v'] = entry['u'] + abs(u1 - u0), max(entry['v'], abs(v1 - v0))
        return
    shape = surface.Cone() if kind == GeomAbs_Cone else surface.Torus()
    axis, loc = shape.Axis().Direction(), shape.Location()
    d = _norm((axis.X(), axis.Y(), axis.Z()))
    o = (loc.X(), loc.Y(), loc.Z())
    if kind == GeomAbs_Cone:
        sa, ref = shape.SemiAngle(), shape.RefRadius()
        radii = [ref + v * math.sin(sa) for v in (v0, v1)]
        along = [_dot(o, d) + v * math.cos(sa) for v in (v0, v1)]
        foot = tuple(c - _dot(o, d) * u for c, u in zip(o, d))
        key = ('cone', round(radii[0], 7), round(radii[1], 7), tuple(round(x, 7) for x in foot), round(along[0], 7))
        rounds.setdefault(key, {'kind': 'cone', 'axis': d, 'radii': radii, 'foot': foot, 'along': along})
    else:
        big, small = shape.MajorRadius(), shape.MinorRadius()
        key = ('torus', round(big, 7), round(small, 7), tuple(round(x, 7) for x in o))
        entry = rounds.setdefault(key, {'kind': 'torus', 'axis': d, 'major': big, 'minor': small, 'centre': o, 'u': 0.0})
        entry['u'] += abs(u1 - u0)


def _round_features(feature, rounds):
    """Cones, spheres and tori as drawable quantities: circles (Ø), arcs (R) and notes the drawing states."""
    def circle(centre, axis, radius):
        for c in feature['circles']:
            if abs(abs(_dot(_norm(c['axis']), _norm(axis))) - 1) < 1e-6 and abs(c['radius'] - radius) < 1e-6 and math.dist(c['centre'], centre) < 1e-6:
                return
        feature['circles'].append({'centre': centre, 'axis': axis, 'radius': radius})

    for entry in rounds.values():
        if entry['kind'] == 'cone':
            d = entry['axis']
            if axis_of(d) is None:
                feature.setdefault('inclined_axes', []).append(d)
            for radius, along in zip(entry['radii'], entry['along']):
                if radius > 1e-6:
                    centre = tuple(f + along * u for f, u in zip(entry['foot'], d))
                    circle(centre, d, radius)
                    if axis_of(d) is None:         # located by the centre of each end, in the views that show its axis
                        for k, name in enumerate('xyz'):
                            feature['coords'].append({'axis': name, 'value': centre[k], 'point': centre, 'centre': True, 'centre_axis': d})
            r0, r1 = entry['radii']
            length = abs(entry['along'][1] - entry['along'][0])
            feature['notes'].append(f'Taper from Ø{_mm(2 * r0)} to Ø{_mm(2 * r1)} over {_mm(length)} mm.' if min(r0, r1) > 1e-6
                                    else f'Cone Ø{_mm(2 * max(r0, r1))} to a point over {_mm(length)} mm.')
        elif entry['kind'] == 'sphere':
            full = entry['u'] >= 2 * math.pi - 1e-6 and entry['v'] >= math.pi - 1e-6
            if full:
                circle(entry['centre'], (0.0, 0.0, 1.0), entry['radius'])
            else:
                feature['arcs'].append({'centre': entry['centre'], 'radius': entry['radius'], 'axis': (0.0, 0.0, 1.0)})
                feature['notes'].append(f'Spherical surface SR{_mm(entry["radius"])}.')
        else:
            big, small, d = entry['major'], entry['minor'], entry['axis']
            if axis_of(d) is None:           # a ring or bend on an inclined axis: seen square-on in an auxiliary view
                feature.setdefault('inclined_axes', []).append(d)
                for k, axis_name in enumerate('xyz'):
                    feature['coords'].append({'axis': axis_name, 'value': entry['centre'][k], 'point': entry['centre'], 'centre': True, 'centre_axis': d})
            if entry['u'] >= 2 * math.pi - 1e-6:             # a ring: its outer and inner diameters
                circle(entry['centre'], d, big + small)
                if big > small + 1e-6:
                    circle(entry['centre'], d, big - small)
                feature['notes'].append(f'Ring cross-section Ø{_mm(2 * small)}.')
            else:                                            # a bend: the radius of the tube's centre line
                if all(abs(a['radius'] - big) > TOL or not (abs(abs(_dot(_norm(a['axis']), _norm(d))) - 1) < 1e-6) for a in feature['arcs']):
                    feature['arcs'].append({'centre': entry['centre'], 'radius': big, 'axis': d})
                feature['notes'].append(f'Bend radius R{_mm(big)} to the tube centre line; tube Ø{_mm(2 * small)}.')


def _entry_point(start, end, lo, hi):
    """Where a tool's axis first enters the part's bounding box: the hole's position on the face it is drilled from."""
    d = tuple(b - a for a, b in zip(start, end))
    t0, t1 = 0.0, 1.0
    for k in range(3):
        if abs(d[k]) < 1e-12:
            continue
        ta, tb = (lo[k] - start[k]) / d[k], (hi[k] - start[k]) / d[k]
        t0, t1 = max(t0, min(ta, tb)), min(t1, max(ta, tb))
    return tuple(a + t0 * c for a, c in zip(start, d)) if t0 <= t1 else tuple(start)


def _hole_details(hole, datum, extent):
    """Through or blind, its depth, and the centre coordinates to dimension (across its axis)."""
    axis = axis_of(hole['axis'])
    hole['axis_name'] = axis
    start, end = hole['start'], hole['end']
    if axis:
        index = 'xyz'.index(axis)
        span = (min(start[index], end[index]), max(start[index], end[index]))
        if hole.get('spec', {}).get('op') in ('hole_wizard', 'tapped_hole'):
            hole['through'] = not hole.get('depth')
        elif hole.get('through') is None:
            hole['through'] = span[0] <= datum[index] + 1e-6 and span[1] >= extent[index] - 1e-6
        for other in 'xyz':
            if other != axis:
                i = 'xyz'.index(other)
                hole['coords'].append({'axis': other, 'value': start[i], 'point': start, 'centre': True})
    else:                                    # an inclined hole: seen square-on in an auxiliary view; located by its entry point
        if hole.get('through') is None:      # through when the tool pokes out of the part at both ends
            inside = lambda p: all(datum[k] - 1e-6 <= p[k] <= extent[k] + 1e-6 for k in range(3))
            in_start, in_end = inside(start), inside(end)
            if in_start and in_end:
                hole['through'] = False
                hole['unchecked'].append('a closed cavity along an inclined axis (not dimensioned yet)')
            elif not in_start and not in_end:
                hole['through'] = True
            else:                            # blind: it enters where the axis meets the part and runs to the tool's tip
                hole['through'] = False
                if in_start:                 # the tool was drawn from the bottom outwards: turn it round
                    start, end = end, start
                    hole['end'] = end
                hole['depth'] = math.dist(_entry_point(start, end, datum, extent), end)
                hole['axis'] = _norm(_sub(end, start))
        hole['needs_aux'] = hole['axis']
        entry = _entry_point(start, end, datum, extent)
        hole['start'] = entry
        for other in 'xyz':
            i = 'xyz'.index(other)
            hole['coords'].append({'axis': other, 'value': entry[i], 'point': entry, 'centre': True})
    _hole_text(hole)


def _hole_text(hole):
    if hole.get('callout'):
        text = hole['callout']
    elif hole.get('radius'):
        text = f'Ø{_mm(2 * hole["radius"])}'
    else:
        text = 'hole'
    head, _, tail = text.partition(', ')
    depth = ' THRU' if hole.get('through') else f' depth {_mm(hole["depth"])}' if hole.get('depth') else ''
    hole['text'] = head + depth + (f', {tail}' if tail else '')


def _refine_inclined_hole(hole, shapes):
    """An inclined hole's real entry, depth and whether it goes through, read from the finished solid: its cylinder face has a
    rim at each end (an ellipse where it meets an inclined face), and the rim centres give the entry point and the depth along
    the axis, however the part is shaped around it. Without a matching face the bounding-box estimate stays."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Line
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.occ_compat import occ_edge, occ_face
    build = hole['_build']
    try:
        shape = shapes.get(id(build)) or shapes.setdefault(id(build), build_shape(build))
        d = _norm(hole['axis'])
        p0, radius = hole['start'], hole.get('radius')
        if not radius:
            return
        rims = []
        faces = TopExp_Explorer(shape, TopAbs_FACE)
        while faces.More():
            face = occ_face(faces.Current())
            faces.Next()
            surface = BRepAdaptor_Surface(face)
            if surface.GetType() != GeomAbs_Cylinder:
                continue
            cyl = surface.Cylinder()
            ad, loc = cyl.Axis().Direction(), cyl.Location()
            if abs(abs(_dot((ad.X(), ad.Y(), ad.Z()), d)) - 1) > 1e-6 or abs(cyl.Radius() - radius) > 1e-6:
                continue
            offset = _sub((loc.X(), loc.Y(), loc.Z()), p0)
            across = _sub(offset, tuple(_dot(offset, d) * u for u in d))
            if math.sqrt(_dot(across, across)) > 1e-5:
                continue
            edges = TopExp_Explorer(face, TopAbs_EDGE)
            while edges.More():
                edge = occ_edge(edges.Current())
                edges.Next()
                if BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line:
                    continue                    # the seam
                props = GProp_GProps()
                BRepGProp.LinearProperties_s(edge, props)
                c = props.CentreOfMass()
                point = (c.X(), c.Y(), c.Z())
                rims.append((_dot(_sub(point, p0), d), point))
        if len(rims) < 2:
            return
        rims.sort()
        entry, far = rims[0], rims[-1]
        classifier = BRepClass3d_SolidClassifier()
        classifier.Load(shape)
        beyond = tuple(c + 2e-5 * u for c, u in zip(far[1], d))
        classifier.Perform(gp_Pnt(*beyond), 1e-7)
        blind = classifier.State() == TopAbs_IN
    except Exception:
        return
    old = hole['start']
    hole['coords'] = [c for c in hole['coords'] if not (c.get('centre') and c.get('point') == old)]
    hole['start'] = entry[1]
    hole['through'] = not blind
    hole['unchecked'] = [r for r in hole['unchecked'] if 'inclined' not in r]
    if blind:
        hole['depth'] = round(far[0] - entry[0], 5)       # to 0.01 mm: an intersection edge is only as exact as its approximation
        hole['end'] = far[1]
    else:
        hole.pop('depth', None)
        hole['end'] = far[1]
    for axis_name in 'xyz':
        i = 'xyz'.index(axis_name)
        hole['coords'].append({'axis': axis_name, 'value': entry[1][i], 'point': entry[1], 'centre': True})
    _hole_text(hole)
