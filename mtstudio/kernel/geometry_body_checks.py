"""Checks of whole bodies and of pairs of bodies, on the exact shapes:

- full mass properties per body and for the assembly: volume, area, mass, centre of mass, inertia about the centre, principal moments and axes,
  radii of gyration (Gauss-Kronrod integration, BRepGProp.VolumePropertiesGK, with its error estimate)
- check contact: which bodies touch (closer than a tolerance, no shared volume) and over how much area
- compare two bodies: what one has that the other has not, both ways (BRepAlgoAPI_Cut), and what they share
- self-intersection (faces of one body that cross each other: BOPAlgo_ArgumentAnalyzer and BRepExtrema_SelfIntersection) and fast proximity
  between bodies (BRepExtrema_ShapeProximity on meshes, then the exact distance)
- the extended geometry check: what a shape is made of (ShapeAnalysis_ShapeContents), small and strip faces (ShapeAnalysis_CheckSmallFace),
  tolerances (ShapeAnalysis_ShapeTolerance), and the repair report (what ShapeFix and ShapeFix_FixSmallSolid would change)

Lengths in metres, areas m2, volumes m3, masses kg, inertia kg m2 (or m5 per unit density for a body with no material).
"""
from __future__ import annotations

import math

TOLERANCE_VOLUME = 1e-12


def _gprops(shape, density=1.0):
    """Volume properties by Gauss-Kronrod integration (exact on every surface kind, helical threads included), and its relative error;
    falls back to occ_compat.volume_properties where the adaptive integration gives nothing."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    try:
        error = BRepGProp.VolumePropertiesGK_s(shape, props, 1e-7, True, True, True, True)   # both flags on: centre of mass and inertia (off gives the volume only)
        if props.Mass() > 0:
            return props, abs(error), 'Gauss-Kronrod (BRepGProp_VinertGK)'
    except Exception:
        pass
    props = GProp_GProps()
    volume_properties(shape, props)
    return props, None, 'Gauss (BRepGProp_Vinert)'


def _area(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props)
    return abs(props.Mass())


def _xyz(item):
    return [item.X(), item.Y(), item.Z()]


def _matrix(props, factor):
    m = props.MatrixOfInertia()
    return [[m.Value(r, c) * factor for c in (1, 2, 3)] for r in (1, 2, 3)]


def _principal(props, factor, mass):
    principal = props.PrincipalProperties()
    moments = [value * factor for value in principal.Moments()]
    axes = [_xyz(principal.FirstAxisOfInertia()), _xyz(principal.SecondAxisOfInertia()), _xyz(principal.ThirdAxisOfInertia())]
    radii = [math.sqrt(max(moment, 0.0) / mass) if mass > 0 else None for moment in moments]
    return moments, axes, radii


def _row(label, props, density, error, method, area=None):
    volume = props.Mass() / (density or 1.0)
    factor = 1.0      # props were accumulated with the density already in them (mass = density x volume)
    mass = props.Mass()
    moments, axes, radii = _principal(props, factor, mass)
    return {'label': label, 'volume_m3': volume, 'area_m2': area, 'density_kg_m3': density, 'mass_kg': mass if density else None,
            'basis': 'mass' if density else 'volume (no material: density 1)', 'centre_of_mass_m': _xyz(props.CentreOfMass()),
            'inertia_kg_m2': _matrix(props, factor), 'principal_moments': moments, 'principal_axes': axes, 'radii_of_gyration_m': radii,
            'relative_error': error, 'method': method}


def body_value(shape, mesh, by):
    """One plain number of a body (mass, density, volume, area, size) or its material; None when it is not known, such as a mass without a material.
    The volume is the one the body was built with; without it, and for the area, the shape is integrated to 1 in 100 000 (the plain integration is
    9 % off on a freeform handle, the adaptive one below takes a second and a half a body)."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    density = mesh.get('density') or None
    if by == 'material':
        return str(mesh.get('material') or '') or None
    if by == 'density' or (by == 'mass' and density is None):
        return density
    if by == 'size':
        from mtstudio.kernel.geometry_analysis import _box_of
        box = _box_of(shape)
        return max(box[i + 3] - box[i] for i in range(3))
    if by == 'area' or not isinstance(mesh.get('volume'), (int, float)):
        props = GProp_GProps()
        (BRepGProp.SurfaceProperties_s if by == 'area' else BRepGProp.VolumeProperties_s)(shape, props, 1e-5)
        value = abs(props.Mass())
    else:
        value = mesh['volume']
    return value * (density if by == 'mass' else 1.0)


