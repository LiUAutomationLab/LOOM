"""Rebuild a solid from a STEP file as an editable MT part made of extruded and lofted sketches.

    python tools/step_to_mt.py PART.step OUT.mt [--name ClassName] [--depth 3] [--sliced]

Parts whose faces are all planes, cylinders and cones (2.5D parts): for a few candidate directions (the normals of the planar
faces, the axes of cylinders and cones, the directions of extruded surfaces) the slabs between the part's flat steps are built
from its own cap faces, or the solid is cut by a plane at several stations and each cut extruded over the solid's whole extent.
The best gives the base body; what it has too much becomes cut features and what it lacks added features, found the same way,
recursively. Pieces that share a direction and an extent go in one sketch.

Parts with B-spline or swept skins (and, with --sliced, any part): the part is cut into slabs at its vertex stations along a
direction; a slab whose section does not change is extruded, one whose section changes is a ruled loft (LoftSketches) per region
through sections spaced where the section area bends, with a loft per hole cut away. Sections come from thin-slab Booleans
(BRepAlgoAPI_Section misses crossings on some faces). The pieces are joined in an order where each shares a face with what is
built, with bodies = "keep all" so that pieces Open CASCADE cannot fuse stay touching bodies of one part.

Each feature is a Sketch on a PlaneThroughPointNormal (every point fixed: lines, arcs, circles and splines through sampled points
for free curves). The report gives the volume difference between the rebuilt body and the STEP solid.
"""
import argparse
import time
import json
import math
import sys
from pathlib import Path

from OCP.STEPControl import STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID, TopAbs_WIRE, TopAbs_VERTEX, TopAbs_REVERSED
from OCP.BRepAdaptor import BRepAdaptor_Surface, BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_SurfaceOfExtrusion, GeomAbs_Line, GeomAbs_Circle
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.gp import gp_Pnt, gp_Dir, gp_Vec, gp_Pln, gp_Ax3, gp_Trsf
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools_WireExplorer
from OCP.BRep import BRep_Tool
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.TopoDS import TopoDS_Compound
from OCP.BRep import BRep_Builder

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtstudio.kernel.sketch import length_text  # noqa: E402  (the sketch writers' one length format)
from mtstudio.kernel.occ_compat import bbox_limits, occ_face  # noqa: E402
from mtstudio.kernel.sketch import plane_basis  # noqa: E402

from mtstudio.kernel.occ_compat import occ_wire as _wire, occ_edge as _edge, occ_solid, occ_vertex as _vertex, occ_wire  # noqa: E402


def _edge_vertices(edge):
    explorer, out = TopExp_Explorer(edge, TopAbs_VERTEX), []
    while explorer.More():
        out.append(explorer.Current())
        explorer.Next()
    return out

FRACTIONS = (0.5, 0.25, 0.75, 0.1, 0.9, 0.03, 0.97)
SPLINE_SAMPLES = 25


# ------------------------------------------------------------------ geometry helpers
def read_solid(path):
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone:
        raise SystemExit(f'cannot read {path}')
    reader.TransferRoots()
    return reader.OneShape()


def volume(shape):
    if shape is None or shape.IsNull():
        return 0.0
    properties = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(shape, properties)
    return abs(properties.Mass())


def faces(shape):
    explorer, out = TopExp_Explorer(shape, TopAbs_FACE), []
    while explorer.More():
        out.append(occ_face(explorer.Current()))
        explorer.Next()
    return out


def solids(shape):
    explorer, out = TopExp_Explorer(shape, TopAbs_SOLID), []
    while explorer.More():
        out.append(occ_solid(explorer.Current()))
        explorer.Next()
    return out


def compound(shapes):
    builder, result = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(result)
    for shape in shapes:
        builder.Add(result, shape)
    return result


FUZZY = 1e-4   # mm: some STEP skins (extruded B-splines) leave plain Booleans empty; this small fuzzy value makes them work


def _boolean(kind, a, b):
    from mtstudio.kernel.occ_compat import list_of_shape
    op = kind()
    first, second = list_of_shape(), list_of_shape()
    first.Append(a)
    second.Append(b)
    op.SetArguments(first)
    op.SetTools(second)
    op.SetFuzzyValue(FUZZY)
    op.Build()
    return op.Shape()


def common(a, b):
    return _boolean(BRepAlgoAPI_Common, a, b)


def cut(a, b):
    return _boolean(BRepAlgoAPI_Cut, a, b)


def fuse(a, b):
    return _boolean(BRepAlgoAPI_Fuse, a, b)


def unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def candidate_directions(shape):
    """Directions weighted by the area of the faces that suggest them, most likely first, one per +/- pair."""
    weights = []
    for face in faces(shape):
        surface = BRepAdaptor_Surface(face)
        kind = surface.GetType()
        properties = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, properties)
        area = properties.Mass()
        if kind == GeomAbs_Plane:
            d = surface.Plane().Axis().Direction()
        elif kind in (GeomAbs_Cylinder, GeomAbs_Cone):
            d = (surface.Cylinder() if kind == GeomAbs_Cylinder else surface.Cone()).Axis().Direction()
        elif kind == GeomAbs_SurfaceOfExtrusion:
            d = surface.Direction()
        else:
            continue
        v = unit((d.X(), d.Y(), d.Z()))
        for i, (w, known) in enumerate(weights):
            if abs(abs(dot(v, known)) - 1) < 1e-6:
                weights[i] = (w + area, known)
                break
        else:
            weights.append((area, v))
    # prefer the directions along which the side faces run: score = area of faces parallel to it
    scored = []
    for _, d in weights:
        side = 0.0
        for face in faces(shape):
            surface = BRepAdaptor_Surface(face)
            kind = surface.GetType()
            properties = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, properties)
            if kind == GeomAbs_Plane:
                n = surface.Plane().Axis().Direction()
                ok = abs(dot(d, (n.X(), n.Y(), n.Z()))) < 1e-6
            elif kind in (GeomAbs_Cylinder,):
                a = surface.Cylinder().Axis().Direction()
                ok = abs(abs(dot(d, (a.X(), a.Y(), a.Z()))) - 1) < 1e-6
            elif kind == GeomAbs_SurfaceOfExtrusion:
                a = surface.Direction()
                ok = abs(abs(dot(d, (a.X(), a.Y(), a.Z()))) - 1) < 1e-6
            else:
                ok = False
            if ok:
                side += properties.Mass()
        scored.append((side, d))
    scored.sort(key=lambda item: -item[0])
    # the directions of the largest flat faces (a web's normal) and the three axes are always tried as well
    by_area = [d for _, d in sorted(weights, key=lambda item: -item[0])[:3]]
    out = []
    for d in [d for _, d in scored[:4]] + by_area + [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]:
        if all(abs(abs(dot(d, known)) - 1) > 1e-6 for known in out):
            out.append(d)
    return out


