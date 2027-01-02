"""A calculator for the agents (the user, 2026-12-17: "like an advanced Casio"): sums with units, named steps, an unknown solved for.

    calc.evaluate   named steps, each a sum with units: ["r = 50 mm / 2", "area = pi * r^2", "mass = area * 8 mm * 7850 kg/m3 -> g"]
    calc.solve      the value of one unknown that makes an equation hold, looked for between two limits

Language models slip on arithmetic and on units, so both are done here, by rule. Nothing is guessed: adding a length to a mass, a size without
a unit, or a name nobody gave is refused with what to write instead. No code is run: the text is read by the small parser below.

The maths functions are those of the MT language (mt_math), so a sum here and the same formula in a model agree. When a draft is open its
parameters can be used by name, and a step that uses one comes back with the `formula` to write into the model: a pasted number would stop
following the parameter. The formula is offered only after it was added to a copy of the draft and gave the same value.

The shapes below (cylinder_volume and the like) are plain geometry. Strength, gears and other engineering rules stay in the library's classes,
where a person sees the formula with its source.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from mtstudio.harness.tools import Param, Tool, ToolError, register, result, source
from mtstudio.language import mt_math

TOOLS = ['calc.evaluate', 'calc.solve']      # what the agents' tool lists add
MAX_STEPS, MAX_CHARS, MAX_DEPTH, MAX_ROOTS, SCAN = 60, 400, 40, 8, 400

# A dimension is the exponents of (length, mass, time, current, temperature, angle). Values are held in SI, an angle in radians.
NONE, LENGTH, ANGLE = (0,) * 6, (1, 0, 0, 0, 0, 0), (0, 0, 0, 0, 0, 1)
_FORCE, _PRESSURE, _ENERGY, _POWER = (1, 1, -2, 0, 0, 0), (-1, 1, -2, 0, 0, 0), (2, 1, -2, 0, 0, 0), (2, 1, -3, 0, 0, 0)
UNITS = {
    'm': (1.0, LENGTH), 'mm': (1e-3, LENGTH), 'cm': (1e-2, LENGTH), 'km': (1e3, LENGTH), 'um': (1e-6, LENGTH), 'in': (0.0254, LENGTH), 'ft': (0.3048, LENGTH),
    'm2': (1.0, (2, 0, 0, 0, 0, 0)), 'cm2': (1e-4, (2, 0, 0, 0, 0, 0)), 'mm2': (1e-6, (2, 0, 0, 0, 0, 0)),
    'm3': (1.0, (3, 0, 0, 0, 0, 0)), 'cm3': (1e-6, (3, 0, 0, 0, 0, 0)), 'mm3': (1e-9, (3, 0, 0, 0, 0, 0)), 'L': (1e-3, (3, 0, 0, 0, 0, 0)), 'l': (1e-3, (3, 0, 0, 0, 0, 0)),
    'm4': (1.0, (4, 0, 0, 0, 0, 0)), 'cm4': (1e-8, (4, 0, 0, 0, 0, 0)), 'mm4': (1e-12, (4, 0, 0, 0, 0, 0)),
    'kg': (1.0, (0, 1, 0, 0, 0, 0)), 'g': (1e-3, (0, 1, 0, 0, 0, 0)), 't': (1e3, (0, 1, 0, 0, 0, 0)), 'lb': (0.45359237, (0, 1, 0, 0, 0, 0)),
    's': (1.0, (0, 0, 1, 0, 0, 0)), 's2': (1.0, (0, 0, 2, 0, 0, 0)), 'ms': (1e-3, (0, 0, 1, 0, 0, 0)), 'min': (60.0, (0, 0, 1, 0, 0, 0)), 'h': (3600.0, (0, 0, 1, 0, 0, 0)),
    'deg': (math.pi / 180, ANGLE), 'rad': (1.0, ANGLE), 'rev': (math.tau, ANGLE), 'rpm': (math.tau / 60, (0, 0, -1, 0, 0, 1)), 'Hz': (1.0, (0, 0, -1, 0, 0, 0)),
    'N': (1.0, _FORCE), 'kN': (1e3, _FORCE), 'MN': (1e6, _FORCE), 'Nm': (1.0, _ENERGY), 'kNm': (1e3, _ENERGY), 'Nmm': (1e-3, _ENERGY),
    'Pa': (1.0, _PRESSURE), 'kPa': (1e3, _PRESSURE), 'MPa': (1e6, _PRESSURE), 'GPa': (1e9, _PRESSURE), 'bar': (1e5, _PRESSURE), 'psi': (6894.757293168, _PRESSURE),
    'J': (1.0, _ENERGY), 'kJ': (1e3, _ENERGY), 'MJ': (1e6, _ENERGY), 'W': (1.0, _POWER), 'kW': (1e3, _POWER), 'MW': (1e6, _POWER),
    'A': (1.0, (0, 0, 0, 1, 0, 0)), 'mA': (1e-3, (0, 0, 0, 1, 0, 0)), 'V': (1.0, (2, 1, -3, -1, 0, 0)), 'ohm': (1.0, (2, 1, -3, -2, 0, 0)),
    'K': (1.0, (0, 0, 0, 0, 1, 0)), '%': (0.01, NONE),
}
LOOSE = {'t', 'h', 'l', 'L', 'g', 's', 'm', 'A', 'V', 'K', 'N', 'J', 'W'}      # one letter: after a division they may as well be a size nobody gave
SHOWN = {LENGTH: 'mm', (2, 0, 0, 0, 0, 0): 'mm2', (3, 0, 0, 0, 0, 0): 'mm3', (4, 0, 0, 0, 0, 0): 'mm4', (0, 1, 0, 0, 0, 0): 'kg', (0, 0, 1, 0, 0, 0): 's', ANGLE: 'deg',
         (0, 0, -1, 0, 0, 1): 'rpm', (0, 0, -1, 0, 0, 0): 'Hz', _FORCE: 'N', _PRESSURE: 'MPa', _ENERGY: 'Nm', _POWER: 'W', (0, 1, -2, 0, 0, 0): 'N/mm', (-3, 1, 0, 0, 0, 0): 'kg/m3',
         (1, 0, -1, 0, 0, 0): 'm/s', (1, 0, -2, 0, 0, 0): 'm/s2', (0, 0, 0, 1, 0, 0): 'A', (2, 1, -3, -1, 0, 0): 'V', (2, 1, -3, -2, 0, 0): 'ohm', (0, 0, 0, 0, 1, 0): 'K'}
WORDS = {LENGTH: 'a length', (2, 0, 0, 0, 0, 0): 'an area', (3, 0, 0, 0, 0, 0): 'a volume', (0, 1, 0, 0, 0, 0): 'a mass', ANGLE: 'an angle', NONE: 'a plain number', _FORCE: 'a force',
         _PRESSURE: 'a pressure', _ENERGY: 'a torque or an energy', (0, 0, 1, 0, 0, 0): 'a time', (-3, 1, 0, 0, 0, 0): 'a density'}
NAMES_OF_DIMENSION = {NONE: 'scalar', LENGTH: 'length', ANGLE: 'angle', (2, 0, 0, 0, 0, 0): 'area', (3, 0, 0, 0, 0, 0): 'volume'}
DIMENSION_OF_NAME = {word: dimension for dimension, word in NAMES_OF_DIMENSION.items()}

# Plain geometry: name -> (what it takes, as dimensions, the dimension it gives, the sum, one line of help). Diameters, as drawings give them.
_L, _A = LENGTH, ANGLE
SHAPES = {
    'circle_area': ((_L,), (2, 0, 0, 0, 0, 0), lambda d: math.pi * d * d / 4, 'circle_area(diameter)'),
    'ring_area': ((_L, _L), (2, 0, 0, 0, 0, 0), lambda o, i: math.pi * (o * o - i * i) / 4, 'ring_area(outer diameter, inner diameter)'),
    'cylinder_volume': ((_L, _L), (3, 0, 0, 0, 0, 0), lambda d, h: math.pi * d * d / 4 * h, 'cylinder_volume(diameter, height)'),
    'tube_volume': ((_L, _L, _L), (3, 0, 0, 0, 0, 0), lambda o, i, h: math.pi * (o * o - i * i) / 4 * h, 'tube_volume(outer diameter, inner diameter, length)'),
    'cone_volume': ((_L, _L, _L), (3, 0, 0, 0, 0, 0), lambda a, b, h: math.pi * h / 12 * (a * a + a * b + b * b), 'cone_volume(bottom diameter, top diameter, height)'),
    'sphere_volume': ((_L,), (3, 0, 0, 0, 0, 0), lambda d: math.pi * d ** 3 / 6, 'sphere_volume(diameter)'),
    'polygon_area': ((NONE, _L), (2, 0, 0, 0, 0, 0), lambda n, f: n * f * f / 4 * math.tan(math.pi / n), 'polygon_area(sides, across flats)'),
    'arc_length': ((_L, _A), _L, lambda r, a: r * a, 'arc_length(radius, angle)'),
    'chord': ((_L, _A), _L, lambda r, a: 2 * r * math.sin(a / 2), 'chord(radius, angle): the straight distance between the ends of an arc; holes on a bolt circle are chord(radius, 360 deg / count) apart'),
    'arc_height': ((_L, _L), _L, lambda r, c: r - math.sqrt(r * r - c * c / 4), 'arc_height(radius, chord): how far an arc rises above its chord'),
    'arc_radius': ((_L, _L), _L, lambda c, h: (c * c / 4 + h * h) / (2 * h), 'arc_radius(chord, height)'),
    'tangent_length': ((_L, _L), _L, lambda distance, r: math.sqrt(distance * distance - r * r), 'tangent_length(distance to the centre, radius): from a point to where its tangent touches the circle'),
    'fillet_setback': ((_L, _A), _L, lambda r, a: r / math.tan(a / 2), 'fillet_setback(radius, corner angle): from the corner to where the fillet starts'),
    'triangle_side': ((_L, _L, _A), _L, lambda a, b, c: math.sqrt(max(0.0, a * a + b * b - 2 * a * b * math.cos(c))), 'triangle_side(a, b, angle between them): the third side'),
    'triangle_angle': ((_L, _L, _L), _A, lambda a, b, c: math.acos((a * a + b * b - c * c) / (2 * a * b)), 'triangle_angle(a, b, c): the angle opposite c, from three sides'),
    'triangle_area': ((_L, _L, _L), (2, 0, 0, 0, 0, 0), lambda a, b, c: math.sqrt((a + b + c) * (b + c - a) * (a + c - b) * (a + b - c)) / 4, 'triangle_area(a, b, c): from three sides'),
}
SHAPE_HELP = '; '.join(row[3] for row in SHAPES.values())


@dataclass(frozen=True)
class Value:
    si: float
    dim: tuple = NONE


class CalcError(ValueError):
    def __init__(self, message, hint=''):
        super().__init__(message)
        self.hint = hint


# ---- reading the text -------------------------------------------------------------------------------------------------------------
TOKEN = re.compile(r'\s*(?:(?P<number>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)|(?P<name>[A-Za-z_][\w]*(?:\.[A-Za-z_]\w*)*)|(?P<sign>\*\*|[-+*/^(),%]))')
TIDY = str.maketrans({'×': '*', '·': '*', '⋅': '*', '÷': '/', '−': '-', '–': '-', 'π': 'pi', 'µ': 'u', 'μ': 'u', '²': '2', '³': '3'})
NAME = re.compile(r'[A-Za-z_]\w*$')


def _tokens(text: str) -> list:
    text = text.replace('°', ' deg').replace('Ω', ' ohm').translate(TIDY)
    out, at = [], 0
    while text[at:].strip():
        found = TOKEN.match(text, at)
        if not found:
            raise CalcError(f'"{text[at:].strip()[:12]}" cannot be read in a sum.', 'Use numbers with units, names of earlier steps, + - * / ^, brackets and functions.')
        kind = found.lastgroup
        out.append((kind, found[kind]))
        at = found.end()
    return out


class Reader:
    """Text -> a tree of ('number', value, unit text), ('name', n), ('call', n, args), ('neg', x) and ('+', a, b) and so on.

    A unit belongs to the number before it, all of it: 7850 kg/m3 is one value, so V / 7850 kg/m3 divides by the density."""

    def __init__(self, text: str, names=()):
        self.tokens, self.at, self.depth, self.names = _tokens(text), 0, 0, names
        self.mixed = set()      # names read as the step in a place where the unit was possible: 5 kg/m with a step m
        if not self.tokens:
            raise CalcError('There is no sum to work out.')

    def peek(self, ahead=0):
        return self.tokens[self.at + ahead] if self.at + ahead < len(self.tokens) else (None, '')

    def take(self, sign=None):
        kind, text = self.peek()
        if sign and text != sign:
            raise CalcError(f'Expected "{sign}"' + (f' before "{text}".' if text else ' at the end.'))
        self.at += 1
        return kind, text

    def all(self):
        tree = self.sum()
        if self.peek()[0]:
            before, text = self.tokens[self.at - 1], self.peek()[1]
            raise CalcError(f'"{before[1]} {text}" has no sign between them.', f'Write {before[1]} * {text} to multiply.')
        return tree

    def sum(self):
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise CalcError('Too many brackets inside each other.', 'Split it into steps.')
        left = self.product()
        while self.peek()[1] in ('+', '-'):
            left = (self.take()[1], left, self.product())
        self.depth -= 1
        return left

    def product(self):
        left = self.signed()
        while self.peek()[1] in ('*', '/'):
            left = (self.take()[1], left, self.signed())
        return left

    def signed(self):
        minus = False
        while self.peek()[1] in ('-', '+'):
            minus ^= self.take()[1] == '-'
        tree = self.power()
        return ('neg', tree) if minus else tree

    def power(self):
        base = self.atom()
        if self.peek()[1] in ('^', '**'):
            self.take()
            self.depth += 1
            if self.depth > MAX_DEPTH:
                raise CalcError('Too many powers on top of each other.')
            exponent = self.signed()
            self.depth -= 1
            return ('^', base, exponent)
        return base

    def atom(self):
        kind, text = self.take()
        if kind == 'number':
            return ('number', float(text), self.unit())
        if text == '(':
            tree = self.sum()
            self.take(')')
            return tree
        if kind == 'name':
            if self.peek()[1] != '(':
                return ('name', text)
            self.take('(')
            rows = []
            if self.peek()[1] != ')':
                rows.append(self.sum())
                while self.peek()[1] == ',':
                    self.take()
                    rows.append(self.sum())
            self.take(')')
            return ('call', text, rows)
        raise CalcError(f'A number or a name is missing before "{text}".' if text else 'The sum stops too early.')

    def _unit_here(self, ahead, first):
        kind, text = self.peek(ahead)
        if text == '%':
            return first
        # after the first unit a name the steps gave wins: in "5 kg/m" with a step m, m is that step
        if kind != 'name' or text not in UNITS or self.peek(ahead + 1)[1] == '(':
            return False
        if not first and text in self.names:
            self.mixed |= {text} & {'m', 's', 'K', 'm2', 'm3', 's2'}      # what units are divided by; 60 mm / t is plainly the step
            return False
        return True

    def unit(self):
        """The unit after a number, as [(unit, exponent), ...]: kg/m3, N*m, N/mm^2. `1/K` and `12e-6 /K` are read too."""
        out, sign = [], 1
        if not self._unit_here(0, True):
            kind, text = self.peek(1)
            if not (self.peek()[1] == '/' and kind == 'name' and text in UNITS and text not in self.names and self.peek(2)[1] != '(' and text not in LOOSE - {'K', 's'}):
                return out
            self.take()
            sign = -1
        while True:
            name, power = self.take()[1], 1
            if self.peek()[1] in ('^', '**') and self.peek(1)[0] == 'number' and self.peek(1)[1].isdigit():
                self.take()
                power = int(self.take()[1])
            out.append((name, sign * power))
            if self.peek()[1] in ('*', '/') and self._unit_here(1, False):
                sign = 1 if self.take()[1] == '*' else -1
                continue
            return out


# ---- working it out ---------------------------------------------------------------------------------------------------------------
def _unit_value(parts) -> Value:
    si, dim = 1.0, NONE
    for name, power in parts:
        if abs(power) > 12:
            raise CalcError(f'{name}^{power} is not a unit.')
        factor, own = UNITS[name]
        si, dim = si * factor ** power, tuple(a + b * power for a, b in zip(dim, own))
    return Value(si, dim)


def _unit_words(parts) -> str:
    out = ''
    for name, power in parts:
        out += ('/' if power < 0 else '*' if out else '') if out or power > 0 else '1/'
        out += name + (f'^{abs(power)}' if abs(power) != 1 else '')
    return out


def _plain(dim) -> tuple:
    """An angle is a number in a sum with other units: a radius times an angle is a length, a torque times a speed is a power."""
    return (*dim[:5], 0) if any(dim[:5]) else dim


def same(a, b) -> bool:
    if a == b:
        return True
    turning = {(0, 0, -1, 0, 0, 1), (0, 0, -1, 0, 0, 0)}      # rpm against Hz: once a second is 60 rpm, not 1 rad/s, so it is never guessed
    return _plain(a) == _plain(b) and not {a, b} <= turning


def words(dim) -> str:
    return WORDS.get(dim) or WORDS.get(_plain(dim)) or f'a value in {shown_unit(dim)}'


def shown_unit(dim) -> str:
    found = SHOWN.get(dim) or SHOWN.get(_plain(dim))
    if found or dim == NONE:
        return found or ''
    over = [name + (f'{p:g}' if p != 1 else '') for name, p in zip(('m', 'kg', 's', 'A', 'K', 'rad'), _plain(dim)) if p > 0]
    under = [name + (f'{-p:g}' if p != -1 else '') for name, p in zip(('m', 'kg', 's', 'A', 'K', 'rad'), _plain(dim)) if p < 0]
    return ' '.join(over or ['1']) + ('/' + '/'.join(under) if under else '')


def _finite(value: Value) -> Value:
    if not math.isfinite(value.si):
        raise CalcError('The result is too large to hold.')
    return value


def _call(name, values) -> Value:
    dims = [value.dim for value in values]
    if name in SHAPES:
        wanted, gives, work, form = SHAPES[name]
        if len(values) != len(wanted) or not all(same(dim, want) for dim, want in zip(dims, wanted)):
            raise CalcError(f'{name} does not take {" and ".join(words(dim) for dim in dims) or "nothing"}.', form)
        if any(value.si < 0 for value in values):
            raise CalcError(f'{name} takes sizes of zero or more.', form)
        try:
            return Value(work(*(value.si for value in values)), gives)
        except (ValueError, ZeroDivisionError, OverflowError):
            raise CalcError(f'{name}: no such shape exists with these sizes.', form) from None
    if name == 'sqrt' and len(values) == 1 and values[0].dim not in NAMES_OF_DIMENSION:
        return _power(values[0], 0.5)
    if name in {'abs', 'min', 'max', 'hypot'} and len(values) >= (1 if name == 'abs' else 2) and all(same(dims[0], dim) for dim in dims):      # any unit, not only those of a model
        return Value(mt_math.apply(name, [value.si for value in values]), dims[0])
    if name not in mt_math.NAMES:
        raise CalcError(f'There is no function {name}.', 'Functions: ' + ', '.join(sorted(mt_math.NAMES)) + '. Shapes: ' + ', '.join(SHAPES))
    given = [NAMES_OF_DIMENSION.get(dim) for dim in dims]
    gives = mt_math.result_dimension(name, given)
    if gives is None:
        raise CalcError(mt_math.explain(name, given) + '.', f'You gave {" and ".join(words(dim) for dim in dims) or "nothing"}.')
    try:
        if name in mt_math.CONVERT:
            return Value(mt_math.convert(name, values[0].si, given[0]))
        return Value(float(mt_math.apply(name, [value.si for value in values])), DIMENSION_OF_NAME[gives])
    except ValueError as error:
        raise CalcError(f'{error}.') from None


def _power(base: Value, exponent: float) -> Value:
    dim = tuple(round(p * exponent, 9) for p in base.dim)
    if base.dim != NONE and any(abs(p - round(p)) > 1e-9 for p in dim):
        raise CalcError(f'The power {exponent:g} of {words(base.dim)} has no unit.')
    if abs(exponent) > 1000:
        raise CalcError('That power is too large.')
    try:
        si = base.si ** exponent
    except (OverflowError, ZeroDivisionError):
        raise CalcError('That power cannot be worked out.') from None
    if isinstance(si, complex):
        raise CalcError('A root of a negative number has no real value.')
    return Value(si, tuple(int(round(p)) for p in dim))


def evaluate(tree, names: dict) -> Value:
    kind = tree[0]
    if kind == 'number':
        unit = _unit_value(tree[2])
        return _finite(Value(tree[1] * unit.si, unit.dim))
    if kind == 'name':
        if tree[1] in names:
            return names[tree[1]]
        if tree[1] in mt_math.CONSTANTS:
            return Value(mt_math.CONSTANTS[tree[1]])
        raise CalcError(f'{tree[1]} has no value yet.', (f'For the unit, put a number before it: 1 {tree[1]}. ' if tree[1] in UNITS else '')
                        + 'Names given so far: ' + (', '.join(list(names)[:30]) or 'none') + '. A name from an earlier calc call is not kept: give its step again in this call.')
    if kind == 'neg':
        value = evaluate(tree[1], names)
        return Value(-value.si, value.dim)
    if kind == 'call':
        return _finite(_call(tree[1], [evaluate(row, names) for row in tree[2]]))
    a, b = evaluate(tree[1], names), evaluate(tree[2], names)
    if kind in '+-':
        if not same(a.dim, b.dim):
            bare = NONE in (a.dim, b.dim)
            raise CalcError(f'{words(a.dim)} and {words(b.dim)} cannot be {"added" if kind == "+" else "subtracted"}.'.capitalize(),
                            'Give the plain number its unit, such as 5 mm.' if bare else 'Check the units: a factor is missing or one of them is the wrong value.')
        return _finite(Value(a.si + b.si if kind == '+' else a.si - b.si, a.dim))
    if kind == '*':
        return _finite(Value(a.si * b.si, tuple(x + y for x, y in zip(a.dim, b.dim))))
    if kind == '/':
        if b.si == 0:
            raise CalcError('Division by zero.')
        return _finite(Value(a.si / b.si, tuple(x - y for x, y in zip(a.dim, b.dim))))
    if b.dim != NONE:
        raise CalcError(f'A power is a plain number, and this is {words(b.dim)}.')
    return _finite(_power(a, b.si))


# ---- steps ------------------------------------------------------------------------------------------------------------------------
def _split(text: str) -> tuple[str, str, str]:
    """'name = sum -> unit' -> (name, sum, unit); the name and the unit may be left out."""
    body, _, unit = text.partition('->')
    name, equals, sum_ = body.partition('=')
    if not equals:
        return '', body.strip(), unit.strip()
    name = name.strip()
    if not NAME.match(name):
        raise CalcError(f'"{name}" cannot be a name.', 'One word: letters, digits and _, such as wall_area = ...')
    if name in mt_math.NAMES or name in SHAPES or name in mt_math.CONSTANTS:
        raise CalcError(f'{name} is already a function or a constant.', 'Choose another name.')
    if '=' in sum_:
        raise CalcError('A step has one = sign.', 'To find an unknown in an equation, use calc_solve.')
    return name, sum_.strip(), unit.strip()


def _read_unit(text: str):
    if not text:
        return None
    reader = Reader('1 ' + text)
    reader.take()
    parts = reader.unit()
    if not parts or reader.peek()[0]:
        raise CalcError(f'{text} is not a unit this calculator knows.', 'Units: ' + ' '.join(UNITS))
    return parts


def _number(value: float) -> float:
    return float(f'{value:.10g}') + 0.0


def write(value: Value, unit=None) -> dict:
    """{'value', 'unit', 'text'} in the unit asked for, or in the one drawings use (mm, deg, MPa, ...)."""
    if unit:
        wanted = _unit_value(unit)
        if not same(value.dim, wanted.dim):
            raise CalcError(f'This is {words(value.dim)}, so it cannot be given in {_unit_words(unit)}.',
                            'For a plain number that is an angle in radians, multiply by 1 rad first.' if value.dim == NONE and wanted.dim == ANGLE else '')
        number, label = _number(value.si / wanted.si), _unit_words(unit)
    else:
        label = shown_unit(value.dim)
        parts = _read_unit(label) if label in SHOWN.values() else []      # any other is written in SI units: factor 1
        number = _number(value.si / _unit_value(parts).si)
    return {'value': number, 'unit': label, 'text': f'{number:.10g} {label}'.strip()}


def run_steps(steps, known: dict) -> tuple[list, dict]:
    """Each step worked out in order. `known`: names that have a value before the first step. Raises CalcError naming the step."""
    rows, names = [], dict(known)
    for index, text in enumerate(steps, 1):
        try:
            if len(text) > MAX_CHARS:
                raise CalcError(f'The step is longer than {MAX_CHARS} characters.', 'Split it.')
            name, sum_, unit = _split(text)
            reader = Reader(sum_, names)
            tree = reader.all()
            value = evaluate(tree, names)
            row = {'_mixed': reader.mixed, 'name': name or f'result{index}', 'step': sum_, **write(value, _read_unit(unit))}
        except CalcError as error:
            raise CalcError(f'Step {index} ("{text[:80]}"): {error}', error.hint) from None
        rows.append({**row, '_tree': tree, '_value': value})
        if name:
            names[name] = value
    return rows, names


def _without_value(steps, known: dict) -> list[str]:
    """Every name the steps use before it has a value, in order: told together, not one per call."""
    have, missing = dict(known), []
    for text in steps:
        try:
            name, sum_, _unit = _split(text)
            leaves = _leaves(Reader(sum_, have).all())
        except CalcError:
            continue
        missing += sorted(leaf for leaf in leaves if leaf not in have and leaf not in mt_math.CONSTANTS and leaf not in missing)
        if name:
            have[name] = Value(1.0)
    return missing


def _given(steps) -> list[str]:
    rows = steps if isinstance(steps, (list, tuple)) else [steps]
    out = [part.strip() for row in rows for part in re.split(r'[;\n]', str(row or '')) if part.strip()]
    if not out:
        raise ToolError('Give at least one step.', hint='calc_evaluate(steps=["r = 50 mm / 2", "area = pi * r^2"])')
    if len(out) > MAX_STEPS:
        raise ToolError(f'At most {MAX_STEPS} steps in one call; this has {len(out)}.')
    return out


# ---- the open draft ---------------------------------------------------------------------------------------------------------------
def _draft_sizes(context) -> dict:
    """The parameters of the open draft as values, by their plain name and as inputs.x and parameters.x."""
    draft = context.state.get('draft')
    if draft is None or getattr(draft, 'kind', 'model') != 'model':
        return {}
    from mtstudio.studio.parameter_tools import worked
    out = {}
    for name, row in worked(draft.source).items():
        if row['unit'] in UNITS or not row['unit']:
            value = Value(row['si'], UNITS[row['unit']][1] if row['unit'] else NONE)
            out.update({name: value, f'inputs.{name}': value, f'parameters.{name}': value})
    return out


def _joined(tree, steps: dict):
    """The tree with the steps it uses put in, so only numbers and parameters are left."""
    if tree[0] == 'name':
        return steps.get(tree[1], tree)      # a kept step is joined already
    if tree[0] == 'number':
        return tree
    if tree[0] == 'call':
        return ('call', tree[1], [_joined(row, steps) for row in tree[2]])
    return (tree[0], *(_joined(side, steps) for side in tree[1:]))


def _mt(tree, sizes: dict) -> str:
    """A joined tree written as an MT expression of the draft's parameters. ValueError when MT cannot say it."""
    kind = tree[0]
    if kind == 'number':
        if len(tree[2]) > 1 or tree[2] and (tree[2][0][1] != 1 or tree[2][0][0] not in {'mm', 'cm', 'm', 'in', 'deg', 'rad'}):
            raise ValueError('MT has no such unit')
        return f'{tree[1]:.12g}' + (f' {tree[2][0][0]}' if tree[2] else '')
    if kind == 'name':
        return f'parameters.{tree[1].rpartition(".")[2]}' if tree[1] in sizes else tree[1]
    if kind == 'neg':
        return f'-({_mt(tree[1], sizes)})'
    if kind == 'call':
        if tree[1] in SHAPES:
            raise ValueError('a shape of this calculator, not of MT')
        return f'{tree[1]}({", ".join(_mt(row, sizes) for row in tree[2])})'
    if kind == '^':      # MT multiplies: a power of a size is written out
        times = int(tree[2][1]) if tree[2][0] == 'number' and not tree[2][2] and tree[2][1] in (2, 3, 4) else 0
        if not times:
            raise ValueError('a power MT does not write')
        base = _mt(tree[1], sizes)
        return ' * '.join([base if tree[1][0] in {'number', 'name', 'call'} else f'({base})'] * times)
    sides = []
    for side, last in ((tree[1], False), (tree[2], True)):
        loose = side[0] in {'+', '-', 'neg'} if kind in '*/' else last and (side[0] == 'neg' or kind == '-' and side[0] in {'+', '-'})
        sides.append(f'({_mt(side, sizes)})' if loose or last and kind in '*/' and side[0] in {'*', '/', '^'} else _mt(side, sizes))
    return f'{sides[0]} {kind} {sides[1]}'


