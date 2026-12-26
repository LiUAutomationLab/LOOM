"""Work package P3: kernel operations that go with the sketcher.

    textProfile             N2   sketch text as a closed profile (StdPrs_BRepTextBuilder, OCCT's Font_BRepTextBuilder): Extrude, Emboss, Engrave
    normalProjectCurve      B8   a curve projected onto the faces of a solid along their normals (BRepOffsetAPI_NormalProjection)
    normalProjectProfile    B8   the same for every loop of a closed profile (a sketch wrapped onto a curved face)
    isoCurve                N10  the u or v iso-parametric curve of the face of a solid nearest a point (Geom_Surface UIso/VIso)
    divideCurve             N11  points an equal length apart along a curve (GCPnts_UniformAbscissa)
    outlineProjection       N19  the outline of a solid seen square onto a plane (HLRBRep_Algo: sharp edges and silhouettes), and the
                                 sketch statements that bring it into a sketch
    spunProfile             SC279 the outline a solid sweeps when it spins about an axis, drawn on a plane through the axis
    fitSectionCurve         SC281 a smooth B-spline fitted through the section of a faceted (mesh-like) solid by a plane
    fitMeshFileSection      SC281 the same for an STL file
    referenceSketch         SC274-276 a sketch that also reads solids: project, intersect, include and silhouette statements bring their
                                 edges in as fixed construction geometry, recomputed whenever the solids change
    sketch3D                SC289 a 3D sketch: points in space joined by lines, arcs and splines into a path
    filletProfile2d         B2   every corner of a closed profile rounded with ChFi2d_FilletAPI (lines, arcs and splines alike)
    chamferProfile2d        B2   every corner cut with ChFi2d_ChamferAPI
"""
from mtstudio.kernel.kernel_options import moved_shape
import math

TOLERANCE = 1e-7


def _kernel():
    from mtstudio.kernel import geometry_kernel
    return geometry_kernel


def _vec(p):
    return [float(c) for c in (p['coordinates'] if isinstance(p, dict) else p)]


def _curve_points(curve):
    """The points of a Curve value in order: its samples when it has them, else its points."""
    if isinstance(curve, dict):
        if curve.get('samples'):
            return [list(map(float, p)) for p in curve['samples']]
        if curve.get('points'):
            return [_vec(p) for p in curve['points']]
        if curve.get('startPoint') and curve.get('endPoint'):
            return [_vec(curve['startPoint']), _vec(curve['endPoint'])]
    raise ValueError('The curve has no points to work from')


def _polyline_wire(points, closed=False):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Pnt
    maker = BRepBuilderAPI_MakePolygon()
    last = None
    for p in points:
        if last is None or math.dist(p, last) > 1e-12:
            maker.Add(gp_Pnt(*p))
            last = p
    if closed:
        maker.Close()
    if not maker.IsDone():
        raise ValueError('The curve needs at least two different points')
    return maker.Wire()


