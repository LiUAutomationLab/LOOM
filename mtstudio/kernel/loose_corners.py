"""Rounded or bevelled edges that do not meet at a corner of the outline.

Open CASCADE takes two edges that meet at less than 0.1 rad (5.7 degrees) for one smooth edge, and then does not trim the two blends against
each other: each stops where its own edge ends, up to a millimetre or more from the other, and the solid still passes as valid because the
corner's tolerance is widened to cover the gap. Its volume is then a few tenths of a percent out, a STEP copy comes back with another volume,
and the self-intersection check may name the faces there. An outline of many short straight pieces (a drawn curve) does this; true arcs do not.
fillet_that_meets.py makes such a blend again so that it meets; the warning is for what it cannot make (curved sides, an edge that turns inward,
two sizes on one edge).
"""
import math

GAP = 1e-5         # metres: ends further than this from their corner are said (0.01 mm)
NAMED = 4          # corners named in the warning
SAID = 'edges do not meet at'      # in every such warning (studio_library_workspace says it once, by the fillet itself)


def loose_corners(shape, size):
    """[[x, y, z, gap]] in metres, the widest first: the corners of a filleted `shape` where an edge ends more than GAP from its vertex.
    Ends within twice the fillet's `size` of each other belong to one corner."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS_Iterator
    from mtstudio.kernel.occ_compat import occ_edge, occ_vertex
    widened = TopExp_Explorer(shape, TopAbs_VERTEX)
    while widened.More() and BRep_Tool.Tolerance_s(occ_vertex(widened.Current())) <= GAP:
        widened.Next()
    if not widened.More():       # no corner is wider than GAP, so no end can be further off: most solids stop here
        return []
    found, edges = [], TopExp_Explorer(shape, TopAbs_EDGE)
    while edges.More():
        edge = occ_edge(edges.Current())
        edges.Next()
        if BRep_Tool.Degenerated_s(edge):
            continue
        curve, inside, ends = BRepAdaptor_Curve(edge), TopoDS_Iterator(edge), []
        while inside.More():
            if inside.Value().ShapeType() == TopAbs_VERTEX:
                ends.append(BRep_Tool.Pnt_s(occ_vertex(inside.Value())))
            inside.Next()
        for parameter in (curve.FirstParameter(), curve.LastParameter()) if ends else ():
            if math.isfinite(parameter):
                gap, near = min(((curve.Value(parameter).Distance(p), p) for p in ends), key=lambda row: row[0])
                if gap > GAP:
                    found.append([near.X(), near.Y(), near.Z(), gap])
    corners = []
    for row in sorted(found, key=lambda row: (-round(row[3], 7), row[:3])):
        if all(math.dist(row[:3], kept[:3]) > 2 * size for kept in corners):
            corners.append(row)
    return corners


def message(kind, corners):
    """What a person reads first, then where (the page puts that part under Details: ui/src/kernelErrors.js)."""
    named = ', '.join('(' + ', '.join(f'{c * 1000:.4g}' for c in row[:3]) + ')' for row in corners[:NAMED])
    more = f' and {len(corners) - NAMED} more' if len(corners) > NAMED else ''
    return (f"{kind.capitalize()}: the {'rounded' if kind == 'fillet' else 'bevelled'} {SAID} {len(corners)} corner{'' if len(corners) == 1 else 's'} "
            f'(up to {corners[0][3] * 1000:.2g} mm apart). Make the outline smooth there: tangent pieces, arcs or one closed spline. Near {named} mm{more}')
