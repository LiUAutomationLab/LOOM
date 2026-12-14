"""Feature pattern options of the SolidWorks Linear and Circular Pattern PropertyManagers (docs/sketching/SOLIDWORKS_HELP_COMPARISON.md gap 4):

* skip: instance numbers left out. The seed (the feature itself) is instance 0. A linear row numbers the copies 1, 2, ... in the first
  direction; with a second direction the grid is numbered row by row, instance = row * count + column (row and column from 0), so the first
  row is 0 to count - 1. A circular pattern numbers the copies 1 .. count - 1 round the axis. The seed cannot be skipped (it is the feature).
* seedOnly (linear, with a second direction): the second direction patterns only the seed, not the copies of the first direction: a
  column of copies along (nx2, ny2, nz2) next to a row along (nx, ny, nz) rather than a full grid.

The patterns are of features on their own body (linearFeaturePattern, circularFeaturePattern); LinearPattern and CircularPattern of whole solids are
lists of solids made in the MT class itself, and RectangularPattern already has skip ("column,row")."""
import math


def _skipped(raw, total, what):
    """The set of instance numbers to leave out; refused when one is not a whole number from 1 to total - 1."""
    from mtstudio.kernel.geometry_kernel import _num
    values = raw.get('skip') or []
    if not isinstance(values, (list, tuple)):
        values = [values]
    out = set()
    for value in values:
        number = _num(value, 'skip')
        if number != int(number) or not 1 <= number <= total - 1:
            seed = ' The seed (0) cannot be skipped.' if number == 0 else ''
            raise ValueError(f'{what}: skip lists whole instance numbers from 1 to {total - 1}; {value} is not one.{seed}')
        out.add(int(number))
    return out


def _flag(value):
    from mtstudio.kernel.geometry_upto import flag
    return flag(value)


def linear_options_wrap(impl):
    def run(raw):
        from mtstudio.kernel.geometry_feature_copy import copies_on, steps_of
        from mtstudio.kernel.geometry_kernel import _direction, _num
        seed_only = _flag(raw.get('seedOnly'))
        if not (raw.get('skip') or seed_only):
            return impl(raw)
        count = int(_num(raw.get('count', 1), 'count'))
        count2 = max(int(_num(raw.get('count2', 1) or 1, 'count2')), 1)
        if not 1 <= count <= 256 or count2 > 256 or count * count2 > 1024:
            raise ValueError('Linear feature pattern: each count must be 1 to 256, and at most 1024 copies in all')
        skip = _skipped(raw, count * count2, 'Linear feature pattern')
        spacing, spacing2 = _num(raw['spacing'], 'spacing'), _num(raw.get('spacing2', 0.0) or 0.0, 'spacing2')
        if (count > 1 and abs(spacing) <= 1e-12) or (count2 > 1 and abs(spacing2) <= 1e-12):
            raise ValueError('Linear feature pattern: the spacing must not be zero')
        d1 = _direction([raw['nx'], raw['ny'], raw['nz']], 'direction')
        d2 = _direction([raw.get('nx2', 0.0) or 0.0, raw.get('ny2', 0.0) or 0.0, raw.get('nz2', 0.0) or 0.0], 'second direction') if count2 > 1 else [0.0, 0.0, 0.0]
        moves = []
        for j in range(count2):
            for i in range(count):
                if not (i or j) or (j * count + i) in skip or (seed_only and i and j):
                    continue
                moves.append({'kind': 'translate', 'vector': [d1[k] * spacing * i + d2[k] * spacing2 * j for k in range(3)]})
        feature = raw['feature']
        if not moves:
            return feature
        return copies_on(feature, steps_of(feature), moves, 'Linear feature pattern')
    return run


def circular_options_wrap(impl):
    def run(raw):
        from mtstudio.kernel.geometry_feature_copy import _count, copies_on, steps_of
        from mtstudio.kernel.geometry_kernel import _line, _num
        if not raw.get('skip'):
            return impl(raw)
        count, angle = _count(raw), _num(raw['angle'], 'angle')
        skip = _skipped(raw, count, 'Circular feature pattern')
        start, end = _line(raw['axis'])
        if abs(angle) <= 1e-12 and count > 1:
            raise ValueError('Circular feature pattern: the angle must not be zero')
        full = abs(abs(angle) - 2 * math.pi) < 1e-9 or abs(angle) > 2 * math.pi
        step = angle / count if full else angle / max(count - 1, 1)
        moves = [{'kind': 'rotate', 'axis_start': list(start), 'axis_end': list(end), 'angle': step * i} for i in range(1, count) if i not in skip]
        feature = raw['feature']
        if not moves:
            return feature
        return copies_on(feature, steps_of(feature), moves, 'Circular feature pattern')
    return run
