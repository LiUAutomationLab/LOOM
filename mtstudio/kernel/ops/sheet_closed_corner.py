"""Closed corner across features (design tools audit SM-009, 2026-12-08: a corner could be closed only between flanges of one Edge flange).

Closed corner (closedCorner, Sheet Metal > Closed corner), as SolidWorks' Closed Corner
    Two flanges made by separate features (two Edge flanges on adjacent edges, say) that meet at a corner of the panel they stand on: `at` names
    them in pairs, a click on the flange to extend and then one on the flange it meets (more pairs close more corners). Each flange is run on
    into the corner, as Edge flange's own corner closed does, and the two are cut apart there:
        butt       both on the plane that bisects them (a mitre), `gap` apart;
        overlap    the first runs on over the end of the second, to its outside face (`ratio` 1) or part way across its thickness; the second
                   stops `gap` short of the first's inside face;
        underlap   the other way round: the second covers the end of the first.
    The bends between them are mitred in every case, as SolidWorks leaves them.

Nothing is rebuilt: each flange's bend record is lengthened into the corner and given the corner record Edge flange writes for its own closed
corners (geometry_sheet: the mitre, and for overlap and underlap the cut that ends the flat part), and the piece that fills the corner is joined
to the part. The flat pattern, its DXF bend lines, the bend table and Unfold all read those records, so they follow.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_kernel import _routing

KINDS = ('butt', 'overlap', 'underlap')


def _meeting(first, second, tolerance):
    """Where the edge lines of two bends meet: the point on both, or None for lines that are parallel or pass each other."""
    from mtstudio.kernel.geometry_sheet import _add, _dot, _mul, _sub
    d1, d2 = first['d'], second['d']
    w = _sub(first['start'], second['start'])
    b = _dot(d1, d2)
    if abs(1 - b * b) < 1e-9:
        return None
    s = (b * _dot(d2, w) - _dot(d1, w)) / (1 - b * b)
    u = (_dot(d2, w) - b * _dot(d1, w)) / (1 - b * b)
    p, q = _add(first['start'], _mul(s, d1)), _add(second['start'], _mul(u, d2))
    return p if math.dist(p, q) <= tolerance else None


def _end_at(bend, point, reach, number):
    """Which end of a bend lies at the corner ('start' or 'end') and how far short of the corner point it stops."""
    from mtstudio.kernel.geometry_sheet import _dot, _sub
    along = _dot(_sub(point, bend['start']), bend['d'])
    tolerance = 1e-6 + 1e-3 * bend['thickness']
    if any(abs(corner['at'] - along) <= reach for corner in bend.get('corners', [])):      # its record already runs past this corner
        raise ValueError(f'Pair {number}: that end of a flange is already closed (by its own Edge flange or an earlier Closed corner)')
    if along <= tolerance:
        end, short = 'start', -along
    elif along >= bend['width'] - tolerance:
        end, short = 'end', along - bend['width']
    else:
        raise ValueError(f'Pair {number}: the two flanges cross rather than meet at a corner: pick two flanges on edges that meet end to end')
    if short > reach:
        raise ValueError(f'Pair {number}: the flanges stop {short * 1000:g} mm short of the corner where their edges meet: too far to close')
    return end, max(short, 0.0)


def _frame(bend, vector):
    """A vector as its parts along the bend's own axes (d, o, n): a corner record kept that way moves with the sheet."""
    from mtstudio.kernel.geometry_sheet import _dot
    return [_dot(vector, bend['d']), _dot(vector, bend['o']), _dot(vector, bend['n'])]


