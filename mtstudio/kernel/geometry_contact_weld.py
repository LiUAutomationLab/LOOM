"""Fillet welds laid where two solids touch.

`contact_beads(a, b, size)` finds every flat face of one solid that lies in the plane of a flat face of the other and overlaps it (the
contact), then runs a fillet bead of leg `size` round the contact's free edge: the edge where one part stops and the other carries on.
Straight edges and the arcs of an upright round wall give one run each, and runs that meet are joined: one bead follows a bend, corners are
mitred and free ends are cut back to the part's edge (geometry_bead_path). Other curved edges (the ellipse an inclined tube leaves on a
plate) are cut into short straight runs, each with the directions of the two surfaces at that spot, so the bead follows the tube.

An edge that is the boundary of both contact faces (flush) has no corner to fill and gets no bead.

When the two solids share no flat contact, `curved_beads` looks for the other kind of joint: an edge of one solid lying on a curved face of
the other, as a tube coped onto a tube leaves (the saddle of a bicycle frame's top tube on its seat tube, a truss diagonal on a chord). The
bead runs along that edge in the corner between the standing part's wall and the other part's surface, one leg on each, the same runs as
on a plate. Of the edges found, those whose corner a welder cannot see (the bore of the standing tube), or that lie inside a hole narrower than a torch cup (MIN_BORE), are left out.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache

TOLERANCE = 1e-5
MIN_BORE = 0.01            # a TIG cup is about 10 mm across: no seam inside a narrower hole
RUNS_PER_CURVE = 120


def _sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def _add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def _mul(k, v):
    return [k * v[0], k * v[1], k * v[2]]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(v):
    length = math.sqrt(_dot(v, v))
    if length <= 1e-14:
        raise ValueError('A zero-length direction in a contact weld')
    return [v[0] / length, v[1] / length, v[2] / length]


def _faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    found = []
    while explorer.More():
        found.append(occ_face(explorer.Current()))
        explorer.Next()
    return found


def _plane_of(face):
    """(point, outward unit normal) of a planar face, or None."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_REVERSED
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Plane:
        return None
    plane = surface.Plane()
    n = plane.Axis().Direction()
    normal = [n.X(), n.Y(), n.Z()]
    if face.Orientation() == TopAbs_REVERSED:
        normal = _mul(-1.0, normal)
    p = plane.Location()
    return [p.X(), p.Y(), p.Z()], normal


def _area(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props)
    return props.Mass()


def _outward_normal_at(face, point):
    """The outward unit normal of any face (planar or curved) at the surface point nearest `point`."""
    from OCP.BRep import BRep_Tool
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.GeomLProp import GeomLProp_SLProps
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt
    surface = BRep_Tool.Surface_s(face)
    projection = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), surface)
    u, v = projection.LowerDistanceParameters()
    props = GeomLProp_SLProps(surface, u, v, 1, 1e-9)
    n = props.Normal()
    normal = [n.X(), n.Y(), n.Z()]
    return _mul(-1.0, normal) if face.Orientation() == TopAbs_REVERSED else normal


def _distance(point, shape):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.gp import gp_Pnt
    measure = true_distance(BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), shape)
    return measure.Value() if measure.IsDone() else 1e9


def _boundary(face):
    """Every edge of a face as one compound-free list."""
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    edges = []
    while explorer.More():
        edges.append(occ_edge(explorer.Current()))
        explorer.Next()
    return edges


def _samples(edge, count):
    """Points along an edge, start to end, and whether it is a straight line."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    curve = BRepAdaptor_Curve(edge)
    first, last = curve.FirstParameter(), curve.LastParameter()
    straight = curve.GetType() == GeomAbs_Line
    n = 1 if straight else count
    points = []
    for i in range(n + 1):
        p = curve.Value(first + (last - first) * i / n)
        points.append([p.X(), p.Y(), p.Z()])
    return points, straight


def _prism(a, b, apex_a, apex_b):
    """A triangular bar along a to b whose section at a is (a, apex_a, apex_b) and at b is the same triangle moved by (b - a)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Pnt, gp_Vec
    polygon = BRepBuilderAPI_MakePolygon()
    for p in (a, apex_a, apex_b):
        polygon.Add(gp_Pnt(*p))
    polygon.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face(), gp_Vec(*_sub(b, a))).Shape()


