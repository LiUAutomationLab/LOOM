"""Surface options added in work package P15 (the SolidCraft options P12 left over): body edges as a curve (a sweep path, a guide), a loft
held by guide curves and tangent or curvature-continuous to surfaces at its end sections, a crown on boundary and fill patches, patches and
fillers across curved boundary curves, offsets of several faces of a solid (with their tangent neighbours), mitred or rounded corners
between ruled strips, a blend with a bulge and stitched to its surfaces, tangent extensions and extensions up to a plane, a match onto a
chain of target edges, and thickening straight into a body.

Each keeps a recipe (geometry_surface_recipes), so Thicken, Trim and Stitch rebuild them exactly. The options were added to the existing
operations through ops/surface_options.py (EXTENDS): with every new input at its default the operation runs as it did."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_surface_recipes import (bspline_of_edge, bspline_recipe, curve_edges, curve_recipe, curve_value, distance,
                                                     edges_of, face_normal, faces, joints, kind, make, nearest, recipe_of, sewn, shape, vertex,
                                                     wire_of)

TOL = 1e-5


def _xyz(p):
    return [p.X(), p.Y(), p.Z()]


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(a, what='direction'):
    size = math.sqrt(_dot(a, a))
    if size < 1e-12:
        raise ValueError(f'The {what} has no length')
    return [x / size for x in a]


def _ends(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    return _xyz(curve.Value(curve.FirstParameter())), _xyz(curve.Value(curve.LastParameter()))


def _flag(value):
    if isinstance(value, str):
        return value.strip().lower() in ('true', 'yes', '1', 'on')
    return bool(value)


# ---------------------------------------------------------------- body edges as one curve (SC078: a sweep path straight off a body)
def chained(edges):
    """Edges put end to end: [(edge, reversed)], in order along the chain, or an error naming the gap."""
    rows = [(edge, *_ends(edge)) for edge in edges]
    if not rows:
        raise ValueError('Pick at least one edge')
    order = [(rows[0][0], False, rows[0][1], rows[0][2])]
    rest = rows[1:]
    while rest:
        head, tail = order[0][2], order[-1][3]
        best = min(rest, key=lambda r: min(math.dist(tail, r[1]), math.dist(tail, r[2]), math.dist(head, r[1]), math.dist(head, r[2])))
        rest.remove(best)
        edge, a, b = best
        gaps = {'tail a': math.dist(tail, a), 'tail b': math.dist(tail, b), 'head b': math.dist(head, b), 'head a': math.dist(head, a)}
        where = min(gaps, key=gaps.get)
        if gaps[where] > TOL:
            raise ValueError(f'The picked edges do not meet end to end (a gap of {gaps[where] * 1000:.3f} mm): pick a chain of edges')
        if where == 'tail a':
            order.append((edge, False, a, b))
        elif where == 'tail b':
            order.append((edge, True, b, a))
        elif where == 'head b':
            order.insert(0, (edge, False, a, b))
        else:
            order.insert(0, (edge, True, b, a))
    return [(edge, flipped) for edge, flipped, _, _ in order], math.dist(order[0][2], order[-1][3]) < TOL


def chain_recipe(edges):
    """A curve recipe of body edges end to end: each edge exact (a straight edge as a line, any other as its B-spline)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    order, closed = chained(edges)
    parts = []
    for edge, flipped in order:
        a, b = _ends(edge)
        if flipped:
            a, b = b, a
        if BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line:
            parts.append({'points': [a, b], 'mode': 'polyline', 'closed': False})
            continue
        curve = bspline_of_edge(edge)
        if math.dist(_xyz(curve.StartPoint()), a) > math.dist(_xyz(curve.EndPoint()), a):
            curve.Reverse()
        parts.append(bspline_recipe(curve))
    if len(parts) == 1 and not closed:
        return parts[0]
    return {'mode': 'chain', 'parts': parts, 'closed': closed}


def edges_named(raw, key='at', solid_key='solid'):
    from mtstudio.kernel.geometry_construct import picked_edges
    edges, _ = picked_edges(raw, None, key, solid_key)
    unique = []
    for edge in edges:
        if not any(edge.IsSame(e) for e in unique):
            unique.append(edge)
    if not unique:
        raise ValueError(f'Pick at least one edge ({key})')
    return unique


def op_edge_chain_curve(raw):
    """A curve along picked edges of a solid, joined end to end in order (whatever order they were picked in): exact lines, arcs and
    B-splines, for a sweep path, a loft guide or a section."""
    recipe = chain_recipe(edges_named(raw))
    value = curve_value(wire_of(curve_edges(recipe)), recipe, 'edge chain')
    return {'curve': value, 'length': value['length']}


def sweep_path_wrap(impl):
    """sweepSurface with pathAt: the path is the chain of edges of `solid` nearest those points (no separate curve needed)."""
    def run(raw):
        if not raw.get('pathAt'):
            return impl(raw)
        if not isinstance(raw.get('solid'), dict):
            raise ValueError('pathAt names edges of a solid: give the solid too')
        recipe = chain_recipe(edges_named(raw, 'pathAt'))
        path = curve_value(wire_of(curve_edges(recipe)), recipe, 'edge chain')
        return impl({**raw, 'path': path})
    return run


