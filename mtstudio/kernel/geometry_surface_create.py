"""Surface > Create: revolve, sweep, boundary (filling with tangent edges, or Coons), offset, ruled and blend surfaces.

Each operation returns a Surface value whose `surface_spec` recipe (geometry_surface_recipes) rebuilds the exact face, so Thicken, Trim,
Stitch and the exports can take it further."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_surface_recipes import (curve_edges, curve_recipe, curve_wire, edges_of, face_normal, faces, joints, kind, make,
                                                     nearest, recipe_of, shape, spline_edge, vector, wire_of)

CONTINUITY = ('C0', 'G1', 'G2')


def _continuity(name):
    from OCP.GeomAbs import GeomAbs_C0, GeomAbs_G1, GeomAbs_G2
    text = str(name or 'C0').strip().upper()
    text = 'C0' if text == 'G0' else text
    if text not in CONTINUITY:
        raise ValueError(f"continuity must be one of: {', '.join(CONTINUITY)}")
    return {'C0': GeomAbs_C0, 'G1': GeomAbs_G1, 'G2': GeomAbs_G2}[text]


def _single(shape_, what):
    found = faces(shape_)
    if not found:
        raise ValueError(f'The {what} came out without a face')
    return shape_ if len(found) > 1 else found[0]


# ---------------------------------------------------------------- revolve
@kind('revolve')
def _revolve(r):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    axis = gp_Ax1(gp_Pnt(*r['origin']), gp_Dir(*r['axis']))
    profile = curve_wire(r['profile'])
    if r.get('start'):      # the profile turned to the start angle first (two angles, or symmetric about the profile)
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
        from OCP.gp import gp_Trsf
        turn = gp_Trsf()
        turn.SetRotation(axis, r['start'])
        profile = BRepBuilderAPI_Transform(profile, turn, True).Shape()
    maker = BRepPrimAPI_MakeRevol(profile, axis, r['angle'], True)
    maker.Build()
    if not maker.IsDone():
        raise ValueError('The profile could not be revolved about that axis')
    return _single(maker.Shape(), 'revolved surface')


def op_revolve_surface(raw):
    from mtstudio.kernel.geometry_kernel import _line, _num
    start, end = _line(raw['axis'])
    axis = [b - a for a, b in zip(start, end)]
    size = math.sqrt(sum(c * c for c in axis))
    angle = _num(raw.get('angle', 2 * math.pi), 'angle', positive=True)
    extent = str(raw.get('extent') or 'one side')
    if extent not in ('one side', 'symmetric', 'two sides'):
        raise ValueError('extent is one side, symmetric or two sides')
    first = 0.0
    if extent == 'symmetric':
        first = -angle / 2
    elif extent == 'two sides':
        back = _num(raw.get('angle2') or 0.0, 'angle2')
        if back < 0:
            raise ValueError('angle2 must not be negative')
        first, angle = -back, angle + back
    if angle > 2 * math.pi + 1e-9:
        raise ValueError('The angle must not exceed 360 degrees (both sides together)')
    recipe = {'kind': 'revolve', 'profile': curve_recipe(raw['profile'], 'profile'), 'origin': list(start), 'axis': [c / size for c in axis],
              'angle': min(angle, 2 * math.pi)}
    if abs(first) > 1e-12:
        recipe['start'] = first
    return {'surface': make(recipe, 'revolved surface')}


# ---------------------------------------------------------------- sweep
SWEEP_MODES = ('corrected', 'frenet', 'fixed')


@kind('sweep')
def _sweep(r):
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from OCP.gp import gp_Ax2
    maker = BRepOffsetAPI_MakePipeShell(curve_wire(r['path']))
    mode = r.get('mode', 'corrected')
    maker.SetMode(gp_Ax2()) if mode == 'fixed' else maker.SetMode(mode == 'frenet')   # fixed: every section parallel to the first
    maker.Add(curve_wire(r['profile']), False, False)
    maker.Build()
    if not maker.IsDone():
        raise ValueError('The profile could not be swept along that path: the path may bend tighter than the profile is wide')
    return _single(maker.Shape(), 'swept surface')


def op_sweep_surface(raw):
    mode = str(raw.get('mode') or 'corrected').strip().lower()
    if mode not in SWEEP_MODES:
        raise ValueError(f"mode must be one of: {', '.join(SWEEP_MODES)}")
    recipe = {'kind': 'sweep', 'profile': curve_recipe(raw['profile'], 'profile'), 'path': curve_recipe(raw['path'], 'path'), 'mode': mode}
    return {'surface': make(recipe, 'swept surface')}


# ---------------------------------------------------------------- boundary
def _bspline(edge):
    from mtstudio.kernel.geometry_surface_recipes import bspline_of_edge
    return bspline_of_edge(edge)


def with_pcurves(face):
    """A face that can carry a tangent (G1/G2) constraint: a planar face is given as the same face converted to a B-spline (BRepFill_Filling and
    GeomPlate quietly ignore the tangency of a plane along an edge, while a B-spline face of the same plane works)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_NurbsConvert
    from OCP.GeomAbs import GeomAbs_Plane
    if face is None or BRepAdaptor_Surface(face).GetType() != GeomAbs_Plane:
        return face
    return faces(BRepBuilderAPI_NurbsConvert(face, True).Shape())[0]