def _fuse(shapes):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from mtstudio.kernel.occ_compat import list_of_shape
    if len(shapes) == 1:
        return shapes[0]
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(shapes[0])
    for shape in shapes[1:]:
        tools.Append(shape)
    fuse = BRepAlgoAPI_Fuse()
    fuse.SetArguments(arguments)
    fuse.SetTools(tools)
    fuse.SetRunParallel(False)
    fuse.Build()
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_solid
    explorer = TopExp_Explorer(fuse.Shape(), TopAbs_SOLID)
    solids = []
    while explorer.More():
        solids.append(occ_solid(explorer.Current()))
        explorer.Next()
    if len(solids) != 1:
        raise ValueError('The weld along one contact edge did not come out as one piece')
    return solids[0]


def contacts(a, b):
    """Every contact between two shapes: (face of a, face of b, common face, plane normal pointing out of a)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    found = []
    faces_b = [(face, _plane_of(face)) for face in _faces(b)]
    for fa in _faces(a):
        pa = _plane_of(fa)
        if pa is None:
            continue
        for fb, pb in faces_b:
            if pb is None or abs(_dot(pa[1], pb[1]) + 1.0) > 1e-6:
                continue                                        # touching faces face each other
            if abs(_dot(_sub(pb[0], pa[0]), pa[1])) > TOLERANCE:
                continue
            common = tuned_boolean(BRepAlgoAPI_Common, fa, fb)
            if not common.IsDone() or common.Shape().IsNull():
                continue
            for cf in _faces(common.Shape()):
                if _area(cf) > 1e-9:
                    found.append((fa, fb, cf, pa[1]))
    return found


def contact_beads(a, b, size, avoid=(), seams=None):
    """One shape per free contact edge: the fillet weld of leg `size` between shapes a and b along it, its runs fused. A bead that would cut into a shape in `avoid` (a surface the welder cannot reach past) is left out. `seams`,
    a list, is given the seam each bead runs along: its points."""
    from mtstudio.kernel.geometry_bead_path import Run, solid, through
    beads, skipped = [], []         # beads: (a shape, the points of its seam), or a Run still to be joined to the ones it meets
    for fa, fb, cf, normal_out_of_a in contacts(a, b):
        for edge in _boundary(_wire_of(cf)):                      # the outer boundary only: a bore's inner edge is not welded
            points, straight = _samples(edge, RUNS_PER_CURVE)
            middle = points[len(points) // 2] if not straight else [(points[0][i] + points[-1][i]) / 2 for i in range(3)]
            on_a = _distance(middle, _wire_of(fa)) < TOLERANCE
            on_b = _distance(middle, _wire_of(fb)) < TOLERANCE
            if on_a and on_b:
                if straight:                                    # flush on both parts: a seam on the outside (a mitred corner, a butt joint)
                    flush = _flush_bead(a, b, fa, fb, points[0], points[-1], size)
                    if flush is not None and not _obstructed(flush, a, b, avoid):
                        beads.append((flush, points))
                continue
            if on_a == on_b:
                continue                                        # inside both (the bore): no corner to weld
            # the part whose face ends here is the one standing on the other
            standing, plate, stand_face = (a, b, fa) if on_a else (b, a, fb)
            plate_normal = _mul(-1.0, normal_out_of_a) if on_a else normal_out_of_a      # out of the plate, toward the standing part
            plate_face = fb if on_a else fa
            runs = [(points[0], points[-1])] if straight else list(zip(points[:-1], points[1:]))
            edge_runs, sections, last_wall = [], [], None
            laid = None if straight else _arc_run(edge, points, standing, stand_face, plate, plate_face, plate_normal, cf, size)
            if laid is not None:
                sampled = [[points[k], _add(points[k], _mul(size, laid.turned(laid.legs[0]['out'], k / (len(points) - 1)))),
                            _add(points[k], _mul(size, plate_normal))] for k in range(0, len(points), 5)]
                if not (_clear_inside(sampled, (a, b, *avoid)) or not _obstructed(solid([laid], [(0, True)]), a, b, avoid)):
                    continue
                beads.append(laid)
                continue
            for start, end in runs:
                mid = [(start[i] + end[i]) / 2 for i in range(3)]
                tangent = _unit(_sub(end, start))
                # the wall at the last run usually holds here too: search every face only when it does not (RoadBike: 40 s to a few)
                wall = last_wall if last_wall is not None and _distance(mid, last_wall) < 1e-5 else _wall_face(standing, stand_face, mid)
                last_wall = wall
                wall_normal = _outward_normal_at(wall, mid)
                if _narrow_bore(wall, mid, wall_normal):
                    edge_runs = []                                    # the edge of a hole too narrow for the torch
                    break
                along_wall = _sub(plate_normal, _mul(_dot(plate_normal, wall_normal), wall_normal))
                along_wall = _sub(along_wall, _mul(_dot(along_wall, tangent), tangent))
                if _dot(along_wall, along_wall) < 1e-6:
                    edge_runs = []                                    # the wall runs tangent to the plate here (a rounded edge): no corner to fill
                    break
                out_on_plate = _unit(_cross(plate_normal, tangent))
                probe = _add(mid, _mul(2e-4, out_on_plate))
                if _inside(cf, probe):
                    out_on_plate = _mul(-1.0, out_on_plate)
                leg_u, leg_w = _mul(size, out_on_plate), _mul(size, _unit(along_wall))
                sections.append([start, _add(start, leg_u), _add(start, leg_w)])
                if not straight:                                   # overlap the neighbours by half a run each side so the runs fuse into one piece
                    chord = _sub(end, start)
                    start, end = _sub(start, _mul(0.5, chord)), _add(end, _mul(0.5, chord))
                edge_runs.append((start, end, _add(start, leg_u), _add(start, leg_w)))
                if straight:
                    laid = Run(start, end, size, out_on_plate, _unit(along_wall), wall, plate_face, standing, plate)
            if not edge_runs:
                continue
            around = _dot(_sub(points[0], points[-1]), _sub(points[0], points[-1])) < 1e-10
            smooth = None if straight else _stations(points, sections, size, around)
            bead = through(smooth, around) if smooth else None
            if bead is not None:
                sections = smooth
            else:
                try:
                    bead = _fuse([_prism(*run) for run in edge_runs])
                except ValueError:
                    pass
            if bead is None:
                # the short runs did not fuse into one piece (a bent tube ending at a slant on a plate): loft one bead through their
                # sections instead, closed when the edge is (RoadBike build: chainstays on the dropouts)
                closed = _dot(_sub(points[0], points[-1]), _sub(points[0], points[-1])) < 1e-10
                bead = _loft(sections + [sections[0]] if closed else sections + [[points[-1], _add(points[-1], _sub(sections[-1][1], sections[-1][0])), _add(points[-1], _sub(sections[-1][2], sections[-1][0]))]])
                if bead is None:
                    skipped.append(edge)                        # a seam no bead can follow (a slotted stay's edge across a plate's rim)
                    continue
            if _obstructed(bead, a, b, avoid, sections):
                continue                                        # the corner is filled by the other part: a bead here would cut into it
            beads.append(laid or (bead, points))
    made = _joined(beads)
    if seams is not None:
        seams += [seam for _, seam in made]
    return [shape for shape, _ in made]


def _stations(points, sections, size, closed):
    """The sections of a curved seam at its points, from those of the short runs between them: each leg halfway between its neighbours'."""
    legs = [[_unit(_sub(section[tip], section[0])) for tip in (1, 2)] for section in sections]
    out = []
    for k, at in enumerate(points[:-1] if closed else points):
        before, after = legs[k - 1] if k or closed else legs[0], legs[k] if k < len(legs) else legs[-1]
        both = [_add(p, q) for p, q in zip(before, after)]
        if any(_dot(leg, leg) < 1e-6 for leg in both):
            return None
        out.append([at, *(_add(at, _mul(size, _unit(leg))) for leg in both)])
    return out


