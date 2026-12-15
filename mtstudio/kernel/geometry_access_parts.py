"""The cage of a ladder and the landing of a stair (gap audit 2026-12-13, TR-030), and the limits both are checked against.

The limits stand in Standard Library/Specs/access_limits.json, each with its source and whether a public page confirms it. EN ISO 14122 is not free to read:
what a German or Swiss accident insurer prints of it is taken from there, and the three sizes of a cage that no public page gave are marked unconfirmed."""
from __future__ import annotations

import math

UP = [0.0, 0.0, 1.0]
HOOP, STRAP = 'FL 50x8', 'FL 40x5'


def limits(name):
    """(least, most) of a limit, in metres or degrees; None where there is none."""
    from mtstudio.kernel.geometry_specs import _pack
    row = _pack('access_limits.json')[name]
    scale = 1.0 if row['unit'] == 'degrees' else 1e-3
    return tuple(row[key] * scale if key in row else None for key in ('least', 'most'))


def proposed(name):
    from mtstudio.kernel.geometry_specs import _pack
    return _pack('access_limits.json')[name]['proposed'] * 1e-3


def breaks(name, value):
    """Whether a value is outside a limit."""
    least, most = limits(name)
    return (least is not None and value < least - 1e-6) or (most is not None and value > most + 1e-6)


# ---------------------------------------------------------------- cage
def cage(at, ahead, left, half, tubes, start, top, material, members):
    """Hoops of flat bar on the outside of the side rails and straps inside them, from `start` to `top` above the foot.
    half: from the middle to the outside of a side rail (its middle for a round one, whose tubes (start, end, radius) the hoops are then cut to)."""
    from mtstudio.kernel.geometry_frame import _add, _mul
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    from mtstudio.kernel.geometry_frame_sections import profile_row
    bar, strap = profile_row(HOOP)[1], profile_row(STRAP)[1]
    tall, thick = max(bar['width'], bar['height']), min(bar['width'], bar['height'])
    depth = proposed('cage depth')
    radius = (depth ** 2 + half ** 2) / (2 * depth)      # inside: the round through both side rails that reaches `depth` behind the rungs
    back = depth - radius      # from the rungs to the middle of the round
    middle = lambda z: _add(at, _mul(-back, ahead), _mul(z, UP))
    spans = max(1, math.ceil((top - start - tall) / limits('cage hoop pitch')[1] - 1e-6))
    hoops = []
    for k in range(spans + 1):
        low = start + (top - start - tall) * k / spans
        round_ = lambda r, extra: {'op': 'cylinder', 'start': middle(low - extra), 'end': middle(low + tall + extra), 'radius': r}
        corners = [_add(at, _mul(x, ahead), _mul(y, left), _mul(low + tall / 2, UP)) for x, y in ((-back, -half), (1.0, -half), (1.0, half), (-back, half))]
        spec = {'op': 'boolean', 'kind': 'difference', 'a': round_(radius + thick, 0.0), 'b': round_(radius, 0.01)}
        spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': {'op': 'gusset_round', 'outline': corners, 'normal': UP, 'thickness': tall + 0.02, 'tubes': []}}
        for foot, head, outside in tubes:
            spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': {'op': 'cylinder', 'start': foot, 'end': head, 'radius': outside}}
        made = native_solid(spec)
        length = 2 * (radius + thick / 2) * (math.pi - math.asin(half / (radius + thick / 2)))
        made['properties'] = {'Stock': HOOP, 'Cut length': f'{1000 * length:.1f} mm', 'End cuts': '0 / 0', 'Shape': f'rolled, {2000 * radius:.0f} mm inside'}
        hoops.append(op_assign_material({'solid': made, 'material': material}))
    # straps stand inside the hoops, the edges of their outer face against them
    wide, thin = max(strap['width'], strap['height']), min(strap['width'], strap['height'])
    reach = math.sqrt(radius ** 2 - (wide / 2) ** 2) - thin / 2
    gap = math.asin(half / radius)      # on each side of the way ahead, where the ladder stands
    count = max(2, math.ceil(2 * (math.pi - gap) * radius / limits('cage bar pitch')[1] - 1e-6))
    turn, straps = math.atan2(ahead[1], ahead[0]), []
    for k in range(1, count):
        angle = turn + gap + 2 * (math.pi - gap) * k / count
        out = [math.cos(angle), math.sin(angle), 0.0]
        foot = _add(middle(start), _mul(reach, out))
        # a flat bar is as wide as its table says along `side`; a member that stands up has `up` along world X turned by its rotation
        flat = angle if strap['width'] >= strap['height'] else angle + math.pi / 2
        straps += members([(foot, _add(foot, _mul(top - start, UP)))], STRAP, flat)
    return [*hoops, *straps]


