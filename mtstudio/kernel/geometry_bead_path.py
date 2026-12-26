"""Fillet weld beads that follow a joint: runs laid end to end become one bead through a bend, and square ends are cut to fit.

A run is one straight or circular piece of seam with the triangular section of a fillet: the seam itself (the root), a leg along the plate
and a leg up the wall. Three things are done to the runs geometry_contact_weld finds, before they become solids:

- where two straight runs meet, both are cut on the plane that halves the corner (a mitre), so they neither overlap nor leave a notch;
- a turn of up to FOLLOW degrees, or a straight run that carries on into an arc, is a bend: the two are one bead. A sharper corner
  (the corner of a square post) keeps one bead for each side, with the mitre between them;
- a free end is cut back along the edge of the part it lies on, so a bead on a gusset does not stick out past the gusset's sloping edge.

The solids are sewn from their own few faces, with no booleans: a bead costs well under a millisecond a run.
"""
from __future__ import annotations

import math
from collections import defaultdict

from mtstudio.kernel.geometry_contact_weld import _add, _cross, _distance, _dot, _inside, _mul, _plane_of, _sub, _unit, _volume

FOLLOW = 50.0              # degrees: the sharpest turn one bead follows (a 90 degree bend drawn in two facets turns 45 at each)
SAME = 1e-6                # metres: two leg tips this close are one point


class Run:
    """One piece of seam from `start` to `end`: `out` is the leg direction along the plate and `up` the one up the wall, at each end. For
    an arc, `centre`, `axis` and `angle` turn the start into the end. `cut` holds how far each leg tip is moved along the seam at each end
    (out of the run is positive): {(end, 'out' or 'up'): metres}."""

    def __init__(self, start, end, size, out, up, wall=None, plate=None, standing=None, base=None, arc=None):
        self.points, self.size, self.arc = (list(start), list(end)), size, arc
        self.wall, self.plate, self.standing, self.base = wall, plate, standing, base      # the two faces, and the parts they are on
        self.cut = {}
        if arc:
            self.legs = ({'out': out, 'up': up}, {'out': self.turned(out, 1.0), 'up': up})
        else:
            self.legs = ({'out': out, 'up': up},) * 2

    def turned(self, direction, share):
        """`direction` turned about the arc's axis by a share of its angle."""
        _, axis, angle = self.arc
        c, s = math.cos(angle * share), math.sin(angle * share)
        return _add(_add(_mul(c, direction), _mul(s, _cross(axis, direction))), _mul((1 - c) * _dot(axis, direction), axis))

    def outward(self, end):
        """The direction the seam leaves the run at this end."""
        if self.arc:
            centre, axis, angle = self.arc
            along = _unit(_mul(math.copysign(1.0, angle), _cross(axis, _sub(self.points[end], centre))))
        else:
            along = _unit(_sub(self.points[1], self.points[0]))
        return along if end else _mul(-1.0, along)

    def section(self, end):
        """[root, tip on the plate, tip on the wall] at one end, with its cuts."""
        p, along = self.points[end], self.outward(end)
        return [p] + [_add(_add(p, _mul(self.size, self.legs[end][leg])), _mul(self.cut.get((end, leg), 0.0), along)) for leg in ('out', 'up')]

    def length(self):
        return math.dist(*self.points)

    def fits(self):
        """Whether the cuts leave some of the run at both leg tips."""
        return all(self.length() + self.cut.get((0, leg), 0.0) + self.cut.get((1, leg), 0.0) > SAME * 10 for leg in ('out', 'up'))


def _mitre(a, end_a, b, end_b):
    """Cut two runs that share a point on the plane halving their corner. The turn between them in degrees, or None when their sections do
    not meet on that plane (a run in another kind of corner): both then stay as they were."""
    along_a, along_b = a.outward(end_a), b.outward(end_b)
    turn = math.degrees(math.acos(max(-1.0, min(1.0, -_dot(along_a, along_b)))))
    if turn > 120.0:
        return None
    normal = _unit(_sub(along_a, along_b))
    kept = dict(a.cut), dict(b.cut)
    for run, end, along in ((a, end_a, along_a), (b, end_b, along_b)):
        for leg in ('out', 'up'):
            shift = -run.size * _dot(run.legs[end][leg], normal) / _dot(along, normal)
            if run.arc and abs(shift) > SAME:
                a.cut, b.cut = kept
                return None                     # an arc has only its own square end to offer
            run.cut[(end, leg)] = shift
    if any(math.dist(p, q) > SAME for p, q in zip(a.section(end_a), b.section(end_b))) or not a.fits() or not b.fits():
        a.cut, b.cut = kept
        return None
    return turn


