"""Exact section curves with Open CASCADE's BRepAlgoAPI_Section: the edges where a plane cuts a solid's skin, and the line where two
solids' skins meet (a weld line, a seam, the edge of a contact). The edges are exact; the curve keeps sampled points for display and
its true length for cut lengths, weld lengths and perimeters."""
import math

TOLERANCE = 1e-7
SAMPLE_STEP = 0.002           # a point every 2 mm along a section line, at least 8 per loop
MAX_SAMPLES = 2000


def _edges(shape):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    found, explorer = [], TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        found.append(occ_edge(explorer.Current()))
        explorer.Next()
    return found


def _length(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(shape, props)
    return props.Mass()


def loops_of(section):
    """The section's edges joined end to end into wires: [(wire, length, closed)], longest first."""
    from OCP.ShapeAnalysis import ShapeAnalysis_FreeBounds
    from OCP.BRep import BRep_Tool
    from mtstudio.kernel.occ_compat import occ_wire
    try:
        from OCP.collections import HSequence_TopoDS_Shape as Sequence      # 8.0
    except ImportError:
        from OCP.TopTools import TopTools_HSequenceOfShape as Sequence
    edges = Sequence()
    for edge in _edges(section):
        edges.Append(edge)
    if edges.Length() == 0:
        return []
    wires = Sequence()
    ShapeAnalysis_FreeBounds.ConnectEdgesToWires_s(edges, 1e-6, False, wires)
    loops = []
    for index in range(1, wires.Length() + 1):
        wire = occ_wire(wires.Value(index))
        loops.append((wire, _length(wire), BRep_Tool.IsClosed_s(wire)))
    return sorted(loops, key=lambda row: -row[1])


def wire_samples(wire, length):
    """Points along a wire in order, about SAMPLE_STEP apart (at least 8, at most MAX_SAMPLES)."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_UniformAbscissa
    curve = BRepAdaptor_CompCurve(wire)
    count = max(8, min(MAX_SAMPLES, int(math.ceil(length / SAMPLE_STEP)) + 1))
    sampler = GCPnts_UniformAbscissa(curve, count, -1.0)
    if sampler.IsDone() and sampler.NbPoints() >= 2:
        points = [curve.Value(sampler.Parameter(i)) for i in range(1, sampler.NbPoints() + 1)]
    else:   # a wire the abscissa sampler cannot walk: evenly in parameter
        first, last = curve.FirstParameter(), curve.LastParameter()
        points = [curve.Value(first + (last - first) * i / (count - 1)) for i in range(count)]
    return [[p.X(), p.Y(), p.Z()] for p in points]


def exact_recipe(wire, most=64):
    """The recipe of a wire's own edges, so a surface or a sweep made from the curve lies exactly on the skin it was cut from; None for a line of very many pieces
    (a faceted body), where its samples serve."""
    from mtstudio.kernel.geometry_surface_options_more import chain_recipe
    edges = _edges(wire)
    try:
        return chain_recipe(edges) if 0 < len(edges) <= most else None
    except (ValueError, RuntimeError):
        return None


def curve_result(section, what):
    """The kernel outputs of a section: curve (the longest loop), length (all loops together) and loops (how many)."""
    loops = loops_of(section)
    if not loops:
        raise ValueError(what)
    wire, length, closed = loops[0]
    samples = wire_samples(wire, length)
    if closed and math.dist(samples[0], samples[-1]) > 1e-9:
        samples.append(list(samples[0]))
    curve = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'section curve', 'length': length, 'closed': closed,
             'segment_count': len(_edges(wire)), 'points': [{'coordinates': list(samples[0])}, {'coordinates': list(samples[-1])}],
             'samples': samples}
    exact = exact_recipe(wire)
    if exact:
        curve['curve_spec'] = exact
    return {'curve': curve, 'length': sum(row[1] for row in loops), 'loops': len(loops)}


def _section(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    maker = BRepAlgoAPI_Section(a, b, False)
    maker.ComputePCurveOn1(False)
    maker.Approximation(True)        # exact intersection curves of two freeform faces come back as B-splines, not polylines
    maker.Build()
    if not maker.IsDone():
        raise ValueError('Open CASCADE could not compute the section')
    return maker.Shape()


def op_section_curve(raw):
    """The exact line a plane cuts on a solid's skin."""
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from mtstudio.kernel.geometry_kernel import _unit, shape_of
    solid = shape_of(raw['solid'])
    origin = [float(c) for c in raw['plane']['origin']]
    normal = _unit(raw['plane']['normal'], 'Section curve')
    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*origin), gp_Dir(*normal))).Face()
    return curve_result(_section(solid, plane), 'The plane does not cut the solid')


def op_intersection_curve(raw):
    """The exact line where the skins of two solids meet or cross: the seam a weld runs along, or where one part pierces another."""
    from mtstudio.kernel.geometry_kernel import shape_of
    return curve_result(_section(shape_of(raw['solidA']), shape_of(raw['solidB'])),
                        'The two solids do not touch or cross: there is no line where they meet')
