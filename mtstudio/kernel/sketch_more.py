"""More sketch statements (work package P3): the curve kinds, shorthands and helpers that mtstudio/kernel/sketch.py reads.

Everything here is written out as, or solved with, the sketch's own statements, so the solver stays the one place that decides where a
point goes. The grammar is described in mtstudio/kernel/sketch.py's docstring and docs/implementation-notes/rust-port/p3.md.

  * B-spline maths for `bspline` (control points, clamped uniform knots) and `conic` (a rational quadratic) curves, in plain Python so
    the solver can measure tangents and curvature at their ends;
  * Open CASCADE geometry for the exact profile: a `bspline` loop segment ({kind: 'bspline', poles, weights, knots, mults, degree});
  * tangent circles and lines with Geom2dGcc (several solutions: the one nearest the hint is taken);
  * text outlines with StdPrs_BRepTextBuilder (OCCT's Font_BRepTextBuilder) and a font found by Font_FontMgr;
  * equation curves, NACA aerofoils, closed regions of crossing lines (F1), and the inspect / suggest helpers of the editor.
"""
import ast
import math
import re

from mtstudio.kernel.sketch import SketchError, _number, _point_text, _value, _angle_value, LENGTH_UNITS


# ---------------------------------------------------------------- tokens: a quoted string is one token (text, equation, canvas)
_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|(\S+)')


def split(text):
    """The statement's tokens. Without a double quote this is str.split(); a "quoted string" is one token, kept with its quotes so a
    statement written back out reads the same."""
    text = str(text)
    if '"' not in text:
        return text.split()
    return [match.group(0) for match in _TOKEN.finditer(text)]


def unquote(token):
    if len(token) >= 2 and token[0] == token[-1] == '"':
        from mtstudio.language.mt_source_document import quoted_text
        return quoted_text(token[1:-1])
    return token


# ---------------------------------------------------------------- B-splines and conics (2D, plain Python)
def clamped_knots(count, degree):
    """Distinct knots and multiplicities of a clamped uniform B-spline with `count` poles."""
    inner = count - degree - 1
    knots = [0.0] + [(i + 1) / (inner + 1) for i in range(inner)] + [1.0]
    return knots, [degree + 1] + [1] * inner + [degree + 1]


def bspline_words(rest):
    """The words of a bspline after its name: ([degree D] [knots K1 ... Km] P1 ... Pn) as (degree text, knot texts or None, pole names).
    Knots are numbers and poles are names, so the knot list ends at the first word that is not a number."""
    degree, knots = '3', None
    if len(rest) > 1 and rest[0] == 'degree':
        degree, rest = rest[1], rest[2:]
    if rest and rest[0] == 'knots':
        rest, knots = rest[1:], []
        while rest and _is_number(rest[0]):
            knots.append(rest[0])
            rest = rest[1:]
    return degree, knots, rest


def _is_number(word):
    try:
        float(word)
    except ValueError:
        return False
    return True


def given_knots(values, count, degree):
    """A bspline's own inner knots (`knots K1 ... Km`, an exact degree elevation writes them) as distinct knots and multiplicities, the
    clamped ends added; refused with the reason when they do not fit the poles."""
    need = count - degree - 1
    if len(values) != need:
        raise ValueError(f'{count} control points of degree {degree} take {need} inner knots, not {len(values)}')
    if any(not 0.0 < v < 1.0 for v in values) or any(b < a for a, b in zip(values, values[1:])):
        raise ValueError('inner knots run upwards between 0 and 1 (the ends 0 and 1 are not written)')
    knots, mults = [0.0], [degree + 1]
    for value in values:
        if abs(value - knots[-1]) < 1e-12:
            mults[-1] += 1
        else:
            knots.append(value)
            mults.append(1)
    if max(mults[1:], default=0) > degree:
        raise ValueError(f'a knot is repeated at most {degree} times (the degree), or the curve breaks there')
    return knots + [1.0], mults + [degree + 1]


def flat_knots(knots, mults):
    out = []
    for knot, mult in zip(knots, mults):
        out += [knot] * mult
    return out


def bspline_degree(count, wanted):
    return max(1, min(int(wanted), count - 1))


def _de_boor(poles, weights, flat, degree, t):
    """A point of a (rational) B-spline at t, by de Boor's algorithm in homogeneous coordinates."""
    n = len(poles)
    t = min(max(t, flat[degree]), flat[n])
    span = degree
    while span < n - 1 and t >= flat[span + 1]:
        span += 1
    d = [[poles[j][0] * weights[j], poles[j][1] * weights[j], weights[j]] for j in range(span - degree, span + 1)]
    for r in range(1, degree + 1):
        for j in range(degree, r - 1, -1):
            i = span - degree + j
            denominator = flat[i + degree - r + 1] - flat[i]
            alpha = 0.0 if denominator == 0 else (t - flat[i]) / denominator
            d[j] = [(1 - alpha) * a + alpha * b for a, b in zip(d[j - 1], d[j])]
    x, y, w = d[degree]
    return [x / w, y / w]


def conic_weight(rho):
    if not 0 < rho < 1:
        raise SketchError(f'a conic\'s rho must be between 0 and 1 (0.5 is a parabola), not {rho}')
    return rho / (1 - rho)


def curve_data(edge, points, values=None):
    """(poles, weights, knots, mults, degree) of a bspline or conic edge, poles as [u, v]."""
    poles = [points[name] for name in edge['points']]
    if edge['kind'] == 'conic':
        w = conic_weight(edge['rho_value'])
        return poles, [1.0, w, 1.0], [0.0, 1.0], [3, 3], 2
    degree = bspline_degree(len(poles), edge['degree'])
    knots, mults = given_knots(edge['knots'], len(poles), degree) if edge.get('knots') else clamped_knots(len(poles), degree)
    weighted = edge.get('weights') or {}          # `weight E P W` statements: a rational bspline
    return poles, [float(weighted.get(name, 1.0)) for name in edge['points']], knots, mults, degree


def curve_samples(edge, points, count=None):
    poles, weights, knots, mults, degree = curve_data(edge, points)
    flat = flat_knots(knots, mults)
    count = count or max(16, 12 * (len(poles) - 1))
    return [_de_boor(poles, weights, flat, degree, i / count) for i in range(count + 1)]


