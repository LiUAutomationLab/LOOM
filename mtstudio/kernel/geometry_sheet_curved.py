"""Edge flange and hem on a CURVED sheet edge, or on a chain of edges at least one of which is curved.

The straight-edge flange (geometry_sheet.flanges) extrudes its bend section along a line. Along a curve the same section (an arc of the
inside bend radius, one of radius + thickness, and the flat flange) is swept along the edge with the sheet's face normal held fixed, as a
swept flange's is (geometry_sheet_swept: make_swept, attach), so every option that is about the section works the same: length (measured
from any of lengthFrom), angle up to 180 degrees (330 for a rolled hem), bendRadius, flip, position and setBack (the sheet is cut back along
the edge by sweeping a strip), and startInset / endInset (the path is shortened by that much arc length, with a relief beside each end).
Picks that join end to end are one flange, mitred where a curved edge runs on into a straight one, and may close into a loop (the whole rim
of a cut-out: a flanged cutout); picks on straight edges that touch no curved pick are left to the straight-edge flange.

Flat pattern: the flange lies in the strip its edge sweeps when moved out by the developed length (the bend allowance plus the flat), as
the blank of a stretch or shrink flange is laid out. The material of a curved flange is stretched (convex edge) or shrunk (concave edge)
when it is formed, so the blank's volume is not the folded part's: on an edge of radius R a 90 degree flange of developed width w gains
or loses about w^2 / (2 R) per unit length of edge.
"""
import math

from mtstudio.kernel.geometry_sheet_swept import OVERLAP, _add, _cross, _dot, _ends, _mul, _straight, _sub, _unit, attach, edge_chain

TOLERANCE = 1e-9


