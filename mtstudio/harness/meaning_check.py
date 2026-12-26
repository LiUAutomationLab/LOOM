"""The input meanings in the classes' knowledge, checked by building (docs/harness/20, step 3.1).

Most input meanings were drafted from each class's summary (`source "input meanings drafted by Claude ..."`), not read from the kernel.
A wrong meaning is worse than none: the step agent is told it, and the model believes it. So each meaning is tested on a library model
that uses the class: the model is built, then built again with that one input changed, and what the class's output did is compared with
what the meaning says:

    the meaning says           the kernel must show
    a size (along X)           the output's box grows or shrinks (along X), or its volume changes inside the same box
    a place (along X)          the output's box moves (along X) without changing size, or something moves inside the same box
    only an axis ("how far     the output's box moves or resizes along X
      along X")
    neither                    nothing is compared

A meaning that disagrees, or an input that changes nothing, is marked for review: tools/check_input_meanings.py writes them to
docs/feature_registry/meaning_checks.json.
"""
from __future__ import annotations

import re

SIZE_WORDS = re.compile(r'\b(length|lengths|long|size|sizes|width|wide|height|high|tall|thick|thickness|depth|deep|diameter|radius|'
                        r'radii|extent|span|distance between)\b', re.I)
PLACE_WORDS = re.compile(r'\b(position|positions|centre|center|corner|offset|offsets|origin|coordinate|coordinates|location|placed|'
                         r'where|move|moves|moved|shift|shifts|translate|translation|from the (?:left|front|back|right|bottom|top))\b|'
                         r'\b[xyz] (?:of|position|coordinate)\b', re.I)
AXIS = re.compile(r'(?:(?<![\w])[+-]?([XYZ])(?![\w])|\b([XYZ])-?(?:axis|direction)\b)')
CHANGE = 0.2           # the input is changed by this share of its value (or by FROM_ZERO_MM when it is 0)
FROM_ZERO_MM = 5.0
SAME_MM = 1e-3         # boxes, centres and sizes within this are the same


def claim(meaning: str) -> dict | None:
    """What a meaning says the input does: {'kind': 'size' | 'place', 'axis': 'x' | 'y' | 'z' | None}, or None when it says neither.
    A meaning with both kinds of word is a place when it says the input moves something (a "distance to move" is a place), else a size."""
    text = meaning or ''
    size, place = bool(SIZE_WORDS.search(text)), bool(PLACE_WORDS.search(text))
    axes = {(first or second).lower() for first, second in AXIS.findall(text)}
    # "x of the arm base, on its -Y side": the coordinate named is the axis, whatever else the meaning mentions
    named = {found.lower() for found in re.findall(r'\b([xyz])\s+(?:of|position|coordinate)\b', text, re.I)}
    axes = named if len(named) == 1 else axes
    axis = next(iter(axes)) if len(axes) == 1 else None
    if not size and not place:
        # "how far along X": a size or a place, but along X; only the axis is compared
        return {'kind': 'either', 'axis': axis} if axis else None
    kind = 'place' if place and (not size or re.search(r'\b(move|moves|moved|shift|shifts|translate|offset|position)\b', text, re.I)) else 'size'
    return {'kind': kind, 'axis': axis}


def measured(before: dict, after: dict) -> dict:
    """What changing the input did to the output, from two trace outputs (bounds [x0, y0, z0, x1, y1, z1] and volume, metres):
    {'kind': 'nothing' | 'resized' | 'moved' | 'inside', 'axes': [...]} in mm."""
    a, b = [v * 1000 for v in before['bounds']], [v * 1000 for v in after['bounds']]
    sizes = [(b[n + 3] - b[n]) - (a[n + 3] - a[n]) for n in range(3)]
    centres = [(b[n] + b[n + 3] - a[n] - a[n + 3]) / 2 for n in range(3)]
    resized = [axis for axis, delta in zip('xyz', sizes) if abs(delta) > SAME_MM]
    moved = [axis for axis, delta in zip('xyz', centres) if abs(delta) > SAME_MM]
    volume = abs((after.get('volume') or 0) - (before.get('volume') or 0)) * 1e9 > 1e-3
    area = abs((after.get('area') or 0) - (before.get('area') or 0)) * 1e6 > 1e-3
    built = before.get('build') != after.get('build') if 'build' in before and 'build' in after else False
    if resized:
        return {'kind': 'resized', 'axes': resized}
    if moved:
        return {'kind': 'moved', 'axes': moved}
    if volume or area or built:
        return {'kind': 'inside', 'axes': []}
    return {'kind': 'nothing', 'axes': []}


def verdict(said: dict | None, did: dict) -> tuple[str, str]:
    """('agrees' | 'disagrees' | 'no effect' | 'not compared', why)."""
    if did['kind'] == 'nothing':
        return 'no effect', 'changing it changed nothing in the output'
    if said is None:
        return 'not compared', 'the meaning says neither a size nor a place'
    axes, axis = did['axes'], said['axis']
    shown = f'{did["kind"]} along {", ".join(axes)}' if axes else did['kind']
    if did['kind'] == 'inside':   # a change inside the same box shows neither a size nor a place along an axis: it cannot agree (HB-023)
        return 'not compared', f'it changed something inside the same box, which cannot show the {said["kind"]} along {axis.upper()} the meaning says'
    if said['kind'] == 'either':
        if axis not in axes:
            return 'disagrees', f'the meaning says along {axis.upper()}, but the output {shown}'
        return 'agrees', shown
    if said['kind'] == 'size':
        if did['kind'] == 'moved':
            return 'disagrees', f'the meaning says a size, but changing it moved the output ({shown}) without resizing it'
        if axis and axis not in axes:
            return 'disagrees', f'the meaning says a size along {axis.upper()}, but the output {shown}'
        return 'agrees', shown
    if did['kind'] == 'moved':
        if axis and axis not in axes:
            return 'disagrees', f'the meaning says a place along {axis.upper()}, but the output {shown}'
        return 'agrees', shown
    # a place that resized the box: the class's own body grows towards the new place (a line's end, a slot's end) or its box is the
    # union of a moved piece and a fixed one. Along the claimed axis that is the place; along another axis it is not.
    if axis and axis not in axes:
        return 'disagrees', f'the meaning says a place along {axis.upper()}, but the output {shown}'
    return 'agrees', shown


def changed_value(value: float) -> float:
    return round(value * (1 + CHANGE), 6) if abs(value) > 1e-9 else FROM_ZERO_MM