def mass_properties_full(parts):
    """parts: [(label, shape, density or None)] -> {'bodies': [...], 'assembly': {...}} with everything about the centre of mass, in the model axes.

    A body with no material is integrated at density 1, so its moments are volume moments (m5) and it says so in 'basis'; the assembly is
    by mass when every body has a material, otherwise by volume."""
    from OCP.GProp import GProp_GProps
    bodies, every_density = [], all(density for _, _, density in parts)
    total = GProp_GProps()
    for label, shape, density in parts:
        props, error, method = _gprops(shape)
        weighted = GProp_GProps()
        weighted.Add(props, density or 1.0)
        bodies.append(_row(label, weighted, density, error, method, _area(shape)))
        total.Add(props, (density or 1.0) if every_density else 1.0)
    assembly = None
    if parts:
        assembly = _row('assembly', total, 1.0 if every_density else None, None, 'sum of the bodies')
        assembly['volume_m3'] = sum(row['volume_m3'] for row in bodies)
        assembly['area_m2'] = sum(row['area_m2'] for row in bodies)
        assembly['density_kg_m3'] = None
        assembly['mass_kg'] = sum(row['mass_kg'] for row in bodies) if every_density else None
        assembly['basis'] = 'mass' if every_density else 'volume (a body has no material)'
    return {'bodies': bodies, 'assembly': assembly}


# ---------------------------------------------------------------- contact
def _faces(shape):
    from mtstudio.kernel.geometry_surface_quality import faces
    return faces(shape)


