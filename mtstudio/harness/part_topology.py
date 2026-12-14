"""Topology of the built part: how many faces, edges and vertices it has, and of which kind, counted as a CAD user sees them.

Counts start from the unique shapes of the B-rep (indexed maps, so an edge shared by two faces counts once). Open CASCADE then adds
pieces a person does not see, and these are taken out of `faces`, `edges` and `vertices`:
  * a full round face closes on itself along a seam edge, and a cone or sphere tip has a degenerated edge;
  * a face the kernel split in two along an edge (two pieces of one cylinder or one plane) is one face, and that edge is not seen;
  * an edge split at a seam (a cross hole's rim comes in two pieces) is one edge, and a circle's closing vertex is not a vertex.
So a box has 6 faces, 12 edges and 8 vertices, and a plain cylinder 3 faces, 2 edges and no vertices. The raw kernel counts are
given too (`brep_*`). The `part.topology` evaluator gives the same numbers to the Chat (its `measure` tool) and to draft_measure.
"""
from __future__ import annotations

import math

EDGE_KINDS = ('line', 'circle', 'ellipse', 'bspline', 'other')
FACE_KINDS = ('plane', 'cylinder', 'cone', 'sphere', 'torus', 'bspline', 'other')
TOLERANCE = 1e-7   # m: two surfaces or curves this close are the same one
ANGLE = 1e-6       # how far from parallel two directions may be (1 - |cos|)


def _edge_kind(curve) -> str:
    from OCP.GeomAbs import GeomAbs_BezierCurve, GeomAbs_BSplineCurve, GeomAbs_Circle, GeomAbs_Ellipse, GeomAbs_Line
    return {GeomAbs_Line: 'line', GeomAbs_Circle: 'circle', GeomAbs_Ellipse: 'ellipse',
            GeomAbs_BSplineCurve: 'bspline', GeomAbs_BezierCurve: 'bspline'}.get(curve.GetType(), 'other')


def _face_kind(surface) -> str:
    from OCP.GeomAbs import (GeomAbs_BezierSurface, GeomAbs_BSplineSurface, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane,
                             GeomAbs_Sphere, GeomAbs_Torus)
    return {GeomAbs_Plane: 'plane', GeomAbs_Cylinder: 'cylinder', GeomAbs_Cone: 'cone', GeomAbs_Sphere: 'sphere', GeomAbs_Torus: 'torus',
            GeomAbs_BSplineSurface: 'bspline', GeomAbs_BezierSurface: 'bspline'}.get(surface.GetType(), 'other')


# -- small geometry: is it the same surface, the same curve ------------------------------------------------------------------------
def _xyz(p):
    return (p.X(), p.Y(), p.Z())


def _parallel(a, b) -> bool:
    return 1 - abs(a.Dot(b)) <= ANGLE


def _near(p, q) -> bool:
    return math.dist(_xyz(p), _xyz(q)) <= TOLERANCE


def _off_line(point, axis) -> float:
    """How far `point` is from the line of `axis` (a gp_Ax1)."""
    o, d = axis.Location(), axis.Direction()
    v = [a - b for a, b in zip(_xyz(point), _xyz(o))]
    along = v[0] * d.X() + v[1] * d.Y() + v[2] * d.Z()
    return math.sqrt(max(0.0, sum(c * c for c in v) - along * along))


def _same_axis(a, b) -> bool:
    return _parallel(a.Direction(), b.Direction()) and _off_line(b.Location(), a) <= TOLERANCE


def _same_surface(s1, s2, kind: str) -> bool:
    if kind == 'plane':
        a, b = s1.Plane().Axis(), s2.Plane().Axis()
        if not _parallel(a.Direction(), b.Direction()):
            return False
        d, o, p = a.Direction(), a.Location(), b.Location()
        return abs((p.X() - o.X()) * d.X() + (p.Y() - o.Y()) * d.Y() + (p.Z() - o.Z()) * d.Z()) <= TOLERANCE
    if kind == 'cylinder':
        a, b = s1.Cylinder(), s2.Cylinder()
        return abs(a.Radius() - b.Radius()) <= TOLERANCE and _same_axis(a.Axis(), b.Axis())
    if kind == 'cone':
        a, b = s1.Cone(), s2.Cone()
        return abs(a.SemiAngle() - b.SemiAngle()) <= ANGLE and _near(a.Apex(), b.Apex()) and _same_axis(a.Axis(), b.Axis())
    if kind == 'sphere':
        a, b = s1.Sphere(), s2.Sphere()
        return abs(a.Radius() - b.Radius()) <= TOLERANCE and _near(a.Location(), b.Location())
    if kind == 'torus':
        a, b = s1.Torus(), s2.Torus()
        return (abs(a.MajorRadius() - b.MajorRadius()) <= TOLERANCE and abs(a.MinorRadius() - b.MinorRadius()) <= TOLERANCE
                and _near(a.Location(), b.Location()) and _parallel(a.Axis().Direction(), b.Axis().Direction()))
    return False   # free-form faces are never merged


