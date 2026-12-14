"""Thread forms and options beyond the ISO / Unified / pipe V threads of geometry_thread (SolidCraft's Thread command):

- Forms: trapezoidal (ISO 2904, Tr, 30 degrees), Acme (ASME B1.5, 29 degrees, inch), buttress (DIN 513, S, 3 and 30 degree flanks), besides
  the standard V forms. A form's numbers (depth, crest, flank angles) and its usual pitch per size are below.
- Multi-start threads: `starts` ridges side by side, each advancing starts x pitch per turn (the lead).
- A tip chamfer choice for the threaded rod (both ends, start, end or none).
- A thread on an existing round face (threadOnFace): the cylinder face of a shaft (external) or of a bore (internal) gets the helical
  thread over its length or part of it; cosmetic only records it.

Sizes: Tr and S take the nominal diameter (Tr20, S20, or 20, or M20); Acme takes an inch size (1/2, 1-1/4). Pitch is coarse (the form's
usual pitch for the size) or a number in mm (any value for these forms; Acme: a pitch in mm too)."""
from __future__ import annotations

import math

FORMS = ('standard', 'trapezoidal', 'acme', 'buttress')
CHAMFERS = ('both', 'start', 'end', 'none')

# ISO 2904 preferred pitches (mm) by nominal diameter; DIN 513 buttress uses the same series
TRAPEZOIDAL = {8: 1.5, 9: 2, 10: 2, 11: 2, 12: 3, 14: 3, 16: 4, 18: 4, 20: 4, 22: 5, 24: 5, 26: 5, 28: 5, 30: 6, 32: 6, 34: 6, 36: 6, 38: 7,
               40: 7, 42: 7, 44: 7, 46: 8, 48: 8, 50: 8, 52: 8, 55: 9, 60: 9, 65: 10, 70: 10, 75: 10, 80: 10, 85: 12, 90: 12, 95: 12, 100: 12}
# ASME B1.5 general-purpose Acme: inch size -> threads per inch
ACME = {'1/4': 16, '5/16': 14, '3/8': 12, '7/16': 12, '1/2': 10, '5/8': 8, '3/4': 6, '7/8': 6, '1': 5, '1-1/8': 5, '1-1/4': 5, '1-3/8': 4,
        '1-1/2': 4, '1-3/4': 4, '2': 4, '2-1/4': 3, '2-1/2': 3, '2-3/4': 3, '3': 2}


def _inches(text):
    whole, _, fraction = text.partition('-') if '/' in text.partition('-')[2] else ('', '', text) if '/' in text else (text, '', '')
    value = float(whole) if whole else 0.0
    if fraction:
        top, bottom = fraction.split('/')
        value += float(top) / float(bottom)
    return value


def _trapezoid_clearance(pitch):
    return 0.15 if pitch <= 1.5 else 0.25 if pitch <= 5 else 0.5 if pitch <= 12 else 1.0


def form_spec(form, size, pitch='coarse'):
    """The thread's numbers in mm for a non-standard form: nominal (major) diameter, pitch, depth, crest width / pitch, the two flank angles
    (degrees, leading and trailing), the designation and standard."""
    form = str(form).strip().lower()
    key = str(size).strip().upper().replace(' ', '')
    text = str(pitch or 'coarse').strip().lower().replace('mm', '').strip()
    if form in ('trapezoidal', 'buttress'):
        digits = key.lstrip('TRSM') if key[:1] in 'TSM' else key
        try:
            nominal = float(digits)
        except ValueError:
            raise ValueError(f"A {form} thread size is its diameter in mm, such as {'Tr' if form == 'trapezoidal' else 'S'}20 or 20")
        if text in ('', 'coarse', 'fine'):
            if int(nominal) not in TRAPEZOIDAL or nominal != int(nominal):
                raise ValueError(f'No standard {form} pitch for {nominal:g} mm: give the pitch in mm ({", ".join(str(d) for d in TRAPEZOIDAL)} have one)')
            p = float(TRAPEZOIDAL[int(nominal)])
        else:
            p = _pitch_number(text)
        if form == 'trapezoidal':
            depth = 0.5 * p + _trapezoid_clearance(p)
            return {'nominal': nominal, 'pitch': p, 'depth': depth, 'crest': 0.366, 'flanks': (15.0, 15.0), 'designation': f'Tr{nominal:g}x{p:g}',
                    'standard': 'ISO 2904 trapezoidal', 'form': form}
        return {'nominal': nominal, 'pitch': p, 'depth': 0.86777 * p, 'crest': 0.26384, 'flanks': (3.0, 30.0), 'designation': f'S{nominal:g}x{p:g}',
                'standard': 'DIN 513 buttress', 'form': form}
    if form == 'acme':
        inch = key.replace('"', '')
        if inch not in ACME:
            raise ValueError(f"No Acme size {size!r}: use an inch size such as {', '.join(list(ACME)[:6])}")
        nominal = _inches(inch) * 25.4
        p = 25.4 / ACME[inch] if text in ('', 'coarse', 'fine') else _pitch_number(text)
        return {'nominal': nominal, 'pitch': p, 'depth': 0.5 * p + 0.254, 'crest': 0.3707, 'flanks': (14.5, 14.5),
                'designation': f'{inch}-{25.4 / p:g} ACME-2G', 'standard': 'ASME B1.5 Acme', 'form': form}
    raise ValueError(f"form must be one of: {', '.join(FORMS)}")


