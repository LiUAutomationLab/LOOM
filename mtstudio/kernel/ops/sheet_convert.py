"""P6 sheet metal: convert bent and shelled solids to sheet metal, unfold in place and refold.

Convert (sheetConvertAny, the operation of Sheet > Convert to sheet metal)
    A flat plate is converted as before (geometry_sheet_features.convert). Any other solid is read as sheet metal where it is one: panels
    (a broad flat face and the face opposite it, one thickness away) joined by bends (two coaxial cylinder faces, radii one thickness apart)
    or by sharp corners (a shelled solid: the inside faces of two panels meet along a concave edge; such a bend gets radius 0). The solid
    keeps its exact geometry; only the `sheet` record is worked out from it: the base (the biggest panel) and one bend record per joint, in
    the order a tree from the base reaches them, so the flat pattern, bend table, DXF, cost and nesting work on it as on a part built from
    Base flange and Edge flange. Where shelled walls meet each other the corner is ripped: the flat pattern leaves the corner column out.

Unfold (sheetUnfoldInPlace, Sheet > Flat > Unfold)
    The flat pattern, as FlatPattern makes it, that also remembers the folded part. Cut it like any sheet (holes, slots, cuts across the bend
    zones) and Refold it.

Refold (sheetRefold, Sheet > Flat > Refold)
    The folded part again, with everything cut out of the flat since it was unfolded: a cut on the base is cut as it is, a cut on a flange is
    carried back by the inverse of the flat pattern's placement of that flange, and a cut across a bend zone is wrapped around the bend
    (a flat length s along the zone is the angle s / allowance x bend angle). The refolded part's flat pattern shows exactly the cut made.
"""
from __future__ import annotations
from mtstudio.kernel.kernel_options import moved_shape

import math

from mtstudio.kernel.geometry_kernel import _routing
from mtstudio.kernel.geometry_sheet import _add, _bend_points, _dot, _mul, _sub, _unit, bend_allowance, flat_layout


# ---------------------------------------------------------------- reading a solid as sheet metal
def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _edges(face):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    explorer, out = TopExp_Explorer(face, TopAbs_EDGE), []
    while explorer.More():
        out.append(occ_edge(explorer.Current()))
        explorer.Next()
    return out


def _shared(face_a, face_b):
    """The straight edges two faces share."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    found = []
    others = _edges(face_b)
    for edge in _edges(face_a):
        if any(edge.IsSame(other) for other in others) and BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line:
            if not any(edge.IsSame(seen) for seen in found):
                found.append(edge)
    return found


def _ends(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
    return [a.X(), a.Y(), a.Z()], [b.X(), b.Y(), b.Z()]


def _area_centre(face):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    c = props.CentreOfMass()
    return props.Mass(), [c.X(), c.Y(), c.Z()]


def _box(face):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(face, box, False, False)
    return bbox_limits(box)


def read_sheet(shape, volume):
    """(thickness, planes, panels, bends, coverage) of a solid read as sheet metal. Raises ValueError with the reason when it is not one."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces
    from mtstudio.kernel.geometry_sheet import _vertex_points
    planes, cylinders, total = [], [], 0.0
    for face in _unique_faces(shape):
        area, centre = _area_centre(face)
        total += area
        normal = _face_normal(face)
        if normal is not None:
            normal = list(normal)
            planes.append({'face': face, 'n': normal, 'd': _dot(normal, centre), 'area': area, 'centre': centre, 'box': _box(face), 'points': _vertex_points(face)})
            continue
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Cylinder:
            cylinder = surface.Cylinder()
            a, p = cylinder.Axis().Direction(), cylinder.Location()
            cylinders.append({'face': face, 'axis': [a.X(), a.Y(), a.Z()], 'point': [p.X(), p.Y(), p.Z()], 'r': cylinder.Radius(), 'area': area})
    if not planes or total <= 0:
        raise ValueError('it has no flat faces')
    estimate = 2 * volume / total     # a little under the thickness: the rims count as area
    gaps = {}
    for i, a in enumerate(planes):
        for b in planes[i + 1:]:
            gap = a['d'] + b['d']
            if _dot(a['n'], b['n']) < -0.9999 and 0.5 * estimate < gap < 1.8 * estimate:
                key = round(gap, 7)
                gaps[key] = gaps.get(key, 0.0) + min(a['area'], b['area'])
    if not gaps:
        raise ValueError('no two opposite flat faces are a sheet thickness apart')
    t = max(gaps, key=gaps.get)
    slack = 0.02 * t + 1e-7
    pairs = []
    for i, a in enumerate(planes):
        for j, b in enumerate(planes):
            if j <= i or _dot(a['n'], b['n']) > -0.9999 or abs(a['d'] + b['d'] - t) > slack:
                continue
            if any(min(a['box'][k + 3], b['box'][k + 3]) < max(a['box'][k], b['box'][k]) - t - 1e-7 for k in range(3)):
                continue
            pairs.append((min(a['area'], b['area']) / max(a['area'], b['area']), i, j))
    used, panels = set(), []
    for score, i, j in sorted(pairs, reverse=True):
        if i in used or j in used or score < 0.3:
            continue
        used.update((i, j))
        panels.append((planes[i], planes[j]))
    bends, taken = [], set()
    for i, a in enumerate(cylinders):
        for j, b in enumerate(cylinders):
            if i == j or i in taken or j in taken or abs(abs(_dot(a['axis'], b['axis'])) - 1) > 1e-6 or abs(b['r'] - a['r'] - t) > slack:
                continue
            between = _sub(b['point'], a['point'])
            across = _sub(between, _mul(_dot(between, a['axis']), a['axis']))
            if _dot(across, across) > (1e-3 * t) ** 2:
                continue
            taken.update((i, j))
            bends.append({'inner': a, 'outer': b, 'r': a['r']})
    covered = sum(a['area'] + b['area'] for a, b in panels) + sum(b['inner']['area'] + b['outer']['area'] for b in bends)
    return t, panels, bends, covered / total


