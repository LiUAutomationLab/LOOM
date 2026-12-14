"""P14 sweep, loft and wrap: a sweep along body edges or with one or two rails (fit scale | stretch), a guided loft (profiles through
guide curves, with continuity and the rail fit), and a profile wrapped round a cylinder face for Emboss / Engrave.

Rails and guides work on sections: the profile outline is resampled, placed at stations along the path (or between the profiles), sized
and shaped so it meets the rails / guides there, and skinned through the stations with Open CASCADE BRepOffsetAPI_ThruSections."""
import math

from mtstudio.kernel.geometry_model_options import (TOLERANCE, _add, _cross, _dot, _flag, _mul, _norm, _pts, _sub, _unit, pick_kind)

LOOP_POINTS = 64
STATIONS = 24


# ---------------------------------------------------------------- outlines
def outline_loops(profile):
    """(loops, normal): a profile's closed outlines as point lists (the outer first) and its plane normal: a sketch's sampled loops, a
    polygon's corners or a circle."""
    from mtstudio.kernel.geometry_extrusion import polygon_coordinates
    if profile.get('samples'):
        return [[list(p) for p in loop] for loop in profile['samples'] if loop], list(profile.get('normal') or [0.0, 0.0, 1.0])
    if 'center' in profile and 'radius' in profile:
        from mtstudio.kernel.geometry_kernel import _basis_about
        n = _unit(list(profile['normal']), 'circle normal')
        u, v, _ = _basis_about(n, [1.0, 0.0, 0.0] if abs(n[0]) < 0.9 else [0.0, 1.0, 0.0])
        c, r = list(profile['center']), float(profile['radius'])
        return [[_add(c, _add(_mul(r * math.cos(2 * math.pi * k / LOOP_POINTS), u), _mul(r * math.sin(2 * math.pi * k / LOOP_POINTS), v))) for k in range(LOOP_POINTS)]], n
    points = [list(p) for p in polygon_coordinates(profile['points'])]
    if len(points) > 1 and math.dist(points[0], points[-1]) <= TOLERANCE:
        points.pop()
    from mtstudio.kernel.geometry_feature_options import _polygon_normal
    return [points], _polygon_normal(profile)


def _polygon_wire(points):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Pnt
    polygon = BRepBuilderAPI_MakePolygon()
    for p in points:
        polygon.Add(gp_Pnt(*p))
    polygon.Close()
    return polygon.Wire()


def make_sections(s):
    """A solid skinned through closed section polygons (ThruSections; ruled or smooth, with a continuity)."""
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    from OCP.GeomAbs import GeomAbs_C0, GeomAbs_C1, GeomAbs_C2
    from mtstudio.kernel.geometry_kernel import _single_solid, _sound_solid
    loft = BRepOffsetAPI_ThruSections(True, bool(s.get('ruled')), 1e-6)
    loft.CheckCompatibility(False)
    loft.SetContinuity({'C0': GeomAbs_C0, 'C1': GeomAbs_C1, 'C2': GeomAbs_C2}[s.get('continuity') or 'C2'])
    for section in s['sections']:
        loft.AddWire(_polygon_wire(section))
    loft.Build()
    if not loft.IsDone() or not _sound_solid(loft.Shape()):
        raise ValueError(f"The {s.get('what') or 'loft'} could not be skinned: the sections may cross or twist")
    return _single_solid(loft.Shape(), s.get('what') or 'Loft')


def _rounded(sections):
    return [[[round(c, 10) for c in p] for p in section] for section in sections]