# ---------------------------------------------------------------- guided section loft and end continuity (SC079)
def _one_edge(recipe, what):
    found = curve_edges(recipe)
    if len(found) != 1:
        raise ValueError(f'With guides or end continuity each {what} must be one curve (a line, an arc or a spline), not a chain of {len(found)}')
    return found[0]


def _side_curves(sections, starts):
    """The two sides of a loft without guides: splines through the ends of the sections, in order, leaving the first section along the
    start surface (and arriving at the last along the end surface) where the loft is to be tangent there. starts: [(face, edge) or None]
    for the first and the last section."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.occ_compat import harray1_pnt
    from OCP.collections import Array1_gp_Vec, HArray1_bool
    rows = [list(_ends(sections[0]))]
    for edge in sections[1:]:
        a, b = _ends(edge)
        rows.append([a, b] if math.dist(a, rows[-1][0]) <= math.dist(b, rows[-1][0]) else [b, a])
    sides = []
    for k in (0, 1):
        points = [row[k] for row in rows]
        array = harray1_pnt(1, len(points))
        for i, p in enumerate(points, start=1):
            array.SetValue(i, gp_Pnt(*p))
        interpolation = GeomAPI_Interpolate(array, False, 1e-9)
        tangents, flags = Array1_gp_Vec(1, len(points)), HArray1_bool(1, len(points))
        held = False
        for i, point in enumerate(points, start=1):
            flags.SetValue(i, False)
            tangents.SetValue(i, gp_Vec(0, 0, 0))
        for index, support, sign in ((1, starts[0], 1.0), (len(points), starts[1], -1.0)):
            if support is None:
                continue
            face, edge = support
            way = _outward(face, edge, points[index - 1])
            tangents.SetValue(index, gp_Vec(*[sign * c * math.dist(points[0], points[-1]) for c in way]))
            flags.SetValue(index, True)
            held = True
        if held:
            interpolation.Load(tangents, flags, True)
        interpolation.Perform()
        if not interpolation.IsDone():
            raise ValueError('The loft sides could not be drawn through the ends of the sections')
        sides.append(BRepBuilderAPI_MakeEdge(interpolation.Curve()).Edge())
    return sides


def _middle(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    return _xyz(curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2))


def _along(edge, count=15):
    """Points along an edge, its ends left out: the curves round the outside hold those."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    first, last = curve.FirstParameter(), curve.LastParameter()
    return [_xyz(curve.Value(first + (last - first) * i / (count + 1))) for i in range(1, count + 1)]


@joints('guided loft', 'loft')
def _guided_joints(r):
    from mtstudio.kernel.geometry_surface_create import _supporting_edge, with_pcurves
    out = []
    for section, key in ((r['sections'][0], 'start'), (r['sections'][-1], 'end')):
        if r.get(key) and r.get(key + 'Continuity', 'G0') != 'G0':
            along, face = _supporting_edge(_one_edge(section, 'section'), [with_pcurves(f) for f in faces(shape(r[key]))], 1e-4)
            if face is None:
                raise ValueError(f'The {key}Surface has no edge along that end section: it must end where the loft starts')
            out.append((along, face, int(r[key + 'Continuity'][1])))
    return out


@kind('guided loft')
def _guided_loft(r, plain=False):
    """BRepFill_Filling bounded by the first and last sections and the two outer guides (else the smooth loft's own sides); the inner
    sections and guides are held as curves the surface passes through; an end section is tangent (G1) or curvature continuous (G2) to the
    surface given there."""
    from OCP.BRepFill import BRepFill_Filling
    from OCP.GeomAbs import GeomAbs_C0
    from mtstudio.kernel.geometry_surface_create import _continuity, _supporting_edge, with_pcurves
    from mtstudio.kernel.geometry_surface_hermite import fair_patch
    from mtstudio.kernel.geometry_surface_joints import best
    sections = [_one_edge(s, 'section') for s in r['sections']]
    guides = [_one_edge(g, 'guide') for g in r.get('guides') or []]
    inside = [point for edge in sections[1:-1] + guides[1:-1] for point in _along(edge)]
    asked = _guided_joints(r)
    if not plain and asked and not guides and not r.get('through'):
        from mtstudio.kernel.geometry_surface_hermite import through_sections
        sides_ = {key: next((row for row in asked if distance(row[0], vertex(_middle(edge))) < 1e-5), (None, None, 0)) for key, edge in (('start', sections[0]), ('end', sections[-1]))}
        return through_sections([sides_['start'][0] or sections[0], *sections[1:-1], sides_['end'][0] or sections[-1]],
                                sides_['start'][1], sides_['end'][1], sides_['start'][2], sides_['end'][2])
    if not plain and (inside or asked):
        # the filling passes "near" the inner curves (0.13 to 0.30 mm off in a net of three by three) and refuses G2 (2026-12-17): a patch held to them comes first
        seed = _guided_loft({**r, 'startContinuity': 'G0', 'endContinuity': 'G0', 'sidesOf': [r.get('startContinuity', 'G0'), r.get('endContinuity', 'G0')]}, plain=True)
        outer = []
        for edge in edges_of(seed):
            match = next((row for row in asked if distance(row[0], vertex(_middle(edge))) < 1e-5), None)
            outer.append(match or (edge, None, 0))
        ways = [lambda corner=corner: fair_patch(seed, outer, [*inside, *(r.get('through') or [])], corner) for corner in (0.0, 0.04, 0.12)]
        filled = [] if any(order > 1 for _, _, order in asked) else [lambda: _guided_loft(r, plain=True)]
        return best(ways + filled, asked)
    ends, held = [], []
    for edge, support, rule, what in ((sections[0], r.get('start'), r.get('startContinuity', 'G0'), 'startSurface'),
                                      (sections[-1], r.get('end'), r.get('endContinuity', 'G0'), 'endSurface')):
        if support and rule in ('G1', 'G2'):
            along, face = _supporting_edge(edge, [with_pcurves(f) for f in faces(shape(support))], 1e-4)
            if face is None:
                raise ValueError(f'The {what} has no edge along that end section: it must end where the loft starts')
            ends.append((along, face, _continuity(rule)))
            held.append((face, along))
        else:
            ends.append((edge, None, GeomAbs_C0))
            wish = (r.get('sidesOf') or ['G0', 'G0'])[0 if what == 'startSurface' else 1]      # the sides leave along the neighbour even where the end is only a first guess
            along, face = _supporting_edge(edge, [with_pcurves(f) for f in faces(shape(support))], 1e-4) if support and wish != 'G0' else (None, None)
            held.append((face, along) if face is not None else None)
    sides, inner = (guides[:1] + guides[-1:], guides[1:-1]) if guides else (_side_curves(sections, held), [])
    filling = BRepFill_Filling()
    for edge, face, rule in ends:
        if face is None:
            filling.Add(edge, rule, True)
        else:
            filling.Add(edge, face, rule, True)
    for side in sides:
        filling.Add(side, GeomAbs_C0, True)
    for edge in sections[1:-1] + inner:
        filling.Add(edge, GeomAbs_C0, False)
    from OCP.gp import gp_Pnt
    for point in r.get('through') or []:      # a crown: the middle raised along the normal
        filling.Add(gp_Pnt(*point))
    filling.Build()
    if not filling.IsDone():
        raise ValueError('The guided loft could not be built: the guides must run from the ends of the first section to the ends of the last')
    from OCP.ShapeFix import ShapeFix_Face
    fixer = ShapeFix_Face(filling.Face())      # the boundary edges come from different curves: their wire is mended into one
    fixer.Perform()
    return fixer.Face()