def _pitch_number(text):
    try:
        value = float(text)
    except ValueError:
        raise ValueError("pitch must be 'coarse' or a pitch in mm such as 4")
    if value <= 0:
        raise ValueError('The pitch must be positive')
    return value


def check_starts(value):
    starts = int(value or 1)
    if starts < 1 or starts > 8:
        raise ValueError('starts must be 1 to 8')
    return starts


def multi_designation(designation, pitch, starts):
    """ISO 2904 writes a multi-start thread as Tr20x8(P4): the lead, then the pitch."""
    if starts == 1:
        return designation
    lead = pitch * starts
    if 'x' in designation:
        head = designation.rsplit('x', 1)[0]
        return f'{head}x{lead:g}(P{pitch:g})'
    return f'{designation} {starts}-start (lead {lead:g} mm)'


# ---------------------------------------------------------------- the helical ridge of any form
def form_ridge(r_in, r_out, pitch, length, hand='right', crest=0.125, flanks=(30.0, 30.0), starts=1):
    """The helical ridge(s) of a thread from z = 0 to `length` along +Z: a flat crest of crest x pitch at r_out and flanks leaning by
    flanks[0] (towards -z) and flanks[1] (towards +z), rooted at r_in. With several starts, `starts` ridges each advance starts x pitch per
    turn, turned 360 / starts degrees apart. Built as geometry_thread.helical_ridge builds one: four helical edges, ruled faces, end caps."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
    from OCP.BRepFill import BRepFill
    from OCP.BRepLib import BRepLib
    from OCP.Geom import Geom_CylindricalSurface
    from OCP.Geom2d import Geom2d_Line
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Ax1, gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d, gp_Trsf
    from mtstudio.kernel.kernel_options import moved_shape
    from mtstudio.kernel.occ_compat import _cast
    # For an external groove the narrow tip of the cutter faces the axis.
    height = abs(r_out - r_in)
    half_out = crest * pitch / 2
    lead_side = half_out + math.tan(math.radians(flanks[0])) * height
    trail_side = half_out + math.tan(math.radians(flanks[1])) * height
    if lead_side + trail_side >= pitch:
        raise ValueError('The thread is too deep for its pitch (the turns would overlap)')
    lead = pitch * starts
    sign = 1.0 if hand == 'right' else -1.0
    z_start, z_end = lead_side + 1e-6 * pitch, length - trail_side - 1e-6 * pitch
    if z_end - z_start < lead:
        raise ValueError(f'A thread needs at least one lead ({lead * 1000:g} mm) of length beyond its runout: the part is too short')
    turns = (z_end - z_start) / lead
    corners = [(r_in, -lead_side), (r_out, -half_out), (r_out, half_out), (r_in, trail_side)]
    edges = []
    for radius, dz in corners:
        surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), radius)
        edge = BRepBuilderAPI_MakeEdge(Geom2d_Line(gp_Pnt2d(0, z_start + dz), gp_Dir2d(sign * 2 * math.pi, lead)), surface, 0.0,
                                       turns * math.hypot(2 * math.pi, lead)).Edge()
        BRepLib.BuildCurves3d_s(edge)
        edges.append(edge)
    sewing = BRepBuilderAPI_Sewing(1e-7)
    for k in range(4):
        sewing.Add(BRepFill.Face_s(edges[k], edges[(k + 1) % 4]))
    for angle, z in ((0.0, z_start), (sign * 2 * math.pi * turns, z_end)):
        polygon = BRepBuilderAPI_MakePolygon()
        for radius, dz in corners:
            polygon.Add(gp_Pnt(radius * math.cos(angle), radius * math.sin(angle), z + dz))
        polygon.Close()
        sewing.Add(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face())
    sewing.Perform()
    shell = _cast('Shell', TopExp_Explorer(sewing.SewedShape(), TopAbs_SHELL).Current())
    one = BRepBuilderAPI_MakeSolid(shell).Solid()
    BRepLib.OrientClosedSolid_s(one)
    ridges = [one]
    for k in range(1, starts):
        turn = gp_Trsf()
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 2 * math.pi * k / starts)
        ridges.append(moved_shape(one, turn))
    return ridges


def _join_ridges(core, ridges, mode):
    """The core joined to (union) or cut by (difference) every ridge, one after the other, each step checked to be a sound solid."""
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    from mtstudio.kernel.geometry_thread import _sound
    result = core
    for ridge in ridges:
        result = _boolean_shape(mode, result, ridge)
        if not _sound(result):
            raise ValueError('The helical thread could not be joined to its core: try another length or cosmetic detail')
    return result


# ---------------------------------------------------------------- threaded rod options
def rod_wrap(impl):
    """IsoThreadedRod with form, starts and chamfer; at their defaults (standard, 1, both) the original threadedRod runs unchanged."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, op_assign_material
        from mtstudio.kernel.geometry_thread import DETAILS, HANDS, _unit, thread_spec
        form = str(raw.get('form') or 'standard').strip().lower()
        starts = check_starts(raw.get('starts', 1))
        chamfer = str(raw.get('chamfer') or 'both').strip().lower()
        if form not in FORMS:
            raise ValueError(f"form must be one of: {', '.join(FORMS)}")
        if chamfer not in CHAMFERS:
            raise ValueError(f"chamfer must be one of: {', '.join(CHAMFERS)}")
        if form == 'standard' and starts == 1:
            solid = impl(raw)
            if chamfer != 'both' and isinstance(solid, dict) and solid.get('build', {}).get('op') == 'threaded_rod' and solid['build'].get('detail') == 'modeled':
                from mtstudio.kernel.geometry_kernel import _carry
                solid = _carry(native_solid({**solid['build'], 'chamfer': chamfer}), solid)   # the builder reads it (geometry_thread._make_threaded_rod)
            return solid
        length = _num(raw['length'], 'length', positive=True)
        detail = str(raw.get('detail') or 'cosmetic').strip().lower()
        hand = str(raw.get('hand') or 'right').strip().lower()
        if detail not in DETAILS:
            raise ValueError(f"detail must be one of: {', '.join(DETAILS)}")
        if hand not in HANDS:
            raise ValueError(f"hand must be one of: {', '.join(HANDS)}")
        if form == 'standard':
            iso = thread_spec(raw['size'], raw.get('pitch', 'coarse'), raw.get('tolerance') or None)
            if iso['taper']:
                raise ValueError('A tapered pipe thread is made with one start')
            numbers = {'nominal': iso['major'], 'pitch': iso['pitch'], 'depth': (iso['major'] - iso['minorExternal']) / 2, 'crest': 0.125,
                       'flanks': (iso['halfAngle'], iso['halfAngle']), 'designation': iso['designation'], 'standard': iso['standard']}
        else:
            numbers = form_spec(form, raw['size'], raw.get('pitch', 'coarse'))
        start, end = list(_point(raw['axis']['startPoint'], 'axis start')), list(_point(raw['axis']['endPoint'], 'axis end'))
        axis = _unit([b - a for a, b in zip(start, end)])
        r_major = numbers['nominal'] / 2000
        r_minor = r_major - numbers['depth'] / 1000
        solid = native_solid({'op': 'p11_form_rod', 'origin': start, 'axis': axis, 'length': length, 'major': r_major, 'minor': r_minor,
                              'pitch': numbers['pitch'] / 1000, 'crest': numbers['crest'], 'flanks': list(numbers['flanks']), 'starts': starts,
                              'detail': detail, 'hand': hand, 'chamfer': chamfer})
        designation = multi_designation(numbers['designation'], numbers['pitch'], starts) + ('' if hand == 'right' else '-LH')
        solid['properties'] = {'Thread': designation, 'Standard': numbers['standard'], 'Description': f'Threaded rod {designation}',
                               'Stock length': f'{length * 1000:g} mm', 'Thread detail': detail}
        material = str(raw.get('material') or '').strip()
        return op_assign_material({'solid': solid, 'material': material}) if material else solid
    return run


