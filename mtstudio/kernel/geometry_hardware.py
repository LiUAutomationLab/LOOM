"""Hardware: the hole wizard and standard fasteners.

Holes go into the face nearest a point, along its normal: simple (clearance), counterbore, countersink or tapped (the tap drill, with the thread
noted in the part's Holes property). Fasteners are ISO metric parts built along an axis line, threads not drawn: socket head cap screws (ISO 4762),
hex bolts (ISO 4017), hex nuts (ISO 4032) and plain washers (ISO 7089), and a stack that fits all four to a grip length. Each carries Part number,
Description and Standard properties, so the bill of materials lists it. Fastener sizes are the common ones, M3 to M20, in millimetres; holes reach
M1.6 to M64 (the hole_sizes spec pack).
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_extrusion import TOLERANCE

SIZES = ('M3', 'M4', 'M5', 'M6', 'M8', 'M10', 'M12', 'M16', 'M20')
HOLE_KINDS = ('simple', 'counterbore', 'countersink', 'tapped', 'counterdrill')   # counterdrill: a counterbore made by a bigger drill, its floor the drill's 118 degree point (PF-006)
FITS = ('normal', 'close')
PARTS = ('screw', 'bolt', 'nut', 'washer', 'stack-screw', 'stack-bolt', 'stack-washer-top', 'stack-washer-bottom', 'stack-nut')
LENGTHS = (6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100, 110, 120, 140, 160, 180, 200)

# size: (nominal d, pitch, tap drill, clearance close, clearance normal, counterbore dia, counterbore depth, countersink dia)   [hole wizard, mm]
# The metric rows live in the hole_sizes spec pack (Standard Library/Specs/hole_sizes.json, M1.6 to M64; a shop adds its own in User Library/Specs),
# not in this file (Audit PF-006, 2026-12-08). Its M3 to M20 rows are the numbers this table held before, so every saved hole builds the same.
HOLE_COLUMNS = ('nominal', 'pitch', 'tap drill', 'clearance close', 'clearance normal', 'counterbore diameter', 'counterbore depth', 'countersink diameter')


def _metric_holes():
    from mtstudio.kernel.geometry_specs import optional_pack
    rows = {}
    for size, entry in optional_pack('hole_sizes.json').items():
        if isinstance(entry, dict) and entry.get('system', 'metric') == 'metric':
            missing = [column for column in HOLE_COLUMNS if not isinstance(entry.get(column), (int, float))]
            if missing:
                raise ValueError(f"hole_sizes.json: {size} lacks {', '.join(missing)}")
            rows[str(size).strip().upper()] = tuple(entry[column] for column in HOLE_COLUMNS)
    return rows


HOLES = _metric_holes()
# Heads a counterbore is sized for besides the socket cap screw (ISO 4762, the HOLES table): size: (head dia dk, head height k).
# button ISO 7380-1, low head DIN 7984, hex ISO 4017 (dk = across corners). The counterbore is dk + 1 mm wide and k + 0.4 mm deep.
HEADS = {
    'button': {'M3': (5.7, 1.65), 'M4': (7.6, 2.2), 'M5': (9.5, 2.75), 'M6': (10.5, 3.3), 'M8': (14.0, 4.4), 'M10': (17.5, 5.5), 'M12': (21.0, 6.6), 'M16': (28.0, 8.8)},
    'low head': {'M3': (5.5, 2.0), 'M4': (7.0, 2.8), 'M5': (8.5, 3.5), 'M6': (10.0, 4.0), 'M8': (13.0, 5.0), 'M10': (16.0, 6.0), 'M12': (18.0, 7.0), 'M16': (24.0, 9.0),
                 'M20': (30.0, 11.0)},
    'hex': {'M3': (6.01, 2.0), 'M4': (7.66, 2.8), 'M5': (8.79, 3.5), 'M6': (11.05, 4.0), 'M8': (14.38, 5.3), 'M10': (17.77, 6.4), 'M12': (20.03, 7.5), 'M16': (26.75, 10.0),
            'M20': (33.53, 12.5)},
}
HEAD_KINDS = ('socket', *HEADS)


def counter_sizes(raw, size, kind, row):
    """(counterbore [diameter, depth] or None, countersink diameter or None, countersink angle in degrees) in metres: from the tables for the head
    (socket, button, low head, hex), plus headGap on the counterbore depth, or the hole's own cboreDiameter / cboreDepth / csinkDiameter /
    csinkAngle when they are not 0."""
    from mtstudio.kernel.geometry_kernel import _num
    head = str(raw.get('head') or 'socket').strip().lower()
    if head not in HEAD_KINDS:
        raise ValueError(f"head must be one of: {', '.join(HEAD_KINDS)}")
    gap = _num(raw.get('headGap', 0.0) or 0.0, 'headGap', nonnegative=True)
    own = {key: _num(raw.get(key, 0.0) or 0.0, key, nonnegative=True) for key in ('cboreDiameter', 'cboreDepth', 'csinkDiameter')}
    angle = _num(raw.get('csinkAngle', 0.0) or 0.0, 'csinkAngle', nonnegative=True)
    cbore = csink = None
    if kind in ('counterbore', 'counterdrill'):   # a counterdrill takes the counterbore's sizes, for the same screw head
        if head == 'socket':
            cb, cd = row[5] / 1000, row[6] / 1000
        else:
            if size not in HEADS[head]:
                raise ValueError(f"No {head} head counterbore for {size}: sizes {', '.join(HEADS[head])}")
            dk, k = HEADS[head][size]
            cb, cd = (dk + 1.0) / 1000, (k + 0.4) / 1000
        cbore = [own['cboreDiameter'] or cb, (own['cboreDepth'] or cd) + gap]
    elif kind == 'countersink':
        csink = own['csinkDiameter'] or row[7] / 1000
    return cbore, csink, math.degrees(angle) if angle else 90.0

SCREWS = {'M3': (5.5, 3.0, 2.5), 'M4': (7.0, 4.0, 3.0), 'M5': (8.5, 5.0, 4.0), 'M6': (10.0, 6.0, 5.0), 'M8': (13.0, 8.0, 6.0), 'M10': (16.0, 10.0, 8.0),
          'M12': (18.0, 12.0, 10.0), 'M16': (24.0, 16.0, 14.0), 'M20': (30.0, 20.0, 17.0)}
# size: (across flats s, head height k)  ISO 4017
BOLTS = {'M3': (5.5, 2.0), 'M4': (7.0, 2.8), 'M5': (8.0, 3.5), 'M6': (10.0, 4.0), 'M8': (13.0, 5.3), 'M10': (16.0, 6.4), 'M12': (18.0, 7.5), 'M16': (24.0, 10.0), 'M20': (30.0, 12.5)}
# size: (across flats s, height m)  ISO 4032
NUTS = {'M3': (5.5, 2.4), 'M4': (7.0, 3.2), 'M5': (8.0, 4.7), 'M6': (10.0, 5.2), 'M8': (13.0, 6.8), 'M10': (16.0, 8.4), 'M12': (18.0, 10.8), 'M16': (24.0, 14.8), 'M20': (30.0, 18.0)}
# size: (bore d1, outside d2, thickness h)  ISO 7089
WASHERS = {'M3': (3.2, 7.0, 0.5), 'M4': (4.3, 9.0, 0.8), 'M5': (5.3, 10.0, 1.0), 'M6': (6.4, 12.0, 1.6), 'M8': (8.4, 16.0, 1.6), 'M10': (10.5, 20.0, 2.0),
           'M12': (13.0, 24.0, 2.5), 'M16': (17.0, 30.0, 3.0), 'M20': (21.0, 37.0, 3.0)}
NAMES = {'screw': ('ISO 4762', 'Socket head cap screw'), 'bolt': ('ISO 4017', 'Hex head bolt'), 'nut': ('ISO 4032', 'Hex nut'), 'washer': ('ISO 7089', 'Plain washer')}
INCH_NAMES = {'screw': ('ASME B18.3', 'Socket head cap screw'), 'bolt': ('ASME B18.2.1', 'Hex head bolt'), 'nut': ('ASME B18.2.2', 'Hex nut'), 'washer': ('ASME B18.21.1', 'Plain washer, narrow series')}

# Inch (Unified coarse, UNC) sizes, in inches, copied from the published tables and not rounded further. size: (threads per inch,
#   screw head diameter A max, head height H max, hex socket J        ASME B18.3-2003 (socket head cap screws, standard head; aftfasteners.com and torqbolt.com agree on these),
#   bolt width across flats F basic, head height H basic              ASME B18.2.1-2010 (hex bolts; torqbolt.com "ASME B18.2.1 Hex Bolts Dimensions (Inch)"),
#   nut width across flats F max, thickness H max                     ASME B18.2.2-2010 (regular hex nuts; amesweb.info Hex Nut Sizes Dimensions Table),
#   washer inside diameter A, outside diameter B, thickness C basic)  ASME B18.21.1-2009 (plain washers, Type A narrow series; amesweb.info Type A Plain Washers chart).
# The thread is ASME B1.1 UNC (geometry_thread). The hole wizard's numbers are derived, not tabulated: tap drill = major diameter - pitch (about 75 % thread), normal clearance = the
# narrow washer's inside diameter, close clearance = the size + 1/64 in, counterbore = head diameter + 1 mm by head height + 0.5 mm (the metric M6 rule), countersink = 2.25 x the size.
INCH = {
    '1/4': (20, 0.375, 0.250, 3 / 16, 7 / 16, 11 / 64, 0.438, 0.226, 0.281, 0.625, 0.065), '5/16': (18, 0.469, 0.312, 1 / 4, 1 / 2, 7 / 32, 0.500, 0.273, 0.344, 0.688, 0.065),
    '3/8': (16, 0.562, 0.375, 5 / 16, 9 / 16, 1 / 4, 0.563, 0.337, 0.406, 0.812, 0.065), '7/16': (14, 0.656, 0.438, 3 / 8, 5 / 8, 19 / 64, 0.688, 0.385, 0.469, 0.922, 0.065),
    '1/2': (13, 0.750, 0.500, 3 / 8, 3 / 4, 11 / 32, 0.750, 0.448, 0.531, 1.062, 0.095), '5/8': (11, 0.938, 0.625, 1 / 2, 15 / 16, 27 / 64, 0.938, 0.559, 0.656, 1.312, 0.095),
    '3/4': (10, 1.125, 0.750, 5 / 8, 9 / 8, 1 / 2, 1.125, 0.665, 0.812, 1.469, 0.134),
}
INCH_LENGTHS = tuple(round(v * 25.4, 3) for v in (0.5, 0.625, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3, 3.5, 4, 4.5, 5, 6))
for _size_name, (_tpi, _a, _h, _j, _f, _bh, _nf, _nh, _wi, _wo, _wt) in INCH.items():
    _d = float(eval(_size_name)) * 25.4
    HOLES[_size_name] = (_d, 25.4 / _tpi, _d - 25.4 / _tpi, _d + 25.4 / 64, _wi * 25.4, _a * 25.4 + 1.0, _h * 25.4 + 0.5, 2.25 * _d)
    SCREWS[_size_name] = (_a * 25.4, _h * 25.4, _j * 25.4)
    BOLTS[_size_name] = (_f * 25.4, _bh * 25.4)
    NUTS[_size_name] = (_nf * 25.4, _nh * 25.4)
    WASHERS[_size_name] = (_wi * 25.4, _wo * 25.4, _wt * 25.4)
SIZES = (*SIZES, *INCH)


def names_of(kind, size):
    """(standard, description) of a part: ISO for a metric size, ASME for an inch one."""
    return (INCH_NAMES if size in INCH else NAMES)[kind]


def thread_label(size, pitch):
    """M6x1 for a metric thread (pitch in mm), 1/4-20 for an inch one."""
    return f'{size}-{25.4 / pitch:g}' if size in INCH else f'{size}x{pitch:g}'


def _add(*vectors):
    return [sum(c) for c in zip(*vectors)]


def _mul(k, v):
    return [k * c for c in v]


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _unit(v):
    length = math.sqrt(_dot(v, v))
    if length <= TOLERANCE:
        raise ValueError('The axis needs two different points')
    return [c / length for c in v]


def _drill_point(value):
    """The drill point angle in degrees for a blind hole (118 or 135), or None for a flat bottom."""
    text = str(value or 'flat').strip().lower()
    if text in ('', 'flat', 'none'):
        return None
    try:
        angle = float(text)
    except ValueError:
        raise ValueError("point must be flat, 118 or 135 (the drill point angle in degrees)")
    if not 60 <= angle <= 180:
        raise ValueError('point must be flat, 118 or 135 (the drill point angle in degrees)')
    return angle


def _spot_angle(value):
    """The spot drill's point angle in degrees (90 or 120), or None for no spot drilling."""
    text = str(value or 'none').strip().lower()
    if text in ('', 'none', 'no'):
        return None
    try:
        angle = float(text)
    except ValueError:
        raise ValueError('spot must be none, 90 or 120 (the spot drill point angle in degrees)')
    if not 60 <= angle <= 150:
        raise ValueError('spot must be none, 90 or 120 (the spot drill point angle in degrees)')
    return angle