# ---------------------------------------------------------------- which picks are curved
def _flange_edges(shape, thickness):
    """The edges a flange can run along: not the short straight edges across the thickness."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    from mtstudio.kernel.geometry_kernel import _unique_edges
    out = []
    for edge in _unique_edges(shape):
        a, b = _ends(edge)
        if BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line and abs(math.dist(a, b) - thickness) <= 0.01 * thickness:
            continue
        out.append(edge)
    return out


def _is_curved(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    from mtstudio.kernel.geometry_sheet_swept import _samples
    if BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line:
        return False
    return not _straight(_samples(edge, 16))      # a spline that is a straight line is a straight edge


def split_picks(shape, points, facings, thickness):
    """(straight, groups): the indices of picks on straight edges that touch no curved pick, and the groups of pick indices (each joined end to end
    through their edges, with at least one curved edge) that are flanged along a curve. Every group is one flange."""
    from mtstudio.kernel.geometry_kernel import _nearest_edges
    edges = _flange_edges(shape, thickness)
    found = []
    for point, way in zip(points, facings):
        near = _nearest_edges(shape, edges, [point], [way] if way else None)
        found.append(near[0] if len(near) == 1 else None)
    if not any(edge is not None and _is_curved(edge) for edge in found):
        return list(range(len(points))), []
    gap = 1e-6 + 1e-3 * thickness
    ends = [_ends(edge) if edge is not None else None for edge in found]

    def touch(i, j):
        if found[i] is None or found[j] is None:
            return False
        if found[i].IsSame(found[j]):
            return True
        return any(math.dist(p, q) < gap for p in ends[i] for q in ends[j])
    group_of = list(range(len(points)))      # union-find over the picks

    def root(i):
        while group_of[i] != i:
            group_of[i] = group_of[group_of[i]]
            i = group_of[i]
        return i
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            if touch(i, j):
                group_of[root(i)] = root(j)
    groups = {}
    for i in range(len(points)):
        groups.setdefault(root(i), []).append(i)
    straight, curved = [], []
    for members in groups.values():
        if any(found[i] is not None and _is_curved(found[i]) for i in members):
            curved.append(sorted(members))
        else:
            straight += members
    return sorted(straight), curved


# ---------------------------------------------------------------- the section
def section(spec, thickness, overlap):
    """The closed outline, in the plane square to the edge (a along the sheet's outward direction, b along the face normal the flange bends toward,
    the sheet's mid-plane at b = 0), as make_swept takes it: ('line', p, q) and ('arc', p, mid, q).
    kind bend: the bend starts at a = start (0 at the edge; negative when set back) on the inside radius about (start, t/2 + radius), turns by angle,
    and runs on flat for length; it starts `overlap` further back inside the sheet. kind strip: the rectangle from a = start to a = end through
    the thickness and a little more (the piece a set-back cuts away)."""
    t = thickness
    half = t / 2
    if spec['kind'] == 'strip':
        low, high, margin = spec['start'], spec['end'], 0.01 * t
        corners = [(low, -half - margin), (high, -half - margin), (high, half + margin), (low, half + margin)]
        return [('line', corners[i], corners[(i + 1) % 4]) for i in range(4)]
    r, angle, length, s0 = spec['radius'], spec['angle'], spec['length'], spec['start']
    centre = (s0, half + r)

    def on(radius, phi):
        return (centre[0] + radius * math.sin(phi), centre[1] - radius * math.cos(phi))
    f = (math.cos(angle), math.sin(angle))
    inner_end, outer_end = on(r, angle), on(r + t, angle)
    inner_tip = (inner_end[0] + length * f[0], inner_end[1] + length * f[1])
    outer_tip = (outer_end[0] + length * f[0], outer_end[1] + length * f[1])
    back = s0 - overlap
    return [('arc', on(r, 0.0), on(r, angle / 2), inner_end),
            ('line', inner_end, inner_tip), ('line', inner_tip, outer_tip), ('line', outer_tip, outer_end),
            ('arc', outer_end, on(r + t, angle / 2), on(r + t, 0.0)),
            ('line', on(r + t, 0.0), (back, -half)), ('line', (back, -half), (back, half)), ('line', (back, half), on(r, 0.0))]


# ---------------------------------------------------------------- the path
def _path_length(segments):
    return sum(math.dist(a, b) for segment in segments for a, b in zip(segment['points'], segment['points'][1:]))


def trim_segments(segments, start, end):
    """The path shortened by `start` from its first point and `end` from its last (arc length along the samples)."""
    total = _path_length(segments)
    if start + end >= total - TOLERANCE:
        raise ValueError(f'The insets ({start * 1000:g} + {end * 1000:g} mm) leave nothing of edges {total * 1000:g} mm long')
    keep_from, keep_to = start, total - end
    out, walked = [], 0.0
    for segment in segments:
        points, kept = segment['points'], []
        for a, b in zip(points, points[1:]):
            step = math.dist(a, b)
            lo, hi = walked, walked + step
            if hi >= keep_from - TOLERANCE and lo <= keep_to + TOLERANCE and step > TOLERANCE:
                u0 = max(0.0, (keep_from - lo) / step)
                u1 = min(1.0, (keep_to - lo) / step)
                p, q = _add(a, _mul(u0, _sub(b, a))), _add(a, _mul(u1, _sub(b, a)))
                if not kept:
                    kept.append(p)
                if math.dist(kept[-1], q) > 1e-9:
                    kept.append(q)
            walked = hi
        if len(kept) >= 2:
            out.append({'points': kept, 'line': segment['line'] or len(kept) == 2 and _straight(kept)})
    return out


def _flow(segments, n, o):
    """+1 when o (the outward direction at the start of the path) is n x the path's direction there, -1 when it is the other way: the same all along."""
    first = segments[0]['points']
    return 1.0 if _dot(o, _cross(n, _unit(_sub(first[1], first[0])))) > 0 else -1.0


def _frame_at(segments, n, flow, which):
    """(point, direction the path runs there, outward o) at the first or last point of the path."""
    points = segments[0]['points'] if which == 'start' else segments[-1]['points']
    p, tangent = (points[0], _unit(_sub(points[1], points[0]))) if which == 'start' else (points[-1], _unit(_sub(points[-1], points[-2])))
    return p, tangent, _mul(flow, _unit(_cross(n, tangent)))


def setback_cut(segments, o, n, shift, thickness):
    """The piece of sheet a set-back takes away: the band between the edge moved `shift` in and moved two thicknesses out, through the thickness
    (a prism of that outline, a ring for a closed round edge; more robust than a swept strip)."""
    from mtstudio.kernel.geometry_sheet_swept import flat_strip, ring, strip_spec
    t, margin = thickness, 0.01 * thickness
    outline = flat_strip(segments, o, n, 2 * t, shift + 0.5 * t)      # half a thickness further in, under the flange's own overlap: no faces nearly one
    lift = _mul(margin, n)
    polygon = [_add(p, lift) for p in outline]
    flat = {'polygon': polygon, 'vector': _mul(-(t + 2 * margin), n)}
    path = [p for segment in segments for p in segment['points']]
    if math.dist(path[0], path[-1]) < 1e-6 + 1e-3 * t:
        flat = ring(flat, n)
    return strip_spec(flat)


def _circle_centre(segments, n, thickness):
    """The centre when the path is one whole circle about the face normal (a disc's rim, a round cut-out), else None."""
    if len(segments) != 1 or segments[0]['line']:
        return None
    points = segments[0]['points']
    if math.dist(points[0], points[-1]) > 1e-6 + 1e-3 * thickness:
        return None
    a, b, c = points[0], points[len(points) // 3], points[2 * len(points) // 3]
    ab, ac = _sub(b, a), _sub(c, a)
    w = _cross(ab, ac)
    size = _dot(w, w)
    if size < 1e-24:
        return None
    centre = _add(a, _mul(1 / (2 * size), _add(_mul(_dot(ac, ac), _cross(w, ab)), _mul(_dot(ab, ab), _cross(ac, w)))))
    radius = math.dist(centre, a)
    if any(abs(math.dist(centre, p) - radius) > 1e-7 + 1e-6 * radius for p in points) or abs(_dot(_unit(w), n)) < 0.999:
        return None
    return centre


# ---------------------------------------------------------------- the flange
def curved_flange(solid, picks, *, length, angle, radius, shift, insets, relief, relief_width, relief_depth, flip, what, straight=False, table='', k=None):
    """One flange along the chain of edges nearest the `picks` (raw `at` items, at least one on a curved edge), joined to the sheet `solid`."""
    from mtstudio.kernel.geometry_kernel import _facing_of, _point, shape_of
    from mtstudio.kernel.geometry_sheet import _relief_cuts, bend_allowance, sheet_of
    sheet = sheet_of(solid)
    t = sheet['thickness']
    shape = shape_of(solid)
    points = [list(_point(p, 'at')) for p in picks]
    facings = _facing_of(picks) or [None] * len(points)
    hint = list(sheet['normal']) if straight else None      # straight: the edges may all be straight (a flanged cutout's rim)
    segments, o, n, _ = edge_chain(shape, points, t, facings, closed=True, normal=hint)
    if flip:      # the same edges on the far face of the sheet: the flange bends the other way
        segments, o, n, _ = edge_chain(shape, [_add(p, _mul(-t, n)) for p in points], t, None, closed=True, normal=hint)
    if abs(_dot(n, sheet['normal'])) < 0.999:
        raise ValueError(f'{what} on a curved edge works on an edge of the base (the sheet as first drawn), not on an edge of a flange')
    flow = _flow(segments, n, o)
    if insets['start'] > TOLERANCE or insets['end'] > TOLERANCE:
        segments = trim_segments(segments, insets['start'], insets['end'])
        o = _frame_at(segments, n, flow, 'start')[2]
    origin = _sub(segments[0]['points'][0], _mul(t / 2, n))
    bend = {'kind': 'bend', 'radius': radius, 'angle': angle, 'length': length, 'start': -shift}
    extent = radius + t + length + shift
    piece = {'op': 'sheet_swept', 'segments': segments, 'origin': origin, 'o': o, 'n': n, 'section': bend, 'extent': extent, 'radius': radius,
             'thickness': t, 'overlap': OVERLAP * t}
    centre = _circle_centre(segments, n, t)
    if centre is not None:      # revolved; the section square to the circle (radial), not along the first chord
        radial = _unit(_sub(segments[0]['points'][0], centre))
        o = radial if _dot(radial, o) > 0 else _mul(-1, radial)
        piece.update({'axis': [centre, n], 'o': o})
    cuts = []
    if shift > TOLERANCE:      # the sheet cut back along the edge to where the bend starts
        cuts.append(setback_cut(segments, o, n, shift, t))
    if relief != 'none':      # a notch beside each end that stops short of its edge (as the straight flange's, square to the path there)
        for which in ('start', 'end'):
            if insets[which] > TOLERANCE:
                p, tangent, outward = _frame_at(segments, n, flow, which)
                frame = {'thickness': t, 'd': tangent, 'o': outward, 'n': n, 'start': p, 'width': 0.0}
                cuts += _relief_cuts(frame, [which], 'rectangular' if relief == 'tear' else relief, relief_width, relief_depth)
    allowance = bend_allowance({'angle': angle, 'radius': radius, 'thickness': t, 'k': sheet['k'] if k is None else k, 'allow90': sheet.get('allow90') if k is None else None,
                                'table': table or (sheet.get('table') if k is None else '')})      # the feature's bend table, else its own kFactor (SM-017), else the part's (SM-001)
    reach = -shift + allowance + length
    record = {'kind': 'edge flange' if what == 'Edge flange' else 'hem', 'radius': radius, 'angle': angle, 'length': length, 'shift': shift,
              'allowance': allowance, 'edgeLength': _path_length(segments)}
    return attach(solid, sheet, segments, o, n, piece, extent + 3 * t, reach, record, cuts)


# ---------------------------------------------------------------- flanged cutout
def _rim_points(profile, top_point, normal):
    """A point on each edge of the profile's outline, moved along the sheet normal onto the face the flange stands up from."""
    from mtstudio.kernel.geometry_kernel import _point
    def onto(p):
        return _sub(p, _mul(_dot(_sub(p, top_point), normal), normal))
    out = []
    if 'loops' in profile:
        if len(profile['loops']) != 1:
            raise ValueError('A flanged cutout takes a profile of one closed outline')
        for segment in profile['loops'][0]:
            kind = segment.get('kind')
            if kind == 'line':
                out.append(_mul(0.5, _add(segment['a'], segment['b'])))
            elif kind == 'arc':
                out.append(list(segment['m']))
            elif kind == 'circle':
                centre, radius = list(segment['center']), segment['radius']
                axis = [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0]
                side = _unit(_cross(normal, axis))
                out.append(_add(centre, _mul(radius, side)))
            elif kind == 'spline':
                points = segment['points']
                out.append(list(points[len(points) // 2]))
            else:
                raise ValueError(f'A flanged cutout cannot follow a {kind} in its outline: use lines, arcs, circles or splines')
    else:
        points = [list(_point(p, 'profile')) for p in profile.get('points') or []]
        if len(points) < 3:
            raise ValueError('A flanged cutout needs a closed outline of at least three points')
        out = [_mul(0.5, _add(a, b)) for a, b in zip(points, points[1:] + points[:1])]
    return [onto(p) for p in out]


def flanged_cutout(raw):
    """A flanged cutout (CATIA's): the profile cut through the sheet along the plane's normal and a flange of `height` standing round the whole rim,
    turned by `angle`, toward the face the sheet's normal points to (flip: the other way)."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_sheet import sheet_of
    from mtstudio.kernel.geometry_sheet_more import normal_cut
    solid = raw['sheet']
    sheet = sheet_of(solid)
    t = sheet['thickness']
    height = _num(raw['height'], 'height', positive=True)
    angle = _num(raw.get('angle') or math.pi / 2, 'angle')
    if not math.radians(1) <= angle <= math.radians(135):
        raise ValueError('The flange of a flanged cutout turns 1 to 135 degrees')
    radius = _num(raw.get('bendRadius') or 0.0, 'bendRadius', nonnegative=True) or sheet['radius']
    flip = bool(raw.get('flip'))
    cut = normal_cut({'sheet': solid, 'profile': raw['profile'], 'plane': raw['plane']})
    normal = list(sheet['normal'])
    top = _add(sheet['origin'], _mul(0.0 if flip else t, normal))
    picks = [{'coordinates': p} for p in _rim_points(raw['profile'], top, normal)]
    return curved_flange(cut, picks, length=height, angle=angle, radius=radius, shift=0.0, insets={'start': 0.0, 'end': 0.0}, relief='none',
                         relief_width=0.0, relief_depth=0.0, flip=False, what='Flanged cutout', straight=True)