def make_form_rod(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from mtstudio.kernel.geometry_kernel import _single_solid
    from mtstudio.kernel.geometry_thread import _place, lead_in
    core = BRepPrimAPI_MakeCylinder(s['minor'], s['length']).Shape()
    if s['detail'] == 'modeled':
        ridges = form_ridge(s['minor'] - 0.05 * s['pitch'], s['major'], s['pitch'], s['length'], s['hand'], s['crest'], tuple(s['flanks']), s['starts'])
        core = _join_ridges(core, ridges, 'union')
        core = lead_in(core, s['minor'] - 0.1 * s['pitch'], s['major'] + 0.0001, s['length'], s.get('chamfer', 'both'))
    return _place(_single_solid(core, 'threaded rod'), s['origin'], s['axis'])


# ---------------------------------------------------------------- thread on a round face
def _round_face(shape, near):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from mtstudio.kernel.geometry_kernel import _select_faces
    faces = _select_faces(shape, '', [near])
    if len(faces) != 1 or BRepAdaptor_Surface(faces[0]).GetType() != GeomAbs_Cylinder:
        raise ValueError('Pick a point on a cylindrical face (a shaft or a bore) to thread')
    return faces[0]


def _face_facts(shape, near):
    """(origin, direction, radius, low, high, internal) of the cylinder face nearest `near`: its axis, its reach along it and whether it is
    a bore (the material lies outside the face) or a shaft."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_construct import _extent_along, _revolution_axis, _xyz
    face = _round_face(shape, near)
    axis, radius, _ = _revolution_axis(face)
    origin, direction = _xyz(axis.Location()), _xyz(axis.Direction())
    low, high = _extent_along(face, origin, direction)
    along = sum((near[i] - origin[i]) * direction[i] for i in range(3))
    foot = [origin[i] + along * direction[i] for i in range(3)]
    radial = [near[i] - foot[i] for i in range(3)]
    size = math.sqrt(sum(c * c for c in radial)) or 1.0
    probe = [foot[i] + radial[i] / size * radius * 1.02 + 0.0 for i in range(3)]
    classifier = BRepClass3d_SolidClassifier(shape, gp_Pnt(*probe), 1e-7)
    return origin, direction, radius, low, high, classifier.State() == TopAbs_IN


def _numbers_for_face(form, size, pitch, radius, internal):
    """The thread's numbers (mm) for a face of `radius` (m): a named size, or 'auto' (the standard size whose major diameter is the shaft,
    or whose tap drill is the bore)."""
    from mtstudio.kernel.geometry_thread import INCH_SIZES, SIZES, thread_spec
    diameter = radius * 2000
    text = str(size or 'auto').strip()
    if form == 'standard':
        if text.lower() == 'auto':
            candidates = [thread_spec(key, pitch, internal=internal) for key in (*SIZES, *INCH_SIZES)]
            measure = (lambda spec: abs(spec['minorInternal'] - diameter)) if internal else (lambda spec: abs(spec['nominal'] - diameter))
            best = min(candidates, key=measure)
            if measure(best) > 0.12 * diameter:
                raise ValueError(f'No standard thread fits a {diameter:.3g} mm {"bore" if internal else "shaft"}: name the size')
            spec = best
        else:
            spec = thread_spec(text, pitch, internal=internal)
        depth = (spec['major'] - spec['minorExternal']) / 2 if not internal else (spec['nominal'] - spec['minorInternal']) / 2
        return {'pitch': spec['pitch'], 'depth': depth, 'crest': 0.125, 'flanks': (spec['halfAngle'], spec['halfAngle']), 'designation': spec['designation'],
                'standard': spec['standard']}
    if text.lower() == 'auto':
        if form == 'acme':
            raise ValueError('Name the Acme size (an inch size such as 1/2)')
        text = f'{round(diameter):g}' if not internal else None
        if text is None:   # a bore: the nominal size is the bore plus the thread depth on each side
            for nominal in TRAPEZOIDAL:
                numbers = form_spec(form, nominal, pitch)
                if abs(nominal - 2 * numbers['depth'] - diameter) < 0.12 * diameter and abs(nominal - 2 * numbers['depth'] - diameter) < 1.5:
                    return numbers
            raise ValueError(f'No standard {form} thread fits a {diameter:.3g} mm bore: name the size')
    return form_spec(form, text, pitch)


def op_thread_on_face(raw):
    """A thread on an existing cylinder face of a solid: a shaft gets an external thread, a bore an internal one. at is a point on the face;
    length 0 threads the whole face from its end (offset in from that end; reverse starts from the other end). size auto picks the standard
    size that fits the face. detail cosmetic records the thread only (Thread property); modeled cuts the real helix."""
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_thread import DETAILS, HANDS
    from mtstudio.kernel.geometry_upto import flag
    points = raw.get('at') or []
    if not points:
        raise ValueError('Pick a point on the round face to thread (at)')
    near = list(_point(points[0], 'at'))
    form = str(raw.get('form') or 'standard').strip().lower()
    if form not in FORMS:
        raise ValueError(f"form must be one of: {', '.join(FORMS)}")
    detail = str(raw.get('detail') or 'cosmetic').strip().lower()
    hand = str(raw.get('hand') or 'right').strip().lower()
    if detail not in DETAILS:
        raise ValueError(f"detail must be one of: {', '.join(DETAILS)}")
    if hand not in (*HANDS, 'both'):
        raise ValueError(f"hand must be one of: {', '.join(HANDS)}")
    starts = check_starts(raw.get('starts', 1))
    length = _num(raw.get('length', 0.0) or 0.0, 'length', nonnegative=True)
    offset = _num(raw.get('offset', 0.0) or 0.0, 'offset', nonnegative=True)
    ease = _num(raw.get('easeOut', 0.0) or 0.0, 'easeOut', nonnegative=True)
    solid = raw['solid']
    shape = shape_of(solid)
    origin, direction, radius, low, high, internal = _face_facts(shape, near)
    numbers = _numbers_for_face(form, raw.get('size', 'auto'), raw.get('pitch', 'coarse'), radius, internal)
    run = (high - low) - offset if length <= 1e-12 else length
    if run <= 0 or offset + run > (high - low) + 1e-9:
        raise ValueError(f'The thread ({(offset + run) * 1000:.4g} mm with its offset) is longer than the face ({(high - low) * 1000:.4g} mm)')
    if flag(raw.get('reverse')):
        start = [origin[i] + (high - offset) * direction[i] for i in range(3)]
        way = [-c for c in direction]
    else:
        start = [origin[i] + (low + offset) * direction[i] for i in range(3)]
        way = list(direction)
    designation = multi_designation(numbers['designation'], numbers['pitch'], starts)
    designation += {'left': '-LH', 'both': ' both hands,'}.get(hand, '')
    if detail == 'cosmetic':
        result = dict(solid)
    else:
        result = _carry(native_solid({'op': 'p11_face_thread', 'solid': spec_of(solid), 'origin': start, 'axis': way, 'length': run, 'radius': radius,
                                      'internal': internal, 'depth': numbers['depth'] / 1000, 'pitch': numbers['pitch'] / 1000, 'crest': numbers['crest'],
                                      'flanks': list(numbers['flanks']), 'starts': starts, 'hand': hand,
                                      **({'easeOut': ease} if ease > 0 else {})}), solid)
    properties = dict(result.get('properties') or {})
    note = f"{designation} {'internal' if internal else 'external'}, {run * 1000:g} long"
    properties['Thread'] = '; '.join(filter(None, [properties.get('Thread'), note]))
    properties['Thread detail'] = detail
    if ease > 0 and detail != 'cosmetic':
        properties['Thread'] += f', ease-out {ease * 1000:g}'
    result['properties'] = properties
    return result


def _eased(ridges, r_floor, r_top, length, ease):
    """The ridges with their last `ease` of length faded out: each is cut to an envelope whose radius is r_top up to length - ease and then falls straight
    to r_floor at the end of the thread, so the crests sink into the surface over the last turns instead of stopping square."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    from mtstudio.kernel.geometry_thread import _sound
    if ease <= 0:
        return ridges
    ease = min(ease, 0.9 * length)
    polygon = BRepBuilderAPI_MakePolygon()
    for x, z in ((0.0, -1e-3), (r_top + 1e-3, -1e-3), (r_top + 1e-3, length - ease), (r_floor, length), (0.0, length)):
        polygon.Add(gp_Pnt(x, 0, z))
    polygon.Close()
    envelope = BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face(), gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))).Shape()
    out = []
    for ridge in ridges:
        cut = _boolean_shape('intersection', ridge, envelope)
        if not _sound(cut):
            raise ValueError('The ease-out of the thread could not be cut: try another length or a shorter ease-out')
        out.append(cut)
    return out