def extent(shape, d):
    """(lo, hi) of the shape along unit direction d, from a box of the shape turned so that d is Z."""
    transform = gp_Trsf()
    transform.SetTransformation(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*d)))
    turned = BRepBuilderAPI_Transform(shape, transform, True).Shape()
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(turned, box, False, False)
    limits = bbox_limits(box)
    return limits[2], limits[5]


def _loops_to_region(wires, plane):
    """Planar faces from closed loops on one plane: a loop inside an odd number of others is a hole of the smallest loop round it."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN
    plain = []
    for wire in wires:
        maker = BRepBuilderAPI_MakeFace(plane, wire, True)
        if not maker.IsDone():
            continue
        face = maker.Face()
        plain.append((abs(area(face)), wire, face))
    plain.sort(key=lambda item: -item[0])
    def inside(point, face):
        classifier = BRepClass_FaceClassifier(face, point, 1e-6)
        return classifier.State() == TopAbs_IN
    def a_point(wire):
        explorer = TopExp_Explorer(wire, TopAbs_VERTEX)
        return BRep_Tool.Pnt_s(_vertex(explorer.Current()))
    parents, depth = {}, {}
    for i, (_, wire, _) in enumerate(plain):
        holders = [j for j in range(i) if inside(a_point(wire), plain[j][2])]
        depth[i] = len(holders)
        parents[i] = holders[-1] if holders else None
    out = []
    for i, (_, wire, _) in enumerate(plain):
        if depth[i] % 2:
            continue
        maker = BRepBuilderAPI_MakeFace(plane, wire, True)
        for j, (_, hole, _) in enumerate(plain):
            if parents[j] == i and depth[j] % 2:
                maker.Add(occ_wire(hole.Reversed()))
        out.append(maker.Face())
    return out


def section(shape, d, station):
    """The planar region where the plane through d * station, normal d, cuts the solid (None if it misses): the plane's section
    edges joined into loops, and the loops nested into faces with holes."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    from OCP.ShapeAnalysis import ShapeAnalysis_FreeBounds
    try:
        from OCP.collections import HSequence_TopoDS_Shape as TopTools_HSequenceOfShape
    except ImportError:
        from OCP.TopTools import TopTools_HSequenceOfShape
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.ShapeFix import ShapeFix_Wire
    plane = gp_Pln(gp_Pnt(d[0] * station, d[1] * station, d[2] * station), gp_Dir(*d))
    cutter = BRepAlgoAPI_Section(shape, plane, False)
    cutter.ComputePCurveOn1(True)
    cutter.Approximation(False)
    cutter.Build()
    edges = TopTools_HSequenceOfShape()
    explorer = TopExp_Explorer(cutter.Shape(), TopAbs_EDGE)
    while explorer.More():
        edges.Append(explorer.Current())
        explorer.Next()
    if edges.Length() == 0:
        return None
    wires = ShapeAnalysis_FreeBounds.ConnectEdgesToWires_s(edges, 1e-3, False)
    closed = []
    for i in range(1, wires.Length() + 1):
        wire = occ_wire(wires.Value(i))
        if BRep_Tool.IsClosed_s(wire):
            closed.append(wire)
    found = _loops_to_region(closed, plane)
    return compound(found) if found else None


def prism(region, d, station, lo, hi):
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(d[0] * (lo - station), d[1] * (lo - station), d[2] * (lo - station)))
    base = BRepBuilderAPI_Transform(region, move, True).Shape()
    return BRepPrimAPI_MakePrism(base, gp_Vec(d[0] * (hi - lo), d[1] * (hi - lo), d[2] * (hi - lo))).Shape(), base


def xor_volume(a, b):
    """Volume of the symmetric difference: what one has and the other lacks, both ways."""
    try:
        both = volume(cut(a, b)) + volume(cut(b, a))
    except Exception:
        return float('inf')
    return max(both, abs(volume(a) - volume(b)))      # a Boolean that quietly fails returns nothing: never report less than this


def levels(shape, d, lo, hi):
    """Stations along d where a flat face facing d sits: between two of them a 2.5D part has one cross-section."""
    found = [lo, hi]
    for face in faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            continue
        axis = surface.Plane().Axis()
        n = axis.Direction()
        if abs(abs(dot(d, (n.X(), n.Y(), n.Z()))) - 1) < 1e-6:
            p = axis.Location()
            found.append(dot(d, (p.X(), p.Y(), p.Z())))
    found = sorted(v for v in found if lo - 1e-6 <= v <= hi + 1e-6)
    out = []
    for v in found:
        if not out or v - out[-1] > 1e-4:
            out.append(v)
    return out


def area(shape):
    properties = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, properties)
    return properties.Mass()


def layered(shape, d, lo, hi):
    """[(d, a, b, region at a)] for the slabs between the levels, neighbours with the same section merged, and their union."""
    stations = levels(shape, d, lo, hi)
    if len(stations) > 60:
        return None
    slabs = []
    for a, b in zip(stations, stations[1:]):
        region = section(shape, d, (a + b) / 2)
        if region is None:
            continue
        if slabs and abs(slabs[-1][2] - b + (b - a)) < 1e-6 and abs(area(slabs[-1][3]) - area(region)) < 1e-6 * max(area(region), 1)                 and xor_volume(*(prism(r, d, st, 0, 1)[0] for r, st in ((slabs[-1][3], slabs[-1][4]), (region, (a + b) / 2)))) < 1e-6:
            slabs[-1] = (slabs[-1][0], slabs[-1][1], b, slabs[-1][3], slabs[-1][4])
            continue
        slabs.append((d, a, b, region, (a + b) / 2))
    if not slabs:
        return None
    out, body = [], None
    for d_, a, b, region, station in slabs:
        piece, base = prism(region, d_, station, a, b)
        out.append((d_, a, b, base))
        body = piece if body is None else fuse(body, piece)
    return out, body