def end_frame(edge, end, points):
    """The unit direction a bspline or conic leaves its end `end` in, and its signed curvature for travel away from that end."""
    poles, weights, knots, mults, degree = curve_data(edge, points)
    flat = flat_knots(knots, mults)
    if end != edge['points'][0]:
        poles, weights = poles[::-1], weights[::-1]
        flat = [1.0 - k for k in flat[::-1]]
    p0, p1 = poles[0], poles[1]
    if degree == 2 and edge['kind'] == 'conic':
        d1 = [p1[0] - p0[0], p1[1] - p0[1]]
        d2 = [poles[2][0] - p1[0], poles[2][1] - p1[1]]
        length = math.hypot(*d1) or 1e-15
        cross = d1[0] * d2[1] - d1[1] * d2[0]
        w = weights[1]
        return (d1[0] / length, d1[1] / length), cross / (2 * w * w * length ** 3)
    p = degree
    if any(abs(w - 1.0) > 1e-15 for w in weights):
        return _rational_end_frame(poles, weights, flat, p)
    q0 = [p / ((flat[p + 1] - flat[1]) or 1e-15) * (p1[i] - p0[i]) for i in range(2)]
    if p < 2 or len(poles) < 3:
        length = math.hypot(*q0) or 1e-15
        return (q0[0] / length, q0[1] / length), 0.0
    p2 = poles[2]
    q1 = [p / ((flat[p + 2] - flat[2]) or 1e-15) * (p2[i] - p1[i]) for i in range(2)]
    r0 = [(p - 1) / ((flat[p + 1] - flat[2]) or 1e-15) * (q1[i] - q0[i]) for i in range(2)]
    length = math.hypot(*q0) or 1e-15
    return (q0[0] / length, q0[1] / length), (q0[0] * r0[1] - q0[1] * r0[0]) / length ** 3


def _rational_end_frame(poles, weights, flat, p):
    """The start of a clamped rational bspline (weights from `weight` statements): its unit direction and signed curvature. The
    homogeneous curve (w x, w y, w) is a plain bspline, so its first two derivatives at the start come from the first three poles as
    for the plain case; then C' = (A' - w' C) / w and C'' = (A'' - 2 w' C' - w'' C) / w."""
    homo = [[q[0] * w, q[1] * w, w] for q, w in zip(poles, weights)]
    d1 = [p / ((flat[p + 1] - flat[1]) or 1e-15) * (homo[1][i] - homo[0][i]) for i in range(3)]
    if p < 2 or len(poles) < 3:
        d2 = [0.0, 0.0, 0.0]
    else:
        e1 = [p / ((flat[p + 2] - flat[2]) or 1e-15) * (homo[2][i] - homo[1][i]) for i in range(3)]
        d2 = [(p - 1) / ((flat[p + 1] - flat[2]) or 1e-15) * (e1[i] - d1[i]) for i in range(3)]
    w0, c = weights[0], poles[0]
    first = [(d1[i] - d1[2] * c[i]) / w0 for i in range(2)]
    second = [(d2[i] - 2 * d1[2] * first[i] - d2[2] * c[i]) / w0 for i in range(2)]
    length = math.hypot(*first) or 1e-15
    return (first[0] / length, first[1] / length), (first[0] * second[1] - first[1] * second[0]) / length ** 3


def leaving_frame(edge, end, points, radii=None):
    """Any curve with ends: the unit direction it leaves `end` in and its signed curvature for travel away from there."""
    kind = edge['kind']
    p = points[end]
    if kind in ('line', 'axis'):
        far = points[edge['points'][1] if edge['points'][0] == end else edge['points'][0]]
        length = math.dist(p, far) or 1e-15
        return ((far[0] - p[0]) / length, (far[1] - p[1]) / length), 0.0
    if kind == 'arc':
        c = points[edge['center']]
        r = math.dist(c, p) or 1e-15
        ru, rv = (p[0] - c[0]) / r, (p[1] - c[1]) / r
        forward = (rv, -ru) if edge.get('cw') else (-rv, ru)
        bend = (-1.0 if edge.get('cw') else 1.0) / r
        return (forward, bend) if end == edge['points'][0] else ((-forward[0], -forward[1]), -bend)
    if kind in ('bspline', 'conic'):
        return end_frame(edge, end, points)
    raise SketchError(f'{edge["name"]} is a {kind}: smooth and curvature join lines, arcs, bsplines and conics at a shared end')


# ---------------------------------------------------------------- exact segments
def bspline_segment(poles3d, weights, knots, mults, degree):
    return {'kind': 'bspline', 'poles': [list(p) for p in poles3d], 'weights': list(weights), 'knots': list(knots), 'mults': list(mults),
            'degree': int(degree), 'points': [list(poles3d[0]), list(poles3d[-1])]}


def reversed_segment(segment):
    """The same segment run the other way."""
    kind = segment['kind']
    if kind == 'line':
        return {**segment, 'a': segment['b'], 'b': segment['a']}
    if kind == 'arc':
        return {**segment, 'a': segment['b'], 'b': segment['a']}
    if kind == 'bspline':
        first, last = segment['knots'][0], segment['knots'][-1]
        return {**segment, 'poles': segment['poles'][::-1], 'weights': segment['weights'][::-1],
                'knots': [first + last - k for k in segment['knots'][::-1]], 'mults': segment['mults'][::-1], 'points': segment['points'][::-1]}
    if kind == 'spline':
        return {**segment, 'points': segment['points'][::-1]}
    return segment


def _arrays():
    try:
        import OCP.collections as c
        return c.Array1_gp_Pnt, c.Array1_double, c.Array1_int
    except (ImportError, AttributeError):
        from OCP.TColgp import TColgp_Array1OfPnt
        from OCP.TColStd import TColStd_Array1OfInteger, TColStd_Array1OfReal
        return TColgp_Array1OfPnt, TColStd_Array1OfReal, TColStd_Array1OfInteger


def occ_bspline(segment):
    """A Geom_BSplineCurve for a 'bspline' loop segment."""
    from OCP.Geom import Geom_BSplineCurve
    from OCP.gp import gp_Pnt
    Points, Reals, Integers = _arrays()
    poles, weights, knots, mults = segment['poles'], segment['weights'], segment['knots'], segment['mults']
    p = Points(1, len(poles))
    w = Reals(1, len(weights))
    k = Reals(1, len(knots))
    m = Integers(1, len(mults))
    for i, pole in enumerate(poles, 1):
        p.SetValue(i, gp_Pnt(*pole))
    for i, value in enumerate(weights, 1):
        w.SetValue(i, float(value))
    for i, value in enumerate(knots, 1):
        k.SetValue(i, float(value))
    for i, value in enumerate(mults, 1):
        m.SetValue(i, int(value))
    if all(abs(value - 1.0) < 1e-15 for value in weights):
        return Geom_BSplineCurve(p, k, m, int(segment['degree']))
    return Geom_BSplineCurve(p, w, k, m, int(segment['degree']))