def _joints(t, panels, bends):
    """Every way two panels are joined: (panel i, face of i, panel j, face of j, edge on face i, edge on face j, radius)."""
    joints = []
    for bend in bends:
        touching = []
        for index, faces in enumerate(panels):
            for face in faces:
                edges = _shared(bend['inner']['face'], face['face'])
                if edges:
                    touching.append((index, face, edges[0]))
        if len(touching) == 2 and touching[0][0] != touching[1][0]:
            (i, fi, ei), (j, fj, ej) = touching
            joints.append((i, fi, j, fj, ei, ej, bend['r']))
    for i, faces_i in enumerate(panels):
        for j in range(i + 1, len(panels)):
            for fi in faces_i:
                for fj in panels[j]:
                    for edge in _shared(fi['face'], fj['face']):
                        a, b = _ends(edge)
                        middle = _mul(0.5, _add(a, b))
                        tolerance = 0.05 * t
                        # the inside of a sharp bend: each face lies on the side the other's outward normal points to (a concave edge)
                        if _dot(_sub(fj['centre'], middle), fi['n']) > tolerance and _dot(_sub(fi['centre'], middle), fj['n']) > tolerance:
                            joints.append((i, fi, j, fj, edge, edge, 0.0))
    return joints


def _panel_nearest(panels, point):
    """The index of the panel with a face nearest the point (Convert's fixed face)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    def gap(index):
        return min(BRepExtrema_DistShapeShape(face['face'], vertex).Value() for face in panels[index])
    return min(range(len(panels)), key=gap)


def _chosen_joints(joints, points):
    """The joints nearest each point (Convert's bends: the edges that become bends; every other joint between panels is ripped)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    chosen = []
    for point in points:
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
        gap = lambda joint: min(BRepExtrema_DistShapeShape(joint[4], vertex).Value(), BRepExtrema_DistShapeShape(joint[5], vertex).Value())
        best = min(joints, key=gap)
        if not any(best is other for other in chosen):
            chosen.append(best)
    return chosen


def sheet_record(solid, bend_radius, k, fixed=None, chosen=None):
    """The sheet record of a bent or shelled solid (see the module summary). Raises ValueError with the reason when it is not sheet metal.
    fixed: a point on the panel that stays put (the base the flanges are read from); otherwise the biggest panel.
    chosen: points on (or beside) the joints that become bends; the other joints are ripped (unset: the joints a tree from the base reaches first)."""
    from mtstudio.kernel.geometry_kernel import shape_of, spec_of
    shape = shape_of(solid)
    t, panels, bends, coverage = read_sheet(shape, float(solid.get('volume') or 0.0))
    if not panels:
        raise ValueError('no flat panel of one thickness was found')
    if coverage < 0.8:
        raise ValueError(f'only {coverage * 100:.0f}% of its surface is flat panels and round bends: curved skins are not sheet metal')
    joints = _joints(t, panels, bends)
    if bends_at := [list(p) for p in chosen or []]:
        if not joints:
            raise ValueError('it has no joints between panels to make bends of')
        joints = _chosen_joints(joints, bends_at)
    base = _panel_nearest(panels, fixed) if fixed else max(range(len(panels)), key=lambda k_: min(panels[k_][0]['area'], panels[k_][1]['area']))
    reached, order, queue = {base: -1}, [], [base]
    while queue:
        here = queue.pop(0)
        for i, fi, j, fj, ei, ej, radius in joints:
            if here not in (i, j):
                continue
            parent_face, child, child_face, edge = (fi, j, fj, ei) if here == i else (fj, i, fi, ej)
            if child in reached:
                continue
            order.append((here, parent_face, child, child_face, edge, radius))
            reached[child] = None
            queue.append(child)
    if len(reached) != len(panels):
        raise ValueError(f'{len(panels) - len(reached)} of its {len(panels)} panels are not joined to the rest by a bend or a corner'
                         + (' (pick a bend for every panel: the chosen bends must join them all to the fixed panel)' if chosen else ''))
    if not order and len(panels) > 1:
        raise ValueError('its panels are not joined by bends')
    high, low = panels[base]
    records = []
    for here, parent_face, child, child_face, edge, radius in order:
        start, end = _ends(edge)
        d = _unit(_sub(end, start), 'Bend edge')
        n = list(parent_face['n'])
        v = _sub(_mul(0.5, _add(start, end)), parent_face['centre'])
        o = _unit(_sub(v, _add(_mul(_dot(v, d), d), _mul(_dot(v, n), n))), 'Bend direction')
        nc = child_face['n']
        angle = math.atan2(-_dot(o, nc), _dot(n, nc))
        if angle <= 1e-6:
            raise ValueError('a joint between two panels does not turn: the panels are flat on each other')
        bend = {'start': start, 'd': d, 'o': o, 'n': n, 'width': math.dist(start, end), 'thickness': t, 'radius': radius, 'angle': angle,
                'length': 0.0, 'k': k, 'allow90': None, 'corners': []}
        _, f, inner, _ = _bend_points(bend)
        bend['length'] = max(0.0, max(_dot(_sub(p, inner), f) for p in child_face['points']))
        bend['parent'] = reached[here] if here != base else -1
        reached[child] = len(records)
        records.append(bend)
    record = {'thickness': t, 'radius': bend_radius, 'k': k, 'origin': low['centre'], 'normal': list(high['n']), 'bends': records,
              'allow90': None, 'rule': '', 'converted': 'bent' if all(b['radius'] > 0 for b in records) else 'shelled'}
    if any(b['radius'] <= 0 for b in records):   # walls stand on the base: its flat pattern is the base's inside face, not the slab under the walls
        inner = high if high['area'] < low['area'] else low
        record['base_clip'] = {'op': 'p6_panel_prism', 'shape': spec_of(solid), 'point': inner['centre'], 'normal': list(inner['n']), 'thickness': t}
    return record


def _near_joint(joint, point, t):
    """True when the point lies by the joint's edge (on the bend, or at the corner of two panels)."""
    reach = 2 * t + (joint[6] or 0.0) * 2 + 1e-4
    for edge in (joint[4], joint[5]):
        start, end = _ends(edge)
        d = _sub(end, start)
        size = _dot(d, d)
        f = 0.0 if size <= 1e-18 else max(0.0, min(1.0, _dot(_sub(point, start), d) / size))
        foot = _add(start, _mul(f, d))
        if math.dist(foot, point) <= reach:
            return True
    return False


def op_convert_any(raw):
    """Convert to sheet metal: a flat plate as before, a bent or shelled solid by reading its panels and bends. `thickness` (optional, audit SM-024,
    2026-12-08): the thickness the part should have. The solid must measure it (within 2 %, so a STEP part 1.996 mm thick is taken as 2 mm); the
    record then holds the value given, and a solid of another thickness is refused with what it measures."""
    result = _convert_any(raw)
    if raw.get('thickness') is None:
        return result
    from mtstudio.kernel.geometry_kernel import _num
    given, measured = _num(raw['thickness'], 'thickness', positive=True), result['sheet']['thickness']
    if abs(given - measured) > 0.02 * measured + 1e-7:
        raise ValueError(f'Convert to sheet metal: this solid is {measured * 1000:.4g} mm thick, not {given * 1000:.4g} mm. Leave thickness empty to take '
                         'what it measures, or give that value')
    result['sheet'] = {**result['sheet'], 'thickness': given}
    return result


def _convert_any(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point
    from mtstudio.kernel.geometry_sheet_features import convert
    try:
        return convert(raw)
    except ValueError as error:
        text = str(error)
        if 'already a sheet-metal part' in text or 'too thick' in text or 'kFactor' in text or 'bendRadius' in text:
            raise
    radius = _num(raw['bendRadius'], 'bendRadius', positive=True)
    k = _num(raw['kFactor'], 'kFactor', nonnegative=True)
    try:
        given = raw.get('fixed') or []
        given = [given] if isinstance(given, dict) else given                    # one point, or the list the 3D pick fills
        fixed = [list(_point(point, 'fixed')) for point in given]                # the panel that stays put
        given = raw.get('bends') or []
        given = [given] if isinstance(given, dict) else given                    # the joints that become bends; the others are ripped
        chosen = [list(_point(point, 'bends')) for point in given]
        record = sheet_record(raw['solid'], radius, k, fixed[0] if fixed else None, chosen or None)
    except ValueError as why:
        raise ValueError(f'Convert to sheet metal: this solid is not a sheet-metal part ({why}). It takes a flat plate, a bent part '
                         '(flat panels of one thickness joined by round bends) or a shelled solid (panels meeting at sharp corners)') from why
    result = _carry(dict(raw['solid']), raw['solid'])
    result['sheet'] = record
    return result


# ---------------------------------------------------------------- unfold in place and refold
def op_unfold_in_place(raw):
    from mtstudio.kernel.geometry_kernel import spec_of
    from mtstudio.kernel.geometry_sheet import sheet_of, unfold
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('This sheet is already flat: Refold it first, or unfold the folded part')
    flat = unfold(raw)
    flat['sheet'] = {**flat['sheet'], 'refold': {'folded': spec_of(solid), 'flat': spec_of(flat), 'cuts': len(sheet.get('cuts') or [])}}
    return flat


def _inverse(matrix):
    rotation = [row[:3] for row in matrix]
    shift = [row[3] for row in matrix]
    transposed = [[rotation[c][r] for c in range(3)] for r in range(3)]
    back = [-sum(transposed[r][c] * shift[c] for c in range(3)) for r in range(3)]
    return [transposed[r] + [back[r]] for r in range(3)]


def op_refold(raw):
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    from mtstudio.kernel.geometry_sheet import sheet_of
    solid = raw['sheet']
    sheet = sheet_of(solid)
    memory = sheet.get('refold')
    if not sheet.get('flat') or not memory:
        raise ValueError('Refold takes a sheet unfolded with Unfold (Sheet > Flat > Unfold): it remembers the folded part to fold back to')
    folded = {key: value for key, value in sheet.items() if key not in ('flat', 'refold')}
    folded['cuts'] = list((sheet.get('cuts') or [])[:memory['cuts']])   # cuts made on the flat are in flat coordinates: they come back below
    current = spec_of(solid)
    if current == memory['flat']:
        result = _carry(native_solid(memory['folded']), solid)
        result['sheet'] = folded
        return result
    removed = {'op': 'p6_removed', 'flat': memory['flat'], 'current': current}
    spec = {'op': 'p6_refold', 'folded': memory['folded'], 'removed': removed, 'sheet': folded}
    result = _carry(native_solid(spec), solid)
    result['sheet'] = {**folded, 'flat_cuts': [*(folded.get('flat_cuts') or []), removed]}
    return result


def _make_removed(s):
    """What was cut out of a flat pattern since it was unfolded: the flat as it was, less the flat as it is (may be several solids)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from mtstudio.kernel.kernel_options import tuned_boolean
    from mtstudio.kernel.geometry_kernel import build_shape
    cut = tuned_boolean(BRepAlgoAPI_Cut, build_shape(s['flat']), build_shape(s['current']))
    cut.Build()
    if not cut.IsDone():
        raise ValueError('Refold could not find what was cut out of the flat pattern')
    return cut.Shape()


def _volume(shape):
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(shape, props)
    return abs(props.Mass())


def _common(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    common = tuned_boolean(BRepAlgoAPI_Common, a, b)
    common.Build()
    return common.Shape() if common.IsDone() else None


def _cut(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from mtstudio.kernel.kernel_options import tuned_boolean
    cut = tuned_boolean(BRepAlgoAPI_Cut, a, b)
    cut.Build()
    return cut.Shape() if cut.IsDone() else a


def _frame(shape, matrix):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Trsf
    trsf = gp_Trsf()
    trsf.SetValues(*matrix[0], *matrix[1], *matrix[2])
    return moved_shape(shape, trsf)


def _loops_on(shape, origin, normal, tolerance):
    """The boundary loops (as ordered points) of the faces of a shape that lie in the plane through origin with that normal."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from OCP.TopAbs import TopAbs_REVERSED, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces
    from mtstudio.kernel.occ_compat import occ_wire
    loops = []
    for face in _unique_faces(shape):
        n = _face_normal(face)
        if n is None or abs(abs(_dot(n, normal)) - 1) > 1e-6:
            continue
        _, centre = _area_centre(face)
        if abs(_dot(_sub(centre, origin), normal)) > tolerance:
            continue
        wires = TopExp_Explorer(face, TopAbs_WIRE)
        while wires.More():
            points = []
            walk = BRepTools_WireExplorer(occ_wire(wires.Current()))
            while walk.More():
                edge = walk.Current()
                curve = BRepAdaptor_Curve(edge)
                sampler = GCPnts_QuasiUniformDeflection(curve, 1e-6)
                params = [sampler.Parameter(i) for i in range(1, sampler.NbPoints() + 1)] if sampler.IsDone() else [curve.FirstParameter(), curve.LastParameter()]
                if edge.Orientation() == TopAbs_REVERSED:
                    params.reverse()
                for value in params:
                    p = curve.Value(value)
                    q = [p.X(), p.Y(), p.Z()]
                    if not points or math.dist(points[-1], q) > 1e-9:
                        points.append(q)
                walk.Next()
            if len(points) > 1 and math.dist(points[0], points[-1]) < 1e-9:
                points.pop()
            if len(points) >= 3:
                loops.append(points)
            wires.Next()
    return loops


def _wrapped_tool(loop, bend, flat, allowance):
    """A cut outline drawn on the flat bend zone, wrapped onto the folded bend: a ruled solid between the outline mapped just inside the inner radius
    and just outside the outer one."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    from OCP.gp import gp_Pnt
    E, d, o, n = bend['start'], bend['d'], bend['o'], bend['n']
    r, t, a = bend['radius'], bend['thickness'], bend['angle']
    flat_points = []   # (s along the zone, u along the bend), with extra points so a run across the zone follows the arc
    step = allowance / 48
    for i, p in enumerate(loop):
        q = loop[(i + 1) % len(loop)]
        sp, up = _dot(_sub(p, flat['start']), flat['o']), _dot(_sub(p, flat['start']), flat['d'])
        sq, uq = _dot(_sub(q, flat['start']), flat['o']), _dot(_sub(q, flat['start']), flat['d'])
        count = max(1, int(math.ceil(abs(sq - sp) / step)))
        flat_points += [(sp + (sq - sp) * k / count, up + (uq - up) * k / count) for k in range(count)]

    def wire(radius):
        polygon = BRepBuilderAPI_MakePolygon()
        for s, u in flat_points:
            phi = min(max(s / allowance, 0.0), 1.0) * a
            p = _add(E, _mul(u, d), _mul(r, n), _mul(radius, _add(_mul(math.sin(phi), o), _mul(-math.cos(phi), n))))
            polygon.Add(gp_Pnt(*p))
        polygon.Close()
        return polygon.Wire()
    loft = BRepOffsetAPI_ThruSections(True, True)
    loft.AddWire(wire(max(r - 0.05 * t, 0.02 * t)))
    loft.AddWire(wire(r + 1.05 * t))
    loft.Build()
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    solid = loft.Shape()
    props = GProp_GProps()
    volume_properties(solid, props)
    return solid.Reversed() if props.Mass() < 0 else solid   # the loft can come out inside out: as a tool that would keep only the cut


def _strip(corner, width, length, thickness):
    from mtstudio.kernel.geometry_sheet import make_strip
    return make_strip({'corner': corner, 'width': width, 'length': length, 'thickness': thickness})


def _make_refold(s):
    """The folded part less every piece of the removed material, each carried back to where it lies on the folded part."""
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    sheet = s['sheet']
    removed = build_shape(s['removed'])
    t, origin, normal = sheet['thickness'], sheet['origin'], sheet['normal']
    margin = 0.01 * t
    tools = []
    rest = removed
    for item in flat_layout(sheet, frozenset(s.get('kept') or ())):
        if item.get('kept'):      # a bend left bent in a partial unfold: its cuts come back through geometry_sheet_options.make_kept_refold_tools
            continue
        bend, flat = item['bend'], item['flat']
        zone = _strip(*item['zone'])
        panel = _frame(_strip(*item['panel']), item['matrix'])
        on_panel = _common(removed, panel)
        if on_panel is not None and _volume(on_panel) > 1e-15:
            tools.append(_frame(on_panel, _inverse(item['matrix'])))
        in_zone = _common(removed, zone)
        if in_zone is not None and _volume(in_zone) > 1e-15:
            allowance = bend_allowance(bend)
            for loop in _loops_on(in_zone, flat['start'], flat['n'], 1e-3 * t):
                tools.append(_wrapped_tool(loop, bend, flat, allowance))
        rest = _cut(_cut(rest, zone), panel)
    # what is left lies on the base: cut as it is, inside the base's thickness only
    span = max(1.0, 10 * math.sqrt(sum(c * c for c in origin)) + 1.0)
    helper = [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0]
    u = _unit(_cross(normal, helper))
    v = _cross(normal, u)
    slab = _strip(_add(origin, _mul(-span, u), _mul(-span, v), _mul(-margin, normal)), _mul(2 * span, u), _mul(2 * span, v), _mul(t + 2 * margin, normal))
    on_base = _common(rest, slab)
    if on_base is not None and _volume(on_base) > 1e-15:
        tools.append(on_base)
    shape = build_shape(s['folded'])
    if tools:
        compound, builder = TopoDS_Compound(), BRep_Builder()
        builder.MakeCompound(compound)
        for tool in tools:
            builder.Add(compound, tool)
        shape = _cut(shape, compound)
    return _single_solid(shape, 'Refold')


def _make_panel_prism(s):
    """The base of a shelled sheet as its flat pattern takes it: the panel's inside face pushed through the thickness."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces, build_shape
    t, n = s['thickness'], s['normal']
    best = None
    for face in _unique_faces(build_shape(s['shape'])):
        normal = _face_normal(face)
        if normal is None or _dot(normal, n) < 0.9999:
            continue
        _, centre = _area_centre(face)
        gap = math.dist(centre, s['point'])
        if best is None or gap < best[0]:
            best = (gap, face)
    if best is None:
        raise ValueError('The base panel of the converted sheet is no longer there')
    return BRepPrimAPI_MakePrism(best[1], gp_Vec(*_mul(-t, n)), True).Shape()


def _make_flat_less(s):
    """A flat pattern less the material cut out of it before it was refolded (Unfold, cut, Refold): its flat pattern shows the same cut."""
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    shape = build_shape(s['flat'])
    for removed in s['cuts']:
        shape = _cut(shape, build_shape(removed))
    return _single_solid(shape, 'Flat pattern')


SHEET = {'sheet': 'Solid'}
KERNEL_OPS = {
    'sheetConvertAny': ({'solid': 'Solid', 'bendRadius': 'Length', 'kFactor': 'Real', 'thickness': 'Length'}, {'solid': 'Solid'},
                        _routing('solid', 'bendRadius', 'kFactor', 'thickness'),
                        op_convert_any,
                        'Convert to sheet metal: a flat plate, or a bent or shelled solid read as panels joined by bends or sharp corners; the geometry is kept, the sheet record is worked out'),
    'sheetUnfoldInPlace': (SHEET, {'solid': 'Solid'}, _routing('sheet'), op_unfold_in_place,
                           'The flat pattern of a sheet that remembers the folded part, so cuts made on it (across bends too) can be refolded'),
    'sheetRefold': (SHEET, {'solid': 'Solid'}, _routing('sheet'), op_refold,
                    'Folds an unfolded sheet back, carrying every cut made on the flat to the base, the flanges and around the bends'),
}
BUILDERS = {'p6_panel_prism': _make_panel_prism, 'p6_removed': _make_removed, 'p6_refold': _make_refold, 'p6_flat_less': _make_flat_less}