def _smooth_wire(points):
    """An interpolated curve through the points (a polyline for two), as a wire."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    if len(points) < 3:
        return _polyline_wire(points)
    from mtstudio.kernel.sketch import _spline_curve
    closed = math.dist(points[0], points[-1]) < 1e-9
    curve = _spline_curve([tuple(p) for p in points[:-1]] + ([tuple(points[0])] if closed else [tuple(points[-1])]), closed)
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(curve).Edge()).Wire()


def _curve_wire(curve):
    points = _curve_points(curve)
    smooth = isinstance(curve, dict) and (curve.get('smooth') or 'spline' in str(curve.get('kind') or '')) and not curve.get('samples')
    return _smooth_wire(points) if smooth and len(points) > 2 else _polyline_wire(points)


def _plane_axes(plane):
    from mtstudio.kernel.sketch import plane_basis
    origin = [float(c) for c in plane.get('origin') or [0.0, 0.0, 0.0]]
    u, v, n = plane_basis(plane['normal'], plane.get('xDirection'))
    return origin, u, v, n


def _result(shape_or_loops, what):
    from mtstudio.kernel.geometry_section_curves import curve_result
    return curve_result(shape_or_loops, what)


# ---------------------------------------------------------------- text
def op_text_profile(raw):
    from mtstudio.kernel.sketch import SketchError, build
    text = str(raw.get('text') or '').replace('"', "'").replace('\r', '').replace('\n', '\\n')     # a line break is written \n in the statement
    if not text.strip():
        raise ValueError('The text is empty')
    height = _kernel()._num(raw['height'], 'height', positive=True)
    statement = f'text t O {height!r} "{text}"'
    font = str(raw.get('font') or '').replace('"', '').strip()
    if font:
        statement += f' font "{font}"'
    angle = float(raw.get('angle') or 0.0)
    if angle:
        statement += f' angle {math.degrees(angle)!r}'
    align, valign = str(raw.get('align') or 'left'), str(raw.get('valign') or 'baseline')
    spacing, line_spacing = float(raw.get('spacing') or 1.0), float(raw.get('lineSpacing') or 1.0)
    if align not in ('left', 'centre', 'center', 'right') or valign not in ('baseline', 'bottom', 'middle', 'top'):
        raise ValueError('align is left, centre or right; valign baseline, bottom, middle or top')
    if not (0 < spacing <= 20 and 0 < line_spacing <= 20):
        raise ValueError('spacing and lineSpacing are factors above 0 (1 is the font\'s own)')
    if align != 'left':
        statement += f' align {align}'
    if valign != 'baseline':
        statement += f' valign {valign}'
    if spacing != 1.0:
        statement += f' spacing {spacing!r}'
    if line_spacing != 1.0 or '\\n' in text:
        statement += f' linespacing {line_spacing!r}'
    try:
        made = build(raw['plane'], [statement], [])
    except SketchError as failure:
        raise ValueError(str(failure)) from None
    profile = made['profile']
    origin, u, _, _ = _plane_axes(raw['plane'])
    along = [sum((p[i] - origin[i]) * u[i] for i in range(3)) for loop in profile['samples'] for p in loop]
    return {'profile': profile, 'width': (max(along) - min(along)) if along else 0.0}


# ---------------------------------------------------------------- projection onto curved faces (B8)
def _normal_projection(wires, solid):
    from OCP.BRepOffsetAPI import BRepOffsetAPI_NormalProjection
    projection = BRepOffsetAPI_NormalProjection(solid)
    for wire in wires:
        projection.Add(wire)
    from OCP.GeomAbs import GeomAbs_C2
    projection.SetParams(1e-6, 1e-6, GeomAbs_C2, 8, 64)
    projection.Build()
    if not projection.IsDone():
        raise ValueError('Open CASCADE could not project the curve onto the solid')
    return projection.Shape()


def _projection_target(raw):
    """The solid, or only its face nearest the point `face` when one is given; or, for `surface`, the surface itself (an open face, drawn on as on a skin)."""
    if isinstance(raw.get('surface'), dict) and not isinstance(raw.get('solid'), dict):
        from mtstudio.kernel.geometry_surface_recipes import surface_shape
        return surface_shape(raw['surface'], 'Projecting onto a surface')
    solid = _kernel().shape_of(raw['solid'])
    if isinstance(raw.get('face'), dict):
        from mtstudio.kernel.geometry_kernel import _point
        from mtstudio.kernel.geometry_surface_recipes import nearest
        return nearest(_faces(solid), list(_point(raw['face'], 'face')))
    return solid


def _projected(wires, raw, what):
    """Normal projection (each point to its nearest point of the target), or with a direction (dx, dy, dz) a projection along it
    (BRepProj_Projection, as light casts a shadow)."""
    target = _projection_target(raw)
    along = [float(raw.get(k) or 0.0) for k in ('dx', 'dy', 'dz')]
    if not any(along):
        return _result(_normal_projection(wires, target), what)
    from OCP.BRep import BRep_Builder
    from OCP.BRepProj import BRepProj_Projection
    from OCP.TopoDS import TopoDS_Compound
    from OCP.gp import gp_Dir
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    found = False
    for wire in wires:
        projection = BRepProj_Projection(wire, target, gp_Dir(*along))
        while projection.More():
            builder.Add(out, projection.Current())
            found = True
            projection.Next()
    if not found:
        raise ValueError(what)
    return _result(out, what)


def op_normal_project_curve(raw):
    return _projected([_curve_wire(raw['curve'])], raw, 'The curve does not project onto any face of the solid')


def _profile_wires(profile):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    from mtstudio.kernel.geometry_kernel import _sketch_edge
    loops = profile.get('loops')
    if not loops:
        points = [_vec(p) for p in profile.get('points') or []]
        return [_polyline_wire(points, closed=True)]
    wires = []
    for loop in loops:
        maker = BRepBuilderAPI_MakeWire()
        for segment in loop:
            maker.Add(_sketch_edge(segment, profile.get('normal') or [0.0, 0.0, 1.0]))
        wires.append(maker.Wire())
    return wires


def op_normal_project_profile(raw):
    return _projected(_profile_wires(raw['profile']), raw, 'The profile does not project onto any face of the solid')


def op_project_curve_to_surface(raw):
    return _projected([_curve_wire(raw['curve'])], raw, 'The curve does not project onto the surface: it is not over it along that direction')


def op_project_profile_to_surface(raw):
    return _projected(_profile_wires(raw['profile']), raw, 'The profile does not project onto the surface: it is not over it along that direction')


# ---------------------------------------------------------------- iso-parametric curves (N10)
def _faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    out, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        out.append(occ_face(explorer.Current()))
        explorer.Next()
    return out


def nearest_face(shape, point):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    best, found = None, None
    for face in _faces(shape):
        distance = BRepExtrema_DistShapeShape(vertex, face)
        if distance.IsDone() and (best is None or distance.Value() < best):
            best, found = distance.Value(), face
    if found is None:
        raise ValueError('The solid has no faces')
    return found


def op_iso_curve(raw):
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.BRepTools import BRepTools
    from OCP.Geom import Geom_TrimmedCurve
    shape = _kernel().shape_of(raw['solid'])
    face = nearest_face(shape, _vec(raw['at']))
    direction = str(raw.get('direction') or 'u').strip().lower()
    if direction not in ('u', 'v'):
        raise ValueError('direction is u or v')
    t = float(raw.get('fraction', 0.5))
    if not 0.0 <= t <= 1.0:
        raise ValueError('fraction is a fraction of the face, from 0 to 1')
    umin, umax, vmin, vmax = BRepTools.UVBounds_s(face)
    surface = BRep_Tool.Surface_s(face)
    if direction == 'u':
        curve, low, high = surface.UIso(umin + (umax - umin) * t), vmin, vmax
    else:
        curve, low, high = surface.VIso(vmin + (vmax - vmin) * t), umin, umax
    edge = BRepBuilderAPI_MakeEdge(Geom_TrimmedCurve(curve, low, high)).Edge()
    from mtstudio.kernel.geometry_section_curves import wire_samples, _length
    wire = BRepBuilderAPI_MakeWire(edge).Wire()
    length = _length(wire)
    samples = wire_samples(wire, length)
    out = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'iso curve', 'length': length, 'closed': False, 'segment_count': 1,
           'points': [{'coordinates': samples[0]}, {'coordinates': samples[-1]}], 'samples': samples}
    from mtstudio.kernel.geometry_section_curves import exact_recipe
    exact = exact_recipe(wire)
    if exact:
        out['curve_spec'] = exact
    return {'curve': out, 'length': length}


# ---------------------------------------------------------------- divide a curve (N11)
def op_divide_curve(raw):
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_UniformAbscissa
    count = int(raw.get('count') or 0)
    if not 1 <= count <= 10000:
        raise ValueError('count must be 1 to 10000 pieces')
    wire = _curve_wire(raw['curve'])
    curve = BRepAdaptor_CompCurve(wire)
    from mtstudio.kernel.geometry_section_curves import _length
    length = _length(wire)
    sampler = GCPnts_UniformAbscissa(curve, count + 1, -1.0)
    if not sampler.IsDone():
        raise ValueError('The curve could not be divided')
    points = []
    for i in range(1, sampler.NbPoints() + 1):
        p = curve.Value(sampler.Parameter(i))
        points.append({'coordinates': [p.X(), p.Y(), p.Z()]})
    return {'curve': raw['curve'], 'points': points, 'step': length / count}


# ---------------------------------------------------------------- outlines seen square onto a plane (N19, SC274)
def outline_edges(shape, plane, hidden=False):
    """The visible sharp edges and silhouettes of a shape seen along the plane's normal, flattened onto the plane: Open CASCADE edges
    in the plane's own (u, v, 0) frame."""
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    origin, u, v, n = _plane_axes(plane)
    algo = HLRBRep_Algo()
    algo.Add(shape)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(*origin), gp_Dir(*n), gp_Dir(*u))))
    algo.Update()
    algo.Hide()
    extract = HLRBRep_HLRToShape(algo)
    parts = [extract.VCompound(), extract.OutLineVCompound(), extract.Rg1LineVCompound()]
    if hidden:
        parts += [extract.HCompound(), extract.OutLineHCompound()]
    from mtstudio.kernel.geometry_section_curves import _edges
    from OCP.BRepLib import BRepLib
    out = []
    for part in parts:
        if part is not None and not part.IsNull():
            BRepLib.BuildCurves3d_s(part)
            out += _edges(part)
    return out


def outer_edges(shape, plane):
    """Those of outline_edges that bound the shadow of the shape on the plane: its outline and its through holes, no folds inside it (audit SK-075).
    The visible edges are parted where they cross; a part is kept when the line of sight meets the shape on one side of it and not on the other."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepAlgoAPI import BRepAlgoAPI_BuilderAlgo
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_section_curves import _edges
    from mtstudio.kernel.occ_compat import list_of_shape
    edges = outline_edges(shape, plane)
    if len(edges) > 1:
        listed, builder = list_of_shape(), BRepAlgoAPI_BuilderAlgo()
        for edge in edges:
            listed.Append(edge)
        builder.SetArguments(listed)
        builder.Build()
        if builder.IsDone():
            edges = _edges(builder.Shape())
    world, n = _local_to_world(plane), _plane_axes(plane)[3]
    meets = IntCurvesFace_ShapeIntersector()
    meets.Load(shape, 1e-7)

    def covered(p):
        meets.Perform(gp_Lin(gp_Pnt(*world(p)), gp_Dir(*n)), -1e6, 1e6)
        return meets.NbPnt() > 0
    out, seen = [], set()
    for edge in edges:
        curve, p, along = BRepAdaptor_Curve(edge), gp_Pnt(), gp_Vec()
        curve.D1(curve.FirstParameter() + (curve.LastParameter() - curve.FirstParameter()) * 0.4637, p, along)
        size = math.hypot(along.X(), along.Y())
        spot = (round(p.X(), 8), round(p.Y(), 8))
        if size < 1e-12 or spot in seen:
            continue
        seen.add(spot)
        step = (-along.Y() / size * 2e-6, along.X() / size * 2e-6)
        if covered((p.X() + step[0], p.Y() + step[1])) != covered((p.X() - step[0], p.Y() - step[1])):
            out.append(edge)
    return out


def _local_to_world(plane):
    origin, u, v, _ = _plane_axes(plane)
    return lambda p: [origin[i] + p[0] * u[i] + p[1] * v[i] for i in range(3)]


def _world_to_local(plane):
    origin, u, v, _ = _plane_axes(plane)
    return lambda p: [sum((p[i] - origin[i]) * u[i] for i in range(3)), sum((p[i] - origin[i]) * v[i] for i in range(3))]


def sketch_statements(edges, name, local, construction=True, start=1):
    """Sketch statements for edges given in the sketch's (u, v) frame (`local` maps a point to it): fixed points, lines, arcs and circles
    where the edge is one, a spline through points along it otherwise."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    rows, made, points = [], [], {}

    def point(p):
        key = (round(p[0], 9), round(p[1], 9))
        if key not in points:
            points[key] = f'{name}.p{len(points) + 1}'
            rows.append(f'point {points[key]} {p[0]!r} {p[1]!r} fixed')
        return points[key]
    for index, edge in enumerate(edges, start):
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        at = lambda t: local([curve.Value(t).X(), curve.Value(t).Y(), curve.Value(t).Z()])
        label = f'{name}.e{index}'
        a, b = at(first), at(last)
        kind = curve.GetType()
        if kind == GeomAbs_Line:
            if math.dist(a, b) < 1e-9:
                continue
            rows.append(f'line {label} {point(a)} {point(b)}')
        elif kind == GeomAbs_Circle:
            circle = curve.Circle()
            centre = local([circle.Location().X(), circle.Location().Y(), circle.Location().Z()])
            radius = circle.Radius()
            if math.dist(a, b) < 1e-9:
                rows += [f'circle {label} {point(centre)} {radius!r}', f'dim radius {label} {radius!r}']
            else:
                m = at((first + last) / 2)
                turn = (a[0] - centre[0]) * (m[1] - centre[1]) - (a[1] - centre[1]) * (m[0] - centre[0])
                rows.append(f'arc {label} {point(centre)} {point(a)} {point(b)}' + ('' if turn > 0 else ' cw'))
        else:
            spots = [at(first + (last - first) * i / 12) for i in range(13)]
            names = [point(spots[0])] + [point(s) for s in spots[1:-1]] + [point(spots[-1])]
            if len(set(names)) < 2:
                continue
            rows.append(f'spline {label} ' + ' '.join(names))
        made.append(label)
    if construction and made:
        rows.append('construction ' + ' '.join(made))
    return rows