def segments_of_wire(wire, transform=None):
    """A wire's edges, in order along it, as loop segments: lines, arcs (three points) and everything else as an exact bspline. Each
    point goes through `transform` ([x, y, z] -> [x, y, z]) when given."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    from OCP.GeomConvert import GeomConvert
    from OCP.Geom import Geom_TrimmedCurve
    from OCP.gp import gp_Identity
    from OCP.TopAbs import TopAbs_REVERSED
    move = transform or (lambda p: p)
    xyz = lambda p: move([p.X(), p.Y(), p.Z()])
    out, explorer = [], BRepTools_WireExplorer(wire)
    while explorer.More():
        edge = explorer.Current()
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        reverse = edge.Orientation() == TopAbs_REVERSED
        a, b = curve.Value(first), curve.Value(last)
        if reverse:
            a, b = b, a
        kind = curve.GetType()
        if kind == GeomAbs_Line:
            out.append({'kind': 'line', 'a': xyz(a), 'b': xyz(b)})
        elif kind == GeomAbs_Circle and abs(last - first) < 2 * math.pi - 1e-9:
            out.append({'kind': 'arc', 'a': xyz(a), 'm': xyz(curve.Value((first + last) / 2)), 'b': xyz(b)})
        else:
            handle = curve.Curve().Curve()
            trsf = curve.Trsf()
            if trsf.Form() != gp_Identity:
                handle = handle.Transformed(trsf)
            spline = GeomConvert.CurveToBSplineCurve_s(Geom_TrimmedCurve(handle, first, last))
            poles = [xyz(spline.Pole(i)) for i in range(1, spline.NbPoles() + 1)]
            segment = bspline_segment(poles, [spline.Weight(i) for i in range(1, spline.NbPoles() + 1)],
                                      [spline.Knot(i) for i in range(1, spline.NbKnots() + 1)],
                                      [spline.Multiplicity(i) for i in range(1, spline.NbKnots() + 1)], spline.Degree())
            out.append(reversed_segment(segment) if reverse else segment)
        explorer.Next()
    return out


def wire_polygon(wire, per_edge=12):
    """Points along a wire, in order, ends left out (a closed polygon)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.TopAbs import TopAbs_REVERSED
    out, explorer = [], BRepTools_WireExplorer(wire)
    while explorer.More():
        edge = explorer.Current()
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        spots = [curve.Value(first + (last - first) * i / per_edge) for i in range(per_edge)] if edge.Orientation() != TopAbs_REVERSED else \
            [curve.Value(last - (last - first) * i / per_edge) for i in range(per_edge)]
        out += [[p.X(), p.Y()] for p in spots]
        explorer.Next()
    return out


# ---------------------------------------------------------------- tangent circles and lines (Geom2dGcc)
def _geom2d(carrier):
    from OCP.Geom2d import Geom2d_Circle, Geom2d_Line
    from OCP.gp import gp_Ax2d, gp_Dir2d, gp_Pnt2d
    if carrier[0] == 'line':
        _, p, d = carrier
        return Geom2d_Line(gp_Pnt2d(*p), gp_Dir2d(*d))
    _, c, r = carrier
    return Geom2d_Circle(gp_Ax2d(gp_Pnt2d(*c), gp_Dir2d(1.0, 0.0)), r)


def _qualified(carrier):
    from OCP.Geom2dAdaptor import Geom2dAdaptor_Curve
    from OCP.Geom2dGcc import Geom2dGcc_QualifiedCurve
    from OCP.GccEnt import GccEnt_unqualified
    return Geom2dGcc_QualifiedCurve(Geom2dAdaptor_Curve(_geom2d(carrier)), GccEnt_unqualified)


def tangent_circles(carriers, radius, near):
    """Circles tangent to two carriers with a radius, or to three: [(centre, radius)], the one whose centre is nearest `near` first."""
    from OCP.Geom2dGcc import Geom2dGcc_Circ2d2TanRad, Geom2dGcc_Circ2d3Tan
    quals = [_qualified(c) for c in carriers]
    if radius is not None:
        solver = Geom2dGcc_Circ2d2TanRad(quals[0], quals[1], radius, 1e-9)
    else:
        solver = Geom2dGcc_Circ2d3Tan(quals[0], quals[1], quals[2], 1e-9, 0.0, 0.0, 0.0)
    found = []
    if solver.IsDone():
        for i in range(1, solver.NbSolutions() + 1):
            circle = solver.ThisSolution(i)
            centre = circle.Location()
            found.append(((centre.X(), centre.Y()), circle.Radius()))
    found.sort(key=lambda row: math.dist(row[0], near))
    return found


def tangent_lines(first, second, near):
    """Lines tangent to a circle carrier and through a point (`second` a (u, v) tuple), or tangent to two circle carriers:
    [(touch on first, touch on second or the point)], nearest `near` first."""
    from OCP.Geom2dGcc import Geom2dGcc_Lin2d2Tan
    from OCP.gp import gp_Pnt2d
    if isinstance(second, tuple) and len(second) == 2 and not isinstance(second[0], str):
        solver = Geom2dGcc_Lin2d2Tan(_qualified(first), gp_Pnt2d(*second), 1e-9)
        others = None
    else:
        solver = Geom2dGcc_Lin2d2Tan(_qualified(first), _qualified(second), 1e-9)
        others = second
    found = []
    if solver.IsDone():
        for i in range(1, solver.NbSolutions() + 1):
            line = solver.ThisSolution(i)
            o, d = line.Location(), line.Direction()
            foot = lambda c: (o.X() + ((c[0] - o.X()) * d.X() + (c[1] - o.Y()) * d.Y()) * d.X(), o.Y() + ((c[0] - o.X()) * d.X() + (c[1] - o.Y()) * d.Y()) * d.Y())
            a = foot(first[1])
            b = foot(others[1]) if others else tuple(second)
            if math.dist(a, b) > 1e-12:
                found.append((a, b))
    found.sort(key=lambda row: math.dist(((row[0][0] + row[1][0]) / 2, (row[0][1] + row[1][1]) / 2), near))
    return found


# ---------------------------------------------------------------- text outlines (StdPrs_BRepTextBuilder = OCCT Font_BRepTextBuilder)
_TEXT_CACHE, _FONT_CACHE = {}, {}
DEFAULT_FONTS = ('Arial', 'Segoe UI', 'Liberation Sans', 'DejaVu Sans', 'Helvetica', 'FreeSans', 'Verdana', 'Calibri')