def _joined(beads):
    """The beads as (shape, seam), the runs among them joined where they meet; a chain Open CASCADE cannot close is laid run by run."""
    from mtstudio.kernel.geometry_bead_path import Run, join, seam_of, solid
    runs = [bead for bead in beads if isinstance(bead, Run)]
    made = {}
    for chain in join(runs):
        whole = solid(runs, chain)
        for number, link in enumerate(chain):
            if whole is None:
                run = runs[link[0]]
                run.cut = {}
                made[id(run)] = (solid(runs, [link]), seam_of(runs, [link]))
            elif number == 0:
                made[id(runs[link[0]])] = (whole, seam_of(runs, chain))
    laid = [made.get(id(bead)) if isinstance(bead, Run) else bead for bead in beads]
    return [row for row in laid if row is not None and row[0] is not None]


def _arc_run(edge, points, standing, stand_face, plate, plate_face, plate_normal, contact, size):
    """The run along an arc where an upright round wall stands on the plate (a round tube, the rounded corner of a square one), or None for
    any other curve, and for a hollow too tight for the leg."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cylinder
    from mtstudio.kernel.geometry_bead_path import Run
    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() != GeomAbs_Circle:
        return None
    middle = points[len(points) // 2]
    wall = _wall_face(standing, stand_face, middle)
    surface = BRepAdaptor_Surface(wall)
    if surface.GetType() != GeomAbs_Cylinder:
        return None
    circle, upright = curve.Circle(), surface.Cylinder().Axis().Direction()
    axis, centre = circle.Axis().Direction(), circle.Location()
    axis, centre = [axis.X(), axis.Y(), axis.Z()], [centre.X(), centre.Y(), centre.Z()]
    if abs(_dot([upright.X(), upright.Y(), upright.Z()], axis)) < 1 - 1e-9 or abs(surface.Cylinder().Radius() - circle.Radius()) > TOLERANCE:
        return None
    if _narrow_bore(wall, middle, _outward_normal_at(wall, middle)):
        return None
    away = _unit(_sub(middle, centre))
    side = -1.0 if _inside(contact, _add(middle, _mul(2e-4, away))) else 1.0
    if side < 0 and circle.Radius() < 1.2 * size:
        return None
    return Run(points[0], points[-1], size, _mul(side, _unit(_sub(points[0], centre))), plate_normal, wall, plate_face, standing, plate,
               (centre, axis, curve.LastParameter() - curve.FirstParameter()))


def _on_shape(point, shape, tolerance=2e-5):
    return _distance(point, shape) < tolerance


def _face_at(shape, point, skip=None):
    """The face of `shape` through `point` (nearest it), other than `skip`."""
    best, nearest = None, 1e9
    for face in _faces(shape):
        if skip is not None and face.IsSame(skip):
            continue
        d = _distance(point, face)
        if d < nearest:
            best, nearest = face, d
    return best if nearest < 1e-4 else None


def _edges(shape):
    """Every edge of a shape once (an edge is shared by two faces, so the explorer meets it twice)."""
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    explorer, found = TopExp_Explorer(shape, TopAbs_EDGE), []
    while explorer.More():
        edge = occ_edge(explorer.Current())
        if not any(edge.IsSame(seen) for seen in found):
            found.append(edge)
        explorer.Next()
    return found


def _narrow_bore(wall, at, normal):
    """Whether `wall` is the inside of a round hole too narrow for a TIG torch's cup (under MIN_BORE across): a seam there is out of reach,
    though a line can leave the hole straight up its axis (the bore of a bottle boss on a tube got a bead inside it, RoadBike F46)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    surface = BRepAdaptor_Surface(wall)
    if surface.GetType() != GeomAbs_Cylinder:
        return False
    cylinder = surface.Cylinder()
    if 2 * cylinder.Radius() >= MIN_BORE:
        return False
    axis = cylinder.Axis()
    o, d = axis.Location(), axis.Direction()
    v = _sub(at, [o.X(), o.Y(), o.Z()])
    d = [d.X(), d.Y(), d.Z()]
    radial = _sub(v, _mul(_dot(v, d), d))
    return _dot(normal, radial) < 0                 # the solid's outward normal points at the axis: a hole, not a boss's outside