def _formulas(context, rows, sizes) -> None:
    """Gives each step that follows a parameter of the draft its formula for the model, once a copy of the draft says the same value."""
    if not sizes:
        return
    from mtstudio.studio.parameter_tools import worked
    from mtstudio.studio.studio_commands import add_parameter
    draft, steps = context.state['draft'], {}
    for row in rows:
        value, named, tree = row['_value'], row['name'], _joined(row['_tree'], steps)
        uses = sorted({leaf.rpartition('.')[2] for leaf in _leaves(tree) if leaf in sizes})
        kind = {LENGTH: 'Length', ANGLE: 'Angle', NONE: 'Integer' if tree[0] == 'call' and tree[1] in mt_math.WHOLE else 'Real'}.get(value.dim)
        if uses and kind and tree[0] != 'name':
            probe = named if named not in sizes else f'{named}_calc'
            try:
                formula = _mt(tree, sizes)
                if len(formula) <= 4 * MAX_CHARS:
                    changed = add_parameter(context.root, draft.source, {'name': probe, 'type': kind, 'default': formula})[0]
                    held = worked(changed).get(probe)
                    if held and math.isclose(held['si'], value.si, rel_tol=1e-9, abs_tol=1e-12):
                        row.update(follows=uses, formula=formula, write_it={'command': 'parameter.add', 'params': {'name': probe, 'type': kind, 'default': formula}})
            except (ValueError, KeyError, RecursionError):
                pass      # the value still holds; MT cannot say this one as one formula
        steps[named] = tree