def _size(name):
    """A hole size: any size of the hole tables (M1.6 to M64 and the inch ones)."""
    key = str(name).strip().upper()
    if key not in HOLES:
        reload_packs()   # a size just added to User Library/Specs/hole_sizes.json (the drop-down reads the pack afresh): read the tables again
    if key not in HOLES:
        raise ValueError(f"size must be one of: {', '.join(HOLES)}")
    return key


def _fastener_size(name):
    """A fastener size: the hole tables reach further (M1.6 to M64) than the screw, nut and washer tables (SIZES)."""
    key = str(name).strip().upper()
    if key not in WASHERS:
        raise ValueError(f"size must be one of: {', '.join(SIZES)}")
    return key


# ---------------------------------------------------------------- the hole wizard
def _hole_plan(raw, solid_spec):
    """Everything about one hole that does not need the solid built: its build spec, the note for the part's Holes property, and the record the hole leaves."""
    from mtstudio.kernel.geometry_kernel import _num, facing_key, picked_point
    size = _size(raw['size'])
    kind = str(raw.get('kind') or 'simple').strip().lower()
    if kind not in HOLE_KINDS:
        raise ValueError(f"kind must be one of: {', '.join(HOLE_KINDS)}")
    from mtstudio.kernel.geometry_holes import build_operations, fit_info
    row = HOLES[size]
    pipe = raw.get('pipe')      # a pipe thread (Audit PF-006, round 3), set from pipeThread by geometry_round3_features.pipe_thread_wrap
    if pipe:
        row = (pipe['major'], 25.4 / pipe['tpi'], pipe['drill'], pipe['drill'], pipe['drill'], 0.0, 0.0, 0.0)
    fit = str(raw.get('fit') or 'normal').strip()
    depth = _num(raw.get('depth', 0.0), 'depth', nonnegative=True)
    diameter = _num(raw.get('diameter', 0.0), 'diameter', nonnegative=True)
    point = _drill_point(raw.get('point'))
    spot = _spot_angle(raw.get('spot'))
    plated = str(raw.get('plated') or 'no').strip().lower()
    if plated not in ('no', 'yes'):
        raise ValueError('plated must be no or yes')
    if plated == 'yes' and kind == 'tapped':
        raise ValueError('A tapped hole is not plated: choose kind simple for a plated hole')
    slot_length = _num(raw.get('slotLength', 0.0), 'slotLength', nonnegative=True)
    slot_angle = _num(raw.get('slotAngle', 0.0), 'slotAngle')
    if slot_length and kind != 'simple':
        raise ValueError('A slot is a plain cut: choose kind simple for a slot')
    nominal = diameter or row[0] / 1000
    info = fit_info(fit, nominal * 1000)
    if info['kind'] == 'reamed' and kind == 'tapped':
        raise ValueError('A tapped hole is not reamed: choose a clearance fit, or kind simple for a reamed hole')
    # a clearance hole takes the table's diameter; a reamed one the nominal size plus half the tolerance band (its middle)
    bore = (nominal + (info['lower'] + info['upper']) * 1e-6 / 2) if info['kind'] == 'reamed' else diameter or (row[2] if kind == 'tapped' else row[3] if fit == 'close' else row[4]) / 1000
    at = picked_point(raw['at'])
    spec = {'op': 'hole_wizard', 'solid': solid_spec, 'at': list(at), **facing_key(at), 'size': size, 'kind': kind, 'fit': fit, 'depth': depth, 'diameter': diameter, 'bore': bore, 'point': point, 'slotLength': slot_length, 'slotAngle': slot_angle}
    if slot_length and slot_length <= bore + 1e-9:
        raise ValueError(f'The slot is {slot_length * 1000:g} mm long end to end but the hole is {bore * 1000:g} mm wide: make the slot longer than that')
    note = {'simple': (f'{nominal * 1000:g} {fit} reamed' if info['kind'] == 'reamed' else f'{size} clearance {bore * 1000:g}'), 'tapped': f'{thread_label(size, row[1])} tapped (drill {bore * 1000:g})',
            'counterbore': f'{size} counterbore {row[5]:g} x {row[6]:g} on {bore * 1000:g}', 'counterdrill': f'{size} counterdrill {row[5]:g} x {row[6]:g} on {bore * 1000:g}', 'countersink': f'{size} countersink {row[7]:g} on {bore * 1000:g}'}[kind]
    if slot_length:
        note += f' slot {slot_length * 1000:g} long'
    note += ' through' if not depth else f', {depth * 1000:g} deep'
    thread = thread_label(size, row[1]) if kind == 'tapped' else ''
    if pipe:     # the pipe thread's own name, and its taper (1:16 on the diameter) over the thread length, wider at the face
        note, thread = note.replace(f'{thread_label(size, row[1])} tapped', f"{pipe['thread']} tapped"), pipe['thread']
        if pipe.get('taper'):
            spec['taper'] = min(pipe['length'] / 1000, depth or pipe['length'] / 1000)
    cbore, csink, sink_angle = counter_sizes(raw, size, kind, row)
    if cbore and (abs(cbore[0] - row[5] / 1000) > 1e-12 or abs(cbore[1] - row[6] / 1000) > 1e-12):   # P11: own sizes or another head (the spec says so only then)
        spec['cbore'] = cbore
        note = note.replace(f'{kind} {row[5]:g} x {row[6]:g}', f'{kind} {cbore[0] * 1000:g} x {cbore[1] * 1000:g}')
    if csink and (abs(csink - row[7] / 1000) > 1e-12 or abs(sink_angle - 90.0) > 1e-9):
        spec['csink'], spec['csinkAngle'] = csink, sink_angle
        note = note.replace(f'countersink {row[7]:g}', f'countersink {csink * 1000:g}' + (f' x {sink_angle:g} deg' if abs(sink_angle - 90.0) > 1e-9 else ''))
    reamed = info['kind'] == 'reamed'
    record = dict(kind=kind, size=size, fit=fit, diameter=bore, depth=depth, nominal=nominal if reamed else row[0] / 1000, thread=thread, cbore=cbore, csink=csink, point=point,
                  tolerance={'class': fit, 'um': info['upper'], **({'lower_um': info['lower']} if info['lower'] else {})} if reamed else None, plated=plated == 'yes', slot={'length': slot_length, 'angle': slot_angle} if slot_length else None,
                  operations=build_operations(kind, bore, nominal if reamed else row[0] / 1000, fit if reamed else '', depth, thread, cbore, csink, point, row[1] / 1000, spot))
    note = _side_sinks(raw, spec, record, note, kind, bore, cbore, depth, slot_length)
    return {'spec': spec, 'note': note, 'record': record}