# ---------------------------------------------------------------- a path from body edges
def path_from_edges(solid, picks):
    """A Curve along picked edges of a solid, chained end to end in the order they join: a polyline through the corners of straight edges;
    curved edges are sampled and the curve made smooth through the samples."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_curves_solids import native_polyline
    shape = gc.shape_of_input(solid, 'pathSolid')
    runs, curved = [], False
    for pick in picks:
        kind, edge = pick_kind(shape, pick)
        if kind != 'edge':
            raise ValueError('Each pathAt pick must lie on an edge of pathSolid')
        curve = BRepAdaptor_Curve(edge)
        a, b = curve.FirstParameter(), curve.LastParameter()
        if curve.GetType() == GeomAbs_Line:
            runs.append([gc._xyz(curve.Value(a)), gc._xyz(curve.Value(b))])
        else:
            curved = True
            runs.append([gc._xyz(curve.Value(a + (b - a) * k / 24)) for k in range(25)])
    chain = runs[0]
    rest = runs[1:]
    while rest:
        for index, run in enumerate(rest):
            gaps = [(math.dist(chain[-1], run[0]), 'tail', run), (math.dist(chain[-1], run[-1]), 'tail', run[::-1]),
                    (math.dist(chain[0], run[-1]), 'head', run), (math.dist(chain[0], run[0]), 'head', run[::-1])]
            gap, end, ordered = min(gaps, key=lambda row: row[0])
            if gap <= 1e-6:
                chain = chain + ordered[1:] if end == 'tail' else ordered[:-1] + chain
                rest.pop(index)
                break
        else:
            raise ValueError('The picked edges do not join end to end: pick a connected chain of edges')
    if len(chain) > 256:
        chain = [chain[i * (len(chain) - 1) // 255] for i in range(256)]
    path = native_polyline([{'coordinates': p} for p in chain])
    if curved:
        path['kind'] = 'interpolated curve'
    return path


# ---------------------------------------------------------------- sweep with rails
FITS = ('scale', 'stretch')


def _station_frame(curve, length, distance):
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.gp import gp_Pnt, gp_Vec
    parameter = GCPnts_AbscissaPoint(curve, min(max(distance, 0.0), length), curve.FirstParameter()).Parameter()
    point, vector = gp_Pnt(), gp_Vec()
    curve.D1(parameter, point, vector)
    return [point.X(), point.Y(), point.Z()], _unit([vector.X(), vector.Y(), vector.Z()], 'path direction')


def _samples(curve_value, count=400):
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from mtstudio.kernel.geometry_construct import curve_wire
    curve = BRepAdaptor_CompCurve(curve_wire(curve_value))
    length = GCPnts_AbscissaPoint.Length_s(curve)
    return [_station_frame(curve, length, length * k / count)[0] for k in range(count + 1)]


def _crossing(samples, origin, normal):
    """Where a sampled curve crosses the plane (origin, normal): the crossing nearest the origin."""
    best = None
    for a, b in zip(samples, samples[1:]):
        da, db = _dot(_sub(a, origin), normal), _dot(_sub(b, origin), normal)
        if da == 0 or da * db < 0 or db == 0:
            t = 0.0 if da == db else da / (da - db)
            point = _add(a, _mul(t, _sub(b, a)))
            if best is None or math.dist(point, origin) < math.dist(best, origin):
                best = point
    if best is None:
        raise ValueError('A rail does not reach every station of the path: make the rails run the whole length of the path')
    return best


def sweep_rails_wrap(impl):
    """Sweep with pathSolid + pathAt (the path taken straight from body edges) and rails (one or two guide curves beside the path) with
    fit: the section is turned to face the rails and sized at every station so it meets them: scale grows it evenly, stretch only across the
    rails (the other way it keeps its size). With one rail the distance from the path to the rail sizes it; with two, the distance between
    the rails."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, native_solid
        edges = _pts(raw, 'pathAt')
        if edges:
            if not isinstance(raw.get('pathSolid'), dict):
                raise ValueError('pathAt picks edges of pathSolid: give that solid')
            raw = {**raw, 'path': path_from_edges(raw['pathSolid'], edges)}
        rails = [rail for rail in raw.get('rails') or [] if isinstance(rail, dict)]
        if not rails:
            return impl(raw)
        fit = str(raw.get('fit') or 'scale').strip().lower()
        if fit not in FITS:
            raise ValueError(f"fit must be one of: {', '.join(FITS)}")
        if len(rails) > 2:
            raise ValueError('A sweep takes one or two rails')
        from OCP.BRepAdaptor import BRepAdaptor_CompCurve
        from OCP.GCPnts import GCPnts_AbscissaPoint
        from mtstudio.kernel.geometry_construct import curve_wire
        from mtstudio.kernel.geometry_kernel import _resampled_loop
        curve = BRepAdaptor_CompCurve(curve_wire(raw['path']))
        length = GCPnts_AbscissaPoint.Length_s(curve)
        rail_samples = [_samples(rail) for rail in rails]
        loops, normal = outline_loops(raw['profile'])
        start, tangent = _station_frame(curve, length, 0.0)
        reference = [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0]
        outer = _resampled_loop(loops[0], normal, reference, LOOP_POINTS)
        sections, base = [], None
        for k in range(STATIONS + 1):
            origin, t = _station_frame(curve, length, length * k / STATIONS)
            hits = [_crossing(samples, origin, t) for samples in rail_samples]
            w = _sub(hits[0], hits[1]) if len(hits) == 2 else _sub(hits[0], origin)
            w = _sub(w, _mul(_dot(w, t), t))
            size = _norm(w)
            if size <= 1e-9:
                raise ValueError('The rails meet the path (or each other): they must stay apart from it to size the section')
            u = _mul(1.0 / size, w)
            v = _cross(t, u)
            if base is None:       # the profile's own coordinates in the first station's frame (it is drawn at the path start)
                base = (size, [(_dot(_sub(p, origin), u), _dot(_sub(p, origin), v)) for p in outer])
            ratio = size / base[0]
            across, along = (ratio, ratio) if fit == 'scale' else (ratio, 1.0)
            sections.append([_add(origin, _add(_mul(across * a, u), _mul(along * b, v))) for a, b in base[1]])
        made = native_solid({'op': 'p14_sections', 'sections': _rounded(sections), 'what': 'sweep'})
        from mtstudio.kernel.geometry_feature_options import apply_operation
        return apply_operation(made, raw, 'Sweep')
    return run