# ---- the tools --------------------------------------------------------------------------------------------------------------------
def _evaluate(context, steps):
    given, sizes = _given(steps), _draft_sizes(context)
    try:
        rows, _ = run_steps(given, sizes)
    except CalcError as error:
        missing = _without_value(given, sizes) if 'has no value yet' in str(error) else []
        raise ToolError(str(error), hint=(f'These need a value first: {", ".join(missing)}. ' if len(missing) > 1 else '') + error.hint) from error
    _formulas(context, rows, sizes)
    notes = []
    hidden = sorted({row['name'] for row in rows} & set(sizes))
    if hidden:
        notes.append(f'{", ".join(hidden)}: your step is used here, not the parameter of that name in the draft (write inputs.{hidden[0]} for that one).')
    for name in sorted(set().union(*(row['_mixed'] for row in rows))):
        notes.append(f'{name} was read as your step {name}, not as the unit. If you meant the unit, give the step another name.')
    if any('formula' in row for row in rows):
        notes.append('Some values follow a parameter of the draft. Write the formula into the model, not the number, so it keeps following: draft_apply with the command and params in write_it.')
    out = [{key: value for key, value in row.items() if not key.startswith('_')} for row in rows]
    return result({'results': out, 'answer': out[-1]['text'], 'note': ' '.join(notes)}, [source('calculation', 'calc.evaluate', f'{out[-1]["name"]} = {out[-1]["text"]}')])


