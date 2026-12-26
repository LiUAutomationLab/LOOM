"""Weldments: structural members cut from standard profiles along lines, joined at their ends.

A member is a profile (SHS, RHS, CHS, angle, channel, I, T, flat bar) swept straight along a line, centred on it, its
height side along world Z (along X for a vertical member) and turned about its own axis by `rotation`. Where members
meet they are cut so they fit, the way a fabricator cuts stock:

- two members ending at the same point: mitred on the plane between them (corner "miter"), or the first runs through
  and the second stops at its face (corner "butt");
- a member ending on another member's side (a T): it stops at that member's face;
- three or more ends at one point: mitred all round (each member keeps the part nearest its own line), or butted in path order: each member stops
  at the faces of the ones before it. Two of them in one line (a rail with a joint in it) stay whole in a mitred corner and the rest stop at their face.

Each member carries its cut-list record as properties (Stock, Cut length, End cuts), so the Make tab's cut list and the
bill of materials can read them, and a material for its mass.
"""
from __future__ import annotations
from mtstudio.kernel.kernel_options import moved_shape

import math

from mtstudio.kernel.geometry_extrusion import TOLERANCE

PROFILES = ('SHS', 'RHS', 'CHS', 'angle', 'channel', 'I', 'T', 'flat')
CORNERS = ('miter', 'butt', 'butt2', 'none')
TEES = ('square', 'cope')


def _add(*vectors):
    return [sum(c) for c in zip(*vectors)]


def _mul(k, v):
    return [k * c for c in v]


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(v):
    length = math.sqrt(_dot(v, v))
    return [c / length for c in v]


def _mm(value):
    return f'{value * 1000:.4g}'


# ---------------------------------------------------------------- standard profiles
def library_profile(name):
    """(profile, width, height, wall, flange) in metres of a standard size (the table of geometry_frame_sections), or an error that offers the near names."""
    from mtstudio.kernel.geometry_frame_sections import KEYS, profile_row
    known, row = profile_row(name)
    if row['profile'] == 'custom':
        raise ValueError(f'{known} is drawn by its outline: it has no wall or flange')
    return known, (row['profile'], *(row[key] for key in KEYS))


# ---------------------------------------------------------------- sections
def section_outline(profile, width, height, wall, flange):
    """The section as (outer polygon, holes as polygons, or ('circle', r_out, r_in)) in (side, up) coordinates, centred."""
    w, h, tw, tf = width / 2, height / 2, wall, flange or wall
    if profile == 'CHS':
        return ('circle', w, w - tw if tw > 0 else 0.0)
    if profile in ('SHS', 'RHS'):
        outer = [(-w, -h), (w, -h), (w, h), (-w, h)]
        inner = [(-w + tw, -h + tw), (w - tw, -h + tw), (w - tw, h - tw), (-w + tw, h - tw)] if tw > 0 else None
        return (outer, [inner] if inner else [])
    if profile == 'flat':
        return ([(-w, -h), (w, -h), (w, h), (-w, h)], [])
    if profile == 'angle':      # legs along the bottom and up the left side
        return ([(-w, -h), (w, -h), (w, -h + tw), (-w + tw, -h + tw), (-w + tw, h), (-w, h)], [])
    if profile == 'channel':    # web on the left, flanges top and bottom opening to the right
        return ([(-w, -h), (w, -h), (w, -h + tf), (-w + tw, -h + tf), (-w + tw, h - tf), (w, h - tf), (w, h), (-w, h)], [])
    if profile == 'I':
        return ([(-w, -h), (w, -h), (w, -h + tf), (tw / 2, -h + tf), (tw / 2, h - tf), (w, h - tf), (w, h), (-w, h), (-w, h - tf),
                 (-tw / 2, h - tf), (-tw / 2, -h + tf), (-w, -h + tf)], [])
    return ([(-w, h), (-w, h - tf), (-tw / 2, h - tf), (-tw / 2, -h), (tw / 2, -h), (tw / 2, h - tf), (w, h - tf), (w, h)], [])   # T


def stock_name(profile, width, height, wall, flange):
    tf = flange or wall
    return {'SHS': f'SHS {_mm(width)} x {_mm(width)} x {_mm(wall)}', 'RHS': f'RHS {_mm(height)} x {_mm(width)} x {_mm(wall)}',
            'CHS': f'CHS {_mm(width)} x {_mm(wall)}', 'angle': f'L {_mm(width)} x {_mm(height)} x {_mm(wall)}',
            'channel': f'C {_mm(height)} x {_mm(width)} x {_mm(wall)}/{_mm(tf)}', 'I': f'I {_mm(height)} x {_mm(width)} x {_mm(wall)}/{_mm(tf)}',
            'T': f'T {_mm(width)} x {_mm(height)} x {_mm(wall)}/{_mm(tf)}', 'flat': f'FL {_mm(width)} x {_mm(height)}'}[profile]


def _check_section(profile, width, height, wall, flange):
    if profile not in PROFILES:
        raise ValueError(f"profile must be one of: {', '.join(PROFILES)}")
    tf = flange or wall
    if profile in ('SHS', 'RHS') and wall > 0 and 2 * wall >= min(width, height):
        raise ValueError('The wall must be less than half the width and the height (0 makes a solid bar)')
    if profile == 'CHS' and 2 * wall >= width:
        raise ValueError('The wall must be less than half the diameter (width)')
    if profile in ('angle', 'channel', 'I', 'T') and (wall <= 0 or wall >= width or wall >= height or 2 * tf >= height and profile in ('channel', 'I')
                                                      or tf >= height):
        raise ValueError(f'The {profile} needs a wall (and flange) thickness smaller than its width and height')


def frame_axes(start, end, rotation):
    """(axis, side, up) of a member: up is world Z (X for a vertical member), turned by rotation about the axis."""
    axis = _unit(_sub(end, start))
    reference = [1.0, 0.0, 0.0] if abs(axis[2]) > 0.999 else [0.0, 0.0, 1.0]
    side = _unit(_cross(reference, axis))
    up = _cross(axis, side)
    c, s = math.cos(rotation), math.sin(rotation)
    return axis, _add(_mul(c, side), _mul(s, up)), _add(_mul(-s, side), _mul(c, up))


ANCHORS = ('centre', 'centroid', 'top left', 'top centre', 'top right', 'middle left', 'middle right', 'bottom left', 'bottom centre', 'bottom right')
MIRRORS = ('none', 'horizontal', 'vertical')


def _polygon_centroid(points):
    area = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
        cross = x0 * y1 - x1 * y0
        area += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    return (cx / (3 * area), cy / (3 * area)) if abs(area) > 1e-18 else (0.0, 0.0)


def section_shift(profile, width, height, wall, flange, anchor, mirror):
    """How far the section is moved in its (side, up) plane so the anchor point lies on the path: the middle of its box (centre), its
    area centroid, or one of the eight other points of its box. The section is mirrored first (horizontal: side for side, vertical: up for
    down)."""
    if anchor == 'centre':
        return [0.0, 0.0]
    if anchor == 'centroid':
        outline = section_outline(profile, width, height, wall, flange) if profile != 'custom' else ('circle',)
        if outline[0] == 'circle':
            return [0.0, 0.0]
        sign_u, sign_v = (-1.0 if mirror == 'horizontal' else 1.0), (-1.0 if mirror == 'vertical' else 1.0)
        cx, cy = _polygon_centroid([(sign_u * u, sign_v * v) for u, v in outline[0]])
        return [-cx, -cy]
    vertical, horizontal = anchor.split(' ')
    du = {'left': width / 2, 'centre': 0.0, 'right': -width / 2}[horizontal]
    dv = {'top': -height / 2, 'middle': 0.0, 'bottom': height / 2}[vertical]
    return [du, dv]


def member_face(s, base, axis, side, up):
    """The Open CASCADE face of a member's section placed at `base` in the plane square to `axis` (its side and up directions)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
    from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt
    from mtstudio.kernel.occ_compat import occ_wire
    du, dv = s.get('shift') or (0.0, 0.0)
    flip_u, flip_v = (-1.0 if s.get('mirror') == 'horizontal' else 1.0), (-1.0 if s.get('mirror') == 'vertical' else 1.0)
    if s.get('custom'):
        return _custom_face(s, base, side, up, axis)
    outline = section_outline(s['profile'], s['width'], s['height'], s['wall'], s['flange'])

    def place(u, v):
        return gp_Pnt(*_add(base, _mul(flip_u * u + du, side), _mul(flip_v * v + dv, up)))

    def polygon(points):
        maker = BRepBuilderAPI_MakePolygon()
        for u, v in points:
            maker.Add(place(u, v))
        maker.Close()
        return maker.Wire()
    if outline[0] == 'circle':
        def ring(radius):
            return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(place(0.0, 0.0), gp_Dir(*axis)), radius)).Edge()).Wire()
        face = BRepBuilderAPI_MakeFace(ring(outline[1]), True)
        if outline[2] > 0:
            face.Add(occ_wire(ring(outline[2]).Reversed()))
    else:
        face = BRepBuilderAPI_MakeFace(polygon(outline[0]), True)
        for hole in outline[1]:
            face.Add(occ_wire(polygon(hole).Reversed()))
    return face.Face()


def make_member(s):
    """Open CASCADE prism of a member's section from start (moved back by ext0) to end (moved on by ext1)."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    axis, side, up = frame_axes(s['start'], s['end'], s['rotation'])
    base = _add(s['start'], _mul(-s['ext0'], axis))
    vector = _mul(math.dist(s['start'], s['end']) + s['ext0'] + s['ext1'], axis)
    return BRepPrimAPI_MakePrism(member_face(s, base, axis, side, up), gp_Vec(*vector)).Shape()


