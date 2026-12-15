"""What a sketch links to besides solids (audit SK-080, SK-081): another sketch, a curve, an axis and a point, and the place where a curve goes
through the sketch plane. Each is a statement naming one entry of its own list of the Sketch module:

    sketch NAME I [profile] [only ...]   the lines, arcs and points of sketch I (sketches), under NAME and the names they have there
    curve NAME I [profile] [only ...]    curve I (curves) seen square onto the plane
    pierce NAME I                        NAME.p1 ...: where curve I (curves) goes through the plane, in the order the curve runs
    derived NAME I U V [turn D] [scale S] [fixed]   sketch I (sketches) as it is drawn, in its own u and v, as one rigid linked copy (audit SK-115)
    datum NAME I                         axis or line I (axes) as the line NAME.e1 through NAME.p1 and NAME.p2; NAME.p1 alone when it stands square on the plane
    spot NAME I                          point I (marks) dropped square onto the plane, NAME.p1

A sketch is read from its `plane` output, which carries what was drawn on it (drawn()). Positions are metres, fixed, as for solids.
"""
from __future__ import annotations

import math

LISTS = {'sketch': 'sketches', 'derived': 'sketches', 'curve': 'curves', 'pierce': 'curves', 'datum': 'axes', 'spot': 'marks'}
MOST = 400      # edges of a sketch that another one can read: more would weigh down every result that carries the plane
ON = 1e-7