# ---------------------------------------------------------------- guided loft
CONTINUITIES = ('C0', 'C1', 'C2')
PIECES = ('separate', 'one')
SPAN_SECTIONS = 6


def _guide_points(guide):
    return _samples(guide, 400)


def _along(samples, near):
    """How far along a sampled curve (by length) its point nearest `near` lies."""
    best, walked, best_at = math.inf, 0.0, 0.0
    for index, p in enumerate(samples):
        if index:
            walked += math.dist(samples[index - 1], p)
        gap = math.dist(p, near)
        if gap < best:
            best, best_at = gap, walked
    return best_at


def _point_at(samples, distance):
    walked = 0.0
    for a, b in zip(samples, samples[1:]):
        step = math.dist(a, b)
        if walked + step >= distance - 1e-15:
            t = 0.0 if step <= 0 else (distance - walked) / step
            return _add(a, _mul(t, _sub(b, a)))
        walked += step
    return list(samples[-1])


def op_guided_loft(raw):
    """Loft through profiles in order, its skin pulled through guide curves (Open CASCADE ThruSections through sections built along the
    guides). Each guide should touch (or pass close to) every profile. fit stretch (the default) moves each part of the section toward the
    guide nearest it; fit scale grows or shrinks the whole section evenly about its middle so it reaches the guides. continuity C0, C1 or C2
    is the smoothness of the skin through the sections. operation join / cut / intersect with targets as on the other features; pieces one
    fuses a joined loft into one body with what it only touches."""
    from mtstudio.kernel.geometry_kernel import _aligned_to, _carry, _resampled_loop, native_solid, spec_of
    profiles = [p for p in raw.get('profiles') or [] if isinstance(p, dict)]
    if len(profiles) < 2:
        raise ValueError('A guided loft needs at least two profiles, in order')
    guides = [g for g in raw.get('guides') or [] if isinstance(g, dict)]
    fit = str(raw.get('fit') or 'stretch').strip().lower()
    if fit not in FITS:
        raise ValueError(f"fit must be one of: {', '.join(FITS)}")
    continuity = str(raw.get('continuity') or 'C2').strip().upper()
    if continuity not in CONTINUITIES:
        raise ValueError(f"continuity must be one of: {', '.join(CONTINUITIES)}")
    pieces = str(raw.get('pieces') or 'separate').strip().lower()
    if pieces not in PIECES:
        raise ValueError(f"pieces must be one of: {', '.join(PIECES)}")
    first_loops, normal = outline_loops(profiles[0])
    reference = [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0]
    loops = []
    for profile in profiles:
        outline, n = outline_loops(profile)
        loops.append(_resampled_loop(outline[0], n, reference, LOOP_POINTS))
    for k in range(1, len(loops)):
        loops[k] = _aligned_to(loops[k], loops[k - 1])
    if not guides:
        sections = loops
    else:
        samples = [_guide_points(g) for g in guides]
        marks = [[_along(s, _centre_nearest(loop, s)) for loop in loops] for s in samples]      # where each guide meets each profile
        sections = []
        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            for step in range(SPAN_SECTIONS + (1 if i == len(loops) - 2 else 0)):
                tau = step / SPAN_SECTIONS
                blend = [_add(_mul(1 - tau, p), _mul(tau, q)) for p, q in zip(a, b)]
                if 0 < tau < 1:
                    targets = [_point_at(s, m[i] + tau * (m[i + 1] - m[i])) for s, m in zip(samples, marks)]
                    blend = _pulled(blend, targets, fit)
                sections.append(blend)
    made = native_solid({'op': 'p14_sections', 'sections': _rounded(sections), 'continuity': continuity, 'what': 'guided loft'})
    operation = str(raw.get('operation') or 'new').strip().lower()
    if operation == 'join' and pieces == 'one':
        targets = [t for t in raw.get('targets') or [] if isinstance(t, dict)]
        if not targets:
            raise ValueError('operation join needs the bodies to join (targets): pick them in the 3D view')
        spec = spec_of(targets[0])
        for solid in [*targets[1:], made]:
            spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': spec_of(solid)}
        return _carry(native_solid(spec), targets[0])
    from mtstudio.kernel.geometry_feature_options import apply_operation
    return apply_operation(made, raw, 'Guided loft')


