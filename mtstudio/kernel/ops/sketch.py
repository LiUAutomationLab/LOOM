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
    u, v, n = plane_basis(plane['normal'])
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
def op_spun_profile(raw):
    """The outline of a solid spun about an axis, on the plane through the axis: for each station along the axis, the furthest the solid
    reaches from it (and the nearest, for a bore), from a fine mesh of the solid."""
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
    stations = int(raw.get('stations') or 200)
    spots = []
    for face in _faces(shape):
        location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, location)
        if mesh is None:
            continue
        trsf = location.Transformation()
        for i in range(1, mesh.NbNodes() + 1):
            p = mesh.Node(i).Transformed(trsf)
            w = [p.X() - start[0], p.Y() - start[1], p.Z() - start[2]]
            t = sum(a * b for a, b in zip(w, d))
            r = math.sqrt(max(sum(c * c for c in w) - t * t, 0.0))
            spots.append((t, r))
    if not spots:
        raise ValueError('The solid could not be meshed')
    low, high = min(s[0] for s in spots), max(s[0] for s in spots)
    width = (high - low) / stations or 1e-6
    reach = [0.0] * (stations + 1)
    for t, r in spots:
        k = min(stations, int((t - low) / width))
        reach[k] = max(reach[k], r)
    outline = [[start[i] + (low + k * width) * d[i] + reach[k] * side[i] for i in range(3)] for k in range(stations + 1)]
    outline = [[start[i] + low * d[i] for i in range(3)]] + outline + [[start[i] + high * d[i] for i in range(3)]]
    total = sum(math.dist(a, b) for a, b in zip(outline, outline[1:]))
    curve = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'spun profile', 'length': total, 'closed': False, 'segment_count': len(outline) - 1,
             'points': [{'coordinates': outline[0]}, {'coordinates': outline[-1]}], 'samples': outline}
    return {'curve': curve, 'radius': max(reach)}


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
REFERENCE_WORDS = ('project', 'intersect', 'include', 'silhouette', 'spun', 'face')