def _flat_edges(edges, plane):
    """HLR edges (already in the projector's frame, z = 0) as they are; they are drawn in the plane's (u, v)."""
    return edges


def op_outline_projection(raw):
    shape = _kernel().shape_of(raw['solid'])
    plane = raw['plane']
    edges = outline_edges(shape, plane, hidden=bool(raw.get('hidden')))
    if not edges:
        raise ValueError('The solid has no outline seen from this plane')
    world = _local_to_world(plane)
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
    origin, u, v, n = _plane_axes(plane)
    move = gp_Trsf()
    move.SetTransformation(gp_Ax3(gp_Pnt(*origin), gp_Dir(*n), gp_Dir(*u)))
    move.Invert()
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for edge in edges:
        builder.Add(compound, edge)
    placed = moved_shape(compound, move)
    result = _result(placed, 'The solid has no outline seen from this plane')
    result['entities'] = sketch_statements(edges, 'ref', lambda p: [p[0], p[1]])
    del world
    return result


# ---------------------------------------------------------------- spun profile (SC279)
def _reach_along(segments, low, high, stations):
    """How far from the axis the furthest of `segments` [((along, across u, across v), (...))] is, all the way from `low` to `high`:
    [(along, reach)], with two places where it jumps (a shoulder). Between two corners of the mesh the furthest point lies on an edge of it,
    so the edges are followed, not only their ends: a plain cylinder has no corner between its two end faces and read as nothing there."""
    import bisect
    near = max((high - low) * 1e-9, 1e-12)
    marks = []
    for along in sorted({end[0] for segment in segments for end in segment} | {low + (high - low) * k / stations for k in range(stations + 1)}):
        if not marks or along - marks[-1] > near:
            marks.append(along)
    right, left, level = [0.0] * len(marks), [0.0] * len(marks), [0.0] * len(marks)      # just past a mark, just before it, and at it
    for a, b in segments:
        if a[0] > b[0]:
            a, b = b, a
        first, last = bisect.bisect_left(marks, a[0] - near), bisect.bisect_right(marks, b[0] + near) - 1
        if first >= last:
            level[first] = max(level[first], math.hypot(*a[1:]), math.hypot(*b[1:]))
            continue
        for k in range(first, last + 1):
            part = min(1.0, max(0.0, (marks[k] - a[0]) / (b[0] - a[0])))
            reach = math.hypot(a[1] + (b[1] - a[1]) * part, a[2] + (b[2] - a[2]) * part)
            if k < last:
                right[k] = max(right[k], reach)
            if k > first:
                left[k] = max(left[k], reach)
    out = []
    for k, along in enumerate(marks):
        before, after = left[k] if k else 0.0, right[k] if k + 1 < len(marks) else 0.0
        for reach in (before, max(level[k], before, after), after):
            if not out or out[-1] != (along, reach):
                out.append((along, reach))
    return out


def _fewest(spots, near):
    """The polyline with the places left out that lie within `near` of the straight run between the ones kept."""
    keep, todo = {0, len(spots) - 1}, [(0, len(spots) - 1)]
    while todo:
        first, last = todo.pop()
        (au, av), (bu, bv) = spots[first], spots[last]
        size = math.hypot(bu - au, bv - av)
        def off(k):
            pu, pv = spots[k][0] - au, spots[k][1] - av
            if size < 1e-12:
                return math.hypot(pu, pv)
            part = min(1.0, max(0.0, (pu * (bu - au) + pv * (bv - av)) / size ** 2))
            return math.hypot(pu - part * (bu - au), pv - part * (bv - av))
        worst = max(range(first + 1, last), key=off, default=None)
        if worst is not None and off(worst) > near:
            keep.add(worst)
            todo += [(first, worst), (worst, last)]
    return [spots[k] for k in sorted(keep)]


def op_spun_profile(raw):
    """The outline of a solid spun about an axis, on the plane through the axis: the furthest the solid reaches from the axis, all the way
    along it, from a fine mesh of the solid. Straight runs are one line each (a plain cylinder gives three), and `corners` are their ends."""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRep import BRep_Tool
    from OCP.TopLoc import TopLoc_Location
    shape = _kernel().shape_of(raw['solid'])
    start, end = _vec(raw['axis']['startPoint']), _vec(raw['axis']['endPoint'])
    axis = [b - a for a, b in zip(start, end)]
    length = math.sqrt(sum(c * c for c in axis))
    if length < TOLERANCE:
        raise ValueError('The axis needs two different points')
    d = [c / length for c in axis]
    origin, u, v, n = _plane_axes(raw['plane'])
    if abs(sum(a * b for a, b in zip(d, n))) > 1e-6:
        raise ValueError('The axis must lie in the plane')
    side = [n[1] * d[2] - n[2] * d[1], n[2] * d[0] - n[0] * d[2], n[0] * d[1] - n[1] * d[0]]      # in the plane, square to the axis
    BRepMesh_IncrementalMesh(shape, 2e-4, False, 0.1, True)
    segments = []
    for face in _faces(shape):
        location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, location)
        if mesh is None:
            continue
        trsf, spots = location.Transformation(), [None]
        for i in range(1, mesh.NbNodes() + 1):
            p = mesh.Node(i).Transformed(trsf)
            w = [p.X() - start[0], p.Y() - start[1], p.Z() - start[2]]
            spots.append((sum(a * b for a, b in zip(w, d)), sum(a * b for a, b in zip(w, side)), sum(a * b for a, b in zip(w, n))))
        pairs = set()
        for i in range(1, mesh.NbTriangles() + 1):
            a, b, c = mesh.Triangle(i).Get()
            pairs |= {(min(x, y), max(x, y)) for x, y in ((a, b), (b, c), (c, a))}
        segments += [(spots[a], spots[b]) for a, b in pairs]
    if not segments:
        raise ValueError('The solid could not be meshed')
    low, high = min(end[0] for s in segments for end in s), max(end[0] for s in segments for end in s)
    reaches = _reach_along(segments, low, high, int(raw.get('stations') or 200))
    corners = _fewest([(low, 0.0), *(spot for k, spot in enumerate(reaches) if 0 < k < len(reaches) - 1 or spot[1] > 0), (high, 0.0)], 2e-6)
    corners = [p for k, p in enumerate(corners) if not k or math.dist(p, corners[k - 1]) > 1e-9]
    place = lambda along, reach: [start[i] + along * d[i] + reach * side[i] for i in range(3)]
    outline = []      # what is drawn: the corners, with places between them
    for (a, r), (b, s) in zip(corners, corners[1:]):
        pieces = max(1, min(50, round(math.dist((a, r), (b, s)) / max(high - low, 1e-9) * 50)))
        outline += [place(a + (b - a) * k / pieces, r + (s - r) * k / pieces) for k in range(pieces)]
    outline.append(place(*corners[-1]))
    total = sum(math.dist(a, b) for a, b in zip(outline, outline[1:]))
    curve = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'spun profile', 'length': total, 'closed': False, 'segment_count': len(corners) - 1,
             'points': [{'coordinates': outline[0]}, {'coordinates': outline[-1]}], 'samples': outline}
    return {'curve': curve, 'radius': max(reach for _, reach in corners), 'corners': [place(*corner) for corner in corners]}


