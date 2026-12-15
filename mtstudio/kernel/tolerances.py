"""Tolerances of a size, in one place (audit DM-095 to DM-100 and DM-140, 2026-12-13): the ISO 286 fits of holes and shafts, the ISO 2768-1 general
tolerances, and the reading of a tolerance as a person types it.

A tolerance is a short text kept beside the size it belongs to (`parameter Length bore tolerance "H7" default 20 mm;`, a sketch dimension, a drawing
size, a row of a stack-up). The texts:
    H7, k6, JS7          an ISO 286 class: a capital letter for a hole, a small one for a shaft
    +/-0.1, ±0.1, 0.1    the same both ways
    +0.2 -0.1, +0.2/0    an upper and a lower deviation
    59.9..60.1           the two limits themselves
    min, max             the size is the smallest, or the largest, allowed
    basic                a theoretically exact size: a frame holds the tolerance
Numbers are millimetres (degrees for an angle) unless a unit follows. Deviations are returned in metres (radians for an angle).

The tables are ISO 286-1:2010 for sizes to 500 mm, the range the standard calls common. A class or size outside them is refused, never guessed.
"""
from __future__ import annotations

import math
import re

STEPS = (3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500)
GRADES = {      # micrometres, one per step above
    1: (.8, 1, 1, 1.2, 1.5, 1.5, 2, 2.5, 3.5, 4.5, 6, 7, 8), 2: (1.2, 1.5, 1.5, 2, 2.5, 2.5, 3, 4, 5, 7, 8, 9, 10),
    3: (2, 2.5, 2.5, 3, 4, 4, 5, 6, 8, 10, 12, 13, 15), 4: (3, 4, 4, 5, 6, 7, 8, 10, 12, 14, 16, 18, 20),
    5: (4, 5, 6, 8, 9, 11, 13, 15, 18, 20, 23, 25, 27), 6: (6, 8, 9, 11, 13, 16, 19, 22, 25, 29, 32, 36, 40),
    7: (10, 12, 15, 18, 21, 25, 30, 35, 40, 46, 52, 57, 63), 8: (14, 18, 22, 27, 33, 39, 46, 54, 63, 72, 81, 89, 97),
    9: (25, 30, 36, 43, 52, 62, 74, 87, 100, 115, 130, 140, 155), 10: (40, 48, 58, 70, 84, 100, 120, 140, 160, 185, 210, 230, 250),
    11: (60, 75, 90, 110, 130, 160, 190, 220, 250, 290, 320, 360, 400), 12: (100, 120, 150, 180, 210, 250, 300, 350, 400, 460, 520, 570, 630),
    13: (140, 180, 220, 270, 330, 390, 460, 540, 630, 720, 810, 890, 970), 14: (250, 300, 360, 430, 520, 620, 740, 870, 1000, 1150, 1300, 1400, 1550),
    15: (400, 480, 580, 700, 840, 1000, 1200, 1400, 1600, 1850, 2100, 2300, 2500),
    16: (600, 750, 900, 1100, 1300, 1600, 1900, 2200, 2500, 2900, 3200, 3600, 4000),
}
# the finer steps the letters change at
FINE = (3, 6, 10, 14, 18, 24, 30, 40, 50, 65, 80, 100, 120, 140, 160, 180, 200, 225, 250, 280, 315, 355, 400, 450, 500)


def _row(*values):
    """One value per step of STEPS, spread over the finer steps."""
    spread = (1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 2, 2, 2)
    return tuple(value for value, times in zip(values, spread) for _ in range(times))


