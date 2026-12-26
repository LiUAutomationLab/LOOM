"""The 3D curves a designer starts a surface from (surfacing audit gaps 9 and 11): the curve two drawings show from two sides, the curve that joins two others smoothly, and
the line along a skin where it leans by a given angle, which is where a mould parts."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_surface_recipes import curve_wire, kind

GRID = 48      # cells each way over a face when a line on it is looked for


def _tuple(p):
    return (p.X(), p.Y(), p.Z())


def _edges(shape):
    from mtstudio.kernel.geometry_section_curves import _edges as edges
    return edges(shape)


def _compound(edges):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for edge in edges:
        builder.Add(out, edge)
    return out


def _result(edges, name, what):
    from mtstudio.kernel.geometry_section_curves import curve_result
    made = curve_result(_compound(edges), what)
    made['curve']['kind'] = name
    return made


# ---------------------------------------------------------------- one curve from two views
def _view(wire, plane, name):
    """The direction a flat drawing is looked at along: its plane's, or that of the plane it lies in."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    import numpy as np
    if plane:
        n = np.array([float(c) for c in plane['normal']])
        return n / np.linalg.norm(n)
    curve = BRepAdaptor_CompCurve(wire)
    a, b = curve.FirstParameter(), curve.LastParameter()
    points = np.array([_tuple(curve.Value(a + (b - a) * k / 40)) for k in range(41)])
    _, sizes, ways = np.linalg.svd(points - points.mean(axis=0))
    if sizes[1] < 1e-6 * sizes[0]:
        raise ValueError(f'{name} is a straight line, which lies in many planes: give its plane as well')
    if sizes[2] > 1e-4 * sizes[0]:
        raise ValueError(f'{name} is not flat: each view is a curve drawn on one plane')
    return ways[2]


def op_two_view_curve(raw):
    """The 3D curve that looks like one drawing from its side and like the other from its own: where the two drawings, each carried straight out of its plane, cross."""
    import numpy as np
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_construct import curve_wire as value_wire
    from mtstudio.kernel.geometry_section_curves import _section
    wires = [value_wire(raw['first']), value_wire(raw['second'])]
    ways = [_view(wires[0], raw.get('firstPlane'), 'first'), _view(wires[1], raw.get('secondPlane'), 'second')]
    if abs(float(np.dot(*ways))) > 0.95:
        raise ValueError('The two views look the same way: draw the curve from two sides, such as the front and the top')
    box = Bnd_Box()
    for wire in wires:
        BRepBndLib.Add_s(wire, box)
    reach = math.sqrt(box.SquareExtent()) * 1.1
    sheets = []
    for wire, way in zip(wires, ways):
        back = gp_Trsf()
        back.SetTranslation(gp_Vec(*(-reach * float(c) for c in way)))
        sheets.append(BRepPrimAPI_MakePrism(BRepBuilderAPI_Transform(wire, back, True).Shape(), gp_Vec(*(2 * reach * float(c) for c in way))).Shape())
    made = _result(_edges(_section(*sheets)), 'two view curve', 'The two views have no place in common: they must cover the same length of the shape')
    if made['loops'] > 1:
        made['curve']['warnings'] = [f'The two views agree on {made["loops"]} separate curves; this is the longest. A view that turns back on itself shows one place twice: split it there.']
    return made


# ---------------------------------------------------------------- a curve that joins two others
def _end_jet(wire, at_end, order):
    """Position and derivatives by length at one end of a curve, pointing out of it."""
    import numpy as np
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.gp import gp_Pnt, gp_Vec
    curve = BRepAdaptor_CompCurve(wire)
    p, d1, d2, d3 = gp_Pnt(), gp_Vec(), gp_Vec(), gp_Vec()
    curve.D3(curve.LastParameter() if at_end else curve.FirstParameter(), p, d1, d2, d3)
    sign = 1 if at_end else -1
    a, b, c = sign * np.array(d1.Coord()), np.array(d2.Coord()), sign * np.array(d3.Coord())
    s1 = np.linalg.norm(a)
    if s1 < 1e-12:
        raise ValueError('A curve has no direction at that end')
    t = a / s1
    s2 = b @ t
    s3 = (b @ b + a @ c - s2 * s2) / s1
    bend = (b - s2 * t) / s1 ** 2
    return [np.array(_tuple(p)), t, bend, (c - 3 * s1 * s2 * bend - s3 * t) / s1 ** 3][:order + 1]