def _solve(context, equation, unknown, low, high, steps=None):
    known, unknown = _draft_sizes(context), str(unknown).strip()
    left, equals, right = str(equation).partition('=')
    hint = 'calc_solve(equation="circle_area(d) * 100 mm * 7850 kg/m3 = 2 kg", unknown="d", low="1 mm", high="200 mm")'
    if not equals or '=' in right or len(str(equation)) > MAX_CHARS:
        raise ToolError('Give one equation with one = sign.', hint=hint)
    if not NAME.match(unknown) or unknown in mt_math.NAMES or unknown in SHAPES:
        raise ToolError('unknown is the name of the value to find, one word.', hint=hint)
    lines = _given(steps) if steps else []
    try:
        ends = [evaluate(Reader(str(end), known).all(), known) for end in (low, high)]
        if not same(ends[0].dim, ends[1].dim):
            raise CalcError(f'low is {words(ends[0].dim)} and high is {words(ends[1].dim)}.', 'Give both with the same kind of unit.')
        start, stop, dim = ends[0].si, ends[1].si, ends[0].dim
        if not start < stop:
            raise CalcError('low must be smaller than high.')
        ready, before = [], {**known, unknown: ends[0]}      # the steps may use the unknown, so they are worked out again for every try
        for index, line in enumerate(lines, 1):
            name, sum_, _unit = _split(line)
            if name == unknown:
                raise CalcError(f'Step {index} gives {unknown} a value, and it is the unknown.', 'Leave that step out.')
            if len(sum_) > MAX_CHARS:
                raise CalcError(f'Step {index} is longer than {MAX_CHARS} characters.')
            ready.append((name, Reader(sum_, {**before, name: None}).all()))
            before[name] = None
        sides = [Reader(side, before).all() for side in (left, right)]
        if unknown not in {leaf for tree in [*sides, *(tree for _, tree in ready)] for leaf in _leaves(tree)}:
            raise CalcError(f'{unknown} is not in the equation or the steps.')

        def both(x):
            names = {**known, unknown: Value(x, dim)}
            for name, tree in ready:
                value = evaluate(tree, names)
                if name:
                    names[name] = value
            a, b = (evaluate(side, names) for side in sides)
            if not same(a.dim, b.dim):
                raise UnitsDiffer(f'The left side is {words(a.dim)} and the right side is {words(b.dim)}.', 'Both sides need the same kind of unit.')
            return a, b

        roots, tried = _roots(lambda x: (lambda pair: (pair[0].si - pair[1].si, max(abs(pair[0].si), abs(pair[1].si))))(both(x)), start, stop)
        if not roots:
            ends_say = []
            for x in (start, stop):
                try:
                    a, b = both(x)
                    ends_say.append(f'at {write(Value(x, dim))["text"]} the left side is {write(a)["text"]} and the right side {write(b)["text"]}')
                except CalcError:
                    pass
            raise CalcError(f'No value of {unknown} between {write(Value(start, dim))["text"]} and {write(Value(stop, dim))["text"]} was found.',
                            ('; '.join(ends_say) + '. ' if ends_say else tried + ' ') + 'Widen the limits, or check the equation.')
        answers = [write(Value(x, dim)) for x in roots]
        checks = [both(x) for x in roots]
    except CalcError as error:
        raise ToolError(str(error), hint=error.hint or hint) from error
    note = f'{len(answers)} values fit: choose the one that makes sense for the part.' if len(answers) > 1 else ''
    return result({'unknown': unknown, 'answers': [{**row, 'check': f'{write(a)["text"]} = {write(b)["text"]}'} for row, (a, b) in zip(answers, checks)],
                   'answer': ' or '.join(row['text'] for row in answers), 'note': note}, [source('calculation', 'calc.solve', f'{unknown} = {answers[0]["text"]}')])