# the deviation nearest the nominal size, micrometres. a to h: the upper one of a shaft is minus this; k to z: the lower one is plus this.
LOOSE = {
    'a': (270, 270, 280, 290, 290, 300, 300, 310, 320, 340, 360, 380, 410, 460, 520, 580, 660, 740, 820, 920, 1050, 1200, 1350, 1500, 1650),
    'b': (140, 140, 150, 150, 150, 160, 160, 170, 180, 190, 200, 220, 240, 260, 280, 310, 340, 380, 420, 480, 540, 600, 680, 760, 840),
    'c': (60, 70, 80, 95, 95, 110, 110, 120, 130, 140, 150, 170, 180, 200, 210, 230, 240, 260, 280, 300, 330, 360, 400, 440, 480),
    'd': _row(20, 30, 40, 50, 65, 80, 100, 120, 145, 170, 190, 210, 230), 'e': _row(14, 20, 25, 32, 40, 50, 60, 72, 85, 100, 110, 125, 135),
    'f': _row(6, 10, 13, 16, 20, 25, 30, 36, 43, 50, 56, 62, 68), 'g': _row(2, 4, 5, 6, 7, 9, 10, 12, 14, 15, 17, 18, 20), 'h': _row(*[0] * 13),
}
TIGHT = {
    'k': _row(0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5), 'm': _row(2, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23), 'n': _row(4, 8, 10, 12, 15, 17, 20, 23, 27, 31, 34, 37, 40),
    'p': _row(6, 12, 15, 18, 22, 26, 32, 37, 43, 50, 56, 62, 68),
    'r': (10, 15, 19, 23, 23, 28, 28, 34, 34, 41, 43, 51, 54, 63, 65, 68, 77, 80, 84, 94, 98, 108, 114, 126, 132),
    's': (14, 19, 23, 28, 28, 35, 35, 43, 43, 53, 59, 71, 79, 92, 100, 108, 122, 130, 140, 158, 170, 190, 208, 232, 252),
    't': (None, None, None, None, None, None, 41, 48, 54, 66, 75, 91, 104, 122, 134, 146, 166, 180, 196, 218, 240, 268, 294, 330, 360),
    'u': (18, 23, 28, 33, 33, 41, 48, 60, 70, 87, 102, 124, 144, 170, 190, 210, 236, 258, 284, 315, 350, 390, 435, 490, 540),
    'x': (20, 28, 34, 40, 45, 54, 64, 80, 97, 122, 146, 178, 210, 248, 280, 310, 350, 385, 425, 475, 525, 590, 660, 740, 820),
    'z': (26, 35, 42, 50, 60, 73, 88, 112, 136, 172, 210, 258, 310, 365, 415, 465, 520, 575, 640, 710, 790, 900, 1000, 1100, 1250),
}
J_SHAFT = {5: _row(2, 2, 2, 3, 4, 5, 7, 9, 11, 13, 16, 18, 20), 6: _row(2, 2, 2, 3, 4, 5, 7, 9, 11, 13, 16, 18, 20), 7: _row(4, 4, 5, 6, 8, 10, 12, 15, 18, 21, 26, 28, 32)}      # lower, minus
J_HOLE = {6: _row(2, 5, 5, 6, 8, 10, 13, 16, 18, 22, 25, 29, 33), 7: _row(4, 6, 8, 10, 12, 14, 18, 22, 26, 30, 36, 39, 43), 8: _row(6, 10, 12, 15, 20, 24, 28, 34, 41, 47, 55, 60, 66)}      # upper, plus
CLASS = re.compile(r'^\s*(JS|js|[A-Za-z])\s?(\d{1,2})\s*$')
LETTERS = 'a b c d e f g h js j k m n p r s t u x z'


def _step(table, mm):
    return next(index for index, top in enumerate(table) if mm <= top + 1e-9)