def drawn(sketch, points, radii, to3d):
    """The edges and points of a solved sketch in space, by name: what `sketch NAME I` reads. {} for a sketch of more than MOST edges."""
    from mtstudio.kernel.sketch import edge_samples
    from mtstudio.kernel.sketch_block_tools import exact_pieces
    edges = {name: edge for name, edge in sketch['edges'].items() if not any(str(point).startswith('__') for point in edge.get('points') or ())}      # not the built-in axes H and V; a line the user called H stays
    if len(edges) > MOST or len(sketch['points']) > 4 * MOST:
        return {'edges': {}, 'points': {}, 'many': max(len(edges), len(sketch['points']))}
    out, used = {}, set()
    for name, edge in edges.items():
        kind, row = edge['kind'], {}
        if kind in ('line', 'axis'):
            row = {'kind': 'line', 'ends': list(edge['points'][:2])}
        elif kind in ('arc', 'circle'):
            run = edge_samples(edge, points, radii)
            row = {'kind': kind, 'center': edge['center'], 'radius': radii[name] if kind == 'circle' else math.dist(points[edge['center']], points[edge['points'][0]]),
                   'middle': to3d(run[len(run) // 2]), **({'ends': [edge['points'][0], edge['points'][-1]]} if kind == 'arc' else {})}
        else:
            run = edge_samples(edge, points, radii)
            step = (len(run) - 1) / 16
            row = {'kind': 'curve', 'run': [to3d(run[round(i * step)]) for i in range(17)] if len(run) > 17 else [to3d(p) for p in run],
                   **({'ends': [edge['points'][0], edge['points'][-1]]} if edge.get('points') and not edge.get('closed') and kind != 'outline' else {}), 'exact': exact_pieces(edge, points, radii)}
        used |= {*row.get('ends', ()), *([row['center']] if 'center' in row else [])}
        if edge.get('construction') or kind == 'axis':
            row['construction'] = True
        out[name] = row
    return {'edges': out, 'points': {name: to3d(p) for name, p in points.items() if not name.startswith('__') and (name in used or name != 'O' and name in sketch['points'])}}


def curve_shape(value):
    """The exact wire of a Curve, Line or closed profile value."""
    from mtstudio.kernel import geometry_kernel as gk
    if value.get('startPoint') and value.get('endPoint'):
        return gk._spine_of([tuple(gk._point(value['startPoint'])), tuple(gk._point(value['endPoint']))], False)[0]
    if value.get('segments'):
        made = gk._segments_spine(value['segments'])
        return made[0] if isinstance(made, tuple) else made
    if value.get('curve_spec'):
        from mtstudio.kernel.geometry_surface_recipes import curve_wire
        return curve_wire(value['curve_spec'])
    from mtstudio.kernel.geometry_construct import curve_wire
    return curve_wire(value)


def statement_rows(word, name, value, plane, profile, rest=()):
    """The fixed statements one linking statement stands for. Raises ValueError, in words, when it gives none. `rest`: what follows the entry's number."""
    if word == 'derived':
        from mtstudio.kernel.sketch_block_tools import derived_rows
        return derived_rows(name, value, rest)
    from mtstudio.kernel.ops import sketch as ops
    local = ops._world_to_local(plane)
    if word == 'spot':
        p = local(ops._vec(value))
        return [f'point {name}.p1 {p[0]!r} {p[1]!r} fixed']
    if word == 'datum':
        a, b = local(ops._vec(value['startPoint'])), local(ops._vec(value['endPoint']))
        if math.dist(a, b) < ON:
            return [f'point {name}.p1 {a[0]!r} {a[1]!r} fixed']
        rows = [f'point {name}.p1 {a[0]!r} {a[1]!r} fixed', f'point {name}.p2 {b[0]!r} {b[1]!r} fixed', f'line {name}.e1 {name}.p1 {name}.p2']
        return rows if profile else [*rows, f'construction {name}.e1']
    if word == 'sketch':
        return _sketch_rows(name, value, plane, profile, local)
    shape = curve_shape(value)
    if word == 'curve':
        return ops.sketch_statements(ops._unique_edges(shape), name, local, construction=not profile)
    spots = _crossings(shape, plane)
    if not spots:
        raise ValueError('the curve does not go through the sketch plane')
    return [f'point {name}.p{i} {p[0]!r} {p[1]!r} fixed' for i, p in enumerate(map(local, spots), 1)]


def _sketch_rows(name, value, plane, profile, local):
    from mtstudio.kernel.geometry_kernel import _unit
    drawing = value.get('drawn') if isinstance(value, dict) else None
    if not drawing:
        raise ValueError('that is not the plane of a sketch. Give the sketch\'s own plane output, as in sketch_1.plane')
    if drawing.get('many'):
        raise ValueError(f'that sketch has {drawing["many"]} edges, too many to link ({MOST} at most)')
    level = abs(abs(sum(a * b for a, b in zip(_unit(value['normal'], 'sketch'), _unit(plane['normal'], 'sketch')))) - 1) < 1e-12
    rows = [f'point {name}.{label} {p[0]!r} {p[1]!r} fixed' for label, p in ((label, local(spot)) for label, spot in drawing['points'].items())]
    helps, places = [], {label: local(spot) for label, spot in drawing['points'].items()}
    for label, edge in drawing['edges'].items():
        full, kind = f'{name}.{label}', edge['kind']
        ends = [f'{name}.{end}' for end in edge.get('ends', ())]
        if kind == 'line':
            if math.dist(*(places[end] for end in edge['ends'])) < ON:
                continue      # seen end on
            rows.append(f'line {full} {ends[0]} {ends[1]}')
        elif kind == 'circle' and level:
            rows += [f'circle {full} {name}.{edge["center"]} {edge["radius"]!r}', f'dim radius {full} {edge["radius"]!r}']
        elif kind == 'arc' and level:
            c, a, m = places[edge['center']], places[edge['ends'][0]], local(edge['middle'])
            b = places[edge['ends'][1]]
            turn = (m[0] - a[0]) * (b[1] - m[1]) - (m[1] - a[1]) * (b[0] - m[0])
            rows.append(f'arc {full} {name}.{edge["center"]} {ends[0]} {ends[1]}' + ('' if turn > 0 else ' cw'))
        else:      # a round shape on a tilted plane, or a free curve: through points along it
            run = [local(p) for p in edge.get('run') or _round(edge, drawing['points'], value['normal'])]
            if max(math.dist(p, q) for p in run for q in (run[0], run[len(run) // 2])) < ON:
                continue
            inner = []
            for i, p in enumerate(run[1:-1], 1):
                inner.append(f'{full}.{i}')
                rows.append(f'point {inner[-1]} {p[0]!r} {p[1]!r} fixed')
            closed = math.dist(run[0], run[-1]) < ON
            if not ends:
                rows.append(f'point {full}.0 {run[0][0]!r} {run[0][1]!r} fixed')
                ends = [f'{full}.0', f'{full}.0' if closed else f'{full}.{len(run) - 1}']
                if not closed:
                    rows.append(f'point {ends[1]} {run[-1][0]!r} {run[-1][1]!r} fixed')
            rows.append(f'spline {full} ' + ' '.join([ends[0], *inner, *([] if ends[0] == ends[1] else [ends[1]])]) + (' closed' if ends[0] == ends[1] else ''))
        if edge.get('construction') or not profile:
            helps.append(full)
    if helps:
        rows.append('construction ' + ' '.join(helps))
    return rows


def _round(edge, points, normal):
    """Points along a circle or an arc in space."""
    from mtstudio.kernel.geometry_kernel import _unit
    c = points[edge['center']]
    start = [x - y for x, y in zip(edge['middle'] if edge['kind'] == 'circle' else points[edge['ends'][0]], c)]
    n = _unit(normal, 'sketch')
    across = [n[1] * start[2] - n[2] * start[1], n[2] * start[0] - n[0] * start[2], n[0] * start[1] - n[1] * start[0]]
    at = lambda t: [c[i] + start[i] * math.cos(t) + across[i] * math.sin(t) for i in range(3)]
    if edge['kind'] == 'circle':
        return [at(2 * math.pi * i / 24) for i in range(25)]
    angle = lambda p: math.atan2(sum((p[i] - c[i]) * across[i] for i in range(3)), sum((p[i] - c[i]) * start[i] for i in range(3))) % (2 * math.pi)
    end, middle = angle(points[edge['ends'][1]]), angle(edge['middle'])
    sweep = end if middle < end else end - 2 * math.pi
    return [at(sweep * i / 16) for i in range(17)]


def _crossings(shape, plane):
    """Where the wire goes through the plane, in the order it runs."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAPI import GeomAPI_IntCS
    from OCP.Geom import Geom_Plane
    from OCP.gp import gp_Dir, gp_Pnt
    from mtstudio.kernel.ops.sketch import _plane_axes
    from mtstudio.kernel.geometry_surface_recipes import edges_of
    origin, _, _, n = _plane_axes(plane)
    away = lambda p: sum((a - b) * c for a, b, c in zip(p, origin, n))
    surface, out = Geom_Plane(gp_Pnt(*origin), gp_Dir(*n)), []
    for edge in edges_of(shape):
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        at = lambda t: (curve.Value(t).X(), curve.Value(t).Y(), curve.Value(t).Z())
        if all(abs(away(at(first + (last - first) * i / 8))) < ON for i in range(9)):
            raise ValueError('the curve lies in the sketch plane, so it does not go through it at one place')
        found = [t for t in (first, last) if abs(away(at(t))) < ON]
        cut = GeomAPI_IntCS(BRep_Tool.Curve_s(edge, 0.0, 1.0), surface)
        for i in range(1, cut.NbPoints() + 1 if cut.IsDone() else 1):
            p = cut.Point(i)
            spot = (p.X(), p.Y(), p.Z())
            w = _parameter(edge, spot)
            if w is not None and first - 1e-9 <= w <= last + 1e-9:
                found.append(w)
        out += [at(t) for t in sorted(found)]
    kept = []
    for p in out:
        if all(math.dist(p, q) > ON for q in kept):
            kept.append(p)
    return kept


def _parameter(edge, spot):
    from OCP.BRep import BRep_Tool
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    from OCP.gp import gp_Pnt
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    found = GeomAPI_ProjectPointOnCurve(gp_Pnt(*spot), BRep_Tool.Curve_s(edge, 0.0, 1.0), curve.FirstParameter(), curve.LastParameter())
    return found.LowerDistanceParameter() if found.NbPoints() and found.LowerDistance() < ON else None