ENDS = ('nearest', 'start', 'end')


def op_blend_curve(raw):
    """A curve from an end of one curve to an end of another that leaves and arrives along them: G0 straight, G1 tangent, G2 the same curvature, G3 its change as well."""
    import numpy as np
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.Geom import Geom_BezierCurve
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_construct import curve_wire as value_wire
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_surface_hermite import _end_poles
    from mtstudio.kernel.geometry_surface_recipes import arrays
    word = str(raw.get('continuity') or 'G2').strip().upper()
    if word not in ('G0', 'G1', 'G2', 'G3'):
        raise ValueError('continuity must be one of: G0, G1, G2, G3')
    order = int(word[1])
    ends = [str(raw.get(key) or 'nearest').strip().lower() for key in ('firstEnd', 'secondEnd')]
    for end in ends:
        if end not in ENDS:
            raise ValueError(f"Which end must be one of: {', '.join(ENDS)}")
    wires = [value_wire(raw['first']), value_wire(raw['second'])]
    best = None
    for a in (False, True):
        for b in (False, True):
            if any(end != 'nearest' and (end == 'end') != side for end, side in zip(ends, (a, b))):
                continue
            one, two = _end_jet(wires[0], a, order), _end_jet(wires[1], b, order)
            gap = float(np.linalg.norm(one[0] - two[0]))
            if best is None or gap < best[0]:
                best = (gap, one, two)
    gap, one, two = best
    if gap < 1e-7:
        raise ValueError('The two ends touch already: there is nothing to join (Join curves makes them one)')
    pull = [_num(raw.get(key) or 1.0, key, positive=True) for key in ('firstPull', 'secondPull')]
    degree = 2 * order + 1
    jets = [[jet * (gap * p) ** k for k, jet in enumerate(side)] for side, p in zip((one, two), pull)]
    poles = [*_end_poles(jets[0], degree), *_end_poles(jets[1], degree)[::-1]]
    *_, Points, _ = arrays()
    row = Points(1, len(poles))
    for k, pole in enumerate(poles, start=1):
        row.SetValue(k, gp_Pnt(*(float(c) for c in pole)))
    return {'curve': _result([BRepBuilderAPI_MakeEdge(Geom_BezierCurve(row)).Edge()], 'blend curve', 'The curve could not be made')['curve']}


# ---------------------------------------------------------------- the line where a skin leans by an angle
def _lean(face, way, angle):
    """How much more than `angle` a face leans toward `way` at (u, v), as a function; None where it has no normal."""
    from mtstudio.kernel.geometry_wall import _props
    want = math.sin(math.radians(angle))

    def value(u, v):
        _, normal, _ = _props(face, u, v)
        return None if normal is None else sum(a * b for a, b in zip(normal, way)) - want
    return value