def _unify(shape):
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    unify = ShapeUpgrade_UnifySameDomain(shape, True, True, False)
    unify.Build()
    return unify.Shape()


def layered_caps(shape, d, lo, hi):
    """A 2.5D part as slabs whose outlines come from the solid's own flat faces facing along d: going up the levels, faces facing
    -d (material starts there) are added to the outline and faces facing +d (material stops there) are taken away. Exact, and free of
    the slicing Booleans that some B-spline skins break. None when the faces do not describe the part (it is not 2.5D along d)."""
    stations = levels(shape, d, lo, hi)
    if len(stations) > 60:
        return None
    starts, stops = {}, {}
    for face in faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            continue
        axis = surface.Plane().Axis()
        n = axis.Direction()
        c = dot(d, (n.X(), n.Y(), n.Z()))
        if abs(abs(c) - 1) > 1e-6:
            continue
        if face.Orientation() == TopAbs_REVERSED:
            c = -c
        p = axis.Location()
        level = min(stations, key=lambda v: abs(v - dot(d, (p.X(), p.Y(), p.Z()))))
        (starts if c < 0 else stops).setdefault(level, []).append(face)
    region, slabs, body = None, [], None
    for a, b in zip(stations, stations[1:]):
        for face in starts.get(a, []):
            region = face if region is None else fuse(region, face)
        for face in stops.get(a, []):
            if region is not None:
                region = cut(region, face)
        if region is None or not faces(region):
            continue
        region = _unify(region)
        if area(region) < 1e-6:
            continue
        piece = BRepPrimAPI_MakePrism(region, gp_Vec(d[0] * (b - a), d[1] * (b - a), d[2] * (b - a))).Shape()
        slabs.append((d, a, b, region))
        body = piece if body is None else fuse(body, piece)
    if not slabs:
        return None
    return slabs, body


def best_extrusion(shape, directions=10, fractions=FRACTIONS):
    """The extrusion(s) closest to the shape: (error, [(d, lo, hi, region at lo)], body). Tries, per direction, the stack of
    slabs between flat steps (exact for a 2.5D part) and single sections at several stations taken through the whole extent."""
    best = None
    original = shape
    for d in candidate_directions(original)[:directions]:
        shape = fresh(original)
        lo, hi = extent(shape, d)
        if hi - lo < 1e-6:
            continue
        options = []
        for method in (layered_caps, layered):
            try:
                stack = method(shape, d, lo, hi)
                if stack:
                    options.append(stack)
            except Exception:
                pass
        for fraction in fractions:
            station = lo + fraction * (hi - lo)
            region = section(shape, d, station)
            if region is None:
                continue
            try:
                body, base = prism(region, d, station, lo, hi)
                options.append(([(d, lo, hi, base)], body))
            except Exception:
                continue
        for slabs, body in options:
            error = xor_volume(shape, body)
            # one feature more must earn its place: prefer fewer slabs unless they are clearly closer
            score = error + 1e-4 * volume(shape) * (len(slabs) - 1)
            if best is None or score < best[0]:
                best = (score, error, slabs, body)
        if best and best[1] < 1e-6 * max(volume(shape), 1):
            break
    return None if best is None else best[1:]


LOFT_SECTIONS = 20


def _outer_wire(region):
    from OCP.BRepTools import BRepTools
    found = faces(region)
    if len(found) != 1:
        return None, None
    return BRepTools.OuterWire_s(found[0]), found[0]


def _dense_points(wire, count=400):
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_UniformAbscissa
    curve = BRepAdaptor_CompCurve(wire)
    sampler = GCPnts_UniformAbscissa(curve, count, curve.FirstParameter(), curve.LastParameter())
    out = []
    for i in range(1, sampler.NbPoints() + 1):
        p = curve.Value(sampler.Parameter(i))
        out.append([p.X(), p.Y(), p.Z()])
    return out


def loft_option(shape, d, lo, hi, n=LOFT_SECTIONS):
    """A ruled loft through n sections along d, built the way LoftSketches builds it: ([(st, wire, face)], body) or None."""
    from mtstudio.kernel import geometry_kernel as kernel
    span = hi - lo
    stations = [lo + span * (0.001 + 0.998 * i / (n - 1)) for i in range(n)]
    sections, loops = [], []
    reference = min(([1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]), key=lambda axis: abs(dot(axis, d)))
    for station in stations:
        region = section(shape, d, station)
        if region is None:
            return None
        wire, face = _outer_wire(region)
        if wire is None:
            return None
        sections.append((station, wire, face))
        loops.append(kernel._resampled_loop(_dense_points(wire), list(d), reference))
    try:
        body = kernel._make_loft_outlines({'loops': loops})
    except Exception:
        return None
    return sections, body


def vertex_levels(shape, d, lo, hi, gap=0.01):
    """Stations along d at every vertex of the solid: between two of them no edge starts or ends, so each section has the same
    loops and changes smoothly. Stations closer than `gap` mm are merged."""
    found = [lo, hi]
    explorer = TopExp_Explorer(shape, TopAbs_VERTEX)
    while explorer.More():
        p = BRep_Tool.Pnt_s(_vertex(explorer.Current()))
        found.append(dot(d, (p.X(), p.Y(), p.Z())))
        explorer.Next()
    out = []
    for v in sorted(v for v in found if lo - 1e-6 <= v <= hi + 1e-6):
        if not out or v - out[-1] > gap:
            out.append(v)
    out[-1] = hi
    return out


def _centroid(face):
    properties = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, properties)
    c = properties.CentreOfMass()
    return (c.X(), c.Y(), c.Z())


def _holes(face):
    from OCP.BRepTools import BRepTools
    outer = BRepTools.OuterWire_s(face)
    out = []
    explorer = TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        wire = _wire(explorer.Current())
        if not wire.IsSame(outer):
            out.append(wire)
        explorer.Next()
    return outer, out