def _side_sinks(raw, spec, record, note, kind, bore, cbore, depth, slot_length):
    """Near-side and far-side countersinks (Audit PF-006, 2026-12-08): nearSink, when not 0, is the width of a 90 degree countersink at the top of the
    hole (a chamfered tapped or counterbored hole); farSink the width of one where a through hole comes out. Left at 0 the hole is as before: the spec,
    note and record gain nothing."""
    from mtstudio.kernel.geometry_kernel import _num
    near, far = (_num(raw.get(key, 0.0) or 0.0, key, nonnegative=True) for key in ('nearSink', 'farSink'))
    if not near and not far:
        return note
    if slot_length:
        raise ValueError('A slot takes no countersink: leave nearSink and farSink at 0')
    if near:
        opening = cbore[0] if cbore else bore
        if kind == 'countersink':
            raise ValueError('This hole is a countersink already: set its width with csinkDiameter and leave nearSink at 0')
        if near <= opening + 1e-9:
            raise ValueError(f'The near-side countersink is {near * 1000:g} mm wide but the hole is {opening * 1000:g} mm: make it wider than the hole')
        spec['nearSink'], record['nearSink'] = near, near
        record['operations'].append({'op': 'countersink', 'diameter': near, 'depth': 0.0, 'angle': 90.0})
        note += f', near countersink {near * 1000:g}'
    if far:
        if depth:
            raise ValueError('A far-side countersink is where a through hole comes out: set depth 0 (through)')
        if far <= bore + 1e-9:
            raise ValueError(f'The far-side countersink is {far * 1000:g} mm wide but the hole is {bore * 1000:g} mm: make it wider than the hole')
        spec['farSink'], record['farSink'] = far, far   # cut from the back: no operation from the top, the record and note say it
        note += f', far countersink {far * 1000:g}'
    return note