def font_path(name=None, bold=False, italic=False):
    """The file of a font Font_FontMgr knows (the asked one, else a common sans-serif), or None when the system has none."""
    from OCP.Font import Font_FA_Bold, Font_FA_BoldItalic, Font_FA_Italic, Font_FA_Regular, Font_FontMgr, Font_StrictLevel_Any
    from OCP.TCollection import TCollection_AsciiString
    aspect = Font_FA_BoldItalic if bold and italic else Font_FA_Bold if bold else Font_FA_Italic if italic else Font_FA_Regular
    key = (name, aspect)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    manager = Font_FontMgr.GetInstance_s()
    found = None
    for candidate in ([name] if name else []) + list(DEFAULT_FONTS):
        try:
            font = manager.FindFont(TCollection_AsciiString(candidate), Font_StrictLevel_Any, aspect)
        except Exception:      # noqa: BLE001 - a font the manager cannot open is skipped
            font = None
        if font is not None:
            path = font.FontPath(aspect).ToCString() or font.FontPath(Font_FA_Regular).ToCString()
            if path:
                found = path
                break
    _FONT_CACHE[key] = found
    return found


def _text_shape(string, size, path):
    from OCP.Graphic3d import Graphic3d_HTA_LEFT, Graphic3d_VTA_BOTTOM
    from OCP.NCollection import NCollection_String
    from OCP.StdPrs import StdPrs_BRepFont, StdPrs_BRepTextBuilder
    from OCP.gp import gp_Ax3
    font = StdPrs_BRepFont()
    if not font.Init(NCollection_String(path), size, 0):
        raise SketchError(f'the font file {path} could not be read')
    return StdPrs_BRepTextBuilder().Perform(font, NCollection_String(string), gp_Ax3(), Graphic3d_HTA_LEFT, Graphic3d_VTA_BOTTOM)


def _joined_marks(shape):
    """A letter whose parts overlap (the ring on an \u00c5, the hook under a \u00c7) with those parts as one outline. A font fills them as one, but two
    outlines that cross inside a third, as in a plate, were refused as a profile (2026-12-14). Any other letter comes back as it is."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Fuse
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    faces, found = [], TopExp_Explorer(shape, TopAbs_FACE)
    while found.More():
        faces.append(found.Current())
        found.Next()
    if len(faces) < 2:
        return shape

    def box(face):
        around = Bnd_Box()
        BRepBndLib.Add_s(face, around)
        return around

    def shared(a, b):
        if box(a).IsOut(box(b)):
            return False
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(BRepAlgoAPI_Common(a, b).Shape(), props)
        return abs(props.Mass()) > 1e-4
    parts, joined = [], False
    for face in faces:
        for at, part in enumerate(parts):
            if shared(part, face):
                one = ShapeUpgrade_UnifySameDomain(BRepAlgoAPI_Fuse(part, face).Shape(), True, True, False)
                one.Build()
                parts[at], joined = one.Shape(), True
                break
        else:
            parts.append(face)
    if not joined:
        return shape
    whole, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(whole)
    for part in parts:
        builder.Add(whole, part)
    return whole


def text_contours(string, height, font=None, bold=False, italic=False):
    """The closed outlines of `string` with capital letters `height` tall, baseline from (0, 0) along +u: [{'polygon': [[u, v], ...],
    'segments': [loop segments at z = 0]}]. Cached."""
    key = (string, round(height, 12), font, bold, italic)
    if key in _TEXT_CACHE:
        return _TEXT_CACHE[key]
    path = font_path(font, bold, italic)
    if not path:
        raise SketchError('no font was found on this computer for sketch text; install a TrueType font (Arial, DejaVu Sans ...)')
    from OCP.BRepLib import BRepLib
    from OCP.TopAbs import TopAbs_FACE, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face, occ_wire
    reference = 100.0
    cap = _text_shape('H', reference, path)
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.Add_s(cap, box)
    cap_height = bbox_limits(box)[4] - bbox_limits(box)[1] or reference * 0.716
    scale = height / cap_height
    shape = _text_shape(string, reference, path)
    BRepLib.BuildCurves3d_s(shape)
    shape = _joined_marks(shape)
    contours = []
    faces = TopExp_Explorer(shape, TopAbs_FACE)
    while faces.More():
        wires = TopExp_Explorer(occ_face(faces.Current()), TopAbs_WIRE)
        while wires.More():
            wire = occ_wire(wires.Current())
            move = lambda p: [p[0] * scale, p[1] * scale, 0.0]
            polygon = [[u * scale, v * scale] for u, v in wire_polygon(wire)]
            if len(polygon) >= 3:
                contours.append({'polygon': polygon, 'segments': segments_of_wire(wire, move)})
            wires.Next()
        faces.Next()
    if not contours:
        raise SketchError(f'the text {string!r} has no outline to draw (only spaces?)')
    # from the left, then from below: the kernel gives them in another order each time the server starts, and their names (T.g1 ...) went with it
    contours.sort(key=lambda row: tuple(round(min(spot[way] for spot in row['polygon']) / height, 5) for way in (0, 1)))
    _TEXT_CACHE[key] = contours
    return contours


TEXT_ALIGN, TEXT_VALIGN = ('left', 'centre', 'center', 'right', 'both'), ('baseline', 'bottom', 'middle', 'top')


def _cap_scale(path):
    """1 / the capital height of the font at the reference size (100): what scales its outlines to capitals 1 tall."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.Add_s(_text_shape('H', 100.0, path), box)
    return 1.0 / ((bbox_limits(box)[4] - bbox_limits(box)[1]) or 71.6)


def _outline_font(font, bold, italic):
    """(the step from a letter to the next, the outlines of a letter, the distance from line to line) of a TrueType font, capitals 1 tall."""
    from OCP.NCollection import NCollection_String
    from OCP.StdPrs import StdPrs_BRepFont
    path = font_path(font, bold, italic)
    if not path:
        raise SketchError('no font was found on this computer for sketch text; install a TrueType font (Arial, DejaVu Sans ...)')
    scale = _cap_scale(path)
    metrics = StdPrs_BRepFont()
    if not metrics.Init(NCollection_String(path), 100.0, 0):
        raise SketchError(f'the font file {path} could not be read')

    def drawn(char):
        try:
            return text_contours(char, 1.0, font, bold, italic)
        except SketchError:      # a letter with no outline
            return []
    return (lambda char, after: metrics.AdvanceX(char, after) * scale), drawn, metrics.LineSpacing() * scale