def _centre_nearest(loop, samples):
    """The point of a section nearest to a guide (where the guide meets that profile)."""
    return min(loop, key=lambda p: min(math.dist(p, q) for q in samples[::8]))


def _pulled(section, targets, fit):
    """A blended section moved so it meets the guides: each guide pulls the section point nearest it onto itself."""
    centre = [sum(p[i] for p in section) / len(section) for i in range(3)]
    nearest = [min(range(len(section)), key=lambda k: math.dist(section[k], target)) for target in targets]
    if fit == 'scale':
        ratios = [math.dist(target, centre) / max(math.dist(section[k], centre), 1e-12) for target, k in zip(targets, nearest)]
        ratio = sum(ratios) / len(ratios)
        return [_add(centre, _mul(ratio, _sub(p, centre))) for p in section]
    if len(targets) == 1:       # one guide: the section stretched toward it, its far side staying where it is
        e = _sub(targets[0], centre)
        if _norm(e) <= 1e-12:
            return section
        e = _unit(e)
        heights = [_dot(_sub(p, centre), e) for p in section]
        low, here, there = min(heights), heights[nearest[0]], _dot(_sub(targets[0], centre), e)
        if here - low <= 1e-12:
            return section
        factor = (there - low) / (here - low)
        return [_add(p, _mul((h - low) * (factor - 1.0), e)) for p, h in zip(section, heights)]
    count = len(section)
    moves = [_sub(target, section[k]) for target, k in zip(targets, nearest)]
    out = []
    for index, p in enumerate(section):
        weights = []
        for k in nearest:
            gap = min(abs(index - k), count - abs(index - k)) / count        # how far round the section from the guide's point (0 to 0.5)
            weights.append(math.cos(math.pi * gap) ** 2)
        total = sum(weights) or 1.0
        shift = [sum(w * m[i] for w, m in zip(weights, moves)) / total for i in range(3)]
        out.append(_add(p, shift))
    return out