LOFT_CONTINUITY = ('G0', 'G1', 'G2')


def section_loft_wrap(impl):
    def run(raw):
        guides = [g for g in (raw.get('guides') or []) if g]
        start, end = raw.get('startSurface'), raw.get('endSurface')
        rules = [str(raw.get(k) or 'G0').strip().upper() for k in ('startContinuity', 'endContinuity')]
        for rule in rules:
            if rule not in LOFT_CONTINUITY:
                raise ValueError(f"startContinuity and endContinuity are one of: {', '.join(LOFT_CONTINUITY)}")
        tangent = [isinstance(support, dict) and rule != 'G0' for support, rule in ((start, rules[0]), (end, rules[1]))]
        from mtstudio.kernel.geometry_kernel import _num
        crown = _num(raw.get('crown') or 0.0, 'crown')
        if not guides and not any(tangent) and not crown:
            return impl(raw)
        if len(guides) == 1:
            raise ValueError('Give two guide curves or more (one each side of the sections), or none')
        if raw.get('closed') or raw.get('ruled'):
            raise ValueError('Guides, end continuity and crown loft open sections smoothly: leave ruled and closed off')
        sections = [curve_recipe(s, f'section {i + 1}') for i, s in enumerate(s for s in (raw.get('sections') or []) if s)]
        if len(sections) < 2:
            raise ValueError('A loft needs at least two section curves')
        if any(s.get('closed') for s in sections):
            raise ValueError('Guides and end continuity take open sections')
        recipe = {'kind': 'guided loft', 'sections': sections}
        if guides:
            recipe['guides'] = [curve_recipe(g, f'guide {i + 1}') for i, g in enumerate(guides)]
            ends = [p for s in (sections[0], sections[-1]) for p in _ends(_one_edge(s, 'section'))]
            for guide in (recipe['guides'][0], recipe['guides'][-1]):
                a, b = _ends(_one_edge(guide, 'guide'))
                if min(math.dist(a, p) for p in ends) > 1e-4 or min(math.dist(b, p) for p in ends) > 1e-4:
                    raise ValueError('The outer guides must run from an end of the first section to an end of the last section')
        for key, support, rule in (('start', start, rules[0]), ('end', end, rules[1])):
            if isinstance(support, dict) and rule != 'G0':
                recipe[key] = recipe_of(support, 'Section loft (end surface)')
                recipe[key + 'Continuity'] = rule
        value = make(recipe, 'lofted surface')
        if crown:
            recipe['through'] = [crown_point(value, crown)]
            value = make(recipe, 'lofted surface')
        return {'surface': value}
    return run