def reference_statements(entities, references, plane):
    """The statements with each reference statement written out as fixed construction (or, with `profile` last, profile) geometry:

        project NAME I [profile]       the outline of reference solid I seen square onto the sketch plane (visible edges and silhouettes)
        silhouette NAME I [profile]    the same, hidden edges too
        intersect NAME I [profile]     where the sketch plane cuts reference I
        include NAME I [profile]       every edge of reference I, flattened straight onto the sketch plane
        face NAME I [profile]          the edges of reference I that lie in the sketch plane: the outline of the face the sketch is on
                                       (SolidWorks' Convert Entities): exact lines and arcs that follow the part when it changes
        spun NAME I AXIS [profile]     the outline reference I sweeps spinning about the sketch's line AXIS
    """
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.geometry_section_curves import _edges, _section
    from mtstudio.kernel.sketch import SketchError
    origin, u, v, n = _plane_axes(plane)
    local = _world_to_local(plane)
    out, shapes = [], {}
    for number, text in enumerate(entities, 1):
        tokens = str(text).split()
        if not tokens or tokens[0] not in REFERENCE_WORDS:
            out.append(text)
            continue
        where = f'Sketch statement {number} ("{text}")'
        profile = tokens[-1] == 'profile'
        words = tokens[:-1] if profile else tokens
        if len(words) < 3:
            raise SketchError(f'{where}: write {tokens[0]} NAME I' + (' AXIS' if tokens[0] == 'spun' else '') + ' [profile]')
        try:
            index = int(words[2])
            solid = references[index]
        except (ValueError, IndexError):
            raise SketchError(f'{where}: {words[2]} is not in the references list ({len(references)} entries)') from None
        if index not in shapes:
            shapes[index] = _kernel().shape_of(solid)
        shape, name = shapes[index], words[1]
        if tokens[0] in ('project', 'silhouette'):
            edges = outline_edges(shape, plane, hidden=tokens[0] == 'silhouette')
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
            axis = _axis_of(entities, words[3], where)
            world = _local_to_world(plane)
            spun = op_spun_profile({'solid': solid, 'axis': {'startPoint': {'coordinates': world(axis[0])}, 'endPoint': {'coordinates': world(axis[1])}},
                                    'plane': plane})
            spots = [local(p) for p in spun['curve']['samples']]
            rows, labels = [], []
            for i, s in enumerate(spots[::max(1, len(spots) // 60)] + [spots[-1]]):
                if labels and math.dist(s, [float(x) for x in rows[-1].split()[2:4]]) < 1e-9:
                    continue
                labels.append(f'{name}.p{i + 1}')
                rows.append(f'point {labels[-1]} {s[0]!r} {s[1]!r} fixed')
            rows += [f'line {name}.e{i} {a} {b}' for i, (a, b) in enumerate(zip(labels, labels[1:]), 1)]
            if not profile:
                rows.append('construction ' + ' '.join(f'{name}.e{i}' for i in range(1, len(labels))))
        if not rows:
            raise SketchError(f'{where}: reference {index} gives nothing to bring into this sketch')
        out += rows
    return out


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


def _axis_of(entities, name, where):
    from mtstudio.kernel.sketch import SketchError, parse
    sketch = parse([text for text in entities if str(text).split()[:1] and str(text).split()[0] not in REFERENCE_WORDS])
    edge = sketch['edges'].get(name)
    if edge is None or edge['kind'] not in ('line', 'axis'):
        raise SketchError(f'{where}: {name} is not a line of this sketch')
    return [sketch['points'][p] for p in edge['points']]


def op_reference_sketch(raw):
    from mtstudio.kernel.sketch import SketchError, build
    try:
        entities = reference_statements(list(raw['entities']), list(raw.get('references') or []), raw['plane'])
        made = build(raw['plane'], entities, raw.get('dimensions') or [], raw.get('angles') or [], allow_construction=True)
    except SketchError as failure:
        raise ValueError(str(failure)) from None
    made['entities'] = entities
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
    return made


# ---------------------------------------------------------------- 3D sketch (SC289)
def op_sketch_3d(raw):
    """A path through space from statements:

        point NAME X Y Z      a point (metres, or with a unit: 20mm)
        line NAME P Q         straight from P to Q
        arc NAME P M Q        the circular arc from P through M to Q
        spline NAME P1 ... Pn a smooth curve through the points
    The edges, in the order written, must join end to end; the path runs from the first point of the first edge."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.sketch import SketchError, _number, _spline_curve
    points, maker, count, order = {}, BRepBuilderAPI_MakeWire(), 0, []
    try:
        for number, text in enumerate(raw['entities'], 1):
            tokens, where = str(text).split(), f'3D sketch statement {number} ("{text}")'
            if not tokens:
                continue
            kind = tokens[0]
            at = lambda name: points[name] if name in points else (_ for _ in ()).throw(SketchError(f'{where}: there is no point {name}'))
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
                edge = BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge()
                order += [a, b]
            elif kind == 'arc' and len(tokens) == 5:
                a, m, b = (at(t) for t in tokens[2:5])
                edge = BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*a), gp_Pnt(*m), gp_Pnt(*b)).Value()).Edge()
                order += [a, b]
            elif kind == 'spline' and len(tokens) >= 4:
                spots = [at(t) for t in tokens[2:]]
                edge = BRepBuilderAPI_MakeEdge(_spline_curve([tuple(p) for p in spots], False)).Edge()
                order += [spots[0], spots[-1]]
            else:
                raise SketchError(f'{where}: write point NAME X Y Z, line NAME P Q, arc NAME P M Q or spline NAME P1 P2 ...')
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
    'referenceSketch': ({'plane': 'Plane', 'entities': 'List<String>', 'dimensions': 'List<Length>', 'angles': 'List<Angle>', 'references': 'List<Solid>'},
                        {'profile': 'ClosedProfile', 'path': 'Curve', 'paths': 'List<Curve>', 'axis': 'Line', 'plane': 'Plane', 'entities': 'List<String>', 'included': 'List<Curve>'},
                        _routing('plane', 'entities', 'dimensions', 'angles', 'references'), op_reference_sketch,
                        'A constrained sketch that also reads solids: project, silhouette, intersect, include and spun statements bring their edges in'),
    'sketch3D': ({'entities': 'List<String>'}, {'path': 'Curve', 'length': 'Length'}, _routing('entities'), op_sketch_3d,
                 'A 3D sketch: points in space joined by lines, arcs and splines into one path'),
    'filletProfile2d': ({'profile': 'ClosedProfile', 'radius': 'Length'}, {'profile': 'ClosedProfile'}, _routing('profile', 'radius'), op_fillet_profile_2d,
                        'Open CASCADE ChFi2d_FilletAPI: every corner of a closed profile rounded (lines, arcs and splines)'),
    'chamferProfile2d': ({'profile': 'ClosedProfile', 'distance': 'Length'}, {'profile': 'ClosedProfile'}, _routing('profile', 'distance'), op_chamfer_profile_2d,
                         'Open CASCADE ChFi2d_ChamferAPI: every corner of a closed profile cut back by a distance'),
}
