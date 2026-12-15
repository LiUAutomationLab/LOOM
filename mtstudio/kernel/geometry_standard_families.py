"""More families of StandardPart (gap audit 2026-12-13): rings, seals, pins, inserts, keys, O-rings, bearings and the screw and nut kinds beside the four
of FastenerPart. One table a family, with the standard it is copied from; millimetres. Shapes are in geometry_family_shapes.

Every part starts on the axis start and runs along the axis. A screw's head lies behind the start, as in FastenerPart, except the countersunk one, whose
flat top is on the start (it sits flush with the face).
"""
from __future__ import annotations

# ISO 261, coarse
PITCH = {'M3': 0.5, 'M4': 0.7, 'M5': 0.8, 'M6': 1.0, 'M8': 1.25, 'M10': 1.5, 'M12': 1.75, 'M16': 2.0, 'M20': 2.5}
# DIN 471 rings for shafts, normal type: shaft d1 -> (thickness s, free inside d3, groove d2, groove width m, lug a, width opposite the gap b)
SHAFT_RINGS = {
    8: (.8, 7.4, 7.6, .9, 3.2, 1.5), 9: (1, 8.4, 8.6, 1.1, 3.3, 1.7), 10: (1, 9.3, 9.6, 1.1, 3.3, 1.8), 12: (1, 11, 11.5, 1.1, 3.3, 1.8), 14: (1, 12.9, 13.4, 1.1, 3.5, 2.1),
    15: (1, 13.8, 14.3, 1.1, 3.6, 2.2), 16: (1, 14.7, 15.2, 1.1, 3.7, 2.2), 17: (1, 15.7, 16.2, 1.1, 3.8, 2.3), 18: (1.2, 16.5, 17, 1.3, 3.9, 2.4), 19: (1.2, 17.5, 18, 1.3, 3.9, 2.5),
    20: (1.2, 18.5, 19, 1.3, 4, 2.6), 22: (1.2, 20.5, 21, 1.3, 4.2, 2.8), 24: (1.2, 22.2, 22.9, 1.3, 4.4, 3), 25: (1.2, 23.2, 23.9, 1.3, 4.4, 3), 26: (1.2, 24.2, 24.9, 1.3, 4.5, 3.1),
    28: (1.5, 25.9, 26.6, 1.6, 4.7, 3.2), 30: (1.5, 27.9, 28.6, 1.6, 5, 3.5), 32: (1.5, 29.6, 30.3, 1.6, 5.2, 3.6), 35: (1.5, 32.2, 33, 1.6, 5.6, 3.9), 36: (1.75, 33.2, 34, 1.85, 5.6, 4),
    38: (1.75, 35.2, 36, 1.85, 5.8, 4.2), 40: (1.75, 36.5, 37.5, 1.85, 6, 4.4), 42: (1.75, 38.5, 39.5, 1.85, 6.2, 4.5), 45: (1.75, 41.5, 42.5, 1.85, 6.7, 4.7),
    48: (1.75, 44.5, 45.5, 1.85, 6.9, 5), 50: (2, 45.8, 47, 2.15, 6.9, 5.1), 52: (2, 47.8, 49, 2.15, 7, 5.2), 55: (2, 50.8, 52, 2.15, 7.2, 5.4), 60: (2, 55.8, 57, 2.15, 7.4, 5.8),
    65: (2.5, 60.8, 62, 2.65, 7.8, 6.3), 70: (2.5, 65.5, 67, 2.65, 8.1, 6.6), 75: (2.5, 70.5, 72, 2.65, 8.4, 7), 80: (2.5, 74.5, 76.5, 2.65, 8.6, 7.4),
}
# DIN 472 rings for bores, normal type: bore d1 -> (s, free outside d3, groove d2, m, a, b)
BORE_RINGS = {
    10: (1, 10.8, 10.4, 1.1, 3.2, 1.4), 12: (1, 13, 12.5, 1.1, 3.4, 1.7), 14: (1, 15.1, 14.6, 1.1, 3.7, 1.9), 15: (1, 16.2, 15.7, 1.1, 3.7, 2), 16: (1, 17.3, 16.8, 1.1, 3.8, 2),
    18: (1, 19.5, 19, 1.1, 4.1, 2.2), 19: (1, 20.5, 20, 1.1, 4.1, 2.2), 20: (1, 21.5, 21, 1.1, 4.2, 2.3), 22: (1, 23.5, 23, 1.1, 4.2, 2.5), 24: (1.2, 25.9, 25.2, 1.3, 4.4, 2.6),
    25: (1.2, 26.9, 26.2, 1.3, 4.5, 2.7), 26: (1.2, 27.9, 27.2, 1.3, 4.7, 2.8), 28: (1.2, 30.1, 29.4, 1.3, 4.8, 2.9), 30: (1.2, 32.1, 31.4, 1.3, 4.8, 3), 32: (1.2, 34.4, 33.7, 1.3, 5.4, 3.2),
    35: (1.5, 37.8, 37, 1.6, 5.4, 3.4), 37: (1.5, 39.8, 39, 1.6, 5.5, 3.7), 38: (1.5, 40.8, 40, 1.6, 5.5, 3.7), 40: (1.75, 43.5, 42.5, 1.85, 5.8, 3.9), 42: (1.75, 45.5, 44.5, 1.85, 5.9, 4.1),
    45: (1.75, 48.5, 47.5, 1.85, 6.2, 4.3), 47: (1.75, 50.5, 49.5, 1.85, 6.4, 4.4), 50: (2, 54.2, 53, 2.15, 6.5, 4.6), 52: (2, 56.2, 55, 2.15, 6.7, 4.7), 55: (2, 59.2, 58, 2.15, 6.8, 5),
    60: (2, 64.2, 63, 2.15, 7.3, 5.4), 62: (2, 66.2, 65, 2.15, 7.3, 5.5), 65: (2.5, 69.2, 68, 2.65, 7.6, 5.8), 68: (2.5, 72.5, 71, 2.65, 7.8, 6.1), 70: (2.5, 74.5, 73, 2.65, 7.8, 6.2),
    72: (2.5, 76.5, 75, 2.65, 7.8, 6.4), 75: (2.5, 79.5, 78, 2.65, 7.8, 6.6), 80: (2.5, 85.5, 83.5, 2.65, 8.5, 7),
}
# DIN 6885-1 parallel keys: (shaft over, up to, width b, height h, depth in the shaft t1, depth in the hub t2)
KEYS = ((6, 8, 2, 2, 1.2, 1.0), (8, 10, 3, 3, 1.8, 1.4), (10, 12, 4, 4, 2.5, 1.8), (12, 17, 5, 5, 3.0, 2.3), (17, 22, 6, 6, 3.5, 2.8), (22, 30, 8, 7, 4.0, 3.3),
        (30, 38, 10, 8, 5.0, 3.3), (38, 44, 12, 8, 5.0, 3.3), (44, 50, 14, 9, 5.5, 3.8), (50, 58, 16, 10, 6.0, 4.3), (58, 65, 18, 11, 7.0, 4.4), (65, 75, 20, 12, 7.5, 4.9),
        (75, 85, 22, 14, 9.0, 5.4), (85, 95, 25, 14, 9.0, 5.4), (95, 110, 28, 16, 10.0, 6.4))
