"""Gear trains worked out, so nobody guesses tooth numbers, and the motion a plan asks for held against the gears it names (the watch of 2027-01-02: one wheel too few, and
its hour hand would have run backwards; no check said so).

    find(ratio, module, ...)     trains that give a ratio, in the right direction, on one axis when asked, with every centre distance
    turning(joins, motion)       what the gears of a plan give against "HourHand = MinuteHand / 12": before anything is drawn

A ratio is the speed of the last gear over that of the first; below 0 it turns the other way. Two gears with their teeth outside turn against each other, so a train of an
odd number of meshes reverses."""
from __future__ import annotations

import math
import re
from fractions import Fraction

from mtstudio.harness.tools import Param, Tool, ToolError, register, result, source

MOST_TEETH = 150
STAGES = 3
EXACT = 1e-9
MESHES = re.compile(r'\b(mesh|gear|teeth)', re.I)
SAME_WAY = re.compile(r'\b(belt|chain|internal|ring gear|inside)', re.I)
OTHER_AXIS = re.compile(r'\b(bevel|worm|crown|mitre|miter|right.angle|hypoid|castle)', re.I)


def _pairs(ratio: float, least: int, most: int) -> list[tuple[int, int]]:
    """Every pair of teeth whose own ratio is at most 8 to 1, the slow ones of a reduction first."""
    return [(a, b) for a in range(least, most + 1) for b in range(least, most + 1) if (b >= a if ratio <= 1 else b <= a) and max(a, b) <= 8 * min(a, b)]


def _smallest(row) -> tuple:
    return row[0] > 1e-6, sum(map(sum, row[1]))


def _trains(ratio: float, stages: int, least: int, most: int, one_axis: bool, within: float) -> list[tuple[float, list[tuple[int, int]]]]:
    """(how far off, [(driving teeth, driven teeth)]) for a count of stages, the best first. Every stage has the same module."""
    aim, out = abs(ratio), []
    off = lambda pairs: abs(math.prod(a / b for a, b in pairs) / aim - 1)
    if stages == 1:
        for a in range(least, most + 1):
            for b in {math.floor(a / aim), math.ceil(a / aim)}:
                if least <= b <= most and off([(a, b)]) <= within + EXACT:
                    out.append((off([(a, b)]), [(a, b)]))
        return sorted(out, key=_smallest)[:40]
    step = aim ** (1 / stages)
    near = [(a, b) for a, b in _pairs(aim, least, most) if step / 2.2 <= a / b <= step * 2.2]
    firsts = [[pair] for pair in near] if stages == 2 else [[one, two] for one in near if sum(one) <= 90 for two in near if sum(two) <= 90 and one <= two and abs(math.log(one[0] / one[1] / step)) < 0.25
                                                             and abs(math.log(two[0] / two[1] / step)) < 0.25]
    for first in firsts:
        rest = aim / math.prod(a / b for a, b in first)      # what the last stage has to give
        if one_axis and stages == 2:      # the last wheel stands on the first one's axis: both stages are as far apart
            total = sum(first[0])
            a = round(total * rest / (1 + rest))
            last = [(a, total - a)]
        else:
            last = [(a, round(a / rest)) for a in (range(least, min(most, 60) + 1) if stages == 2 else range(least, 25))]
        for a, b in last:
            if least <= a <= most and least <= b <= most and max(a, b) <= 8 * min(a, b) and off([*first, (a, b)]) <= within + EXACT:
                out.append((off([*first, (a, b)]), [*first, (a, b)]))
    return sorted(out, key=_smallest)[:40]


def _shifts(a: int, b: int, pressure: float) -> tuple[float, float]:
    """Profile shifts that keep a small gear's teeth whole: the other gear takes the same away when it can, so the distance stays the plain one."""
    from mtstudio.kernel.geometry_gears import least_shift
    up = lambda value: math.ceil(round(value * 100, 6)) / 100
    one, two = (max(0.0, up(least_shift(teeth, pressure))) for teeth in (a, b))
    if one and not two and -one >= least_shift(b, pressure):
        two = -one
    elif two and not one and -two >= least_shift(a, pressure):
        one = -two
    return one, two