def trim(run, end):
    """Cut a free end back to the edge of the wall, and of the plate, when a leg tip there hangs in the air."""
    if run.arc:
        return
    along, whole = run.outward(end), run.length()
    for leg, face, part in (('up', run.wall, run.standing), ('out', run.plate, run.base)):
        if face is None or part is None or _plane_of(face) is None:
            continue
        tip = _add(run.points[end], _mul(run.size, run.legs[end][leg]))
        if _distance(tip, part) < 2e-5:
            continue
        def on(back):
            return _inside(face, _add(tip, _mul(-back, along)))
        steps = [whole * k / 24 for k in range(1, 24)]
        first = next((k for k, back in enumerate(steps) if on(back)), None)
        if first is None:
            continue                            # the face is lower than the leg all along: nothing to cut back to
        low, high = steps[first - 1] if first else 0.0, steps[first]
        for _ in range(16):
            middle = (low + high) / 2
            low, high = (low, middle) if on(middle) else (middle, high)
        kept = dict(run.cut)
        run.cut[(end, leg)] = -high
        if not run.fits():
            run.cut = kept


def _ends_meeting(runs):
    """{(run, end): (run, end)} for the ends that meet exactly one other end."""
    places = defaultdict(list)
    ends = [(i, end) for i in range(len(runs)) for end in (0, 1)]
    for i, end in ends:
        near = [(j, other) for j, other in ends if (j, other) != (i, end) and math.dist(runs[i].points[end], runs[j].points[other]) < 1e-5]
        places[(i, end)] = near
    return {here: near[0] for here, near in places.items() if len(near) == 1 and near[0][0] != here[0]}


def join(runs):
    """The runs as chains, each to be one bead: [[(run index, whether it is walked start to end)]], in the order of their first run. The
    ends are mitred and trimmed on the way."""
    meets, follows = _ends_meeting(runs), {}
    for here, there in meets.items():
        if here < there:
            turn = _mitre(runs[here[0]], here[1], runs[there[0]], there[1])
            if turn is None:
                continue
            follows[here], follows[there] = (there, turn <= FOLLOW), (here, turn <= FOLLOW)
    for i, run in enumerate(runs):
        for end in (0, 1):
            if (i, end) not in follows:
                trim(run, end)
    links, left, chains = {here: there for here, (there, bend) in follows.items() if bend}, set(range(len(runs))), []
    for i in range(len(runs)):
        if i not in left:
            continue
        at, end, seen = i, 0, {i}
        while (at, end) in links and links[(at, end)][0] not in seen:      # back to where the chain begins (once round a closed one)
            at, met = links[(at, end)]
            seen.add(at)
            end = 1 - met
        chain, leave = [], 1 - end
        while at in left:
            left.discard(at)
            chain.append((at, leave == 1))
            if (at, leave) not in links:
                break
            at, met = links[(at, leave)]
            leave = 1 - met
        chains.append(chain)
    return chains


def seam_of(runs, chain):
    """The points of a chain's seam from one end to the other: the corners of straight runs, and an arc every 3 degrees."""
    points = []
    for index, forward in chain:
        run = runs[index]
        if run.arc:
            centre, _, angle = run.arc
            steps, spoke = max(2, math.ceil(abs(math.degrees(angle)) / 3)), _sub(run.points[0], run.arc[0])
            piece = [_add(centre, run.turned(spoke, k / steps)) for k in range(steps + 1)]
        else:
            piece = list(run.points)
        piece = piece if forward else piece[::-1]
        points += piece[1:] if points else piece
    return points


def _face(points):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Pnt
    polygon = BRepBuilderAPI_MakePolygon()
    for p in points:
        polygon.Add(gp_Pnt(*p))
    polygon.Close()
    return BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face()


def _turned(shape, arc):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    centre, axis, angle = arc
    direction = axis if angle > 0 else _mul(-1.0, axis)
    return BRepPrimAPI_MakeRevol(shape, gp_Ax1(gp_Pnt(*centre), gp_Dir(*direction)), abs(angle)).Shape()


