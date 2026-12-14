"""Weld bead and Intermittent weld at faces: the seam edge clicked instead of (or as well as) the two faces, and the stretches of the seam
that other bodies stand in (a gusset in the corner), where the welder stops (tool guide audit leftovers, 2026-11-23)."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_extrusion import TOLERANCE

STOP_REACH = 0.02          # alwaysStop: how far into the corner (legs, metres) a body must stand to stop the bead
SHORTEST_RUN = 0.001       # a free stretch shorter than 1 mm between two obstacles is not welded


def _add(*vectors):
    return [sum(c) for c in zip(*vectors)]


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _mul(k, v):
    return [k * x for x in v]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(v):
    length = math.sqrt(_dot(v, v))
    return [x / length for x in v]


def _shape(solid):
    from mtstudio.kernel.geometry_kernel import build_shape, spec_of
    return build_shape(spec_of(solid))


def _volume(shape):
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(shape, props)
    return props.Mass()


def _inside(shape, point):
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    return BRepClass3d_SolidClassifier(shape, gp_Pnt(*point), 1e-7).State() == TopAbs_IN


# ---------------------------------------------------------------- the clicked seam edge

def _clicked_edge(shape, point, facing):
    """The straight edge of `shape` nearest the click, its two ends and how far the click is from it; None when the body has no straight edge."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _select_edges
    try:
        edges = _select_edges(shape, 'straight', [point], facing)
    except ValueError:
        return None
    if len(edges) != 1:
        return None
    curve = BRepAdaptor_Curve(edges[0])
    ends = [curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())]
    gap = BRepExtrema_DistShapeShape(edges[0], BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex())
    return edges[0], [[p.X(), p.Y(), p.Z()] for p in ends], gap.Value() if gap.IsDone() else float('inf')


def seam_edge(raw):
    """The seam edge clicked (`seam`, a point on a straight edge of `solid` or of `other`): the edge, its two ends, the shape it is on and
    which body that is ('solid' or 'other')."""
    from mtstudio.kernel.geometry_kernel import _facing_of, _point
    point = list(_point(raw['seam'], 'seam'))
    facing = _facing_of([raw['seam']])
    found = []
    for name in ('solid', 'other'):
        if raw.get(name):
            shape = _shape(raw[name])
            hit = _clicked_edge(shape, point, facing)
            if hit:
                found.append((hit[2], name, shape, hit[0], hit[1]))
    if not found:
        raise ValueError('seam: click a straight edge, the corner line where the two parts meet (a curved edge cannot be welded with this tool)')
    gap, name, shape, edge, ends = min(found, key=lambda row: row[0])
    if gap > 0.002:
        raise ValueError(f'seam: the click is {gap * 1000:.1f} mm from the nearest straight edge: click on the edge where the two parts meet')
    if math.dist(*ends) <= TOLERANCE:
        raise ValueError('seam: that edge has no length')
    return edge, ends, shape, name, point


def _edge_faces(shape, edge):
    """The faces of `shape` either side of `edge`."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import occ_face, shape_ancestor_map
    owners = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, owners)
    if not owners.Contains(edge):
        return []
    faces, seen = [], []
    for item in owners.FindFromKey(edge):
        face = occ_face(item)
        if any(face.IsSame(other) for other in seen):
            continue
        seen.append(face)
        faces.append(face)
    return faces


def seam_legs(raw, edge, ends, shape, body, size, click):
    """The two leg directions of a bead along a clicked seam edge when no faces are clicked: along the faces either side of it. An inside
    corner of one body (a column fused to its plate) has its faces as the legs. An outside edge of one part (the foot of a column standing on a
    separate plate) has a leg up its side face and the other out along the face it stands on, onto the part beside it: `other` (or a body in
    `avoid`) has to be there, and the bead must not lie inside it. Both are tested where the edge was clicked."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_OUT
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _face_normal
    start, end = ends
    direction = _unit(_sub(end, start))
    length = math.dist(start, end)
    middle = _add(start, _mul(min(max(_dot(_sub(click, start), direction), 0.1 * length), 0.9 * length), direction))   # the click, on the edge
    sides = []
    for face in _edge_faces(shape, edge):
        normal = _face_normal(face)
        if normal is None:
            raise ValueError('seam: a face beside that edge is curved; click the two flat faces the weld joins instead')
        into = _unit(_cross(list(normal), direction))
        probe = _add(middle, _mul(1e-4, into))
        if BRepClass_FaceClassifier(face, gp_Pnt(*probe), 1e-7).State() == TopAbs_OUT:
            into = _mul(-1.0, into)
        sides.append((list(normal), into))
    if len(sides) != 2:
        raise ValueError('seam: that edge does not lie between two faces of the part: click the two faces the weld joins instead')
    (n_1, d_1), (n_2, d_2) = sides
    if abs(_dot(d_1, d_2)) > 0.999:
        raise ValueError('seam: the faces either side of that edge are flat to each other: there is no corner to weld there')
    eps = min(1e-4, size / 10)
    if not _inside(shape, _add(middle, _mul(eps, _add(d_1, d_2)))):
        return d_1, d_2      # an inside corner of the body: the legs run along its two faces
    names = [n for n in ('solid', 'other') if n != body and raw.get(n)]
    beside = [_shape(raw[n]) for n in names] + [_shape(x) for x in (raw.get('avoid') or []) if isinstance(x, dict)]
    good = []
    for (_, d_up), (n_foot, d_foot) in (((n_1, d_1), (n_2, d_2)), ((n_2, d_2), (n_1, d_1))):
        out = _mul(-1.0, d_foot)          # past the edge, in the plane of the face the part stands on
        centre = _add(middle, _mul(size / 3, _add(d_up, out)))
        under = _add(middle, _mul(eps, _add(out, n_foot)))
        support = [s for s in beside if _inside(s, under)]
        if support and not any(_inside(s, centre) for s in [shape, *support]):
            good.append((d_up, out))
    if len(good) != 1:
        raise ValueError('seam: that edge is an outside edge of one part, and the part it stands on is not found beside it: set other to that '
                         'part (or click the two faces the weld joins as well)')
    return good[0]