def iso_286(name: str, size_m: float) -> tuple[float, float]:
    """The lower and upper deviation (metres) of a size by its ISO 286 class: 'H7' of a 25 mm hole is (0, 0.000021), 'g6' of a 25 mm shaft (-0.00002, -0.000007)."""
    found = CLASS.match(str(name or ''))
    if not found:
        raise ValueError(f"'{name}' is no ISO 286 class. Write a letter and a number: H7 for a hole, g6 for a shaft.")
    letter, grade, mm = found[1], int(found[2]), abs(float(size_m)) * 1000
    hole, low = letter[0].isupper(), letter.lower()
    if grade not in GRADES:
        raise ValueError(f'{letter}{grade}: the grade is 1 to 16.')
    if low not in LETTERS.split():
        raise ValueError(f'{letter}{grade}: the letter is one of {LETTERS} (capital letters for a hole).')
    if not 0 < mm <= 500:
        raise ValueError(f'{letter}{grade}: the fit table covers sizes above 0 and up to 500 mm, not {mm:g} mm. Type the two deviations instead.')
    coarse, fine = _step(STEPS, mm), _step(FINE, mm)
    width = GRADES[grade][coarse]
    if low == 'js':
        pair = (-width / 2, width / 2)
    elif low == 'j':
        table = J_HOLE if hole else J_SHAFT
        if grade not in table:
            raise ValueError(f'{letter}{grade}: class {letter} goes with grade {", ".join(map(str, table))}. Use {"JS" if hole else "js"}{grade}.')
        pair = (table[grade][fine] - width, table[grade][fine]) if hole else (-table[grade][fine], width - table[grade][fine])
    elif low in LOOSE:
        if low in 'ab' and mm <= 1:
            raise ValueError(f'{letter}{grade}: class {letter} is not used for sizes up to 1 mm.')
        near = LOOSE[low][fine]
        pair = (near, near + width) if hole else (-near - width, -near)
    else:
        near = TIGHT[low][fine]
        if near is None:
            raise ValueError(f'{letter}{grade}: class {letter} starts above 24 mm. Use {"U" if hole else "u"}{grade} for {mm:g} mm.')
        if hole:
            # a hole has the shaft's deviation with the sign turned, plus the difference of two grades for the fine ones (ISO 286-1, 4.3.2.5)
            delta = width - GRADES[grade - 1][coarse] if coarse > 0 and 3 <= grade <= (8 if low in 'kmn' else 7) else 0
            if low == 'k' and grade > 8 and coarse > 0:
                raise ValueError(f'{letter}{grade}: class K goes with grades up to 8.')
            top = 0 if low == 'n' and grade > 8 and coarse > 0 else delta - near
            if low == 'm' and grade == 6 and 250 < mm <= 315:
                top = -9      # the one exception the standard names
            pair = (top - width, top)
        else:
            near = near if low != 'k' or 4 <= grade <= 7 else 0
            pair = (near, near + width)
    return pair[0] / 1e6, pair[1] / 1e6


# ISO 2768-1, sizes without a tolerance of their own: (up to mm) -> plus or minus mm, for fine, medium, coarse, very coarse. None: the standard gives none.
GENERAL = ((0.5, 3, (0.05, 0.1, 0.2, None)), (3, 6, (0.05, 0.1, 0.3, 0.5)), (6, 30, (0.1, 0.2, 0.5, 1.0)), (30, 120, (0.15, 0.3, 0.8, 1.5)), (120, 400, (0.2, 0.5, 1.2, 2.5)),
           (400, 1000, (0.3, 0.8, 2.0, 4.0)), (1000, 2000, (0.5, 1.2, 3.0, 6.0)), (2000, 4000, (None, 2.0, 4.0, 8.0)))
GENERAL_ANGLE = ((10, (1.0, 1.0, 1.5, 3.0)), (50, (0.5, 0.5, 1.0, 2.0)), (120, (1 / 3, 1 / 3, 0.5, 1.0)), (400, (1 / 6, 1 / 6, 0.25, 0.5)), (math.inf, (1 / 12, 1 / 12, 1 / 6, 1 / 3)))
GENERAL_CLASSES = {'f': 0, 'm': 1, 'c': 2, 'v': 3}


