"""The maths functions of the MT expression language, one table for the type check (mt_iteration.infer) and for the evaluation (mt_compute).

Every function is unit-aware, in terms of the three dimensions a value can have: 'length' (metres), 'angle' (radians) and 'scalar' (a plain number).
`result_dimension(name, dimensions)` is the dimension the call gives, or None when the arguments do not fit; `apply(name, values)` computes it.
Values are SI (a Length is metres, an Angle is radians), exactly as Datum holds them.

  sin cos tan                      Angle -> number          asin acos atan   number -> Angle        atan2(y, x)  two like values -> Angle
  sinh cosh tanh asinh acosh atanh number -> number          exp ln log log10 sqrt  number -> number  sign  any value -> number
  abs floor ceil round trunc       any value -> the same unit (a Length rounds in metres, so use floor/ceil/round on bare numbers)
  min max hypot                    two or more like values -> the same unit        mod(a, b)  two like values -> the same unit
  pow(base, exponent)              two numbers -> number
  degrees(x)   an Angle -> its number of degrees; a plain number is read as radians (degrees(pi) is 180)
  radians(x)   an Angle -> its number of radians; a plain number is read as degrees (radians(180) is 3.14159)
  constants    pi, tau (2 pi) and e, plain numbers. A name the model defines itself (a parameter, a let, a module) wins over a constant.
"""
import math

ANGLE_IN = {'sin', 'cos', 'tan'}
ANGLE_OUT = {'asin', 'acos', 'atan'}
NUMBER = {'sinh', 'cosh', 'tanh', 'asinh', 'acosh', 'atanh', 'exp', 'ln', 'log', 'log10', 'sqrt'}
SAME = {'abs', 'floor', 'ceil', 'round', 'trunc'}
LIKE = {'min', 'max', 'hypot'}
CONVERT = {'degrees', 'radians'}
NAMES = ANGLE_IN | ANGLE_OUT | NUMBER | SAME | LIKE | CONVERT | {'atan2', 'sign', 'mod', 'pow'}
CONSTANTS = {'pi': math.pi, 'tau': math.tau, 'e': math.e}   # the same three the expression hints offer (ui/src/expressionHints.js)


def result_dimension(name, dimensions):
    """The dimension of name(*arguments) for arguments of these dimensions, or None when they do not fit."""
    count = len(dimensions)
    if name in ANGLE_IN: return 'scalar' if count == 1 and dimensions[0] == 'angle' else None
    if name == 'sqrt' and count == 1 and dimensions[0] == 'area': return 'length'   # the side of a square of this area
    if name in ANGLE_OUT | NUMBER: return ('angle' if name in ANGLE_OUT else 'scalar') if count == 1 and dimensions[0] == 'scalar' else None
    if name == 'sign': return 'scalar' if count == 1 and dimensions[0] else None
    if name in SAME: return dimensions[0] if count == 1 and dimensions[0] else None
    if name in LIKE: return dimensions[0] if count >= 2 and dimensions[0] and len(set(dimensions)) == 1 else None
    if name in {'atan2', 'mod'}:
        if count != 2 or not dimensions[0] or dimensions[0] != dimensions[1]: return None
        return 'angle' if name == 'atan2' else dimensions[0]
    if name == 'pow': return 'scalar' if count == 2 and dimensions == ['scalar', 'scalar'] else None
    if name in CONVERT: return 'scalar' if count == 1 and dimensions[0] in {'angle', 'scalar'} else None
    return None


def explain(name, dimensions):
    """Why the call does not fit, for the message."""
    if name in ANGLE_IN: return f'{name} takes one Angle (write 30 deg)'
    if name in ANGLE_OUT | NUMBER: return f'{name} takes one plain number'
    if name in SAME | {'sign'}: return f'{name} takes one number with or without a unit'
    if name in LIKE: return f'{name} takes two or more values with the same unit'
    if name in {'atan2', 'mod'}: return f'{name} takes two values with the same unit'
    if name == 'pow': return 'pow takes two plain numbers (base, exponent)'
    if name in CONVERT: return f'{name} takes one Angle (or a plain number)'
    return f'{name} is not an MT maths function'


def convert(name, value, dimension):
    """degrees() and radians(), which depend on whether the argument is an Angle (held in radians) or a plain number."""
    if name == 'degrees':
        return math.degrees(value)
    return value if dimension == 'angle' else math.radians(value)


def apply(name, values):
    """name(*values) in SI (degrees and radians go through `convert`, which needs the argument's dimension). Raises ValueError for a value outside the function's domain (sqrt of a negative, ln of zero, ...)."""
    try:
        if name in ANGLE_IN: return getattr(math, name)(values[0])
        if name in {'asin', 'acos', 'atan', 'sinh', 'cosh', 'tanh', 'asinh', 'acosh', 'atanh', 'exp', 'sqrt'}: return getattr(math, name)(values[0])
        if name == 'ln': return math.log(values[0])
        if name == 'log': return math.log10(values[0])
        if name == 'log10': return math.log10(values[0])
        if name == 'sign': return float((values[0] > 0) - (values[0] < 0))
        if name == 'abs': return abs(values[0])
        if name in {'floor', 'ceil', 'trunc'}: return float(getattr(math, name)(values[0]))
        if name == 'round': return float(math.floor(values[0] + 0.5))     # halves go up, the same in every language of the program
        if name == 'min': return min(values)
        if name == 'max': return max(values)
        if name == 'hypot': return math.hypot(*values)
        if name == 'atan2': return math.atan2(values[0], values[1])
        if name == 'mod':
            if values[1] == 0: raise ValueError('mod by zero')
            return values[0] % values[1]          # the result takes the divisor's sign: mod(-1, 3) is 2
        if name == 'pow': return math.pow(values[0], values[1])
    except (ValueError, OverflowError) as error:
        raise ValueError(f'{name}: {error}')
    raise ValueError(f'{name} is not an MT maths function')
