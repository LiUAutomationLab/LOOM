"""Section and detail views (MT_DRAWINGS.md section 6), chosen by the redraw test.

The redraw report says *where* a drawing needs more than the principal views:

- a size that can only be read on hidden lines (the wall of a bore, the depth of a pocket) needs a **section**: the
  part is cut by a plane through the feature, the cut face is hatched (ISO 128-50: thin lines at 45 degrees) and the
  plane is drawn on a parent view as a cutting-plane line with arrows and letters (ISO 128-40);
- a size under 3 mm on paper needs a **detail**: a thin circle on the parent view, and the region inside it drawn
  enlarged at a standard scale, where the size is dimensioned.

Everything here works in view coordinates (metres, as the hidden-line projection gives them) or in paper millimetres,
as named; `drawing_sheet.compose_sheet` places the results.
"""
import math

from mtstudio.kernel.drawing_features import axis_of

# the plane's normal axis -> the principal view the cut part is seen from, and which side of the plane is kept
# (+1: coordinates at or above the plane). The viewer looks at the cut face from the removed side.
SECTION_VIEW = {'x': ('left', +1), 'y': ('front', +1), 'z': ('top', -1)}
MAX_SECTIONS, MAX_DETAILS = 3, 3
CUT_OFFSETS = (0.0, 1e-5, 1e-4, 3e-4)   # metres: tried in turn when a cut comes back empty (see cut_solid)
HATCH_SPACING = 3.0        # paper mm between hatch lines
HATCH_ANGLES = (45.0, 135.0, 45.0, 135.0)     # adjacent bodies are hatched in different directions ...
HATCH_SPACING_FACTOR = (1.0, 1.0, 1.7, 1.7)   # ... and every other pair at a different spacing
STANDARD_DETAIL_SCALES = (2, 5, 10, 20, 50)
DETAIL_WINDOW_PAPER = 30.0  # target radius of a detail view on paper, mm


def plan_sections(extraction, hidden_items):
    """Cutting planes for the coordinates only seen on hidden lines: [{'axis', 'value', 'items'}], most items first.

    The plane goes through the feature (a hole's axis, a turned part's axis, the face's centre) and contains the
    direction of the hidden coordinate, so the coordinate appears as a distance in the cut. Of the two candidate
    normals, the plane is cut across the part's *shorter* extent, so the section shows the longer profile."""
    lo, hi = extraction['datum'], extraction['extent']
    plans = {}
    for item in hidden_items:
        via = item.get('via') or item.get('point')
        if via is None:
            continue
        hole_axis = axis_of(item['centre_axis']) if item.get('centre_axis') else None
        avoid = hole_axis or item['axis']
        candidates = [b for b in 'xyz' if b != avoid]
        axis = min(candidates, key=lambda b: hi['xyz'.index(b)] - lo['xyz'.index(b)])
        value = via['xyz'.index(axis)]
        plan = plans.setdefault((axis, round(value, 6)), {'axis': axis, 'value': value, 'keep': SECTION_VIEW[axis][1], 'items': []})
        plan['items'].append(item)
    return sorted(plans.values(), key=lambda p: -len(p['items']))[:MAX_SECTIONS]