# ---------------------------------------------------------------- fitting smooth curves to a mesh section (SC281)
def _fit(loops):
    from OCP.GeomAPI import GeomAPI_PointsToBSpline
    from OCP.GeomAbs import GeomAbs_C2
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import harray1_pnt
    from mtstudio.kernel.geometry_section_curves import wire_samples
    wire, length, closed = loops[0]
    samples = wire_samples(wire, length)
    from mtstudio.kernel.occ_compat import _collections
    c = _collections()
    table = c.Array1_gp_Pnt(1, len(samples)) if c is not None else None
    if table is None:
        from OCP.TColgp import TColgp_Array1OfPnt
        table = TColgp_Array1OfPnt(1, len(samples))
    for i, p in enumerate(samples, 1):
        table.SetValue(i, gp_Pnt(*p))
    fit = GeomAPI_PointsToBSpline(table, 3, 8, GeomAbs_C2, 1e-7)
    if not fit.IsDone():
        raise ValueError('No smooth curve could be fitted to the section')
    curve = fit.Curve()
    first, last = curve.FirstParameter(), curve.LastParameter()
    count = max(32, len(samples))
    points = [[curve.Value(first + (last - first) * i / count).X(), curve.Value(first + (last - first) * i / count).Y(), curve.Value(first + (last - first) * i / count).Z()]
              for i in range(count + 1)]
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    deviation = max(GeomAPI_ProjectPointOnCurve(gp_Pnt(*p), curve).LowerDistance() for p in samples)
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.GeomAdaptor import GeomAdaptor_Curve
    fitted = GCPnts_AbscissaPoint.Length_s(GeomAdaptor_Curve(curve))
    out = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'fitted section', 'length': fitted, 'closed': closed, 'segment_count': curve.NbPoles(),
           'points': [{'coordinates': points[0]}, {'coordinates': points[-1]}], 'samples': points}
    return {'curve': out, 'length': fitted, 'deviation': deviation}


def _plane_section(shape, plane):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.geometry_section_curves import _section, loops_of
    origin, _, _, n = _plane_axes(plane)
    loops = loops_of(_section(shape, BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*origin), gp_Dir(*n))).Face()))
    if not loops:
        raise ValueError('The plane does not cut the body')
    return loops


def op_fit_section_curve(raw):
    return _fit(_plane_section(_kernel().shape_of(raw['solid']), raw['plane']))


def op_fit_mesh_file_section(raw):
    import os
    from OCP.StlAPI import StlAPI_Reader
    from OCP.TopoDS import TopoDS_Shape
    path = str(raw.get('file') or '')
    if not os.path.isfile(path):
        raise ValueError(f'There is no mesh file {path!r}')
    shape = TopoDS_Shape()
    if not StlAPI_Reader().Read(shape, path):
        raise ValueError(f'{path} could not be read as an STL mesh')
    return _fit(_plane_section(shape, raw['plane']))


# ---------------------------------------------------------------- a sketch that reads solids (SC274, SC275, SC276)
REFERENCE_WORDS = ('project', 'intersect', 'include', 'silhouette', 'spun', 'face', 'sketch', 'derived', 'curve', 'pierce', 'datum', 'spot')


LISTED = ('sketches', 'curves', 'axes', 'marks')      # the lists beside `references`: kernel.sketch_datums


