"""The corners of a stepped shaft: undercuts of DIN 509 and the notch effect (gap audit 2026-12-13, TR-088).

Undercuts: DIN 509 forms E (into the thinner step) and F (into the shoulder too), sizes by the diameter as the turning controls list them
(HEIDENHAIN CNC PILOT user's manual, parameters of undercuts DIN 509 E and F; read 2026-12-14).
Notch effect: the form factors of a round shaft with a shoulder from DIN 743-2. They hold for a solid shaft.
"""
from __future__ import annotations

import math

# up to this diameter (mm): (depth t1, length f, radius r, depth in the shoulder t2)
UNDERCUTS = ((1.6, (0.1, 0.5, 0.1, 0.1)), (3, (0.1, 1, 0.2, 0.1)), (10, (0.2, 2, 0.2, 0.1)), (18, (0.2, 2, 0.6, 0.1)), (80, (0.3, 2.5, 0.6, 0.2)), (math.inf, (0.4, 4, 1, 0.3)))
RAMP, FACE = math.radians(15), math.radians(8)      # the way out along the shaft, and up the shoulder


def undercut(diameter):
    """(t1, f, r, t2) in metres for a shaft diameter in metres."""
    return tuple(value / 1000 for value in next(row for most, row in UNDERCUTS if 1000 * diameter <= most + 1e-9))


def undercut_outline(thin, corner, side, form):
    """An undercut between a thin step (radius) and its shoulder, which stands at `corner` along the shaft with the thin step before it (side 1) or after it
    (side -1): [(radius, along)] from the thin step to the shoulder, where points 2, 3 and 4 are the start, the middle and the end of its round."""
    t1, f, r, t2 = undercut(2 * thin)
    deep = t2 if form == 'F' else 0.0
    floor, wall = thin - t1, corner + side * deep
    heart = (floor + r, wall - side * r)
    points = [(thin, corner - side * f), (floor, corner - side * (f - t1 / math.tan(RAMP))), (floor, heart[1]),
              (heart[0] - r / math.sqrt(2), heart[1] + side * r / math.sqrt(2)), (heart[0], wall)]
    return points + [(heart[0] + deep / math.tan(FACE), corner)] if deep else points      # form F: up the shoulder at 8 degrees until its plain face


def check_undercuts(diameters, lengths, bore, form):
    """Refuses a step that has no room for its undercut."""
    for k, (first, second) in enumerate(zip(diameters, diameters[1:])):
        if abs(first - second) < 1e-9:
            continue
        thin, room = min(first, second), lengths[k] if first < second else lengths[k + 1]
        t1, f, _, _ = undercut(thin)
        high, need = abs(first - second) / 2, undercut_outline(thin / 2, 0.0, 1, form)[-1][0] - thin / 2
        name = f'between {1000 * first:g} and {1000 * second:g} mm'
        if f >= room:
            raise ValueError(f'The undercut {name} is {1000 * f:g} mm long (DIN 509) and its step only {1000 * room:g} mm')
        if need > high + 1e-9:
            raise ValueError(f'An undercut of form {form} needs a shoulder of {1000 * need:.2g} mm or more; {name} it is {1000 * high:g} mm high')
        if thin - 2 * t1 <= bore:
            raise ValueError(f'The undercut {name} cuts into the bore')


def form_factors(thick, thin, radius):
    """(bending, twist): how much the stress rises at a shoulder of a round shaft (DIN 743-2), or None where the formula does not hold."""
    high = (thick - thin) / 2
    if radius <= 0 or high <= 0 or radius / high < 0.03 or thin / thick >= 0.98:
        return None

    def factor(a, b, c, z):
        return 1 + 1 / math.sqrt(a * radius / high + 2 * b * radius / thin * (1 + 2 * radius / thin) ** 2 + c * (radius / high) ** z * thin / thick)
    found = factor(0.62, 5.8, 0.2, 3), factor(3.4, 19, 1, 2)
    return found if max(found) < 6 else None


def nominal(diameter, bore, moment, torque):
    """(bending, twist) stress in Pa at the outside of a round section."""
    area = math.pi * (diameter ** 4 - bore ** 4) / diameter
    return 32 * moment / area, 16 * torque / area


def together(bend, twist):
    """One stress for both (von Mises)."""
    return math.sqrt(bend ** 2 + 3 * twist ** 2)


def peak(diameters, bore, corner, form, moment, torque):
    """The greatest stress with the notch effect of the steps: (stress, words for the step, [steps the formula does not hold for])."""
    best, words, left = 0.0, '', []
    for first, second in zip(diameters, diameters[1:]):
        if abs(first - second) < 1e-9:
            continue
        thin, thick = min(first, second), max(first, second)
        round_, core = corner, thin
        if form:
            depth, _, round_, _ = undercut(thin)
            core = thin - 2 * depth
        name = f'{1000 * first:g} to {1000 * second:g} mm'
        factors = form_factors(thick, core, round_)
        if factors is None:
            left.append(name)
            continue
        bend, twist = nominal(core, bore, moment, torque)
        stress = together(bend * factors[0], twist * factors[1])
        if stress > best:
            best, words = stress, f'at {name}, factor {factors[0]:.2f} in bending and {factors[1]:.2f} in twist (DIN 743-2)'
    return best, words, left