def text_glyphs(string, font=None, bold=False, italic=False, align='left', valign='baseline', spacing=1.0, line_spacing=1.0):
    """Sketch text laid out letter by letter, capitals 1 tall: [{'contour', 'shift': (du, dv), 'width'}] where each letter's outlines
    are drawn about its own left end and moved by `shift`. Lines break at a newline; each is aligned left, centre or right on the anchor;
    the block sits on the anchor by its first baseline, its bottom, middle or top. `spacing` scales the advance from letter to letter,
    `line_spacing` the font's distance from line to line."""
    from mtstudio.kernel import sketch_strokes
    if sketch_strokes.is_strokes(font):      # single lines for engraving (SK-027)
        if bold or italic:
            raise SketchError('the single-line font has no bold or italic: each stroke is one line')
        pitch = sketch_strokes.PITCH / sketch_strokes.CAP * line_spacing
        tail = sketch_strokes.GAP / sketch_strokes.CAP      # the room after the last letter is not part of the line
        step, drawn = (lambda char, _: sketch_strokes.letter(char)[1]), (lambda char: sketch_strokes.letter(char)[0])
    else:
        step, drawn, pitch = _outline_font(font, bold, italic)
        pitch, tail = pitch * line_spacing, 0.0
    glyphs = []
    for row, line in enumerate(string.replace('\r', '').split('\n')):
        placed, u = [], 0.0
        for i, char in enumerate(line):
            nxt = line[i + 1] if i + 1 < len(line) else ' '
            advance = step(char, nxt)
            if not char.isspace():
                placed += [{'contour': contour, 'shift': [u, -row * pitch], 'width': advance - tail, 'letter': i, 'letters': len(line)} for contour in drawn(char)]
            u += advance * spacing
        width = u - advance * (spacing - 1.0) - tail if line else 0.0
        move = {'left': 0.0, 'centre': -width / 2, 'center': -width / 2, 'right': -width}.get(align, 0.0)
        for glyph in placed:
            glyph['shift'][0] += move
            glyph['line'], glyph['round'] = width, u      # how long the line is, and with the room after its last letter
        glyphs += placed
    if not glyphs:
        raise SketchError(f'the text {string!r} has no outline to draw (only spaces?)')
    if valign != 'baseline':
        low = min(v + glyph['shift'][1] for glyph in glyphs for _, v in glyph['contour']['polygon'])
        high = max(v + glyph['shift'][1] for glyph in glyphs for _, v in glyph['contour']['polygon'])
        lift = {'bottom': -low, 'top': -high, 'middle': -(low + high) / 2}[valign]
        for glyph in glyphs:
            glyph['shift'][1] += lift
    return glyphs


def shifted_segment(segment, du, dv):
    """A letter's outline piece moved by (du, dv) in its own plane (before it is scaled)."""
    if not (du or dv):
        return segment
    move = lambda p: [p[0] + du, p[1] + dv, p[2] if len(p) > 2 else 0.0]
    out = {**segment, **{key: move(segment[key]) for key in ('a', 'm', 'b') if key in segment}}
    if 'poles' in segment:
        out['poles'] = [move(p) for p in segment['poles']]
        out['points'] = [out['poles'][0], out['poles'][-1]]
    return out


def path_frame(samples, distance):
    """The point `distance` along a polyline and the angle of the polyline there (past the ends it carries on straight)."""
    run = 0.0
    for a, b in zip(samples, samples[1:]):
        step = math.dist(a, b)
        if step <= 1e-15:
            continue
        if run + step >= distance or b is samples[-1]:
            t, angle = (distance - run) / step, math.atan2(b[1] - a[1], b[0] - a[0])
            at = samples.index(b, 1)      # the samples of a curve are short straight pieces: its way turns evenly from corner to corner
            side = lambda p, q: math.remainder(math.atan2(q[1] - p[1], q[0] - p[0]) - angle, 2 * math.pi) / 2 if math.dist(p, q) > 1e-15 else 0.0
            before = side(samples[at - 2], a) if at > 1 else 0.0
            after = side(b, samples[at + 1]) if at + 1 < len(samples) else 0.0
            return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], angle + (before * (1 - t) + after * t if 0 <= t <= 1 and max(abs(before), abs(after)) < 0.3 else 0.0)
        run += step
    return list(samples[-1]), 0.0


def place(spot, anchor, turn):
    """A local (u, v) moved to an anchor and turned by `turn` radians."""
    cos, sin = math.cos(turn), math.sin(turn)
    return [anchor[0] + spot[0] * cos - spot[1] * sin, anchor[1] + spot[0] * sin + spot[1] * cos]


def scaled_segment(segment, scale):
    grow = lambda p: [p[0] * scale, p[1] * scale, p[2] * scale if len(p) > 2 else 0.0]
    out = {**segment, **{key: grow(segment[key]) for key in ('a', 'm', 'b') if key in segment}}
    if 'poles' in segment:
        out['poles'] = [grow(p) for p in segment['poles']]
        out['points'] = [out['poles'][0], out['poles'][-1]]
    return out


def placed_segment(segment, to3d, anchor, turn):
    move = lambda p: to3d(place(p, anchor, turn))
    if segment['kind'] in ('line', 'arc'):
        return {**segment, **{key: move(segment[key]) for key in ('a', 'm', 'b') if key in segment}}
    if segment['kind'] == 'bspline':
        poles = [move(p) for p in segment['poles']]
        return {**segment, 'poles': poles, 'points': [poles[0], poles[-1]]}
    return segment


# ---------------------------------------------------------------- equation curves
_FUNCTIONS = {name: getattr(math, name) for name in ('sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2', 'sinh', 'cosh', 'tanh', 'exp', 'log',
                                                     'log10', 'sqrt', 'floor', 'ceil', 'radians', 'degrees', 'hypot')}
_FUNCTIONS.update(abs=abs, min=min, max=max, pi=math.pi, e=math.e)
_ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Name, ast.Load, ast.Call, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow,
            ast.Mod, ast.USub, ast.UAdd, ast.FloorDiv)


def expression(text, where, variable='t'):
    """A function of t (or of `variable`, such as x) from a formula such as "0.02*cos(t)" (Python syntax, math functions, pi, e; ^ also means power)."""
    source = unquote(text).replace('^', '**')
    try:
        tree = ast.parse(source, mode='eval')
    except SyntaxError:
        raise SketchError(f'{where}: {source!r} is not a formula of {variable}') from None
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED) or (isinstance(node, ast.Name) and node.id != variable and node.id not in _FUNCTIONS) \
                or (isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and callable(_FUNCTIONS.get(node.func.id)))) \
                or (isinstance(node, ast.Constant) and not isinstance(node.value, (int, float))):
            raise SketchError(f'{where}: {source!r} may only use {variable}, numbers, + - * / ^ and math functions (sin, cos, sqrt, exp ...)')
    code = compile(tree, '<sketch equation>', 'eval')

    def function(t):
        try:
            value = float(eval(code, {'__builtins__': {}}, {**_FUNCTIONS, variable: t}))     # noqa: S307 - the tree is checked above
        except (ArithmeticError, ValueError) as failure:
            raise SketchError(f'{where}: {source!r} cannot be worked out at {variable} = {t:g} ({failure})') from None
        if not math.isfinite(value):
            raise SketchError(f'{where}: {source!r} is not finite at {variable} = {t:g}')
        return value
    return function