KEY_LENGTHS = (6, 8, 10, 12, 14, 16, 18, 20, 22, 25, 28, 32, 36, 40, 45, 50, 56, 63, 70, 80, 90, 100, 110, 125, 140, 160, 180, 200)
KEY_SIZES = {f'{b}x{h}': (b, h) for _, _, b, h, _, _ in KEYS}
# ISO 3601-1 O-rings (the AS568 dash sizes): number -> (inside diameter d1, section d2)
_O1 = (6.07, 7.65, 9.25, 10.82, 12.42, 14.0, 15.6, 17.17, 18.77, 20.35, 21.95, 23.52, 25.12, 26.7, 28.3, 29.87, 31.47, 33.05, 34.65)
_O2 = (9.19, 10.77, 12.37, 13.94, 15.54, 17.12, 18.72, 20.29, 21.89, 23.47, 25.07, 26.64, 28.24, 29.82, 31.42, 32.99, 34.59, 36.17, 37.77, 39.34, 40.94)
_O3 = (18.64, 20.22, 21.82, 23.39, 24.99, 26.57, 28.17, 29.74, 31.34, 32.92, 34.52, 36.09, 37.69, 40.87, 44.04, 47.22)
O_RINGS = {f'{first + i:03d}': (d, section) for first, section, row in ((10, 1.78, _O1), (110, 2.62, _O2), (210, 3.53, _O3)) for i, d in enumerate(row)}
# ISO 6194-1 rotary shaft lip seals: 'shaft x bore x width'
SEALS = ('10x22x7', '10x26x7', '12x22x7', '12x24x7', '12x30x7', '15x26x7', '15x30x7', '15x35x7', '16x30x7', '18x30x7', '18x35x7', '20x35x7', '20x40x7', '22x35x7', '22x40x7', '22x47x7',
         '25x40x7', '25x47x7', '25x52x7', '28x40x7', '28x47x7', '28x52x7', '30x42x7', '30x47x7', '32x45x8', '32x47x8', '32x52x8', '35x50x8', '35x52x8', '35x55x8', '38x55x8', '38x62x8',
         '40x55x8', '40x62x8', '42x55x8', '42x62x8', '45x62x8', '45x65x8', '50x68x8', '50x72x8', '55x72x8', '55x80x8', '60x80x8', '60x85x8')