def as_support(edge, face):
    """(edge, face) ready for a tangent constraint: the face from with_pcurves and its edge that runs where `edge` runs."""
    support = with_pcurves(face)
    if support is face:
        return edge, face
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from mtstudio.kernel.geometry_surface_recipes import vertex, distance
    curve = BRepAdaptor_Curve(edge)
    middle = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
    return nearest(edges_of(support), [middle.X(), middle.Y(), middle.Z()]), support


def _supporting_edge(edge, supports, tolerance):
    """The edge of a supporting face that runs along `edge` (both ends and the middle within tolerance), and that face."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from mtstudio.kernel.geometry_surface_recipes import distance, vertex
    curve = BRepAdaptor_Curve(edge)
    probes = [curve.Value(curve.FirstParameter() + (curve.LastParameter() - curve.FirstParameter()) * t) for t in (0.0, 0.5, 1.0)]
    for face in supports:
        for candidate in edges_of(face):
            if all(distance(candidate, vertex([p.X(), p.Y(), p.Z()])) < tolerance for p in probes):
                return candidate, face
    return None, None


@kind('boundary')
def _boundary(r):
    rows = [(index, edge) for index, row in enumerate(r['curves']) for edge in curve_edges(row)]
    edges = [edge for _, edge in rows]
    if r.get('method') == 'coons':
        return _coons(edges)
    supports = [with_pcurves(face) for recipe in r.get('adjacent') or [] for face in faces(shape(recipe))]
    high = ('G3','G4')
    if r.get('continuity') in high or any(c in high for c in r.get('per', [])):
        from mtstudio.kernel.geometry_surface_hermite import constrained_patch
        default = r.get('continuity','C0')
        choices = r.get('per') or [default]*len(r['curves'])
        constraints = []
        for index, edge in rows:
            _, support = _supporting_edge(edge,supports,r.get('tolerance',1e-5))
            if choices[index] in high and not support and (r.get('per') or not supports):
                raise ValueError('High-order continuity needs an adjacent surface along the selected edge.')
            constraints.append((edge,support,int(choices[index][-1]) if support else 0))
        if not any(order >= 3 for _,_,order in constraints):
            raise ValueError('No boundary edge meets a support for the requested continuity.')
        seed = _boundary({**r, 'adjacent': [], 'continuity': 'C0', 'per': []})
        from mtstudio.kernel.geometry_surface_hermite import fair_patch
        from mtstudio.kernel.geometry_surface_joints import best
        through = r.get('through') or []
        return best([lambda: fair_patch(seed,constraints,through), lambda: constrained_patch(seed,constraints,through)], constraints)
    joints = _boundary_joints(r, rows, supports)
    if not joints:
        return _filled_boundary(r, rows, supports)
    from mtstudio.kernel.geometry_surface_hermite import fair_patch
    from mtstudio.kernel.geometry_surface_joints import best
    held = [next(((edge, face, order) for other, face, order in joints if other is edge), (edge, None, 0)) for _, edge in rows]
    seed = lambda: _filled_boundary({**r, 'continuity': 'C0', 'per': []}, rows, [])
    ways = [lambda corner=corner: fair_patch(seed(), held, r.get('through') or [], corner) for corner in (0.0, 0.04, 0.12)]
    if all(order < 2 for _, _, order in joints):      # Open CASCADE's filling refuses G2, and its G1 was 12 to 21 degrees off (2026-12-17)
        ways.append(lambda: _filled_boundary(r, rows, supports))
    return best(ways, joints)


@joints('boundary', 'boundary surface')
def _boundary_said(r):
    if r.get('method') == 'coons' or not r.get('adjacent'):
        return []
    rows = [(index, edge) for index, row in enumerate(r['curves']) for edge in curve_edges(row)]
    return _boundary_joints(r, rows, [with_pcurves(face) for recipe in r['adjacent'] for face in faces(shape(recipe))])


def _boundary_joints(r, rows, supports):
    """[(boundary edge, the neighbour it runs along, 1 or 2)] of the edges that ask for G1 or G2 and have a neighbour."""
    per, out = r.get('per'), []
    for index, edge in rows:
        rule = str(per[index] if per else r.get('continuity') or ('G1' if supports else 'C0')).upper()
        face = _supporting_edge(edge, supports, r.get('tolerance', 1e-5))[1] if supports and rule not in ('C0', 'G0') else None
        if face is not None:
            out.append((edge, face, int(rule[-1])))
    return out


def _filled_boundary(r, rows, supports):
    from OCP.BRepFill import BRepFill_Filling
    from OCP.GeomAbs import GeomAbs_C0
    from OCP.gp import gp_Pnt
    order = _continuity(r.get('continuity', 'G1' if supports else 'C0'))
    per = r.get('per')      # a continuity for each boundary curve, where it meets a neighbouring surface
    filling = BRepFill_Filling()
    for index, edge in rows:
        along, face = _supporting_edge(edge, supports, r.get('tolerance', 1e-5)) if supports else (None, None)
        rule = _continuity(per[index]) if per else order
        if face is not None and rule != GeomAbs_C0:
            filling.Add(along, face, rule, True)
        else:
            filling.Add(edge, GeomAbs_C0, True)
    for point in r.get('through') or []:
        filling.Add(gp_Pnt(*point))
    filling.Build()
    if not filling.IsDone():
        raise ValueError('The boundary surface could not be built: the curves must join end to end into one closed loop')
    return filling.Face()


def _coons(edges):
    """A Coons patch across two, three or four boundary curves that meet end to end (GeomFill_BSplineCurves, Coons style)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.GeomFill import GeomFill_BSplineCurves, GeomFill_CoonsStyle
    if not 2 <= len(edges) <= 4:
        raise ValueError('A Coons patch needs two, three or four boundary curves')
    curves = _chained([_bspline(e) for e in edges])
    for curve in curves:          # a Coons patch needs at least four poles each way: a straight edge (degree 1, two poles) is raised to a cubic
        if curve.NbPoles() < 4:
            curve.IncreaseDegree(max(3, curve.Degree()))
    patch = GeomFill_BSplineCurves(*curves, GeomFill_CoonsStyle)
    return BRepBuilderAPI_MakeFace(patch.Surface(), 1e-7).Face()