def _same_curve(c1, c2, kind: str) -> bool:
    if kind == 'line':
        a, b = c1.Line(), c2.Line()
        return _parallel(a.Direction(), b.Direction()) and _off_line(b.Location(), a.Position()) <= TOLERANCE
    if kind == 'circle':
        a, b = c1.Circle(), c2.Circle()
        return abs(a.Radius() - b.Radius()) <= TOLERANCE and _near(a.Location(), b.Location()) and _parallel(a.Axis().Direction(), b.Axis().Direction())
    return False


class _Groups:
    """Union-find over 1-based indices."""

    def __init__(self, count):
        self.parent = list(range(count + 1))

    def find(self, i):
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def join(self, a, b):
        self.parent[self.find(a)] = self.find(b)


def topology(shape) -> dict:
    """Faces, edges and vertices of one shape as a person counts them, by kind, with the raw B-rep counts and the round holes."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
    from OCP.TopExp import TopExp
    from mtstudio.harness.part_grade import _solids, round_holes
    from mtstudio.kernel.occ_compat import indexed_map_of_shape, occ_edge, occ_face, shape_ancestor_map

    faces, edges, vertices = indexed_map_of_shape(), indexed_map_of_shape(), indexed_map_of_shape()
    TopExp.MapShapes_s(shape, TopAbs_FACE, faces)
    TopExp.MapShapes_s(shape, TopAbs_EDGE, edges)
    TopExp.MapShapes_s(shape, TopAbs_VERTEX, vertices)
    owners = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, owners)

    surfaces = {i: BRepAdaptor_Surface(occ_face(faces.FindKey(i)), True) for i in range(1, faces.Extent() + 1)}
    face_kind = {i: _face_kind(s) for i, s in surfaces.items()}
    face_groups = _Groups(faces.Extent())
    edge_faces = {}
    for i in range(1, edges.Extent() + 1):
        edge = occ_edge(edges.FindKey(i))
        index = owners.FindIndex(edge)
        held = sorted({faces.FindIndex(face) for face in owners.FindFromIndex(index)} - {0}) if index else []
        edge_faces[i] = held
        if len(held) == 2 and face_kind[held[0]] == face_kind[held[1]] and _same_surface(surfaces[held[0]], surfaces[held[1]], face_kind[held[0]]):
            face_groups.join(held[0], held[1])   # two pieces of one surface: one face

    # an edge is seen when it is not degenerated and the faces either side are different faces (a seam has one face on both sides)
    curves, seen, ends = {}, [], {}
    for i in range(1, edges.Extent() + 1):
        edge = occ_edge(edges.FindKey(i))
        held = edge_faces[i]
        if BRep_Tool.Degenerated_s(edge):
            visible = False
        elif len(held) >= 2:
            visible = len({face_groups.find(f) for f in held}) > 1
        elif held:
            visible = not BRep_Tool.IsClosed_s(edge, occ_face(faces.FindKey(held[0])))   # a seam: the same face on both sides
        else:
            visible = True   # a free edge (a wire, an open sheet's border)
        if visible:
            curves[i] = BRepAdaptor_Curve(edge)
            seen.append(i)
        for end, vertex in (('first', TopExp.FirstVertex_s(edge)), ('last', TopExp.LastVertex_s(edge))):
            if vertex.IsNull():
                continue
            ends.setdefault(vertices.FindIndex(vertex), []).append((i, end, visible))

    def tangent(i, end):
        curve = curves[i]
        u = curve.FirstParameter() if end == 'first' else curve.LastParameter()
        return curve.DN(u, 1)

    # an edge the kernel split at a seam or a face split is one edge: join two seen edges at a vertex where nothing else seen meets,
    # when they are one curve (a closed circle, two arcs of one circle), or run on smoothly where an unseen edge crosses or between
    # the same two faces (a cross hole's rim in two pieces). A line running into a tangent arc bounds other faces: two edges.
    edge_groups = _Groups(edges.Extent())
    vertex_seen = 0
    for v, rows in ends.items():
        shown = [(i, end) for i, end, visible in rows if visible]
        if not shown:
            continue
        joined = False
        if len(shown) == 2:
            (a, ea), (b, eb) = shown
            if a == b:
                joined = True   # a closed edge meets itself
            else:
                kind = _edge_kind(curves[a])
                if kind == _edge_kind(curves[b]) and _same_curve(curves[a], curves[b], kind):
                    joined = True
                elif (any(not visible for _, _, visible in rows)
                      or {face_groups.find(f) for f in edge_faces[a]} == {face_groups.find(f) for f in edge_faces[b]}):
                    ta, tb = tangent(a, ea), tangent(b, eb)
                    size = ta.Magnitude() * tb.Magnitude()
                    joined = size > 0 and ta.Crossed(tb).Magnitude() / size <= 1e-3
            if joined:
                edge_groups.join(a, b)
        vertex_seen += not joined
    chains = {}
    for i in seen:
        chains.setdefault(edge_groups.find(i), i)
    edge_kinds = dict.fromkeys(EDGE_KINDS, 0)
    for first in chains.values():
        edge_kinds[_edge_kind(curves[first])] += 1
    face_roots = {}
    for i in surfaces:
        face_roots.setdefault(face_groups.find(i), i)
    face_kinds = dict.fromkeys(FACE_KINDS, 0)
    for first in face_roots.values():
        face_kinds[face_kind[first]] += 1

    solids = _solids([shape])
    holes = [hole for solid in solids for hole in round_holes(solid)]
    return {'faces': len(face_roots), 'edges': len(chains), 'vertices': vertex_seen, 'solids': len(solids),
            'faces_by_kind': face_kinds, 'edges_by_kind': edge_kinds,
            'brep_faces': faces.Extent(), 'brep_edges': edges.Extent(), 'brep_vertices': vertices.Extent(),
            'holes': sorted(holes, key=lambda h: (h['diameter_mm'], h['at_mm']))}


COUNTS = ('faces', 'edges', 'vertices', 'solids', 'brep_faces', 'brep_edges', 'brep_vertices')


def total(rows: list[dict]) -> dict:
    """The sum of several shapes' topology (separate parts share no faces, edges or vertices)."""
    out = {**dict.fromkeys(COUNTS, 0), 'faces_by_kind': dict.fromkeys(FACE_KINDS, 0), 'edges_by_kind': dict.fromkeys(EDGE_KINDS, 0), 'holes': []}
    for row in rows:
        for key in COUNTS:
            out[key] += row[key]
        for group in ('faces_by_kind', 'edges_by_kind'):
            for kind, count in row[group].items():
                out[group][kind] += count
        out['holes'] += row['holes']
    return out


