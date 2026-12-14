"""The centre line of a tube, bar or duct found from the solid itself (Open CASCADE BRepOffsetAPI_MiddlePath between its two end faces).
It turns a tube that came in as plain geometry (a STEP file, a converted body) into what a tube bender needs: the corner points of
its straights, its bend radius, its outside diameter and wall, so a Bent tube can be rebuilt from it and its bend table exported."""
import math

from mtstudio.kernel.geometry_section_curves import _edges, _length, wire_samples


def _faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    found, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        found.append(occ_face(explorer.Current()))
        explorer.Next()
    return found


def _area(face):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return props.Mass()


def end_faces(shape):
    """The two faces a tube starts and ends at: its two smallest planar faces (a round tube has only those; a square tube's sides are long)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    planes = sorted((_area(face), index, face) for index, face in enumerate(_faces(shape)) if BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane)
    if len(planes) < 2:
        raise ValueError('Centre line needs a tube or bar with two flat end faces; this solid has ' + ('one' if planes else 'none'))
    return planes[0][2], planes[1][2]


def _section_size(shape):
    """(outside diameter, wall) from the tube's cylindrical faces; (None, None) for a tube that is not round."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Torus
    radii = set()
    for face in _faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Cylinder:
            radii.add(round(surface.Cylinder().Radius(), 9))
        elif surface.GetType() == GeomAbs_Torus:
            radii.add(round(surface.Torus().MinorRadius(), 9))
    if not radii:
        return None, None
    outside, inside = max(radii), min(radii)
    return 2 * outside, (outside - inside if inside < outside else outside)


def _ordered_edges(wire):
    from OCP.BRepTools import BRepTools_WireExplorer
    found, explorer = [], BRepTools_WireExplorer(wire)
    while explorer.More():
        found.append(explorer.Current())
        explorer.Next()
    return found


def _pieces(wire):
    """The wire's pieces in order: ('line', start, end) or ('arc', start, end, radius); start and end follow the wire's direction."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    from OCP.TopAbs import TopAbs_REVERSED
    pieces = []
    for edge in _ordered_edges(wire):
        curve = BRepAdaptor_Curve(edge)
        a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
        start, end = [a.X(), a.Y(), a.Z()], [b.X(), b.Y(), b.Z()]
        if edge.Orientation() == TopAbs_REVERSED:
            start, end = end, start
        kind = curve.GetType()
        if kind == GeomAbs_Line:
            pieces.append(('line', start, end))
        elif kind == GeomAbs_Circle:
            pieces.append(('arc', start, end, curve.Circle().Radius()))
        else:
            pieces.append(('curve', start, end))
    return pieces


def _sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def _closest(p1, d1, p2, d2):
    """The point midway between the nearest points of two lines (the corner two straights would meet at without the bend)."""
    w = _sub(p1, p2)
    a, b, c = (sum(x * y for x, y in zip(u, v)) for u, v in ((d1, d1), (d1, d2), (d2, d2)))
    d, e = sum(x * y for x, y in zip(d1, w)), sum(x * y for x, y in zip(d2, w))
    denominator = a * c - b * b
    if abs(denominator) < 1e-14:
        return None
    s, t = (b * e - c * d) / denominator, (a * e - b * d) / denominator
    return [(p1[i] + s * d1[i] + p2[i] + t * d2[i]) / 2 for i in range(3)]


def corner_points(pieces):
    """The points a Bent tube would be given: the ends of the first and last straights and the corners between straights. None when the
    tube has a piece that is neither straight nor a circular bend (a spline), which a bender cannot make."""
    if any(piece[0] == 'curve' for piece in pieces):
        return None
    lines = [piece for piece in pieces if piece[0] == 'line']
    if not lines:
        return None
    corners = [list(lines[0][1])]
    for first, second in zip(lines, lines[1:]):
        if math.dist(first[2], second[1]) < 1e-7:      # two straights meeting with no bend between them
            corners.append(list(first[2]))
            continue
        meet = _closest(first[1], _sub(first[2], first[1]), second[1], _sub(second[2], second[1]))
        if meet is None:
            return None
        corners.append(meet)
    corners.append(list(lines[-1][2]))
    return corners


def centre_line(shape):
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MiddlePath
    from OCP.TopAbs import TopAbs_WIRE
    from mtstudio.kernel.occ_compat import occ_wire
    start, end = end_faces(shape)
    maker = BRepOffsetAPI_MiddlePath(shape, start, end)
    maker.Build()
    if not maker.IsDone() or maker.Shape().IsNull() or not _edges(maker.Shape()):
        raise ValueError('Open CASCADE could not find a centre line: the solid must be one tube or bar of constant section between two flat ends')
    path = maker.Shape()
    if path.ShapeType() != TopAbs_WIRE:
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
        builder = BRepBuilderAPI_MakeWire()
        for edge in _edges(path):
            builder.Add(edge)
        path = builder.Wire()
    return occ_wire(path)


def op_tube_centre_line(raw):
    from mtstudio.kernel.geometry_kernel import shape_of
    shape = shape_of(raw['solid'])
    wire = centre_line(shape)
    length = _length(wire)
    pieces = _pieces(wire)
    samples = wire_samples(wire, length)
    corners = corner_points(pieces)
    arcs = [piece[3] for piece in pieces if piece[0] == 'arc']
    diameter, wall = _section_size(shape)
    curve = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'tube centre line', 'length': length, 'closed': False,
             'segment_count': len(pieces), 'points': [{'coordinates': list(samples[0])}, {'coordinates': list(samples[-1])}], 'samples': samples}
    if not corners:
        raise ValueError('The centre line has a curved piece that is not a circular bend, so it has no corner points for a Bent tube')
    return {'curve': curve, 'length': length, 'corners': [{'coordinates': point} for point in corners],
            'bendRadius': (sum(arcs) / len(arcs)) if arcs else 0.0, 'bends': len(arcs),
            'diameter': diameter or 0.0, 'wall': wall or 0.0}