def _common_volume(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    common = tuned_boolean(BRepAlgoAPI_Common, a, b)
    if not common.IsDone() or common.Shape().IsNull():
        return 0.0
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(common.Shape(), props)
    return max(props.Mass(), 0.0)


def _distance(a, b):
    from mtstudio.kernel.true_distance import distance as true_distance
    measure = true_distance(a, b)
    if not measure.IsDone() or measure.NbSolution() < 1:
        return None, None, None
    return measure.Value(), _xyz(measure.PointOnShape1(1)), _xyz(measure.PointOnShape2(1))


def contact_patches(a, b, tolerance=1e-6):
    """The faces where two bodies lie on each other: (area, compound of the shared faces). Shared means the faces overlap, not only meet at an edge."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.TopoDS import TopoDS_Compound
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    compound, builder, area = TopoDS_Compound(), BRep_Builder(), 0.0
    builder.MakeCompound(compound)
    near_b = [face for face in _faces(b) if (_distance(face, a)[0] or 0.0) <= tolerance]
    for face_a in _faces(a):
        for face_b in near_b:
            gap = _distance(face_a, face_b)[0]
            if gap is None or gap > tolerance:
                continue
            common = tuned_boolean(BRepAlgoAPI_Common, face_a, face_b)
            if not common.IsDone() or common.Shape().IsNull():
                continue
            explorer = TopExp_Explorer(common.Shape(), TopAbs_FACE)
            while explorer.More():
                piece = explorer.Current()
                piece_area = _area(piece)
                if piece_area > tolerance * tolerance:
                    area += piece_area
                    builder.Add(compound, piece)
                explorer.Next()
    return area, compound


def pair_allowed(a, b, sets=None, exclude=None):
    """Whether the pair of labels a, b is to be checked: not one of the `exclude` pairs ([[a, b], ...], either order) and, with `sets` (two
    lists of labels), one of them in each set (contact sets: the bodies of set 1 against those of set 2, never two of the same set)."""
    if exclude and any({a, b} == {str(x) for x in pair} for pair in exclude if isinstance(pair, (list, tuple)) and len(pair) == 2):
        return False
    if sets:
        first, second = ({str(x) for x in group} for group in sets[:2])
        return (a in first and b in second) or (a in second and b in first)
    return True


def check_contact(named, tolerance=1e-6, sets=None, exclude=None, budget_seconds=0):
    """named: [(label, shape)] -> every pair that touches (gap <= tolerance, no shared volume) with its contact area, every pair that overlaps
    (shared volume) and how many pairs were looked at. Pairs whose boxes are apart by more than the tolerance are skipped, and so are pairs
    pair_allowed refuses (`sets`, `exclude`)."""
    from mtstudio.kernel.geometry_analysis import _box_of, _boxes_overlap
    from time import perf_counter
    deadline = perf_counter() + budget_seconds if budget_seconds > 0 else None
    boxes = [_box_of(shape) for _, shape in named]
    touching, overlapping, checked = [], [], 0
    for i in range(len(named)):
        for j in range(i + 1, len(named)):
            if deadline is not None and perf_counter() >= deadline:
                return {'touching': touching, 'overlapping': overlapping, 'pairs_checked': checked, 'tolerance_m': tolerance, 'incomplete': True}
            if not pair_allowed(named[i][0], named[j][0], sets, exclude) or not _boxes_overlap(boxes[i], boxes[j], tolerance):
                continue
            checked += 1
            gap, at, _ = _distance(named[i][1], named[j][1])
            if gap is None or gap > tolerance:
                continue
            volume = _common_volume(named[i][1], named[j][1])
            if volume > TOLERANCE_VOLUME:
                overlapping.append({'a': named[i][0], 'b': named[j][0], 'overlap_m3': volume})
                continue
            area, patch = contact_patches(named[i][1], named[j][1], tolerance)
            touching.append({'a': named[i][0], 'b': named[j][0], 'contact_area_m2': area, 'kind': 'face' if area > 0 else 'edge or point',
                             'at_m': at, 'patch': patch})
    return {'touching': touching, 'overlapping': overlapping, 'pairs_checked': checked, 'tolerance_m': tolerance}


# ---------------------------------------------------------------- compare
def _cut(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from mtstudio.kernel.kernel_options import tuned_boolean
    cut = tuned_boolean(BRepAlgoAPI_Cut, a, b)
    if not cut.IsDone():
        raise ValueError('The two bodies could not be compared: the boolean failed')
    return cut.Shape()


def _volume(shape):
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    if shape is None or shape.IsNull():
        return 0.0
    props = GProp_GProps()
    volume_properties(shape, props)
    return max(props.Mass(), 0.0)


def deviation_map(before, after, spacing=None, max_nodes=4000):
    """How far the surface of `after` lies from `before` at each node of a mesh of `after` (nodes about `spacing` apart, metres; automatic: a
    50th of the size): the mesh with a distance per node, the largest and mean distance."""
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_surface_quality import analysis_mesh, size_of
    spacing = spacing or size_of(after) / 50
    seen = []

    def value(node):
        measure = true_distance(BRepBuilderAPI_MakeVertex(gp_Pnt(*node.point)).Vertex(), before)
        gap = measure.Value() if measure.IsDone() else 0.0
        seen.append(gap)
        return gap
    mesh = analysis_mesh(after, value, deflection=max(spacing / 4, 1e-6), angular=0.5, max_nodes=max_nodes)
    return {'mesh': mesh, 'max_m': max(seen, default=0.0), 'mean_m': sum(seen) / len(seen) if seen else 0.0, 'nodes': len(seen), 'spacing_m': spacing}


def compare_bodies(before, after, tolerance=1e-12):
    """What changed from `before` to `after`: 'removed' (in before, not in after), 'added' (in after, not in before), 'kept' (in both), with
    their volumes and shapes; 'same' when neither added nor removed holds more than `tolerance` m3."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    removed, added = _cut(before, after), _cut(after, before)
    common = tuned_boolean(BRepAlgoAPI_Common, before, after)
    kept = common.Shape() if common.IsDone() else None
    report = {'volume_before_m3': _volume(before), 'volume_after_m3': _volume(after), 'removed_m3': _volume(removed), 'added_m3': _volume(added),
              'kept_m3': _volume(kept), 'shapes': {'removed': removed, 'added': added}}
    report['same'] = report['removed_m3'] <= tolerance and report['added_m3'] <= tolerance
    report['change_m3'] = report['volume_after_m3'] - report['volume_before_m3']
    return report


# ---------------------------------------------------------------- self-intersection and proximity
def _meshed_copy(shape, deflection):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from mtstudio.kernel.kernel_options import triangulate
    copy = BRepBuilderAPI_Copy(shape, True, False).Shape()
    triangulate(copy, deflection, 0.2)
    return copy


def _centre(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props)
    return _xyz(props.CentreOfMass())


def self_intersection(shape):
    """Faces of one body that cross each other: the boolean argument analyzer's verdict (SelfInterMode) and the pairs of faces whose meshes
    overlap (BRepExtrema_SelfIntersection), with the middle of each face. A sound solid has none; a multi-body part whose bodies overlap has some."""
    from OCP.BOPAlgo import BOPAlgo_ArgumentAnalyzer
    from OCP.BRepExtrema import BRepExtrema_SelfIntersection
    from mtstudio.kernel.geometry_surface_quality import size_of
    analyzer_faulty = None
    try:
        analyzer = BOPAlgo_ArgumentAnalyzer()
        analyzer.SetShape1(shape)
        analyzer.SelfInterMode = True
        analyzer.Perform()
        analyzer_faulty = bool(analyzer.HasFaulty())
    except Exception:
        pass
    meshed = _meshed_copy(shape, max(size_of(shape) * 0.002, 1e-6))
    finder = BRepExtrema_SelfIntersection(meshed, 0.0)
    finder.Perform()
    pairs = []
    if finder.IsDone():
        overlaps = finder.OverlapElements()
        seen = set()
        count = len(_faces(meshed))
        for index in range(count):
            if not overlaps.IsBound(index):
                continue
            mapped = overlaps.Find(index)
            for other in (k for k in range(count) if mapped.Contains(k)):
                key = (min(index, other), max(index, other))
                if key in seen:
                    continue
                seen.add(key)
                pairs.append({'faces': list(key), 'at_m': _centre(finder.GetSubShape(key[0]))})
    return {'self_intersecting': bool(pairs) or bool(analyzer_faulty), 'analyzer_faulty': analyzer_faulty, 'face_pairs': pairs}


def _met(a, b):
    """Audit REV-005: a gap of 0 is either two parts touching or two parts overlapping; the common volume tells which."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    common = BRepAlgoAPI_Common(a, b)
    if not common.IsDone():
        return 'touching'
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(common.Shape(), props)
    return 'overlapping' if props.Mass() > 1e-12 else 'touching'


def proximity(named, distance):
    """Pairs of bodies closer than `distance` (metres), found fast on meshes (BRepExtrema_ShapeProximity), then measured exactly: each with its
    gap and the two nearest points. Touching or overlapping pairs read gap 0."""
    from OCP.BRepExtrema import BRepExtrema_ShapeProximity
    from mtstudio.kernel.geometry_analysis import _box_of, _boxes_overlap
    from mtstudio.kernel.geometry_surface_quality import size_of
    boxes = [_box_of(shape) for _, shape in named]
    meshed = {}
    rows = []
    for i in range(len(named)):
        for j in range(i + 1, len(named)):
            if not _boxes_overlap(boxes[i], boxes[j], distance):
                continue
            for k in (i, j):
                if k not in meshed:
                    meshed[k] = _meshed_copy(named[k][1], max(min(size_of(named[k][1]) * 0.002, distance / 4), 1e-6))
            finder = BRepExtrema_ShapeProximity(meshed[i], meshed[j], distance)
            finder.Perform()
            if not finder.IsDone() or finder.OverlapSubShapes1().Size() == 0:
                continue
            gap, at_a, at_b = _distance(named[i][1], named[j][1])
            if gap is not None and gap < distance:
                rows.append({'a': named[i][0], 'b': named[j][0], 'gap_m': gap, 'points_m': [at_a, at_b], 'state': _met(named[i][1], named[j][1]) if gap <= 1e-9 else 'close'})
    rows.sort(key=lambda row: row['gap_m'])
    return {'distance_m': distance, 'close': rows}


# ---------------------------------------------------------------- extended geometry check and repair report
CONTENTS = ('NbSolids', 'NbShells', 'NbFaces', 'NbWires', 'NbEdges', 'NbVertices', 'NbFreeFaces', 'NbFreeWires', 'NbFreeEdges',
            'NbSharedSolids', 'NbSharedShells', 'NbSharedFaces', 'NbSharedWires', 'NbSharedEdges', 'NbSharedVertices',
            'NbBSplibeSurf', 'NbBezierSurf', 'NbTrimSurf', 'NbOffsetSurf', 'NbIndirectSurf', 'NbTrimmedCurve2d', 'NbTrimmedCurve3d',
            'NbBSplibeCurve', 'NbBezierCurve', 'NbBigSplines', 'NbC0Surfaces', 'NbC0Curves', 'NbWireWitnSeam', 'NbWireWithSevSeams',
            'NbFaceWithSevWires', 'NbNoPCurve')


def shape_contents(shape):
    from OCP.ShapeAnalysis import ShapeAnalysis_ShapeContents
    contents = ShapeAnalysis_ShapeContents()
    contents.Perform(shape)
    found = {}
    for name in CONTENTS:      # NbEdges and the like count each use of an edge; NbSharedEdges counts each edge once
        getter = getattr(contents, name, None)
        if getter is not None:
            try:
                found[name[2:]] = int(getter())
            except Exception:
                pass
    for name in ('Solids', 'Shells', 'Faces', 'Wires', 'Edges', 'Vertices'):
        if 'Shared' + name in found:
            found[name + 'Uses'], found[name] = found.get(name), found['Shared' + name]
    return found


def small_faces_report(shape, tolerance=None):
    """Faces so small or so narrow that they are trouble: spot faces (the whole face lies within the tolerance of one point) and strip faces
    (two of its edges lie within the tolerance of each other), by ShapeAnalysis_CheckSmallFace; with each face's index, area and middle."""
    from OCP.ShapeAnalysis import ShapeAnalysis_CheckSmallFace
    from OCP.TopoDS import TopoDS_Edge
    from mtstudio.kernel.geometry_surface_quality import size_of
    tolerance = tolerance or max(size_of(shape) * 1e-4, 1e-6)
    checker, rows = ShapeAnalysis_CheckSmallFace(), []
    for index, face in enumerate(_faces(shape)):
        kind = None
        try:
            if checker.CheckSpotFace(face, tolerance):
                kind = 'spot'
            elif checker.CheckStripFace(face, TopoDS_Edge(), TopoDS_Edge(), tolerance):
                kind = 'strip'
        except Exception:
            continue
        if kind:
            rows.append({'face': index, 'kind': kind, 'area_m2': _area(face), 'at_m': _centre(face)})
    return {'tolerance_m': tolerance, 'faces': rows}


def tolerance_report(shape):
    """Smallest, average and largest tolerance of the vertices, edges and faces (ShapeAnalysis_ShapeTolerance): a large tolerance means the
    pieces only nearly meet, which later booleans and exports may not forgive."""
    from OCP.ShapeAnalysis import ShapeAnalysis_ShapeTolerance
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
    measure, rows = ShapeAnalysis_ShapeTolerance(), {}
    for name, kind in (('vertex', TopAbs_VERTEX), ('edge', TopAbs_EDGE), ('face', TopAbs_FACE)):
        rows[name] = {'min': measure.Tolerance(shape, -1, kind), 'average': measure.Tolerance(shape, 0, kind), 'max': measure.Tolerance(shape, 1, kind)}
    return rows


def mesh_volume(shape, deflection=2e-5):
    """The volume of the shape as its own fine triangulation encloses it (signed tetrahedra), in m3: a second, independent measure of the volume."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    copy = _meshed_copy(shape, deflection)
    total, explorer = 0.0, TopExp_Explorer(copy, TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        location = TopLoc_Location()
        triangulation = BRep_Tool.Triangulation_s(face, location)
        if triangulation:
            sign = -1.0 if face.Orientation().name.endswith('REVERSED') else 1.0
            transform = location.Transformation()
            for i in range(1, triangulation.NbTriangles() + 1):
                a, b, c = triangulation.Triangle(i).Get()
                p, q, r = (triangulation.Node(k).Transformed(transform) for k in (a, b, c))
                total += sign * (p.X() * (q.Y() * r.Z() - q.Z() * r.Y()) - p.Y() * (q.X() * r.Z() - q.Z() * r.X()) + p.Z() * (q.X() * r.Y() - q.Y() * r.X())) / 6.0
        explorer.Next()
    return abs(total)


def extended_check(named, *, small_face_tolerance=None, loose_tolerance=1e-4, volume_tolerance=5e-3):
    """named: [(label, shape)] -> per body: the basic checks (geometry_geocheck.check_rows), its contents, small faces, tolerances and
    self-intersection, with one verdict line per finding."""
    from mtstudio.kernel.geometry_geocheck import check_rows
    bodies = []
    for label, shape in named:
        rows = [{'test': test, 'status': status, 'detail': detail} for _, test, status, detail in check_rows(label, shape)]
        small = small_faces_report(shape, small_face_tolerance)
        tolerances = tolerance_report(shape)
        crossing = self_intersection(shape)
        rows.append({'test': 'Small faces', 'status': 'warn' if small['faces'] else 'ok',
                     'detail': f"{len(small['faces'])} spot or strip face(s) within {small['tolerance_m'] * 1000:.3g} mm" if small['faces'] else 'no spot or strip faces'})
        loosest = max(row['max'] for row in tolerances.values())
        rows.append({'test': 'Tolerances', 'status': 'warn' if loosest > loose_tolerance else 'ok',
                     'detail': f'largest tolerance {loosest * 1000:.3g} mm' + (' (loose: pieces only nearly meet)' if loosest > loose_tolerance else '')})
        exact, meshed = _volume(shape), mesh_volume(shape)
        gap = abs(exact - meshed) / exact if exact > 0 else 0.0
        rows.append({'test': 'Volume against mesh', 'status': 'warn' if gap > volume_tolerance else 'ok',
                     'detail': f'exact volume and the volume of its own triangles differ by {gap * 100:.2g}%' + (' (the faces do not meet cleanly: the exact volume cannot be trusted)' if gap > volume_tolerance else '')})
        rows.append({'test': 'Self-intersection', 'status': 'fail' if crossing['self_intersecting'] else 'ok',
                     'detail': f"{len(crossing['face_pairs'])} pair(s) of faces cross" if crossing['self_intersecting'] else 'no faces cross'})
        bodies.append({'label': label, 'rows': rows, 'contents': shape_contents(shape), 'small_faces': small['faces'], 'tolerances': tolerances,
                       'self_intersections': crossing['face_pairs']})
    return {'bodies': bodies}


def small_solids(shape, minimum_volume):
    """The solids of a (multi-body) shape whose volume is under `minimum_volume` m3: crumbs a cut or an import left behind."""
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    rows, explorer, index = [], TopExp_Explorer(shape, TopAbs_SOLID), 0
    while explorer.More():
        volume = _volume(explorer.Current())
        if volume < minimum_volume:
            rows.append({'solid': index, 'volume_m3': volume, 'at_m': _centre(explorer.Current())})
        index += 1
        explorer.Next()
    return rows, index


def remove_small_solids(shape, minimum_volume):
    """The shape without its solids under `minimum_volume` (ShapeFix_FixSmallSolid), and how many were removed."""
    from OCP.ShapeBuild import ShapeBuild_ReShape
    from OCP.ShapeFix import ShapeFix_FixSmallSolid
    before = small_solids(shape, minimum_volume)[0]
    if not before:
        return shape, 0
    fixer = ShapeFix_FixSmallSolid()
    fixer.SetFixMode(2)    # judge by volume only (1 would judge by width)
    fixer.SetVolumeThreshold(minimum_volume)
    result = fixer.Remove(shape, ShapeBuild_ReShape())
    return result, len(before)


def repair_report(named, *, tolerance=None, minimum_volume=None):
    """named: [(label, shape)] -> per body what repair finds and would change: valid before and after ShapeFix, the largest tolerance and the
    small faces before and after, the small solids ShapeFix_FixSmallSolid would remove, and which repair module would do it."""
    from mtstudio.kernel.geometry_heal import heal_shape
    from mtstudio.kernel.geometry_surface_quality import size_of
    bodies = []
    for label, shape in named:
        _, report = heal_shape(shape, tolerance)
        threshold = minimum_volume if minimum_volume is not None else (size_of(shape) * 1e-3) ** 3
        crumbs, solids = small_solids(shape, threshold)
        advice = []
        if not report['valid_before'] or report['small_faces_before']:
            # audit REV-009: only say repair fixes it when repair changes something
            mends = (not report['valid_before'] and report['valid_after']) or report['small_faces_after'] < report['small_faces_before']
            advice.append('RepairSolid (Geometry > Operations) fixes this solid' if mends and report['valid_after'] else
                          'repair cannot make this solid valid: rebuild the feature that made it' if not report['valid_after'] else
                          f"repair would not change this solid: its {report['small_faces_before']} small face(s) stay; rebuild the feature that made them if they matter")
        if crumbs:
            advice.append(f'RemoveSmallSolids (Geometry > Operations) removes {len(crumbs)} solid(s) under {threshold:.3g} m3')
        bodies.append({'label': label, **{key: report[key] for key in ('valid_before', 'valid_after', 'tolerance_before', 'tolerance_after',
                                                                        'small_faces_before', 'small_faces_after', 'changed')},
                       'solids': solids, 'small_solids': crumbs, 'small_solid_threshold_m3': threshold, 'advice': advice or ['nothing to repair']})
    return {'bodies': bodies}
