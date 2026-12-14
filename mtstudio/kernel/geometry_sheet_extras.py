"""Sheet-metal extras: cut-list properties of a flat pattern, corner relief, corner trim on the flat only, mapping points and curves between the flat
pattern and the folded part, and a bend between two walls.
"""
import math

from mtstudio.kernel.geometry_sheet import _add, _dot, _mul, _sub, _unit, sheet_of

TOLERANCE = 1e-9


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _axes(normal):
    helper = [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0]
    u = _unit(_cross(normal, helper))
    return u, _cross(normal, u)


# ---------------------------------------------------------------- cut-list properties
def cut_outline(shape, sheet):
    """The flat pattern cut through the middle of its thickness: (loops, each a list of edges with their lengths and sample points). The section of the
    solid has only the real outline and holes, never the seams between faces that a union leaves."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    from OCP.GCPnts import GCPnts_AbscissaPoint, GCPnts_QuasiUniformDeflection
    from OCP.ShapeAnalysis import ShapeAnalysis_FreeBounds
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    try:
        from OCP.collections import HSequence_TopoDS_Shape as TopTools_HSequenceOfShape      # OCP 8.0
    except ImportError:
        from OCP.TopTools import TopTools_HSequenceOfShape
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.occ_compat import occ_edge
    t, normal = sheet['thickness'], sheet['normal']
    middle = _add(sheet['origin'], _mul(t / 2, normal))
    section = BRepAlgoAPI_Section(shape, gp_Pln(gp_Pnt(*middle), gp_Dir(*normal)))
    section.Build()
    edges = TopTools_HSequenceOfShape()
    explorer = TopExp_Explorer(section.Shape(), TopAbs_EDGE)
    while explorer.More():
        edges.Append(explorer.Current())
        explorer.Next()
    if edges.Length() == 0:
        raise ValueError('The flat pattern could not be cut through its middle: it has no outline in the sheet plane')
    wires = TopTools_HSequenceOfShape()
    ShapeAnalysis_FreeBounds.ConnectEdgesToWires_s(edges, 1e-6, False, wires)
    loops = []
    for index in range(1, wires.Length() + 1):
        wire_edges, walker = [], TopExp_Explorer(wires.Value(index), TopAbs_EDGE)
        while walker.More():
            edge = occ_edge(walker.Current())
            curve = BRepAdaptor_Curve(edge)
            length = GCPnts_AbscissaPoint.Length_s(curve)
            sampler = GCPnts_QuasiUniformDeflection(curve, 1e-5)
            points = [[sampler.Value(i).X(), sampler.Value(i).Y(), sampler.Value(i).Z()] for i in range(1, sampler.NbPoints() + 1)] if sampler.IsDone() else []
            wire_edges.append({'length': length, 'points': points})
            walker.Next()
        loops.append(wire_edges)
    return loops


def smallest_rectangle(points, normal):
    """(length, width, angle) of the smallest rectangle round the points in the plane square to `normal` (turned in half-degree steps, then refined)."""
    u, v = _axes(normal)
    flat = [(_dot(p, u), _dot(p, v)) for p in points]

    def size(angle):
        c, s = math.cos(angle), math.sin(angle)
        xs = [x * c + y * s for x, y in flat]
        ys = [-x * s + y * c for x, y in flat]
        return max(xs) - min(xs), max(ys) - min(ys)
    best = None
    for step in range(180):
        angle = math.radians(step / 2)
        a, b = size(angle)
        if best is None or a * b < best[0]:
            best = (a * b, angle)
    angle = best[1]
    for step in (math.radians(0.25), math.radians(0.05), math.radians(0.01)):
        for candidate in (angle - step, angle + step):
            area = size(candidate)[0] * size(candidate)[1]
            if area < best[0]:
                best, angle = (area, candidate), candidate
    length, width = size(angle)
    return (max(length, width), min(length, width), math.degrees(angle))


def sheet_properties(flat_solid, sheet):
    """The cut-list properties of a flat pattern: blank size (the smallest rectangle it is cut from), cut length (outline and holes), pierces (one per
    closed cut), bends, flat area and thickness."""
    from mtstudio.kernel.geometry_kernel import shape_of
    loops = cut_outline(shape_of(flat_solid), sheet)
    points = [p for loop in loops for edge in loop for p in edge['points']]
    length, width, _ = smallest_rectangle(points, sheet['normal'])
    cut = sum(edge['length'] for loop in loops for edge in loop)
    bends = len(sheet.get('bends') or []) + len(sheet.get('swept') or [])
    return {'Blank size': f'{length * 1000:.2f} x {width * 1000:.2f} mm', 'Cut length': f'{cut * 1000:.2f} mm', 'Pierces': str(len(loops)),
            'Bends': str(bends), 'Flat area': f"{flat_solid['volume'] / sheet['thickness'] * 1e6:.2f} mm2", 'Thickness': f"{sheet['thickness'] * 1000:g} mm"}


def sheet_list(meshes):
    """CSV: one row per sheet-metal part with its cut-list properties (from its flat pattern), mass from exact volume x density."""
    import csv
    import io
    from mtstudio.kernel.geometry_sheet import _no_parts, _parts, unfold
    parts = _parts(meshes)
    if not parts:
        raise _no_parts()
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['part', 'material', 'thickness_mm', 'blank_length_mm', 'blank_width_mm', 'cut_length_mm', 'pierces', 'bends', 'flat_area_mm2', 'mass_kg'])
    for label, mesh in parts:
        sheet = mesh['sheet']
        flat = mesh if sheet.get('flat') else unfold({'sheet': mesh})
        props = sheet_properties(flat, sheet)
        length, width = (float(x) for x in props['Blank size'].replace(' mm', '').split(' x '))
        mass = f"{mesh['volume'] * mesh['density']:.4f}" if mesh.get('density') and mesh.get('volume') else ''
        writer.writerow([label, mesh.get('material', ''), f"{sheet['thickness'] * 1000:g}", f'{length:.2f}', f'{width:.2f}', props['Cut length'].split()[0],
                         props['Pierces'], props['Bends'], props['Flat area'].split()[0], mass])
    return out.getvalue().encode('utf-8')


# ---------------------------------------------------------------- corner relief
RELIEF_SHAPES = ('rectangular', 'round', 'tear', 'obround', 'constant width')      # obround, constant width: audit SM-020 (2026-12-08)
TEAR = 0.0001


def _bend_ends(sheet):
    """(point, along, bend) for both ends of every bend on the base: the end's inside corner on the base's face, and the way the bend runs from it."""
    out = []
    for bend in sheet['bends']:
        if bend['parent'] >= 0:
            continue
        out.append((bend['start'], bend['d'], bend))
        out.append((_add(bend['start'], _mul(bend['width'], bend['d'])), _mul(-1, bend['d']), bend))
    return out


def corner_relief(raw):
    """A relief cut at a corner of the base where two flanges' bends meet (an open corner): it takes out the corner of the base `size` in along both
    edges and the ends of both bends up to where the flanges' flat walls start, so the corner can be bent without tearing. Recorded as a cut, so the
    flat pattern carries it into the bend zones."""
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, spec_of
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('A corner relief is cut into the folded sheet, not its flat pattern')
    t = sheet['thickness']
    size = _num(raw['size'], 'size', positive=True)
    shape = str(raw.get('shape') or 'rectangular').strip().lower()
    if shape not in RELIEF_SHAPES:
        raise ValueError(f"shape must be one of: {', '.join(RELIEF_SHAPES)}")
    points = raw.get('at') or []
    points = [points] if isinstance(points, dict) else points
    ends = _bend_ends(sheet)
    if raw.get('allCorners'):      # audit SM-020: every corner of the base where two bends meet, as SolidWorks' Collect all corners
        found = _all_corners(ends, t)
        if not found:
            raise ValueError('This sheet has no corner where two flanges meet on the base (an open corner) to relieve')
        points = [*points, *[{'coordinates': corner} for corner in found if all(math.dist(corner, list(_point(p, 'at'))) > 1e-6 for p in points)]]
    if not points:
        raise ValueError('A corner relief needs a point at each corner where two flanges meet (at), or allCorners')
    spec, cuts = spec_of(solid), []
    for pick in points:
        p = list(_point(pick, 'at'))
        near = sorted(ends, key=lambda item: math.dist(item[0], p))
        if len(ends) < 4:      # two ends per bend
            raise ValueError('A corner relief goes where two flanges meet: this sheet has fewer than two bends on its base')
        (c1, e1, b1), (c2, e2, b2) = near[0], near[1]
        reach = 1.02 * max(b1['radius'], b2['radius']) + 1.02 * t
        if math.dist(c1, c2) > 0.05 * t + 1e-6 or math.dist(c1, p) > reach + size + t or abs(_dot(e1, e2)) > 0.999:
            raise ValueError('No corner where two flanges meet near that point: put it at the corner of the base between two bends (open corner)')
        corner, n, margin = _mul(0.5, _add(c1, c2)), b1['n'], 0.01 * t
        o1, o2 = b1['o'], b2['o']
        rise = max(b['radius'] * (1 - math.cos(min(b['angle'], math.pi / 2))) for b in (b1, b2)) or margin
        bottom = _add(corner, _mul(-(t + margin), n))
        up = _mul(t + margin + rise, n)
        if shape == 'round':
            tool = {'op': 'cylinder', 'start': bottom, 'end': _add(bottom, up), 'radius': reach + size}
        elif shape == 'obround':      # the rectangular relief with its inside end rounded: a quarter circle of radius size round the corner
            ends_ = [_add(bottom, _mul(size, e1)), _add(bottom, _mul(size, e2))]
            middle = _add(bottom, _mul(size, _unit(_add(e1, e2))))
            loop = [{'kind': 'line', 'a': ends_[0], 'b': _add(ends_[0], _mul(reach, o1))},
                    {'kind': 'line', 'a': _add(ends_[0], _mul(reach, o1)), 'b': _add(bottom, _mul(reach, o1), _mul(reach, o2))},
                    {'kind': 'line', 'a': _add(bottom, _mul(reach, o1), _mul(reach, o2)), 'b': _add(ends_[1], _mul(reach, o2))},
                    {'kind': 'line', 'a': _add(ends_[1], _mul(reach, o2)), 'b': ends_[1]},
                    {'kind': 'arc', 'a': ends_[1], 'm': middle, 'b': ends_[0]}]
            tool = {'op': 'sketch_extrude', 'loops': [loop], 'normal': list(n), 'vector': up}
        else:
            if shape in ('tear', 'constant width'):      # a slit on the corner's bisector, from outside the bends to `size` into the base; constant width: `size` wide
                inward = _unit(_add(e1, e2))
                across = _unit(_sub(e1, e2))
                slit = TEAR if shape == 'tear' else size
                a, b = _add(bottom, _mul(-reach * math.sqrt(2), inward)), _add(bottom, _mul(size, inward))
                outline = [_add(a, _mul(-slit / 2, across)), _add(b, _mul(-slit / 2, across)), _add(b, _mul(slit / 2, across)), _add(a, _mul(slit / 2, across))]
            else:
                outline = [_add(bottom, _mul(size, e1), _mul(size, e2)), _add(bottom, _mul(size, e1), _mul(reach, o1)),
                           _add(bottom, _mul(reach, o1), _mul(reach, o2)), _add(bottom, _mul(size, e2), _mul(reach, o2))]
            tool = {'op': 'extrude', 'coordinates': outline, 'vector': up}
        spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': tool}
        cuts.append({'tool': tool, 'after': len(sheet['bends'])})
    result = _carry(native_solid(spec), solid)
    result['sheet'] = {**sheet, 'cuts': [*(sheet.get('cuts') or []), *cuts]}
    return result


def _all_corners(ends, t):
    """The corners of the base where the ends of two bends meet at an angle: one point (the middle of the two ends) per corner."""
    corners = []
    for i, (c1, e1, _) in enumerate(ends):
        for c2, e2, _ in ends[i + 1:]:
            if math.dist(c1, c2) <= 0.05 * t + 1e-6 and abs(_dot(e1, e2)) <= 0.999:
                middle = _mul(0.5, _add(c1, c2))
                if all(math.dist(middle, other) > 0.05 * t + 1e-6 for other in corners):
                    corners.append(middle)
    return corners


# ---------------------------------------------------------------- corner trim on the flat only
TRIM_KINDS = ('circular', 'square', 'round', 'chamfer')


def corner_trim(raw):
    """Corner trim (SolidWorks'): cuts made on the flat pattern only, the folded part left as it is. circular or square: a relief of radius (half side)
    `size` at each point in `at`, or with no points at both ends of every bend line; round or chamfer: the flat outline's corners nearest the points
    broken by `size`."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('A corner trim is set on the folded sheet: its flat pattern then has it')
    kind = str(raw.get('kind') or 'circular').strip().lower()
    if kind not in TRIM_KINDS:
        raise ValueError(f"kind must be one of: {', '.join(TRIM_KINDS)}")
    size = _num(raw['size'], 'size', positive=True)
    points = raw.get('at') or []
    points = [list(_point(p, 'at')) for p in ([points] if isinstance(points, dict) else points)]
    if kind in ('round', 'chamfer') and not points:
        raise ValueError(f'A {kind} corner trim needs a point at each corner of the flat pattern to break (at)')
    if not points and not sheet['bends']:
        raise ValueError('This sheet has no bends: a corner trim at the bend lines needs some (or give points)')
    result = dict(solid)
    result['sheet'] = {**sheet, 'flat_trims': [*(sheet.get('flat_trims') or []), {'kind': kind, 'size': size, 'at': points}]}
    return result


def bend_line_ends(sheet):
    """Both ends of every bend's centre line on the flat pattern's top face."""
    from mtstudio.kernel.geometry_sheet import bend_allowance, flat_layout
    out = []
    for item in flat_layout(sheet):
        if item.get('kept'):
            continue
        bend, flat = item['bend'], item['flat']
        middle = _add(flat['start'], _mul(bend_allowance(bend) / 2, flat['o']))
        out += [middle, _add(middle, _mul(bend['width'], flat['d']))]
    return out


def apply_flat_trims(flat_solid, sheet):
    """The flat pattern with the sheet's corner trims cut out of it."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_sheet_corners import _corner_tool, _lower_corners
    t, n = sheet['thickness'], sheet['normal']
    margin = 0.01 * t
    spec, tools = spec_of(flat_solid), []
    for trim in sheet.get('flat_trims') or []:
        kind, size = trim['kind'], trim['size']
        if kind in ('round', 'chamfer'):
            corners = _lower_corners(shape_of(flat_solid), sheet)
            for point in trim['at']:
                foot = _sub(point, _mul(_dot(_sub(point, sheet['origin']), n), n))
                corner = min(corners, key=lambda item: math.dist(item[0], foot))
                tools.append(_corner_tool(*corner, sheet, kind, size))
            continue
        for point in trim['at'] or bend_line_ends(sheet):
            foot = _sub(point, _mul(_dot(_sub(point, sheet['origin']), n), n))      # on the flat's lower face
            low, high = _add(foot, _mul(-margin, n)), _add(foot, _mul(t + margin, n))
            if kind == 'circular':
                tools.append({'op': 'cylinder', 'start': low, 'end': high, 'radius': size})
            else:
                u, v = _axes(n)
                tools.append({'op': 'extrude', 'coordinates': [_add(low, _mul(a * size, u), _mul(b * size, v)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                              'vector': _sub(high, low)})
    for tool in tools:
        spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': tool}
    return _carry(native_solid(spec), flat_solid)


# ---------------------------------------------------------------- a bend between two walls
def _broad_faces(shape):
    """(normal, point, area) of the two largest flat faces of a plate that face opposite ways."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces
    faces = []
    for face in _unique_faces(shape):
        normal = _face_normal(face)
        if normal is None:
            continue
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        centre = props.CentreOfMass()
        faces.append((props.Mass(), list(normal), [centre.X(), centre.Y(), centre.Z()]))
    faces.sort(key=lambda item: -item[0])
    for area, normal, point in faces[1:]:
        if _dot(normal, faces[0][1]) < -0.999:
            return (faces[0][1], faces[0][2], faces[0][0]), (normal, point, area)
    raise ValueError('The wall must be a flat plate: it has no two broad faces facing opposite ways')


def wall_bend(raw):
    """Bend between two walls (CATIA's Bend): a wall drawn as its own flat plate, one sheet thickness thick, standing on an edge of the sheet with its
    inside face through the line where the two would meet sharp, joined to the sheet by a true bend of the sheet's radius (or bendRadius). The sheet
    is cut back to where the bend starts and the wall to where it ends; the wall keeps its own outline (holes, a slanted top), so it unfolds as a
    flange. The edge is the one nearest `at`, on the face the wall stands toward."""
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_sheet import _box, _bend_points, edge_frame, flanges
    solid, wall = raw['sheet'], raw['wall']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('A bend between walls joins the folded sheet, not its flat pattern')
    t = sheet['thickness']
    r = _num(raw.get('bendRadius') or 0.0, 'bendRadius', nonnegative=True) or sheet['radius']
    pick = raw['at']
    start, end, d, o, n = edge_frame(shape_of(solid), list(_point(pick, 'at')), t)
    (m1, p1, _), (m2, p2, _) = _broad_faces(shape_of(wall))
    thickness = abs(_dot(_sub(p2, p1), m1))
    if abs(thickness - t) > 0.01 * t + 1e-6:
        raise ValueError(f'The wall is {thickness * 1000:g} mm thick: a wall joined by a bend must be the sheet thickness ({t * 1000:g} mm)')
    if abs(_dot(m1, d)) > 1e-3:
        raise ValueError('The wall must stand along the edge: its faces are not square to the sheet along it')
    centre = [(wall['bounds'][i] + wall['bounds'][i + 3]) / 2 for i in range(3)]
    f = _unit(_cross(d, m1))
    if _dot(_sub(centre, start), f) < 0:
        f = _mul(-1, f)
    a = math.atan2(_dot(f, n), _dot(f, o))
    if not math.radians(1) < a <= math.radians(135):
        raise ValueError('The wall must stand up from the face the edge is picked on, turned 1 to 135 degrees from the sheet (pick the edge on the face it leans toward)')
    n_c = _add(_mul(-math.sin(a), o), _mul(math.cos(a), n))      # the inside face's normal, as the bend has it
    inner = (m1, p1) if _dot(m1, n_c) > 0 else (m2, p2)      # the face toward the inside of the bend
    # where the inside face meets the sheet's face along the edge: the inside virtual sharp, delta out from the edge
    along = _sub(start, inner[1])
    delta = -_dot(along, inner[0]) / _dot(o, inner[0])
    tangent = r * math.tan(a / 2)
    shift = tangent - delta
    if shift < -1e-6:
        raise ValueError(f'The wall stands {delta * 1000:g} mm beyond the edge: its inside face must meet the sheet at the edge or inside it (within {tangent * 1000:g} mm)')
    sharp = _add(start, _mul(delta, o))
    from mtstudio.kernel.geometry_sheet import _vertex_points
    corners = _vertex_points(shape_of(wall))
    reach = max(_dot(_sub(p, sharp), f) for p in corners)
    length = reach - tangent
    if length <= 1e-6:
        raise ValueError('The wall is too short to be joined by a bend of that radius')
    edge = math.dist(start, end)
    low, high = min(_dot(_sub(p, start), d) for p in corners), max(_dot(_sub(p, start), d) for p in corners)
    if low < -1e-6 - 1e-3 * t or high > edge + 1e-6 + 1e-3 * t:
        raise ValueError('The wall runs past the ends of the edge: it must be no wider than the edge it stands on')
    flanged = flanges({'sheet': solid, 'at': [pick], 'length': length, 'angle': a, 'bendRadius': r, 'setBack': max(shift, 0.0),
                       'startInset': max(low, 0.0), 'endInset': max(edge - high, 0.0), 'relief': raw.get('relief') or 'rectangular'})
    bend = flanged['sheet']['bends'][-1]
    _, f_bend, bend_end, _ = _bend_points(bend)
    margin = 2 * t
    box = _box(_add(bend_end, _mul(-margin, bend['d']), _mul(t, n_c)), _mul(bend['width'] + 2 * margin, bend['d']), _mul(reach + t, f_bend), _mul(-3 * t, n_c))
    spec = {'op': 'boolean', 'kind': 'union', 'a': {'op': 'boolean', 'kind': 'difference', 'a': spec_of(flanged), 'b': box},
            'b': {'op': 'boolean', 'kind': 'intersection', 'a': spec_of(wall), 'b': box}}
    result = native_solid(spec)
    for key in ('material', 'color', 'density', 'properties'):
        if key in flanged:
            result[key] = flanged[key]
    result['sheet'] = flanged['sheet']
    return result


# ---------------------------------------------------------------- mapping points and curves between the flat pattern and the folded part
def _transpose_apply(matrix, p):
    rotation = [row[:3] for row in matrix]
    shift = [row[3] for row in matrix]
    q = _sub(p, shift)
    return [sum(rotation[r][c] * q[r] for r in range(3)) for c in range(3)]


def _apply(matrix, p):
    return [sum(matrix[r][c] * p[c] for c in range(3)) + matrix[r][3] for r in range(3)]


def _in_panel(bend, x, tol):
    from mtstudio.kernel.geometry_sheet import _bend_points
    _, f, inner, _ = _bend_points(bend)
    a = bend['angle']
    n_c = _add(_mul(-math.sin(a), bend['o']), _mul(math.cos(a), bend['n']))
    rel = _sub(x, inner)
    s, w, u = _dot(rel, f), _dot(rel, bend['d']), -_dot(rel, n_c)
    return -tol <= s <= bend['length'] + tol and -tol <= w <= bend['width'] + tol and -tol <= u <= bend['thickness'] + tol


def _on_base(sheet, p, tol):
    height = _dot(_sub(p, sheet['origin']), sheet['normal'])
    return -tol <= height <= sheet['thickness'] + tol


def _layout(sheet):
    from mtstudio.kernel.geometry_sheet import flat_layout
    for record in sheet.get('swept') or []:
        if not record.get('path') or not ('allowance' in record or record.get('corners')):
            raise ValueError('This sheet has a flange along a curved edge made before mapping was: build it again to map points on it')
    return [item for item in flat_layout(sheet) if not item.get('kept')]


def _path_foot(record, p, tol):
    """The point of a swept flange's edge path nearest p (seen along the sheet normal), with the path's direction and the sheet's outward direction
    (away from the sheet, square to the path) there; None when p lies beyond an end of the path, not square to it."""
    n = record['n']
    flat = lambda v: _sub(v, _mul(_dot(v, n), n))
    best = None
    for number, piece in enumerate(record['path']):
        points = piece['points']
        for index, (a, b) in enumerate(zip(points, points[1:])):
            ab = _sub(b, a)
            size = _dot(ab, ab)
            if size < 1e-24:
                continue
            u = max(0.0, min(1.0, _dot(_sub(p, a), ab) / size))
            foot = _add(a, _mul(u, ab))
            off = flat(_sub(p, foot))
            distance = math.sqrt(_dot(off, off))
            if best is None or distance < best[0] - 1e-12:
                end = (number == 0 and index == 0 and u == 0.0) or (number == len(record['path']) - 1 and index == len(points) - 2 and u == 1.0)
                best = (distance, foot, _unit(ab), piece, end)
    if best is None:
        return None
    _, foot, tangent, piece, end = best
    if piece.get('centre'):      # on an arc: the true foot on the circle, not on its chord
        centre = piece['centre']
        radial = flat(_sub(p, centre))
        radius = math.dist(centre, piece['points'][0])
        if _dot(radial, radial) > 1e-24:
            radial = _unit(radial)
            on_arc = _add(centre, _mul(radius, radial), _mul(_dot(_sub(piece['points'][0], centre), n), n))
            if math.dist(on_arc, foot) <= 2 * max(math.dist(a, b) for a, b in zip(piece['points'], piece['points'][1:])):
                along = [radial[1] * n[2] - radial[2] * n[1], radial[2] * n[0] - radial[0] * n[2], radial[0] * n[1] - radial[1] * n[0]]
                tangent = along if _dot(along, tangent) > 0 else _mul(-1, along)
                foot = on_arc
                end = end and abs(_dot(flat(_sub(p, foot)), tangent)) > tol
    outward = _mul(record['flow'], _unit([n[1] * tangent[2] - n[2] * tangent[1], n[2] * tangent[0] - n[0] * tangent[2], n[0] * tangent[1] - n[1] * tangent[0]]))
    if end and abs(_dot(flat(_sub(p, foot)), tangent)) > tol:
        return None
    return foot, tangent, outward


def _swept_section(record, foot, outward):
    """A swept edge flange's bend at one point of its path, as a straight bend's fields (start E on the inside face, o out, n the side it bends to)."""
    n = record['n']
    return {'start': _add(foot, _mul(-record['shift'], outward)), 'o': outward, 'n': n, 'radius': record['radius'], 'angle': record['angle']}


def _profile_walk(record, sheet):
    """A drawn-profile swept flange's centre line as pieces with where each starts and ends on the blank (s, from the edge): a line keeps its
    length, a bend takes its turn x (r + k t), as developed_length lays it out."""
    from mtstudio.kernel.geometry_sheet_swept import OVERLAP, centre_line
    t, r = sheet['thickness'], record['radius']
    walk, s = [], -OVERLAP * t
    for piece in centre_line([tuple(c) for c in record['corners']], r + t / 2, OVERLAP * t):
        if piece[0] == 'line':
            length = math.dist(piece[1], piece[2])
        else:
            turn = abs(math.atan2(piece[5][0] * piece[6][1] - piece[5][1] * piece[6][0], piece[5][0] * piece[6][0] + piece[5][1] * piece[6][1]))
            length = turn * (r + sheet['k'] * t)
        walk.append((piece, s, s + length))
        s += length
    return walk


def _on_piece(piece, fraction, offset, centre_radius):
    """The 2D point `fraction` of the way along a centre-line piece, `offset` to its left (toward the face normal where the piece runs out along the sheet)."""
    if piece[0] == 'line':
        _, p, q, d = piece
        x, y = p[0] + fraction * (q[0] - p[0]), p[1] + fraction * (q[1] - p[1])
    else:
        _, centre, sign, p_in, _, d_in, d_out = piece
        turn = math.atan2(d_in[0] * d_out[1] - d_in[1] * d_out[0], d_in[0] * d_out[0] + d_in[1] * d_out[1])
        angle = turn * fraction
        c, s_ = math.cos(angle), math.sin(angle)
        rel = (p_in[0] - centre[0], p_in[1] - centre[1])
        x, y = centre[0] + c * rel[0] - s_ * rel[1], centre[1] + s_ * rel[0] + c * rel[1]
        d = (c * d_in[0] - s_ * d_in[1], s_ * d_in[0] + c * d_in[1])
    return x - offset * d[1], y + offset * d[0]


def _profile_to_folded(record, sheet, foot, outward, s, h):
    t = sheet['thickness']
    walk = _profile_walk(record, sheet)
    for index, (piece, start, end) in enumerate(walk):
        if s <= end + 1e-12 or index == len(walk) - 1:
            fraction = (s - start) / (end - start)
            a, b = _on_piece(piece, min(max(fraction, 0.0), 1.0) if piece[0] == 'arc' else fraction, h + t / 2, record['radius'] + t / 2)
            return _add(foot, _mul(-t / 2, record['n']), _mul(a, outward), _mul(b, record['n']))
    return None


def _profile_to_flat(record, sheet, foot, outward, p, tol):
    """(s, h) on the blank of a point of a drawn-profile swept flange, or None when it is not within the flange's thickness of its centre line."""
    t = sheet['thickness']
    rel = _sub(p, _add(foot, _mul(-t / 2, record['n'])))
    a, b = _dot(rel, outward), _dot(rel, record['n'])
    best = None
    for piece, start, end in _profile_walk(record, sheet):
        if piece[0] == 'line':
            _, q0, q1, d = piece
            size = math.dist(q0, q1)
            u = max(0.0, min(1.0, ((a - q0[0]) * d[0] + (b - q0[1]) * d[1]) / size))
            near = (q0[0] + u * (q1[0] - q0[0]), q0[1] + u * (q1[1] - q0[1]))
            left = (-d[1], d[0])
        else:
            _, centre, sign, p_in, _, d_in, d_out = piece
            turn = math.atan2(d_in[0] * d_out[1] - d_in[1] * d_out[0], d_in[0] * d_out[0] + d_in[1] * d_out[1])
            r_in = math.atan2(p_in[1] - centre[1], p_in[0] - centre[0])
            here = math.atan2(b - centre[1], a - centre[0])
            u = max(0.0, min(1.0, math.remainder(here - r_in, 2 * math.pi) / turn))
            angle = r_in + turn * u
            radius = math.dist(p_in, centre)
            near = (centre[0] + radius * math.cos(angle), centre[1] + radius * math.sin(angle))
            c, s_ = math.cos(turn * u), math.sin(turn * u)
            d = (c * d_in[0] - s_ * d_in[1], s_ * d_in[0] + c * d_in[1])
            left = (-d[1], d[0])
        off = (a - near[0], b - near[1])
        distance = math.hypot(*off)
        if distance <= t / 2 + tol and (best is None or distance < best[0]):
            best = (distance, start + u * (end - start), off[0] * left[0] + off[1] * left[1])
    if best is None:
        return None
    return best[1], best[2] - t / 2


def _swept_to_folded(sheet, p, tol):
    t = sheet['thickness']
    for record in sheet.get('swept') or []:
        if record.get('corners') and 'allowance' not in record:      # a drawn profile
            found = _path_foot(record, p, tol)
            if not found:
                continue
            foot, _, outward = found
            rel = _sub(p, foot)
            s, h = _dot(rel, outward), _dot(rel, record['n'])
            if not (tol < s <= record['reach'] + tol and -t - tol <= h <= tol):
                continue
            return _profile_to_folded(record, sheet, foot, outward, s, h)
        found = _path_foot(record, p, tol)
        if not found:
            continue
        foot, _, outward = found
        rel = _sub(p, foot)
        s, h = _dot(rel, outward) + record['shift'], _dot(rel, record['n'])
        allowance, length = record['allowance'], record['length']
        if not (tol < s <= allowance + length + tol and -t - tol <= h <= tol):      # s from where the bend starts (the set-back inside the edge)
            continue
        b = _swept_section(record, foot, outward)
        r, a, o, n = b['radius'], b['angle'], b['o'], b['n']
        centre = _add(b['start'], _mul(r, n))
        rho = r - h
        phi = a * min(max(s, 0.0), allowance) / allowance
        q = _add(centre, _mul(rho * math.sin(phi), o), _mul(-rho * math.cos(phi), n))
        if s > allowance:      # on the flange past the bend: up its flat part
            q = _add(q, _mul(s - allowance, _add(_mul(math.cos(a), o), _mul(math.sin(a), n))))
        return q
    return None


def _swept_to_flat(sheet, p, tol):
    t = sheet['thickness']
    for record in sheet.get('swept') or []:
        if record.get('corners') and 'allowance' not in record:      # a drawn profile
            found = _path_foot(record, p, tol)
            if not found:
                continue
            foot, _, outward = found
            placed = _profile_to_flat(record, sheet, foot, outward, p, tol)
            if placed is None or placed[0] <= tol:
                continue
            return _add(foot, _mul(placed[0], outward), _mul(placed[1], record['n']))
        found = _path_foot(record, p, tol)
        if not found:
            continue
        foot, _, outward = found
        b = _swept_section(record, foot, outward)
        r, a, o, n = b['radius'], b['angle'], b['o'], b['n']
        centre = _add(b['start'], _mul(r, n))
        rel = _sub(p, centre)
        x, y = _dot(rel, o), _dot(rel, n)
        rho, phi = math.hypot(x, y), math.atan2(x, -y)
        allowance = record['allowance']
        if r - tol <= rho <= r + t + tol and -1e-6 <= phi <= a + 1e-6:
            s, depth = allowance * max(phi, 0.0) / a, rho - r
        else:      # on the flange's flat part: how far up it and how deep in
            f = _add(_mul(math.cos(a), o), _mul(math.sin(a), n))
            n_c = _add(_mul(-math.sin(a), o), _mul(math.cos(a), n))
            inner = _add(centre, _mul(r, _add(_mul(math.sin(a), o), _mul(-math.cos(a), n))))
            up, depth = _dot(_sub(p, inner), f), -_dot(_sub(p, inner), n_c)
            if not (-tol <= up <= record['length'] + tol and -tol <= depth <= t + tol):
                continue
            s = allowance + up
        return _add(foot, _mul(s - record['shift'], outward), _mul(-depth, n))
    return None


def to_folded(sheet, p):
    """Where a point of the flat pattern lies on the folded part: in a bend zone it is wrapped round the bend (along the zone = round the neutral arc,
    through the thickness = out from the inside radius), on a flange's panel it is moved back with the panel, on the base it stays."""
    from mtstudio.kernel.geometry_sheet import bend_allowance
    t = sheet['thickness']
    tol = 1e-6 + 1e-3 * t
    layout = _layout(sheet)
    swept = _swept_to_folded(sheet, p, tol)      # on the strip of a flange along a curved edge
    if swept is not None:
        return swept
    for item in layout:
        bend, flat = item['bend'], item['flat']
        allowance = bend_allowance(bend)
        rel = _sub(p, flat['start'])
        s, w, h = _dot(rel, flat['o']), _dot(rel, flat['d']), _dot(rel, flat['n'])
        if -tol <= s <= allowance + tol and -tol <= w <= bend['width'] + tol and -t - tol <= h <= tol:
            phi = bend['angle'] * min(max(s, 0.0), allowance) / allowance
            rho = bend['radius'] - h
            centre = _add(bend['start'], _mul(bend['radius'], bend['n']))
            return _add(centre, _mul(rho * math.sin(phi), bend['o']), _mul(-rho * math.cos(phi), bend['n']), _mul(w, bend['d']))
    for item in reversed(layout):
        x = _transpose_apply(item['matrix'], p)
        if _in_panel(item['bend'], x, tol):
            return x
    if _on_base(sheet, p, tol):
        return list(p)
    raise ValueError('That point is not on the flat pattern: put it on the blank (its top or bottom face, or inside it)')


def to_flat(sheet, p):
    """Where a point of the folded part lies on its flat pattern (the inverse of to_folded)."""
    from mtstudio.kernel.geometry_sheet import bend_allowance
    t = sheet['thickness']
    tol = 1e-6 + 1e-3 * t
    layout = _layout(sheet)
    swept = _swept_to_flat(sheet, p, tol)      # on a flange along a curved edge
    if swept is not None:
        return swept
    for item in reversed(layout):
        bend, flat = item['bend'], item['flat']
        centre = _add(bend['start'], _mul(bend['radius'], bend['n']))
        rel = _sub(p, centre)
        w = _dot(rel, bend['d'])
        x, y = _dot(rel, bend['o']), _dot(rel, bend['n'])
        rho, phi = math.hypot(x, y), math.atan2(x, -y)
        if -tol <= w <= bend['width'] + tol and bend['radius'] - tol <= rho <= bend['radius'] + t + tol and -1e-6 <= phi <= bend['angle'] + 1e-6:
            s = bend_allowance(bend) * max(phi, 0.0) / bend['angle']
            return _add(flat['start'], _mul(s, flat['o']), _mul(w, flat['d']), _mul(bend['radius'] - rho, flat['n']))
        if _in_panel(bend, p, tol):
            return _apply(item['matrix'], p)
    if _on_base(sheet, p, tol):
        return list(p)
    raise ValueError('That point is not on the folded sheet: put it on the part')


DIRECTIONS = ('to folded', 'to flat')


def _direction(raw):
    direction = str(raw.get('direction') or 'to folded').strip().lower()
    if direction not in DIRECTIONS:
        raise ValueError(f"direction must be one of: {', '.join(DIRECTIONS)}")
    return to_folded if direction == 'to folded' else to_flat


def map_point(raw):
    """Point mapping (as CATIA has it): a point drawn on the flat pattern placed on the folded part, or the other way."""
    from mtstudio.kernel.geometry_kernel import _point
    sheet = sheet_of(raw['sheet'])
    return {'point': {'coordinates': _direction(raw)(sheet, list(_point(raw['point'], 'point')))}}


def map_curve(raw):
    """Curve mapping (as CATIA has it): a curve drawn on the flat pattern wrapped onto the folded part (round its bends), or the other way; the result
    is a spline through the curve's samples carried across."""
    from mtstudio.kernel.geometry_surface_recipes import curve_points, curve_recipe
    from mtstudio.kernel.geometry_surfaces_curves import interpolated_curve
    sheet = sheet_of(raw['sheet'])
    carry = _direction(raw)
    recipe = curve_recipe(raw['curve'], 'curve')
    if recipe['mode'] == 'polyline':      # straight pieces run round a bend as arcs: carried in many short steps
        corners = recipe['points'] + (recipe['points'][:1] if recipe.get('closed') else [])
        points = [_add(a, _mul(k / 24, _sub(b, a))) for a, b in zip(corners, corners[1:]) for k in range(24)] + [corners[-1]]
    else:
        points = [list(p) for p in curve_points(raw['curve'], 'curve')]
    moved = []
    for p in points:
        q = carry(sheet, p)
        if not moved or math.dist(moved[-1], q) > 1e-7:
            moved.append(q)
    closed = len(moved) > 3 and math.dist(moved[0], moved[-1]) <= 1e-7
    if closed:
        moved.pop()
    if len(moved) < 2:
        raise ValueError('The curve maps to a single point')
    if len(moved) > 255:      # an interpolation takes at most 256 points: every k-th kept, and the last
        step = math.ceil(len(moved) / 255)
        moved = moved[::step] + ([] if closed or (len(moved) - 1) % step == 0 else [moved[-1]])
    if closed:
        return {'curve': _closed_curve(moved)}
    return {'curve': interpolated_curve([{'coordinates': q} for q in moved])}


def _closed_curve(points):
    """A closed (periodic) B-spline through the points, as a Curve value: a circle drawn on the blank comes back closed."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_surfaces_curves import harray1_pnt
    array = harray1_pnt(1, len(points))
    for i, p in enumerate(points, 1):
        array.SetValue(i, gp_Pnt(*p))
    builder = GeomAPI_Interpolate(array, True, 1e-7)
    builder.Perform()
    if not builder.IsDone():
        raise ValueError('The mapped curve could not be closed into a spline')
    curve = builder.Curve()
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(BRepBuilderAPI_MakeEdge(curve).Edge(), props)
    first, last = curve.FirstParameter(), curve.LastParameter()
    count = max(65, len(points) * 16)
    samples = [[c for c in (lambda q: (q.X(), q.Y(), q.Z()))(curve.Value(first + (last - first) * i / count))] for i in range(count + 1)]
    return {'kind': 'interpolated B-spline', 'closed': True, 'valid': True, 'status': 'valid', 'length': props.Mass(), 'degree': curve.Degree(),
            'samples': samples, 'points': [{'coordinates': list(p)} for p in points]}