def make_face_thread(s):
    """External: the material between the minor diameter and the face (a little past it) is taken off over the length and the ridge put
    back; internal: the helical groove cut out from the bore to the major diameter."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    from mtstudio.kernel.geometry_thread import _place
    base = build_shape(s['solid'])
    r, depth, pitch, length = s['radius'], s['depth'], s['pitch'], s['length']
    if s['hand'] == 'both':
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone
        from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
        from mtstudio.kernel.kernel_options import moved_shape
        from mtstudio.kernel.geometry_thread import _sound
        internal = s['internal']
        clearance = 0.02 * pitch
        root = r - clearance if internal else r + clearance
        tip = r + depth if internal else r - depth
        if tip <= 0:
            raise ValueError('The thread is deeper than the shaft radius')
        ease = min(s.get('easeOut', 0.0), length * 0.9)
        # Run intersecting-helix booleans in millimetres to keep the precision
        # of the intersection curves well below the width of a thread crest.
        scale = gp_Trsf()
        scale.SetScale(gp_Pnt(), 1000)
        shape = moved_shape(base, scale)
        for hand in ('right', 'left'):
            cutters = form_ridge(root, tip, pitch, length, hand, s['crest'], tuple(s['flanks']), s['starts'])
            phase = gp_Trsf()
            phase.SetRotation(gp_Ax1(gp_Pnt(), gp_Dir(0, 0, 1)), (0.31 if hand == 'right' else 1.37) / s['starts'])
            cutters = [moved_shape(cutter, phase) for cutter in cutters]
            if ease and internal:
                cutters = _eased(cutters, root, tip, length, ease)
            elif ease:
                stop = _place(BRepPrimAPI_MakeCone(tip, root, ease).Shape(), [0, 0, length - ease], [0, 0, 1])
                cutters = [_boolean_shape('difference', cutter, stop) for cutter in cutters]
            for cutter in cutters:
                tool = moved_shape(_place(cutter, s['origin'], s['axis']), scale)
                shape = _boolean_shape('difference', shape, tool, fuzzy=1e-5)
                if not _sound(shape):
                    raise ValueError('The two thread grooves could not be cut into the picked face')
        return _single_solid(moved_shape(shape, scale.Inverted()), 'Crossed thread on face')
    if s['internal']:
        ridges = form_ridge(r - 0.05 * pitch, r + depth, pitch, length, s['hand'], s['crest'], tuple(s['flanks']), s['starts'])
        ridges = _eased(ridges, r - 0.05 * pitch, r + depth, length, s.get('easeOut', 0.0))
        shape = base
        for ridge in ridges:
            shape = _boolean_shape('difference', shape, _place(ridge, s['origin'], s['axis']))
        return _single_solid(shape, 'Thread on face')
    r_minor = r - depth
    if r_minor <= 0:
        raise ValueError('The thread is deeper than the shaft radius')
    ring = _boolean_shape('difference', BRepPrimAPI_MakeCylinder(r + 0.1 * pitch, length).Shape(), BRepPrimAPI_MakeCylinder(r_minor, length).Shape())
    shape = _boolean_shape('difference', base, _place(ring, s['origin'], s['axis']))
    ridges = form_ridge(r_minor - 0.05 * pitch, r, pitch, length, s['hand'], s['crest'], tuple(s['flanks']), s['starts'])
    ridges = _eased(ridges, r_minor - 0.05 * pitch, r, length, s.get('easeOut', 0.0))
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    for ridge in ridges:   # a plain fuse: merging same-domain faces would join the ridge crests to the shaft's own face and spoil the solid
        fuse = tuned_boolean(BRepAlgoAPI_Fuse, shape, _place(ridge, s['origin'], s['axis']))
        if not fuse.IsDone():
            raise ValueError('The thread could not be joined to the shaft')
        shape = fuse.Shape()
    return _single_solid(shape, 'Thread on face')