def _lines_on(face, way, angle, GRID=GRID):
    """Runs of points on a face where it leans by exactly the angle: the zero line of `_lean` over a grid, each crossing found to the last digit."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_OUT
    from OCP.gp import gp_Pnt2d
    lean = _lean(face, way, angle)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    coarse = [lean(u0 + (u1 - u0) * i / 6, v0 + (v1 - v0) * j / 6) for i in range(7) for j in range(7)]
    coarse = [value for value in coarse if value is not None]
    if not coarse or min(coarse) * max(coarse) > 0 and min(abs(value) for value in coarse) > 0.25 * (max(coarse) - min(coarse)) + 1e-6:
        return []      # well clear of it all over
    us, vs = [u0 + (u1 - u0) * k / GRID for k in range(GRID + 1)], [v0 + (v1 - v0) * k / GRID for k in range(GRID + 1)]
    grid = [[lean(u, v) for v in vs] for u in us]
    flat = [value for line in grid for value in line if value is not None]
    if not flat or max(flat) < 1e-9 or min(flat) > -1e-9:      # never crosses it; an upright flat wall is at it everywhere, which is no line
        return []
    classifier = BRepClass_FaceClassifier()

    def inside(uv):
        classifier.Perform(face, gp_Pnt2d(*uv), 1e-9)
        return classifier.State() != TopAbs_OUT

    def cross(a, b, fa, fb):
        for _ in range(60):
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            fm = lean(*m)
            if fm is None or abs(fm) < 1e-13:
                return m
            if (fm > 0) == (fa > 0):
                a, fa = m, fm
            else:
                b, fb = m, fm
        return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    places = {}

    def place(i, j, di, dj):
        key = (i, j, di, dj)
        if key not in places:
            fa, fb = grid[i][j], grid[i + di][j + dj]
            places[key] = None if fa is None or fb is None or (fa > 0) == (fb > 0) else cross((us[i], vs[j]), (us[i + di], vs[j + dj]), fa, fb)
        return key if places[key] else None
    links = {}
    for i in range(GRID):
        for j in range(GRID):
            met = [key for key in (place(i, j, 1, 0), place(i + 1, j, 0, 1), place(i, j + 1, 1, 0), place(i, j, 0, 1)) if key]
            for a, b in zip(met[::2], met[1::2]):
                links.setdefault(a, []).append(b)
                links.setdefault(b, []).append(a)
    runs, left = [], set(links)
    while left:
        start = next((key for key in left if len(links[key]) == 1), next(iter(left)))
        run, at = [start], start
        left.discard(start)
        while True:
            step = next((key for key in links[at] if key in left), None)
            if step is None:
                break
            run.append(step)
            left.discard(step)
            at = step
        if len(run) > 2 and run[0] in links[run[-1]]:
            run.append(run[0])
        runs.append([places[key] for key in run])
    out = []
    for run in runs:      # only what lies on the trimmed face, carried to its very edge
        part = []
        for k, uv in enumerate(run):
            here = inside(uv)
            if k and here != inside(run[k - 1]):
                a, b = (run[k - 1], uv) if not here else (uv, run[k - 1])
                for _ in range(40):
                    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                    a, b = (m, b) if inside(m) else (a, m)
                part.append(a)
                if not here:
                    out.append(part)
                    part = []
            if here:
                part.append(uv)
        if len(part) > 1:
            out.append(part)
    from mtstudio.kernel.geometry_wall import _props
    return [[_props(face, *uv)[0] for uv in run] for run in out if len(run) > 1]


def _all_lines(shape, way, angle):
    from mtstudio.kernel.geometry_surface_quality import faces
    found = faces(shape)
    cells = max(12, min(GRID, int(GRID * math.sqrt(12 / len(found)))))      # many small faces need few cells each
    return [run for face in found for run in _lines_on(face, way, angle, cells)]


def _turning_edges(shape, way, angle):
    """The edges where one face leans at least the angle and the other less: a mould can part there too. A wall at exactly the angle belongs to the side that comes free, so
    an upright wall parts along its lower edge."""
    from mtstudio.kernel.geometry_wall import _edges_between, _on_face
    want, out = math.sin(math.radians(angle)) - 1e-7, []
    for edge, one, two, _ in _edges_between(shape):
        leans = [[_on_face(edge, face, share)[1] for share in (0.1, 0.5, 0.9)] for face in (one, two)]
        if any(normal is None for side in leans for normal in side):
            continue
        leans = [[sum(x * y for x, y in zip(normal, way)) for normal in side] for side in leans]
        if all((a >= want) != (b >= want) and abs(a - b) > 1e-4 for a, b in zip(*leans)):
            out.append(edge)
    return out


def _joined(runs, size):
    """Runs whose ends meet, made one."""
    near = max(size * 2e-4, 1e-6)
    runs = [list(run) for run in runs]
    done = []
    while runs:
        run = runs.pop()
        grew = True
        while grew and math.dist(run[0], run[-1]) > near:
            grew = False
            for k, other in enumerate(runs):
                for mine, theirs in ((run, other), (run, other[::-1]), (run[::-1], other), (run[::-1], other[::-1])):
                    if math.dist(mine[-1], theirs[0]) <= near:
                        run, grew = mine + theirs[1:], True
                        runs.pop(k)
                        break
                if grew:
                    break
        if math.dist(run[0], run[-1]) <= near and len(run) > 3:
            run[-1] = run[0]
        done.append(run)
    return done


def op_draft_curve(raw):
    """Where a skin leans by `angle` to the way the mould opens: at 0 the widest outline seen along the pull, which is where the mould parts."""
    from mtstudio.kernel.geometry_kernel import _num, _unit, shape_of
    from mtstudio.kernel.geometry_surface_quality import size_of
    way = _unit([float(raw.get(key) or 0) for key in ('dx', 'dy', 'dz')], 'The pull direction')
    angle = math.degrees(_num(raw.get('angle') or 0, 'angle'))
    if abs(angle) >= 90:
        raise ValueError('The angle is between -90 and 90 degrees')
    shape = shape_of(raw['solid'])
    size = size_of(shape)
    runs = _all_lines(shape, way, angle)
    edges = _turning_edges(shape, way, angle)
    made = [_spline(run) for run in _joined(runs, size) if sum(math.dist(a, b) for a, b in zip(run, run[1:])) > size * 1e-3]
    if not made and not edges:
        raise ValueError(f'The skin leans by {angle:g} degrees nowhere along a line: upright flat walls have the angle everywhere, and need an edge or a plane to part at')
    out = _result([*made, *edges], 'draft curve', 'No line was found')
    if raw.get('solid') and not raw.get('surface') and not out['curve']['closed']:
        out['curve']['warnings'] = [f'The line does not close round the body: in places the skin leans by {angle:g} degrees over an area, not along a line. Lean that area, or choose the line there yourself']
    return out


def _spline(points, most=60):
    """One smooth edge through a run of points, thinned out evenly by length."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import harray1_pnt
    closed = math.dist(points[0], points[-1]) < 1e-12 and len(points) > 3
    walked = [0.0]
    for a, b in zip(points, points[1:]):
        walked.append(walked[-1] + math.dist(a, b))
    count = min(most, len(points))
    kept, at = [points[0]], 0
    for k in range(1, count):
        target = walked[-1] * k / (count - 1)
        while at < len(points) - 1 and walked[at] < target - 1e-12:
            at += 1
        if math.dist(points[at], kept[-1]) > walked[-1] * 0.2 / count:
            kept.append(points[at])
    if math.dist(kept[-1], points[-1]) > 1e-12:
        kept[-1] = points[-1]
    if closed:
        kept = kept[:-1]
    row = harray1_pnt(1, len(kept))
    for k, p in enumerate(kept, start=1):
        row.SetValue(k, gp_Pnt(*p))
    maker = GeomAPI_Interpolate(row, closed, 1e-9)
    maker.Perform()
    if not maker.IsDone():
        raise ValueError('A line on the skin could not be drawn')
    return BRepBuilderAPI_MakeEdge(maker.Curve()).Edge()