def _chained(curves):
    """The curves turned so each starts where the one before ends (as GeomFill expects a loop)."""
    def ends(c):
        a, b = c.StartPoint(), c.EndPoint()
        return [a.X(), a.Y(), a.Z()], [b.X(), b.Y(), b.Z()]
    ordered = [curves[0]]
    rest = list(curves[1:])
    while rest:
        tail = ends(ordered[-1])[1]
        best = min(rest, key=lambda c: min(math.dist(tail, ends(c)[0]), math.dist(tail, ends(c)[1])))
        rest.remove(best)
        first, last = ends(best)
        if math.dist(tail, last) < math.dist(tail, first):
            best = best.Reversed()
        ordered.append(best)
    gap = max(math.dist(ends(a)[1], ends(b)[0]) for a, b in zip(ordered, ordered[1:] + ordered[:1]))
    if len(ordered) > 2 and gap > 1e-5:
        raise ValueError(f'The boundary curves do not meet end to end (a gap of {gap * 1000:.3f} mm)')
    if len(ordered) == 2:      # two curves: the patch runs between them; GeomFill expects them in the same sense
        ordered[1] = ordered[1].Reversed()
    return ordered


def op_boundary_surface(raw):
    from mtstudio.kernel.geometry_kernel import _point
    method = str(raw.get('method') or 'filling').strip().lower()
    if method not in ('filling', 'coons'):
        raise ValueError('method must be filling (any number of curves, tangent to neighbouring surfaces) or coons (two to four curves)')
    curves = [curve_recipe(c, f'curves[{i}]') for i, c in enumerate(raw.get('curves') or [])]
    if not curves:
        raise ValueError('A boundary surface needs its boundary curves')
    recipe = {'kind': 'boundary', 'curves': curves, 'method': method}
    adjacent = [recipe_of(s, 'Boundary surface') for s in raw.get('adjacent') or []]
    if adjacent:
        recipe['adjacent'] = adjacent
    continuity = str(raw.get('continuity') or ('G1' if adjacent else 'C0')).strip().upper()
    if continuity not in ('G3','G4'):
        _continuity(continuity)
    elif method == 'coons':
        raise ValueError('Choose the filling method to match derivatives on adjacent surfaces.')
    recipe['continuity'] = continuity
    per = [str(c or continuity).strip().upper() for c in raw.get('continuities') or []]
    if per:
        if len(per) != len(curves):
            raise ValueError(f'continuities gives one continuity per boundary curve: {len(curves)} curves, {len(per)} continuities')
        for c in per:
            if c not in ('G3','G4'):
                _continuity(c)
            elif method == 'coons':
                raise ValueError('Choose the filling method for high-order edge continuity.')
        recipe['per'] = per
    through = [list(_point(p, 'through')) for p in raw.get('through') or []]
    if through:
        recipe['through'] = through
    return {'surface': make(recipe, 'boundary surface')}


