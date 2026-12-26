"""Surface quality on the exact B-rep: curvature map, minimum radius, zebra and reflection meshes, isocurves, curvature combs and the
continuity (G0 / G1 / G2) between neighbouring faces.

Everything is read from the exact surfaces and curves (BRepLProp_SLProps, BRepLProp_CLProps, the faces' own parameter lines), never from the
preview triangles: a mesh is made only to carry the values to the viewer. Each analysis triangulates a *copy* of the shape, so the preview and
export meshes of the shared shape are never changed.

Signs: curvature is given against the outward normal of the solid, so a convex bulge (the outside of a cylinder or sphere) is positive and a
hollow (the inside of a hole) is negative. A cylinder of radius r reads 1/r across and 0 along; a sphere 1/r both ways.

Results are plain dicts with lists of floats, in metres, in the model's axes: they go to the viewer as JSON (ui/src/analysisOverlays.js).
"""
from __future__ import annotations

import math

CLASS_COLOURS = {'G0': '#d9453b', 'G1': '#e8b030', 'G2': '#3aa05a'}


# ---------------------------------------------------------------- shared helpers
def faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    found, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        found.append(occ_face(explorer.Current()))
        explorer.Next()
    return found


def unique_edges(shape):
    """Each edge once (an edge shared by two faces is listed by TopExp_Explorer twice)."""
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import indexed_map_of_shape, occ_edge
    found = indexed_map_of_shape()
    TopExp.MapShapes_s(shape, TopAbs_EDGE, found)
    return [occ_edge(found.FindKey(i)) for i in range(1, found.Extent() + 1)]