def fall_protection(height, caged, start, top_over):
    """What is said about a fall from a ladder of this height."""
    said = []
    if breaks('ladder without fall protection', height) and not caged:
        said.append(f'From a ladder of {height:.3g} m a fall must be held: above 3 m on a machine (EN ISO 14122-4), above 5 m on a building. Turn on Cage, or use a climbing rail with a harness')
    if breaks('ladder with a cage', height):
        said.append(f'A ladder of {height:.3g} m needs a climbing rail with a harness, with or without a cage (above 10 m), and a landing to rest on at least every 6 m on a machine (DGUV 208-032)')
    if caged and breaks('cage start', start):
        said.append(f'The cage starts {1000 * start:.4g} mm above the floor: 2200 to 3000 mm is asked (DGUV 208-032)')
    if caged and breaks('cage above landing', top_over):
        said.append(f'The cage ends {1000 * top_over:.4g} mm above the landing: at least 1000 mm is asked (DGUV 208-032)')
    return said


# ---------------------------------------------------------------- landing
TURNS = ('straight on', 'left', 'right', 'back left', 'back right')
WELL = 0.1      # between two flights side by side


def landing(at, ahead, left, level, length, wide, foot, turn, plate, thick, skirt, material, members):
    """(parts, the foot of the second flight, its way, the way to its left) of a landing that starts at `at` on its near edge.
    level: its top, skirt: how high its edges are, wide: the stair over its stringers, foot: how far the stringers of the second flight stand on it past their first nose."""
    from mtstudio.kernel.geometry_beam_joints import _piece
    from mtstudio.kernel.geometry_frame import _add, _mul
    half, sign = wide / 2, -1.0 if turn.endswith('right') else 1.0
    if turn == 'straight on':
        x1, y0, y1 = length + foot, -half, half
        next_at, way, side = (length, 0.0), ahead, left
    elif turn in ('left', 'right'):
        x1 = max(length, wide)
        y0, y1 = sorted((-sign * half, sign * (half + foot)))
        next_at, way, side = (x1 - half, sign * half), _mul(sign, left), _mul(-sign, ahead)
    else:
        x1 = length + foot
        y0, y1 = sorted((-sign * half, sign * (half + WELL + wide)))
        next_at, way, side = (foot, sign * (wide + WELL)), _mul(-1.0, ahead), _mul(-1.0, left)
    spot = lambda x, y, z: _add(at, _mul(x, ahead), _mul(y, left), _mul(z, UP))
    parts = [_piece([spot(x, y, -plate / 2) for x, y in ((0, y0), (x1, y0), (x1, y1), (0, y1))], UP, plate, 'landing', material)]
    low, high = -plate - skirt, -plate
    for x in (thick / 2, x1 - thick / 2):      # the two edges across, the whole width
        parts.append(_piece([spot(x, y, z) for y, z in ((y0, low), (y1, low), (y1, high), (y0, high))], ahead, thick, 'landing edge', material))
    for y in (y0 + thick / 2, y1 - thick / 2):      # the two along, between them
        parts.append(_piece([spot(x, y, z) for x, z in ((thick, low), (x1 - thick, low), (x1 - thick, high), (thick, high))], left, thick, 'landing edge', material))
    inset = thick + 0.03
    legs = [(x, y) for x in (inset + 0.02, x1 - inset) for y in (y0 + inset, y1 - inset)]
    parts += members([(spot(x, y, -level), spot(x, y, -plate)) for x, y in legs], 'SHS 60x60x4', math.atan2(ahead[1], ahead[0]))
    return parts, spot(*next_at, 0.0), way, side