# ---------------------------------------------------------------- offset
@kind('offset')
def _offset(r):
    from OCP.BRepOffset import BRepOffset_Skin
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
    from OCP.GeomAbs import GeomAbs_Arc
    from mtstudio.kernel.geometry_wall import has_sharp_edge, offset_skin
    if has_sharp_edge(shape(r['surface'])):
        try:
            return offset_skin(shape(r['surface']), r['distance'])
        except ValueError as error:
            raise ValueError(f'The surface could not be offset by that distance: {error}') from None
    maker = BRepOffsetAPI_MakeOffsetShape()
    maker.PerformByJoin(shape(r['surface']), r['distance'], r.get('tolerance', 1e-7), BRepOffset_Skin, False, False, GeomAbs_Arc, False)
    if not maker.IsDone():
        raise ValueError('The surface could not be offset by that distance: it may bend tighter than the distance')
    return _single(maker.Shape(), 'offset surface')


def op_offset_surface(raw):
    from mtstudio.kernel.geometry_kernel import _num
    distance = _num(raw['distance'], 'distance')
    if abs(distance) < 1e-9:
        raise ValueError('distance must not be zero')
    recipe = {'kind': 'offset', 'surface': recipe_of(raw['surface'], 'Offset surface'), 'distance': distance}
    return {'surface': make(recipe, 'offset surface')}


# ---------------------------------------------------------------- ruled
@kind('ruled')
def _ruled(r):
    from OCP.BRepFill import BRepFill
    a, b = curve_wire(r['curveA']), curve_wire(r['curveB'])
    return _single(BRepFill.Shell_s(a, b) if len(edges_of(a)) > 1 or len(edges_of(b)) > 1 else BRepFill.Face_s(edges_of(a)[0], edges_of(b)[0]),
                   'ruled surface')


def op_ruled_surface(raw):
    recipe = {'kind': 'ruled', 'curveA': curve_recipe(raw['curveA'], 'curveA'), 'curveB': curve_recipe(raw['curveB'], 'curveB')}
    return {'surface': make(recipe, 'ruled surface')}


# ---------------------------------------------------------------- blend
def _edge_ends(edge):
    from OCP.BRep import BRep_Tool
    from OCP.TopExp import TopExp
    a, b = BRep_Tool.Pnt_s(TopExp.FirstVertex_s(edge)), BRep_Tool.Pnt_s(TopExp.LastVertex_s(edge))
    return [a.X(), a.Y(), a.Z()], [b.X(), b.Y(), b.Z()]