# ---------------------------------------------------------------- NACA aerofoils
def naca_points(code, chord, count=40):
    """A closed NACA 4-digit or 5-digit (230xx-style) section, chord along +u from the leading edge at (0, 0): upper surface from the
    trailing edge to the leading edge and the lower back, the trailing edge closed (sharp). [[u, v], ...], first == last."""
    code = str(code).strip()
    if not re.fullmatch(r'\d{4}|\d{5}', code):
        raise SketchError(f'NACA {code!r}: give a 4-digit (2412) or 5-digit (23012) section')
    t = int(code[-2:]) / 100.0
    if code.isdigit() and len(code) == 4:
        m, p = int(code[0]) / 100.0, int(code[1]) / 10.0

        def camber(x):
            if m == 0 or p == 0:
                return 0.0, 0.0
            if x < p:
                return m / p ** 2 * (2 * p * x - x * x), 2 * m / p ** 2 * (p - x)
            return m / (1 - p) ** 2 * ((1 - 2 * p) + 2 * p * x - x * x), 2 * m / (1 - p) ** 2 * (p - x)
    else:
        table = {'210': (0.0580, 361.4), '220': (0.1260, 51.64), '230': (0.2025, 15.957), '240': (0.2900, 6.643), '250': (0.3910, 3.230)}
        if code[:3] not in table:
            raise SketchError(f'NACA {code}: the 5-digit sections known are 210xx to 250xx')
        r, k1 = table[code[:3]]

        def camber(x):
            if x < r:
                return k1 / 6 * (x ** 3 - 3 * r * x * x + r * r * (3 - r) * x), k1 / 6 * (3 * x * x - 6 * r * x + r * r * (3 - r))
            return k1 * r ** 3 / 6 * (1 - x), -k1 * r ** 3 / 6
    def thickness(x):
        return 5 * t * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x * x + 0.2843 * x ** 3 - 0.1036 * x ** 4)
    xs = [0.5 * (1 - math.cos(math.pi * i / count)) for i in range(count + 1)]      # cosine spacing: dense at both edges
    upper, lower = [], []
    for x in xs:
        yc, slope = camber(x)
        yt, angle = thickness(x), math.atan(slope)
        upper.append([(x - yt * math.sin(angle)) * chord, (yc + yt * math.cos(angle)) * chord])
        lower.append([(x + yt * math.sin(angle)) * chord, (yc - yt * math.cos(angle)) * chord])
    trailing = [chord, 0.5 * (upper[-1][1] + lower[-1][1])]
    return [trailing] + upper[::-1][1:-1] + [[0.0, 0.0]] + lower[1:-1] + [trailing]


# ---------------------------------------------------------------- closed regions of crossing lines (F1)
def closed_faces(edges3d, to3d):
    """The closed faces the sketch's curves cut the plane into (any crossings and loose ends allowed; the outside left out). `edges3d` are Open
    CASCADE edges on the sketch plane."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.occ_compat import bbox_limits, list_of_shape, occ_face
    box = Bnd_Box()
    for edge in edges3d:
        BRepBndLib.Add_s(edge, box)
    low, high = bbox_limits(box)[:3], bbox_limits(box)[3:]
    reach = max(high[i] - low[i] for i in range(3)) + 1.0
    origin, n = to3d([0.0, 0.0]), None
    a, b = to3d([1.0, 0.0]), to3d([0.0, 1.0])
    u = [a[i] - origin[i] for i in range(3)]
    v = [b[i] - origin[i] for i in range(3)]
    n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    from OCP.gp import gp_Ax3
    centre = [(low[i] + high[i]) / 2 for i in range(3)]
    plane = gp_Pln(gp_Ax3(gp_Pnt(*centre), gp_Dir(*n), gp_Dir(*u)))
    sheet = BRepBuilderAPI_MakeFace(plane, -reach, reach, -reach, reach).Face()
    splitter = BRepAlgoAPI_Splitter()
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(sheet)
    for edge in edges3d:
        tools.Append(edge)
    splitter.SetArguments(arguments)
    splitter.SetTools(tools)
    splitter.Build()
    if not splitter.IsDone():
        raise SketchError('the sketch curves could not be cut into regions')
    faces, explorer = [], TopExp_Explorer(splitter.Shape(), TopAbs_FACE)
    while explorer.More():
        faces.append(occ_face(explorer.Current()))
        explorer.Next()
    return [face for face in faces if not _touches_sheet_edge(face, reach, centre, n, u)]


def in_face(face, spot):
    """Whether a point in space lies inside a face (not on its boundary)."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    return BRepClass_FaceClassifier(face, gp_Pnt(*spot), 1e-8).State() == TopAbs_IN