# -- the evaluator ---------------------------------------------------------------------------------------------------------------
PER_SOLID_LIMIT = 12


def _part_topology(context):
    from mtstudio.harness.evaluators import NotApplicable, measurement
    parts, _ = context.parts()
    if not parts:
        raise NotApplicable('The model produced no solids to measure.')
    rows = [(mesh.get('label') or mesh.get('id') or f'solid {n + 1}', topology(shape)) for n, (mesh, shape) in enumerate(parts)]
    whole = total([row for _, row in rows])
    each = '; '.join(f"{label}: {row['faces']} faces, {row['edges']} edges, {row['vertices']} vertices" for label, row in rows[:PER_SOLID_LIMIT])
    if len(rows) > PER_SOLID_LIMIT:
        each += f'; and {len(rows) - PER_SOLID_LIMIT} more'
    holes = whole['holes']
    listed = ', '.join(f"{hole['diameter_mm']:g} mm" for hole in holes[:12])
    seen = 'as a CAD user sees them: no seam edges, and pieces the kernel split are one'
    out = [measurement('faces', whole['faces'], 'count', note=f'Faces of all {len(rows)} output solid(s), {seen}. Per output: {each}.'),
           measurement('edges', whole['edges'], 'count', note=f'Edges, {seen}.'),
           measurement('vertices', whole['vertices'], 'count', note='Corners where edges meet; a full circle has none.'),
           measurement('holes', len(holes), 'count', note=f'Round holes (full concave cylinders): {listed}' if holes else 'No round holes.')]
    out += [measurement(f'edges_{kind}', count, 'count') for kind, count in whole['edges_by_kind'].items()]
    out += [measurement(f'faces_{kind}', count, 'count') for kind, count in whole['faces_by_kind'].items()]
    out += [measurement(key, whole[key], 'count', note='The raw Open CASCADE count, seams and split pieces included.') for key in ('brep_faces', 'brep_edges', 'brep_vertices')]
    return out


def register_evaluator():
    from mtstudio.harness.evaluators import REGISTRY, Evaluator, Output, register
    if 'part.topology' in REGISTRY:
        return
    outputs = [Output('faces', 'count', 'number', 'Faces as a CAD user sees them'), Output('edges', 'count', 'number', 'Edges as a CAD user sees them (no seams)'),
               Output('vertices', 'count', 'number', 'Vertices where edges meet'), Output('holes', 'count', 'number', 'Round holes, through or blind')]
    outputs += [Output(f'edges_{kind}', 'count', 'number', f'Edges that are {kind} curves') for kind in EDGE_KINDS]
    outputs += [Output(f'faces_{kind}', 'count', 'number', f'Faces on a {kind} surface') for kind in FACE_KINDS]
    outputs += [Output(key, 'count', 'number', 'Raw Open CASCADE count') for key in ('brep_faces', 'brep_edges', 'brep_vertices')]
    register(Evaluator('part.topology', 'Faces, edges and holes',
                       'How many faces, edges and vertices the built solids have (as a CAD user sees them: no seam edges), edges by curve kind '
                       '(line, circle, ellipse, B-spline), faces by surface kind (plane, cylinder, cone, sphere, torus, B-spline), and round holes.',
                       tuple(outputs), _part_topology, requires=('model', 'solids'), fidelity=2, cost={'seconds': 2.0, 'money': 0.0}))


register_evaluator()
