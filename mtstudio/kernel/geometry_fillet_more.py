"""Fillet types the Fillet PropertyManager of SolidWorks has and the constant, variable and setback fillets did not (docs/sketching/
SOLIDWORKS_HELP_COMPARISON.md gap 3):

* Multiple radius (filletMultiRadius): edges named by points, each with its own radius, in one Open CASCADE fillet, so the blends meet at shared corners.
* Face fillet (filletBetweenFaces): two faces of one solid picked by points; the edges they share are rounded. Faces that do not touch need the
  rolling-ball Surface fillet (surfaceFilletSolids), which is a different tool.
* Full round (filletFullRound): a strip face between two parallel side faces is rounded away: its two long edges get half the strip width
  as radius, so the strip becomes one half-round. Open CASCADE cannot build a fillet that uses the face up exactly, so the radius is one ten-millionth short of half the
  width, and a hairline flat (0.0001 percent of the width) is left on the crown.

Setback corners are in filletSetback (ops/kernel_gaps.py). Faces and edges are named by points near them, as everywhere in MT.
"""
import math

FULL_ROUND_SHARE = 0.5 * (1.0 - 1e-7)


def _points(raw, key):
    from mtstudio.kernel.geometry_kernel import _point
    values = raw.get(key) or []
    if isinstance(values, dict):
        values = [values]
    return [list(_point(point, key)) for point in values]