def face_sides(face, named, normal):
    """What lies round a closed region: {(edge name, 'left' | 'right')}, the side of each drawn edge the region is on, as the edge runs (inside
    a circle is left). `named` is [(name, Open CASCADE edge)] on the plane with that normal."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.occ_compat import occ_edge
    curves = [(name, BRepAdaptor_Curve(edge)) for name, edge in named]
    sides, explorer = set(), TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        piece = occ_edge(explorer.Current())
        explorer.Next()
        if BRep_Tool.Degenerated_s(piece):
            continue
        run = BRepAdaptor_Curve(piece)
        first, last = run.FirstParameter(), run.LastParameter()
        middle = run.Value((first + last) / 2)
        length = sum(run.Value(first + (last - first) * i / 8).Distance(run.Value(first + (last - first) * (i + 1) / 8)) for i in range(8))
        for name, curve in curves:
            low, high = curve.FirstParameter(), curve.LastParameter()
            foot = GeomAPI_ProjectPointOnCurve(middle, curve.Curve().Curve(), low, high)
            if not foot.NbPoints() or foot.LowerDistance() > 1e-7:
                continue
            spot, along = gp_Pnt(), gp_Vec()
            curve.D1(foot.LowerDistanceParameter(), spot, along)
            size = along.Magnitude() or 1.0
            a = [along.X() / size, along.Y() / size, along.Z() / size]
            left = [normal[1] * a[2] - normal[2] * a[1], normal[2] * a[0] - normal[0] * a[2], normal[0] * a[1] - normal[1] * a[0]]
            step = min(1e-5, length * 1e-2)
            for side, sign in (('left', 1), ('right', -1)):
                if in_face(face, [p + sign * step * q for p, q in zip((middle.X(), middle.Y(), middle.Z()), left)]):
                    sides.add((name, side))
    return frozenset(sides)


def inner_spot(polygons, wanted):
    """A place (u, v) well inside a region given by its outlines (outer first, then holes): `wanted` itself when it is clear of the edges, else
    the sampled place furthest from them."""
    from mtstudio.kernel.sketch import _inside
    inside = lambda p: sum(_inside(p, polygon) for polygon in polygons) % 2 == 1
    sides = [(a, b) for polygon in polygons for a, b in zip(polygon, polygon[1:] + polygon[:1])]

    def clear(p):
        best = math.inf
        for a, b in sides:
            du, dv = b[0] - a[0], b[1] - a[1]
            t = max(0.0, min(1.0, ((p[0] - a[0]) * du + (p[1] - a[1]) * dv) / (du * du + dv * dv or 1e-30)))
            best = min(best, math.hypot(p[0] - a[0] - t * du, p[1] - a[1] - t * dv))
        return best
    us, vs = [p[0] for p in polygons[0]], [p[1] for p in polygons[0]]
    size = max(max(us) - min(us), max(vs) - min(vs))
    if inside(wanted) and clear(wanted) > size * 0.02:
        return list(wanted)
    spots = [[min(us) + (max(us) - min(us)) * (i + 0.5) / 24, min(vs) + (max(vs) - min(vs)) * (j + 0.5) / 24] for i in range(24) for j in range(24)]
    spots = [p for p in spots if inside(p)]
    return max(spots, key=clear) if spots else list(wanted)


def _touches_sheet_edge(face, reach, centre, n, u):
    """Whether a split face reaches the edge of the big sheet: it is the outside, not a closed region."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.Add_s(face, box)
    low, high = bbox_limits(box)[:3], bbox_limits(box)[3:]
    return any(abs(high[i] - low[i]) > reach * 1.5 for i in range(3))


def _boundary(wire):
    """The part of a face's wire that bounds it, or None: an open line that ends inside the face is an internal edge of it. The kernel was asked to walk
    such a line as an outline, and the whole server went down (2026-12-14)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_EXTERNAL, TopAbs_INTERNAL
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    edges, explorer = [], TopExp_Explorer(wire, TopAbs_EDGE)
    while explorer.More():
        edges.append(explorer.Current())
        explorer.Next()
    bounding = [edge for edge in edges if edge.Orientation() not in (TopAbs_INTERNAL, TopAbs_EXTERNAL)]
    if len(bounding) == len(edges) or not bounding:
        return wire if bounding else None
    made = BRepBuilderAPI_MakeWire()
    for edge in bounding:
        made.Add(occ_edge(edge))
    return made.Wire() if made.IsDone() else None


def face_loops(face, from3d):
    """A planar face's boundary as loop segments (outer wire first, then holes) and as polygons in the sketch's (u, v)."""
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_wire
    outer = BRepTools.OuterWire_s(face)
    wires, explorer = [outer], TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        wire = occ_wire(explorer.Current())
        if not wire.IsSame(outer):
            wires.append(wire)
        explorer.Next()
    wires = [kept for kept in map(_boundary, wires) if kept is not None]
    out = []
    for wire in wires:
        from OCP.BRepAdaptor import BRepAdaptor_CompCurve
        polygon = []
        curve = BRepAdaptor_CompCurve(wire)
        first, last = curve.FirstParameter(), curve.LastParameter()
        for i in range(96):
            p = curve.Value(first + (last - first) * i / 96)
            polygon.append(from3d([p.X(), p.Y(), p.Z()]))
        out.append((segments_of_wire(wire), polygon))
    return out


# ---------------------------------------------------------------- the editor's helpers: what to suggest, what to look at
AUTO_ANGLE, AUTO_LENGTH = 1.0, 1e-7      # AutoConstrain's tolerances: degrees off level / upright / smooth, and how near points coincide


def auto_options(auto):
    """AutoConstrain's options from the editor (P15): {'angle': degrees, 'length': metres, 'dimensions': bool}, defaults as before."""
    auto = auto or {}
    try:
        angle = float(auto.get('angle', AUTO_ANGLE))
        length = float(auto.get('length', AUTO_LENGTH))
    except (TypeError, ValueError):
        raise SketchError('AutoConstrain tolerances are numbers: angle in degrees, length in metres') from None
    if not (0 < angle <= 45 and 0 < length <= 1):
        raise SketchError('AutoConstrain: the angle tolerance is more than 0 and at most 45 degrees, the length tolerance more than 0 and at most 1 m')
    return angle, length, bool(auto.get('dimensions'))


def _mm(value):
    return f'{round(value * 1000, 4):g}mm'