class UnitsDiffer(CalcError):
    """A fault of the equation itself, the same for every value tried."""


def _leaves(tree) -> set:
    """The names a tree reads."""
    if tree[0] == 'name':
        return {tree[1]}
    if tree[0] == 'number':
        return set()
    return set().union(*(_leaves(side) for side in (tree[2] if tree[0] == 'call' else tree[1:])))


def _roots(work, start, stop) -> tuple[list, str]:
    """Where work(x)[0] is zero: the range is walked, and each change of sign halved until it is exact. A jump (1/x) changes sign without a zero, so
    a place counts only when the two sides of the equation really meet there (work(x)[1] is how large they are)."""
    fault = None

    def at(x):
        nonlocal fault
        try:
            return work(x)
        except UnitsDiffer:
            raise
        except CalcError as error:
            fault = fault or str(error)
            return None
    points = [start + (stop - start) * index / SCAN for index in range(SCAN + 1)]
    values, found = [at(x) for x in points], []
    if all(value is None for value in values):
        raise CalcError(fault or 'The equation cannot be worked out in these limits.')
    largest = max(value[1] for value in values if value is not None) or 1.0

    def keep(x):
        if len(found) < MAX_ROOTS and not any(abs(x - old) <= (stop - start) * 1e-9 for old in found):
            found.append(x)
    for index, value in enumerate(values):
        if value is not None and abs(value[0]) <= 1e-13 * max(value[1], largest * 1e-9):
            keep(points[index])
            continue
        if not index or value is None or values[index - 1] is None or (values[index - 1][0] > 0) == (value[0] > 0):
            continue
        a, b, below = points[index - 1], points[index], values[index - 1][0] > 0
        if abs(values[index - 1][0]) <= 1e-13 * max(values[index - 1][1], largest * 1e-9):
            continue
        for _ in range(200):
            middle = (a + b) / 2
            if middle in (a, b):
                break
            here = at(middle)
            if here is None:
                break
            if (here[0] > 0) == below:
                a = middle
            else:
                b = middle
        here = at((a + b) / 2)
        if here is not None and abs(here[0]) <= 1e-6 * max(here[1], 1e-300):
            keep((a + b) / 2)
    for index in range(1, SCAN):      # a curve that only touches: (x - 2)^2 = 0 never changes sign
        three = values[index - 1:index + 2]
        if None in three or len({value[0] > 0 for value in three}) > 1 or not abs(three[1][0]) < min(abs(three[0][0]), abs(three[2][0])):
            continue
        a, b = points[index - 1], points[index + 1]
        for _ in range(120):
            left, right = a + (b - a) / 3, b - (b - a) / 3
            near, far = at(left), at(right)
            if near is None or far is None:
                break
            a, b = (a, right) if abs(near[0]) < abs(far[0]) else (left, b)
        here = at((a + b) / 2)
        if here is not None and abs(here[0]) <= 1e-13 * largest:
            keep(float(f'{(a + b) / 2:.7g}'))      # a flat bottom is known to about 8 digits
    return sorted(found), (f'Some values could not be worked out ({fault}).' if fault else '')