# ---------------------------------------------------------------- drawn (custom) sections
def _section_points(segment):
    """The model-space points that bound a segment of a section's outline (for its extent)."""
    kind = segment['kind']
    if kind == 'line':
        return [segment['a'], segment['b']]
    if kind == 'arc':
        return [segment['a'], segment['m'], segment['b']]
    if kind == 'circle':
        c, r = segment['center'], segment['radius']
        return [[c[0] + dx * r, c[1] + dy * r, c[2] + dz * r] for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    return [list(p) for p in segment['points']]


def _custom_section(profile):
    """A drawn section (a sketch's profile, or a closed polygon) as 2D outline loops centred on its extent, with its width and height. The loops are lists of
    segments in (side, up) coordinates of a member: lines, arcs through a middle point, circles and splines through points."""
    from mtstudio.kernel.sketch import plane_basis
    if 'loops' in profile:
        loops, normal = profile['loops'], list(profile['normal'])
    elif profile.get('points'):
        pts = [list(p['coordinates']) for p in profile['points']]
        loops = [[{'kind': 'line', 'a': pts[i], 'b': pts[(i + 1) % len(pts)]} for i in range(len(pts))]]
        edge1, edge2 = _sub(pts[1], pts[0]), _sub(pts[2], pts[0])
        normal = _unit(_cross(edge1, edge2))
    else:
        raise ValueError('The section is not a closed profile: draw one with a sketch or Closed polygon profile')
    u, v, _ = plane_basis(normal)
    everything = [p for loop in loops for segment in loop for p in _section_points(segment)]
    xs, ys = [_dot(p, u) for p in everything], [_dot(p, v) for p in everything]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    flat = lambda p: [_dot(p, u) - cx, _dot(p, v) - cy]
    mapped = []
    for loop in loops:
        out = []
        for segment in loop:
            kind = segment['kind']
            if kind == 'line':
                out.append({'kind': 'line', 'a': flat(segment['a']), 'b': flat(segment['b'])})
            elif kind == 'arc':
                out.append({'kind': 'arc', 'a': flat(segment['a']), 'm': flat(segment['m']), 'b': flat(segment['b'])})
            elif kind == 'circle':
                out.append({'kind': 'circle', 'center': flat(segment['center']), 'radius': segment['radius']})
            else:
                out.append({'kind': 'spline', 'points': [flat(p) for p in segment['points']], 'closed': segment.get('closed', False)})
        mapped.append(out)
    width, height = max(xs) - min(xs), max(ys) - min(ys)
    if width <= TOLERANCE or height <= TOLERANCE:
        raise ValueError('The section has no area')
    return {'loops': mapped, 'width': width, 'height': height}


def _custom_face(s, base, side, up, axis):
    """The face of a drawn section: its 2D loops placed in the member's (side, up) plane at `base`."""
    from mtstudio.kernel.geometry_kernel import _sketch_face

    du, dv = s.get('shift') or (0.0, 0.0)
    flip_u, flip_v = (-1.0 if s.get('mirror') == 'horizontal' else 1.0), (-1.0 if s.get('mirror') == 'vertical' else 1.0)

    def place(p):
        return _add(base, _mul(flip_u * p[0] + du, side), _mul(flip_v * p[1] + dv, up))
    loops = []
    for loop in s['custom']:
        out = []
        for segment in loop:
            kind = segment['kind']
            if kind == 'line':
                out.append({'kind': 'line', 'a': place(segment['a']), 'b': place(segment['b'])})
            elif kind == 'arc':
                out.append({'kind': 'arc', 'a': place(segment['a']), 'm': place(segment['m']), 'b': place(segment['b'])})
            elif kind == 'circle':
                out.append({'kind': 'circle', 'center': place(segment['center']), 'radius': segment['radius']})
            else:
                out.append({'kind': 'spline', 'points': [place(p) for p in segment['points']], 'closed': segment.get('closed', False)})
        loops.append(out)
    return _sketch_face(loops, axis)


def _reach(member, direction, which=None):
    """How far a member's section reaches from its path along a direction (its half-size seen that way, plus how far an anchor other than the centre
    moves the section that way). which: the end (0 start, 1 end) whose frame counts, for a curved member."""
    side, up = member['side'], member['up']
    if which is not None and member.get('frames'):
        _, side, up = member['frames'][which]
    du, dv = member.get('shift') or (0.0, 0.0)
    moved_by = du * _dot(direction, side) + dv * _dot(direction, up)
    if member['profile'] == 'CHS':
        return moved_by + member['width'] / 2
    return moved_by + abs(_dot(direction, side)) * member['width'] / 2 + abs(_dot(direction, up)) * member['height'] / 2


def _travel(member, which):
    """The direction a member runs at an end (start to end): its axis, or the curve's tangent there."""
    return member['tangents'][which] if member.get('tangents') else member['axis']


# ---------------------------------------------------------------- members along curves
def _rotated(vector, a, b):
    """The vector turned by the shortest rotation that takes unit direction a to unit direction b (a planar path's frame follows its tangent so)."""
    from OCP.gp import gp_Quaternion, gp_Vec
    turn = gp_Quaternion(gp_Vec(*a), gp_Vec(*b))
    q = turn.Multiply(gp_Vec(*vector))
    return [q.X(), q.Y(), q.Z()]


def curved_path(curve, rotation, name='curve'):
    """A member's path along any curve: its ends, the tangents there (start to end), the section frame at each end and the developed length.
    The section starts square to the curve with the frame a straight member along the start tangent would have, and is carried along the curve
    without twisting (corrected Frenet), so on a planar curve it turns with the tangent about the plane's normal."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_surface_recipes import curve_recipe, curve_wire
    recipe = curve_recipe(curve, name)
    if recipe.get('closed'):
        raise ValueError(f'A member runs along an open curve: {name} is closed')
    adaptor = BRepAdaptor_CompCurve(curve_wire(recipe))
    ends, tangents = [], []
    for parameter in (adaptor.FirstParameter(), adaptor.LastParameter()):
        p, d = gp_Pnt(), gp_Vec()
        adaptor.D1(parameter, p, d)
        ends.append([p.X(), p.Y(), p.Z()])
        tangents.append(_unit([d.X(), d.Y(), d.Z()]))
    length = GCPnts_AbscissaPoint.Length_s(adaptor)
    if length <= TOLERANCE:
        raise ValueError(f'{name} has no length')
    axis, side, up = frame_axes(ends[0], _add(ends[0], tangents[0]), rotation)
    frames = [(axis, side, up), (tangents[1], _rotated(side, tangents[0], tangents[1]), _rotated(up, tangents[0], tangents[1]))]
    return {'start': ends[0], 'end': ends[1], 'axis': axis, 'side': side, 'up': up, 'tangents': tangents, 'frames': frames, 'length': length, 'path': recipe}


def make_curved_member(s):
    """Open CASCADE solid of a member's section swept along its curve (BRepOffsetAPI_MakePipe, corrected Frenet), with straight runs of ext0
    before the start and ext1 past the end along the end tangents, so mitre and butt cuts have material to trim."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
    from OCP.GeomFill import GeomFill_IsCorrectedFrenet
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_surface_recipes import curve_edges
    info = curved_path({'curve_spec': s['path']}, s['rotation'])
    t0, t1 = info['tangents']
    wire = BRepBuilderAPI_MakeWire()
    start = _add(info['start'], _mul(-s['ext0'], t0))
    if s['ext0'] > TOLERANCE:
        wire.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*start), gp_Pnt(*info['start'])).Edge())
    for edge in curve_edges(info['path']):
        wire.Add(edge)
    if s['ext1'] > TOLERANCE:
        wire.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*info['end']), gp_Pnt(*_add(info['end'], _mul(s['ext1'], t1)))).Edge())
    if not wire.IsDone():
        raise ValueError('The member path could not be joined into one wire')
    face = member_face(s, start, info['axis'], info['side'], info['up'])
    pipe = BRepOffsetAPI_MakePipe(wire.Wire(), face, GeomFill_IsCorrectedFrenet, False)
    pipe.Build()
    if not pipe.IsDone():
        raise ValueError('The section could not be swept along the curve: it may be too tight for the section')
    return pipe.Shape()