def suggestions(sketch, points, radii, limit=400, auto=None):
    """Rules the drawing already nearly keeps (AutoConstrain): nearly level or upright lines with no rule on their direction,
    points on top of each other, line-arc joints that are nearly smooth, circles with nearly the same centre. Statements to add.
    auto (P15): {'angle': the angle tolerance in degrees (1), 'length': how near points count as one, in metres (1e-7),
    'dimensions': also dimension each line's length and each circle's or arc's radius as drawn (only where nothing holds them yet)}."""
    if len(points) > limit:
        return []
    angle_tol, length_tol, dimension = auto_options(auto)
    out, ruled = [], set()
    for row in sketch['constraints']:
        if row['kind'] in ('horizontal', 'vertical'):
            ruled.add(frozenset((row['a'], row['b'])))
        elif row['kind'] in ('parallel', 'perpendicular', 'angle'):
            for line in row['lines']:
                ruled.add(frozenset(line))
        elif row['kind'] == 'tangent':
            ruled.add(frozenset(row['edges']))
        elif row['kind'] == 'concentric':
            ruled.add(frozenset(row['edges']))
    edges = [e for e in sketch['edges'].values() if not e.get('builtin')]
    for edge in edges:
        if edge['kind'] != 'line' or frozenset(edge['points']) in ruled:
            continue
        a, b = (points.get(n) for n in edge['points'])
        if not a or not b or math.dist(a, b) < 1e-9:
            continue
        angle = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180
        if min(angle, 180 - angle) < angle_tol:
            out.append(f'horizontal {edge["name"]}')
        elif abs(angle - 90) < angle_tol:
            out.append(f'vertical {edge["name"]}')
    for edge in edges:
        if edge['kind'] != 'arc':
            continue
        for other in edges:
            if other['kind'] != 'line' or frozenset((edge['name'], other['name'])) in ruled:
                continue
            shared = [n for n in edge['points'] if n in other['points']]
            if len(shared) != 1:
                continue
            try:
                (t1, _), (t2, _) = leaving_frame(edge, shared[0], points), leaving_frame(other, shared[0], points)
            except SketchError:
                continue
            if t1[0] * t2[0] + t1[1] * t2[1] < -math.cos(math.radians(angle_tol)):
                out.append(f'tangent {other["name"]} {edge["name"]}')
    rounds = [e for e in edges if e['kind'] in ('circle', 'arc')]
    for i, first in enumerate(rounds):
        for second in rounds[i + 1:]:
            if first['center'] != second['center'] and frozenset((first['name'], second['name'])) not in ruled \
                    and math.dist(points[first['center']], points[second['center']]) < max(1e-6, length_tol):
                out.append(f'concentric {first["name"]} {second["name"]}')
    names = [n for n in points if not n.startswith('__')]
    origin = 'O' if 'O' in points else None
    for name in names:       # from the datum: a point on the origin, or on the built-in first or second axis
        if name == origin or origin is None:
            continue
        p = points[name]
        if math.dist(p, points[origin]) < length_tol:
            out.append(f'coincident O {name}')
        elif 'H' in sketch['edges'] and abs(p[1]) < length_tol and sketch['edges']['H'].get('builtin'):
            out.append(f'online {name} H')
        elif 'V' in sketch['edges'] and abs(p[0]) < length_tol and sketch['edges']['V'].get('builtin'):
            out.append(f'online {name} V')
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            if math.dist(points[first], points[second]) < length_tol:
                out.append(f'coincident {first} {second}')
    if dimension:      # sizes as drawn, for the lines and rounds that have none yet (the redundant ones are dropped after a trial solve)
        sized = {frozenset((row['a'], row['b'])) for row in sketch['constraints'] if row['kind'] == 'distance'}
        sized |= {row['edge'] for row in sketch['constraints'] if row['kind'] in ('radius', 'arclength')}
        for edge in edges:
            if edge.get('construction'):
                continue
            if edge['kind'] == 'line' and frozenset(edge['points']) not in sized:
                a, b = (points.get(n) for n in edge['points'])
                if a and b and math.dist(a, b) > 1e-9:
                    out.append(f"dim distance {edge['points'][0]} {edge['points'][1]} {_mm(math.dist(a, b))}")
            elif edge['kind'] in ('circle', 'arc') and edge['name'] not in sized:
                r = radii.get(edge['name']) if edge['kind'] == 'circle' else math.dist(points[edge['center']], points[edge['points'][0]])
                if r:
                    out.append(f"dim radius {edge['name']} {_mm(r)}")
    return out


def inspect(sketch, points, samples):
    """What Inspect Sketch shows: loose ends, points where more than two edges meet, and edges that cross or overlap each other."""
    ends = {}
    for edge in sketch['edges'].values():
        if edge.get('builtin') or edge.get('construction') or edge['kind'] in ('circle', 'ellipse', 'outline') or edge.get('closed'):
            continue
        if edge['kind'] == 'axis':
            continue
        for end in (edge['points'][0], edge['points'][-1]):
            ends.setdefault(end, []).append(edge['name'])
    loose = sorted(name for name, touching in ends.items() if len(touching) == 1)
    branches = sorted(name for name, touching in ends.items() if len(touching) > 2)
    crossings = []
    names = [name for name, edge in sketch['edges'].items() if not edge.get('builtin') and not edge.get('construction') and not edge.get('stroke') and name in samples]
    boxes = {}
    for name in names:
        run = samples[name]
        us, vs = [p[0] for p in run], [p[1] for p in run]
        boxes[name] = (min(us), min(vs), max(us), max(vs))
    shared_points = {name: set(sketch['edges'][name].get('points', [])) for name in names}
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            a, b = boxes[first], boxes[second]
            if a[0] > b[2] or b[0] > a[2] or a[1] > b[3] or b[1] > a[3]:
                continue
            if sketch['edges'][first].get('text') is not None and sketch['edges'][first].get('text') == sketch['edges'][second].get('text'):
                continue      # two letters of one text: how they sit is the font's doing
            ignore = [points[n] for n in shared_points[first] & shared_points[second] if n in points]
            hit = _polylines_cross(samples[first], samples[second], ignore)
            if hit:
                crossings.append({'edges': [first, second], 'at': hit})
            if len(crossings) >= 50:
                break
    return {'loose_ends': loose, 'branches': branches, 'crossings': crossings}


def _polylines_cross(first, second, ignore, tolerance=1e-9):
    if len(first) * len(second) > 400:      # all pairs at once; only where two pieces meet is it looked at one by one
        import numpy as np
        a, b = np.asarray(first, float), np.asarray(second, float)
        (p, dp), (r, dr) = (a[:-1, None], np.diff(a, axis=0)[:, None]), (b[None, :-1], np.diff(b, axis=0)[None])
        d = dp[..., 0] * dr[..., 1] - dp[..., 1] * dr[..., 0]
        with np.errstate(divide='ignore', invalid='ignore'):
            t = ((r[..., 0] - p[..., 0]) * dr[..., 1] - (r[..., 1] - p[..., 1]) * dr[..., 0]) / d
            w = ((r[..., 0] - p[..., 0]) * dp[..., 1] - (r[..., 1] - p[..., 1]) * dp[..., 0]) / d
        for i, j in np.argwhere((np.abs(d) >= 1e-20) & (t >= -tolerance) & (t <= 1 + tolerance) & (w >= -tolerance) & (w <= 1 + tolerance)):
            at = [first[i][0] + float(t[i, j]) * (first[i + 1][0] - first[i][0]), first[i][1] + float(t[i, j]) * (first[i + 1][1] - first[i][1])]
            if all(math.dist(at, spot) > 1e-6 for spot in ignore):
                return at
        return None
    for p, q in zip(first, first[1:]):
        for r, s in zip(second, second[1:]):
            d = (q[0] - p[0]) * (s[1] - r[1]) - (q[1] - p[1]) * (s[0] - r[0])
            if abs(d) < 1e-20:
                continue
            t = ((r[0] - p[0]) * (s[1] - r[1]) - (r[1] - p[1]) * (s[0] - r[0])) / d
            w = ((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / d
            if -tolerance <= t <= 1 + tolerance and -tolerance <= w <= 1 + tolerance:
                at = [p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])]
                if all(math.dist(at, spot) > 1e-6 for spot in ignore):
                    return at
    return None