# ---------------------------------------------------------------- crown (SC080, SC081): the middle of a patch raised along its normal
def crown_point(value, crown):
    """The point of a patch nearest the middle of its boundary, moved `crown` along the patch's normal there (a positive crown bulges the
    way the patch faces)."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_construct import surface_point
    face = faces(shape(value['surface_spec']))[0]
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(face, props)        # the middle of the boundary, not of the area
    here, _ = surface_point(face, _xyz(props.CentreOfMass()))
    n = face_normal(face, here)
    return [h + crown * c for h, c in zip(here, n)]


def boundary_wrap(impl):
    """boundarySurface with crown (the middle raised along the normal) and join (the patch sewn to the surfaces it touches)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        crown = _num(raw.get('crown') or 0.0, 'crown')
        join = [s for s in (raw.get('join') or []) if s]
        if not crown and not join:
            return impl(raw)
        value = impl(raw)['surface']
        if crown:
            if value['surface_spec'].get('method') == 'coons':
                raise ValueError('crown needs the filling method (a Coons patch goes only through its boundary)')
            through = [*(raw.get('through') or []), {'coordinates': crown_point(value, crown)}]
            value = impl({**raw, 'through': through})['surface']
        if join:
            recipe = {'kind': 'sew', 'surfaces': [value['surface_spec'], *[recipe_of(s, 'Boundary surface (join)') for s in join]], 'tolerance': 1e-5}
            value = make(recipe, 'boundary surface')
        return {'surface': value}
    return run


def fill_wrap(impl):
    """fillSurface with boundary curves (any curves meeting end to end, not only straight edges between points), tangent to adjacent
    surfaces edge by edge (continuities, as BoundarySurface), and a crown."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        crown = _num(raw.get('crown') or 0.0, 'crown')
        curves = [c for c in (raw.get('curves') or []) if c]
        if not curves and not crown:
            return impl(raw)
        if curves:
            if raw.get('boundary'):
                raise ValueError('Give the boundary as points or as curves, not both')
            from mtstudio.kernel.geometry_surface_create import op_boundary_surface
            build = lambda through: op_boundary_surface({'curves': curves, 'method': 'filling', 'through': through, 'adjacent': raw.get('adjacent') or [],
                                                         'continuities': raw.get('continuities') or [],
                                                         'continuity': 'G1' if raw.get('adjacent') else 'C0'})
        else:
            if raw.get('adjacent') or raw.get('continuities'):
                raise ValueError('adjacent and continuities need the boundary as curves')
            build = lambda through: impl({**raw, 'through': through})
        through = list(raw.get('through') or [])
        value = build(through)['surface']
        if crown:
            value = build([*through, {'coordinates': crown_point(value, crown)}])['surface']
        return {'surface': value}
    return run


# ---------------------------------------------------------------- offset of several faces (SC082)
@kind('solid faces')
def _solid_faces(r):
    """Faces of a solid (by points on them, and their tangent neighbours when chain is on), sewn into one surface."""
    from mtstudio.kernel.geometry_kernel import _select_faces, build_shape
    base = build_shape(r['solid'])
    chosen = []
    for index, point in enumerate(r['near']):
        way = (r.get('facing') or [])[index:index + 1]
        for face in _select_faces(base, '', [point], way if way and way[0] else None):
            if not any(face.IsSame(f) for f in chosen):
                chosen.append(face)
    if r.get('chain'):      # and every face joined to them across a smooth (tangent) edge
        from mtstudio.kernel.geometry_feature_options import tangent_chain
        chosen = tangent_chain(base, chosen)
    return chosen[0] if len(chosen) == 1 else sewn(chosen, 1e-6)


def offset_faces_wrap(impl):
    """offsetFaceSurface with several faces (one point on each), chain (their tangent neighbours too) and tolerance: the faces are sewn and
    offset as one surface (BRepOffsetAPI_MakeOffsetShape, skin mode, arcs at convex edges)."""
    def run(raw):
        from mtstudio.kernel.geometry_face_edit import picked_spec
        from mtstudio.kernel.geometry_kernel import _num
        chain = _flag(raw.get('chain'))
        tolerance = _num(raw.get('tolerance') or 0.0, 'tolerance')
        if len(raw.get('at') or []) <= 1 and not chain and not tolerance:
            return impl(raw)
        if tolerance < 0:
            raise ValueError('tolerance must not be negative')
        spec = picked_spec(raw)
        distance_ = _num(raw['distance'], 'distance')
        if abs(distance_) < 1e-9:
            raise ValueError('distance must not be zero')
        source = {'kind': 'solid faces', 'solid': spec['solid'], 'near': spec['near'], 'chain': chain, **({'facing': spec['facing']} if spec.get('facing') else {})}
        recipe = {'kind': 'offset', 'surface': source, 'distance': distance_}
        if tolerance:
            recipe['tolerance'] = tolerance
        value = make(recipe, 'offset surface')
        return {'surface': value, 'area': value['area']}
    return run


# ---------------------------------------------------------------- blend: bulge and stitched to its surfaces (SC084)
def _outward(face, edge, point):
    """The unit direction in a face's tangent plane, square to the edge at `point`, pointing out of the face past the edge."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    from OCP.BRep import BRep_Tool
    from OCP.gp import gp_Pnt, gp_Vec
    curve = BRep_Tool.Curve_s(edge, 0.0, 0.0)
    t = GeomAPI_ProjectPointOnCurve(gp_Pnt(*point), curve).LowerDistanceParameter()
    p, d = gp_Pnt(), gp_Vec()
    curve.D1(t, p, d)
    n = face_normal(face, point)
    across = _unit(_cross([d.X(), d.Y(), d.Z()], n), 'edge tangent')
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    if _dot(_sub(point, _xyz(props.CentreOfMass())), across) < 0:
        across = [-c for c in across]
    return across