def find(ratio: float, module_mm: float, *, stages: int | None = None, one_axis: bool = False, least: int = 12, most: int = 90, within: float = 0.0, room_mm: float | None = None,
         pressure: float = math.radians(20), count: int = 3) -> list[dict]:
    from mtstudio.kernel.geometry_gears import sizes, working_distance
    if not ratio or not math.isfinite(ratio) or module_mm <= 0:
        raise ValueError('A train needs a ratio that is not 0 and a module above 0')
    most = min(most, MOST_TEETH)
    found = []
    for number in ([stages] if stages else range(1, STAGES + 1)):
        if one_axis and number == 1:
            continue
        if one_axis and number > 2:
            break      # the third axis may stand anywhere: two stages say all there is to one axis
        found += [(error, number, pairs) for error, pairs in _trains(ratio, number, least, most, one_axis, within)]
        if len([row for row in found if row[0] < 1e-6]) >= count:
            break
    out = []
    for error, number, pairs in sorted(found, key=lambda row: (row[0] > 1e-6, row[1], sum(map(sum, row[2])))):      # exact ones first, then the smallest
        reverses = number % 2 == 1
        rows, widest = [], 0.0
        for at, (a, b) in enumerate(pairs, 1):
            shifts = _shifts(a, b, pressure)
            circles = [sizes(module_mm, teeth, pressure, shift) for teeth, shift in zip((a, b), shifts)]
            widest = max(widest, *(2 * row['tip'] for row in circles))
            rows.append({'stage': at, 'drives': a, 'driven': b, 'shifts': shifts, 'distance_mm': working_distance(module_mm, (a, b), shifts, pressure), 'tip_mm': tuple(2 * row['tip'] for row in circles)})
        if one_axis and abs(rows[0]['distance_mm'] - rows[-1]['distance_mm']) > 1e-6 or room_mm and widest > room_mm:
            continue
        out.append({'teeth': pairs, 'off': error, 'ratio': math.prod(Fraction(a, b) for a, b in pairs) * (-1 if reverses else 1), 'reverses': reverses, 'idler': reverses != (ratio < 0), 'stages': rows, 'widest_mm': widest})
        if len(out) == count:
            break
    return out


# ---- the motion a plan asks for ---------------------------------------------------------------------------------------------------------
def teeth_in(text: str, names) -> list[int] | None:
    """The teeth a join gives its two parts: "CannonPinion (12) meshes with MinuteWheel (36)" -> [12, 36]; None when it does not give both."""
    got = []
    for name in names:
        found = re.search(rf'\b{re.escape(name)}\b\W{{0,3}}(\d+)(?!\.\d)(?:\s*(?:t\b|teeth))?', text, re.I)
        if not found:
            return None
        got.append(int(found[1]))
    return got


def _groups(joins: list[dict]) -> dict:
    from mtstudio.harness.join_checks import _held_with
    return _held_with([join for join in joins if not join.get('teeth') and not MESHES.search(join['how'])])


def speeds(joins: list[dict], start: str) -> dict:
    """part -> (speed, whether its direction is known) with `start` turning once: over every mesh that gives its teeth, and with everything fixed to it."""
    held, out, queue = _groups(joins), {}, [(start, Fraction(1), True)]
    while queue:
        name, speed, sure = queue.pop()
        if name in out:
            continue
        for other in held.get(name, {name}):
            out[other] = (speed, sure)
        for join in joins:
            if not join.get('teeth'):
                continue
            ends = (join['part'], join['to'])
            for at in (0, 1):
                if ends[at] in held.get(name, {name}) and ends[1 - at] not in out:
                    ratio = Fraction(join['teeth'][at], join['teeth'][1 - at]) * (1 if SAME_WAY.search(join['how']) else -1)
                    queue.append((ends[1 - at], speed * ratio, sure and not OTHER_AXIS.search(join['how'])))
    return out