def size_of(shape):
    """The diagonal of the shape's bounding box, in metres (1 for an empty shape)."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    if box.IsVoid():
        return 1.0
    x0, y0, z0, x1, y1, z1 = bbox_limits(box)
    return math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2) or 1.0


def copy_of(shape):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    return BRepBuilderAPI_Copy(shape, True, False).Shape()


def _xyz(item):
    return [item.X(), item.Y(), item.Z()]


class Node:
    """One mesh node of an analysis mesh, handed to a value function: the face, its index, the surface properties set at (u, v), the point
    and the outward unit normal (None where the surface has no normal, at the apex of a cone)."""
    __slots__ = ('face', 'face_index', 'props', 'u', 'v', 'point', 'normal', 'reversed')


def analysis_mesh(shape, value=None, *, deflection=None, angular=0.25, max_nodes=150000):
    """Triangulate a copy of `shape` and evaluate the exact surface at every node.

    Returns {'positions', 'normals', 'indices', 'values', 'face_ends'}: flat lists (3 numbers a position or normal, 3 indices a triangle), one
    value per node from value(node) when given, and face_ends[k] = the number of triangles up to and including face k."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.ShapeAnalysis import ShapeAnalysis_Surface
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel.kernel_options import triangulate
    work = copy_of(shape)
    size = size_of(work)
    triangulate(work, deflection or max(size * 0.0025, 1e-6), angular)
    positions, normals, indices, values, face_ends = [], [], [], [], []
    node = Node()
    for face_index, face in enumerate(faces(work)):
        location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, location)
        if mesh is None:
            face_ends.append(len(indices) // 3)
            continue
        if len(positions) // 3 + mesh.NbNodes() > max_nodes:
            raise ValueError(f'The analysis mesh would have more than {max_nodes} points: analyse fewer bodies at a time')
        surface = BRepAdaptor_Surface(face)
        props = BRepLProp_SLProps(surface, 2, 1e-9)
        reverse = face.Orientation() == TopAbs_REVERSED
        transform = location.Transformation()
        projector = None if mesh.HasUVNodes() else ShapeAnalysis_Surface(BRep_Tool.Surface_s(face))
        base = len(positions) // 3
        node.face, node.face_index, node.props, node.reversed = face, face_index, props, reverse
        for i in range(1, mesh.NbNodes() + 1):
            point = mesh.Node(i).Transformed(transform)
            if projector is None:
                uv = mesh.UVNode(i)
            else:
                uv = projector.ValueOfUV(point, 1e-7)
            u, v = uv.X(), uv.Y()
            props.SetParameters(u, v)
            normal = None
            if props.IsNormalDefined():
                direction = props.Normal()
                normal = [-direction.X(), -direction.Y(), -direction.Z()] if reverse else _xyz(direction)
            node.u, node.v, node.point, node.normal = u, v, _xyz(point), normal
            positions.extend(node.point)
            normals.extend(normal or [0.0, 0.0, 0.0])
            if value is not None:
                values.append(value(node))
        triangle = mesh.Triangle
        for i in range(1, mesh.NbTriangles() + 1):
            a, b, c = triangle(i).Get()
            if reverse:
                b, c = c, b
            indices.extend((base + a - 1, base + b - 1, base + c - 1))
        face_ends.append(len(indices) // 3)
    return {'positions': positions, 'normals': normals, 'indices': indices, 'values': values, 'face_ends': face_ends}


def principal_curvatures(props, reverse):
    """(k1, k2) at the point props is set to, signed against the outward normal (convex positive), or None where undefined."""
    if not props.IsCurvatureDefined():
        return None
    k1, k2 = props.MaxCurvature(), props.MinCurvature()
    # Open CASCADE's curvature is positive where the surface bends toward its normal (a hollow, seen from the normal's side). Outward
    # normals make a convex bulge bend away from them, so the sign is turned: convex reads positive.
    sign = 1.0 if reverse else -1.0
    return sign * k1, sign * k2


# ---------------------------------------------------------------- curvature map and minimum radius
CURVATURE_KINDS = ('gaussian', 'mean', 'maximum', 'minimum', 'radius')
FLAT_RADIUS = 10.0      # the radius shown where the surface is flat (or nearly), in metres


def curvature_map(shape, kind='gaussian', *, deflection=None):
    """Curvature at every node: 'gaussian' (k1 k2, 1/m2), 'mean' ((k1 + k2) / 2, 1/m), 'maximum' and 'minimum' (the larger and smaller principal
    curvature, 1/m). With the exact range and a display range that leaves out the extreme 2 % at each end."""
    if kind not in CURVATURE_KINDS:
        raise ValueError('Curvature must be one of: ' + ', '.join(CURVATURE_KINDS))

    def value(node):
        found = principal_curvatures(node.props, node.reversed)
        if found is None:
            return 0.0
        k1, k2 = max(found), min(found)
        if kind == 'radius':      # the tightest radius of curvature there (either sign), FLAT_RADIUS where it is flat
            tightest = max(abs(k1), abs(k2))
            return min(1.0 / tightest, FLAT_RADIUS) if tightest > 1e-12 else FLAT_RADIUS
        return {'gaussian': k1 * k2, 'mean': (k1 + k2) / 2, 'maximum': k1, 'minimum': k2}[kind]

    mesh = analysis_mesh(shape, value, deflection=deflection)
    values = mesh['values']
    low, high = (min(values), max(values)) if values else (0.0, 0.0)
    ordered = sorted(values)
    shown = [ordered[int(len(ordered) * 0.02)], ordered[min(len(ordered) - 1, int(len(ordered) * 0.98))]] if ordered else [0.0, 0.0]
    if shown[0] == shown[1]:
        shown = [shown[0] - 1e-9, shown[1] + 1e-9]
    unit = '1/m2' if kind == 'gaussian' else 'm' if kind == 'radius' else '1/m'
    label = 'Radius of curvature' if kind == 'radius' else f'{kind.capitalize()} curvature ({unit})'
    return {'mesh': mesh, 'kind': kind, 'min': low, 'max': high,
            'legend': {'type': 'range', 'min': shown[0], 'max': shown[1], 'unit': unit, 'label': label, 'diverging': kind != 'radius'}}


def minimum_radius(shape, *, limit=None, deflection=None):
    """The smallest radius of curvature on the surface (1 / the largest principal curvature, either sign) and where it is; per node, the radius
    there (a flat point reads as infinitely large, kept as None in 'min' rows, shown as the display ceiling). With `limit` (metres) every node
    under it is flagged: a sheet bent tighter than its minimum bend radius, a fillet too small to mill with the cutter."""
    best = {'radius': math.inf, 'point': None, 'concave': False}

    def value(node):
        found = principal_curvatures(node.props, node.reversed)
        if found is None:
            return math.inf
        k = max(found, key=abs)
        if abs(k) < 1e-12:
            return math.inf
        radius = 1.0 / abs(k)
        if radius < best['radius']:
            best.update(radius=radius, point=list(node.point), concave=k < 0)
        return radius

    mesh = analysis_mesh(shape, value, deflection=deflection)
    size = size_of(shape)
    ceiling = max(size, (limit or 0) * 4)
    mesh['values'] = [min(r, ceiling) for r in mesh['values']]
    report = {'mesh': mesh, 'min_radius_m': None if best['radius'] == math.inf else best['radius'], 'at_m': best['point'], 'concave': best['concave']}
    if limit:
        report['limit_m'] = limit
        report['under_limit'] = sum(1 for r in mesh['values'] if r < limit)
        report['legend'] = {'type': 'bands', 'unit': 'm', 'label': 'Radius of curvature', 'bands': [
            {'upto': limit, 'color': '#d9453b', 'label': f'Tighter than {limit * 1000:g} mm'}, {'upto': None, 'color': '#3aa05a', 'label': 'Radius large enough'}]}
    else:
        report['legend'] = {'type': 'range', 'min': report['min_radius_m'] or 0, 'max': ceiling, 'unit': 'm', 'label': 'Radius of curvature', 'reverse': True}
    return report


def normals_mesh(shape, *, deflection=None):
    """A fine mesh with the exact surface normal at every node: what the zebra stripes and the reflection map are drawn on."""
    size = size_of(shape)
    return {'mesh': analysis_mesh(shape, deflection=deflection or max(size * 0.0012, 1e-6), angular=0.12)}


# ---------------------------------------------------------------- isocurves
def _iso_length(surface, fixed, along_u, start, end):
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.GeomAdaptor import GeomAdaptor_Curve
    curve = surface.VIso(fixed) if along_u else surface.UIso(fixed)
    if end - start <= 0:
        return 0.0
    return GCPnts_AbscissaPoint.Length_s(GeomAdaptor_Curve(curve, start, end))


def isocurves(shape, *, count=8, samples=64):
    """The faces' own parameter lines: `count` lines of constant u and `count` of constant v across each face, trimmed to the face (a hole in a
    face breaks a line in two). Each run: its points, which parameter is fixed, and its exact length along the surface."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepTools import BRepTools
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    from OCP.gp import gp_Pnt2d
    count, samples = max(1, int(count)), max(4, int(samples))
    lines = []
    for face_index, face in enumerate(faces(shape)):
        umin, umax, vmin, vmax = BRepTools.UVBounds_s(face)
        surface, geom = BRepAdaptor_Surface(face), BRep_Tool.Surface_s(face)
        classifier = BRepClass_FaceClassifier()
        flat = surface.GetType() == GeomAbs_Plane
        for along_u in (False, True):     # False: u fixed, the line runs along v; True: v fixed, it runs along u
            low, high = (umin, umax) if along_u else (vmin, vmax)
            fixed_low, fixed_high = (vmin, vmax) if along_u else (umin, umax)
            for k in range(1, count + 1):
                fixed = fixed_low + (fixed_high - fixed_low) * k / (count + 1)
                run, start = [], None
                for s in range(samples + 1):
                    t = low + (high - low) * s / samples
                    u, v = (t, fixed) if along_u else (fixed, t)
                    classifier.Perform(face, gp_Pnt2d(u, v), 1e-7)
                    inside = classifier.State() in (TopAbs_IN, TopAbs_ON)
                    if inside:
                        if start is None:
                            start = t
                        run.append((t, _xyz(surface.Value(u, v))))
                    if (not inside or s == samples) and run:
                        if len(run) > 1:
                            drawn = [run[0][1], run[-1][1]] if flat else [p for _, p in run]     # a line on a plane is straight: its ends draw it
                            lines.append({'face': face_index, 'fixed': 'v' if along_u else 'u', 'parameter': fixed, 'points': drawn,
                                          'length_m': _iso_length(geom, fixed, along_u, start, run[-1][0])})
                        run, start = [], None
    return {'lines': lines, 'count': len(lines)}


# ---------------------------------------------------------------- control points
def control_nets(shape, *, most=60):
    """Each face's own surface as its maker drew it: the kind, the degree each way, the grid of control points (poles) and the spans between
    knots. A B-spline or Bezier face gives its net (at most `most` points a side; a finer net is thinned for drawing); other faces only their kind."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_BezierSurface, GeomAbs_BSplineSurface, GeomAbs_SurfaceOfExtrusion, GeomAbs_SurfaceOfRevolution
    from OCP.GeomConvert import GeomConvert
    from OCP.TopLoc import TopLoc_Location
    names = {GeomAbs_BSplineSurface: 'B-spline', GeomAbs_BezierSurface: 'Bezier', GeomAbs_SurfaceOfExtrusion: 'extruded curve (as a B-spline)',
             GeomAbs_SurfaceOfRevolution: 'turned curve (as a B-spline)'}
    rows = []
    for index, face in enumerate(faces(shape)):
        adaptor = BRepAdaptor_Surface(face)
        kind = adaptor.GetType()
        if kind not in names:
            rows.append({'face': index, 'kind': str(kind).rsplit('_', 1)[-1].lower(), 'degree': None, 'poles': None, 'spans': None, 'net': None})
            continue
        if kind == GeomAbs_BSplineSurface:
            surface = adaptor.BSpline()
        elif kind == GeomAbs_BezierSurface:
            surface = adaptor.Bezier()
        else:      # a curve swept straight or round: its own curve's points, carried along
            from OCP.BRepTools import BRepTools
            from OCP.Geom import Geom_RectangularTrimmedSurface
            u0, u1, v0, v1 = BRepTools.UVBounds_s(face)      # the face's own piece: an extruded curve's surface runs on without end
            surface = GeomConvert.SurfaceToBSplineSurface_s(Geom_RectangularTrimmedSurface(BRep_Tool.Surface_s(face, TopLoc_Location()), u0, u1, v0, v1))
        location = TopLoc_Location()
        BRep_Tool.Surface_s(face, location)
        move = location.Transformation()
        nu, nv = surface.NbUPoles(), surface.NbVPoles()
        step_u, step_v = max(1, math.ceil(nu / most)), max(1, math.ceil(nv / most))
        net = [[_xyz(surface.Pole(i, j).Transformed(move)) for j in range(1, nv + 1, step_v)] for i in range(1, nu + 1, step_u)]
        spans = [surface.NbUKnots() - 1, surface.NbVKnots() - 1] if hasattr(surface, 'NbUKnots') else [1, 1]
        rows.append({'face': index, 'kind': names[adaptor.GetType()], 'degree': [surface.UDegree(), surface.VDegree()], 'poles': [nu, nv], 'spans': spans,
                     'rational': bool(surface.IsURational() or surface.IsVRational()), 'net': net, 'thinned': step_u > 1 or step_v > 1})
    return rows


# ---------------------------------------------------------------- curvature combs
def smooth_section(shape, origin, normal):
    """The outline a plane cuts through a shape, as smooth curves (the kernel's approximation on): without it a cut through a free form comes
    back as straight pieces, which have no curvature to comb."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    cut = BRepAlgoAPI_Section(shape, gp_Pln(gp_Pnt(*origin), gp_Dir(*normal)), False)
    cut.Approximation(True)
    cut.Build()
    return cut.Shape()


def curvature_combs(shape, *, samples=40, scale=None):
    """A comb on every curved edge: at each sample a tooth from the edge along its curvature normal (away from the centre of curvature),
    as long as the curvature times `scale`, and the line through the tooth ends. Straight edges have no comb. The automatic scale makes
    the longest tooth a tenth of the model's size."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepLProp import BRepLProp_CLProps
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.gp import gp_Dir
    samples = max(4, int(samples))
    rows = []
    for edge_index, edge in enumerate(unique_edges(shape)):
        if BRep_Tool.Degenerated_s(edge):
            continue
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        props = BRepLProp_CLProps(curve, 2, 1e-9)
        teeth = []
        for s in range(samples + 1):
            t = first + (last - first) * s / samples
            props.SetParameter(t)
            point = _xyz(props.Value())
            k = props.Curvature() if props.IsTangentDefined() else 0.0
            way = [0.0, 0.0, 0.0]
            if k > 1e-12:
                normal = gp_Dir()
                props.Normal(normal)
                way = [-normal.X(), -normal.Y(), -normal.Z()]     # Open CASCADE's normal points to the centre: the comb stands outside
            teeth.append((point, k, way))
        top = max(k for _, k, _ in teeth)
        if top <= 1e-12:
            continue
        rows.append({'edge': edge_index, 'length_m': GCPnts_AbscissaPoint.Length_s(curve), 'max_curvature': top,
                     'min_radius_m': 1.0 / top, 'min_curvature': min(k for _, k, _ in teeth), 'teeth': teeth})
    size = size_of(shape)
    if scale is None:
        top = max((row['max_curvature'] for row in rows), default=0.0)
        scale = (0.1 * size / top) if top else 1.0
    lines = []
    for row in rows:
        ends = [[p + w * k * scale for p, w in zip(point, way)] for point, k, way in row['teeth']]
        row['segments'] = [[point, end] for (point, _, _), end in zip(row['teeth'], ends)]
        row['envelope'] = ends
        row['curvatures'] = [k for _, k, _ in row['teeth']]      # the comb as numbers, for agents (surface.comb)
        row['ways'] = [way for _, _, way in row['teeth']]
        del row['teeth']
        lines.append(row)
    return {'combs': lines, 'scale': scale}


# ---------------------------------------------------------------- continuity between faces
def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _unit(a):
    length = math.sqrt(_dot(a, a))
    return [c / length for c in a] if length > 1e-15 else None


def _normal_curvature(props, reverse, across):
    """The surface's curvature in the direction `across` (unit, tangent to the surface), convex positive: Euler's k1 cos2 + k2 sin2."""
    from OCP.gp import gp_Dir
    if not props.IsCurvatureDefined():
        return None
    if props.IsUmbilic():
        k1 = k2 = props.MaxCurvature()
        cos2 = 1.0
    else:
        dmax, dmin = gp_Dir(), gp_Dir()
        props.CurvatureDirections(dmax, dmin)
        k1, k2 = props.MaxCurvature(), props.MinCurvature()
        cos2 = _dot(across, _xyz(dmax)) ** 2
    k = k1 * cos2 + k2 * (1 - cos2)
    return k if reverse else -k


GEOMABS_NAMES = ('C0', 'G1', 'C1', 'G2', 'C2', 'C3', 'CN')


def continuity(shape, *, angle_tolerance_deg=0.1, curvature_tolerance=0.02, samples=12, near=None):
    """For every edge between two different faces: how smoothly they meet, measured along the edge.

    G0: they meet at an angle (more than `angle_tolerance_deg` between their normals somewhere along the edge), as on a box.
    G1: tangent, but the curvature across the edge jumps (more than `curvature_tolerance` relative, or 1e-3 / the model size absolute), as where a
        round fillet meets a flat face. G2: tangent and the curvature matches too. Also Open CASCADE's own stored regularity of each edge after
    BRepLib.EncodeRegularity (C0, G1, C1, ...), the largest angle and curvature jump found, and the gap between the faces (should be 0).
    """
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d, BRepAdaptor_Surface
    from OCP.BRepLib import BRepLib
    from OCP.BRepLProp import BRepLProp_CLProps, BRepLProp_SLProps
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import occ_edge, occ_face, shape_ancestor_map
    work = copy_of(shape)
    size = size_of(work)
    BRepLib.EncodeRegularity_s(work, math.radians(angle_tolerance_deg))
    ancestors = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(work, TopAbs_EDGE, TopAbs_FACE, ancestors)
    rows, counts = [], {'G0': 0, 'G1': 0, 'G2': 0}
    keep = None
    if near:      # only the edges nearest the given points (picked edges)
        from mtstudio.kernel.geometry_surface_recipes import distance, vertex
        candidates = [index for index in range(1, ancestors.Extent() + 1) if not BRep_Tool.Degenerated_s(occ_edge(ancestors.FindKey(index)))]
        keep = {min(candidates, key=lambda i: distance(occ_edge(ancestors.FindKey(i)), vertex(list(point)))) for point in near} if candidates else set()
    for index in range(1, ancestors.Extent() + 1):
        edge = occ_edge(ancestors.FindKey(index))
        if BRep_Tool.Degenerated_s(edge) or (keep is not None and index not in keep):
            continue
        neighbours = []
        for face in ancestors.FindFromIndex(index):
            face = occ_face(face)
            if not any(face.IsSame(other) for other in neighbours):
                neighbours.append(face)
        if len(neighbours) != 2:
            continue      # a seam (the face meets itself) or a free edge
        first_face, second_face = neighbours
        curve = BRepAdaptor_Curve(edge)
        c_props = BRepLProp_CLProps(curve, 1, 1e-9)
        sides = []
        for face in neighbours:
            surface = BRepAdaptor_Surface(face)
            sides.append((BRepAdaptor_Curve2d(edge, face), surface, BRepLProp_SLProps(surface, 2, 1e-9), face.Orientation() == TopAbs_REVERSED))
        start, end = curve.FirstParameter(), curve.LastParameter()
        worst_angle, worst_jump, worst_gap = 0.0, 0.0, 0.0
        points = [_xyz(curve.Value(start + (end - start) * s / samples)) for s in range(samples + 1)]     # the line drawn along the edge
        for s in range(samples + 1):
            t = start + (end - start) * (s + 0.5) / (samples + 1)
            c_props.SetParameter(t)
            tangent = None
            if c_props.IsTangentDefined():
                direction = __import__('OCP.gp', fromlist=['gp_Dir']).gp_Dir()
                c_props.Tangent(direction)
                tangent = _xyz(direction)
            found = []
            for pcurve, surface, props, reverse in sides:
                uv = pcurve.Value(t)
                props.SetParameters(uv.X(), uv.Y())
                if not props.IsNormalDefined():
                    found = None
                    break
                normal = _xyz(props.Normal())
                if reverse:
                    normal = [-c for c in normal]
                across = _unit(_cross(normal, tangent)) if tangent else None
                found.append((normal, _xyz(props.Value()), _normal_curvature(props, reverse, across) if across else None))
            if not found:
                continue
            (n1, p1, k1), (n2, p2, k2) = found
            worst_angle = max(worst_angle, math.degrees(math.acos(max(-1.0, min(1.0, _dot(n1, n2))))))
            worst_gap = max(worst_gap, math.dist(p1, p2))
            if k1 is not None and k2 is not None:
                worst_jump = max(worst_jump, abs(k1 - k2) / max(abs(k1), abs(k2), 1e-3 / size) if max(abs(k1), abs(k2)) > 1e-3 / size else 0.0)
        kind = 'G0' if worst_angle > angle_tolerance_deg else ('G1' if worst_jump > curvature_tolerance else 'G2')
        counts[kind] += 1
        stored = BRep_Tool.Continuity_s(edge, first_face, second_face)
        rows.append({'edge': index - 1, 'class': kind, 'stored': GEOMABS_NAMES[int(stored)] if 0 <= int(stored) < len(GEOMABS_NAMES) else str(stored),
                     'max_angle_deg': worst_angle, 'curvature_jump': worst_jump, 'gap_m': worst_gap, 'points': points, 'color': CLASS_COLOURS[kind]})
    return {'edges': rows, 'counts': counts, 'angle_tolerance_deg': angle_tolerance_deg, 'curvature_tolerance': curvature_tolerance,
            'legend': {'type': 'classes', 'classes': [{'label': 'G0: meet at an angle', 'color': CLASS_COLOURS['G0']},
                                                      {'label': 'G1: tangent, curvature jumps', 'color': CLASS_COLOURS['G1']},
                                                      {'label': 'G2: curvature continuous', 'color': CLASS_COLOURS['G2']}]}}