def seam_run(raw, size, faces=None):
    """The bead's start, end and legs when `seam` is clicked. With the two faces clicked as well (`faces`: start, end, leg A, leg B of the seam
    they make) the legs are the faces' and the run is the clicked edge laid on their corner line, which must lie along it; without them the
    legs come from the faces either side of the edge (seam_legs)."""
    edge, ends, shape, body, click = seam_edge(raw)
    if faces is None:
        leg_a, leg_b = seam_legs(raw, edge, ends, shape, body, size, click)
        return ends[0], ends[1], leg_a, leg_b
    on, far, leg_a, leg_b = faces
    direction = _unit(_sub(far, on))
    gap_limit = max(size, 0.001)
    along = []
    for p in ends:
        t = _dot(_sub(p, on), direction)
        foot = _add(on, _mul(t, direction))
        if math.dist(p, foot) > gap_limit:
            raise ValueError(f'seam: the edge clicked is {math.dist(p, foot) * 1000:.1f} mm from the corner where the two faces meet: '
                             'click the edge along that corner, or leave seam empty for the whole seam')
        along.append(t)
    low, high = min(along), max(along)
    if high - low <= TOLERANCE:
        raise ValueError('seam: the edge clicked runs across the corner the faces make, not along it')
    return _add(on, _mul(low, direction)), _add(on, _mul(high, direction)), leg_a, leg_b


# ---------------------------------------------------------------- the bodies the welder stops at

def _along_range(shape, origin, direction):
    """How far along `direction` from `origin` a shape reaches, both ways: from its vertices and points along its edges."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    values, explorer = [], TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
        first, last = curve.FirstParameter(), curve.LastParameter()
        for i in range(17):
            p = curve.Value(first + (last - first) * i / 16)
            values.append(_dot(_sub([p.X(), p.Y(), p.Z()], origin), direction))
        explorer.Next()
    return (min(values), max(values)) if values else None


def _boxes_meet(a, b, margin=1e-6):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    boxes = []
    for shape in (a, b):
        box = Bnd_Box()
        BRepBndLib.Add_s(shape, box)
        box.Enlarge(margin)
        boxes.append(box)
    return not boxes[0].IsOut(boxes[1])


def _common_volume(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    if not _boxes_meet(a, b):
        return 0.0, None
    common = tuned_boolean(BRepAlgoAPI_Common, a, b)
    if not common.IsDone() or common.Shape().IsNull():
        return 0.0, None
    return _volume(common.Shape()), common.Shape()


def blocked_runs(raw, start, end, leg_a, leg_b, size):
    """The stretches of the seam (distances from `start`, in metres) that a body in `avoid` stands in: where the full bead would cut into it
    (a gusset in the corner). A body that shares volume with the welded parts themselves is an earlier state of one of them, not something in
    the way, and another weld bead does not stop a weld: both are passed over. A gusset whose clip leaves room for the bead stops nothing."""
    from mtstudio.kernel.geometry_frame import _make_weld
    avoid = [x for x in (raw.get('avoid') or []) if isinstance(x, dict) and 'Weld size' not in (x.get('properties') or {})]
    if not avoid:
        return []
    # alwaysStop: the corner is tested with a wider bead (legs STOP_REACH or 4 x size), so a gusset whose clip leaves room for the real
    # bead still stops it; the real bead is then left out where the gusset stands
    probe = max(4 * size, STOP_REACH) if raw.get('alwaysStop') else size
    bead = _make_weld({'start': list(start), 'end': list(end), 'a': list(leg_a), 'b': list(leg_b), 'size': probe})
    length = math.dist(start, end)
    whole = 0.5 * probe * probe * length
    welded = [_shape(raw[n]) for n in ('solid', 'other') if raw.get(n)]
    direction = _unit(_sub(end, start))
    runs = []
    for item in avoid:
        shape = _shape(item)
        cut, common = _common_volume(bead, shape)
        if cut <= max(1e-6 * whole, 1e-12) or common is None:
            continue
        if any(_common_volume(shape, part)[0] > 1e-9 for part in welded):
            continue
        reach = _along_range(common, list(start), direction)
        if reach:
            runs.append((max(0.0, reach[0]), min(length, reach[1])))
    return sorted(runs)


def free_runs(low, high, blocked, shortest=SHORTEST_RUN):
    """[low, high] less the blocked stretches: the pieces left, each at least `shortest` long."""
    pieces, at = [], low
    for b_low, b_high in sorted(blocked):
        if b_high <= at or b_low >= high:
            continue
        if b_low - at >= shortest:
            pieces.append((at, b_low))
        at = max(at, b_high)
    if high - at >= shortest:
        pieces.append((at, high))
    return pieces
