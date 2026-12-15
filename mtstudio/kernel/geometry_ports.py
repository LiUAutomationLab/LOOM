"""Ports and runs: connection points that live on a solid and the record of a pipe or cable laid between them.

A **port** is a place where something connects: a position, the direction a pipe or cable leaves in, a size (outside diameter or bore), a kind, a standard and a
stub length (the straight a run keeps before it may bend). Ports are records on the solid (`ports`), exactly as decals are: `_carry` keeps them through booleans
and `_transformed` moves them with the part, so a joint's pose moves the port and every run computed from it follows.

A **run** record (`run`) is what a pipe or cable solid knows about itself for the route check, the cut list and the wire list: the polyline it follows, its
ends and their directions, its size, the bends, and the line tag. It moves with the solid like a port.

`PortAt(solid, at, name, ...)` puts a port on a solid; `PortIn(solid, name)` reads it back (as a point that carries its direction, and the size and stub)."""
from __future__ import annotations

import math

KINDS = ('pipe', 'tube', 'hose', 'flange', 'thread', 'cable', 'connector')


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    if n <= 1e-12:
        raise ValueError('A port needs a direction: use a Directed point (a point with a direction)')
    return [c / n for c in v]


def port_at(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point
    solid = raw['solid']
    at = raw['at']
    direction = at.get('direction') if isinstance(at, dict) else None
    if not direction:
        raise ValueError('A port needs a direction: give `at` a Directed point (a point with a direction), for example the point picked on a face')
    name = str(raw.get('name') or '').strip()
    if not name:
        raise ValueError('A port needs a name, for example outlet')
    kind = str(raw.get('kind') or 'pipe').strip().lower()
    if kind not in KINDS:
        raise ValueError(f"kind must be one of: {', '.join(KINDS)}")
    size = _num(raw.get('size', 0.0), 'size', nonnegative=True)
    stub = _num(raw.get('stubLength', 0.0), 'stubLength', nonnegative=True)
    existing = [p for p in solid.get('ports') or [] if p['name'] != name]
    port = {'name': name, 'position': list(_point(at, 'at')), 'direction': _unit(list(direction)), 'size': size, 'kind': kind,
            'standard': str(raw.get('standard') or '').strip(), 'stub': stub}
    result = dict(solid)
    result['ports'] = [*existing, port]
    return result


def port_record(point, name='', size=0.0, kind='pipe', standard='', stub=0.0):
    """The Port value (the language type) for a point that carries a direction: where, which way, how big, and what kind."""
    from mtstudio.kernel.geometry_kernel import _point
    direction = point.get('direction') if isinstance(point, dict) else None
    if not direction:
        raise ValueError('A port needs a direction: give a point that carries one (a Directed point, or a Port)')
    kind = str(kind or 'pipe').strip().lower()
    if kind not in KINDS:
        raise ValueError(f"kind must be one of: {', '.join(KINDS)}")
    return {'coordinates': list(_point(point, 'at')), 'direction': _unit(list(direction)), 'size': float(size or 0.0), 'kind': kind, 'standard': str(standard or '').strip(),
            'name': str(name or '').strip(), 'stub': float(stub or 0.0)}


def port_value(raw):
    from mtstudio.kernel.geometry_kernel import _num
    at = raw['at']
    given = at if isinstance(at, dict) else {}
    return {'port': port_record(at, raw.get('name') or given.get('name', ''), _num(raw.get('size', 0.0) or given.get('size', 0.0), 'size', nonnegative=True), raw.get('kind') or given.get('kind') or 'pipe',
                                raw.get('standard') or given.get('standard', ''), _num(raw.get('stubLength', 0.0) or given.get('stub', 0.0), 'stubLength', nonnegative=True))}


def port_in(raw):
    from mtstudio.kernel.geometry_kernel import _num
    solid = raw['solid']
    name = str(raw.get('name') or '').strip()
    for port in solid.get('ports') or []:
        if port['name'] == name:
            return {'port': port_record({'coordinates': list(port['position']), 'direction': list(port['direction'])}, port['name'], port['size'], port['kind'], port['standard'], port['stub']), 'size': port['size'], 'stub': port['stub']}
    known = ', '.join(p['name'] for p in solid.get('ports') or []) or 'none'
    raise ValueError(f"No port called {name!r} on this part. Ports: {known}")


def moved(records, trsf):
    """The port or run records after the solid is moved by an Open CASCADE transformation: points move, directions only turn."""
    from OCP.gp import gp_Pnt, gp_Vec

    def point(p):
        q = gp_Pnt(*p).Transformed(trsf)
        return [q.X(), q.Y(), q.Z()]

    def vector(v):
        q = gp_Vec(*v).Transformed(trsf)
        return [q.X(), q.Y(), q.Z()]
    out = []
    for r in records:
        item = dict(r)
        for key in ('position', 'start', 'end'):
            if key in item:
                item[key] = point(item[key])
        for key in ('direction', 'startDirection', 'endDirection', 'xDirection'):      # xDirection: a joint origin's or coordinate system's X (PF-038)
            if key in item:
                item[key] = vector(item[key])
        if 'branch' in item:                # where a tee's branch ends (a pipe part's record)
            item['branch'] = point(item['branch'])
        if 'points' in item:
            item['points'] = [point(p) for p in item['points']]
        out.append(item)
    return out


def moved_run(run, trsf):
    return moved([run], trsf)[0]