def reference_statements(entities, references, plane, notes=None, corners=None, links=None, names=None, sketch=None, sizes=None, near=None, lost=None, others=None):
    """The statements with each reference statement written out as fixed construction (or, with `profile` last, profile) geometry:

        project NAME I [profile]       the outline of reference solid I seen square onto the sketch plane (visible edges and silhouettes)
        silhouette NAME I [profile]    the same, hidden edges too
        silhouette NAME I outer [profile]   only its outline and its through holes, no folds inside it (SK-075)
        intersect NAME I [profile]     where the sketch plane cuts reference I
        include NAME I [profile]       every edge of reference I, flattened straight onto the sketch plane
        face NAME I [profile]          the edges of reference I that lie in the sketch plane: the outline of the face the sketch is on
                                       (SolidWorks' Convert Entities): exact lines and arcs that follow the part when it changes
        spun NAME I AXIS [profile]     the outline reference I sweeps spinning about the sketch's line AXIS

    `others`: {'sketches', 'curves', 'axes', 'marks'}: the lists the statements sketch, curve, pierce, datum and spot read (kernel.sketch_datums).
    `... only e3 p7` takes the named edges and corners of those alone. `near`: the editor's click, which chooses them (_nearest), or with 'for' the edge that
    takes the place of a lost one. `lost`: a list the lost names are added to, whose last known places the sketch goes on with (SK-079).
    `... was e1:line:... e2:...` last says what the names stood for when the statement was written, so they stay on those
    edges when the solid's edges are numbered another way (kernel.sketch_links, audit SK-078). Three lists are added to when given: `notes`
    (what is not certain, in words), `corners` (the places of points kept for corners the solid no longer has), `links` (each statement as
    it is to be kept, with what its names stand for now). `names`: the editor's question, one statement at a time: the names the rest of the
    sketch uses; one nothing stands for now is then said in `notes`, so the sketch still opens and can be put right. `sketch`:
    the whole sketch's statements then, where spun looks for its axis. `sizes`: the sketch's (dimensions, angles, counts), which place that axis.
    """
    from mtstudio.kernel import sketch_datums, sketch_links
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.geometry_section_curves import _edges, _section
    from mtstudio.kernel.sketch import SketchError
    origin, u, v, n = _plane_axes(plane)
    local = _world_to_local(plane)
    out, shapes = [], {}
    for number, text in enumerate(entities, 1):
        tokens, only = str(text).split(), []
        if not tokens or tokens[0] not in REFERENCE_WORDS:
            out.append(text)
            continue
        was = tokens[tokens.index('was') + 1:] if 'was' in tokens[3:] else []
        if was:
            tokens = tokens[:tokens.index('was', 3)]
        kept = list(tokens)
        if 'only' in tokens[3:]:      # some of the edges and corners, by name (SK-073)
            at = tokens.index('only', 3)
            tokens, only = tokens[:at], tokens[at + 1:]
        where = f'Sketch statement {number} ("{" ".join(tokens)}")'
        profile = tokens[-1] == 'profile'
        words = tokens[:-1] if profile else tokens
        if len(words) < 3:
            raise SketchError(f'{where}: write {tokens[0]} NAME I' + (' AXIS' if tokens[0] == 'spun' else '') + ' [profile]')
        listed = sketch_datums.LISTS.get(tokens[0], 'references')
        values = references if listed == 'references' else (others or {}).get(listed) or []
        try:
            index = int(words[2])
            solid = values[index]
        except (ValueError, IndexError):
            raise SketchError(f'{where}: {words[2]} is not in the {listed} list ({len(values)} entries)') from None
        if listed == 'references' and index not in shapes:
            shapes[index] = _kernel().shape_of(solid)
        shape, name = shapes.get(index), words[1]
        if listed != 'references':
            try:
                rows = sketch_datums.statement_rows(tokens[0], name, solid, plane, profile, words[3:])
            except ValueError as failure:
                raise SketchError(f'{where}: {failure}') from None
        elif tokens[0] in ('project', 'silhouette'):
            edges = outer_edges(shape, plane) if words[3:] == ['outer'] else outline_edges(shape, plane, hidden=tokens[0] == 'silhouette')
            rows = sketch_statements(edges, name, lambda p: [p[0], p[1]], construction=not profile)
        elif tokens[0] == 'intersect':
            edges = _edges(_section(shape, BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*origin), gp_Dir(*n))).Face()))
            rows = sketch_statements(edges, name, local, construction=not profile)
        elif tokens[0] == 'include':
            rows = sketch_statements(_unique_edges(shape), name, local, construction=not profile)
        elif tokens[0] == 'face':
            rows = sketch_statements(_edges_in_plane(_unique_edges(shape), origin, n), name, local, construction=not profile)
        else:
            if len(words) != 4:
                raise SketchError(f'{where}: write spun NAME I AXIS [profile], AXIS a line of this sketch')
            axis = _axis_of(sketch or entities, words[3], where, sizes)
            world = _local_to_world(plane)
            spun = op_spun_profile({'solid': solid, 'axis': {'startPoint': {'coordinates': world(axis[0])}, 'endPoint': {'coordinates': world(axis[1])}},
                                    'plane': plane})
            rows, labels = [], []
            for i, s in enumerate(map(local, spun['corners']), 1):
                labels.append(f'{name}.p{i}')
                rows.append(f'point {labels[-1]} {s[0]!r} {s[1]!r} fixed')
            rows += [f'line {name}.e{i} {a} {b}' for i, (a, b) in enumerate(zip(labels, labels[1:]), 1)]
            if not profile:
                rows.append('construction ' + ' '.join(f'{name}.e{i}' for i in range(1, len(labels))))
        if not rows:
            raise SketchError(f'{where}: reference {index} gives nothing to bring into this sketch')
        if near is not None and not near.get('for'):      # the editor's click: the edge, loop or corner there (SK-073)
            only, was = _nearest(rows, name, near), []
            kept = [*tokens, 'only', *only]
        spots, remember = [], []
        spoken = [word for other in entities if other is not text for word in str(other).split()[1:]] if names is None else names
        used = {word[len(name) + 1:] for word in spoken if word.startswith(name + '.')} | set(only)
        if was:
            try:
                rows, said, gone, spots = sketch_links.keep_names(rows, name, was, used)
            except ValueError as failure:
                raise SketchError(f'{where}: "{failure}" after `was` cannot be read. Take out `was` and all after it, then open the sketch and finish it: '
                                  'it is written again') from None
            if gone and near is not None and near.get('for') in gone:      # Pick the new edge (SK-079): it takes the lost one's name
                picked = _nearest(rows, name, {**near, 'reach': 0})[0]
                try:
                    rows = sketch_links.relabel(rows, name, was, picked, near['for'], gone)
                except ValueError:
                    raise SketchError('The lost edge and the one you picked are not alike: pick a circle for a circle, and an open edge for an open one') from None
                gone = {one for one in gone if f'{name}.{one}' not in {row.split()[1] for row in rows}}
            if gone:      # the sketch goes on with the shape it had, and says so (SK-079)
                old, remember = sketch_links.last_known(was, name, gone, rows, not profile)
                rows += old
                if lost is not None:
                    lost += [f'{name}.{one}' for one in sorted(gone)]
                said.append(f'{" and ".join(f"{name}.{one}" for one in sorted(gone))} {"is" if len(gone) == 1 else "are"} no longer on the solid: the sketch uses '
                            f'the place {"it" if len(gone) == 1 else "they"} had. Open the sketch, right-click the brown edge and choose "Pick the new edge"')
            if notes is not None:
                notes += said
            if corners is not None:
                corners += [place for _, place in spots]
        elif used and notes is not None and names is None and listed == 'references':
            first = sorted(used)[0]
            notes.append(f'{name}.{first} is known only by its number, and the solid can number its edges another way when it changes. '
                         'Choose "Keep edges by place" in the Problems list, or open this sketch and finish it once: its edges are then kept by where they are')
        if links is not None and listed != 'references' and tokens[0] != 'curve':      # these names do not move: nothing to remember
            links.append(' '.join(kept))
        elif links is not None:
            links.append(' '.join([*kept, 'was', *sketch_links.memory(rows, name, only), *(word for word, _ in spots if word), *remember]))
        if only and corners is not None:      # a corner brought in to measure to is not a point drawn (a hole's place)
            corners += [tuple(float(x) for x in row.split()[2:4]) for row in rows if row.split()[0] == 'point' and row.split()[1][len(name) + 1:] in only]
        out += _only(rows, name, only, where) if only else rows
    return out


def _only(rows, name, only, where):
    """The rows of the named edges and corners, and the points those edges need."""
    from mtstudio.kernel.sketch import SketchError
    wanted, made = {f'{name}.{label}' for label in only}, {row.split()[1] for row in rows}
    absent = sorted(wanted - made)
    if absent:
        raise SketchError(f'{where}: {"that sketch has" if where.split(chr(34))[1].startswith("sketch ") else "there is"} no {" or ".join(absent)} now. Choose another edge')
    need = set(wanted)
    for row in rows:
        words = row.split()
        if words[0] not in ('point', 'construction', 'dim') and words[1] in wanted:
            need |= set(words[2:])
    out = []
    for row in rows:
        words = row.split()
        if words[0] == 'construction':
            words = ['construction', *(word for word in words[1:] if word in wanted)]
            if len(words) > 1:
                out.append(' '.join(words))
        elif words[2 if words[0] == 'dim' else 1] in (need if words[0] == 'point' else wanted):
            out.append(row)
    return out


def picked_reference(statement, solid, plane, near, **lists):
    """The linked statement and rows for a click on the part in the editor (SK-073): (rows, statement). The edges in the sketch's own plane are tried first, then
    what is seen through it, then every edge of the solid."""
    from mtstudio.kernel.sketch import SketchError
    from mtstudio.kernel.sketch_datums import LISTS
    words, failure = statement.split(), None
    listed = LISTS.get(words[0])
    for kind in (words[0],) if listed else ('face', 'project', 'include'):
        links = []
        try:
            return reference_statements([' '.join([kind, *words[1:]])], [solid], plane, near=near, links=links, others={listed: [solid]} if listed else None, **lists), links[0]
        except SketchError as refused:
            failure = failure if failure and 'branch' in str(failure) else refused
    raise SketchError(str(failure) if 'branch' in str(failure) else 'There is no edge of that body there. Click closer to one')