@kind('bulged blend')
def _bulged_blend(r):
    """A blend whose cross sections are cubic Hermite curves: leaving one edge along its surface and arriving along the other's, the end
    tangents `bulge` times the gap long (bulge 1: as long as the gap; more swells the blend, less flattens it), fitted as one B-spline
    surface. A G0 end leaves along the straight line to the other side."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.GeomAPI import GeomAPI_PointsToBSplineSurface
    from OCP.GeomAbs import GeomAbs_C2
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_surface_create import picked_edge
    from mtstudio.kernel.geometry_surface_recipes import arrays
    edge_a, face_a = picked_edge(shape(r['surfaceA']), r['nearA'])
    edge_b, face_b = picked_edge(shape(r['surfaceB']), r['nearB'])
    ca, cb = BRepAdaptor_Curve(edge_a), BRepAdaptor_Curve(edge_b)
    a0, a1 = _ends(edge_a)
    b0, b1 = _ends(edge_b)
    flipped = math.dist(a0, b1) + math.dist(a1, b0) < math.dist(a0, b0) + math.dist(a1, b1)
    rule_a, rule_b = r.get('continuity', 'G1'), r.get('continuityB') or r.get('continuity', 'G1')
    along, across, bulge = 17, 9, r['bulge']
    _, _, _, Grid = arrays()
    grid = Grid(1, along, 1, across)
    for i in range(along):
        s = i / (along - 1)
        pa = _xyz(ca.Value(ca.FirstParameter() + (ca.LastParameter() - ca.FirstParameter()) * s))
        sb = 1 - s if flipped else s
        pb = _xyz(cb.Value(cb.FirstParameter() + (cb.LastParameter() - cb.FirstParameter()) * sb))
        gap = math.dist(pa, pb)
        if gap < 1e-9:
            raise ValueError('The two edges touch: there is no gap to blend across')
        chord = _unit(_sub(pb, pa), 'gap')
        ta = chord if rule_a == 'G0' else _outward(face_a, edge_a, pa)
        tb = chord if rule_b == 'G0' else [-c for c in _outward(face_b, edge_b, pb)]
        m = bulge * gap
        for j in range(across):
            t = j / (across - 1)
            h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
            grid.SetValue(i + 1, j + 1, gp_Pnt(*[h00 * pa[k] + h10 * m * ta[k] + h01 * pb[k] + h11 * m * tb[k] for k in range(3)]))
    fitted = GeomAPI_PointsToBSplineSurface(grid, 3, 8, GeomAbs_C2, 1e-7)
    if not fitted.IsDone():
        raise ValueError('The bulged blend could not be fitted')
    return BRepBuilderAPI_MakeFace(fitted.Surface(), 1e-7).Face()


def blend_wrap(impl):
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        bulge = _num(raw.get('bulge') if raw.get('bulge') is not None else 1.0, 'bulge')
        stitch = _flag(raw.get('stitch'))
        rule = str(raw.get('continuity') or 'G1').upper()
        other = str(raw.get('continuityB') or 'same').upper()
        other = rule if other == 'SAME' else other
        alignment = str(raw.get('alignment') or 'auto').lower()
        if alignment not in ('auto','same','reverse'):
            raise ValueError('Choose auto, same or reverse for edge alignment.')
        seam = _num(raw.get('seam') or 0.0, 'seam') / (2 * math.pi)
        custom = 'G3' in (rule,other) or alignment != 'auto' or seam or abs(bulge - 1.0) > 1e-12      # the sampled bulge was up to 70 degrees off on curved panels (2026-12-17)
        if abs(bulge - 1.0) < 1e-12 and not stitch and not custom:
            return impl(raw)
        if not 0.05 <= bulge <= 10:
            raise ValueError('bulge is a share of the gap, from 0.05 to 10 (1: as before)')
        if custom:
            from mtstudio.kernel.geometry_kernel import _point
            if any(c not in ('G0','G1','G2','G3') for c in (rule,other)):
                raise ValueError('Choose a continuity between G0 and G3 for both ends.')
            recipe = {'kind':'hermite blend', 'surfaceA':recipe_of(raw['surfaceA'],'Blend surface'), 'surfaceB':recipe_of(raw['surfaceB'],'Blend surface'),
                      'nearA':list(_point(raw['nearA'],'nearA')), 'nearB':list(_point(raw['nearB'],'nearB')), 'a':int(rule[1]), 'b':int(other[1]),
                      'bulge':bulge, 'alignment':alignment, 'seam':seam}
            value = make(recipe, 'blend surface')
        else:
            value = impl(raw)['surface']
        if stitch:
            recipe = {'kind': 'sew', 'surfaces': [recipe_of(raw['surfaceA'], 'Blend surface'), value['surface_spec'],
                                                  recipe_of(raw['surfaceB'], 'Blend surface')], 'tolerance': 1e-5}
            value = make(recipe, 'blend surface')
        return {'surface': value}
    return run


@kind('hermite blend')
def _hermite_blend(r):
    from mtstudio.kernel.geometry_surface_create import picked_edge
    from mtstudio.kernel.geometry_surface_hermite import EdgeSupport, between
    edges = [EdgeSupport(*picked_edge(shape(r['surface'+key]), r['near'+key])) for key in ('A','B')]
    return between(*edges, r['a'], r['b'], r['bulge'], r['alignment'], r['seam'])


@joints('hermite blend', 'blend')
def _hermite_joints(r):
    from mtstudio.kernel.geometry_surface_create import picked_edge
    return [(*picked_edge(shape(r['surface' + key]), r['near' + key]), r[key.lower()]) for key in ('A', 'B')]


@joints('bulged blend', 'blend')
def _bulged_joints(r):
    from mtstudio.kernel.geometry_surface_create import _blend_joints
    return _blend_joints(r)


# ---------------------------------------------------------------- extend: tangent mode, up to a plane (SC087)
EXTEND_MODES = ('natural', 'tangent')
STRIP_SAMPLES = 24


def _side_samples(bspline, side, count=STRIP_SAMPLES + 1):
    """Points along one side of a surface's parameter box and the unit direction out of the surface there (along the surface, square to
    no iso but straight on in the parameter direction that leaves the box)."""
    from OCP.gp import gp_Pnt, gp_Vec
    u0, u1, v0, v1 = bspline.Bounds()
    rows = []
    for i in range(count):
        s = i / (count - 1)
        u, v = {'u0': (u0, v0 + (v1 - v0) * s), 'u1': (u1, v0 + (v1 - v0) * s), 'v0': (u0 + (u1 - u0) * s, v0), 'v1': (u0 + (u1 - u0) * s, v1)}[side]
        p, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
        bspline.D1(u, v, p, du, dv)
        way = {'u0': [-du.X(), -du.Y(), -du.Z()], 'u1': [du.X(), du.Y(), du.Z()], 'v0': [-dv.X(), -dv.Y(), -dv.Z()], 'v1': [dv.X(), dv.Y(), dv.Z()]}[side]
        rows.append((_xyz(p), _unit(way, 'surface derivative')))
    return rows


def _reach(rows, plane, length):
    """How far each sample runs: `length`, or up to the plane along its direction."""
    if plane is None:
        return [length] * len(rows)
    origin, n = plane
    out = []
    for p, w in rows:
        along = _dot(w, n)
        if abs(along) < 1e-9:
            raise ValueError('The extension runs along the plane and never reaches it')
        far = _dot(_sub(origin, p), n) / along
        if far <= 1e-9:
            raise ValueError('The plane is behind that edge: the extension does not reach it')
        out.append(far)
    return out


def _picked_face(r, found):
    if r.get('near') is not None:
        return nearest(found, r['near'])
    if len(found) == 1:
        return found[0]
    raise ValueError('Extend works on one face at a time: give a point near the edge to extend')


@kind('tangent extend')
def _tangent_extend(r):
    """Straight (tangent) extensions: a ruled strip off each chosen side, running on along the surface's direction there, sewn on."""
    from OCP.BRepFill import BRepFill
    from mtstudio.kernel.geometry_surface_edit import SIDES, _bspline_surface, nearest_side
    from mtstudio.kernel.geometry_surface_recipes import spline_edge
    source = shape(r['surface'])
    found = faces(source)
    face = _picked_face(r, found)
    bspline = _bspline_surface(face)
    sides = [nearest_side(bspline, p) for p in [r['near'], *r.get('more', [])]] if r.get('near') is not None else list(SIDES)
    plane = (r['plane']['origin'], _unit(r['plane']['normal'], 'plane normal')) if r.get('plane') else None
    strips = []
    for side in dict.fromkeys(sides):
        rows = _side_samples(bspline, side)
        reach = _reach(rows, plane, r.get('length', 0.0))
        near = spline_edge([p for p, _ in rows])
        far = spline_edge([[p[k] + d * w[k] for k in range(3)] for (p, w), d in zip(rows, reach)])
        strips.append(BRepFill.Face_s(near, far))
    return sewn([source, *strips], 1e-5)