def _seen_from_outside(shape, point, direction, reach=0.25):
    """Whether a line from `point` along `direction` leaves without meeting `shape` again within `reach` (a welder's torch can get to it)."""
    from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    hits = BRepIntCurveSurface_Inter()
    hits.Init(shape, gp_Lin(gp_Pnt(*point), gp_Dir(*direction)), 1e-7)
    while hits.More():
        if 1e-4 < hits.W() < reach:
            return False
        hits.Next()
    return True


def _wall_at(standing, at, n_other):
    """The face of the standing part through `at` whose normal is not along the other's surface normal: its wall at that point."""
    best, nearest = None, 1e9
    for face in _faces(standing):
        d = _distance(at, face)
        if d < nearest and d < 1e-4 and abs(_dot(_outward_normal_at(face, at), n_other)) < 0.995:
            best, nearest = face, d
    return best


def _chains(runs):
    """Point runs joined end to end where they meet (a saddle seam comes as two or more edges): a list of point lists."""
    def near(p, q):
        return _dot(_sub(p, q), _sub(p, q)) < 1e-10
    runs, chains = [list(r) for r in runs], []
    while runs:
        chain = runs.pop(0)
        grown = True
        while grown:
            grown = False
            for i, run in enumerate(runs):
                if near(chain[-1], run[0]):
                    chain += run[1:]
                elif near(chain[-1], run[-1]):
                    chain += run[::-1][1:]
                elif near(chain[0], run[-1]):
                    chain = run[:-1] + chain
                elif near(chain[0], run[0]):
                    chain = run[::-1][:-1] + chain
                else:
                    continue
                runs.pop(i)
                grown = True
                break
        chains.append(chain)
    return chains


