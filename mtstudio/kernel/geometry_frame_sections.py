"""The standard sections of frame members, read from a table, and their true shape with the corner radii (audit TR-016, TR-017 and TR-018, 2026-12-13).

The table is `Standard Library/Specs/frame_profiles.json`: name -> profile, width, height, wall, flange, rootRadius, toeRadius and cornerRadius in
millimetres (width is the leg or flange width, or the outside diameter of a round one; height the web height). A file of the same name in
`User Library/Specs` adds a company's own sizes or replaces one. An own section that is none of the shapes is given as `outline`, the corners of its
outside [x, y] in mm, with `holes`, a list of such lists; the line of the member runs through the middle of its box.

`area` is the cross-section the standard states in mm2, kept to check the drawn shape against: with the radii the two agree within 1.1 percent
(American W shapes 2.5: their table states no root radius, so their inside corners are drawn sharp).
"""
from __future__ import annotations

import math

PACK = 'frame_profiles.json'
KEYS = ('width', 'height', 'wall', 'flange')


def profile_row(name):
    """(name as listed, its row) of a size of the table, or an error that offers the near names."""
    from mtstudio.kernel.geometry_specs import _pack
    table = _pack(PACK)
    key = ' '.join(str(name).split())
    for known, row in table.items():
        if known.lower() == key.lower():
            return known, _checked(known, row)
    family = key.split(' ')[0].lower()
    near = [known for known in table if known.lower().startswith(family)] or list(table)
    raise ValueError(f"No standard profile called {key!r}. Sizes like it: {', '.join(near[:8])}" + (' ...' if len(near) > 8 else ''))


def _checked(name, row):
    """A row in metres, with a missing or impossible number told by the name of the size it stands in."""
    from mtstudio.kernel.geometry_frame import PROFILES, _check_section
    if not isinstance(row, dict):
        raise ValueError(f'The size {name!r} of the profile table must give its profile, width, height and wall')
    try:
        if row.get('outline'):
            return {'profile': 'custom', 'outline': [[float(c) / 1000 for c in p[:2]] for p in row['outline']],
                    'holes': [[[float(c) / 1000 for c in p[:2]] for p in hole] for hole in row.get('holes') or []]}
        out = {key: float(row.get(key) or 0.0) / 1000 for key in (*KEYS, 'rootRadius', 'toeRadius', 'cornerRadius')}
    except (TypeError, ValueError, IndexError):
        raise ValueError(f'The size {name!r} of the profile table has something other than a number where a size in mm belongs') from None
    out['profile'] = next((known for known in PROFILES if known.lower() == str(row.get('profile') or '').strip().lower()), None)
    if out['profile'] is None or out['width'] <= 0:
        raise ValueError(f"The size {name!r} of the profile table needs a profile ({', '.join(PROFILES)}) and a width in mm")
    out['height'] = out['height'] or out['width']
    try:
        _check_section(out['profile'], *(out[key] for key in KEYS))
    except ValueError as error:
        raise ValueError(f'The size {name!r} of the profile table: {error}') from None
    return out


def drawn_section(row):
    """A section of the table given by its corners, as the loops a drawn section has: {loops, width, height}."""
    xs, ys = [p[0] for p in row['outline']], [p[1] for p in row['outline']]
    middle = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    width, height = max(xs) - min(xs), max(ys) - min(ys)
    if len(row['outline']) < 3 or width <= 1e-6 or height <= 1e-6:
        raise ValueError('An outline in the profile table needs at least three corners that are not in one line')
    flat = lambda points: [(x - middle[0], y - middle[1]) for x, y in points]
    return {'loops': [rounded_loop(flat(points), [0.0] * len(points)) for points in (row['outline'], *row['holes'])], 'width': width, 'height': height}


def rounded_loop(points, radii):
    """A closed outline through `points` with each corner rounded by its radius: the line and arc pieces a drawn section is made of."""
    pieces, count = [], len(points)
    ends = []      # for each corner: where the rounding starts, its middle and its end
    for k, (corner, radius) in enumerate(zip(points, radii)):
        before, after = points[k - 1], points[(k + 1) % count]
        u, v = ([(q[i] - corner[i]) / math.dist(q, corner) for i in range(2)] for q in (before, after))
        half = math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))) / 2
        if radius <= 1e-9 or half > math.pi / 2 - 1e-9:
            ends.append((corner, None, corner))
            continue
        run, reach = radius / math.tan(half), radius / math.sin(half) - radius
        across = [u[0] + v[0], u[1] + v[1]]
        size = math.hypot(*across)
        ends.append((tuple(corner[i] + run * u[i] for i in range(2)), tuple(corner[i] + reach * across[i] / size for i in range(2)), tuple(corner[i] + run * v[i] for i in range(2))))
    for k, (start, middle, end) in enumerate(ends):
        if middle is not None:
            pieces.append({'kind': 'arc', 'a': start, 'm': middle, 'b': end})
        following = ends[(k + 1) % count][0]
        if math.dist(end, following) > 1e-9:
            pieces.append({'kind': 'line', 'a': end, 'b': following})
    return pieces


def _turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])


def true_section(profile, width, height, wall, flange, row):
    """The loops of a section with its corner radii, or None where the table gives none to draw (it stays as it is)."""
    from mtstudio.kernel.geometry_frame import section_outline
    root, toe, corner = (row.get(key) or 0.0 for key in ('rootRadius', 'toeRadius', 'cornerRadius'))
    if profile == 'CHS' or not (root or toe or corner):
        return None
    outer, holes = section_outline(profile, width, height, wall, flange)
    if profile in ('SHS', 'RHS'):
        return [rounded_loop(outer, [corner] * 4), *(rounded_loop(hole, [max(corner - wall, 0.0)] * 4) for hole in holes)]
    around = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outer, outer[1:] + outer[:1]))
    inside = [_turn(outer[k - 1], p, outer[(k + 1) % len(outer)]) * around < 0 for k, p in enumerate(outer)]
    radii = [root if hollow else 0.0 for hollow in inside]
    if profile == 'angle':      # the toes: the corner of each leg's end that looks into the angle, next to the inside corner
        k = inside.index(True)
        radii[k - 1] = radii[(k + 1) % len(outer)] = toe
    return [rounded_loop(outer, radii)]


def welded_tube_radius(wall):
    """The outside corner radius EN 10219-2 states for a cold formed tube: twice the wall to 6 mm, 2.5 times to 10, 3 times above."""
    return wall * (2.0 if wall <= 0.006 + 1e-9 else 2.5 if wall <= 0.010 + 1e-9 else 3.0)