# ISO 104 thrust ball bearings, series 511: (bore d, outside D, height T)
THRUST = {'51100': (10, 24, 9), '51101': (12, 26, 9), '51102': (15, 28, 9), '51103': (17, 30, 9), '51104': (20, 35, 10), '51105': (25, 42, 11), '51106': (30, 47, 11),
          '51107': (35, 52, 12), '51108': (40, 60, 13), '51109': (45, 65, 14), '51110': (50, 70, 14)}
# ISO 3547-1 wrapped plain bushes: 'inside x outside'
BUSHES = ('6x8', '8x10', '10x12', '12x14', '14x16', '15x17', '16x18', '18x20', '20x23', '22x25', '25x28', '30x34', '35x39', '40x44', '45x50', '50x55')
# ISO 8752 slotted spring pins, heavy duty: hole diameter -> wall s
SPRING_PINS = {'2': .4, '2.5': .5, '3': .6, '4': .8, '5': 1.0, '6': 1.2, '8': 1.5, '10': 2.0, '12': 2.5, '16': 3.0, '20': 4.0}
# ISO 2341 clevis pins with head: d -> (head dk, head k, split pin hole d1, least distance of the hole from the end)
CLEVIS = {'3': (5, 1, .8, 1.6), '4': (6, 1, 1, 2.2), '5': (8, 1.6, 1.2, 2.9), '6': (10, 2, 1.6, 3.2), '8': (14, 3, 2, 3.5), '10': (18, 4, 3.2, 4.5), '12': (20, 4, 3.2, 5.5), '16': (25, 4.5, 4, 6),
          '20': (30, 5, 5, 8)}
# ISO 1234 split pins: hole diameter -> (wire circle d, eye c)
SPLIT_PINS = {'1': (.9, 1.8), '1.2': (1, 2), '1.6': (1.4, 2.8), '2': (1.8, 3.6), '2.5': (2.3, 4.6), '3.2': (2.9, 5.8), '4': (3.7, 7.4), '5': (4.6, 9.2)}
# DIN 8140-1 wire thread inserts: size -> hole to drill
INSERTS = {'M3': 3.2, 'M4': 4.2, 'M5': 5.2, 'M6': 6.3, 'M8': 8.4, 'M10': 10.5, 'M12': 12.5}
# ISO 10642 countersunk screws: size -> (sharp head width dk, least real head width, hex socket s). The head height is (dk - d) / 2
COUNTERSUNK = {'M3': (6.72, 5.54, 2), 'M4': (8.96, 7.53, 2.5), 'M5': (11.2, 9.43, 3), 'M6': (13.44, 11.34, 4), 'M8': (17.92, 15.24, 5), 'M10': (22.4, 19.22, 6), 'M12': (26.88, 23.12, 8),
               'M16': (33.6, 29.01, 10), 'M20': (40.32, 36.05, 12)}