# ---------------------------------------------------------------- the operation
def structural_members(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _line, _num, native_solid, op_assign_material
    from mtstudio.kernel.geometry_frame_sections import KEYS, drawn_section, profile_row, true_section, welded_tube_radius
    custom, row = _custom_section(raw['section']) if raw.get('section') else None, None
    named = '' if custom else str(raw.get('size') or '').strip()
    if custom:   # a drawn section: its bounding box stands for its size at the joints
        profile, width, height, wall, flange = 'custom', custom['width'], custom['height'], 0.0, 0.0
        stock = str(raw.get('name') or '').strip() or f"Custom {_mm(width)} x {_mm(height)}"
    elif named:   # a size of the table sets the whole section; one given by its outline is a drawn section from here on
        stock, row = profile_row(named)
        if row['profile'] == 'custom':
            custom = drawn_section(row)
            profile, width, height, wall, flange = 'custom', custom['width'], custom['height'], 0.0, 0.0
        else:
            profile, width, height, wall, flange = (row[key] for key in ('profile', *KEYS))
    else:
        profile = str(raw.get('profile') or 'SHS').strip()
        profile = next((name for name in PROFILES if name.lower() == profile.lower()), profile)
        width = _num(raw['width'], 'width', positive=True)
        height = _num(raw['height'], 'height', nonnegative=True) or width
        if profile in ('SHS', 'CHS'):
            height = width
        wall = _num(raw['wall'], 'wall', nonnegative=True)
        flange = _num(raw.get('flange', 0.0), 'flange', nonnegative=True)
        stock = None
    rotation = _num(raw.get('rotation', 0.0), 'rotation')
    corner = str(raw.get('corner') or 'miter').strip().lower()
    if corner not in CORNERS:
        raise ValueError(f"corner must be one of: {', '.join(CORNERS)}")
    tee = str(raw.get('tee') or 'square').strip().lower()
    if tee not in TEES:
        raise ValueError(f"tee must be one of: {', '.join(TEES)}")
    gap = _num(raw.get('gap', 0.0), 'gap', nonnegative=True)
    # One treatment per corner (audit WD-001, 2026-12-08: one corner style for the whole frame): the joints where two ends meet, in path order;
    # an empty entry, or a corner past the list's end, takes `corner`.
    each = [str(value or '').strip().lower() for value in (raw.get('corners') or [])]
    for number, value in enumerate(each, 1):
        if value and value not in CORNERS:
            raise ValueError(f"corners: corner {number} is '{value}': each must be one of {', '.join(CORNERS)}, or empty for corner")
    anchor = str(raw.get('anchor') or 'centre').strip().lower().replace('center', 'centre')
    if anchor not in ANCHORS:
        raise ValueError(f"anchor must be one of: {', '.join(ANCHORS)}")
    mirror = str(raw.get('mirror') or 'none').strip().lower()
    if mirror not in MIRRORS:
        raise ValueError(f"mirror must be one of: {', '.join(MIRRORS)}")
    stock_length = _num(raw.get('stockLength', 6.0), 'stockLength', positive=True)
    kerf = _num(raw.get('kerf', 0.003), 'kerf', nonnegative=True)
    if not custom:
        _check_section(profile, width, height, wall, flange)
    lines = raw.get('paths') or []
    curves = raw.get('curves') or []
    if not lines and not curves:
        raise ValueError('Structural members need at least one line or curve to run along (paths, curves)')
    shift = section_shift(profile, width, height, wall, flange, anchor, mirror)
    members = []
    for line in lines:
        start, end = _line(line, 'path')
        axis, side, up = frame_axes(start, end, rotation)
        members.append({'start': list(start), 'end': list(end), 'axis': axis, 'side': side, 'up': up, 'profile': profile, 'width': width, 'rotation': rotation,
                        'height': height, 'wall': wall, 'flange': flange, 'ext': [0.0, 0.0], 'cuts': [[], []], 'copes': [[], []], 'shift': shift})
    for number, curve in enumerate(curves):      # members along curves come after the lines (their index runs on from the lines')
        members.append({**curved_path(curve, rotation, f'curve {number + 1}'), 'profile': profile, 'width': width, 'rotation': rotation,
                        'height': height, 'wall': wall, 'flange': flange, 'ext': [0.0, 0.0], 'cuts': [[], []], 'copes': [[], []], 'shift': shift})
    loops = custom['loops'] if custom else None
    if raw.get('radii') and not custom:      # the true shape, with the corner radii of the standard (audit TR-017)
        known = row or ({'cornerRadius': welded_tube_radius(wall)} if profile in ('SHS', 'RHS') and wall > 0 else {})
        loops = true_section(profile, width, height, wall, flange, known)
    size = max(m.get('length') or math.dist(m['start'], m['end']) for m in members)
    tolerance = 1e-6 + 1e-6 * size
    diagonal = math.hypot(width, height) + 2 * math.hypot(*shift)
    if corner != 'none' or any(value not in ('', 'none') for value in each):
        _join_ends(members, corner, tolerance, diagonal, gap, each)
    if corner != 'none':
        _join_sides(members, tolerance, gap, tee)
    for member in members:
        member['cuts'] = [_tightest(cuts) for cuts in member['cuts']]
    stock = stock or stock_name(profile, width, height, wall, flange)
    index = raw.get('index')
    if index is not None and (type(index) is not int or not 0 <= index < len(members)):
        raise ValueError(f'Member index {index} is not one of the {len(members)} paths and curves')
    results = []
    for member in members if index is None else [members[index]]:
        spec = {'op': 'member', 'start': member['start'], 'end': member['end'], 'profile': profile, 'width': width, 'height': height,
                'wall': wall, 'flange': flange, 'rotation': rotation, 'ext0': member['ext'][0], 'ext1': member['ext'][1], 'custom': loops}
        if member.get('tangents'):      # swept along its curve (ops/sheet_options.py builds it), straight on past its ends by ext0 and ext1
            spec = {**spec, 'op': 'p15_curved_member', 'path': member['path']}
        if anchor != 'centre':
            spec['shift'] = section_shift(profile, width, height, wall, flange, anchor, mirror)
        if mirror != 'none':
            spec['mirror'] = mirror
        for cuts in member['cuts']:
            for origin, normal in cuts:
                spec = {'op': 'trim', 'solid': spec, 'origin': origin, 'normal': normal, 'keep': 'above'}
        for copes in member['copes']:   # a tee that fits the outside of the member it meets: that member's solid envelope is cut out of it
            for envelope in copes:
                spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': envelope}
        solid = native_solid(spec)
        length = _cut_length(solid, member) if not member.get('tangents') else member['length']   # a curved member: its developed centre-line length
        ends = ['cope' if copes else _cut_angle([normal for _, normal in cuts], member['axis']) for cuts, copes in zip(member['cuts'], member['copes'])]
        lean = '' if member.get('tangents') or any(member['copes']) else _lean(*[[normal for _, normal in cuts] for cuts in member['cuts']], member['axis'])
        solid['properties'] = {'Stock': stock, **({'Path': 'curved'} if member.get('tangents') else {}), **({'Wall': f'{wall * 1000:g} mm'} if wall > 0 else {}), 'Cut length': f'{length * 1000:.1f} mm', 'End cuts': ' / '.join(ends) + lean,
                               'Stock length': f'{stock_length * 1000:g} mm', 'Kerf': f'{kerf * 1000:g} mm'}
        material = str(raw.get('material') or '').strip()
        results.append(op_assign_material({'solid': solid, 'material': material}) if material else solid)
    return results[0] if index is not None else {'members': results}


def _end(member, which):
    return member['start'] if which == 0 else member['end']


def _join_ends(members, corner, tolerance, diagonal, gap=0.0, each=()):
    """Members whose ends meet: mitre them, or butt one against the other (butt: the first runs through; butt2: the last does).
    `gap` is left between them for the weld. `each` gives corner n its own treatment."""
    ends = [(i, which) for i in range(len(members)) for which in (0, 1)]
    groups = []
    for i, which in ends:
        point = _end(members[i], which)
        for group in groups:
            if math.dist(group['point'], point) <= tolerance:
                group['ends'].append((i, which))
                break
        else:
            groups.append({'point': point, 'ends': [(i, which)]})
    shared = corner
    # corner 1, 2 ... of `corners`: first the joints of two ends in path order (as they always were), then the ones where three or more meet
    joints = [group for group in groups if len(group['ends']) == 2] + [group for group in groups if len(group['ends']) > 2]
    for number, group in enumerate(joints):
        corner = each[number] if number < len(each) and each[number] else shared
        if corner != 'none':
            _join_corner(members, group['point'], sorted(group['ends'], reverse=corner == 'butt2'), corner, diagonal, gap)


def _into(member, which):
    """The way a member runs out of a joint at one of its ends."""
    return _travel(member, which) if which == 0 else _mul(-1, _travel(member, which))


def _support(member, direction, which):
    """_reach along a direction of any length."""
    size = math.sqrt(_dot(direction, direction))
    return size * _reach(member, _mul(1 / size, direction), which) if size > 1e-12 else 0.0


def _join_corner(members, point, ends, corner, diagonal, gap):
    """Cut the members that end at one point so that none of them overlap. `ends` is the order they run through in (butt2: the last first). Every two
    of them share the space between them: mitred on the plane between the two, or the later one stops at the side face of the earlier."""
    out = [_into(members[i], which) for i, which in ends]
    count = len(ends)
    through = ()      # two members in one line carry on through a mitred corner of three or more, the others stop at their side
    if corner == 'miter' and count > 2:
        through = next(((a, b) for a in range(count) for b in range(a + 1, count) if _dot(out[a], out[b]) < -1 + 1e-9), ())
    for a in range(count):
        for b in range(a + 1, count):
            facing = -_dot(out[a], out[b])
            if facing < -1 + 1e-9:
                continue      # one doubles back over the other: nothing sensible to cut
            (i, wi), (j, wj) = ends[a], ends[b]
            first, second = members[i], members[j]
            if facing > 1 - 1e-9 or corner == 'miter' and (a in through) == (b in through):
                normal = _unit(_sub(out[b], out[a]))       # the plane between them; the first keeps the side it comes from
                open_half = math.acos(max(-1.0, min(1.0, -facing))) / 2
                grow = diagonal / max(math.sin(open_half), 0.1)
                first['ext'][wi] = max(first['ext'][wi], grow)
                second['ext'][wj] = max(second['ext'][wj], grow)
                first['cuts'][wi].append((_add(point, _mul(-gap / 2, normal)), _mul(-1, normal)))
                second['cuts'][wj].append((_add(point, _mul(gap / 2, normal)), normal))
                continue
            if b in through:
                (i, wi), (j, wj), run, stop = (j, wj), (i, wi), out[b], out[a]
                first, second = second, first
            else:
                run, stop = out[a], out[b]
            # butt: the second stops at the side face of the first, a gap short of it; the first runs on to cover the second's end
            arrive = _mul(-1, run)
            normal = _unit(_sub(stop, _mul(_dot(stop, run), run)))
            face, steep = _reach(first, normal, wi) + gap, _dot(stop, normal)
            second['cuts'][wj].append((_add(point, _mul(face, normal)), normal))
            if steep < 1 - 1e-9:      # cut at an angle: the bar must be long enough for its far corner
                second['ext'][wj] = max(second['ext'][wj], diagonal / max(steep, 0.1))
            if not through:
                slope = _dot(stop, arrive) / steep
                cover = face * slope + _support(second, _sub(arrive, _mul(slope, normal)), wj)
                first.setdefault('cover', [None, None])
                first['cover'][wi] = max(first['cover'][wi] or 0.0, cover)
    for i, which in ends:
        member = members[i]
        cover = (member.pop('cover', None) or (None, None))[which]
        if cover is not None:      # runs on past the joint and ends square there
            arrive = _mul(-1, _into(member, which))
            if not member['cuts'][which]:
                member['ext'][which] = cover
            else:
                member['ext'][which] = max(member['ext'][which], cover)
            member['cuts'][which].append((_add(point, _mul(cover, arrive)), _mul(-1, arrive)))


def _tightest(cuts):
    """The cuts of one end without the ones that take nothing more: of two cuts that lie the same way only the deeper one is left."""
    kept = []
    for origin, normal in cuts:
        same = next((k for k, (_, other) in enumerate(kept) if _dot(normal, other) > 1 - 1e-9), None)
        if same is None:
            kept.append((origin, normal))
        elif _dot(_sub(origin, kept[same][0]), normal) > 1e-9:
            kept[same] = (origin, normal)
    return kept


def _cut_angle(normals, axis):
    """An end cut in words: the angle of the cut, 45+45 where two cuts make a point, 0 for a square end."""
    angles = sorted((round(math.degrees(math.acos(min(1.0, abs(_dot(normal, axis))))), 1) for normal in normals), reverse=True)
    return '+'.join(f'{angle:g}' for angle in [angle for angle in angles if angle] or [0.0])


def _lean(start, end, axis):
    """How the second mitre lies to the first (audit TR-022): nothing when they lean towards each other, as in a frame (both long points on one side),
    ' parallel' when the long points are on opposite sides, ' turned 90' when the second is turned about the bar."""
    across = []
    for normals in (start, end):
        sloped = [flat for flat in (_sub(normal, _mul(_dot(normal, axis), axis)) for normal in normals) if math.sqrt(_dot(flat, flat)) > 1e-3]
        if len(sloped) != 1:
            return ''
        across.append(_unit(sloped[0]))
    turn = round(math.degrees(math.acos(max(-1.0, min(1.0, _dot(*across))))), 1)
    return '' if turn < 0.2 else ' parallel' if turn > 179.8 else f' turned {turn:g}'


def _ends_of(text):
    """The two ends of an End cuts text, without the words on how they lie to each other; None when it does not say two ends."""
    parts = str(text or '0 / 0').split(' / ')
    if len(parts) != 2:
        return None
    return [parts[0].strip(), parts[1].split(' parallel')[0].split(' turned')[0].strip()]


def plain_ends(text):
    """An End cuts text that reads the same whichever end of the bar comes first (audit TR-023): 45 / 0 is written 0 / 45. Nothing stays nothing: a bent tube
    or a cable does not say how its ends are cut."""
    ends = _ends_of(text) if text else None
    if ends is None:
        return str(text or '')

    def order(end):
        try:
            return (0, [float(angle) for angle in end.split('+')], end)
        except ValueError:
            return (1, [], end)
    lean = next((str(text)[str(text).index(word):] for word in (' parallel', ' turned') if word in str(text)), '')
    return ' / '.join(sorted(ends, key=order)) + lean


def _envelope_spec(member):
    """The solid outline of a member's section along its whole length (no bore): what a tee that is coped to it is cut by."""
    profile = 'CHS' if member['profile'] == 'CHS' else 'flat' if member['profile'] == 'flat' else 'RHS'   # angles, channels and I sections by their bounding rectangle
    return {'op': 'member', 'start': member['start'], 'end': member['end'], 'profile': profile, 'width': member['width'], 'height': member['height'], 'wall': 0.0,
            'flange': 0.0, 'rotation': member['rotation'], 'ext0': 0.0, 'ext1': 0.0}


def _join_sides(members, tolerance, gap=0.0, tee='square'):
    """A member that ends on the side of another (a T) stops at that member's face (tee square), a gap short of it, or is coped: extended to the other's
    axis and cut by the other's outer surface (tee cope), the fish mouth of a tube on a tube."""
    for i, member in enumerate(members):
        for which in (0, 1):
            point = _end(member, which)
            arrive = _travel(member, which) if which == 1 else _mul(-1, _travel(member, which))
            for j, other in enumerate(members):
                if j == i or other.get('tangents'):      # a member ends on the side of a straight one only
                    continue
                along = _dot(_sub(point, other['start']), other['axis'])
                span = math.dist(other['start'], other['end'])
                if along <= tolerance or along >= span - tolerance:
                    continue
                foot = _add(other['start'], _mul(along, other['axis']))
                if math.dist(foot, point) > tolerance:
                    continue
                across = _sub(arrive, _mul(_dot(arrive, other['axis']), other['axis']))   # the direction it meets the other's side
                if _dot(across, across) <= 1e-12:
                    continue
                across = _unit(across)
                joined = bool(member['cuts'][which])      # already cut to another member that ends here too (a K joint): both cuts count
                if tee == 'cope':
                    member['copes'][which].append(_envelope_spec(other))   # the path ends on the other's axis, so the cut alone forms the saddle
                    if joined:
                        member['cuts'][which].append((point, _mul(-1, across)))      # run on for the joint: nothing may come out on the other's far side
                else:
                    face = _add(point, _mul(-(_reach(other, _mul(-1, across)) + gap), across))   # the other's face toward this member
                    member['cuts'][which].append((face, _mul(-1, across)))


def _cut_length(solid, member):
    """Overall (long-point) length of a cut member: its extent along its own axis."""
    from mtstudio.kernel.geometry_kernel import shape_of
    low, high = _span(shape_of(solid), member['axis'])
    return high - low


def _span(shape, axis):
    """Where a shape starts and ends along a direction, measured from the model's origin."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.gp import gp_Quaternion, gp_Trsf, gp_Vec
    from mtstudio.kernel.occ_compat import bbox_limits
    turn = gp_Trsf()
    turn.SetRotation(gp_Quaternion(gp_Vec(*axis), gp_Vec(0, 0, 1)))
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(moved_shape(shape, turn), box, False, False)
    if box.IsVoid():
        return 0.0, 0.0
    limits = bbox_limits(box)
    return limits[2], limits[5]


# ---------------------------------------------------------------- cut list
def cut_list(meshes, by_component=False):
    """CSV of the members and plates of a model: kernel/cut_items.py. by_component: a list for each component instead of one for all."""
    from mtstudio.kernel.cut_items import cut_list as listed
    return listed(meshes, by_component)


# ---------------------------------------------------------------- weld details: end cap, gusset, weld bead
DIRECTIONS = ('outward', 'inward', 'internal')


def end_cap(raw):
    """A plate closing the end of a member: the planar face nearest `at` is covered by a plate of its outer outline, `thickness` thick. direction outward
    stands it outside the end (the member gets longer), inward puts it inside the end (the length is kept) and internal sets it `inset` inside the end.
    `offset` pulls the plate's edge in from the member's outside edge."""
    from mtstudio.kernel.geometry_kernel import _carry, _num, facing_key, native_solid, picked_point, spec_of
    solid = raw['solid']
    thickness = _num(raw['thickness'], 'thickness', positive=True)
    direction = str(raw.get('direction') or 'outward').strip().lower()
    if direction not in DIRECTIONS:
        raise ValueError(f"direction must be one of: {', '.join(DIRECTIONS)}")
    offset, inset = _num(raw.get('offset', 0.0), 'offset', nonnegative=True), _num(raw.get('inset', 0.0), 'inset', nonnegative=True)
    point = picked_point(raw['at'])
    spec = {'op': 'end_cap', 'solid': spec_of(solid), 'at': list(point), **facing_key(point), 'thickness': thickness, 'direction': direction, 'offset': offset, 'inset': inset}
    ratio = _num(raw.get('offsetRatio') or 0.0, 'offsetRatio', nonnegative=True)
    if ratio:      # the edge offset as a share of the member's wall (a hollow section's wall, measured at the end)
        if ratio > 1:
            raise ValueError('offsetRatio is a share of the wall: 0 to 1')
        spec['offset_ratio'] = ratio
    chamfer = _num(raw.get('chamfer') or 0.0, 'chamfer', nonnegative=True)
    if chamfer:      # the cap's free outside edges chamfered
        if chamfer >= thickness:
            raise ValueError('The chamfer must be less than the cap thickness')
        spec['chamfer'] = chamfer
    result = _carry(native_solid(spec), solid)
    note = f'{_mm(thickness)} mm {direction}' + (f', {_mm(offset)} mm in from the edge' if offset else '')
    result['properties'] = {**(result.get('properties') or {}), 'End cap': note}
    return result


def _shrunk_face(wire, offset):
    """A planar face on `wire` pulled in by `offset` (the one of the two offsets that is smaller)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
    from OCP.GeomAbs import GeomAbs_Intersection
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_wire

    def area(face):
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        return props.Mass()
    best = None
    from mtstudio.kernel.offset_safe import SafeOffset, lone_circle
    for sign in (-1.0, 1.0):
        if lone_circle(wire) is not None:      # shrinking a lone circle ends the process in this Open CASCADE (offset_safe.py)
            maker = SafeOffset(wire, GeomAbs_Intersection)
            maker.Perform(sign * offset)
        else:
            maker = BRepOffsetAPI_MakeOffset()
            maker.Init(GeomAbs_Intersection)
            maker.AddWire(wire)
            maker.Perform(sign * offset)
        if not maker.IsDone() or maker.Shape().IsNull():
            continue
        explorer = TopExp_Explorer(maker.Shape(), TopAbs_WIRE)
        if not explorer.More():
            continue
        face = BRepBuilderAPI_MakeFace(occ_wire(explorer.Current()), True).Face()
        if best is None or area(face) < area(best):
            best = face
    if best is None or area(best) <= 1e-12:
        raise ValueError(f'The offset {offset * 1000:g} mm is too big for this end: nothing is left of the cap')
    return best


def _end_face(base, point, facing=None):
    """The flat face a point names, and its normal. `facing` is the way the face pointed when it was clicked: with it the face is found again
    after it moved (a plate made thicker took its holes' face away from their clicks: "No face near the point", hand-built stand 2026-12-13)."""
    from mtstudio.kernel.geometry_kernel import _face_normal, _nearest_shapes, _unique_faces
    planar = [face for face in _unique_faces(base) if _face_normal(face) is not None]
    facing = facing or getattr(point, 'facing', None)
    if facing:
        try:
            face = _nearest_shapes(base, planar, [point], 'face', [list(facing)])[0]
            return face, _face_normal(face)
        except ValueError:
            pass      # nothing points that way here: the nearest, as for a point without a direction
    face = _nearest_shapes(base, planar, [point], 'face')[0]
    return face, _face_normal(face)


def _cap_plate(base, s):
    """The end cap's plate alone, on the end of `base` the spec names."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_plate_parts import member_end
    face, normal = member_end(base, s)
    wire = BRepTools.OuterWire_s(face)
    if s.get('offset_ratio'):
        s = {**s, 'offset': s['offset_ratio'] * _wall_at_end(face, wire)}
    if s.get('offset', 0) > 0:
        from mtstudio.kernel.sketch import plane_basis
        u, v, _ = plane_basis(list(normal))
        umin, umax, vmin, vmax = _end_outline_extent(face, u, v)
        if 2 * s['offset'] >= min(umax - umin, vmax - vmin) - 1e-9:
            raise ValueError(f"The offset {s['offset'] * 1000:g} mm is too big for this end: nothing is left of the cap")
        plate = _shrunk_face(wire, s['offset'])
    else:
        plate = BRepBuilderAPI_MakeFace(wire, True).Face()
    thickness, direction = s['thickness'], s.get('direction', 'outward')
    if direction == 'internal' and s.get('inset', 0) > 0:
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(*[-s['inset'] * c for c in normal]))
        plate = moved_shape(plate, move)
    sign = 1.0 if direction == 'outward' else -1.0
    cap = BRepPrimAPI_MakePrism(plate, gp_Vec(*[sign * thickness * c for c in normal])).Shape()
    if s.get('chamfer'):
        cap = _chamfered_cap(cap, normal, sign, s['chamfer'])
    return cap


def _make_end_cap(s):
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    base = build_shape(s['solid'])
    cap = _cap_plate(base, s)
    try:
        return _single_solid(_boolean_shape('union', base, cap), 'End cap')
    except ValueError as error:
        if 'separate solids' in str(error):
            raise ValueError('The end cap does not touch the member: with the edge offset as big as the wall it sits against the opening only. '
                             'Use a smaller offset (less than the wall), or put it inside the end (direction inward or internal)') from error
        raise


def _wall_at_end(face, outer):
    """The wall of a hollow section at its end face: the gap between the outer outline and the hole (a solid bar has no wall: its half width)."""
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_surface_recipes import distance
    explorer = TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        if not explorer.Current().IsSame(outer):
            return distance(outer, explorer.Current())
        explorer.Next()
    raise ValueError('offsetRatio is a share of the wall of a hollow section: this end has no hole (give offset instead)')


def _chamfered_cap(cap, normal, sign, size):
    """The cap with the edges of its outer face (the one farthest out along the cap) chamfered by `size`."""
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_kernel import _face_normal
    from mtstudio.kernel.geometry_surface_recipes import area
    from mtstudio.kernel.occ_compat import occ_edge, occ_face
    best, explorer = None, TopExp_Explorer(cap, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        n = _face_normal(face)
        if n is not None and sum(a * b for a, b in zip(n, normal)) * sign > 0.999 and (best is None or area(face) > area(best)):
            best = face
        explorer.Next()
    if best is None:
        raise ValueError('The end cap has no flat outside face to chamfer')
    maker = BRepFilletAPI_MakeChamfer(cap)
    edges = TopExp_Explorer(best, TopAbs_EDGE)
    while edges.More():
        maker.Add(size, occ_edge(edges.Current()))
        edges.Next()
    maker.Build()
    if not maker.IsDone():
        raise ValueError(f'The cap edges could not be chamfered by {size * 1000:g} mm')
    return maker.Shape()


def base_plate(raw):
    """A base plate on the end of a member (a column's foot): a rectangle round the end face's outline, `overhang` wider on every side and `thickness` thick,
    standing outside the end, with a bolt hole of `holeDiameter` in each corner, `holeInset` in from the plate's edges (0 for no holes)."""
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, facing_key, native_solid, op_assign_material, picked_point, spec_of
    solid = raw['solid']
    thickness = _num(raw['thickness'], 'thickness', positive=True)
    overhang = _num(raw.get('overhang', 0.0), 'overhang', nonnegative=True)
    hole = _num(raw.get('holeDiameter', 0.0), 'holeDiameter', nonnegative=True)
    inset = _num(raw.get('holeInset', 0.0), 'holeInset', nonnegative=True) or hole * 1.5
    spec = {'op': 'base_plate', 'solid': spec_of(solid), 'at': list(_point(raw['at'], 'at')), **facing_key(picked_point(raw['at'])), 'thickness': thickness, 'overhang': overhang, 'hole': hole, 'inset': inset}
    result = _carry(native_solid(spec), solid)
    result['properties'] = {**(result.get('properties') or {}),
                            'Base plate': f'{_mm(thickness)} mm' + (f', 4 holes of {_mm(hole)} mm' if hole else '')}
    return result


def _end_outline_extent(face, u, v):
    """(umin, umax, vmin, vmax) of a face's boundary along two directions, sampled along every edge so round ends count."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    us, vs = [], []
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
        first, last = curve.FirstParameter(), curve.LastParameter()
        for step in range(33):
            q = curve.Value(first + (last - first) * step / 32)
            point = [q.X(), q.Y(), q.Z()]
            us.append(_dot(point, u))
            vs.append(_dot(point, v))
        explorer.Next()
    return min(us), max(us), min(vs), max(vs)


def _foot_plate(base, s):
    """The base plate alone, under the end of `base` the spec names."""
    from mtstudio.kernel.geometry_kernel import _boolean_shape, build_shape
    from mtstudio.kernel.sketch import plane_basis
    from mtstudio.kernel.geometry_plate_parts import member_end
    face, normal = member_end(base, s)
    u, v, n = plane_basis(list(normal))
    if _dot(n, normal) < 0:
        n = _mul(-1, n)
    umin, umax, vmin, vmax = _end_outline_extent(face, u, v)
    overhang, t, hole, inset = s['overhang'], s['thickness'], s['hole'], s['inset']
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    plane_point = BRepAdaptor_Surface(face).Plane().Location()
    height = _dot([plane_point.X(), plane_point.Y(), plane_point.Z()], n)
    left, bottom, width, length = umin - overhang, vmin - overhang, umax - umin + 2 * overhang, vmax - vmin + 2 * overhang
    if hole and (2 * inset >= min(width, length) or inset < hole / 2):
        raise ValueError('The bolt holes do not fit the plate: holeInset must be at least the hole radius and less than half the plate')
    corner = _add(_mul(left, u), _mul(bottom, v), _mul(height, n))
    plate = build_shape({'op': 'sheet_strip', 'corner': corner, 'width': _mul(width, u), 'length': _mul(length, v), 'thickness': _mul(t, n)})
    if hole:
        for cu in (left + inset, left + width - inset):
            for cv in (bottom + inset, bottom + length - inset):
                centre = _add(_mul(cu, u), _mul(cv, v), _mul(height, n))
                bore = {'op': 'cylinder', 'start': _sub(centre, _mul(t * 0.5, n)), 'end': _add(centre, _mul(t * 1.5, n)), 'radius': hole / 2}
                plate = _boolean_shape('difference', plate, build_shape(bore))
    return plate


def _make_base_plate(s):
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    base = build_shape(s['solid'])
    return _single_solid(_boolean_shape('union', base, _foot_plate(base, s)), 'Base plate')


def gusset(raw):
    """A triangular plate in the plane of three points: the corner and a point out along each of the two members. `clip` cuts the
    right-angle corner off (to clear the weld inside the joint). The plate is centred on the plane."""
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, op_assign_material
    corner, a, b = (list(_point(raw[key], key)) for key in ('corner', 'alongA', 'alongB'))
    thickness = _num(raw['thickness'], 'thickness', positive=True)
    clip = _num(raw.get('clip', 0.0), 'clip', nonnegative=True)
    leg_a, leg_b = _sub(a, corner), _sub(b, corner)
    normal = _cross(leg_a, leg_b)
    if _dot(normal, normal) <= TOLERANCE ** 2:
        raise ValueError('The corner and the two points along the members lie on one line: a gusset needs a triangle')
    if clip >= min(math.sqrt(_dot(leg_a, leg_a)), math.sqrt(_dot(leg_b, leg_b))):
        raise ValueError('The clip must be shorter than both legs of the gusset')
    solid = native_solid({'op': 'gusset', 'corner': corner, 'a': a, 'b': b, 'thickness': thickness, 'clip': clip})
    longest = max(math.sqrt(_dot(leg_a, leg_a)), math.sqrt(_dot(leg_b, leg_b)), math.dist(a, b))
    solid['properties'] = {'Stock': f'PL {_mm(thickness)}', 'Cut length': f'{longest * 1000:.1f} mm', 'End cuts': 'gusset'}
    material = str(raw.get('material') or '').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def _clicked_flat_face(solid, point, name, what):
    """The flat face of `solid` a click names: the click (metres), the face's outward unit normal, a point on its plane and the face itself.
    `what` names the tool in the refusals ("a gusset")."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from mtstudio.kernel.geometry_kernel import _face_normal, _facing_of, _point, _select_faces, build_shape, spec_of
    near = [list(_point(point, name))]
    faces = _select_faces(build_shape(spec_of(solid)), '', near, _facing_of([point]))
    if len(faces) != 1:
        raise ValueError(f'{name}: click on one face of the part (the point names {len(faces)} faces)')
    normal = _face_normal(faces[0])
    if normal is None:
        raise ValueError(f'{name}: that face is curved; {what} joins two flat faces')
    location = BRepAdaptor_Surface(faces[0]).Plane().Location()
    return near[0], _unit(list(normal)), [location.X(), location.Y(), location.Z()], faces[0]


def _face_corners(face):
    """The vertices of a face, as [x, y, z] in metres."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    corners, explorer = [], TopExp_Explorer(face, TopAbs_VERTEX)
    while explorer.More():
        p = BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))
        corners.append([p.X(), p.Y(), p.Z()])
        explorer.Next()
    return corners


def _planes_meet(n_a, on_a, n_b, on_b, why):
    """Where two planes (a unit normal and a point on each) meet: a point on that line and its unit direction. Parallel planes are refused, saying `why`."""
    line = _cross(n_a, n_b)
    if _dot(line, line) <= 1e-12:
        raise ValueError(f'The two faces are parallel: {why}')
    c_a, c_b, ab = _dot(n_a, on_a), _dot(n_b, on_b), _dot(n_a, n_b)
    scale = 1.0 - ab * ab
    return _add(_mul((c_a - c_b * ab) / scale, n_a), _mul((c_b - c_a * ab) / scale, n_b)), _unit(line)


def gusset_at_faces(raw):
    """A gusset placed by the two faces it joins, as a CAD user picks it: a click on each face (faceA, faceB: points on flat faces of
    `solid`, or of `other` for the second face when the two belong to different bodies) and the length of each leg. The corner is on the
    line where the two face planes meet, level with the clicks (the midpoint of the two picks, projected onto that line); leg A runs
    along face A, square to the corner line, toward face B's side (up a column from its base plate) and leg B along face B toward face A's
    side (out across the plate). The plate is the Gusset one (thickness, clip, material, cut list)."""
    from mtstudio.kernel.geometry_kernel import _num

    def reach(face, start, direction):
        """How far the face runs from `start` along `direction` (its farthest corner, projected)."""
        return max(_dot(_sub(p, start), direction) for p in _face_corners(face))

    solid, other = raw['solid'], raw.get('other') or raw['solid']
    pick_a, n_a, on_a, face_a = _clicked_flat_face(solid, raw['faceA'], 'faceA', 'a gusset')
    pick_b, n_b, on_b, face_b = _clicked_flat_face(other, raw['faceB'], 'faceB', 'a gusset')
    on_line, direction = _planes_meet(n_a, on_a, n_b, on_b, 'a gusset joins two faces that meet at a corner, like a column side and its base plate')
    middle = _mul(0.5, _add(pick_a, pick_b))
    corner = _add(on_line, _mul(_dot(_sub(middle, on_line), direction), direction))
    leg_a = _unit(_sub(n_b, _mul(_dot(n_b, n_a), n_a)))     # along face A, toward face B's side
    leg_b = _unit(_sub(n_a, _mul(_dot(n_a, n_b), n_b)))     # along face B, toward face A's side
    # a leg of 0 is worked out from the faces: along the second face (the plate) to 5 mm short of its edge, and along the first (the
    # column) twice that, as far as that face goes; a fixed 60 mm ran past a 40 mm plate overhang
    length_b = _num(raw.get('legB', 0.0), 'legB', nonnegative=True) or max(0.01, reach(face_b, corner, leg_b) - 0.005)
    length_a = _num(raw.get('legA', 0.0), 'legA', nonnegative=True) or max(0.01, min(2 * length_b, reach(face_a, corner, leg_a) - 0.005))
    def as_point(p): return {'coordinates': list(p)}
    return gusset({'corner': as_point(corner), 'alongA': as_point(_add(corner, _mul(length_a, leg_a))), 'alongB': as_point(_add(corner, _mul(length_b, leg_b))),
                   'thickness': raw.get('thickness', 0.006), 'clip': raw.get('clip', 0.01), 'material': raw.get('material', '')})


def _make_gusset(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Pnt, gp_Vec
    corner, a, b, t, clip = s['corner'], s['a'], s['b'], s['thickness'], s['clip']
    leg_a, leg_b = _unit(_sub(a, corner)), _unit(_sub(b, corner))
    normal = _unit(_cross(leg_a, leg_b))
    points = [corner, a, b] if clip <= 0 else [_add(corner, _mul(clip, leg_a)), a, b, _add(corner, _mul(clip, leg_b))]
    polygon = BRepBuilderAPI_MakePolygon()
    for p in points:
        polygon.Add(gp_Pnt(*_add(p, _mul(-t / 2, normal))))
    polygon.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face(), gp_Vec(*_mul(t, normal))).Shape()


def _leg_direction(start, direction, toward, name):
    """The unit direction from the weld's line toward a point, square to the line."""
    away = _sub(toward, start)
    away = _sub(away, _mul(_dot(away, direction), direction))
    if _dot(away, away) <= TOLERANCE ** 2:
        raise ValueError(f'{name} lies on the weld line: put it on the surface the weld runs along')
    return _unit(away)


def weld_bead(raw):
    """A fillet weld of triangular section along a line, in the corner between two surfaces: `sideA` and `sideB` are points on each surface,
    giving the two directions the legs run (square to the line); size is the leg length. With `segment` the bead is only that long, starting `offset`
    along the line: intermittent welds are beads at a pitch. Carries Weld size, Weld length and Process."""
    from mtstudio.kernel.geometry_kernel import _line, _num, _point, native_solid, op_assign_material
    start, end = _line(raw['path'], 'path')
    start, end = list(start), list(end)
    size = _num(raw['size'], 'size', positive=True)
    direction = _unit(_sub(end, start))
    side_a = _leg_direction(start, direction, list(_point(raw['sideA'], 'sideA')), 'sideA')
    side_b = _leg_direction(start, direction, list(_point(raw['sideB'], 'sideB')), 'sideB')
    if abs(_dot(side_a, side_b)) > 0.999:
        raise ValueError('sideA and sideB point the same way: they must lie on the two different surfaces of the joint')
    whole = math.dist(start, end)
    segment, offset = _num(raw.get('segment', 0.0), 'segment', nonnegative=True), _num(raw.get('offset', 0.0), 'offset', nonnegative=True)
    if segment > 0:
        if offset + segment > whole + TOLERANCE:
            raise ValueError(f'The bead ({_mm(offset)} + {_mm(segment)} mm) runs past the end of the line ({_mm(whole)} mm)')
        start = _add(start, _mul(offset, direction))
        end = _add(start, _mul(segment, direction))
    elif offset > 0:
        raise ValueError('offset needs a segment length: give the bead its length, or leave offset at 0 for a bead along the whole line')
    length = math.dist(start, end)
    solid = native_solid({'op': 'weld', 'start': start, 'end': end, 'a': side_a, 'b': side_b, 'size': size, **({'cuts': raw['cuts']} if raw.get('cuts') else {})})
    solid['weld_seam'] = [[start, end]]          # where it runs, for the thin line the 3D view can draw instead
    solid['properties'] = {'Weld size': f'{_mm(size)} mm', 'Weld length': f'{length * 1000:.1f} mm',
                           'Process': str(raw.get('process') or 'MAG').strip() or 'MAG'}
    material = str(raw.get('material') or '').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def _weld_run(raw, size):
    """Where a bead at faces runs and which way its legs go: the seam the two clicked faces make (_weld_seam), or the seam edge clicked
    (`seam`: the bead runs that edge's length, a partial weld), with its legs on the faces clicked or, with no faces clicked, on the faces
    either side of the edge (geometry_weld_runs.seam_run)."""
    from mtstudio.kernel.geometry_weld_runs import seam_run
    faces = [raw.get('faceA'), raw.get('faceB')]
    if not raw.get('seam'):
        if not all(faces):
            raise ValueError('Click the two faces the weld joins (faceA, faceB), or the seam edge where they meet (seam)')
        return _weld_seam(raw, size)
    if any(faces) and not all(faces):
        raise ValueError('Click both faces the weld joins (faceA and faceB), or neither and only the seam edge')
    return seam_run(raw, size, _weld_seam(raw, size) if all(faces) else None)


def _weld_pieces(raw, start, end, leg_a, leg_b, size):
    """The stretches of the run left to weld, as distances from `start`: all of it, less where a body in `avoid` stands in the corner."""
    from mtstudio.kernel.geometry_weld_runs import blocked_runs, free_runs
    length = math.dist(start, end)
    blocked = blocked_runs(raw, start, end, leg_a, leg_b, size)
    return free_runs(0.0, length, blocked) if blocked else [(0.0, length)]


def _weld_seam(raw, size):
    """The seam two clicked faces make, for a fillet weld (tool audit 2026-11-21: ask for the faces, not a line and two side points): faceA
    and faceB are clicks on flat faces of `solid` (or of `other` for the second face when it is on another body). The weld line is where the
    two face planes meet, limited to where both faces reach along it (a 80 mm column side on a 160 mm plate: the 80 mm the two share); each
    leg runs along its face, away from the line toward the click. Returns the start and end of the run and the two leg directions."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.gp import gp_Pnt
    solid, other = raw['solid'], raw.get('other') or raw['solid']
    pick_a, n_a, on_a, face_a = _clicked_flat_face(solid, raw['faceA'], 'faceA', 'a fillet weld')
    pick_b, n_b, on_b, face_b = _clicked_flat_face(other, raw['faceB'], 'faceB', 'a fillet weld')
    on_line, direction = _planes_meet(n_a, on_a, n_b, on_b, 'a fillet weld joins two faces that meet at a corner, like a column side and the plate it stands on')

    def leg(pick, name):
        away = _sub(pick, on_line)
        away = _sub(away, _mul(_dot(away, direction), direction))
        if _dot(away, away) <= TOLERANCE ** 2:
            raise ValueError(f'{name} is on the line where the faces meet: click the face a little way from the corner')
        return _unit(away)
    leg_a, leg_b = leg(pick_a, 'faceA'), leg(pick_b, 'faceB')
    if _dot(leg_a, n_b) <= 1e-6 or _dot(leg_b, n_a) <= 1e-6:
        raise ValueError('The faces do not make an inside corner for a fillet weld there: click the side of the part and the face it stands on, '
                         'on the same side of it (the column side and the plate top beside it), not an outside edge of one part')

    def run(face):
        along = [_dot(_sub(p, on_line), direction) for p in _face_corners(face)]
        return min(along), max(along)
    (low_a, high_a), (low_b, high_b) = run(face_a), run(face_b)
    low, high = max(low_a, low_b), min(high_a, high_b)
    if high - low <= TOLERANCE:
        raise ValueError('The two faces do not run side by side along the line where they meet: there is no seam to weld between them')
    start, end = _add(on_line, _mul(low, direction)), _add(on_line, _mul(high, direction))
    seam = BRepBuilderAPI_MakeEdge(gp_Pnt(*start), gp_Pnt(*end)).Edge()
    for face, name in ((face_a, 'faceA'), (face_b, 'faceB')):
        gap = true_distance(seam, face)
        if gap.IsDone() and gap.Value() > max(size, 0.001):
            raise ValueError(f'The faces do not meet: {name} is {_mm(gap.Value())} mm from the corner line, more than the weld size. Click two faces that touch')
    return start, end, leg_a, leg_b


def _end_cuts(raw, start, end, leg_a, leg_b, size):
    """How far each leg tip is drawn back at the two ends of a bead between clicked faces, so it stops at the edge of the part (a gusset's
    sloping side): [[along face A, along face B] at the start, the same at the end], or None when both ends are square."""
    from mtstudio.kernel.geometry_bead_path import Run, trim
    from mtstudio.kernel.geometry_kernel import build_shape, spec_of
    if not raw.get('faceA') or not raw.get('faceB'):
        return None
    solid, other = raw['solid'], raw.get('other') or raw['solid']
    face_a, face_b = _clicked_flat_face(solid, raw['faceA'], 'faceA', 'a fillet weld')[3], _clicked_flat_face(other, raw['faceB'], 'faceB', 'a fillet weld')[3]
    run = Run(start, end, size, leg_a, leg_b, face_b, face_a, build_shape(spec_of(other)), build_shape(spec_of(solid)))
    for at in (0, 1):
        trim(run, at)
    cuts = [[round(run.cut.get((at, leg), 0.0), 9) for leg in ('out', 'up')] for at in (0, 1)]
    return cuts if any(cut for end_cuts in cuts for cut in end_cuts) else None


def _seam_bead(raw, start, end, leg_a, leg_b, size, segment=0.0, offset=0.0, cuts=None):
    def as_point(p): return {'coordinates': list(p)}
    return weld_bead({'path': {'startPoint': as_point(start), 'endPoint': as_point(end)}, 'sideA': as_point(_add(start, leg_a)), 'sideB': as_point(_add(start, leg_b)),
                      'size': size, 'segment': segment, 'offset': offset, 'process': raw.get('process', 'MAG'), 'material': raw.get('material', 'Steel'), 'cuts': cuts})


def _split_bead(raw, start, end, leg_a, leg_b, size, pieces):
    """One bead solid made of several runs along the seam (the welder stopped at a gusset and carried on beyond it): Weld length is their total."""
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    runs = [[round(low, 9), round(high, 9)] for low, high in pieces]
    solid = native_solid({'op': 'weld', 'start': list(start), 'end': list(end), 'a': list(leg_a), 'b': list(leg_b), 'size': size, 'runs': runs})
    along = _unit(_sub(end, start))
    solid['weld_seam'] = [[_add(start, _mul(low, along)), _add(start, _mul(high, along))] for low, high in pieces]
    solid['properties'] = {'Weld size': f'{_mm(size)} mm', 'Weld length': f'{sum(h - l for l, h in pieces) * 1000:.1f} mm',
                           'Process': str(raw.get('process') or 'MAG').strip() or 'MAG',
                           'Weld runs': ' + '.join(f'{(h - l) * 1000:.1f}' for l, h in pieces) + ' mm'}
    material = str(raw.get('material', 'Steel') or '').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def weld_bead_at_faces(raw):
    """A fillet weld placed the way a CAD user places one: a click on each of the two faces it joins (see _weld_seam), or on the seam edge
    (see _weld_run). The bead runs the whole seam the two faces share (or the edge clicked), leg `size` along each face. Bodies in `avoid`
    that stand in the corner (a gusset) stop it: the bead is left out where they are and carries on beyond them, one solid of several runs.
    The bead is a WeldBead (Weld size, Weld length, Process, material)."""
    from mtstudio.kernel.geometry_kernel import _num
    size = _num(raw.get('size', 0.005), 'size', positive=True)
    start, end, leg_a, leg_b = _weld_run(raw, size)
    pieces = _weld_pieces(raw, start, end, leg_a, leg_b, size)
    length = math.dist(start, end)
    if pieces == [(0.0, length)]:
        return _seam_bead(raw, start, end, leg_a, leg_b, size, cuts=_end_cuts(raw, start, end, leg_a, leg_b, size))
    if not pieces:
        raise ValueError('The whole seam lies inside bodies listed in avoid: there is nothing left to weld there')
    if len(pieces) == 1:
        low, high = pieces[0]
        return _seam_bead(raw, start, end, leg_a, leg_b, size, high - low, low)
    return _split_bead(raw, start, end, leg_a, leg_b, size, pieces)


def intermittent_weld_at_faces(raw):
    """An intermittent fillet weld on the seam two clicked faces make (see _weld_seam): beads of `segment` length, one every `pitch`, centred
    on the seam so both ends are left alike (a 50-100 weld is segment 50 mm, pitch 100 mm). count 0 (the default) fits as many as the seam
    takes; a count that does not fit is refused. Each bead is a WeldBead and Weld table groups them."""
    from mtstudio.kernel.geometry_kernel import _num
    size = _num(raw.get('size', 0.005), 'size', positive=True)
    segment, pitch = _num(raw.get('segment', 0.05), 'segment', positive=True), _num(raw.get('pitch', 0.1), 'pitch', positive=True)
    if pitch < segment - TOLERANCE:
        raise ValueError(f'pitch ({_mm(pitch)} mm) is shorter than a bead ({_mm(segment)} mm): the beads would overlap. Make pitch at least the segment')
    start, end, leg_a, leg_b = _weld_run(raw, size)
    seam = math.dist(start, end)
    if segment > seam + TOLERANCE:
        raise ValueError(f'A bead ({_mm(segment)} mm) is longer than the seam ({_mm(seam)} mm): make segment shorter, or use Weld bead for one along the whole seam')
    fits = int(math.floor((seam - segment) / pitch + 1e-9)) + 1
    count = int(_num(raw.get('count', 0) or 0, 'count', nonnegative=True)) or fits
    if count > fits:
        raise ValueError(f'{count} beads at {_mm(pitch)} mm pitch do not fit on the {_mm(seam)} mm seam: {fits} do. Lower count, or leave it at 0 to fit them')
    first = max(0.0, (seam - ((count - 1) * pitch + segment)) / 2)
    places = [min(first + i * pitch, seam - segment) for i in range(count)]
    free = _weld_pieces(raw, start, end, leg_a, leg_b, size)
    if free != [(0.0, seam)]:
        # a bead that would land in a body listed in avoid (a gusset in the corner) is shortened to the part of it left free, or dropped
        # when less than half of it is: a welder stops at the gusset
        kept = []
        for offset in places:
            parts = [(max(offset, low), min(offset + segment, high)) for low, high in free if min(offset + segment, high) - max(offset, low) > TOLERANCE]
            if parts:
                low, high = max(parts, key=lambda part: part[1] - part[0])
                if high - low >= 0.5 * segment - TOLERANCE:
                    kept.append((low, high))
        if not kept:
            raise ValueError('Every bead would land inside a body listed in avoid: there is no room for an intermittent weld on this seam')
        return {'beads': [_seam_bead(raw, start, end, leg_a, leg_b, size, high - low, low) for low, high in kept]}
    return {'beads': [_seam_bead(raw, start, end, leg_a, leg_b, size, segment, offset) for offset in places]}


def _make_weld(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Pnt, gp_Vec
    if s.get('runs'):       # a bead stopped by gussets: one prism for each run along the line, in one compound
        from OCP.BRep import BRep_Builder
        from OCP.TopoDS import TopoDS_Compound
        direction = _unit(_sub(s['end'], s['start']))
        builder, compound = BRep_Builder(), TopoDS_Compound()
        builder.MakeCompound(compound)
        for low, high in s['runs']:
            builder.Add(compound, _make_weld({**s, 'runs': None, 'start': _add(s['start'], _mul(low, direction)), 'end': _add(s['start'], _mul(high, direction))}))
        return compound
    start, size = s['start'], s['size']
    if s.get('cuts'):       # ends cut back to the edge of the part
        from mtstudio.kernel.geometry_bead_path import Run, solid
        run = Run(start, s['end'], size, s['a'], s['b'])
        run.cut = {(at, leg): s['cuts'][at][k] for at in (0, 1) for k, leg in enumerate(('out', 'up'))}
        made = solid([run], [(0, True)])
        if made is not None:
            return made
    polygon = BRepBuilderAPI_MakePolygon()
    for p in (start, _add(start, _mul(size, s['a'])), _add(start, _mul(size, s['b']))):
        polygon.Add(gp_Pnt(*p))
    polygon.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face(), gp_Vec(*_sub(s['end'], start))).Shape()


def _bead_runs(properties):
    """The runs of one bead solid in mm: the pieces a split bead lists in Weld runs ("36.0 + 36.0 mm"), else its one Weld length."""
    try:
        runs = [float(part) for part in str(properties.get('Weld runs') or '').replace('mm', '').split('+') if part.strip()]
    except ValueError:
        runs = []
    if runs:
        return runs
    return [float(str(properties.get('Weld length') or '0').split()[0])]


def weld_table(meshes):
    """CSV of the welds of a model, with the parts each joins: kernel/geometry_weld_lines.py."""
    from mtstudio.kernel.geometry_weld_lines import weld_table as listed
    return listed(meshes)


def _thickness(mesh):
    """The wall or plate thickness of a weldment part in mm: the wall in the stock name (SHS 40 x 40 x 3, CHS 48.3 x 3, FL 50 x 6, C 100 x 50 x 5/7 -> 5), else the smallest extent of its box."""
    import re
    properties = mesh.get('properties') or {}
    recorded = str(properties.get('Wall') or '').split()      # the member says its own wall: a rolled section's name (IPE 160, HEA 200) only holds its height
    if recorded:
        try:
            return float(recorded[0])
        except ValueError:
            pass
    stock = str(properties.get('Stock') or '')
    numbers = [] if re.match(r'(?:IPE|IPN|HE[ABM]|UPN|UPE|Custom)\b', stock) else re.findall(r'[0-9]+(?:\.[0-9]+)?', stock.split('/')[0] if '/' in stock else stock)
    if numbers:
        return float(numbers[-1])
    box = mesh.get('bounds') or [0.0] * 6
    return min(box[3] - box[0], box[4] - box[1], box[5] - box[2]) * 1000


def weld_check(meshes):
    """CSV: item, check, status, detail. Every weld bead against the parts it touches: its leg size not under the smallest the thicker part asks for nor over the thinner part's thickness, its
    length not under the shortest bead; and every pair of weldment members that touch with no bead touching both. The rules are the weld_rules spec pack (AWS D1.1 style rules of thumb): a
    check of the weld's proportions, not of its strength; the capacity row is the shear the beads touching a joint can carry, to compare with a load you know."""
    import csv
    import io
    from mtstudio.kernel.true_distance import distance as true_distance
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.kernel.geometry_specs import _pack
    rules = {**_pack('weld_rules.json')['default']}
    tolerance = rules['touch_tolerance'] / 1000
    pairs, _ = _shapes(meshes)
    parts = [(mesh, shape) for mesh, shape in pairs]
    beads = [index for index, (mesh, _) in enumerate(parts) if 'Weld size' in (mesh.get('properties') or {})]
    if not beads:
        raise ValueError('The model has no weld beads: add some with Weldments > Weld bead or Weld at contact')
    members = [index for index, (mesh, _) in enumerate(parts) if index not in beads and ((mesh.get('properties') or {}).get('Stock') or mesh.get('kind') == 'closed solid')]
    names = {index: str(parts[index][0].get('label') or parts[index][0].get('output_port') or f'part {index + 1}') for index in range(len(parts))}

    def touching(i, j):
        a, b = parts[i][0].get('bounds') or [0.0] * 6, parts[j][0].get('bounds') or [0.0] * 6
        if not all(a[k] - tolerance <= b[k + 3] and b[k] - tolerance <= a[k + 3] for k in range(3)):
            return False
        measure = true_distance(parts[i][1], parts[j][1])
        return measure.IsDone() and measure.Value() <= tolerance
    near = {index: {other for other in members if other != index and touching(index, other)} for index in [*beads, *members]}
    limits = sorted((float(upper), float(leg)) for upper, leg in rules['min_leg_by_thickness'].items())
    rows = []
    for bead in beads:
        properties = parts[bead][0]['properties']
        size = float(str(properties['Weld size']).split()[0])
        length = float(str(properties.get('Weld length') or '0').split()[0])
        label, held = names[bead], sorted(near[bead], key=lambda index: names[index])
        if properties.get('Weld type'):      # a groove or plug weld (audit WD-002): the fillet leg rules and bead lengths do not apply
            rows.append([label, 'size', 'ok', f"a {properties['Weld type']} weld: the fillet leg rules do not apply"])
            continue
        if held:
            thicknesses = [(_thickness(parts[index][0]), names[index]) for index in held]
            thick, thin = max(thicknesses), min(thicknesses)
            wanted = next(leg for upper, leg in limits if thick[0] <= upper + 1e-9) if thick[0] <= limits[-1][0] else limits[-1][1]
            largest = thin[0] * float(rules['max_leg_factor'])
            if size > largest + 1e-9:
                rows.append([label, 'size', 'fail', f'a {size:g} mm leg on {thin[1]}, which is only {thin[0]:g} mm thick: the weld is bigger than the metal it holds'])
            elif size < wanted - 1e-9:
                rows.append([label, 'size', 'warn', f'a {size:g} mm leg is under the {wanted:g} mm usually asked for {thick[1]}, {thick[0]:g} mm thick'])
            else:
                rows.append([label, 'size', 'ok', f'a {size:g} mm leg between {wanted:g} mm and {largest:g} mm for {thin[1]} and {thick[1]}'])
        else:
            rows.append([label, 'size', 'warn', 'touches none of the weldment members: it cannot be checked against their thickness'])
        shortest = max(float(rules['min_bead_length']), float(rules['min_bead_length_per_leg']) * size)
        runs = _bead_runs(properties)
        for number, run in enumerate(runs, 1):      # a split bead is checked run by run
            name = label if len(runs) == 1 else f'{label} run {number}'
            rows.append([name, 'length', 'warn' if run < shortest - 1e-9 else 'ok', f'{run:g} mm long' + (f', under the {shortest:g} mm a bead of this size should be at least' if run < shortest - 1e-9 else '')])
    covered, capacity = set(), {}
    allowable = float(rules['weld_metal_strength']) * float(rules['allowable_shear_factor'])   # MPa on the throat
    for bead in beads:
        properties = parts[bead][0]['properties']
        size = float(str(properties['Weld size']).split()[0])
        length = float(str(properties.get('Weld length') or '0').split()[0])
        newtons = float(rules['throat_factor']) * size * length * allowable                  # mm x mm x MPa = N
        if properties.get('Weld type'):      # a groove or plug weld joins the parts, but its capacity is not a fillet's
            newtons = 0.0
        for pair in ((a, b) for a in near[bead] for b in near[bead] if a < b):
            covered.add(tuple(sorted(pair)))
            capacity[tuple(sorted(pair))] = capacity.get(tuple(sorted(pair)), 0.0) + newtons
    for a in members:
        for b in sorted(near[a] & set(members)):
            if a < b:
                welded = (a, b) in covered
                rows.append([f'{names[a]} x {names[b]}', 'joint', 'ok' if welded else 'warn', 'a bead touches both' if welded else 'the two touch with no weld bead touching both (they may be joined another way)'])
                if welded and capacity[(a, b)] > 0:      # only fillet beads give a capacity
                    rows.append([f'{names[a]} x {names[b]}', 'capacity', 'ok', f'the beads touching both can carry about {capacity[(a, b)] / 1000:.1f} kN in shear ({allowable:g} MPa on the throat): compare it with your load, this is not a strength check'])
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['item', 'check', 'status', 'detail'])
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')


def bar_plan(meshes, quantity=1):
    """{(stock, bar length mm, kerf mm): (bars, used mm, [(cuts, load)])}: the bars to buy for `quantity` products. Members of the same stock, stock
    length and kerf are cut from bars of that length, longest first into the first bar with room (each cut takes its length and the saw kerf)."""
    groups = {}
    for mesh in meshes:
        properties = mesh.get('properties') or {}
        if 'Stock' not in properties or 'Cut length' not in properties or 'Plate' in properties or str(properties['Stock']).startswith('PL '):
            continue      # a plate is not sawn from a bar
        number = lambda text, default: float(str(text).split()[0]) if text else default
        key = (properties['Stock'], number(properties.get('Stock length'), 6000.0), number(properties.get('Kerf'), 3.0))
        groups.setdefault(key, []).extend([number(properties['Cut length'], 0.0)] * max(1, int(quantity)))
    if not groups:
        raise ValueError('The model has no frame members: add some with Weldments > Structural member')
    plans = {}
    for (stock, bar_length, kerf), cuts in sorted(groups.items()):
        bars = []   # each: the cuts and the length they and their kerfs take
        for cut in sorted(cuts, reverse=True):
            if cut + kerf > bar_length + 1e-9:
                raise ValueError(f'A {cut:g} mm cut of {stock} is longer than the {bar_length:g} mm bar it is cut from: raise stockLength')
            bar = next((item for item in bars if item[1] + cut + kerf <= bar_length + 1e-9), None)
            if bar is None:
                bar = [[], 0.0]
                bars.append(bar)
            bar[0].append(cut)
            bar[1] += cut + kerf
        better = fewest_bars(cuts, bar_length, kerf, len(bars))
        plans[(stock, bar_length, kerf)] = (len(better or bars), sum(cuts), better or bars)
    return plans


def fewest_bars(cuts, bar_length, kerf, first_fit, patterns_max=20000, seconds=5.0):
    """The cutting-stock problem solved exactly: the fewest bars that give every cut, as [[cuts], load], or None when first fit (longest first) is
    already as few as can be, or the problem is too big to solve here. Every way of cutting one bar (a pattern) is listed, and an integer programme
    (HiGHS, through scipy.optimize.milp) picks how many bars to cut each way. First fit is never more than 22 % above the fewest, but on a batch of
    long members that is a bar or more to buy."""
    import math
    need = {}
    for cut in cuts:
        need[cut] = need.get(cut, 0) + 1
    lengths = sorted(need, reverse=True)
    if first_fit <= math.ceil(sum(cut + kerf for cut in cuts) / bar_length - 1e-9):
        return None      # first fit already reaches the bound: no plan has fewer bars
    patterns = []

    def grow(index, room, counts):
        if len(patterns) > patterns_max:
            return
        if index == len(lengths):
            if any(counts):
                patterns.append(tuple(counts))
            return
        size = lengths[index] + kerf
        most = min(need[lengths[index]], int((room + 1e-9) // size))
        for many in range(most, -1, -1):
            counts.append(many)
            grow(index + 1, room - many * size, counts)
            counts.pop()
    grow(0, bar_length, [])
    if not patterns or len(patterns) > patterns_max:
        return None
    try:
        import numpy
        from scipy.optimize import Bounds, LinearConstraint, milp
    except ImportError:
        return None
    table = numpy.array(patterns, dtype=float).T          # one row per cut length, one column per pattern
    demand = numpy.array([need[length] for length in lengths], dtype=float)
    found = milp(c=numpy.ones(len(patterns)), constraints=LinearConstraint(table, lb=demand, ub=numpy.inf),
                 integrality=numpy.ones(len(patterns)), bounds=Bounds(0, numpy.inf), options={'time_limit': seconds})
    if found.x is None:
        return None
    left = dict(need)
    bars = []
    for column, times in enumerate(numpy.round(found.x).astype(int)):
        for _ in range(times):
            taken = []
            for length, many in zip(lengths, patterns[column]):
                give = min(many, left[length])     # a pattern that gives more than is left gives only what is needed
                taken += [length] * give
                left[length] -= give
            if taken:
                bars.append([taken, sum(cut + kerf for cut in taken)])
    if any(left.values()) or len(bars) >= first_fit:
        return None
    return sorted(bars, key=lambda bar: -bar[1])


def cut_plan(meshes, quantity=1):
    """CSV: the bars to buy (bar_plan), with the cuts on each bar, what is left of it, and the bars, saw kerf and offcut per stock."""
    import csv
    import io
    plans = bar_plan(meshes, quantity)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['stock', 'stock_length_mm', 'bar', 'cuts_mm', 'used_mm', 'offcut_mm'])
    summary = []
    for (stock, bar_length, kerf), (count, used_all, bars) in plans.items():
        for number, (taken, load) in enumerate(bars, 1):
            writer.writerow([stock, f'{bar_length:g}', number, ' + '.join(f'{cut:g}' for cut in taken), f'{sum(taken):g}', f'{bar_length - load:g}'])
        offcut = sum(bar_length - load for _, load in bars)       # what is left of the bars: the kerfs are neither used nor left (audit PRD-027)
        summary.append((stock, bar_length, count, used_all, offcut, count * bar_length))
    for stock, bar_length, count, used, offcut, bought in summary:
        writer.writerow(['TOTAL', stock, f'{count} bars of {bar_length:g} mm', '', f'{used:g}', f'{offcut:g} ({offcut / bought * 100:.1f}% of the stock bought; saw kerf {bought - used - offcut:g} mm)'])
    if quantity > 1:
        writer.writerow([f'# For {int(quantity)} products.'])
    writer.writerow(['# Each cut takes its length and the saw kerf from the bar; the offcut is what is left. Members are cut longest first into the first bar with room.'])
    return out.getvalue().encode('utf-8')


# ---------------------------------------------------------------- trim / extend
def _trim_to_body(raw, member, spec, base):
    """Audit WD-003 (2026-12-08): the member's end run on into another body (a member it butts against) and cut where it meets it, so it ends on
    that body's face, flat or round (a tube on a tube is coped). The end is start, end or nearest (the end nearer the body). A body that covers only
    part of the member (a rail cut to a mitre at the corner the leg stands under) would let the rest of it run on past: then a member is taken
    with its whole length, over the corner, and any other body by the first flat face met (audit TR-007: the leg ran 81 mm through the corner)."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, shape_of, spec_of
    from mtstudio.kernel.occ_compat import bbox_limits
    body = raw['body']
    start, end = base['start'], base['end']
    length = math.dist(start, end)
    axis = _unit(_sub(end, start))
    box = Bnd_Box()
    BRepBndLib.Add_s(shape_of(body), box)
    x0, y0, z0, x1, y1, z1 = bbox_limits(box)
    along = [_dot(_sub([x, y, z], start), axis) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    near, far = min(along), max(along)
    which = str(raw.get('end') or 'nearest').strip().lower()
    if which not in ('start', 'end', 'nearest'):
        raise ValueError('end must be one of: start, end, nearest')
    if which == 'nearest':
        which = 'start' if abs(near + far) / 2 <= abs((near + far) / 2 - length) else 'end'
    margin = 0.001 + 0.5 * (base['width'] + base['height'])
    if which == 'end':      # long enough to pass right through the body: what is beyond it is a separate piece and goes
        grown, other = _with_extension(spec, 'ext1', max(far - length, 0.0) + margin + base.get('ext1', 0.0)), start
    else:
        grown, other = _with_extension(spec, 'ext0', max(-near, 0.0) + margin + base.get('ext0', 0.0)), end
    travel = axis if which == 'end' else _mul(-1, axis)

    def cut_by(*boundaries):
        left = grown
        for boundary in boundaries:
            left = {'op': 'boolean', 'kind': 'difference', 'a': left, 'b': boundary, 'bodies': True}
        return native_solid({'op': 'solid_at', 'point': list(other), 'solid': left})
    result = cut_by(spec_of(body))
    whole = native_solid(grown)
    if result['volume'] >= whole['volume'] - 1e-12:
        raise ValueError(f"The member's {which} does not meet that body: run the member toward it, or pick the other end")
    tip = _span(shape_of(whole), travel)[1]

    def runs_past(solid):
        return _span(shape_of(solid), travel)[1] > tip - 1e-6
    flat = None
    if runs_past(result):
        across = _base_member(spec_of(body))
        if across is not None:
            # the neighbour at a mitred corner is this member mirrored in the mitre: both together are the boundary
            from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
            met = _span(BRepAlgoAPI_Common(shape_of(whole), shape_of(body)).Shape(), axis)[0 if which == 'end' else 1]
            meeting = _add(start, _mul(met - _dot(start, axis), axis))      # where the member's own line reaches the body
            result = cut_by(spec_of(body), *({'op': 'transform', 'kind': 'mirror', 'base': spec_of(body), 'point': cut['origin'], 'normal': cut['normal']}
                                             for cut in _end_trims(spec_of(body))
                                             if abs(_dot(_sub(meeting, cut['origin']), cut['normal'])) <= diagonal_of(base)))
            if runs_past(result):      # the corner is no mitre: the member taken on over it, straight
                more = diagonal_of(base) + diagonal_of(across)
                result = cut_by({**across, 'ext0': max(across.get('ext0', 0.0), more), 'ext1': max(across.get('ext1', 0.0), more)})
        if across is None or runs_past(result):
            flat = _first_flat_face(shape_of(whole), shape_of(body), travel)
            if flat is None:
                raise ValueError(f"The member's {which} runs on past that body, which covers only part of it and has no flat face to stop at: "
                                 'trim the member to a plane, or pick a body it meets with its whole width')
            result = native_solid({'op': 'trim', 'solid': grown, 'origin': flat[0], 'normal': flat[1], 'keep': 'above'})
    if flat is None:      # cut off by one flat face after all (a rail's side): a saw cut with an angle to state, not a shape that follows the body
        face = _first_flat_face(shape_of(whole), shape_of(body), travel)
        sawn = face and native_solid({'op': 'trim', 'solid': grown, 'origin': face[0], 'normal': face[1], 'keep': 'above'})
        flat = face if sawn and abs(sawn['volume'] - result['volume']) <= 1e-6 * whole['volume'] else None
    result = _carry(result, member)
    props = dict(member.get('properties') or {})
    props['Cut length'] = f"{_cut_length(result, {'axis': axis}) * 1000:.1f} mm"
    # its end follows the body's face: no single mitre angle to state, unless it was cut by one flat face
    _state_end(props, spec, which, flat and flat[1], axis)
    result['properties'] = props
    return result


def _end_trims(spec):
    """The plane cuts a member's build tree holds, the last one first."""
    cuts = []
    while isinstance(spec, dict) and spec.get('op') in ('trim', 'boolean', 'solid_at'):
        if spec['op'] == 'trim':
            cuts.append(spec)
        spec = spec.get('a') if spec['op'] == 'boolean' else spec.get('solid')
    return cuts


def diagonal_of(member):
    return math.hypot(member['width'], member['height']) + 2 * math.hypot(*(member.get('shift') or (0.0, 0.0)))


def _first_flat_face(member, body, travel):
    """(a point, the normal toward the member) of the first flat face of a body that a member running along `travel` goes into, or None."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces
    from mtstudio.kernel.geometry_surface_recipes import area
    best = None
    for face in _unique_faces(body):
        normal = _face_normal(face)
        if normal is None or _dot(normal, travel) > -1e-3:      # only faces that look back at the member
            continue
        shared = BRepAlgoAPI_Common(face, member)
        if not shared.IsDone() or area(shared.Shape()) <= 1e-12:
            continue
        start = _span(shared.Shape(), travel)[0]
        if best is None or start < best[0] - 1e-9:
            low, _ = _span(face, list(normal))
            best = (start, _mul(low, list(normal)), list(normal))
    return best and best[1:]


def _state_end(props, spec, which, normal, axis):
    """Write a new cut into the End cuts text: its angle (and how it lies to the mitre at the other end), or 'to body' for an end that is not one
    flat cut."""
    ends = _ends_of(props.get('End cuts'))
    if ends is None:
        return
    mine = 0 if which == 'start' else 1
    if normal is None:
        ends[mine], lean = 'to body', ''
    else:
        ends[mine] = _cut_angle([normal], axis)
        theirs = [list(cut['normal']) for cut in _end_trims(spec) if (_dot(cut['normal'], axis) < 0) == (mine == 0) and ends[1 - mine] != '0']
        sides = [[normal], theirs] if mine == 0 else [theirs, [normal]]
        lean = _lean(*sides, axis)
    props['End cuts'] = ' / '.join(ends) + lean


def _base_member(spec):
    """The straight member op at the bottom of a spec (under its end cuts), or None."""
    while isinstance(spec, dict):
        if spec.get('op') == 'member':
            return spec
        spec = spec.get('solid') if spec.get('op') in ('trim', 'solid_at') else spec.get('a') if spec.get('op') == 'boolean' else None      # solid_at: an end taken to a body
    return None


def _with_extension(spec, which, amount):
    if spec.get('op') == 'member':
        out = dict(spec)
        out[which] = amount
        return out
    key = 'a' if spec.get('op') == 'boolean' else 'solid'
    return {**spec, key: _with_extension(spec[key], which, amount)}


def trim_extend(raw):
    """Take a member's end exactly to a plane: the end is run on until it reaches the plane (extend) or cut back to it (trim), square or at the plane's
    angle. `end` start, end or nearest (the end closer to the plane). Cuts already made at that end by a corner join stay, so do this to a member
    made with corner none, or to the end that has no join."""
    from mtstudio.kernel.geometry_kernel import _carry, _direction, _num, native_solid, spec_of
    member = raw['member']
    spec = spec_of(member)
    base = _base_member(spec)
    if base is None:
        raise ValueError('Trim/extend works on a structural member (a straight profile along a line)')
    if raw.get('body') is not None:
        if raw.get('plane'):
            raise ValueError('Trim/extend takes the end to a plane or to a body, not both')
        return _trim_to_body(raw, member, spec, base)
    if not raw.get('plane'):
        raise ValueError('Trim/extend needs a plane, or a body (another member) to take the end to')
    plane = raw['plane']
    normal = list(_direction(plane['normal'], 'plane normal'))
    origin = [_num(c, 'plane origin') for c in plane['origin']]
    start, end = base['start'], base['end']
    length = math.dist(start, end)
    axis = _unit(_sub(end, start))
    slope = _dot(normal, axis)
    if abs(slope) < 1e-6:
        raise ValueError('The plane runs parallel to the member: it never meets its axis')
    s = _dot(normal, _sub(origin, start)) / slope   # distance along the axis, from the start, where the axis meets the plane
    which = str(raw.get('end') or 'nearest').strip().lower()
    if which not in ('start', 'end', 'nearest'):
        raise ValueError('end must be one of: start, end, nearest')
    if which == 'nearest':
        which = 'start' if abs(s) <= abs(s - length) else 'end'
    margin = 4 * (base['width'] + base['height']) / max(abs(slope), 0.1)
    if which == 'end':
        grown = _with_extension(spec, 'ext1', max(s - length, 0.0) + margin + base.get('ext1', 0.0))
        other = start
    else:
        grown = _with_extension(spec, 'ext0', max(-s, 0.0) + margin + base.get('ext0', 0.0))
        other = end
    keep = normal if _dot(normal, _sub(other, origin)) > 0 else _mul(-1, normal)
    result = _carry(native_solid({'op': 'trim', 'solid': grown, 'origin': origin, 'normal': keep, 'keep': 'above'}), member)
    props = dict(member.get('properties') or {})
    length_now = _cut_length(result, {'axis': axis})
    props['Cut length'] = f'{length_now * 1000:.1f} mm'
    _state_end(props, spec, which, keep, axis)
    result['properties'] = props
    return result