def _plane_of(raw):
    plane = raw.get('upTo')
    if not isinstance(plane, dict):
        return None
    return {'origin': [float(c) for c in plane.get('origin') or [0, 0, 0]], 'normal': [float(c) for c in plane['normal']]}


@kind('sheet face')
def _sheet_face(recipe):
    return faces(shape(recipe['surface']))[recipe['index']]


def _extend_neighbours(raw, extend):
    """Follow a picked boundary across actual sewn seams, preserving untouched faces."""
    from mtstudio.kernel.geometry_kernel import _point
    source = recipe_of(raw['surface'], 'Extend')
    found = faces(shape(source))
    if len(found) == 1:
        return extend({**raw, 'extendNeighbours': False})
    picks = [list(_point(point, 'near')) for point in raw.get('near') or []]
    if not picks:
        raise ValueError('Pick a boundary edge to extend with its neighbours')
    face = nearest(found, picks[0])
    first = next(i for i, item in enumerate(found) if item.IsSame(face))
    borders = [edges_of(item) for item in found]
    def owners(edge):
        return [i for i, border in enumerate(borders) if any(other.IsSame(edge) for other in border)]
    pending = [(first, nearest(borders[first], p)) for p in picks]
    selected = {}
    while pending:
        i, edge = pending.pop()
        if len(owners(edge)) != 1:
            raise ValueError('Pick a free boundary edge, outside the seam between faces')
        chosen = selected.setdefault(i, [])
        if any(other.IsSame(edge) for other in chosen):
            continue
        chosen.append(edge)
        for end in _ends(edge):
            corner = vertex(end)
            for seam in borders[i]:
                if distance(seam, corner) > 1e-7:
                    continue
                for j in owners(seam):
                    if j != i:
                        pending.extend((j, other) for other in borders[j]
                                       if len(owners(other)) == 1 and distance(other, corner) < 1e-7)
    pieces = []
    for i in range(len(found)):
        piece = {'kind': 'sheet face', 'surface': source, 'index': i}
        if i in selected:
            near = [{'type': 'Point', 'coordinates': _middle(edge)} for edge in selected[i]]
            result = extend({**raw, 'extendNeighbours': False, 'surface': make(piece, 'sheet face'), 'near': near})
            piece = result['surface']['surface_spec']
        pieces.append(piece)
    return {'surface': make({'kind': 'sew', 'surfaces': pieces}, 'extended sheet')}