def _hole_finish(result, plan):
    """Put one planned hole on a result solid: the note in its Holes property, the hole record, and (a through hole in a sheet) the cut carried through the bends in the flat pattern."""
    from mtstudio.kernel.geometry_holes import add_record
    spec = plan['spec']
    properties = dict(result.get('properties') or {})
    properties['Holes'] = '; '.join(filter(None, [properties.get('Holes'), plan['note']]))
    result['properties'] = properties
    add_record(result, spec['solid'], spec['at'], facing=spec.get('facing'), **plan['record'])
    sheet = result.get('sheet')
    if isinstance(sheet, dict) and not spec['depth']:
        tool = _hole_axis(spec, result)
        if tool:
            result['sheet'] = {**sheet, 'cuts': [*(sheet.get('cuts') or []), {**tool, 'after': len(sheet['bends'])}]}
    return result


def hole_wizard(raw):
    """A hole in the face nearest `at`, along that face's normal into the material: kind simple (clearance for the size, fit normal or close), counterbore,
    countersink (90 degrees) or tapped (the tap drill; the thread is noted). depth 0 goes through. diameter, when given, replaces the table's."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    solid = raw['solid']
    plan = _hole_plan(raw, spec_of(solid))
    return _hole_finish(_carry(native_solid(plan['spec']), solid), plan)


def _hole_axis(spec, result):
    """The main bore of a hole as a cylinder (start, end, radius) for the sheet record, found again from the same face."""
    from mtstudio.kernel.geometry_frame import _end_face
    from mtstudio.kernel.geometry_kernel import build_shape
    base = build_shape(spec['solid'])
    face, normal = _end_face(base, spec['at'], spec.get('facing'))
    start, depth = _hole_start(face, normal, spec['at']), _reach(base)
    row = HOLES[spec['size']]
    bore = (spec.get('bore') or spec['diameter'] or (row[2] if spec['kind'] == 'tapped' else row[3] if spec['fit'] == 'close' else row[4]) / 1000) / 2
    return {'start': _add(start, _mul(0.001, normal)), 'end': _add(start, _mul(-depth, normal)), 'radius': bore}


def _hole_start(face, normal, point):
    """The picked point carried onto the face's plane."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    location = BRepAdaptor_Surface(face).Plane().Location()
    plane_point = [location.X(), location.Y(), location.Z()]
    return _sub(list(point), _mul(_dot(_sub(list(point), plane_point), normal), normal))