MOTION = re.compile(r'^\s*(\w+)\s*=\s*(-)?\s*(\w+)\s*(?:([*/])\s*(-?\s*\d+(?:\.\d+)?)(?:\s*/\s*(\d+(?:\.\d+)?))?)?\s*$')
MOTION_FORM = 'motion=["HourHand = MinuteHand / 12", "Screw = -Motor / 20"]: a part, and the part that drives it; a minus sign turns the other way'


def turning(joins: list[dict], motion: list[str], names: dict) -> tuple[list[str], list[str]]:
    """(faults, what was proved) of what a plan asks of its gears. `names`: lower-case name -> name."""
    faults, proved = [], []
    for text in motion:
        row = MOTION.match(re.sub(r'\bturns?\b|\bsame way\b', ' ', text))
        ends = [names.get(row[at].lower()) for at in (1, 3)] if row else []
        if not row or None in ends:
            faults.append(f'Motion "{text[:80]}" cannot be read. Write {MOTION_FORM}.')
            continue
        number = Fraction(row[5].replace(' ', '')) if row[5] else Fraction(1)
        if not number:
            faults.append(f'Motion "{text[:80]}" has a 0.')
            continue
        asked = (1 / number if row[4] == '/' else number) / (Fraction(row[6]) if row[6] else 1) * (-1 if row[2] else 1)
        got = speeds(joins, ends[1]).get(ends[0])
        if got is None:
            bare = [f'{join["part"]} and {join["to"]}' for join in joins if MESHES.search(join['how']) and not join.get('teeth')]
            faults.append(f'Nothing in joins carries the turning of {ends[1]} to {ends[0]}' + (f': give the teeth of {"; ".join(bare[:4])}, as in "{ends[1]} (12) meshes with Wheel (36)"' if bare else
                          ': name every gear between them in joins with its teeth, and what is fixed to it') + '. calc_gear_train works out a train for a ratio.')
            continue
        speed, sure = got
        if abs(abs(speed) / abs(asked) - 1) > 1e-3:
            faults.append(f'{ends[0]} should make {_said(abs(asked))} of a turn for one of {ends[1]}, and the teeth in joins give {_said(abs(speed))}. calc_gear_train(ratio="{_said(asked)}") works out teeth that do.')
        elif sure and (speed < 0) != (asked < 0):
            faults.append(f'{ends[0]} would turn the wrong way: every pair of gears with outside teeth reverses, and there is one too many or too few between {ends[1]} and it. Add a gear between two of them '
                          '(its own teeth do not change the ratio), or take one out.')
        else:
            proved.append(f'{ends[0]} makes {_said(speed)} of a turn for one of {ends[1]}' + ('' if sure else ' (the direction depends on the side the gears meet)'))
    return faults, proved


def _said(number) -> str:
    number = Fraction(number).limit_denominator(100000)
    return str(number) if number.denominator <= 1000 else f'{float(number):.6g}'