def extend_wrap(impl):
    """extendSurface with mode natural (curvature continuous, as before) or tangent (straight on), and upTo: a plane each extension runs
    out to (length then unused). A natural extension up to a plane is grown past it and trimmed back by it."""
    def run(raw):
        if _flag(raw.get('extendNeighbours')):
            return _extend_neighbours(raw, run)
        mode = str(raw.get('mode') or 'natural').strip().lower()
        if mode not in EXTEND_MODES:
            raise ValueError(f"mode must be one of: {', '.join(EXTEND_MODES)}")
        plane = _plane_of(raw)
        if mode == 'natural' and plane is None:
            return impl(raw)
        base = impl(raw)['surface']['surface_spec'] if plane is None else impl({**raw, 'length': 0.001})['surface']['surface_spec']
        if mode == 'tangent':
            recipe = {**base, 'kind': 'tangent extend'}
            if plane is not None:
                recipe['plane'] = plane
                recipe.pop('length', None)
            return {'surface': make(recipe, 'extended surface')}
        # natural up to a plane: grow past the plane by the furthest straight reach (and a margin), then cut back by the plane
        from mtstudio.kernel.geometry_surface_edit import SIDES, _bspline_surface, _plane_square, _box, nearest_side
        found = faces(shape(base['surface']))
        face = _picked_face(base, found)
        bspline = _bspline_surface(face)
        sides = [nearest_side(bspline, p) for p in [base['near'], *base.get('more', [])]] if base.get('near') is not None else list(SIDES)
        normal = _unit(plane['normal'], 'plane normal')
        furthest = max(max(_reach(_side_samples(bspline, side, 9), (plane['origin'], normal), 0.0)) for side in sides)
        grown = {**base, 'length': 1.5 * furthest + 1e-3}
        u0, u1, v0, v1 = bspline.Bounds()
        keep = _xyz(bspline.Value((u0 + u1) / 2, (v0 + v1) / 2))
        centre, size = _box(grown)
        recipe = {'kind': 'trim', 'surface': grown, 'tool': _plane_square(plane, centre, size + 1e-3), 'keep': keep}
        return {'surface': make(recipe, 'extended surface')}
    return run


# ---------------------------------------------------------------- filler across free curves (SC092)
def filler_wrap(impl):
    """surfaceFiller with curves: a patch across free boundary curves (sketch curves, body edges through EdgeChainCurve) that close one
    loop; where a curve runs along an open edge of the given surface the patch is tangent (G1) or curvature continuous (G2) to it there
    (BRepFill_Filling, as BoundarySurface), elsewhere it only passes through the curve."""
    def run(raw):
        curves = [c for c in (raw.get('curves') or []) if c]
        if not curves:
            if not isinstance(raw.get('surface'), dict) or not isinstance(raw.get('near'), dict):
                raise ValueError('Surface filler needs a surface and a point near the hole to fill, or the boundary curves (curves)')
            return impl(raw)
        continuity = str(raw.get('continuity') or 'G1').strip().upper()
        if continuity not in ('C0', 'G1', 'G2'):
            raise ValueError('continuity must be C0, G1 or G2')
        recipes = [curve_recipe(c, f'curves[{i}]') for i, c in enumerate(curves)]
        if not chained([edge for recipe in recipes for edge in curve_edges(recipe)])[1]:
            raise ValueError('The boundary curves must close into one loop')
        from mtstudio.kernel.geometry_surface_create import op_boundary_surface
        adjacent = [raw['surface']] if isinstance(raw.get('surface'), dict) else []
        return op_boundary_surface({'curves': curves, 'method': 'filling', 'adjacent': adjacent, 'continuity': continuity if adjacent else 'C0',
                                    'through': raw.get('through') or []})
    return run


# ---------------------------------------------------------------- match onto a chain of target edges (SC093)
def match_wrap(impl):
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _point
        picks = [list(_point(p, 'targetAt')) for p in (raw.get('targetAt') or [])]
        if not picks:
            return impl(raw)
        continuity = str(raw.get('continuity') or 'G1').strip().upper()
        if continuity not in ('G1', 'G2','G3'):
            raise ValueError('Choose G1, G2 or G3 for the target chain.')
        recipe = {'kind': 'chain match', 'surface': recipe_of(raw['surface'], 'Match'), 'target': recipe_of(raw['target'], 'Match (target)'),
                  'near': list(_point(raw['near'], 'near')), 'continuity': continuity, 'targetAt': picks}
        return {'surface': make(recipe, 'matched surface')}
    return run


def _chain_targets(r):
    from mtstudio.kernel.geometry_surface_create import picked_edge
    target, theirs = shape(r['target']), []
    for point in r['targetAt']:
        edge, face = picked_edge(target, point)
        if not any(edge.IsSame(e) for e, _ in theirs):
            theirs.append((edge, face))
    return theirs