def _legs(n_o, n_w, t):
    """The two leg directions of a bead at one place of its seam: along the other part's surface away from the wall, and up the wall away
    from that surface, both square to the seam `t`. None when one has no length: the wall does not stand along this seam."""
    on_other = _sub(n_w, _mul(_dot(n_w, n_o), n_o))
    on_other = _sub(on_other, _mul(_dot(on_other, t), t))
    up_wall = _sub(n_o, _mul(_dot(n_o, n_w), n_w))
    up_wall = _sub(up_wall, _mul(_dot(up_wall, t), t))
    if _dot(on_other, on_other) < 1e-8 or _dot(up_wall, up_wall) < 1e-8:
        return None
    return _unit(on_other), _unit(up_wall)


def _wall_rises(standing, wall, at, up_wall, size):
    """Whether the wall goes on from the seam up the bead's leg. A rib pushed into a plate until their undersides are level has its foot's
    edges on the plate's surface too, but its walls go the other way, into the plate: a bead there would hang on the plate alone."""
    step = 0.1 * size
    point = _add(at, _mul(step, up_wall))
    return _distance(point, wall) < 0.25 * step or _distance(point, standing) < 0.25 * step


def _curved_edge_beads(standing, other, size, avoid, found=None):
    """Beads along the edges of `standing` that lie on the surface of `other` at an open corner a torch can reach, one bead per seam."""
    seams = []
    for edge in _edges(standing):
        points, straight = _samples(edge, RUNS_PER_CURVE // 2)
        probes = [points[0], points[len(points) // 2], points[-1], points[len(points) // 4], points[3 * len(points) // 4]]
        if not all(_on_shape(q, other) for q in probes):
            continue
        middle = points[len(points) // 2]
        other_face = _face_at(other, middle)
        if other_face is None:
            continue
        n_other = _outward_normal_at(other_face, middle)
        wall = _wall_at(standing, middle, n_other)
        if wall is None:
            continue
        n_wall = _outward_normal_at(wall, middle)
        tangent = _unit(_sub(points[min(len(points) - 1, len(points) // 2 + 1)], points[max(0, len(points) // 2 - 1)]))
        legs = _legs(n_other, n_wall, tangent)
        if legs is None or not _wall_rises(standing, wall, middle, legs[1], size):
            continue                                            # the line across a tube's cut end (its seam edge): no wall stands along it
        opening = _sub(_add(n_wall, n_other), _mul(_dot(_add(n_wall, n_other), tangent), tangent))
        if _dot(opening, opening) < 1e-8:
            continue
        opening = _unit(opening)
        probe = _add(middle, _mul(0.3 * size, opening))
        if _solid_contains(standing, probe) or _solid_contains(other, probe):
            continue                                            # no open corner here
        if not _seen_from_outside(standing, probe, opening) or _narrow_bore(wall, middle, n_wall):
            continue                                            # inside a bore: the torch cannot reach it
        seams.append(points if not straight else [points[0], points[-1]])
    from mtstudio.kernel.geometry_bead_path import through
    beads = []
    for stations in _chains(seams):
        # one triangular section at every station (the corner, a leg along the other's surface, a leg up the wall), lofted into one bead
        sections, last_o, last_w = [], None, None
        for k, at in enumerate(stations):
            ahead, behind = stations[min(k + 1, len(stations) - 1)], stations[max(k - 1, 0)]
            t = _unit(_sub(ahead, behind))
            # the faces at the last station usually hold at this one too: only search every face when they do not
            face_o = last_o if last_o is not None and _distance(at, last_o) < 1e-4 else _face_at(other, at)
            legs, wall = None, None
            if face_o is not None:
                n_here = _outward_normal_at(face_o, at)
                if last_w is not None and _distance(at, last_w) < 1e-4:
                    n_w = _outward_normal_at(last_w, at)
                    if abs(_dot(n_w, n_here)) < 0.995:
                        wall, legs = last_w, _legs(n_here, n_w, t)
                if legs is None:                                 # past a corner of the seam the wall is another face
                    wall = _wall_at(standing, at, n_here)
                    legs = _legs(n_here, _outward_normal_at(wall, at), t) if wall is not None else None
            if legs is None:
                sections = []
                break
            last_o, last_w = face_o, wall
            on_other, up_wall = legs
            sections.append([at, _add(at, _mul(size, on_other)), _add(at, _mul(size, up_wall))])
        if len(sections) < 2:
            continue
        closed = _dot(_sub(stations[0], stations[-1]), _sub(stations[0], stations[-1])) < 1e-10
        bead = through(sections[:-1] if closed else sections, closed) or _loft(sections[:-1] + [sections[0]] if closed else sections)
        if bead is None or _obstructed(bead, standing, other, avoid, sections):
            continue
        beads.append(bead)
        if found is not None:
            found.append(stations)
    return beads


def _loft(sections):
    """A solid through triangular sections in order (ruled: straight between neighbours), or None when Open CASCADE cannot make one."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    from OCP.gp import gp_Pnt
    loft = BRepOffsetAPI_ThruSections(True, True, 1e-6)
    for triangle in sections:
        polygon = BRepBuilderAPI_MakePolygon()
        for q in triangle:
            polygon.Add(gp_Pnt(*q))
        polygon.Close()
        loft.AddWire(polygon.Wire())
    loft.CheckCompatibility(False)
    try:
        loft.Build()
    except Exception:
        return None
    if not loft.IsDone() or _volume(loft.Shape()) <= 0:
        return None
    from OCP.BRepCheck import BRepCheck_Analyzer
    shape = loft.Shape()
    if not BRepCheck_Analyzer(shape).IsValid():
        from OCP.ShapeFix import ShapeFix_Shape
        fix = ShapeFix_Shape(shape)
        fix.Perform()
        shape = fix.Shape()
        if not BRepCheck_Analyzer(shape).IsValid() or _volume(shape) <= 0:
            return None                                         # a twisted section run (a seam that turns back on itself): no bead
    return shape


def curved_beads(a, b, size, avoid=(), seams=None):
    """Fillet welds where an edge of one solid lies on a curved face of the other (a coped tube on a tube): either way round."""
    return _curved_edge_beads(a, b, size, avoid, seams) or _curved_edge_beads(b, a, size, avoid, seams)


def _prism_polygon(points, start, end):
    """A bar along start to end whose section at start is the polygon `points`."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Pnt, gp_Vec
    polygon = BRepBuilderAPI_MakePolygon()
    for p in points:
        polygon.Add(gp_Pnt(*p))
    polygon.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face(), gp_Vec(*_sub(end, start))).Shape()


def _solid_contains(shape, point):
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    return BRepClass3d_SolidClassifier(shape, gp_Pnt(*point), 1e-7).State() == TopAbs_IN


def _flush_bead(a, b, fa, fb, start, end, size):
    """A weld along a seam where the two parts' outside surfaces meet (their contact faces end on the same edge):
    a flat cap when the two surfaces are one plane, a cap over the corner when they meet at a right angle on the outside,
    a fillet in the corner when they meet at a right angle on the inside. None for any other angle."""
    mid = [(start[i] + end[i]) / 2 for i in range(3)]
    tangent = _unit(_sub(end, start))
    wall_a, wall_b = _wall_face(a, fa, mid), _wall_face(b, fb, mid)
    n_a, n_b = _outward_normal_at(wall_a, mid), _outward_normal_at(wall_b, mid)
    cosine = _dot(n_a, n_b)
    if cosine > 0.98:                                           # one plane: a low flat bead across the seam
        across = _unit(_cross(n_a, tangent))
        section = [_add(start, _mul(-size, across)), _add(start, _mul(size, across)), _add(start, _mul(0.4 * size, n_a))]
    elif abs(cosine) < 0.2:
        # along (n_a - n_b) the point is outside both parts at an outside corner and inside one of them at an inside corner
        probe = _add(mid, _mul(0.3 * size, _unit(_sub(n_a, n_b))))
        concave = _solid_contains(a, probe) or _solid_contains(b, probe)
        if concave:                                             # an inside corner: the ordinary fillet
            section = [start, _add(start, _mul(size, n_b)), _add(start, _mul(size, n_a))]
        else:                                                   # an outside corner: a cap that follows both surfaces and rounds the edge
            section = [start, _add(start, _mul(-size, n_b)), _add(_add(start, _mul(0.6 * size, n_a)), _mul(-0.2 * size, n_b)),
                       _add(start, _add(_mul(0.6 * size, n_a), _mul(0.6 * size, n_b))),
                       _add(_add(start, _mul(0.6 * size, n_b)), _mul(-0.2 * size, n_a)), _add(start, _mul(-size, n_a))]
    else:
        return None
    return _prism_polygon(section, start, end)


def _wire_of(face):
    from OCP.BRepTools import BRepTools
    return BRepTools.OuterWire_s(face)


def _inside(face, point):
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    return BRepClass_FaceClassifier(face, gp_Pnt(*point), 1e-6).State() == TopAbs_IN


def _wall_face(shape, end_face, point):
    """The face of `shape` other than `end_face` that passes through `point`."""
    best, nearest = None, 1e9
    for face in _faces(shape):
        if face.IsSame(end_face):
            continue
        d = _distance(point, face)
        if d < nearest:
            best, nearest = face, d
    if best is None or nearest > 1e-4:
        raise ValueError('The contact edge has no wall face to run the weld up')
    return best


def _volume(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(shape, props)
    return props.Mass()


def _pair_key(s):
    from mtstudio.kernel.geometry_kernel import _canonical
    return _canonical({'a': s['a'], 'b': s['b'], 'size': s['size'], 'avoid': s.get('avoid') or []})


@lru_cache(maxsize=512)
def _beads_cached(key):
    """Every bead between one pair of solids, each with its seam (beads_and_seams). A model welds each pair once per bead (`index` 0, 1, 2...), and finding the contacts is
    the slow part (a folding scooter's 28 welds took 16 s of every rebuild), so the beads are found once per pair and shared: shapes
    are never changed after they are made."""
    from mtstudio.kernel import weld_prefetch
    _SEARCHED.add(key)
    found = weld_prefetch.take(key)          # searched by a worker while the loop of welds ran (weld_prefetch)
    if found is not None:
        return found
    from mtstudio.kernel.geometry_kernel import build_shape
    s = json.loads(key)
    return beads_and_seams(build_shape(s['a']), build_shape(s['b']), s['size'], [build_shape(x) for x in s['avoid']])


_SEARCHED = set()     # pair keys this process has searched or is searching (weld_prefetch.submit skips them)


def searched(key):
    return key in _SEARCHED


def find_beads(a, b, size, avoid=()):
    """Every valid bead between shapes a and b: the contact search itself (here, or in a native worker: weld_prefetch)."""
    return tuple(bead for bead, _ in beads_and_seams(a, b, size, avoid))


def beads_and_seams(a, b, size, avoid=()):
    """((bead, the points of the seam it runs along), ...) for every valid bead between shapes a and b."""
    seams = []
    found = contact_beads(a, b, size, avoid, seams) or curved_beads(a, b, size, avoid, seams)
    return tuple((_valid(bead), [[round(c, 7) for c in p] for p in seam]) for bead, seam in zip(found, seams, strict=True) if _valid(bead) is not None)


def _valid(shape):
    """The bead as a valid solid (repaired by ShapeFix when it can be), or None: a bead that is not a valid solid is left out rather than
    failing the whole weld (RoadBike build: a slotted stay's seam on a dropout gave one twisted run among good ones)."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    if BRepCheck_Analyzer(shape).IsValid():
        return shape
    from OCP.ShapeFix import ShapeFix_Shape
    fix = ShapeFix_Shape(shape)
    fix.Perform()
    fixed = fix.Shape()
    return fixed if BRepCheck_Analyzer(fixed).IsValid() and _volume(fixed) > 0 else None


@lru_cache(maxsize=512)
def _bead_seams(key):
    """The seam of each bead of a pair (their count is the length), also kept on disk with the built solids, so a model whose welds
    were built by an earlier run of the server needs no contact search at all."""
    from mtstudio.kernel.geometry_kernel import _solid_store
    stored = _solid_store().get('contact|' + key)
    if stored is not None:
        return tuple(stored)
    seams = tuple(seam for _, seam in _beads_cached(key))
    _solid_store().put_later('contact|' + key, list(seams))
    return seams


NO_CONTACT = ('The two solids share no contact with a free edge to weld: they must touch face to face (one standing on the other), '
              'or one must end on the surface of the other (a tube coped onto a tube)')


def weld_at_contact(raw):
    """The `weldAtContact` operation: bead number `index` (a free contact edge) between solid A and solid B, and how many beads there are."""
    from mtstudio.kernel.geometry_kernel import _num, native_solid, op_assign_material, spec_of
    from mtstudio.kernel.geometry_frame import _mm
    size = _num(raw['size'], 'size', positive=True)
    index = int(_num(raw.get('index', 0), 'index', nonnegative=True))
    avoid = [spec_of(x) for x in (raw.get('avoid') or [])]
    spec = {'op': 'contact_weld', 'a': spec_of(raw['solidA']), 'b': spec_of(raw['solidB']), 'size': size, 'index': index, 'avoid': avoid}
    seams = _bead_seams(_pair_key(spec))
    if not seams:
        raise ValueError(NO_CONTACT)
    if index >= len(seams):
        raise ValueError(f'The contact has {len(seams)} free edge(s): index runs from 0 to {len(seams) - 1}')
    solid = native_solid(spec)
    run = sum(math.dist(p, q) for p, q in zip(seams[index], seams[index][1:]))
    solid['weld_seam'] = [seams[index]]
    solid['properties'] = {'Weld size': f'{_mm(size)} mm', 'Weld length': f'{run * 1000:.1f} mm',
                           'Process': str(raw.get('process') or 'MAG').strip() or 'MAG'}
    material = str(raw.get('material') or '').strip()
    bead = op_assign_material({'solid': solid, 'material': material}) if material else solid
    return {'solid': bead, 'count': len(seams)}


def make_contact_weld(s):
    return _beads_cached(_pair_key(s))[s['index']][0]


CLEAR_SECTIONS = 24        # sections of a bead whose inside points are checked before the exact boolean


def _clear_inside(sections, parts):
    """Whether no part holds either of two points inside the bead's triangular sections (the middle of each, and halfway from it to the
    root, the corner between the two parts), on up to CLEAR_SECTIONS of them spread along the bead. A part that filled the corner would hold
    them. Points toward the leg tips are not used: on a tube a straight leg dips a little into the curved surface (0.7% of a RoadBike bead,
    under the 5% that counts), which sent that bead to the exact booleans for 2.7 s. Classifying about a
    hundred points takes milliseconds; the exact booleans of `_obstructed` were 32 of the 39 s of RoadBike's frame welds and found every
    bead clear."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_OUT
    from OCP.gp import gp_Pnt
    step = max(1, len(sections) // CLEAR_SECTIONS)
    points = []
    for triangle in sections[::step]:
        middle = [sum(corner[i] for corner in triangle) / 3 for i in range(3)]
        points.append(middle)
        points.append([(middle[i] + triangle[0][i]) / 2 for i in range(3)])         # sections are [root, leg tip, leg tip]
    for part in parts:
        classifier = BRepClass3d_SolidClassifier(part)
        for point in points:
            classifier.Perform(gp_Pnt(*point), 1e-7)
            if classifier.State() != TopAbs_OUT:
                return False
    return True


def _obstructed(bead, a, b, avoid=(), sections=None):
    """Whether more than 5% of the bead lies inside a, b or a solid in `avoid`. With the bead's sections, a bead none of whose inside points
    is in a part is clear at once; any other, and every straight bead, is measured with the exact booleans (until 2026-12-13 a straight bead 39%
    inside the tube beside it was kept: FoldingScooter's neck gusset)."""
    whole = _volume(bead)
    if whole <= 0:
        return True
    if sections and len(sections) > 2 and _clear_inside(sections, (a, b, *avoid)):   # a straight bead has one section, at its start: too little to judge by, and its boolean is quick
        return False
    return _cut_volume(bead, (a, b, *avoid)) > 0.05 * whole


def _cut_volume(bead, parts):
    """The volume of the bead inside the parts, by exact booleans (about 1.5 s for a bead on a tube)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    cut = 0.0
    for part in parts:
        common = tuned_boolean(BRepAlgoAPI_Common, bead, part)
        if common.IsDone() and not common.Shape().IsNull():
            cut += _volume(common.Shape())
    return cut