def _nearest(rows, name, near):
    """The names of the edge, the closed loop or the corner a click at near['at'] (u, v in metres) means. near['take']: 'edge' (a corner when the click is
    within near['reach'] of one), 'loop' (all that joins up with the edge, end to end)."""
    from mtstudio.kernel import sketch_links
    from mtstudio.kernel.sketch import SketchError, edge_samples, parse
    sketch, at, reach = parse(list(rows)), tuple(near['at']), float(near.get('reach') or 0)
    points = sketch['points']
    short = lambda label: label[len(name) + 1:]
    shapes = sketch_links.shapes_of(rows, name)
    if near.get('take') != 'loop':
        ends = [label for s in shapes for label in ([*s['ends'], *(x for x, _ in s['others'])] if s['kind'] != 'curve' else s['ends'])]
        corner = min(ends, key=lambda label: math.dist(points[f'{name}.{label}'], at), default=None)
        if corner and math.dist(points[f'{name}.{corner}'], at) <= reach:
            return [corner]

    def away(label):
        run = edge_samples(sketch['edges'][f'{name}.{label}'], points, {f'{name}.{s["label"]}': s['radius'] for s in shapes if s['kind'] == 'circle'})
        edge, best, inner = sketch['edges'][f'{name}.{label}'], math.inf, False
        for step, (a, b) in enumerate(zip(run, run[1:])):
            d = (b[0] - a[0], b[1] - a[1])
            long = d[0] * d[0] + d[1] * d[1]
            t = 0 if long == 0 else max(0.0, min(1.0, ((at[0] - a[0]) * d[0] + (at[1] - a[1]) * d[1]) / long))
            gap = math.dist(at, (a[0] + t * d[0], a[1] + t * d[1]))
            if gap < best:
                best, inner = gap, (step > 0 or t > 0) and (step < len(run) - 2 or t < 1)
        if edge['kind'] == 'circle' or edge['kind'] == 'arc' and inner:      # the samples are short straight pieces, inside the true round edge
            centre = points[edge['center']]
            return abs(math.dist(at, centre) - math.dist(run[0], centre))
        return best
    if not shapes:
        raise SketchError('There is no edge there')
    first = min((s['label'] for s in shapes), key=away)
    if reach and away(first) > 2 * reach:
        raise SketchError('There is no edge of that body there. Click closer to one')
    if near.get('take') != 'loop':
        return [first]
    loop, grown = {first}, True
    ends = {s['label']: set(s['ends']) for s in shapes}
    while grown:
        tips = set().union(*(ends[label] for label in loop))
        more = {label for label, its in ends.items() if its & tips} - loop
        loop, grown = loop | more, bool(more)
    meets = [label for one in loop for label in ends[one]]
    if any(meets.count(label) > 2 for label in meets):
        raise SketchError('The edges there branch, so there is no one loop. Click them one at a time')
    return [s['label'] for s in shapes if s['label'] in loop]


def _unique_edges(shape):
    """Each edge of the shape once: walking the faces lists an edge once for every face it bounds, so Include 3D and Face edges brought every
    edge in twice (sketch pass 7: 16 shapes for the 8 of a rounded rectangle)."""
    from mtstudio.kernel.geometry_kernel import _unique_edges as unique
    return unique(shape)


def _edges_in_plane(edges, origin, normal, tolerance=1e-6):
    """The edges every point of which (sampled) lies on the plane through origin with that normal (metres)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    kept = []
    for edge in edges:
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        spots = [curve.Value(first + (last - first) * i / 4) for i in range(5)]
        if not all(abs((p.X() - origin[0]) * normal[0] + (p.Y() - origin[1]) * normal[1] + (p.Z() - origin[2]) * normal[2]) <= tolerance for p in spots):
            continue
        kept.append(edge)
    return _in_loop_order(kept)


def _in_loop_order(edges, tolerance=1e-7):
    """The edges reordered so each loop runs end to end (an offset of them, or a chain picked from them, needs that order)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve

    def ends(edge):
        curve = BRepAdaptor_Curve(edge)
        a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
        return (a.X(), a.Y(), a.Z()), (b.X(), b.Y(), b.Z())
    rows = [(edge, *ends(edge)) for edge in edges]
    left, ordered = list(range(len(rows))), []
    while left:
        current = left.pop(0)
        ordered.append(rows[current][0])
        tip = rows[current][2]      # walk on from the end of the edge just placed
        while True:
            index = next((i for i in left if math.dist(rows[i][1], tip) <= tolerance or math.dist(rows[i][2], tip) <= tolerance), None)
            if index is None:
                break
            _, a, b = rows[index]
            tip = b if math.dist(a, tip) <= tolerance else a
            ordered.append(rows[index][0])
            left.remove(index)
    return ordered


def _axis_of(entities, name, where, sizes=None):
    """The two ends of the sketch's line `name`, where its own sizes put it (`sizes`: the dimensions, angles and counts). What is tied to the
    linked edges is left out: they come after the axis, so nothing of theirs can place it."""
    from mtstudio.kernel.sketch import SketchError, parse, solve, with_counts
    linked = tuple(f'{text.split()[1]}.' for text in map(str, entities) if text.split()[:1] and text.split()[0] in REFERENCE_WORDS and len(text.split()) > 1)
    own = [text for text in entities if str(text).split()[:1] and str(text).split()[0] not in REFERENCE_WORDS
           and not any(word.startswith(linked) for word in str(text).split()[1:] if linked)]
    dimensions, angles, counts = sizes or ([], [], [])
    try:
        sketch = parse(with_counts(own, counts), dimensions, angles)
    except (SketchError, IndexError) as failure:      # some other part of the sketch does not read: the build says so; here only the axis is wanted
        points = [text for text in own if str(text).split()[0] in ('point', 'line', 'axis')]
        try:
            sketch = parse(points, dimensions, angles)
        except SketchError:
            raise SketchError(f'{where}: the axis {name} cannot be placed: {failure}') from None
    edge = sketch['edges'].get(name)
    if edge is None or edge['kind'] not in ('line', 'axis'):
        raise SketchError(f'{where}: {name} is not a line of this sketch')
    places = sketch['points']
    if sizes and (dimensions or angles or not any('#' in str(text) or '@' in str(text) for text in own)):
        solved = solve(sketch, dimensions, angles=angles)
        places = {**places, **solved['points']} if solved['solved'] else places
    return [places[p] for p in edge['points']]


HELD_ROWS = ' | '


def held_still(raw):
    """The inputs of a locked sketch (studio/sketch_lock.py, SK-140): its plane and its linked edges as they were, whatever the part does now."""
    held, raw = [str(text) for text in raw['held']], {key: value for key, value in raw.items() if key not in ('held', 'origin', 'horizontal')}
    kept = {}
    for text in held:
        if text.startswith('plane '):
            at = [float(word) for word in text.split()[1:]]
            raw['plane'] = {'origin': at[:3], 'normal': at[3:6], 'xDirection': at[6:9]}
        else:
            name, _, rows = text.partition(' = ')
            kept[name] = [row for row in rows.split(HELD_ROWS) if row]
    out = []
    for text in raw['entities']:
        words = str(text).split()
        out += kept[words[1]] if len(words) > 1 and words[0] in REFERENCE_WORDS and words[1] in kept else [text]
    return {**raw, 'entities': out}


def op_reference_sketch(raw):
    from mtstudio.kernel import sketch_sizes
    raw, names = sketch_sizes.spread(raw)
    with sketch_sizes.named(names):
        return sketch_sizes.told(_reference_sketch(raw), names)


def _reference_sketch(raw):
    from mtstudio.kernel.sketch import SketchError, build
    try:
        notes, corners = [], []
        entities = reference_statements(list(raw['entities']), list(raw.get('references') or []), raw['plane'], notes, corners, others={key: raw.get(key) for key in LISTED},
                                        sizes=(raw.get('dimensions') or [], raw.get('angles') or [], raw.get('counts') or []))
        made = build(raw['plane'], entities, raw.get('dimensions') or [], raw.get('angles') or [], counts=raw.get('counts') or [], allow_construction=True)
    except SketchError as failure:
        raise ValueError(str(failure)) from None
    made['entities'] = entities
    if notes:
        said_on = made.get('profile') if isinstance(made.get('profile'), dict) else made.get('path')
        if isinstance(said_on, dict):
            said_on['warnings'] = [*said_on.get('warnings', []), *notes]
    if corners and (made.get('plane') or {}).get('sketchPoints'):      # a corner kept for its size only is not a point drawn (a hole's place)
        places = [_local_to_world(raw['plane'])(p) for p in corners]
        made['plane']['sketchPoints'] = [p for p in made['plane']['sketchPoints'] if min(math.dist(p, q) for q in places) > 1e-9]
    from mtstudio.kernel.geometry_surface_recipes import edges_of, curve_value
    from mtstudio.kernel.geometry_surface_options_more import chain_recipe
    from OCP.BRep import BRep_Tool
    included = []
    for line in raw['entities']:
        words = line.split()
        if words[:1] == ['include']:
            solid = raw['references'][int(words[2])]
            for edge in edges_of(_kernel().shape_of(solid)):
                if not BRep_Tool.Degenerated_s(edge):
                    included.append(curve_value(edge, chain_recipe([edge]), 'included edge'))
    made['included'] = included
    from mtstudio.kernel.geometry_kernel import _with_points   # the same outputs as Sketch: its lines and its points (the builder makes lines since ad8231f2)
    return _with_points(made)