# ---- the tool ---------------------------------------------------------------------------------------------------------------------------
def _train(context, ratio, module, one_axis=False, stages=0, least=12, most=90, within=0.0, room=None):
    from mtstudio.harness import calc_tools
    known = calc_tools._draft_sizes(context) if context.state.get('draft') is not None else {}
    try:
        wanted = calc_tools.run_steps([str(ratio)], known)[0][0]['_value']
        length = calc_tools.run_steps([str(module)], known)[0][0]['_value']
        space = calc_tools.run_steps([str(room)], known)[0][0]['_value'] if room else None
    except calc_tools.CalcError as error:
        raise ToolError(str(error), hint='ratio is a plain number such as 1/12 or -1/20, module a length such as 0.5 mm.') from error
    if length.dim != calc_tools.LENGTH or space is not None and space.dim != calc_tools.LENGTH or wanted.dim == calc_tools.LENGTH:
        raise ToolError('ratio is a number without a unit, module and room are lengths.', hint='calc_gear_train(ratio="1/12", module="0.2 mm", one_axis=true)')
    ratio, module_mm = float(wanted.si), float(length.si) * 1000
    try:
        found = find(ratio, module_mm, stages=int(stages) if stages else None, one_axis=bool(one_axis), least=max(5, int(least)), most=int(most), within=max(0.0, float(within)) / 100,
                     room_mm=float(space.si) * 1000 if space is not None else None)
    except ValueError as error:
        raise ToolError(str(error)) from error
    if not found:
        raise ToolError(f'No train of {"two stages on one axis" if one_axis else f"up to {STAGES} stages"} gives {_said(ratio)} with {least} to {most} teeth{f" inside {space.si * 1000:g} mm" if space is not None else ""}.',
                        hint='Allow a small error (within=0.5 is half a percent), more teeth (most), fewer (least), or more room.')
    trains = []
    for row in found:
        lines = [f'stage {at["stage"]}: {at["drives"]} teeth drive {at["driven"]}, {at["distance_mm"]:.4f} mm apart, {at["tip_mm"][0]:.3f} and {at["tip_mm"][1]:.3f} mm across the tips'
                 + (f', profile shifts {at["shifts"][0]:+.2f} and {at["shifts"][1]:+.2f}' if any(at['shifts']) else '') for at in row['stages']]
        trains.append({'teeth': '; '.join(f'{a}:{b}' for a, b in row['teeth']), 'ratio': _said(row['ratio']), **({'off_percent': round(row['off'] * 100, 4)} if row['off'] > 1e-9 else {}), 'stages': lines,
                       'widest_mm': round(row['widest_mm'], 3), 'direction': 'the last turns against the first' if row['reverses'] else 'the last turns with the first',
                       **({'needs_an_idler': 'That is the wrong way for what was asked. Put one gear more between the two of any stage: it reverses the last one and its teeth do not change the ratio. '
                           'It stands at its own distance from each of them (half the sum of their teeth times the module), on one line or off it.'} if row['idler'] else {})})
    small = module_mm < 0.5
    return result({'trains': trains, 'on_one_part': 'The driven gear of a stage and the driving gear of the next are fixed to each other.',
                   'play': f'The distances are without play. Add about {0.05 * module_mm:.3g} mm between the axes for cut gears{"" if small else ", 0.1 to 0.2 mm for printed ones"}, or give the gears that backlash: a starting value, to try by turning them.',
                   'next': 'Put the distances in the sizes of the plan, each axis in its places, the teeth in its joins ("Pinion (12) meshes with Wheel (36)"), and what has to turn how in motion: it is then checked.'},
                  [source('calculation', 'gear train')])


def register_tools():
    register(Tool('calc.gear_train', 'Work out a gear train', 'Tooth numbers, centre distances, profile shifts and direction of turning for a wanted ratio. Use it instead of choosing teeth yourself. ratio is the speed of the last gear over the '
                  'first: 1/12 is twelve times slower the same way, -1/20 the other way. one_axis puts the last gear on the axis of the first (the hands of a clock, a coaxial reducer).',
                  (Param('ratio', 'string', 'Speed out over speed in: 1/12, or -1/20 to turn the other way'), Param('module', 'string', 'The module, such as 0.5 mm (the same for every gear)'),
                   Param('one_axis', 'boolean', 'The last gear turns on the axis of the first', False, default=False), Param('stages', 'integer', 'How many pairs of gears (0: as few as will do, at most 3)', False, default=0),
                   Param('least', 'integer', 'Fewest teeth on a gear (12); under 17 a profile shift is given', False, default=12), Param('most', 'integer', 'Most teeth on a gear (90)', False, default=90),
                   Param('within', 'number', 'Error allowed in percent (0: exact)', False, default=0.0), Param('room', 'string', 'The widest a gear may be, such as 30 mm (optional)', False)),
                  _train, returns='{trains: [{teeth, ratio, stages, direction, needs_an_idler?}], play, next}', example='calc_gear_train(ratio="1/12", module="0.2 mm", one_axis=true)'))


register_tools()