def _sides(run):
    """The three long faces of a run."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.gp import gp_Pnt
    first, last = run.section(0), run.section(1)
    pairs = ((0, 1), (1, 2), (2, 0))
    if run.arc:
        return [_turned(BRepBuilderAPI_MakeEdge(gp_Pnt(*first[i]), gp_Pnt(*first[j])).Edge(), run.arc) for i, j in pairs]
    return [_face([first[i], first[j], last[j], last[i]]) for i, j in pairs]


SMOOTH = 25.0       # degrees a leg may turn between two stations of a smooth stretch of bead: more is a corner, which a curve would round off


def _curves(sections, closed):
    """The three long edges of a smooth stretch of bead (its corner and two leg tips), as curves over 0 to 1 at the same places, and the
    place of the middle station. None when Open CASCADE cannot lay them."""
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import harray1_pnt, harray1_real
    at = [0.0]
    for here, there in zip(sections, sections[1:] + (sections[:1] if closed else [])):
        at.append(at[-1] + math.dist(here[0], there[0]))
    if min(b - a for a, b in zip(at, at[1:])) < 1e-9:
        return None
    places, curves = harray1_real(1, len(at)), []
    for k, value in enumerate(at):
        places.SetValue(k + 1, value / at[-1])
    for corner in range(3):
        points = harray1_pnt(1, len(sections))
        for k, section in enumerate(sections):
            points.SetValue(k + 1, gp_Pnt(*section[corner]))
        fit = GeomAPI_Interpolate(points, places, closed, 1e-9)
        fit.Perform()
        if not fit.IsDone():
            return None
        curves.append(fit.Curve())
    return curves, at[len(sections) // 2] / at[-1]


def _turn(here, there):
    """The most a leg turns from one section to the next, in degrees."""
    cosine = min(_dot(_unit(_sub(here[tip], here[0])), _unit(_sub(there[tip], there[0]))) for tip in (1, 2))
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def through(sections, closed):
    """One smooth bead through triangular sections (the corner and the two leg tips at each station; the last is not the first again when
    `closed`), or None when Open CASCADE does not close it. A stretch without a corner in it has one face on each side (two when it closes
    on itself), so a round weld is drawn as one bead: a prism for each short run, fused, came to 1218 faces on the FoldingScooter's neck,
    and the edge lines between them hid its colour (2026-12-23)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepFill import BRepFill
    count = len(sections)
    if count < 5:
        return None
    corners = [k for k in range(count if closed else count - 1) if _turn(sections[k], sections[(k + 1) % count]) > SMOOTH]
    if closed and corners:            # begin at a corner: the stretches then run from one to the next
        first = corners[0] + 1
        sections = sections[first:] + sections[:first]
        sections, corners = sections + sections[:1], sorted((k - first) % count for k in corners)
    ring = closed and not corners
    stretches, begin = [], 0
    for k in corners:                 # up to the corner, then across it
        stretches += [(begin, k)] if k > begin else []
        stretches.append((k, k + 1))
        begin = k + 1
    if begin < len(sections) - 1:
        stretches.append((begin, len(sections) - 1))
    faces = []
    for low, high in stretches:
        laid = _curves(sections[low:high + 1], ring)
        if laid is None:
            return None
        curves, middle = laid
        for start, end in ((0.0, middle), (middle, 1.0)) if ring else ((0.0, 1.0),):
            edges = [BRepBuilderAPI_MakeEdge(curve, start, end).Edge() for curve in curves]
            faces += [BRepFill.Face_s(edges[i], edges[j]) for i, j in ((0, 1), (1, 2), (2, 0))]
    if not closed:
        faces += [_face(sections[0]), _face(sections[-1])]
    return _closed(faces)


def solid(runs, chain):
    """One bead through the runs of a chain, or None when Open CASCADE does not close it."""
    only = runs[chain[0][0]]
    if len(chain) == 1 and only.arc and abs(abs(only.arc[2]) - 2 * math.pi) < 1e-9:      # right round a tube
        return _turned(_face(only.section(0)), only.arc)
    (first, forward), (last, onward) = chain[0], chain[-1]
    begin, finish = runs[first].section(0 if forward else 1), runs[last].section(1 if onward else 0)
    faces = [face for index, _ in chain for face in _sides(runs[index])]
    if any(math.dist(p, q) > SAME for p, q in zip(begin, finish)):                       # open: an end face each side
        faces += [_face(begin), _face(finish)]
    return _closed(faces)


def _closed(faces):
    """The solid these faces enclose, or None when they leave a gap or it is not a valid one."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_shell
    sewing = BRepBuilderAPI_Sewing(2 * SAME)
    for face in faces:
        sewing.Add(face)
    sewing.Perform()
    shells = TopExp_Explorer(sewing.SewedShape(), TopAbs_SHELL)
    if not shells.More() or sewing.NbFreeEdges() > 0:
        return None
    made = BRepBuilderAPI_MakeSolid(occ_shell(shells.Current())).Solid()
    if _volume(made) < 0:
        made = made.Reversed()
    return made if BRepCheck_Analyzer(made).IsValid() and _volume(made) > 0 else None