def picked_edge(surface_shape, point):
    """The edge of a surface nearest a point, and the face it bounds."""
    candidates = [(edge, face) for face in faces(surface_shape) for edge in edges_of(face)]
    edge = nearest([e for e, _ in candidates], point)
    return edge, next(f for e, f in candidates if e.IsSame(edge))


@kind('blend')
def _blend(r):
    edge_a, face_a = picked_edge(shape(r['surfaceA']), r['nearA'])
    edge_b, face_b = picked_edge(shape(r['surfaceB']), r['nearB'])
    a0, a1 = _edge_ends(edge_a)
    b0, b1 = _edge_ends(edge_b)
    from mtstudio.kernel.geometry_surface_hermite import EdgeSupport, between
    from mtstudio.kernel.geometry_surface_joints import best
    order = int(r.get('continuity', 'G1')[1])
    second = int(r['continuityB'][1]) if r.get('continuityB') else order
    exact = lambda: between(EdgeSupport(edge_a, face_a), EdgeSupport(edge_b, face_b), order, second)
    if math.dist(a0, a1) < 1e-8 or math.dist(b0, b1) < 1e-8:
        return exact()
    # Open CASCADE's filling is the second way: its "tangent" was 3 to 21 degrees off along curved edges, and it refuses G2 (2026-12-17)
    ways = [exact] if 2 in (order, second) else [exact, lambda: _filled_blend(r, edge_a, face_a, edge_b, face_b)]
    return best(ways, [(edge_a, face_a, order), (edge_b, face_b, second)])


@joints('blend', 'blend')
def _blend_joints(r):
    edge_a, face_a = picked_edge(shape(r['surfaceA']), r['nearA'])
    edge_b, face_b = picked_edge(shape(r['surfaceB']), r['nearB'])
    order = int(r.get('continuity', 'G1')[1])
    return [(edge_a, face_a, order), (edge_b, face_b, int(r['continuityB'][1]) if r.get('continuityB') else order)]


def _filled_blend(r, edge_a, face_a, edge_b, face_b):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepFill import BRepFill_Filling
    from OCP.GeomAbs import GeomAbs_C0
    from OCP.gp import gp_Pnt
    a0, a1 = _edge_ends(edge_a)
    b0, b1 = _edge_ends(edge_b)
    edge_a, face_a = as_support(edge_a, face_a)
    edge_b, face_b = as_support(edge_b, face_b)
    if math.dist(a0, b1) + math.dist(a1, b0) < math.dist(a0, b0) + math.dist(a1, b1):
        b0, b1 = b1, b0
    if min(math.dist(a0, b0), math.dist(a1, b1)) < 1e-7:
        raise ValueError('The two edges touch: there is no gap to blend across')
    order = _continuity(r.get('continuity', 'G1'))
    filling = BRepFill_Filling()
    for edge, face, rule in ((edge_a, face_a, order), (edge_b, face_b, _continuity(r['continuityB']) if r.get('continuityB') else order)):
        if rule == GeomAbs_C0:      # G0: the blend only meets the edge
            filling.Add(edge, GeomAbs_C0, True)
        else:
            filling.Add(edge, face, rule, True)
    for p, q in ((a0, b0), (a1, b1)):
        filling.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*p), gp_Pnt(*q)).Edge(), GeomAbs_C0, True)
    filling.Build()
    if not filling.IsDone():
        raise ValueError('The blend could not be built between those edges')
    return filling.Face()


def op_blend_surface(raw):
    from mtstudio.kernel.geometry_kernel import _point
    continuity = str(raw.get('continuity') or 'G1').strip().upper()
    _continuity(continuity)
    recipe = {'kind': 'blend', 'surfaceA': recipe_of(raw['surfaceA'], 'Blend surface'), 'surfaceB': recipe_of(raw['surfaceB'], 'Blend surface'),
              'nearA': list(_point(raw['nearA'], 'nearA')), 'nearB': list(_point(raw['nearB'], 'nearB')), 'continuity': continuity}
    second = str(raw.get('continuityB') or 'same').strip().upper()
    if second != 'SAME':      # each end its own continuity
        _continuity(second)
        if second != continuity:
            recipe['continuityB'] = second
    return {'surface': make(recipe, 'blend surface')}