@joints('chain match', 'matched surface')
def _chain_joints(r):
    return [(edge, face, int(r.get('continuity', 'G1')[1])) for edge, face in _chain_targets(r)]


@kind('chain match')
def _chain_match(r):
    from mtstudio.kernel.geometry_surface_create import picked_edge
    from mtstudio.kernel.geometry_surface_edit import match_ways
    from mtstudio.kernel.geometry_surface_joints import best
    own, own_face = picked_edge(shape(r['surface']), r['near'])
    return best(match_ways(own_face, own, _chain_targets(r), int(r.get('continuity', 'G1')[1]), lambda: _filled_chain(r)), _chain_joints(r))


def _filled_chain(r):
    """As match, onto several target edges end to end (each nearest a point of targetAt, on whichever face of the target it bounds): the
    surface's edge is moved to run from one free end of the chain to the other, tangent or curvature continuous to every target face."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepFill import BRepFill_Filling
    from OCP.GeomAbs import GeomAbs_C0, GeomAbs_G1
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_surface_create import _edge_ends, as_support, picked_edge
    from mtstudio.kernel.geometry_surface_edit import _interior_points, _tangent_spline
    own, own_face = picked_edge(shape(r['surface']), r['near'])
    theirs = _chain_targets(r)
    order, closed = chained([e for e, _ in theirs])
    if closed:
        raise ValueError('The target edges close into a loop: pick an open chain')
    first, last = order[0], order[-1]
    b0 = _ends(first[0])[1 if first[1] else 0]
    b1 = _ends(last[0])[0 if last[1] else 1]
    a0, a1 = _edge_ends(own)
    if math.dist(a0, b1) + math.dist(a1, b0) < math.dist(a0, b0) + math.dist(a1, b1):
        b0, b1 = b1, b0
    shift = {tuple(a0): _sub(b0, a0), tuple(a1): _sub(b1, a1)}
    rule = GeomAbs_G1
    filling = BRepFill_Filling()
    for edge, face in theirs:
        filling.Add(*as_support(edge, face), rule, True)
    for edge in edges_of(own_face):
        if edge.IsSame(own):
            continue
        start, end = _edge_ends(edge)
        moves = [shift.get(tuple(p)) for p in (start, end)]
        if not any(moves):
            filling.Add(edge, GeomAbs_C0, True)
            continue
        curve = BRepAdaptor_Curve(edge)
        rows = []
        for i in range(17):
            t = i / 16
            p = curve.Value(curve.FirstParameter() + (curve.LastParameter() - curve.FirstParameter()) * t)
            move = [(moves[0][k] if moves[0] else 0.0) * (1 - t) ** 2 + (moves[1][k] if moves[1] else 0.0) * t ** 2 for k in range(3)]
            rows.append([p.X() + move[0], p.Y() + move[1], p.Z() + move[2]])
        ends = []
        for param in (curve.FirstParameter(), curve.LastParameter()):
            p, d = gp_Pnt(), gp_Vec()
            curve.D1(param, p, d)
            ends.append(d)
        filling.Add(_tangent_spline(rows, *ends), GeomAbs_C0, True)
    for point in _interior_points(own_face, own):
        filling.Add(gp_Pnt(*point))
    filling.Build()
    if not filling.IsDone():
        raise ValueError('The surface could not be matched to those edges: they may be too far apart or cross')
    return filling.Face()


# ---------------------------------------------------------------- ruled strips: corners between neighbouring edges (SC083)
RULED_CORNERS = ('none', 'mitre', 'round')


def corner_fills(recipes, distance_, corner):
    """Recipes that close the gaps where two ruled strips leave a shared corner of the edges in different directions (a convex corner):
    mitre (the two strips' far edges run on until they meet: a flat quadrilateral) or round (a flat sector of radius `distance_` about the
    corner). Concave corners, where the strips overlap, and corners the strips leave the same way are left as they are."""
    ends = []
    for index, recipe in enumerate(recipes):
        near, far = recipe['curveA']['points'], recipe['curveB']['points']
        for at, step in ((0, 1), (-1, -2)):
            ends.append((index, near[at], _unit(_sub(far[at], near[at]), 'strip'), _unit(_sub(near[step], near[at]), 'edge')))
    fills = []
    for i, (ia, va, wa, ea) in enumerate(ends):
        for ib, vb, wb, eb in ends[i + 1:]:
            if ia == ib or math.dist(va, vb) > TOL:
                continue
            if _dot(wa, wb) > math.cos(math.radians(0.5)) or _dot(wa, eb) > -1e-6 or _dot(wb, ea) > -1e-6:
                continue
            fa = [v + distance_ * w for v, w in zip(va, wa)]
            fb = [v + distance_ * w for v, w in zip(va, wb)]
            if corner == 'mitre':
                mitre = [v + distance_ * (a + b) / (1 + _dot(wa, wb)) for v, a, b in zip(va, wa, wb)]
                fills.append({'kind': 'polygon', 'points': [list(va), fa, mitre, fb]})
            else:
                axis = _unit(_cross(wa, wb), 'corner')
                fills.append({'kind': 'revolve', 'profile': {'points': [list(va), fa], 'mode': 'polyline', 'closed': False}, 'origin': list(va),
                              'axis': axis, 'angle': math.acos(max(-1.0, min(1.0, _dot(wa, wb))))})
    return fills