def _same_section(one, two, d):
    """Two parallel sections that are the same outline moved along d: same area, same centroid across d, same loop lengths
    (cheap, and free of the Booleans that hang on some B-spline prisms)."""
    if one is None or two is None:
        return False
    size = max(area(one), 1e-9)
    if abs(area(one) - area(two)) > 1e-5 * size:
        return False
    c1, c2 = _centroid(one), _centroid(two)
    across = [x - y for x, y in zip(c1, c2)]
    along = dot(across, d)
    if math.sqrt(max(sum(v * v for v in across) - along * along, 0)) > 1e-4:
        return False
    def lengths(region):
        out = []
        explorer = TopExp_Explorer(region, TopAbs_WIRE)
        while explorer.More():
            properties = GProp_GProps()
            BRepGProp.LinearProperties_s(explorer.Current(), properties)
            out.append(properties.Mass())
            explorer.Next()
        return sorted(out)
    l1, l2 = lengths(one), lengths(two)
    return len(l1) == len(l2) and all(abs(x - y) < 1e-4 * max(x, 1) for x, y in zip(l1, l2))


LOFT_SPACING = 0.7      # mm between the points a loft section is resampled to (LoftSketches points)


def loft_points(wires):
    longest = 0.0
    for wire in wires:
        properties = GProp_GProps()
        BRepGProp.LinearProperties_s(wire, properties)
        longest = max(longest, properties.Mass())
    return int(min(384, max(64, math.ceil(longest / LOFT_SPACING))))


SLAB_OVERLAP = 0.0       # mm an inner slab end may reach into its neighbour (0: slabs meet on their faces; the unions keep the bodies)
SLICE_TOLERANCE = 5e-5   # share of the part's volume a loft span may miss (from the section areas) before it is split


def adaptive_cuts(shape, d, near, far, tolerance, most=60):
    """Stations from near to far, split where the section area is furthest from changing linearly (the ruled loft's assumption),
    until every span is within tolerance (mm3) or there are `most` stations."""
    def size(at):
        region = slice_section(shape, d, at)
        return area(region) if region is not None else 0.0
    known = {near: size(near), far: size(far)}
    spans = [(near, far)]
    while len(known) < most:
        worst, pick = 0.0, None
        for a, b in spans:
            mid = (a + b) / 2
            if mid not in known:
                known[mid] = size(mid)
            miss = abs(known[mid] - (known[a] + known[b]) / 2) * (b - a)
            if miss > worst:
                worst, pick = miss, (a, b)
        if pick is None or worst < tolerance:
            break
        a, b = pick
        spans.remove(pick)
        spans += [(a, (a + b) / 2), ((a + b) / 2, b)]
    return sorted({x for span in spans for x in span})


SLICED_SECTIONS = 48      # loft sections spread over the whole part (at least 3 in every slab that changes)
SLICE_EDGE = 0.002        # sections are taken this far (as a share of the slab) inside the slab, where the loops are clean


WHY = []        # why sliced() gave up on a direction, last reason last (for diagnosing a part)


SLICE_THICKNESS = 0.01   # mm: the thin slab a robust section is cut from


def slice_section(shape, d, station):
    """The section at a station, read off the face of a thin slab cut from the solid by a Boolean (BRepAlgoAPI_Section misses
    the crossings with some faces, which leaves loops open or joins them wrongly). None if the plane misses the solid."""
    t = SLICE_THICKNESS
    at = station - t / 2
    plane = gp_Pln(gp_Pnt(d[0] * at, d[1] * at, d[2] * at), gp_Dir(*d))
    sheet = BRepBuilderAPI_MakeFace(plane, -1e4, 1e4, -1e4, 1e4).Face()
    slab = BRepPrimAPI_MakePrism(sheet, gp_Vec(d[0] * t, d[1] * t, d[2] * t)).Shape()
    piece = common(shape, slab)
    found = []
    for face in faces(piece):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            continue
        axis = surface.Plane().Axis()
        n, p = axis.Direction(), axis.Location()
        if abs(abs(dot(d, (n.X(), n.Y(), n.Z()))) - 1) < 1e-6 and abs(dot(d, (p.X(), p.Y(), p.Z())) - at) < 1e-5:
            found.append(face)
    if not found:
        return None
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(d[0] * t / 2, d[1] * t / 2, d[2] * t / 2))
    return _unify(BRepBuilderAPI_Transform(compound(found), move, True).Shape())