# ---------------------------------------------------------------- 3D sketch (SC289)
def op_sketch_3d(raw):
    """A path through space from statements:

        point NAME X Y Z      a point (metres, or with a unit: 20mm)
        line NAME P Q         straight from P to Q
        arc NAME P M Q        the circular arc from P through M to Q
        spline NAME P1 ... Pn a smooth curve through the points
    The edges, in the order written, must join end to end; the path runs from the first point of the first edge. A sketch with sizes,
    relations, rounded corners or places on a part (audit SK-108 to SK-111) is made by kernel.sketch3d."""
    from mtstudio.kernel import sketch3d
    if sketch3d.ruled(raw['entities']):
        from mtstudio.kernel.sketch3d_links import finder
        path = sketch3d.build(raw['entities'], raw.get('dimensions') or [], raw.get('angles') or [], finder(*(raw.get(key) for key in ('references', 'picks', 'planes', 'axes', 'marks'))))
        return {'path': path, 'length': path['length']}
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.sketch import SketchError, _number, _spline_curve, no_point
    points, maker, count, order = {}, BRepBuilderAPI_MakeWire(), 0, []
    ends = []      # (place, the edge's name, its point's name): where two edges already meet a third one is a branch, which no path can follow

    def join(edge_name, *spots):
        for place, point_name in spots:
            here = [other for spot, other, _ in ends if math.dist(spot, place) < 1e-7]
            if len(here) >= 2:
                raise SketchError(f'{where}: {edge_name} branches off at point {point_name}, where {here[0]} and {here[1]} already meet. A 3D sketch is one path: '
                                  f'draw {edge_name} in a 3D sketch of its own')
            ends.append((place, edge_name, point_name))
    try:
        for number, text in enumerate(raw['entities'], 1):
            tokens, where = str(text).split(), f'3D sketch statement {number} ("{text}")'
            if not tokens:
                continue
            kind = tokens[0]
            at = lambda name: points[name] if name in points else (_ for _ in ()).throw(no_point(name, where, points, space=True))
            if kind == 'point':
                if len(tokens) not in (5, 7):
                    raise SketchError(f'{where}: write point NAME X Y Z, optionally followed by an axis or plane and a reference point')
                if len(tokens) == 7:
                    direction, anchor = tokens[5:]
                    if direction not in ('X', 'Y', 'Z', 'XY', 'XZ', 'YZ'):
                        raise SketchError(f'{where}: choose X, Y, Z, XY, XZ or YZ')
                    reference = [0, 0, 0] if anchor == '@origin' else at(anchor)
                points[tokens[1]] = [_number(t, where) for t in tokens[2:5]]
                if len(tokens) == 7:
                    points[tokens[1]] = [v if axis in direction else reference[i] for i, (axis, v) in enumerate(zip('XYZ', points[tokens[1]]))]
                continue
            if kind == 'line' and len(tokens) == 4:
                a, b = at(tokens[2]), at(tokens[3])
                join(tokens[1], (a, tokens[2]), (b, tokens[3]))
                edge = BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge()
                order += [a, b]
            elif kind == 'arc' and len(tokens) == 5:
                a, m, b = (at(t) for t in tokens[2:5])
                join(tokens[1], (a, tokens[2]), (b, tokens[4]))
                edge = BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*a), gp_Pnt(*m), gp_Pnt(*b)).Value()).Edge()
                order += [a, b]
            elif kind == 'spline' and len(tokens) >= 4:
                spots = [at(t) for t in tokens[2:]]
                join(tokens[1], (spots[0], tokens[2]), (spots[-1], tokens[-1]))
                edge = BRepBuilderAPI_MakeEdge(_spline_curve([tuple(p) for p in spots], False)).Edge()
                order += [spots[0], spots[-1]]
            else:
                from mtstudio.kernel import sketch_grammar
                raise SketchError(f'{where}: {sketch_grammar.usage_3d()}')
            maker.Add(edge)
            count += 1
            if not maker.IsDone():
                raise SketchError(f'{where}: this edge does not join the end of the path so far')
    except SketchError as failure:
        raise ValueError(str(failure)) from None
    if not count:
        raise ValueError('A 3D sketch needs at least one line, arc or spline')
    wire = maker.Wire()
    from mtstudio.kernel.geometry_section_curves import _length, wire_samples
    length = _length(wire)
    samples = wire_samples(wire, length)
    closed = math.dist(samples[0], samples[-1]) < 1e-9
    path = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': '3d sketch', 'length': length, 'closed': closed, 'segment_count': count,
            'points': [{'coordinates': p} for p in samples]}
    return {'path': path, 'length': length}


# ---------------------------------------------------------------- 2D fillet and chamfer of a profile (B2, ChFi2d)
def _corner_treatment(raw, chamfer):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    from OCP.ChFi2d import ChFi2d_ChamferAPI, ChFi2d_FilletAPI
    from OCP.TopExp import TopExp
    from OCP.BRep import BRep_Tool
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from OCP.BRepTools import BRepTools_WireExplorer
    from mtstudio.kernel.sketch_more import segments_of_wire
    profile = raw['profile']
    size = _kernel()._num(raw['distance' if chamfer else 'radius'], 'distance' if chamfer else 'radius', positive=True)
    normal = profile.get('normal') or [0.0, 0.0, 1.0]
    loops = []
    for wire in _profile_wires(profile):
        explorer, edges = BRepTools_WireExplorer(wire), []
        while explorer.More():
            edges.append(explorer.Current())
            explorer.Next()
        if len(edges) < 2:
            loops.append(segments_of_wire(wire))
            continue
        out, made_at = list(edges), [None] * len(edges)
        count = len(out)
        for i in range(count):
            first, second = out[i], out[(i + 1) % count]
            corner = BRep_Tool.Pnt_s(TopExp.LastVertex_s(first, True))
            if _smooth_corner(first, second):
                continue
            if chamfer:
                maker = ChFi2d_ChamferAPI(first, second)
                if not maker.Perform():
                    continue
                left, right = type(first)(), type(second)()
                try:
                    made = maker.Result(left, right, size, size)
                except Exception:      # noqa: BLE001 - OCCT throws when the cut does not fit
                    raise ValueError(f'A chamfer of {size * 1000:g} mm does not fit a corner of the profile') from None
            else:
                maker = ChFi2d_FilletAPI(first, second, gp_Pln(corner, gp_Dir(*normal)))
                if not maker.Perform(size) or maker.NbResults(corner) < 1:
                    raise ValueError(f'A fillet of {size * 1000:g} mm does not fit a corner of the profile')
                left, right = type(first)(), type(second)()
                made = maker.Result(corner, left, right, -1)
            if made.IsNull():
                continue
            out[i], out[(i + 1) % count] = left, right
            made_at[i] = made
        builder = BRepBuilderAPI_MakeWire()
        for edge, made in zip(out, made_at):
            builder.Add(edge)
            if made is not None:
                builder.Add(made)
        if not builder.IsDone():
            raise ValueError('The rounded outline could not be joined again')
        loops.append(segments_of_wire(builder.Wire()))
    return {'profile': {**profile, 'loops': loops, 'representation': 'sketch'}}