def register_all():
    register(Tool('calc.evaluate', 'Calculate', 'A calculator with units: use it for every sum instead of working it out yourself. Give named steps in order; a step may use the '
                  'steps before it, and the parameters of the open draft by name; names are not kept for the next call, so give the steps it needs again. Numbers carry units (12 mm, 0.5 in, 30 deg, 7850 kg/m3, 5 kN) and the units are checked. "-> unit" '
                  'at the end gives the answer in that unit. Has + - * / ^, sqrt, sin, cos, tan, asin, acos, atan2, min, max, hypot, round, floor, ceil, ln, log10, pi, and shapes from diameters: '
                  + ', '.join(SHAPES) + '. A step that follows a parameter also gives the formula to write into the model: write that, not the number.',
                  (Param('steps', 'array', 'The steps in order, each "name = sum" or "name = sum -> unit"'),), _evaluate,
                  returns='{results: [{name, step, value, unit, text, formula?, write_it?}], answer, note}', aliases=(('expression', 'steps'), ('expressions', 'steps')),
                  example='calc_evaluate(steps=["plate = 80 mm * 50 mm * 6 mm", "holes = 4 * cylinder_volume(6.6 mm, 6 mm)", "mass = (plate - holes) * 2700 kg/m3 -> g"])'))
    register(Tool('calc.solve', 'Solve for an unknown', 'Find the value that makes an equation hold, such as the wall thickness that gives 2.5 kg. Give the equation, the name of the unknown, '
                  'and the two limits to look between, with units. Every value that fits is given, each with both sides worked out as a check. `steps` may hold helper sums, which may use the unknown.',
                  (Param('equation', 'string', 'One equation, such as "volume * 7850 kg/m3 = 2.5 kg"'), Param('unknown', 'string', 'The name to find, such as wall'),
                   Param('low', 'string', 'The smallest value to try, with its unit, such as 1 mm'), Param('high', 'string', 'The largest value to try, such as 20 mm'),
                   Param('steps', 'array', 'Optional helper steps "name = sum", worked out first', False, default=())), _solve,
                  returns='{unknown, answers: [{value, unit, text, check}], answer, note}',
                  example='calc_solve(equation="tube_volume(60 mm, 60 mm - 2 * wall, 500 mm) * 7850 kg/m3 = 2.5 kg", unknown="wall", low="0.5 mm", high="29 mm")'))


register_all()
