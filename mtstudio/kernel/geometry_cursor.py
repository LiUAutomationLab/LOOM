"""The cursor: a position and a frame that steps along, to write a route as what a person would say: leave the port, go 200 mm, turn left 90 degrees, go 150 mm.

A **Cursor** is a value (a language type, like Port): where it is, the direction it faces, which way is up, the Port it started from, and the trail of corners it has
walked. `CursorAt(port)` starts one on a port, facing the way a run leaves it; `CursorGo` moves it forward; `CursorTurn` turns it left, right, up or down; and
`CursorRoute` makes the Route from its trail to an end port, with the same bend radius, stubs and size as Pipe route."""
from __future__ import annotations

import math

TURNS = ('left', 'right', 'up', 'down')


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    if n < 1e-12:
        raise ValueError('A cursor needs a direction')
    return [c / n for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _rotate(v, axis, angle):
    """v turned about the unit axis by angle (Rodrigues, right-handed)."""
    c, s = math.cos(angle), math.sin(angle)
    k = _cross(axis, v)
    d = _dot(axis, v) * (1 - c)
    return [v[i] * c + k[i] * s + axis[i] * d for i in range(3)]


def _cursor(position, direction, up, port, trail):
    return {'coordinates': list(position), 'direction': list(direction), 'up': list(up), 'startPort': port, 'trail': [{'coordinates': list(p)} for p in trail]}


def _trail(cursor):
    return [list(p['coordinates']) for p in cursor.get('trail') or []]


def cursor_at(raw):
    """A cursor on a port, facing the direction a run leaves it, with up as near the world +Z as the direction allows."""
    port = raw['port']
    direction = _unit(list(port['direction']))
    up = [0.0, 0.0, 1.0]
    side = _cross(direction, up)
    if _dot(side, side) < 1e-9:   # facing straight up or down: take +X for up
        up = [1.0, 0.0, 0.0]
    up = _unit([u - _dot(up, direction) * d for u, d in zip(up, direction)])
    position = list(port['coordinates'])
    return {'cursor': _cursor(position, direction, up, port, [position])}


def cursor_go(raw):
    """The cursor moved forward by distance along its direction; the new position is a corner of the trail."""
    from mtstudio.kernel.geometry_kernel import _num
    cursor = raw['cursor']
    distance = _num(raw['distance'], 'distance', positive=True)
    position = [p + distance * d for p, d in zip(cursor['coordinates'], cursor['direction'])]
    return {'cursor': _cursor(position, cursor['direction'], cursor['up'], cursor['startPort'], [*_trail(cursor), position])}


def cursor_turn(raw):
    """The cursor turned left or right (about its up) or up or down (about its side) by angle; its position does not change."""
    from mtstudio.kernel.geometry_kernel import _num
    cursor = raw['cursor']
    turn = str(raw.get('turn') or '').strip().lower()
    if turn not in TURNS:
        raise ValueError(f"turn must be one of: {', '.join(TURNS)}")
    angle = _num(raw['angle'], 'angle')
    if not 0 < abs(angle) < math.pi - 1e-6:
        raise ValueError('A turn must be more than 0 and less than 180 degrees; take a larger turn in two steps')
    d, up = _unit(cursor['direction']), _unit(cursor['up'])
    if turn in ('left', 'right'):
        axis, signed = up, angle if turn == 'left' else -angle
    else:
        axis, signed = _unit(_cross(d, up)), angle if turn == 'up' else -angle
    new_d, new_up = _unit(_rotate(d, axis, signed)), _unit(_rotate(up, axis, signed))
    return {'cursor': _cursor(cursor['coordinates'], new_d, new_up, cursor['startPort'], _trail(cursor))}


def cursor_route(raw):
    """The route that the cursor's trail follows, ending on endPort: Pipe route from the cursor's start port, through the corners it walked."""
    from mtstudio.kernel.geometry_pipes import pipe_route
    cursor = raw['cursor']
    trail = _trail(cursor)
    corners = [{'coordinates': p} for p in trail[1:]]
    return pipe_route({**raw, 'startPort': cursor['startPort'], 'via': corners})