def build_section(compound, plan, deflection, big):
    """The projected, cut part of one plan: {'direction', 'visible', 'tangent', 'hatch', 'extent'} in view
    coordinates, or None when the plane misses the part. `hatch` holds the cut faces' boundary segments."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.drawing_sheet import VIEW_DIRECTIONS, _extent, project_view
    from mtstudio.kernel.occ_compat import occ_face
    axis = plan['axis']
    direction, keep = SECTION_VIEW[axis]
    value = plan['value']
    i = 'xyz'.index(axis)
    planes = []                      # where each piece was really cut: a retried cut sits a hair off `value`
    pieces = cut_pieces(compound, i, value, keep, big, planes)
    if not pieces:
        return None
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    kept, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(kept)
    for piece in pieces:
        builder.Add(kept, piece)
    lines = project_view(kept, direction, deflection, hidden=False, remember=False)
    if not lines['visible']:
        return None
    normal, xdir = VIEW_DIRECTIONS[direction]
    n = _unit(normal)
    x = _unit(xdir)
    y = _cross(n, x)
    local = lambda p: (p[0] * x[0] + p[1] * x[1] + p[2] * x[2], p[0] * y[0] + p[1] * y[1] + p[2] * y[2])
    segments, groups = [], []                 # groups: the cut faces of each body, hatched together
    for piece, cut_at in zip(pieces, planes):
        own = []
        explorer = TopExp_Explorer(piece, TopAbs_FACE)
        while explorer.More():
            face = occ_face(explorer.Current())
            explorer.Next()
            surface = BRepAdaptor_Surface(face)
            if surface.GetType() != GeomAbs_Plane:
                continue
            axis_dir = surface.Plane().Axis().Direction()
            if axis_of((axis_dir.X(), axis_dir.Y(), axis_dir.Z())) != axis or abs(surface.Plane().Location().Coord(i + 1) - cut_at) > 1e-7:
                continue
            own += _face_segments(face, deflection, local)
        if own:
            index = len(groups)
            groups.append({'segments': own, 'angle': HATCH_ANGLES[index % len(HATCH_ANGLES)],
                           'spacing_factor': HATCH_SPACING_FACTOR[index % len(HATCH_SPACING_FACTOR)]})
            segments += own
    if not segments:
        # the plane touches no solid material (it only grazes the part): nothing is cut, so it is no section
        return None
    # the outline of every cut face is drawn as a visible line of its own: the hidden-line solver may drop an edge shared
    # by coplanar cut faces of two bodies (a bottle and its contents), and those edges are exactly what a section shows
    visible = lines['visible'] + [[a, b] for a, b in segments]
    return {'direction': direction, 'axis': axis, 'value': plan['value'], 'keep': keep, 'visible': visible, 'tangent': lines['tangent'],
            'hatch': segments, 'groups': groups, 'extent': _extent({'visible': visible, 'tangent': lines['tangent'], 'hidden': []})}


def cut_compound(compound, i, value, keep, big):
    """`cut_pieces` joined into one compound (None when nothing is left)."""
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    pieces = cut_pieces(compound, i, value, keep, big)
    if not pieces:
        return None
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    for piece in pieces:
        builder.Add(out, piece)
    return out


def cut_pieces(compound, i, value, keep, big, planes=None):
    """The part of each body of `compound` on the kept side of the plane (axis index i, coordinate `value`): a list of shapes.

    Each body is cut on its own: bodies that touch face to face (a bottle and its contents) confuse a single boolean
    on the whole compound and one can vanish. A cut that comes back empty for a body that straddles the plane is
    retried with the plane moved a hair into the kept side (CUT_OFFSETS), since a plane through the seam of a
    revolved solid is a degenerate case for the boolean. Returns [] when nothing is left."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.Bnd import Bnd_Box
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_COMPOUND, TopAbs_COMPSOLID
    from OCP.TopoDS import TopoDS_Compound, TopoDS_Iterator
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import bbox_limits

    def volume(shape):
        props = GProp_GProps()
        from mtstudio.kernel.occ_compat import volume_properties
        volume_properties(shape, props)
        return props.Mass()

    bodies = []
    if compound.ShapeType() in (TopAbs_COMPOUND, TopAbs_COMPSOLID):   # a compound of bodies: cut each of them
        iterator = TopoDS_Iterator(compound)
        while iterator.More():
            bodies.append(iterator.Value())
            iterator.Next()
    if not bodies:
        bodies = [compound]                                             # a single solid
    pieces = []
    for body in bodies:
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(body, box, False, False)
        limits = bbox_limits(box)
        straddles = limits[i] < value < limits[i + 3]
        for offset in CUT_OFFSETS:
            plane = value + keep * offset
            corner, size = [-big] * 3, [2 * big] * 3
            corner[i], size[i] = (plane, big) if keep > 0 else (plane - big, big)
            maker = tuned_boolean(BRepAlgoAPI_Common, body, BRepPrimAPI_MakeBox(gp_Pnt(*corner), *size).Shape())
            maker.Build()
            if not maker.IsDone() or maker.Shape().IsNull():
                continue
            piece = maker.Shape()
            if straddles and volume(piece) < 1e-9 * max(volume(body), 1e-12):
                continue                      # the cut lost the body: try the next offset
            pieces.append(piece)
            if planes is not None:
                planes.append(plane)      # the coordinate the cut face really lies at
            break
    return pieces