def _close(sheet, i, j, kind, gap, ratio, number):
    """Close the corner between bends i (the flange to extend) and j: returns the pieces that fill it; sheet['bends'] i and j are updated."""
    from mtstudio.kernel.geometry_sheet import _add, _bend_points, _dot, _mul, _sub, _unit
    first, second = sheet['bends'][i], sheet['bends'][j]
    t = sheet['thickness']
    if abs(first['angle'] - second['angle']) > 1e-6 or abs(first['radius'] - second['radius']) > 1e-7 or abs(first['thickness'] - second['thickness']) > 1e-7:
        raise ValueError(f'Pair {number}: a closed corner needs two flanges of the same angle, bend radius and thickness')
    if _dot(first['n'], second['n']) < 1 - 1e-6:
        raise ValueError(f'Pair {number}: the two flanges do not bend the same way from the same face, so they do not meet at a corner')
    corner = _meeting(first, second, 1e-6 + 1e-3 * t)
    if corner is None:
        raise ValueError(f'Pair {number}: the edges of the two flanges do not meet: pick two flanges on edges that meet at a corner')
    r = first['radius']
    reach = (r + t) * 3 + max(first['length'], second['length'])
    ends = [_end_at(bend, corner, 3 * (r + t), number) for bend in (first, second)]
    along = [bend['d'] if end == 'start' else _mul(-1, bend['d']) for bend, (end, _) in zip((first, second), ends)]   # from the corner along each edge
    angle = math.acos(max(-1.0, min(1.0, _dot(along[0], along[1]))))
    if angle < math.radians(5) or angle > math.radians(175):
        raise ValueError(f'Pair {number}: the two edges run on in line (or fold back): there is no corner between them to close')
    across = _sub(first['o'], second['o'])      # the plane that bisects the two flanges, as Edge flange's own closed corners
    if _dot(across, across) <= 1e-12:
        raise ValueError(f'Pair {number}: the two flanges face the same way: there is no corner between them to close')
    across = _unit(across)
    faces = []
    for bend in (first, second):      # each flat part's inside face: (a point on it, its normal toward the inside of the bend)
        _, _, inner, _ = _bend_points(bend)
        a = bend['angle']
        faces.append((inner, _add(_mul(-math.sin(a), bend['o']), _mul(math.cos(a), bend['n']))))
    pieces = []
    for k, (bend, (end, short), sign) in enumerate(zip((first, second), ends, (1.0, -1.0))):
        other_inner, other_n = faces[1 - k]
        normal = _mul(sign, across)
        grow = short + reach
        old_start, width = bend['start'], bend['width']
        if end == 'start':
            bend['start'] = _sub(old_start, _mul(grow, bend['d']))
            at, piece_start = grow - short, bend['start']
        else:
            at, piece_start = width + short, _add(old_start, _mul(width, bend['d']))
        bend['width'] = width + grow
        half = angle / 2
        record = {'at': at, 'side': -1.0 if end == 'start' else 1.0, 'inside': r / math.tan(half), 'outside': (r + t) / math.tan(half),
                  'shift': gap / 2 / max(abs(_dot(normal, bend['d'])), 1e-6), 'gap': gap, 'plane': _frame(bend, normal)}
        covers = (kind == 'overlap') == (k == 0)
        if kind != 'butt':      # the flat part ends on the other flange's face: its outside (or part way in) when it covers, short of its inside when not
            origin = _add(other_inner, _mul(-ratio * t, other_n)) if covers else _add(other_inner, _mul(gap, other_n))
            if abs(_dot(other_n, bend['d'])) < 1e-6:
                raise ValueError(f'Pair {number}: the other flange runs alongside this one, not across its end: use butt')
            record['cut'] = {'origin': _frame(bend, _sub(origin, bend['start'])), 'normal': _frame(bend, other_n)}
        bend['corners'] = [*bend.get('corners', []), record]
        from mtstudio.kernel.geometry_sheet import corner_trimmed
        piece = {'op': 'sheet_bend', 'start': piece_start, **{key: bend[key] for key in ('d', 'o', 'n', 'thickness', 'radius', 'angle', 'length')}, 'width': grow}
        pieces.append(corner_trimmed(piece, bend, record))
    return pieces


def op_closed_corner(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, spec_of
    from mtstudio.kernel.geometry_sheet import _choice, _panel_of, sheet_of
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('Closed corner needs the folded sheet, not its flat pattern')
    if sheet.get('curved'):
        raise ValueError('Closed corner works on straight flanges of a flat sheet, not on a rolled or lofted one')
    points = [list(_point(p, 'at')) for p in raw.get('at') or []]
    if len(points) < 2 or len(points) % 2:
        raise ValueError('Closed corner takes the flanges in pairs: click the flange to extend, then the flange it meets (at)')
    kind = _choice(raw, 'kind', KINDS, 'butt')
    options = sheet.get('ruleOptions', {})
    gap = _num(raw['gap'] if raw.get('gap') is not None else options.get('flangeGap', 0.1) / 1000, 'gap', nonnegative=True)
    ratio = _num(raw['ratio'] if raw.get('ratio') is not None else 1.0, 'ratio', nonnegative=True)
    if ratio > 1:
        raise ValueError('ratio is how far the covering flange runs across the other flange: 0 (to its inside face) to 1 (to its outside face)')
    sheet = {**sheet, 'bends': [{**b, 'corners': list(b.get('corners', []))} for b in sheet['bends']]}
    spec = spec_of(solid)
    for number in range(1, len(points) // 2 + 1):
        found = []
        for point in points[2 * number - 2: 2 * number]:
            try:
                index = _panel_of(sheet, point)
            except ValueError:
                index = -1
            if index < 0:
                where = ', '.join(f'{c * 1000:g}' for c in point)
                raise ValueError(f'Pair {number}: the point ({where}) mm is not on a flange: click the flat face of a flange')
            found.append(index)
        if found[0] == found[1]:
            raise ValueError(f'Pair {number}: both clicks are on the same flange: click the two flanges that meet at the corner')
        for piece in _close(sheet, found[0], found[1], kind, gap, ratio, number):
            spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': piece}
    result = _carry(native_solid(spec), solid)
    result['sheet'] = sheet
    return result


KERNEL_OPS = {
    'closedCorner': ({'sheet': 'Solid', 'at': 'List<Point>', 'kind': 'String', 'gap': 'Length', 'ratio': 'Real'}, {'solid': 'Solid'},
                     _routing('sheet', 'at', 'kind', 'gap', 'ratio'), op_closed_corner,
                     'Closed corner between flanges of separate features: each runs into the corner, butt (mitred), overlap or underlap, a gap apart; the flat pattern follows'),
}
