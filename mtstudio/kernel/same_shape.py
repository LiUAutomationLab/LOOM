"""Whether two bodies are the same part: one can be turned and moved onto the other.

A cut list that groups by its text alone counted a bar with mitres leaning towards each other and one with parallel mitres as two of one part
(audit TR-022, 2026-12-13): the stock, the length and both angles are the same. Here the bodies themselves are compared: their size and moments,
where their faces lie, and for bodies with straight edges every corner, so a left-hand and a right-hand part are told apart too.
"""
from __future__ import annotations

import math

SAME, MIRRORED, DIFFERENT = 'same', 'mirrored', 'different'
TOLERANCE = 2e-5      # 0.02 mm: cut lengths are told to 0.1 mm


def shape_facts(shape):
    """What is compared of a body: volume, area, its main moments, its faces (area and distance from the middle) and, with straight edges only, its corners."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_Line
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from mtstudio.kernel.occ_compat import occ_face
    solid = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, solid)
    middle = solid.CentreOfMass()
    middle = (middle.X(), middle.Y(), middle.Z())
    moments = sorted(solid.PrincipalProperties().Moments())
    area, faces, explorer = 0.0, [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(occ_face(explorer.Current()), props)
        centre = props.CentreOfMass()
        area += props.Mass()
        faces.append((props.Mass(), math.dist((centre.X(), centre.Y(), centre.Z()), middle)))
        explorer.Next()
    straight, explorer = True, TopExp_Explorer(shape, TopAbs_EDGE)
    while straight and explorer.More():
        edge = TopoDS.Edge(explorer.Current())
        straight = BRep_Tool.Degenerated_s(edge) or BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line
        explorer.Next()
    corners = None
    if straight:
        corners, explorer = [], TopExp_Explorer(shape, TopAbs_VERTEX)
        while explorer.More():
            p = BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))
            p = (p.X() - middle[0], p.Y() - middle[1], p.Z() - middle[2])
            if not any(math.dist(p, q) < TOLERANCE / 4 for q in corners):
                corners.append(p)
            explorer.Next()
    return {'volume': abs(solid.Mass()), 'area': area, 'moments': moments, 'faces': sorted(faces), 'corners': corners}


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _frame(p, q):
    """Three square directions from two points seen from the middle, or None when they lie in line with it."""
    length = math.sqrt(sum(c * c for c in p))
    if length < TOLERANCE:
        return None
    x = tuple(c / length for c in p)
    z = _cross(x, q)
    size = math.sqrt(sum(c * c for c in z))
    if size < 10 * TOLERANCE:
        return None
    z = tuple(c / size for c in z)
    return x, _cross(z, x), z


def _turned_onto(first, second):
    """True when a turn about the middle takes every corner of the first body onto a corner of the second."""
    ranked = sorted(first, key=lambda p: -sum(c * c for c in p))
    base = next(((p, q) for p in ranked[:1] for q in ranked[1:] if _frame(p, q)), None)
    if base is None:
        return False
    p, q = base
    frame = _frame(p, q)
    size = lambda v: math.sqrt(sum(c * c for c in v))
    local = [tuple(sum(a * b for a, b in zip(point, axis)) for axis in frame) for point in first]
    for p2 in second:
        if abs(size(p2) - size(p)) > TOLERANCE:
            continue
        for q2 in second:
            if abs(size(q2) - size(q)) > TOLERANCE or abs(math.dist(p2, q2) - math.dist(p, q)) > TOLERANCE:
                continue
            other = _frame(p2, q2)
            if other and all(any(math.dist([sum(c * axis[k] for c, axis in zip(point, other)) for k in range(3)], target) <= TOLERANCE for target in second)
                             for point in local):
                return True
    return False


def compare(a, b):
    """same, mirrored or different, from the facts of two bodies (shape_facts)."""
    def near(x, y, share=2e-4):
        return abs(x - y) <= share * max(abs(x), abs(y), 1e-18)
    if not (near(a['volume'], b['volume']) and near(a['area'], b['area']) and len(a['faces']) == len(b['faces'])
            and all(near(x, y) for x, y in zip(a['moments'], b['moments']))):
        return DIFFERENT
    left = list(b['faces'])
    for size, away in a['faces']:
        found = next((item for item in left if near(size, item[0], 1e-3) and abs(away - item[1]) <= TOLERANCE), None)
        if found is None:
            return DIFFERENT
        left.remove(found)
    if a['corners'] is None or b['corners'] is None:
        return SAME if (a['corners'] is None) == (b['corners'] is None) else DIFFERENT
    if len(a['corners']) != len(b['corners']):
        return DIFFERENT
    if _turned_onto(a['corners'], b['corners']):
        return SAME
    return MIRRORED if _turned_onto([(-x, y, z) for x, y, z in a['corners']], b['corners']) else DIFFERENT


def mesh_facts(mesh):
    """The facts of a shown solid, or None when its body cannot be had (a bare record)."""
    from mtstudio.kernel.geometry_kernel import shape_of
    try:
        return shape_facts(shape_of(mesh))
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def group_same(items):
    """Split [(value, mesh)] that read the same into groups of the same part: [(how, [values])], how being '' for the first group, then 'mirrored' or
    'other shape' against the first. A mesh without a body joins the first group."""
    if len(items) < 2:
        return [('', [value for value, _ in items])]
    groups = []      # [facts, how, values]
    for value, mesh in items:
        facts = mesh_facts(mesh)
        if facts is None:
            match = groups[0] if groups else None
        else:
            match = next((group for group in groups if group[0] is None or compare(group[0], facts) == SAME), None)
        if match is None:
            how = '' if not groups or facts is None else ('mirrored' if compare(groups[0][0], facts) == MIRRORED else 'other shape')
            groups.append([facts, how, [value]])
        else:
            match[0] = match[0] or facts
            match[2].append(value)
    return [(how, values) for _, how, values in groups]