def iso_2768(size_m: float, grade: str) -> float:
    """The general tolerance (plus or minus, metres) of a length by ISO 2768-1 class f, m, c or v."""
    if grade not in GENERAL_CLASSES:
        raise ValueError('The ISO 2768 class is f, m, c or v.')
    mm = abs(size_m) * 1000
    for over, upto, row in GENERAL:
        if (over < mm or over == mm == 0.5) and mm <= upto + 1e-9 and row[GENERAL_CLASSES[grade]] is not None:
            return row[GENERAL_CLASSES[grade]] / 1000
    raise ValueError(f'ISO 2768-{grade} gives no tolerance for {mm:g} mm: type one.')


def iso_2768_angle(shorter_side_m: float, grade: str) -> float:
    """The general tolerance (plus or minus, radians) of an angle, by the length of its shorter side."""
    if grade not in GENERAL_CLASSES:
        raise ValueError('The ISO 2768 class is f, m, c or v.')
    return math.radians(next(row for upto, row in GENERAL_ANGLE if abs(shorter_side_m) * 1000 <= upto + 1e-9)[GENERAL_CLASSES[grade]])


UNITS = {'': 1e-3, 'mm': 1e-3, 'cm': 1e-2, 'm': 1.0, 'um': 1e-6, 'µm': 1e-6, 'μm': 1e-6, 'in': 0.0254, 'ft': 0.3048}
_NUMBER = r'(\d+(?:[.,]\d+)?|[.,]\d+)\s*(mm|cm|m|um|µm|μm|in|ft|deg|°)?'
BOTH = re.compile(rf'^\s*(?:±|\+\s*/?\s*-)?\s*{_NUMBER}\s*$')
TWO = re.compile(rf'^\s*([+-]?)\s*{_NUMBER}\s*(?:/|,\s|\s)\s*([+-]?)\s*{_NUMBER}\s*$')
LIMITS = re.compile(rf'^\s*{_NUMBER}\s*(?:\.\.|–|\bto\b)\s*{_NUMBER}\s*$')
WORDS = {'basic': 'basic', 'theoretical': 'basic', 'min': 'min', 'minimum': 'min', 'max': 'max', 'maximum': 'max'}
HELP = 'Write it as H7 or g6, +/-0.1, +0.2 -0.1, 59.9..60.1, min, max or basic.'


def _amount(number, unit, angle):
    value = float(number.replace(',', '.'))
    if unit in ('deg', '°') and not angle:
        raise ValueError('A length takes a tolerance in mm, not in degrees.')
    if angle and unit not in (None, '', 'deg', '°'):
        raise ValueError('An angle takes a tolerance in degrees.')
    return math.radians(value) if angle else value * UNITS[unit or '']