# ISO 7380-1 button head: size -> (dk, k, s)
BUTTON = {'M3': (5.7, 1.65, 2), 'M4': (7.6, 2.2, 2.5), 'M5': (9.5, 2.75, 3), 'M6': (10.5, 3.3, 4), 'M8': (14, 4.4, 5), 'M10': (17.5, 5.5, 6), 'M12': (21, 6.6, 8), 'M16': (28, 8.8, 10)}
# ISO 4026 set screws: hex socket s
SET_SCREWS = {'M3': 1.5, 'M4': 2, 'M5': 2.5, 'M6': 3, 'M8': 4, 'M10': 5, 'M12': 6, 'M16': 8, 'M20': 10}
# DIN 985 lock nuts with a plastic ring: size -> (across flats, height)
LOCK_NUTS = {'M3': (5.5, 4), 'M4': (7, 5), 'M5': (8, 5), 'M6': (10, 6), 'M8': (13, 8), 'M10': (17, 10), 'M12': (19, 12), 'M16': (24, 16), 'M20': (30, 20)}
# (inside, outside, thickness): ISO 7093-1 large washers, ISO 7090 washers with a chamfer, DIN 127 B spring washers
LARGE_WASHERS = {'M3': (3.2, 9, .8), 'M4': (4.3, 12, 1), 'M5': (5.3, 15, 1), 'M6': (6.4, 18, 1.6), 'M8': (8.4, 24, 2), 'M10': (10.5, 30, 2.5), 'M12': (13, 37, 3), 'M16': (17, 50, 3), 'M20': (21, 60, 4)}
CHAMFERED_WASHERS = {'M5': (5.3, 10, 1), 'M6': (6.4, 12, 1.6), 'M8': (8.4, 16, 1.6), 'M10': (10.5, 20, 2), 'M12': (13, 24, 2.5), 'M16': (17, 30, 3), 'M20': (21, 37, 3)}
SPRING_WASHERS = {'M3': (3.1, 6.2, .8), 'M4': (4.1, 7.6, .9), 'M5': (5.1, 9.2, 1.2), 'M6': (6.1, 11.8, 1.6), 'M8': (8.1, 14.8, 2), 'M10': (10.2, 18.1, 2.2), 'M12': (12.2, 21.1, 2.5),
                  'M16': (16.2, 27.4, 3.5), 'M20': (20.2, 33.6, 4)}
# ISO 4014: (across flats, head height, shortest, longest)
HEX_BOLTS = {'M3': (5.5, 2, 20, 30), 'M4': (7, 2.8, 25, 40), 'M5': (8, 3.5, 25, 50), 'M6': (10, 4, 30, 60), 'M8': (13, 5.3, 40, 80), 'M10': (16, 6.4, 45, 100), 'M12': (18, 7.5, 50, 120),
             'M16': (24, 10, 65, 160), 'M20': (30, 12.5, 80, 200)}
# DIN 6921 flange bolts (now EN 1665): (across flats s, flange dc, head height k, edge of the flange c)
FLANGE_BOLTS = {'M5': (8, 11.8, 5.4, 1), 'M6': (10, 14.2, 6.6, 1.1), 'M8': (13, 18, 8.1, 1.2), 'M10': (15, 22.3, 9.2, 1.5), 'M12': (16, 26.6, 11.5, 1.8), 'M16': (21, 35, 14.4, 2.4), 'M20': (27, 43, 17.1, 3)}
# DIN 6923 flange nuts: (across flats s, flange dc, height m, edge of the flange c)
FLANGE_NUTS = {'M5': (8, 11.8, 5, 1), 'M6': (10, 14.2, 6, 1.1), 'M8': (13, 17.9, 8, 1.2), 'M10': (15, 21.8, 10, 1.5), 'M12': (18, 26, 12, 1.8), 'M16': (24, 34.5, 16, 2.4), 'M20': (30, 42.8, 20, 3)}
# DIN 939 studs: the end that goes into the part, about 1.25 d
STUDS = {'M6': 7.5, 'M8': 10, 'M10': 12, 'M12': 15, 'M16': 20, 'M20': 25}
PIN_LENGTHS = (4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100)