# ---------------------------------------------------------------- a wall with draft down to the parting plane
def _split_skin(shape, edges):
    """The faces of a body, with the lines drawn on them made edges of their own."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.occ_compat import list_of_shape
    maker = BRepAlgoAPI_Splitter()
    for put, what in ((maker.SetArguments, faces(shape)), (maker.SetTools, edges)):
        group = list_of_shape()
        for one in what:
            group.Append(one)
        put(group)
    maker.SetFuzzyValue(2e-6)
    maker.SetNonDestructive(True)
    maker.Build()
    if not maker.IsDone():
        raise ValueError('The line of the draft angle could not be drawn on the skin')
    return faces(maker.Shape())


def draft_wall(shape, origin, way, angle):
    """A body standing on its parting plane, its skin kept where it leans enough and, below that line, made a straight wall at the draft angle down to the plane. The wall leaves
    the skin without a crease."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from OCP.TopAbs import TopAbs_SHELL
    from mtstudio.kernel.geometry_bodies import _volume
    from mtstudio.kernel.geometry_section_curves import loops_of
    from mtstudio.kernel.geometry_surface_quality import faces, size_of
    size = size_of(shape)

    def above(p):
        return sum((a - b) * c for a, b, c in zip(p, origin, way))
    feet = [face for face in faces(shape) if _lies_on(face, above, size)]
    if not feet:
        raise ValueError('The body must stand on the parting plane: cut it there first (Trim by plane)')
    runs = _all_lines(shape, way, angle)
    lines = [_spline(run) for run in _joined(runs, size) if sum(math.dist(a, b) for a, b in zip(run, run[1:])) > size * 1e-3]
    split = _split_skin(shape, lines) if lines else faces(shape)
    want, kept = math.sin(math.radians(angle)), []
    for face in split:
        if _lies_on(face, above, size):
            continue
        if _middle_lean(face, way) >= want - 1e-6:
            kept.append(face)
    if not kept:
        raise ValueError(f'Nothing on this side of the parting plane leans by {angle:g} degrees')
    sewing = BRepBuilderAPI_Sewing(5e-6)
    for face in kept:
        sewing.Add(face)
    sewing.Perform()
    cap = sewing.SewedShape()
    rims = [row for row in loops_of(_compound([sewing.FreeEdge(k) for k in range(1, sewing.NbFreeEdges() + 1)]))]
    rims = [row for row in rims if row[1] > size * 1e-3]
    if len(rims) != 1 or not rims[0][2]:
        raise ValueError(f'The skin that leans enough has {len(rims)} rims; this needs one closed rim all round. A hole through the skin is cut after the draft')
    rim = rims[0][0]
    if all(abs(above(p)) < size * 1e-5 for edge in _edges(rim) for p in _ends_and_middle(edge)):
        return shape      # it leans enough all the way down
    strips, foot = _slope(rim, origin, way, math.radians(angle), size)
    feet = loops_of(_compound(foot))
    if not feet or not feet[0][2]:
        raise ValueError('The drafted wall does not reach the parting plane all round')
    bottom = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*origin), gp_Dir(*way)), feet[0][0], True)
    whole = BRepBuilderAPI_Sewing(1e-5)
    for part in (cap, *strips, bottom.Face()):
        whole.Add(part)
    whole.Perform()
    made = whole.SewedShape()
    if made.ShapeType() != TopAbs_SHELL or whole.NbFreeEdges():
        raise ValueError('The drafted wall does not close against the skin')
    from OCP.BRepLib import BRepLib
    from mtstudio.kernel.occ_compat import _cast
    shell = _cast('Shell', made)
    shell.Closed(True)      # no free edges are left, but the sewing does not always say so
    solid = BRepBuilderAPI_MakeSolid(shell).Solid()
    BRepLib.OrientClosedSolid_s(solid)
    if not BRepCheck_Analyzer(solid).IsValid() or _volume(solid) < _volume(shape) * 0.999:
        raise ValueError('The drafted wall crosses the skin: use a smaller angle')
    return solid