def _smooth_corner(first, second):
    """Whether two edges in a row already meet smoothly (a tangent joint has no corner to treat)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt, gp_Vec

    def tangent(edge, at_end):
        curve = BRepAdaptor_Curve(edge)
        reverse = edge.Orientation() == TopAbs_REVERSED
        t = curve.LastParameter() if at_end != reverse else curve.FirstParameter()
        p, d = gp_Pnt(), gp_Vec()
        curve.D1(t, p, d)
        return d.Reversed() if reverse else d
    a, b = tangent(first, True), tangent(second, False)
    return a.Magnitude() > 1e-12 and b.Magnitude() > 1e-12 and a.Angle(b) < math.radians(0.5)


def op_fillet_profile_2d(raw):
    return _corner_treatment(raw, chamfer=False)


def op_chamfer_profile_2d(raw):
    return _corner_treatment(raw, chamfer=True)


def _routing(*names):
    return {name: 'inputs.' + name for name in names}


KERNEL_OPS = {
    'textProfile': ({'plane': 'Plane', 'text': 'String', 'height': 'Length', 'font': 'String', 'angle': 'Angle', 'align': 'String', 'valign': 'String',
                     'spacing': 'Real', 'lineSpacing': 'Real'}, {'profile': 'ClosedProfile', 'width': 'Length'},
                    _routing('plane', 'text', 'height', 'font', 'angle', 'align', 'valign', 'spacing', 'lineSpacing'), op_text_profile,
                    'Text outlines as a closed profile (StdPrs_BRepTextBuilder, a system font from Font_FontMgr), for Extrude, Emboss and Engrave'),
    'normalProjectCurve': ({'curve': 'Curve', 'solid': 'Solid', 'face': 'Point', 'dx': 'Real', 'dy': 'Real', 'dz': 'Real'}, {'curve': 'Curve', 'length': 'Length', 'loops': 'Integer'},
                           _routing('curve', 'solid', 'face', 'dx', 'dy', 'dz'),
                           op_normal_project_curve, 'Open CASCADE normal projection of a curve onto the faces of a solid'),
    'normalProjectProfile': ({'profile': 'ClosedProfile', 'solid': 'Solid', 'face': 'Point', 'dx': 'Real', 'dy': 'Real', 'dz': 'Real'},
                             {'curve': 'Curve', 'length': 'Length', 'loops': 'Integer'}, _routing('profile', 'solid', 'face', 'dx', 'dy', 'dz'),
                             op_normal_project_profile, 'Open CASCADE normal projection of every loop of a sketch profile onto the faces of a solid'),
    'projectCurveToSurface': ({'curve': 'Curve', 'surface': 'Surface', 'dx': 'Real', 'dy': 'Real', 'dz': 'Real'}, {'curve': 'Curve', 'length': 'Length', 'loops': 'Integer'},
                              _routing('curve', 'surface', 'dx', 'dy', 'dz'), op_project_curve_to_surface,
                              'A curve laid on a surface: each point to its nearest point of the surface, or along a direction'),
    'projectProfileToSurface': ({'profile': 'ClosedProfile', 'surface': 'Surface', 'dx': 'Real', 'dy': 'Real', 'dz': 'Real'}, {'curve': 'Curve', 'length': 'Length', 'loops': 'Integer'},
                                _routing('profile', 'surface', 'dx', 'dy', 'dz'), op_project_profile_to_surface,
                                'A sketch laid on a surface: every loop of a closed profile projected onto it, or along a direction (sketch on a surface)'),
    'isoCurve': ({'solid': 'Solid', 'at': 'Point', 'direction': 'String', 'fraction': 'Real'}, {'curve': 'Curve', 'length': 'Length'},
                 _routing('solid', 'at', 'direction', 'fraction'), op_iso_curve, 'The u or v iso-parametric curve across the face of a solid nearest a point'),
    'divideCurve': ({'curve': 'Curve', 'count': 'Integer'}, {'curve': 'Curve', 'points': 'List<Point>', 'step': 'Length'}, _routing('curve', 'count'), op_divide_curve,
                    'Open CASCADE GCPnts_UniformAbscissa: points an equal length apart along a curve, both ends included'),
    'outlineProjection': ({'solid': 'Solid', 'plane': 'Plane', 'hidden': 'Boolean'}, {'curve': 'Curve', 'length': 'Length', 'loops': 'Integer', 'entities': 'List<String>'},
                          _routing('solid', 'plane', 'hidden'), op_outline_projection,
                          'Open CASCADE hidden-line removal: the outline of a solid seen square onto a plane, and sketch statements for it'),
    'spunProfile': ({'solid': 'Solid', 'axis': 'Line', 'plane': 'Plane', 'stations': 'Integer'}, {'curve': 'Curve', 'radius': 'Length'},
                    _routing('solid', 'axis', 'plane', 'stations'), op_spun_profile, 'The outline a solid sweeps spinning about an axis, on a plane through the axis'),
    'fitSectionCurve': ({'solid': 'Solid', 'plane': 'Plane'}, {'curve': 'Curve', 'length': 'Length', 'deviation': 'Length'}, _routing('solid', 'plane'),
                        op_fit_section_curve, 'A smooth B-spline (GeomAPI_PointsToBSpline) fitted through the section of a faceted solid by a plane'),
    'fitMeshFileSection': ({'file': 'String', 'plane': 'Plane'}, {'curve': 'Curve', 'length': 'Length', 'deviation': 'Length'}, _routing('file', 'plane'),
                           op_fit_mesh_file_section, 'A smooth B-spline fitted through the section of an STL mesh by a plane'),
    'referenceSketch': ({'plane': 'Plane', 'entities': 'List<String>', 'dimensions': 'List<Length>', 'angles': 'List<Angle>', 'counts': 'List<Integer>', 'sizes': 'List<Size>', 'references': 'List<Solid>',
                      'sketches': 'List<Plane>', 'curves': 'List<Curve>', 'axes': 'List<Line>', 'marks': 'List<Point>'},
                        {'profile': 'ClosedProfile', 'path': 'Curve', 'paths': 'List<Curve>', 'axis': 'Line', 'plane': 'Plane', 'entities': 'List<String>', 'included': 'List<Curve>', 'lines': 'List<Line>', 'points': 'List<Point>'},
                        _routing('plane', 'entities', 'dimensions', 'angles', 'counts', 'sizes', 'references', 'sketches', 'curves', 'axes', 'marks'), op_reference_sketch,
                        'A constrained sketch that also reads solids: project, silhouette, intersect, include and spun statements bring their edges in'),
    'sketch3D': ({'entities': 'List<String>', 'dimensions': 'List<Length>', 'angles': 'List<Angle>', 'references': 'List<Solid>', 'picks': 'List<Point>',
                  'planes': 'List<Plane>', 'axes': 'List<Line>', 'marks': 'List<Point>'},
                 {'path': 'Curve', 'length': 'Length'}, _routing('entities', 'dimensions', 'angles', 'references', 'picks', 'planes', 'axes', 'marks'), op_sketch_3d,
                 'A 3D sketch: points in space held by sizes and relations, joined by lines, arcs and splines into one path'),
    'filletProfile2d': ({'profile': 'ClosedProfile', 'radius': 'Length'}, {'profile': 'ClosedProfile'}, _routing('profile', 'radius'), op_fillet_profile_2d,
                        'Open CASCADE ChFi2d_FilletAPI: every corner of a closed profile rounded (lines, arcs and splines)'),
    'chamferProfile2d': ({'profile': 'ClosedProfile', 'distance': 'Length'}, {'profile': 'ClosedProfile'}, _routing('profile', 'distance'), op_chamfer_profile_2d,
                         'Open CASCADE ChFi2d_ChamferAPI: every corner of a closed profile cut back by a distance'),
}