# ---------------------------------------------------------------- the shared fillet call
def _fillet(base, jobs, what):
    """jobs: [(edge, radius)] in one BRepFilletAPI_MakeFillet; the solid, refused when Open CASCADE fails or builds an invalid shape."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from mtstudio.kernel.geometry_kernel import _bodies
    builder = BRepFilletAPI_MakeFillet(base)
    for edge, radius in jobs:
        builder.Add(radius, edge)
    try:
        builder.Build()
    except Exception as error:   # Open CASCADE raises Standard_Failure for a radius it cannot place
        raise ValueError(f'{what} failed: Open CASCADE could not place the blend ({error}). Try smaller radii, or fewer edges at a corner') from error
    if not builder.IsDone() or builder.Shape().IsNull() or not BRepCheck_Analyzer(builder.Shape()).IsValid():
        raise ValueError(f'{what} failed: a radius is too large for its edge, or the faces meeting there cannot be blended. Try smaller radii')
    from mtstudio.kernel import history_naming
    history_naming.record('fillet', builder, [('A', base)], builder.Shape(), generated=True)
    return _bodies(builder.Shape(), what)


# ---------------------------------------------------------------- multiple radius
def op_fillet_multi(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _facing_of, _num, native_solid, spec_of
    near = _points(raw, 'at')
    if not near:
        raise ValueError('Multiple radius: name each edge by a point on it (at), with its radius in the same place of radii')
    radii = [_num(r, 'radii', positive=True) for r in (raw.get('radii') or [])]
    if len(radii) == 1 and len(near) > 1:
        radii = radii * len(near)
    if len(radii) != len(near):
        raise ValueError(f'Multiple radius: {len(near)} edge points but {len(radii)} radii; give one radius per point (or a single radius for all)')
    spec = {'op': 'p17_fillet', 'kind': 'multi', 'solid': spec_of(raw['solid']), 'near': near, 'radii': radii}
    facing = _facing_of(raw.get('at'))
    if facing:
        spec['facing'] = facing
    return _carry(native_solid(spec), raw['solid'])


def _make_multi(s, base):
    from mtstudio.kernel.geometry_kernel import _nearest_edges, _unique_edges
    candidates = _unique_edges(base)
    facing = s.get('facing') or []
    jobs = []
    for index, (point, radius) in enumerate(zip(s['near'], s['radii'])):
        found = _nearest_edges(base, candidates, [point], [facing[index]] if index < len(facing) and facing[index] else None)
        if len(found) != 1:
            raise ValueError(f'Multiple radius: point {index + 1} is at a corner and names {len(found)} edges; pick a point nearer the middle of the edge')
        if any(found[0].IsSame(edge) for edge, _ in jobs):
            raise ValueError(f'Multiple radius: point {index + 1} names an edge that an earlier point already has')
        jobs.append((found[0], radius))
    return _fillet(base, jobs, 'Multiple radius fillet')


# ---------------------------------------------------------------- face fillet
def _shared_edges(base, a, b):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge

    def edges_of(face):
        found, explorer = [], TopExp_Explorer(face, TopAbs_EDGE)
        while explorer.More():
            found.append(occ_edge(explorer.Current()))
            explorer.Next()
        return found
    second = edges_of(b)
    shared = []
    for edge in edges_of(a):
        if any(edge.IsSame(other) for other in second) and not any(edge.IsSame(done) for done in shared):
            shared.append(edge)
    return shared


def op_fillet_faces(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _facing_of, _num, native_solid, spec_of
    a, b = _points(raw, 'atA'), _points(raw, 'atB')
    if not a or not b:
        raise ValueError('Face fillet: pick a point on each of the two faces (atA and atB)')
    spec = {'op': 'p17_fillet', 'kind': 'faces', 'solid': spec_of(raw['solid']), 'nearA': a[0], 'nearB': b[0],
            'radius': _num(raw['radius'], 'radius', positive=True)}
    for key, name in (('facingA', 'atA'), ('facingB', 'atB')):
        facing = _facing_of(raw.get(name))
        if facing and facing[0]:
            spec[key] = facing[0]
    return _carry(native_solid(spec), raw['solid'])


def _one_face(base, point, way, which):
    from mtstudio.kernel.geometry_kernel import _select_faces
    faces = _select_faces(base, '', [point], [way] if way else None)
    if len(faces) != 1:
        raise ValueError(f'Face fillet: the point for face {which} names {len(faces)} faces; pick a point inside one face')
    return faces[0]


def _make_faces(s, base):
    a, b = _one_face(base, s['nearA'], s.get('facingA'), 'A'), _one_face(base, s['nearB'], s.get('facingB'), 'B')
    if a.IsSame(b):
        raise ValueError('Face fillet: both points are on the same face')
    shared = _shared_edges(base, a, b)
    if not shared:
        raise ValueError('Face fillet: the two faces do not share an edge. For faces with a gap between them use Surface fillet (rolling ball between faces)')
    return _fillet(base, [(edge, s['radius']) for edge in shared], 'Face fillet')


# ---------------------------------------------------------------- full round
def op_fillet_full_round(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _facing_of, native_solid, spec_of
    near = _points(raw, 'at')
    if not near:
        raise ValueError('Full round: pick a point on the middle face, the strip between the two side faces (at)')
    spec = {'op': 'p17_fillet', 'kind': 'full', 'solid': spec_of(raw['solid']), 'near': near[0]}
    facing = _facing_of(raw.get('at'))
    if facing and facing[0]:
        spec['facing'] = facing[0]
    return _carry(native_solid(spec), raw['solid'])


def _line_of(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() != GeomAbs_Line:
        return None
    a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
    length = a.Distance(b)
    if length <= 1e-12:
        return None
    return [a.X(), a.Y(), a.Z()], [(b.X() - a.X()) / length, (b.Y() - a.Y()) / length, (b.Z() - a.Z()) / length], length


def _make_full(s, base):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    face = _one_face(base, s['near'], s.get('facing'), 'to round away')
    straight, explorer = [], TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        edge = occ_edge(explorer.Current())
        line = _line_of(edge)
        if line and not any(edge.IsSame(other[0]) for other in straight):
            straight.append((edge, *line))
        explorer.Next()
    best = None
    for i, (e1, p1, d1, l1) in enumerate(straight):
        for e2, p2, d2, l2 in straight[i + 1:]:
            if abs(abs(sum(x * y for x, y in zip(d1, d2))) - 1.0) > 1e-6:
                continue
            gap = [q - p for p, q in zip(p1, p2)]
            along = sum(g * d for g, d in zip(gap, d1))
            width = math.sqrt(max(sum(g * g for g in gap) - along * along, 0.0))
            if width <= 1e-9:
                continue
            key = (min(l1, l2), -width)         # the longest pair; of equal length the narrowest
            if best is None or key > best[0]:
                best = (key, e1, e2, width)
    if best is None:
        raise ValueError('Full round: the face has no two parallel straight edges to round between (a strip between two side faces); pick the middle face of the three')
    _, e1, e2, width = best
    return _fillet(base, [(e1, width * FULL_ROUND_SHARE), (e2, width * FULL_ROUND_SHARE)], 'Full round fillet')


def make_fillet(s):
    from mtstudio.kernel.geometry_kernel import build_shape
    base = build_shape(s['solid'])
    return {'multi': _make_multi, 'faces': _make_faces, 'full': _make_full}[s['kind']](s, base)