def _slope(rim, origin, way, angle, size, run_off=None, count=41):
    """A wall of straight lines from a closed rim down to a plane, everywhere at the same angle to the pull: (faces, edges on the plane). Where the rim has a corner the wall goes
    round it as a cone. With run_off, lines of that length go outward instead, square to the rim and raised by the angle: the parting surface."""
    import numpy as np
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace
    from OCP.BRepFill import BRepFill
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.Geom import Geom_BezierCurve, Geom_BezierSurface
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_surface_recipes import arrays
    from mtstudio.kernel.occ_compat import harray1_pnt, occ_edge
    up, base = np.array(way), np.array(origin)
    walk, rows = BRepTools_WireExplorer(rim), []
    while walk.More():
        edge = walk.Current()
        curve = BRepAdaptor_Curve(edge)
        a, b, back = curve.FirstParameter(), curve.LastParameter(), edge.Orientation() == TopAbs_REVERSED
        params, points, ways = [a + (b - a) * k / (count - 1) for k in range(count)], [], []
        for at in params:
            p, d = gp_Pnt(), gp_Vec()
            curve.D1(at, p, d)
            points.append(np.array(_tuple(p)))
            ways.append(np.array(d.Coord()) * (-1 if back else 1) / d.Magnitude())
        rows.append((edge, params, points, ways, back))
        walk.Next()
    loop = np.array([p for _, _, points, _, back in rows for p in (points[::-1] if back else points)])
    turn = 1.0 if float(np.cross(loop - loop[0], np.roll(loop, -1, axis=0) - loop[0]).sum(axis=0) @ up) > 0 else -1.0

    def down(point, t):      # the straight line from a place on the rim to the plane, or outward
        flat = t - (t @ up) * up
        size_ = np.linalg.norm(flat)
        if run_off and size_ > 1e-9:
            out = turn * np.cross(flat / size_, up)
            return out, point + run_off * (math.cos(angle) * out + math.sin(angle) * up)
        share = -math.tan(angle) * (t @ up) / size_ if size_ > 1e-9 else 2.0
        if abs(share) >= 1:
            raise ValueError('The line the wall starts from is steeper than the draft angle in one place: use a smaller angle, or round the body there')
        flat = flat / size_
        out = share * flat + math.sqrt(1 - share ** 2) * turn * np.cross(flat, up)
        return out, point + ((point - base) @ up) * (out * math.tan(angle) - up)
    *_, Points, _ = arrays()
    faces_, foot, ends = [], [], []
    for edge, params, points, ways, back in rows:
        lines = [down(p, t) for p, t in zip(points, ways)]
        if not run_off and min((p - base) @ up for p in points) < size * 1e-6:
            raise ValueError('The line the wall starts from touches the parting plane: move the plane a little')
        row, at = harray1_pnt(1, count), _class('HArray1_double', 'TColStd_HArray1OfReal')(1, count)
        for k, (line, value) in enumerate(zip(lines, params), start=1):
            row.SetValue(k, gp_Pnt(*(float(c) for c in line[1])))
            at.SetValue(k, float(value))
        maker = GeomAPI_Interpolate(row, at, False, 1e-9)
        maker.Perform()
        low = BRepBuilderAPI_MakeEdge(maker.Curve()).Edge()
        faces_.append(BRepFill.Face_s(occ_edge(edge.Oriented(low.Orientation())), low))
        foot.append(low)
        first, last = (lines[-1], lines[0]) if back else (lines[0], lines[-1])
        ends.append((first, last, points[0] if back else points[-1]))
    for k, (_, last, corner) in enumerate(ends):
        start = ends[(k + 1) % len(ends)][0]
        bend = math.atan2(float(np.cross(last[0], start[0]) @ up), float(last[0] @ start[0])) * turn
        if abs(bend) < 1e-4:
            continue
        if bend < 0:
            raise ValueError('The line the wall starts from has an inward corner: round it first')
        steps = int(math.ceil(bend / (math.pi / 2)))
        tall = (corner - base) @ up
        middle, reach = (corner + run_off * math.sin(angle) * up, run_off * math.cos(angle)) if run_off else (corner - tall * up, tall * math.tan(angle))
        spoke = lambda angle_: last[0] * math.cos(angle_) + np.cross(up, last[0]) * math.sin(angle_) * turn      # noqa: E731
        for step in range(steps):
            a, b = bend * step / steps, bend * (step + 1) / steps
            poles = [middle + reach * spoke(a), middle + reach * spoke((a + b) / 2) / math.cos((b - a) / 2), middle + reach * spoke(b)]
            weight = math.cos((b - a) / 2)
            grid, weights = _grid([[corner] * 3, poles], [[1, weight, 1]] * 2)
            faces_.append(BRepBuilderAPI_MakeFace(Geom_BezierSurface(grid, weights), 1e-7).Face())
            line, loads = Points(1, 3), _reals([1, weight, 1])
            for j, pole in enumerate(poles, start=1):
                line.SetValue(j, gp_Pnt(*(float(c) for c in pole)))
            foot.append(BRepBuilderAPI_MakeEdge(Geom_BezierCurve(line, loads)).Edge())
    return faces_, foot