def fresh(shape):
    """A deep copy: OCC's section and Boolean operations can raise tolerances on their inputs, which spoils the next direction tried."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    return BRepBuilderAPI_Copy(shape, True, False).Shape()


def _regions_at(shape, d, at):
    """The section's regions at a station; a slice that comes back empty or odd is retried a hair either side (the thin-slab
    Boolean now and then fails on a B-spline skin). Returns (station used, faces)."""
    tries = []
    for nudge in (0.0, 0.3, -0.3, 0.7, -0.7):
        station = at + nudge * SLICE_THICKNESS
        found = faces(slice_section(shape, d, station) or compound([]))
        tries.append((station, found))
        if found and len(tries) >= 2 and _signature(found) == _signature(tries[-2][1]):
            return station, found
        if found and nudge == 0.0:
            check = faces(slice_section(shape, d, at + 0.3 * SLICE_THICKNESS) or compound([]))
            if _signature(check) == _signature(found):
                return at, found
            tries.append((at + 0.3 * SLICE_THICKNESS, check))
    counts = {}
    for station, found in tries:
        counts.setdefault(_signature(found), []).append((station, found))
    best = max(counts.items(), key=lambda item: (len(item[1]), len(item[0])))[1]
    return best[0]


def _signature(regions):
    """What must stay the same along a loft: how many regions, and how many holes each has."""
    return tuple(sorted(len(_holes(face)[1]) for face in regions))


def sliced(shape, d):
    """The part cut into slabs at its vertex stations along d: a slab whose section does not change is an extruded sketch (holes
    and all), one whose section changes is a ruled loft per region (and a loft per hole, cut away). A slab whose sections change
    their number of regions part-way (a skin turning tangent to the plane) is split where they change. Returns (features, body,
    estimate, net volume) with the estimate from volumes alone (Booleans against lofts are unreliable), or None when the
    sections do not match up."""
    from mtstudio.kernel import geometry_kernel as kernel
    shape = fresh(shape)
    lo, hi = extent(shape, d)
    stations = vertex_levels(shape, d, lo, hi)
    if len(stations) > 80:
        WHY.append(1); return None
    reference = min(([1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]), key=lambda axis: abs(dot(axis, d)))
    tolerance = SLICE_TOLERANCE * volume(shape)
    features, pieces, overlaps = [], [], []

    def slab(a, b, depth):
        width = b - a
        edge = min(max(width * SLICE_EDGE, SLICE_THICKNESS), width / 4)
        near, far = a + edge, b - edge
        first, last = slice_section(shape, d, near), slice_section(shape, d, far)
        # an inner slab end whose section is no bigger than the neighbour's reaches a little into it, so that MT's union sees
        # the pieces overlap rather than just touch (the bigger side stays put: it would add material that is not there)
        def reach(own, station, outward):
            if own is None or not (lo + 1e-6 < station < hi - 1e-6):
                return 0.0
            other = slice_section(shape, d, station + outward * 2 * SLICE_THICKNESS)
            if other is None or area(own) > area(other) * (1 + 1e-6):
                return 0.0
            overlaps.append(SLAB_OVERLAP * area(own))
            return SLAB_OVERLAP
        ea, eb = a - reach(first, a, -1), b + reach(last, b, +1)
        if first is None and last is None and slice_section(shape, d, (a + b) / 2) is None:
            return True
        if first is not None and last is not None and _same_section(first, last, d)                 and _same_section(first, slice_section(shape, d, (a + b) / 2), d):
            for region in faces(first):         # one extrusion per region: separate regions only join through other slabs
                piece, base = prism(region, d, near, ea, eb)
                features.append((+1, d, ea, eb, base))
                pieces.append(piece)
            return True
        cuts = adaptive_cuts(shape, d, near, far, tolerance=tolerance)
        found = [_regions_at(shape, d, at) for at in cuts]
        cuts = [station for station, _ in found]
        sections = [regions for _, regions in found]
        counts = [_signature(regions) for regions in sections]
        if len(set(counts)) > 1 or not counts[0]:
            if depth > 8 or width < 4 * SLICE_THICKNESS:
                # a sliver where the regions change (a step a few hundredths deep): its middle section, extruded, is close enough
                middle = slice_section(shape, d, (a + b) / 2)
                if middle is None:
                    WHY.append((3, round(a, 4), round(b, 4), depth, sorted(set(counts)))); return False
                for region in faces(middle):
                    piece, base = prism(region, d, (a + b) / 2, ea, eb)
                    features.append((+1, d, ea, eb, base))
                    pieces.append(piece)
                return True
            k = next(i for i, c in enumerate(counts) if c != counts[0])
            low, high = cuts[k - 1], cuts[k]            # the count changes between these: find where, to 0.02 mm
            while high - low > 0.02:
                mid = (low + high) / 2
                if _signature(_regions_at(shape, d, mid)[1]) == counts[0]:
                    low = mid
                else:
                    high = mid
            split = (low + high) / 2
            return slab(a, split, depth + 1) and slab(split, b, depth + 1)
        order = [sections[0]]
        for row in sections[1:]:            # line each region up with the nearest one of the previous section
            previous, left, ranked = order[-1], list(row), []
            for face in previous:
                c = _centroid(face)
                pick = min(left, key=lambda f: sum((x - y) ** 2 for x, y in zip(_centroid(f), c)))
                left.remove(pick)
                ranked.append(pick)
            order.append(ranked)
        for k in range(len(sections[0])):
            chain = [row[k] for row in order]
            loops = [_holes(face) for face in chain]
            if any(len(holes) != len(loops[0][1]) for _, holes in loops):
                WHY.append(4); return False
            ends = [ea] + cuts[1:-1] + [eb]     # end sketches sit on the slab ends so that neighbouring slabs meet
            for sign, pick in [(+1, lambda item: item[0])] + [(-1, (lambda h: lambda item: item[1][h])(h)) for h in range(len(loops[0][1]))]:
                wires = [pick(item) for item in loops]
                count = loft_points(wires)
                rings = [kernel._resampled_loop(_dense_points(w, max(400, 2 * count)), list(d), reference, count) for w in wires]
                moved = [[[p[i] + d[i] * (st - at) for i in range(3)] for p in ring] for ring, st, at in zip(rings, ends, cuts)]
                for j in range(1, len(moved)):
                    moved[j] = kernel._aligned_to(moved[j], moved[j - 1])
                try:
                    body = kernel._make_loft_outlines({'loops': moved})
                except Exception as error:
                    WHY.append((5, round(a, 4), round(b, 4), str(error)[:80], [round(area(f), 2) for f in chain[:2] + chain[-2:]])); return False
                features.append((sign, d, ea, eb, ('loft', [(st, w, f) for st, w, f in zip(ends, wires, chain)], count, body)))
                pieces.append(body if sign > 0 else ('cut', body))
        return True

    for a, b in zip(stations, stations[1:]):
        if not slab(a, b, 0):
            return None
    if not features:
        WHY.append(6); return None
    total, body = 0.0, None
    total -= sum(overlaps)      # material inside the neighbour, counted twice in the pieces' volumes
    for piece in pieces:
        if isinstance(piece, tuple):
            total -= volume(piece[1])
        else:
            total += volume(piece)
            body = piece if body is None else compound([body, piece])
    return features, body, abs(total - volume(shape)), total


MAX_PIECES = 40


def decompose(shape, depth, min_piece, deadline, top=True):
    """[(sign, d, lo, hi, region)] whose signed extrusions rebuild `shape`, and the rebuilt body. Stops refining at the deadline."""
    found = best_extrusion(shape) if top else best_extrusion(shape, directions=4, fractions=(0.5, 0.25, 0.75))
    if found is None:
        return [], None
    error, slabs, body = found
    features = [(+1, d, lo, hi, region) for d, lo, hi, region in slabs]
    if top and error > 0.01 * volume(shape):
        # no extrusion comes close: a curved part. Loft through sections along the direction whose single extrusion was best.
        for d in [slabs[0][0]] + [c for c in candidate_directions(shape)[:4] if abs(abs(dot(c, slabs[0][0])) - 1) > 1e-6]:
            lo_, hi_ = extent(shape, d)
            option = loft_option(shape, d, lo_, hi_)
            if option is None:
                continue
            loft_error = xor_volume(shape, option[1])
            if loft_error < error:
                error, body = loft_error, option[1]
                features = [(+1, d, lo_, hi_, ('loft', option[0]))]
    if depth <= 0 or error < min_piece or time.time() > deadline:
        return features, body
    model = body
    for sign, pieces in ((-1, solids(cut(body, shape))), (+1, solids(cut(shape, body)))):
        sized = sorted(((volume(piece), piece) for piece in pieces), key=lambda item: -item[0])
        for size, piece in sized[:MAX_PIECES]:
            if size < min_piece or time.time() > deadline:
                continue
            sub, sub_body = decompose(piece, depth - 1, min_piece, deadline, top=False)
            if sub_body is None:
                continue
            features += [(sign * s, sd, slo, shi, sregion) for s, sd, slo, shi, sregion in sub]
            model = cut(model, sub_body) if sign < 0 else fuse(model, sub_body)
    return features, model


# ------------------------------------------------------------------ MT writing
class SketchText:
    def __init__(self, origin, d):
        self.origin, (self.u, self.v, self.n) = origin, plane_basis(list(d))
        self.points, self.lines, self.count, self.free = {}, [], {'p': 0, 'e': 0}, set()

    def uv(self, p):
        rel = (p.X() - self.origin[0], p.Y() - self.origin[1], p.Z() - self.origin[2])
        return dot(rel, self.u) / 1000.0, dot(rel, self.v) / 1000.0     # mm in the STEP, m in the sketch

    def point(self, p, fixed=True):
        """The sketch point at p (one point for every place within 1 micrometre), fixed unless it is an arc centre: an arc's
        centre is left to the solver, so that rounding cannot make its two ends disagree about the radius."""
        u, v = self.uv(p)
        for (ku, kv), name in self.points.items():
            if abs(ku - u) < 1e-6 and abs(kv - v) < 1e-6:
                if fixed and name in self.free:
                    self.free.discard(name)
                    self.lines.append(f'fix {name}')
                return name
        self.count['p'] += 1
        name = f'p{self.count["p"]}'
        self.points[(u, v)] = name
        self.lines.append(f'point {name} {length_text(u)} {length_text(v)}' + (' fixed' if fixed else ''))
        if not fixed:
            self.free.add(name)
        return name

    def edge(self):
        self.count['e'] += 1
        return f'e{self.count["e"]}'

    def add_region(self, region):
        for face in faces(region):
            explorer = TopExp_Explorer(face, TopAbs_WIRE)
            while explorer.More():
                self.add_wire(_wire(explorer.Current()), face)
                explorer.Next()

    def add_wire(self, wire, face):
        walker = BRepTools_WireExplorer(wire, face)
        while walker.More():
            edge = _edge(walker.Current())
            curve = BRepAdaptor_Curve(edge)
            first, last = curve.FirstParameter(), curve.LastParameter()
            reverse = edge.Orientation() == TopAbs_REVERSED
            start, end = (last, first) if reverse else (first, last)
            a, b = curve.Value(start), curve.Value(end)
            ends = [BRep_Tool.Pnt_s(_vertex(v)) for v in _edge_vertices(edge)]
            if len(ends) == 2:
                first_end, last_end = (ends[1], ends[0]) if reverse else (ends[0], ends[1])
                a, b = (first_end, last_end) if a.Distance(first_end) + b.Distance(last_end) <= a.Distance(last_end) + b.Distance(first_end) else (last_end, first_end)
            kind = curve.GetType()
            if kind == GeomAbs_Line:
                pa, pb = self.point(a), self.point(b)
                if pa != pb:
                    self.lines.append(f'line {self.edge()} {pa} {pb}')
            elif kind == GeomAbs_Circle:
                centre = curve.Circle().Location()
                radius = curve.Circle().Radius() / 1000.0
                if a.Distance(b) < 1e-7 and abs(last - first) > math.pi:
                    self.lines.append(f'circle {self.edge()} {self.point(centre)} {length_text(radius)}')
                else:
                    mid = curve.Value((first + last) / 2)
                    cu, cv = self.uv(centre)
                    au, av = self.uv(a)
                    mu, mv = self.uv(mid)
                    ccw = (au - cu) * (mv - cv) - (av - cv) * (mu - cu) > 0
                    pa, pb = self.point(a), self.point(b)
                    self.lines.append(f'arc {self.edge()} {self.point(centre, fixed=False)} {pa} {pb}' + ('' if ccw else ' cw'))
            else:
                inner = [curve.Value(start + (end - start) * i / (SPLINE_SAMPLES - 1)) for i in range(1, SPLINE_SAMPLES - 1)]
                names = [self.point(p) for p in [a] + inner + [b]]
                cleaned = [n for i, n in enumerate(names) if i == 0 or n != names[i - 1]]
                if len(cleaned) >= 2:
                    self.lines.append(f'spline {self.edge()} ' + ' '.join(cleaned))
            walker.Next()


def _corner_keys(region):
    keys = set()
    explorer = TopExp_Explorer(region, TopAbs_VERTEX)
    while explorer.More():
        p = BRep_Tool.Pnt_s(_vertex(explorer.Current()))
        keys.add((round(p.X(), 4), round(p.Y(), 4), round(p.Z(), 4)))
        explorer.Next()
    return keys


def group_features(features):
    """Pieces with the same sign, direction and extent share one sketch, unless they touch (a corner shared by two outlines would
    have four edges meeting at it, which a sketch profile refuses)."""
    groups = []
    for sign, d, lo, hi, region in features:
        if isinstance(region, tuple):
            groups.append((sign, d, lo, hi, [region]))
            continue
        for group in groups:
            gs, gd, glo, ghi, regions = group
            if gs == sign and abs(dot(gd, d) - 1) < 1e-9 and abs(glo - lo) < 1e-6 and abs(ghi - hi) < 1e-6                     and not isinstance(regions[0], tuple) and not any(_corner_keys(region) & _corner_keys(r) for r in regions):
                regions.append(region)
                break
        else:
            groups.append((sign, d, lo, hi, [region]))
    return groups


def _piece_of(feature):
    sign, d, lo, hi, region = feature
    if isinstance(region, tuple):
        return region[3]
    return BRepPrimAPI_MakePrism(region, gp_Vec(d[0] * (hi - lo), d[1] * (hi - lo), d[2] * (hi - lo))).Shape()


def _end_faces(feature):
    """(station, face) for the two ends of a sliced piece: the outline it starts with and the one it ends with."""
    sign, d, lo, hi, region = feature
    if isinstance(region, tuple):
        sections = region[1]
        return [(lo, sections[0][2]), (hi, sections[-1][2])]
    return [(lo, region), (hi, region)]


def _on_plane(face, d, station):
    c = dot(d, _centroid(face))
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(d[0] * (station - c), d[1] * (station - c), d[2] * (station - c)))
    return BRepBuilderAPI_Transform(face, move, True).Shape()


def touching_order(features):
    """Additions in an order where each shares a face with one already placed (MT refuses a union of solids that do not
    touch, or touch only along an edge), then the cuts. Two slab pieces share a face when one ends where (or just past where)
    the other starts and their outlines there overlap; that is checked in the plane, which is quick and never hangs."""
    adds = [f for f in features if f[0] > 0]
    cuts = [f for f in features if f[0] < 0]
    if not adds:
        return features
    ends = [_end_faces(f) for f in adds]
    def touches(i, j):
        d = adds[i][1]
        for si, fi in ends[i]:
            for sj, fj in ends[j]:
                if abs(si - sj) <= 2 * SLAB_OVERLAP + 1e-6 and (adds[i][2] < adds[j][3] + 1e-6 and adds[j][2] < adds[i][3] + 1e-6
                                                                  or abs(si - sj) <= 2 * SLAB_OVERLAP + 1e-6):
                    try:
                        if area(common(_on_plane(fi, d, si), _on_plane(fj, d, si))) > 1e-4:
                            return True
                    except Exception:
                        continue
        return False
    start = max(range(len(adds)), key=lambda i: area(ends[i][0][1]) * (adds[i][3] - adds[i][2]))   # the biggest piece first
    placed, left = [start], [i for i in range(len(adds)) if i != start]
    while left:
        for i in left:
            if any(touches(i, j) for j in placed):
                placed.append(i)
                left.remove(i)
                break
        else:                      # nothing touches what is placed: keep the order found (the build will say so)
            placed += left
            left = []
    return [adds[i] for i in placed] + cuts


def write_mt(name, features, summary, sliced_mode=False):
    lines = [f'MT {name} {{', '  descriptor { usage Template; }',
             f'  naturalLanguage {{ summary "{summary}"; }}',
             '  methodSignature {', '    output Solid solid source algorithm.body.solid;', '  }', '  configuration { }', '  algorithm {']
    current, model, pending = None, None, []
    # sliced pieces meet on faces that Open CASCADE cannot always fuse: such a part is kept as touching bodies where it must be
    keep = ' step{0}.bodies = "keep all";' if sliced_mode else ''
    groups = [(f[0], f[1], f[2], f[3], [f[4]]) for f in touching_order(features)] if sliced_mode else group_features(features)
    for index, (sign, d, lo, hi, regions) in enumerate(groups, start=1):
        if isinstance(regions[0], tuple):          # a loft through section sketches
            sections = regions[0][1]
            role = 'base' if index == 1 else ('cut' if sign < 0 else 'add')
            lines.append(f'    // feature {index}: {role}, loft through {len(sections)} sections along ({d[0]:.4f}, {d[1]:.4f}, {d[2]:.4f})')
            names = []
            for k, (station, wire, face) in enumerate(sections, start=1):
                origin = (d[0] * station, d[1] * station, d[2] * station)
                sketch = SketchText(origin, d)
                sketch.add_wire(wire, face)
                tag = f'{index}_{k}'
                lines += [f'    module Geometry.Points.PointXYZ at{tag};',
                          f'    at{tag}.x = {origin[0]:.6f} mm; at{tag}.y = {origin[1]:.6f} mm; at{tag}.z = {origin[2]:.6f} mm;',
                          f'    module Geometry.Planes.PlaneThroughPointNormal plane{tag};',
                          f'    plane{tag}.point = at{tag}.point; plane{tag}.nx = {d[0]:.9f}; plane{tag}.ny = {d[1]:.9f}; plane{tag}.nz = {d[2]:.9f};',
                          f'    module Geometry.Sketches.Sketch sketch{tag};', f'    sketch{tag}.plane = plane{tag}.plane;', f'    sketch{tag}.entities = [']
                lines += [f'      "{text}",' for text in sketch.lines[:-1]] + [f'      "{sketch.lines[-1]}"', '    ];']
                names.append(f'sketch{tag}.profile')
            lines += [f'    module Geometry.Solids.LoftSketches extrude{index};', f'    extrude{index}.profiles = [' + ', '.join(names) + '];']
            if len(regions[0]) > 2 and regions[0][2] != 64:
                lines.append(f'    extrude{index}.points = {regions[0][2]};')
            if current is None:
                current = f'extrude{index}.solid'
            else:
                op = 'BooleanDifference' if sign < 0 else 'BooleanUnion'
                lines += [f'    module Geometry.Boolean.{op} step{index};', f'    step{index}.target = {current}; step{index}.tool = extrude{index}.solid;' + keep.format(index)]
                current = f'step{index}.solid'
            continue
        origin = (d[0] * lo, d[1] * lo, d[2] * lo)
        sketch = SketchText(origin, d)
        for region in regions:
            sketch.add_region(region)
        role = 'base' if index == 1 else ('cut' if sign < 0 else 'add')
        lines += [f'    // feature {index}: {role}, {len(regions)} region(s), {hi - lo:.3f} mm along ({d[0]:.4f}, {d[1]:.4f}, {d[2]:.4f})',
                  f'    module Geometry.Points.PointXYZ at{index};',
                  f'    at{index}.x = {origin[0]:.6f} mm; at{index}.y = {origin[1]:.6f} mm; at{index}.z = {origin[2]:.6f} mm;',
                  f'    module Geometry.Planes.PlaneThroughPointNormal plane{index};',
                  f'    plane{index}.point = at{index}.point; plane{index}.nx = {d[0]:.9f}; plane{index}.ny = {d[1]:.9f}; plane{index}.nz = {d[2]:.9f};',
                  f'    module Geometry.Sketches.Sketch sketch{index};',
                  f'    sketch{index}.plane = plane{index}.plane;',
                  f'    sketch{index}.entities = [']
        lines += [f'      "{text}",' for text in sketch.lines[:-1]] + [f'      "{sketch.lines[-1]}"', '    ];']
        lines += [f'    module Geometry.Solids.ExtrudeClosedProfile extrude{index};',
                  f'    extrude{index}.profile = sketch{index}.profile; extrude{index}.plane = sketch{index}.plane; extrude{index}.distance = {hi - lo:.6f} mm;']
        piece = BRepPrimAPI_MakePrism(compound(regions), gp_Vec(d[0] * (hi - lo), d[1] * (hi - lo), d[2] * (hi - lo))).Shape()
        if current is None:
            current, model = f'extrude{index}.solid', (None if sliced_mode else piece)
            continue
        if sign < 0:
            lines += [f'    module Geometry.Boolean.BooleanDifference step{index};', f'    step{index}.target = {current}; step{index}.tool = extrude{index}.solid;' + keep.format(index)]
            current, model = f'step{index}.solid', (cut(model, piece) if model is not None else None)
            continue
        if model is None:      # after a loft the body is not tracked here: join in the order found
            lines += [f'    module Geometry.Boolean.BooleanUnion step{index};', f'    step{index}.target = {current}; step{index}.tool = extrude{index}.solid;' + keep.format(index)]
            current = f'step{index}.solid'
            continue
        # MT refuses a union whose parts do not touch: an addition that does not meet the body yet waits until one that does
        pending.append((index, piece))
        progress = True
        while progress:
            progress = False
            for waiting in list(pending):
                w_index, w_piece = waiting
                joined = fuse(model, w_piece)
                if len(solids(joined)) <= max(1, len(solids(model))):
                    lines += [f'    module Geometry.Boolean.BooleanUnion step{w_index};', f'    step{w_index}.target = {current}; step{w_index}.tool = extrude{w_index}.solid;']
                    current, model = f'step{w_index}.solid', joined
                    pending.remove(waiting)
                    progress = True
    for w_index, _ in pending:      # never touched: keep the part honest about it (the build says what does not touch)
        lines += [f'    // extrude{w_index} does not touch the body', f'    module Geometry.Boolean.BooleanUnion step{w_index};', f'    step{w_index}.target = {current}; step{w_index}.tool = extrude{w_index}.solid;']
        current = f'step{w_index}.solid'
    lines += ['    module Geometry.Operations.TranslateSolid body;', f'    body.solid = {current};', '  }', '}', '']
    return '\n'.join(lines)


def is_curved(shape):
    """True when a face is not a plane, cylinder or cone: such skins are not extrusions in the directions found."""
    return any(BRepAdaptor_Surface(face).GetType() not in (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone) for face in faces(shape))


def best_sliced(shape):
    """The sliced rebuild along the candidate direction whose volume comes closest (fewer features breaks near-ties)."""
    best = None
    target = volume(shape)
    directions = candidate_directions(shape)[:6]
    def stations(d):
        return len(vertex_levels(shape, d, *extent(shape, d)))
    directions.sort(key=stations)          # the fewer vertex stations, the more the part is a stack of slabs along d
    for d in directions:
        if best is not None and best[3] < 5e-4 * target:
            break
        try:
            found = sliced(shape, d)
        except Exception:
            continue
        if found is None:
            continue
        features, body, error, total = found
        score = error + 1e-4 * target * len(features)
        if best is None or score < best[0]:
            best = (score, features, total, error)
    if best is None:
        raise SystemExit('no direction slices this part into matching sections')
    return best[1], best[2], best[3]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('step')
    parser.add_argument('out')
    parser.add_argument('--name')
    parser.add_argument('--depth', type=int, default=3)
    parser.add_argument('--summary', default='')
    parser.add_argument('--seconds', type=float, default=150)
    parser.add_argument('--tolerance', type=float, help='share of the part volume a loft span may miss before it is split (default SLICE_TOLERANCE)')
    parser.add_argument('--spacing', type=float, help='mm between the points a loft section is resampled to (default LOFT_SPACING)')
    parser.add_argument('--sliced', action='store_true', help='rebuild by slabs and lofts even when every face is analytic')
    args = parser.parse_args()
    global LOFT_SPACING, SLICE_TOLERANCE
    if args.tolerance:
        SLICE_TOLERANCE = args.tolerance
    if args.spacing:
        LOFT_SPACING = args.spacing
    shape = read_solid(args.step)
    target = volume(shape)
    rebuilt = 0.0
    curved = args.sliced or is_curved(shape)
    if curved:
        # B-spline or swept skins: slabs between the vertex stations, lofted where the section changes; judged by volume
        features, rebuilt, error = best_sliced(shape)
        model = None
    else:
        features, model = decompose(shape, args.depth, min_piece=max(target * 1e-6, 0.5), deadline=time.time() + args.seconds)
        error = xor_volume(shape, model) if model is not None else target
    name = args.name or Path(args.out).stem
    summary = (args.summary + ' ' if args.summary else '') + f'Rebuilt from {Path(args.step).name} as {len(group_features(features))} extruded or lofted sketches; STEP volume {target:.1f} mm3.'
    Path(args.out).write_text(write_mt(name, features, summary.replace('"', "'"), sliced_mode=curved), encoding='utf-8')
    print(json.dumps({'part': name, 'features': len(features), 'sketches': len(features) if curved else len(group_features(features)), 'step_mm3': round(target, 2),
                      'rebuilt_mm3': round(volume(model), 2) if model is not None else round(rebuilt, 2), 'difference_mm3': round(error, 3),
                      'difference_pct': round(100 * error / target, 4)}))


if __name__ == '__main__':
    main()
