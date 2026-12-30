"""Design-of-experiments sampling in the unit hypercube, then scaled to variable bounds."""
import itertools

import numpy as np


def _primes(count):
    found, candidate = [], 2
    while len(found) < count:
        if all(candidate % p for p in found):
            found.append(candidate)
        candidate += 1
    return found


def _radical_inverse(index, base):
    result, fraction = 0.0, 1.0 / base
    while index > 0:
        result += (index % base) * fraction
        index //= base
        fraction /= base
    return result


# Sobol direction numbers for dimensions 2..10 (Joe & Kuo): polynomial degree, coefficients, initial m values.
_SOBOL = [(1, 0, [1]), (2, 1, [1, 3]), (3, 1, [1, 3, 1]), (3, 2, [1, 1, 1]), (4, 1, [1, 1, 3, 3]), (4, 4, [1, 3, 5, 13]),
          (5, 2, [1, 1, 5, 5, 17]), (5, 4, [1, 1, 5, 5, 5]), (5, 7, [1, 1, 7, 11, 19])]
SOBOL_MAX_DIMENSIONS = len(_SOBOL) + 1


def _sobol(samples, dimensions, bits=30):
    """The first ``samples`` Sobol points after the origin, in Gray-code order."""
    if dimensions > SOBOL_MAX_DIMENSIONS:
        raise ValueError(f'The Sobol sequence here supports up to {SOBOL_MAX_DIMENSIONS} variables; use Halton or Latin hypercube for more')
    directions = [[1 << (bits - i - 1) for i in range(bits)]]
    for degree, coefficients, m in _SOBOL[:dimensions - 1]:
        m = list(m)
        for i in range(degree, bits):
            value = m[i - degree] ^ (m[i - degree] << degree)
            for k in range(1, degree):
                if (coefficients >> (degree - 1 - k)) & 1:
                    value ^= m[i - k] << k
            m.append(value)
        directions.append([m[i] << (bits - i - 1) for i in range(bits)])
    state, rows = [0] * dimensions, []
    for n in range(samples):
        bit = 0
        while (n >> bit) & 1:   # position of the lowest zero bit of n
            bit += 1
        state = [x ^ v[bit] for x, v in zip(state, directions)]
        rows.append([x / (1 << bits) for x in state])
    return np.array(rows)


def _central_composite(dimensions):
    """Face-centred central composite: the corners, the centre of every face and the centre point."""
    corners = list(itertools.product((0.0, 1.0), repeat=dimensions))
    axial = []
    for i in range(dimensions):
        for end in (0.0, 1.0):
            row = [0.5] * dimensions
            row[i] = end
            axial.append(tuple(row))
    return np.array(corners + axial + [tuple([0.5] * dimensions)])


def levels(variable):
    """The values a variable can take when it has only a few: whole numbers, a set of numbers, the options of a choice (by index); None for a
    real variable. Sampling picks among these, so a DOE does not round many points onto the same few values (OPT-008)."""
    kind = variable.get('kind', 'real')
    if kind == 'int':
        return [float(v) for v in range(int(np.ceil(variable['low'])), int(np.floor(variable['high'])) + 1)]
    if kind == 'set':
        return [float(v) for v in variable['values']]
    if kind == 'choice':
        return [float(i) for i in range(len(variable['options']))]
    return None


def _axes(samples, variables):
    per_axis = max(2, int(round(samples ** (1.0 / len(variables)))))
    out = []
    for v in variables:
        found = levels(v)
        if found is not None and len(found) <= per_axis:
            out.append(found)
        elif found is not None:
            out.append([found[int(round(i))] for i in np.linspace(0, len(found) - 1, per_axis)])
        else:
            out.append([v['low'] + u * (v['high'] - v['low']) for u in np.linspace(0.0, 1.0, per_axis)])
    return out


def count(method, samples, dimensions, variables=None):
    """How many designs a method really produces: the grid methods fix the number themselves."""
    if method == 'full_factorial':
        if variables:
            return int(np.prod([len(axis) for axis in _axes(samples, variables)]))
        return max(2, int(round(samples ** (1.0 / dimensions)))) ** dimensions
    if method == 'central_composite':
        return 2 ** dimensions + 2 * dimensions + 1
    return samples


def unit_samples(method, samples, dimensions, seed=0):
    rng = np.random.default_rng(seed)
    if method == 'random':
        return rng.random((samples, dimensions))
    if method == 'latin_hypercube':
        cells = np.stack([rng.permutation(samples) for _ in range(dimensions)], axis=1)
        return (cells + rng.random((samples, dimensions))) / samples
    if method == 'halton':
        bases = _primes(dimensions)
        return np.array([[_radical_inverse(i + 1, b) for b in bases] for i in range(samples)])
    if method == 'sobol':
        return _sobol(samples, dimensions)
    if method == 'central_composite':
        return _central_composite(dimensions)
    if method == 'full_factorial':
        per_axis = max(2, int(round(samples ** (1.0 / dimensions))))
        axis = np.linspace(0.0, 1.0, per_axis)
        return np.array(list(itertools.product(axis, repeat=dimensions)))
    raise ValueError('Unknown DOE method: ' + method)


def scale(unit, variables):
    """Map unit samples to variable bounds. A variable with few values takes the level whose share of [0, 1) the sample falls in, so every
    level is as likely and a Latin hypercube spreads over the levels, instead of rounding (which gave the end values half the share)."""
    found = [levels(v) for v in variables]
    out = []
    for row in unit:
        point = {}
        for u, v, values in zip(row, variables, found):
            if values is not None:
                point[v['name']] = values[min(int(float(u) * len(values)), len(values) - 1)]
            else:
                point[v['name']] = v['low'] + float(u) * (v['high'] - v['low'])
        out.append(point)
    return out


def key(study, point):
    return tuple(round(float(point[v['name']]), 12) for v in study['variables'])


def unique(study, points):
    """The points without repeats, first kept: a design already in the list is not built or counted twice (OPT-008)."""
    seen, out = set(), []
    for point in points:
        k = key(study, point)
        if k not in seen:
            seen.add(k)
            out.append(point)
    return out


def generate(study):
    doe = study['doe']
    if doe['method'] == 'full_factorial':
        return unique(study, [dict(zip((v['name'] for v in study['variables']), row))
                              for row in itertools.product(*_axes(doe.get('asked') or doe['samples'], study['variables']))])
    unit = unit_samples(doe['method'], doe['samples'], len(study['variables']), doe['seed'])
    return unique(study, scale(unit, study['variables']))