def _class(new, old):
    """An array class of Open CASCADE 8, or the same one under its 7.9 name."""
    try:
        import OCP.collections as place
        return getattr(place, new)
    except (ImportError, AttributeError):
        import OCP.TColStd as place
        return getattr(place, old)


def _reals(values):
    row = _class('Array1_double', 'TColStd_Array1OfReal')(1, len(values))
    for k, value in enumerate(values, start=1):
        row.SetValue(k, float(value))
    return row


def _grid(points, weights):
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import array2_pnt
    grid, loads = array2_pnt(1, len(points), 1, len(points[0])), _class('Array2_double', 'TColStd_Array2OfReal')(1, len(points), 1, len(points[0]))
    for i, line in enumerate(points, start=1):
        for j, point in enumerate(line, start=1):
            grid.SetValue(i, j, gp_Pnt(*(float(c) for c in point)))
            loads.SetValue(i, j, float(weights[i - 1][j - 1]))
    return grid, loads


def _ends_and_middle(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.FirstParameter(), curve.LastParameter()
    return [_tuple(curve.Value(a + (b - a) * k / 4)) for k in range(5)]


def _inner_points(face):
    from mtstudio.kernel.geometry_wall import _props, _samples
    return [_props(face, u, v) for u, v in _samples(face)]


def _lies_on(face, above, size):
    points = _inner_points(face)
    return bool(points) and all(abs(above(row[0])) < size * 1e-6 for row in points)


def _middle_lean(face, way):
    """The lean of a face in the middle of its skin (the median of a few places)."""
    leans = sorted(sum(a * b for a, b in zip(row[1], way)) for row in _inner_points(face) if row[1])
    return leans[len(leans) // 2] if leans else -1.0


@kind('parting run-off')
def parting_from_curve(recipe):
    """The parting surface that runs out from a closed parting line in space; with across, the line's inside is covered too, so the sheet can cut the part in two."""
    wire, way, angle, length = curve_wire(recipe['curve']), recipe['normal'], recipe['angle'], recipe['length']
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    from mtstudio.kernel.geometry_surface_quality import size_of
    if not wire.Closed() and not _closes(wire):
        raise ValueError('The parting line must be one closed curve')
    strips, _ = _slope(wire, (0.0, 0.0, 0.0), way, angle, size_of(wire), run_off=length)
    sewing = BRepBuilderAPI_Sewing(1e-5)
    for strip in (*strips, *([_across(wire)] if recipe.get('across') else [])):
        sewing.Add(strip)
    sewing.Perform()
    return sewing.SewedShape()


def _across(wire):
    """A smooth sheet inside a closed line in space; flat when the line is."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeFilling
    from OCP.GeomAbs import GeomAbs_C0
    flat = BRepBuilderAPI_MakeFace(wire, True)
    if flat.IsDone():
        return flat.Face()
    maker = BRepOffsetAPI_MakeFilling()
    for edge in _edges(wire):
        maker.Add(edge, GeomAbs_C0, True)
    maker.Build()
    if not maker.IsDone():
        raise ValueError('The inside of the parting line could not be covered')
    return maker.Shape()


def _closes(wire):
    from OCP.BRep import BRep_Tool
    return BRep_Tool.IsClosed_s(wire)