def _split(names):
    return {name: tuple(float(part) for part in name.split('x')) for name in names}


def _named(rows):
    return {f'{key:g}': value for key, value in rows.items()}


def tables():
    """{family: (sizes {size: row}, standard, what it is, takes a length)}."""
    from mtstudio.kernel.geometry_standard_parts import BEARINGS
    series = {key[2:]: row for key, row in BEARINGS.items() if key.startswith('62')}      # 62, 72 and NU2 bearings share their outside sizes
    return {
        'shaft retaining ring': (_named(SHAFT_RINGS), 'DIN 471', 'Retaining ring for shaft', False),
        'bore retaining ring': (_named(BORE_RINGS), 'DIN 472', 'Retaining ring for bore', False),
        'parallel key': (KEY_SIZES, 'DIN 6885', 'Parallel key', True),
        'o-ring': (O_RINGS, 'ISO 3601-1', 'O-ring', False),
        'shaft seal': (_split(SEALS), 'ISO 6194-1', 'Rotary shaft lip seal', False),
        'roller bearing': ({'NU2' + key: row for key, row in series.items() if int(key) >= 2}, 'ISO 15', 'Cylindrical roller bearing', False),
        'angular contact bearing': ({'72' + key: row for key, row in series.items()}, 'ISO 15', 'Angular contact ball bearing', False),
        'thrust ball bearing': (THRUST, 'ISO 104', 'Thrust ball bearing', False),
        'plain bush': (_split(BUSHES), 'ISO 3547-1', 'Wrapped plain bush', True),
        'spring pin': (SPRING_PINS, 'ISO 8752', 'Slotted spring pin', True),
        'clevis pin': (CLEVIS, 'ISO 2341 B', 'Clevis pin with head', True),
        'split pin': (SPLIT_PINS, 'ISO 1234', 'Split pin', True),
        'wire thread insert': (INSERTS, 'DIN 8140-1', 'Wire thread insert', True),
        'countersunk screw': (COUNTERSUNK, 'ISO 10642', 'Countersunk socket screw', True),
        'button head screw': (BUTTON, 'ISO 7380-1', 'Button head socket screw', True),
        'set screw': (SET_SCREWS, 'ISO 4026', 'Set screw with flat point', True),
        'part thread hex bolt': (HEX_BOLTS, 'ISO 4014', 'Hex head bolt, partly threaded', True),
        'lock nut': (LOCK_NUTS, 'DIN 985', 'Lock nut with plastic ring', False),
        'flange bolt': (FLANGE_BOLTS, 'DIN 6921', 'Hex flange bolt', True),
        'flange nut': (FLANGE_NUTS, 'DIN 6923', 'Hex flange nut', False),
        'stud': (STUDS, 'DIN 939', 'Stud, 1.25 d into the part', True),
        'large washer': (LARGE_WASHERS, 'ISO 7093-1', 'Large plain washer', False),
        'chamfered washer': (CHAMFERED_WASHERS, 'ISO 7090', 'Plain washer with chamfer', False),
        'spring washer': (SPRING_WASHERS, 'DIN 127 B', 'Spring lock washer', False),
    }


FAMILIES = ('shaft retaining ring', 'bore retaining ring', 'parallel key', 'o-ring', 'shaft seal', 'roller bearing', 'angular contact bearing', 'thrust ball bearing', 'plain bush',
            'spring pin', 'clevis pin', 'split pin', 'wire thread insert', 'countersunk screw', 'button head screw', 'set screw', 'part thread hex bolt', 'lock nut', 'large washer',
            'chamfered washer', 'spring washer', 'flange bolt', 'flange nut', 'stud')