def _face_segments(face, deflection, local):
    """The boundary of a planar face as 3D-sampled segments in view coordinates."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    out = []
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
        explorer.Next()
        sampler = GCPnts_QuasiUniformDeflection(curve, deflection)
        if not sampler.IsDone() or sampler.NbPoints() < 2:
            continue
        points = [sampler.Value(k) for k in range(1, sampler.NbPoints() + 1)]
        pts = [local((p.X(), p.Y(), p.Z())) for p in points]
        out += list(zip(pts, pts[1:]))
    return out


def _unit(a):
    length = math.sqrt(sum(c * c for c in a))
    return tuple(c / length for c in a)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def hatch_lines(segments, spacing, angle_deg=45.0):
    """Hatch segments (view coordinates) filling the region bounded by `segments` (even-odd, so holes stay open):
    thin parallel lines at `angle_deg`, `spacing` apart."""
    if not segments:
        return []
    angle = math.radians(angle_deg)
    d = (math.cos(angle), math.sin(angle))
    nrm = (-d[1], d[0])
    heights = [nrm[0] * p[0] + nrm[1] * p[1] for seg in segments for p in seg]
    first, last = math.ceil(min(heights) / spacing), math.floor(max(heights) / spacing)
    lines = []
    for k in range(first, last + 1):
        c = k * spacing + 1e-9
        hits = []
        for a, b in segments:
            da = nrm[0] * a[0] + nrm[1] * a[1] - c
            db = nrm[0] * b[0] + nrm[1] * b[1] - c
            if (da >= 0) != (db >= 0):
                t = da / (da - db)
                px, py = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
                hits.append(d[0] * px + d[1] * py)
        hits.sort()
        for j in range(0, len(hits) - 1, 2):
            lines.append(((c * nrm[0] + hits[j] * d[0], c * nrm[1] + hits[j] * d[1]),
                          (c * nrm[0] + hits[j + 1] * d[0], c * nrm[1] + hits[j + 1] * d[1])))
    return lines


def draw_cutting_plane(out, frame, plan, letter, narrow, wide, arrowhead):
    """The cutting-plane line on `frame` (a view where the plane is edge-on): a chain line with thick ends, arrows
    pointing to the kept side, and the letter at each end (ISO 128-40)."""
    way = frame.along(plan['axis'])
    if way is None:
        return False
    orientation, sign = way
    point = tuple(plan['value'] if a == plan['axis'] else 0.0 for a in 'xyz')
    px, py = frame.paper(frame.local(point))
    x0, y0, x1, y1 = frame.rect
    role = f'view:{letter}-{letter}:cut'
    reach, end = 8.0, 6.0
    if orientation == 'h':
        a, b = (px, y0 - reach), (px, y1 + reach)
        direction = (plan['keep'] * sign, 0.0)
    else:
        a, b = (x0 - reach, py), (x1 + reach, py)
        direction = (0.0, plan['keep'] * sign)
    length = math.dist(a, b)
    u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    out.line(a, b, narrow, 'cutting', role, 'chain')
    for tip, inward in ((a, 1), (b, -1)):
        stop = (tip[0] + u[0] * inward * end, tip[1] + u[1] * inward * end)
        out.line(tip, stop, wide, 'cutting', role)
        head = (tip[0] + direction[0] * 9.0, tip[1] + direction[1] * 9.0)
        out.line(tip, head, narrow, 'cutting', role)
        arrowhead(out, head, direction, role, 'cutting')
        out.text((head[0] + direction[0] * 3.0 - (1.2 if direction[0] == 0 else 0), head[1] + direction[1] * 3.0 - (1.2 if direction[1] == 0 else 0)),
                 letter, 5.0, 'cutting', role, anchor='middle', bold=True)
    return True


# ---------------------------------------------------------------- details
def clip_to_disc(polylines, centre, radius):
    """The parts of the polylines (view coordinates) inside a disc, as polylines."""
    cx, cy = centre
    pieces = []
    for line in polylines:
        current = []
        for a, b in zip(line, line[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            fx, fy = a[0] - cx, a[1] - cy
            qa = dx * dx + dy * dy
            if qa < 1e-18:
                continue
            qb = 2 * (fx * dx + fy * dy)
            qc = fx * fx + fy * fy - radius * radius
            disc = qb * qb - 4 * qa * qc
            inside_a = qc <= 0
            inside_b = (b[0] - cx) ** 2 + (b[1] - cy) ** 2 <= radius * radius
            if disc < 0 and not inside_a:
                if current:
                    pieces.append(current)
                    current = []
                continue
            if disc >= 0:
                root = math.sqrt(disc)
                t0, t1 = max(0.0, (-qb - root) / (2 * qa)), min(1.0, (-qb + root) / (2 * qa))
            else:
                t0, t1 = 0.0, 1.0
            if t0 > t1:
                if current:
                    pieces.append(current)
                    current = []
                continue
            p0 = (a[0] + t0 * dx, a[1] + t0 * dy)
            p1 = (a[0] + t1 * dx, a[1] + t1 * dy)
            if current and math.dist(current[-1], p0) < 1e-9:
                current.append(p1)
            else:
                if current:
                    pieces.append(current)
                current = [p0, p1]
            if not inside_b and t1 < 1.0:
                pieces.append(current)
                current = []
        if current:
            pieces.append(current)
    return [piece for piece in pieces if len(piece) >= 2]


def detail_scale(parent_scale, span_m):
    """The standard scale (a Fraction) for a detail of a feature `span_m` metres long: large enough that the span
    reads at least 10 mm, and at least 4 times the parent scale."""
    from fractions import Fraction
    for ratio in STANDARD_DETAIL_SCALES:
        if span_m * 1000 * ratio >= 10 and Fraction(ratio) >= 4 * Fraction(parent_scale).limit_denominator(1000):
            return Fraction(ratio)
    return Fraction(STANDARD_DETAIL_SCALES[-1])


def find_spot(width, height, obstacles, area, step=4.0):
    """The first free rectangle of that size in `area` (scanning from the top left on a `step` grid), or None.
    Same answer as testing every grid spot against every obstacle, but faster: each row only looks at the obstacles
    that reach into it, and a spot blocked by an obstacle skips the spots that would still overlap that obstacle."""
    x0, y0, x1, y1 = area
    y = y1 - height
    while y >= y0 - 1e-9:
        top = y + height
        row = [o for o in obstacles if y < o[3] and o[1] < top]
        x = x0
        while x + width <= x1 + 1e-9:
            right = x + width
            block = None                     # the furthest right edge of the obstacles this spot overlaps
            for o in row:
                if x < o[2] and o[0] < right and (block is None or o[2] > block):
                    block = o[2]
            if block is None:
                return (x, y, right, top)
            while x < block and x + width <= x1 + 1e-9:    # a spot left of that edge overlaps the same obstacle
                x += step
        y -= step
    return None
