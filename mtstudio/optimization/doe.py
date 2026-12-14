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


def count(method, samples, dimensions):
    """How many designs a method really produces: the grid methods fix the number themselves."""
    if method == 'full_factorial':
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
    """Map unit samples to variable bounds; integer variables are rounded."""
    out = []
    for row in unit:
        point = {}
        for u, v in zip(row, variables):
            value = v['low'] + float(u) * (v['high'] - v['low'])
            point[v['name']] = float(round(value)) if v['kind'] == 'int' else value
        out.append(point)
    return out


def generate(study):
    doe = study['doe']
    unit = unit_samples(doe['method'], doe['samples'], len(study['variables']), doe['seed'])
    return scale(unit, study['variables'])