def _reach(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    limits = bbox_limits(box)
    return math.dist(limits[:3], limits[3:]) + 0.01


def _hole_tool_specs(base, s):
    """The cylinders and cones that cut one hole (build specs), found from the face of `base` nearest the hole's point."""
    from mtstudio.kernel.geometry_frame import _end_face
    face, normal = _end_face(base, s['at'], s.get('facing'))
    start = _hole_start(face, normal, s['at'])
    row = HOLES[s['size']]
    bore = (s.get('bore') or s['diameter'] or (row[2] if s['kind'] == 'tapped' else row[3] if s['fit'] == 'close' else row[4]) / 1000)
    through = _reach(base)
    depth = s['depth'] or through
    margin = max(0.0005, 0.02 * min(depth, 0.05))
    top = _add(start, _mul(margin, normal))
    tools = [{'op': 'cylinder', 'start': top, 'end': _add(start, _mul(-depth, normal)), 'radius': bore / 2}]
    if s.get('slotLength'):   # a slot: a stadium prism, the cylinder swept between two end centres along the slot direction
        from mtstudio.kernel.geometry_holes import slot_axis
        u = slot_axis(normal, s.get('slotAngle', 0.0))
        tools = [{'op': 'slot_prism', 'start': top, 'end': _add(start, _mul(-depth, normal)), 'u': u, 'half': (s['slotLength'] - bore) / 2, 'radius': bore / 2}]
    if s.get('taper'):   # a tapered pipe thread's hole (Audit PF-006, round 3): reamed 1:16 on the diameter over the thread length, the drill at its foot
        tools.append({'op': 'cone', 'start': _add(start, _mul(-s['taper'], normal)), 'end': top, 'r1': bore / 2, 'r2': (bore + (s['taper'] + margin) / 16) / 2})
    if s.get('point') and s['depth']:   # a blind hole ends in the drill's point, not flat
        tip = bore / 2 / math.tan(math.radians(s['point']) / 2)
        tools.append({'op': 'cone', 'start': _add(start, _mul(-depth, normal)), 'end': _add(start, _mul(-depth - tip, normal)), 'r1': bore / 2, 'r2': 1e-7})
    cb = None
    if s['kind'] in ('counterbore', 'counterdrill'):
        cb, cd = (s['cbore'][0], min(s['cbore'][1], depth * 0.9)) if s.get('cbore') else (row[5] / 1000, min(row[6] / 1000, depth * 0.9))
        tools.append({'op': 'cylinder', 'start': top, 'end': _add(start, _mul(-cd, normal)), 'radius': cb / 2})
        if s['kind'] == 'counterdrill' and cb > bore:   # the bigger drill leaves its 118 degree point as the step down to the bore
            tip = (cb - bore) / 2 / math.tan(math.radians(118.0) / 2)
            tools.append({'op': 'cone', 'start': _add(start, _mul(-cd, normal)), 'end': _add(start, _mul(-cd - tip, normal)), 'r1': cb / 2, 'r2': bore / 2})
    elif s['kind'] == 'countersink':
        csk = s.get('csink') or row[7] / 1000
        if csk <= bore:
            raise ValueError('The countersink must be wider than the hole it opens')
        slope = math.tan(math.radians(s['csinkAngle']) / 2) if s.get('csinkAngle') else 1.0      # radius gained per depth (90 degrees: 1)
        drop = (csk - bore) / 2 / slope
        tools.append({'op': 'cone', 'start': _add(start, _mul(-drop, normal)), 'end': top, 'r1': bore / 2, 'r2': csk / 2 + margin * slope})
    if s.get('nearSink'):   # a 90 degree countersink opening the top of the hole (or of its counterbore)
        opening = cb or bore
        tools.append({'op': 'cone', 'start': _add(start, _mul(-(s['nearSink'] - opening) / 2, normal)), 'end': top, 'r1': opening / 2, 'r2': s['nearSink'] / 2 + margin})
    if s.get('farSink'):    # and one where the through hole comes out of the part
        from mtstudio.kernel.geometry_holes import _thickness
        reach = _thickness(base, start, _mul(-1, normal))
        if not reach:
            raise ValueError('The far-side countersink found no face where the hole comes out')
        exit_ = _add(start, _mul(-reach, normal))
        tools.append({'op': 'cone', 'start': _add(exit_, _mul((s['farSink'] - bore) / 2, normal)), 'end': _add(exit_, _mul(-margin, normal)), 'r1': bore / 2, 'r2': s['farSink'] / 2 + margin})
    return tools


def _make_slot_prism(s):
    """A stadium prism for a slot: two cylinders at the end centres joined by a box, from `start` (the top) to `end`, the slot running along the unit vector u."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    start, end, u, half, r = s['start'], s['end'], s['u'], s['half'], s['radius']
    up = _sub(list(start), list(end))
    height = math.sqrt(sum(c * c for c in up))
    n = _mul(1 / height, up)
    v = [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]]
    centre_a, centre_b = _add(end, _mul(-half, u)), _add(end, _mul(half, u))
    shape = BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*_add(centre_a, _mul(-r, v))), gp_Dir(*n), gp_Dir(*u)), 2 * half, 2 * r, height).Shape()
    for centre in (centre_a, centre_b):
        round_end = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*centre), gp_Dir(*n)), r, height).Shape()
        shape = tuned_boolean(BRepAlgoAPI_Fuse, shape, round_end).Shape()
    return shape


def _make_hole(s):
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    base = build_shape(s['solid'])
    shape = base
    for tool in _hole_tool_specs(base, s):
        shape = _boolean_shape('difference', shape, build_shape(tool))
    return _single_solid(shape, 'Hole')


def _make_hole_series(s):
    """Every hole of a series cut in one boolean: the tools of all the holes are found against the original solid and cut together, so the work grows with the number of holes, not with their square."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from mtstudio.kernel.kernel_options import tuned_boolean
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.occ_compat import list_of_shape
    base = build_shape(s['solid'])
    tools = list_of_shape()
    for sub in s['holes']:
        for tool in _hole_tool_specs(base, {**sub, 'solid': s['solid']}):
            tools.Append(build_shape(tool))
    arguments = list_of_shape()
    arguments.Append(base)
    cut = BRepAlgoAPI_Cut()
    cut.SetArguments(arguments)
    cut.SetTools(tools)
    cut.Build()
    if not cut.IsDone():
        raise ValueError('The holes could not be cut: they may overlap the edge of the part')
    return _single_solid(cut.Shape(), 'Hole series')


# ---------------------------------------------------------------- fasteners
def standard_length(minimum, size='M6'):
    """The shortest standard bolt length (mm) that is at least `minimum` (mm): from the metric list, or from the inch one (1/2 in to 6 in) for an inch size."""
    lengths = INCH_LENGTHS if size in INCH else LENGTHS
    for length in lengths:
        if length >= minimum - 1e-9:
            return length
    raise ValueError(f'No standard length of {minimum:g} mm: the longest is {lengths[-1]:g} mm')


def is_standard_length(length, size='M6'):
    """Whether screws and bolts of this length (mm) are made as standard: the ISO 888 nominal lengths, or whole eighths of an inch for an inch size."""
    if size in INCH:
        return abs(length / 3.175 - round(length / 3.175)) < 1e-3 and length > 3
    return any(abs(length - item) < 1e-6 for item in (2, 3, 4, 5, *LENGTHS, *range(220, 501, 20)))


def nearest_lengths(length, size='M6'):
    """The standard lengths (mm) next to one that is not made, in words: '16 or 20 mm'."""
    lengths = INCH_LENGTHS if size in INCH else (5, *LENGTHS)
    near = [item for item in (max((v for v in lengths if v < length), default=None), min((v for v in lengths if v > length), default=None)) if item]
    return ' or '.join(f'{item:g}' for item in near) + ' mm'


def thread_length(kind, size, length):
    """How much of a screw's or bolt's shank is threaded, from the tip, in metres (length in metres). ISO 4017 hex bolts are threaded up to the head; an
    ISO 4762 screw has 2 d + 12 mm of thread, the inch screw 2 d + 1/2 in and the inch hex bolt 2 d + 1/4 in; a shorter one is threaded all the way."""
    d = HOLES[size][0] / 1000
    if kind == 'bolt' and size not in INCH:
        return length
    return min(length, 2 * d + (0.00635 if kind == 'bolt' else 0.0127 if size in INCH else 0.012))


def clamped_stack(solids, start, axis, size):
    """Where the parts a bolted joint clamps begin and end along its axis: (from, to) in metres from `start`. The parts are measured on rings round the hole,
    under the washers, so a counterbore's floor counts as the face. A space between two parts that is too small for a washer and nut is part of the
    stack; a part beyond a bigger space is not."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.sketch import plane_basis
    u, v, _ = plane_basis(list(axis))
    hole, seat = HOLES[size][4] / 2000, WASHERS[size][1] / 2000
    pieces = []
    for solid in solids:
        shape = shape_of(solid)
        finder = IntCurvesFace_ShapeIntersector()
        finder.Load(shape, 1e-7)
        for share in (0.25, 0.75):
            radius = hole + share * (seat - hole)
            for k in range(12):
                turn = math.pi / 6 * k + 0.01
                foot = _add(start, _mul(radius * math.cos(turn), u), _mul(radius * math.sin(turn), v))
                finder.Perform(gp_Lin(gp_Pnt(*foot), gp_Dir(*axis)), -10.0, 10.0)
                stops = sorted(finder.WParameter(i) for i in range(1, finder.NbPnt() + 1))
                for low, high in zip(stops, stops[1:]):
                    if high - low > 1e-7 and BRepClass3d_SolidClassifier(shape, gp_Pnt(*_add(foot, _mul((low + high) / 2, axis))), 1e-7).State() == TopAbs_IN:
                        pieces.append((low, high))
    if not pieces:
        raise ValueError('None of the parts in clamped has material round this axis: choose the parts the bolt goes through, or leave clamped empty and type the grip')
    room = (WASHERS[size][2] + NUTS[size][1]) / 1000      # what a washer and nut need between two parts
    runs = []
    for low, high in sorted(pieces):
        if runs and low - runs[-1][1] < room:
            runs[-1][1] = max(runs[-1][1], high)
        else:
            runs.append([low, high])
    # the stack the axis starts on: the one its start lies in or on, else the first one it comes to
    chosen = next((run for run in runs if run[1] > 1e-6), None)
    if chosen is None:
        raise ValueError('The parts in clamped lie behind the start of the axis: turn the axis round, so it goes into them')
    return chosen[0], chosen[1]


def fastener_part(raw):
    """One fastener built along `axis` (its start is the origin, its direction the way the shank points). screw and bolt: the head bears on the origin and the
    shank runs `length` along the axis; nut and washer: sit on the origin, extending along it. The stack-* parts position the four parts of a bolted joint for a
    clamped stack of `grip` that starts at the origin: washers on both faces, the bolt long enough, the nut behind its washer."""
    from mtstudio.kernel.geometry_kernel import _line, _num, native_solid, op_assign_material
    part = str(raw['part']).strip().lower()
    if part not in PARTS:
        raise ValueError(f"part must be one of: {', '.join(PARTS)}")
    size = _fastener_size(raw['size'])
    start, end = _line(raw['axis'], 'axis')
    axis = _unit(_sub(list(end), list(start)))
    length = _num(raw.get('length', 0.0), 'length', nonnegative=True) * 1000
    grip = _num(raw.get('grip', 0.0), 'grip', nonnegative=True) * 1000
    kind = part.replace('stack-', '').replace('-top', '').replace('-bottom', '')
    d, pitch = HOLES[size][0], HOLES[size][1]
    washer_h, nut_m = WASHERS[size][2], NUTS[size][1]
    seat = 0.0      # where the stack begins, along the axis from its start
    if part.startswith('stack-') and raw.get('clamped'):
        seat, far = (value * 1000 for value in clamped_stack(raw['clamped'], list(start), axis, size))
        grip = far - seat
    if part.startswith('stack-') and not grip:
        raise ValueError('A fastener stack needs the grip: the thickness of what it clamps')
    if part in ('stack-screw', 'stack-bolt'):
        past = float(raw['pastNut']) if raw.get('pastNut') is not None else 2.0      # turns of thread that stand out of the nut, at least (TR-066)
        length = standard_length(2 * washer_h + grip + nut_m + past * pitch, size)
        origin_shift = -washer_h
    elif part == 'stack-washer-top':
        origin_shift = -washer_h
    elif part == 'stack-washer-bottom':
        origin_shift = grip
    elif part == 'stack-nut':
        origin_shift = grip + washer_h
    else:
        origin_shift = 0.0
    origin_shift += seat
    if part in ('screw', 'bolt') and length <= 0:
        raise ValueError('A screw or bolt needs a length: use one of the standard lengths, for example 20 mm')
    from mtstudio.kernel.geometry_thread import DETAILS, thread_spec
    detail = str(raw.get('detail') or 'cosmetic').strip().lower()
    if detail not in DETAILS:
        raise ValueError(f"detail must be one of: {', '.join(DETAILS)}")
    pitch = str(raw.get('pitch') or 'coarse')
    thread = thread_spec(size, pitch, internal=(kind == 'nut'))
    spec = {'op': 'fastener', 'kind': kind, 'size': size, 'length': length / 1000, 'origin': _add(list(start), _mul(origin_shift / 1000, axis)), 'axis': axis,
            'detail': detail, 'pitch': thread['pitch']}
    solid = native_solid(spec)
    number, description = names_of(kind, size)
    named = f'{number} {size}' + (f'x{length:g}' if kind in ('screw', 'bolt') and size not in INCH else f'-{25.4 / thread["pitch"]:g} x {length / 25.4:g}' if kind in ('screw', 'bolt') else f'-{25.4 / thread["pitch"]:g}' if size in INCH and kind == 'nut' else '')
    solid['properties'] = {'Part number': named, 'Description': description, 'Standard': number}
    if kind in ('screw', 'bolt') and not is_standard_length(length, size):      # the parts list must not order a screw that is not made (audit TR-067)
        shown = f'{length:g} mm'
        named = f'{size}x{length:g} special length' if size not in INCH else f'{size}-{25.4 / thread["pitch"]:g} x {length / 25.4:g} special length'
        solid['properties'].update({'Part number': named, 'Description': f'{description}, {shown} long: not a standard length ({nearest_lengths(length, size)} is)'})
    if kind != 'washer':
        solid['properties']['Thread'] = thread['designation']
        solid['properties']['Thread detail'] = detail
        if size not in INCH and abs(thread['pitch'] - HOLES[size][1]) > 1e-9:
            solid['properties']['Part number'] = named.replace(size, f"{size}x{thread['pitch']:g}", 1)
    material = str(raw.get('material') or 'Steel').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def _cylinder(origin, axis, z0, z1, radius):
    from mtstudio.kernel.geometry_kernel import build_shape
    return build_shape({'op': 'cylinder', 'start': _add(origin, _mul(z0, axis)), 'end': _add(origin, _mul(z1, axis)), 'radius': radius})


def _hex_prism(origin, axis, z0, z1, across_flats):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.sketch import plane_basis
    u, v, n = plane_basis(list(axis))
    radius = across_flats / math.sqrt(3)
    polygon = BRepBuilderAPI_MakePolygon()
    for k in range(6):
        angle = math.pi / 3 * k
        polygon.Add(gp_Pnt(*_add(origin, _mul(z0, axis), _mul(radius * math.cos(angle), u), _mul(radius * math.sin(angle), v))))
    polygon.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face(), gp_Vec(*_mul(z1 - z0, axis))).Shape()


def _shank(s, origin, axis, d, length):
    """A screw or bolt shank: a plain cylinder; when the detail is modeled, plain above the thread and a real helical thread as long as its standard
    makes it (thread_length)."""
    if s.get('detail') != 'modeled':
        return _cylinder(origin, axis, 0.0, length, d / 2)
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    from mtstudio.kernel.geometry_thread import _make_threaded_rod
    threaded = thread_length(s['kind'], s['size'], length)
    rod = _make_threaded_rod({'origin': _add(origin, _mul(length - threaded, axis)), 'axis': axis, 'length': threaded, 'size': s['size'], 'pitch': s['pitch'],
                              'class': '6g', 'detail': 'modeled', 'hand': 'right', 'chamfer': 'end'})
    if length - threaded <= 1e-9:
        return rod
    return _boolean_shape('union', _cylinder(origin, axis, 0.0, length - threaded + 0.5 * s['pitch'] / 1000, d / 2), rod)


def _nut_bore(s, origin, axis, d, m):
    """The hole through a nut: a plain bore at the nominal diameter, or (modeled) the internal thread: bore at the minor diameter plus the helical groove."""
    if s.get('detail') != 'modeled':
        return _cylinder(origin, axis, -0.0005, m + 0.0005, d / 2)
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    from mtstudio.kernel.geometry_thread import _place, helical_ridge, thread_spec
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    spec = thread_spec(s['size'], s['pitch'], internal=True)
    r_minor, r_major, pitch = spec['minorInternal'] / 2000, spec['major'] / 2000, spec['pitch'] / 1000
    from mtstudio.kernel.geometry_thread import with_ridge
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    tool = with_ridge(BRepPrimAPI_MakeCylinder(r_minor, m + 0.001).Shape(), r_minor - 0.05 * pitch, r_major, pitch, m + 0.001, 'right', 'union')
    reach = (r_major * 1.05 - r_minor) / math.tan(math.radians(60))   # a 120 degree countersink at each face, out to just past the major diameter
    for z, direction in ((0.0005, 1), (m + 0.0005, -1)):
        cone = BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, direction)), r_major * 1.05, r_minor, reach).Shape()
        tool = _boolean_shape('union', tool, cone)
    return _place(_single_solid(tool, 'nut thread'), _add(origin, _mul(-0.0005, axis)), axis)


def _make_fastener(s):
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    origin, axis, size, kind = s['origin'], s['axis'], s['size'], s['kind']
    d = HOLES[size][0] / 1000
    length = s['length']
    if kind == 'screw':
        dk, k, socket = (value / 1000 for value in SCREWS[size])
        shape = _boolean_shape('union', _cylinder(origin, axis, -k, 0.0, dk / 2), _shank(s, origin, axis, d, length))
        shape = _boolean_shape('difference', shape, _hex_prism(origin, axis, -k - 0.0005, -k * 0.4, socket))   # the hex socket, cut down from the top of the head
    elif kind == 'bolt':
        across, k = (value / 1000 for value in BOLTS[size])
        shape = _boolean_shape('union', _hex_prism(origin, axis, -k, 0.0, across), _shank(s, origin, axis, d, length))
    elif kind == 'nut':
        across, m = (value / 1000 for value in NUTS[size])
        shape = _boolean_shape('difference', _hex_prism(origin, axis, 0.0, m, across), _nut_bore(s, origin, axis, d, m))
    else:
        bore, outside, h = (value / 1000 for value in WASHERS[size])
        shape = _boolean_shape('difference', _cylinder(origin, axis, 0.0, h, outside / 2), _cylinder(origin, axis, -0.0005, h + 0.0005, bore / 2))
    return _single_solid(shape, 'Fastener')


# ---------------------------------------------------------------- series: many holes or fasteners in one module
def _points(raw, name='at'):
    points = raw.get(name) or []
    if not points:
        raise ValueError('A series needs at least one point (at)')
    return points


def hole_series(raw):
    """The same hole (hole_wizard's inputs) at every point of `at`, one after the other in the solid: a bolt circle, a row of mounting holes, a hole grid in a
    single module, so the model's tree and code show one line instead of one per hole."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    solid, points = raw['solid'], _points(raw)
    if len(points) == 1:
        return hole_wizard({**raw, 'at': points[0]})
    base = spec_of(solid)
    plans = [_hole_plan({**raw, 'at': point}, base) for point in points]
    result = _carry(native_solid({'op': 'hole_series', 'solid': base, 'holes': [{k: v for k, v in plan['spec'].items() if k not in ('op', 'solid')} for plan in plans]}), solid)
    for plan in plans:
        _hole_finish(result, plan)
    return result


# ----- values compiled from reviewed documents -----
# A table of a standard, held as a document and reviewed against the licensed copy, is compiled into a spec pack (documents/packs.py). The pack's numbers
# replace the built-in ones above, row by row and column by column; whatever a pack does not give stays as it is. `reload_packs` applies them again.
PACKS = {   # pack -> (table, {column heading in the document: position in the tuple})
    'hardware_iso273': ('HOLES', {'Fine': 3, 'Medium': 4}),
    'hardware_mtsholes': ('HOLES', {'Nominal diameter': 0, 'Pitch': 1, 'Tap drill': 2, 'Counterbore diameter': 5, 'Counterbore depth': 6, 'Countersink diameter': 7}),
    'hardware_iso4762': ('SCREWS', {'Head diameter dk': 0, 'Head height k': 1, 'Socket width s': 2}),
    'hardware_iso4017': ('BOLTS', {'Width across flats s': 0, 'Head height k': 1}),
    'hardware_iso4032': ('NUTS', {'Width across flats s': 0, 'Nut height m': 1}),
    'hardware_iso7089': ('WASHERS', {'Inside diameter d1': 0, 'Outside diameter d2': 1, 'Thickness h': 2}),
}
_BUILT_IN = {name: dict(globals()[name]) for name in ('HOLES', 'SCREWS', 'BOLTS', 'NUTS', 'WASHERS')}


def reload_packs() -> dict:
    """Reset the tables to the built-in numbers and apply every pack that exists. Returns how many sizes each pack changed (and sizes it names that this module has no table for)."""
    from mtstudio.harness import units
    from mtstudio.kernel.geometry_specs import optional_pack
    _BUILT_IN['HOLES'] = {**_metric_holes(), **{size: row for size, row in _BUILT_IN['HOLES'].items() if size in INCH}}   # the hole_sizes pack as it is now
    for name, original in _BUILT_IN.items():
        globals()[name].clear()
        globals()[name].update(original)
    report = {}
    for pack, (table, columns) in PACKS.items():
        try:
            entries = optional_pack(pack + '.json')
        except (OSError, ValueError):
            continue
        changed, unknown = 0, []
        for size, entry in entries.items():
            if size not in globals()[table]:
                unknown.append(size)
                continue
            row = list(globals()[table][size])
            for column, position in columns.items():
                if isinstance(entry.get(column), (int, float)):
                    unit = (entry.get('units') or {}).get(column) or 'mm'
                    row[position] = float(units.convert(entry[column], unit, 'mm')) if unit != 'mm' else float(entry[column])
            globals()[table][size] = tuple(row)
            changed += 1
        if entries:
            report[pack] = {'sizes': changed, 'unknown': unknown}
    return report


reload_packs()