# ---------------------------------------------------------------- a profile wrapped round a cylinder face
def op_wrap_profile(raw):
    """The profile made ready to wrap round the cylinder face under it: Emboss and Engrave with follow project an outline along the plane
    normal onto the face, which stretches it where the face turns away (a point u along the plane lands asin(u / R) round the cylinder).
    Here each point is first moved to R sin(u / R) across the plane, so that once projected it lands u / R round the face: the outline is laid
    on at its true lengths, round the face and along its axis, as if wrapped. The plane must touch the cylinder (a tangent plane) and the
    outline reach less than a quarter of the way round. Inner loops (holes, the insides of letters) are kept."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.gp import gp_Pnt
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import _unique_faces
    shape = gc.shape_of_input(raw.get('solid'))
    loops, normal = outline_loops(raw['profile'])
    centre = [sum(p[i] for p in loops[0]) / len(loops[0]) for i in range(3)]
    probe = BRepBuilderAPI_MakeVertex(gp_Pnt(*centre)).Vertex()
    found = []
    for face in _unique_faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Cylinder:
            measure = BRepExtrema_DistShapeShape(probe, face)
            if measure.IsDone():
                found.append((measure.Value(), surface.Cylinder()))
    if not found:
        raise ValueError('Wrap lays the profile round a cylinder face: the solid has none under the profile')
    cylinder = min(found, key=lambda row: row[0])[1]
    o, d, radius = gc._xyz(cylinder.Axis().Location()), gc._xyz(cylinder.Axis().Direction()), cylinder.Radius()
    foot = _add(o, _mul(_dot(_sub(centre, o), d), d))
    r0 = _sub(centre, foot)
    if _norm(r0) <= 1e-9:
        raise ValueError('The profile sits on the cylinder axis: put it on a plane touching the face')
    t0 = _cross(d, _unit(r0))
    if abs(_dot(t0, _unit(normal))) > 1e-6:
        raise ValueError('Wrap needs the profile on a plane that holds the cylinder axis direction (a plane touching the face)')
    out_loops, samples = [], []
    for loop in loops:
        dense = []
        for a, b in zip(loop, loop[1:] + loop[:1]):        # short steps round the face so the wrapped edges follow it
            steps = max(1, int(math.ceil(abs(_dot(_sub(b, a), t0)) / (0.04 * radius))))
            dense += [_add(a, _mul(k / steps, _sub(b, a))) for k in range(steps)]
        moved = []
        for p in dense:
            u = _dot(_sub(p, foot), t0)
            if abs(u) >= radius * math.pi / 2 * 0.999:
                raise ValueError('The profile reaches a quarter of the way round the cylinder or more: wrap takes less than that')
            moved.append([round(c, 12) for c in _add(p, _mul(radius * math.sin(u / radius) - u, t0))])
        out_loops.append([{'kind': 'line', 'a': a, 'b': b} for a, b in zip(moved, moved[1:] + moved[:1])])
        samples.append(moved + moved[:1])
    outer = samples[0][:-1]
    thin = outer if len(outer) <= 128 else [outer[i * len(outer) // 128] for i in range(128)]
    return {'profile': {'points': [{'coordinates': p} for p in thin], 'closed': True, 'representation': 'wrapped profile', 'loops': out_loops,
                        'normal': list(_unit(normal)), 'samples': samples}}