SCREWS = ('countersunk screw', 'button head screw', 'set screw', 'part thread hex bolt', 'flange bolt', 'stud')
THREADED = (*SCREWS, 'lock nut', 'flange nut', 'wire thread insert')


def family_sizes():
    """{family: [its sizes]}, for the class schema."""
    return {name: list(row[0]) for name, row in tables().items()}


def _length(family, size, row, value):
    """The length (mm) checked against the standard's list. A plain bush and an insert take any length: their lists are not in the app."""
    if value <= 0:
        raise ValueError(f'A {family} needs a length')
    if family in SCREWS:
        from mtstudio.kernel.geometry_hardware import is_standard_length, nearest_lengths
        if not is_standard_length(value):
            raise ValueError(f'{size} screws are not made {value:g} mm long: {nearest_lengths(value)} is')
        if family == 'part thread hex bolt' and not row[2] <= value <= row[3]:
            raise ValueError(f'ISO 4014 makes {size} bolts {row[2]:g} to {row[3]:g} mm long (shorter ones are ISO 4017, threaded to the head)')
        return value
    if family == 'parallel key' and value <= row[0]:
        raise ValueError(f'A {size} key is longer than it is wide: give more than {row[0]:g} mm')
    allowed = KEY_LENGTHS if family == 'parallel key' else PIN_LENGTHS if family in ('spring pin', 'clevis pin', 'split pin') else None
    if allowed and not any(abs(value - item) < 1e-6 for item in allowed):
        raise ValueError(f'A {family} is made {", ".join(f"{item:g}" for item in allowed)} mm long (got {value:g} mm)')
    return value


def family_part(raw, family):
    """One part of a family along raw['axis']: size, length where the family has one, material."""
    from mtstudio.kernel.geometry_hardware import _unit
    from mtstudio.kernel.geometry_kernel import _line, _num, native_solid, op_assign_material
    sizes, standard, words, long = tables()[family]
    given = str(raw.get('size') or '').strip()
    size = next((key for key in sizes if key.lower() in (given.lower(), 'm' + given.lower())), None)
    if size is None:
        raise ValueError(f"{words} ({standard}): size is one of {', '.join(sizes)} (got {given!r})")
    row = sizes[size] if isinstance(sizes[size], (tuple, list)) else (sizes[size],)
    length = _length(family, size, row, _num(raw.get('length', 0.0), 'length', nonnegative=True) * 1000) if long else 0.0
    start, end = _line(raw['axis'], 'axis')
    solid = native_solid({'op': 'standard_family', 'family': family, 'size': size, 'row': [float(value) for value in row], 'length': length, 'origin': list(start),
                          'axis': _unit([b - a for a, b in zip(start, end)])})
    bearing = 'bearing' in family
    shown = f'{row[0]:g} x {row[1]:g}' if family == 'o-ring' else (f'A {size}' if family == 'parallel key' else size) + (f'x{length:g}' if long else '')
    cross = ' x '.join(f'{value:g}' for value in row) + ' mm'
    properties = {'Part number': size if bearing else f'{standard} {shown}', 'Standard': standard,
                  'Description': f'{words} {cross if bearing else shown}' + ('' if bearing or family in THREADED else ' mm' if family != 'o-ring' else f' mm (size {size})')}
    if bearing:
        from mtstudio.kernel.bearing_ratings import rating_properties
        properties.update(rating_properties(size))
    if family in THREADED:
        properties['Thread'] = f'{size}x{PITCH[size]:g}'
    if family == 'stud':
        d = float(size[1:])
        properties['Threads'] = f'{row[0]:g} mm into the part, {min(2 * d + (6 if length <= 125 else 12), length):g} mm for the nut'
    if family == 'wire thread insert':
        properties['Hole to drill'] = f'{row[0]:g} mm'
    solid['properties'] = properties
    material = str(raw.get('material') or '').strip()
    if family in ('o-ring', 'shaft seal') and material in ('', 'Steel'):      # Steel is only the class's default
        material = 'Rubber'
    return op_assign_material({'solid': solid, 'material': material or 'Steel'})