def read(text: str, size: float | None = None, angle: bool = False) -> dict | None:
    """A tolerance text as {'kind', 'text', 'lower', 'upper'}: deviations in metres (radians for an angle), None for an open side. `size` is the nominal size in
    metres (radians): a fit and two limits need it. None for an empty text; ValueError, in plain words, for one that cannot be read or cannot be right."""
    raw = re.sub(r'\s+', ' ', str(text or '')).strip()
    if not raw:
        return None
    word = WORDS.get(raw.lower())
    if word:
        return {'kind': word, 'text': word, 'lower': 0.0 if word in ('min', 'basic') else None, 'upper': 0.0 if word in ('max', 'basic') else None}
    if CLASS.match(raw):
        if angle:
            raise ValueError('An angle has no ISO 286 fit. Write +/-0.5 or +1 -0.5.')
        if size is None:
            iso_286(raw, 0.02)
            return {'kind': 'fit', 'text': raw.replace(' ', ''), 'lower': None, 'upper': None}
        lower, upper = iso_286(raw, size)
        return {'kind': 'fit', 'text': raw.replace(' ', ''), 'lower': lower, 'upper': upper}
    found = LIMITS.match(raw)
    if found:
        first, last = _amount(found[1], found[2] or found[4], angle), _amount(found[3], found[4] or found[2], angle)
        if first > last:
            raise ValueError(f'{raw}: the first limit is the smallest size, so it cannot be above the second.')
        if size is not None and not first - 1e-9 <= size <= last + 1e-9:
            raise ValueError(f'{raw}: the size itself ({math.degrees(size) if angle else size * 1000:g}) is not between these limits.')
        return {'kind': 'limits', 'text': raw, 'lower': None if size is None else first - size, 'upper': None if size is None else last - size, 'smallest': first, 'largest': last}
    found = BOTH.match(raw)
    if found:
        each = _amount(found[1], found[2], angle)
        if not each > 0:
            raise ValueError('A tolerance of zero cannot be made. Write basic for a theoretically exact size.')
        return {'kind': 'symmetric', 'text': f'±{found[1].replace(",", ".")}{_unit(found[2])}', 'lower': -each, 'upper': each}
    found = TWO.match(raw)
    if found:
        a, b = _amount(found[2], found[3] or found[6], angle), _amount(found[5], found[6] or found[3], angle)
        if (not found[1] and a) or (not found[4] and b):
            raise ValueError(f'{raw}: write + or - before each deviation, such as +0.2 -0.1.')
        a, b = -a if found[1] == '-' else a, -b if found[4] == '-' else b
        lower, upper = min(a, b), max(a, b)
        if lower == upper:
            raise ValueError(f'{raw}: the two deviations are the same, so there is no room for any error.')
        shown = {a: f'{found[1] if a else ""}{found[2].replace(",", ".")}{_unit(found[3])}', b: f'{found[4] if b else ""}{found[5].replace(",", ".")}{_unit(found[6])}'}
        return {'kind': 'deviations', 'text': f'{shown[upper]} {shown[lower]}', 'lower': lower, 'upper': upper}
    raise ValueError(f"'{raw}' is no tolerance MT can read. {HELP}")


def _unit(unit):
    return f' {unit}' if unit and unit not in ('mm', 'deg', '°') else ''


def bounds(found: dict | None, size: float) -> tuple[float, float]:
    """The smallest and largest size (metres) a read tolerance allows; min and max leave one side open (infinite)."""
    if not found:
        return size, size
    if found['kind'] == 'limits':
        return found['smallest'], found['largest']
    return (-math.inf if found['lower'] is None else size + found['lower']), (math.inf if found['upper'] is None else size + found['upper'])


def play(hole: str, shaft: str, size_m: float) -> dict:
    """How a hole and a shaft of one nominal size go together (audit DM-098): the least and the greatest play (metres; below zero it is a press), and the kind."""
    inner, outer = read(hole, size_m), read(shaft, size_m)
    if not inner or not outer:
        raise ValueError('Give a class or a tolerance for both the hole and the shaft.')
    if inner['kind'] == 'fit' and not inner['text'][0].isupper():
        raise ValueError(f"{inner['text']} is a shaft class. A hole takes a capital letter, such as {inner['text'].capitalize()}.")
    if outer['kind'] == 'fit' and outer['text'][0].isupper():
        raise ValueError(f"{outer['text']} is a hole class. A shaft takes a small letter, such as {outer['text'].lower()}.")
    (hole_low, hole_high), (shaft_low, shaft_high) = bounds(inner, size_m), bounds(outer, size_m)
    if not all(map(math.isfinite, (hole_low, hole_high, shaft_low, shaft_high))):
        raise ValueError('Min and max leave one side open, so the play has no limit. Give both deviations.')
    least, greatest = hole_low - shaft_high, hole_high - shaft_low
    kind = 'clearance' if least >= -1e-12 else 'press' if greatest <= 1e-12 else 'transition'
    words = {'clearance': 'always turns or slides', 'press': 'always has to be pressed in', 'transition': 'may be loose or tight'}[kind]
    return {'hole_m': [hole_low, hole_high], 'shaft_m': [shaft_low, shaft_high], 'least_m': least, 'greatest_m': greatest, 'kind': kind, 'words': words}
