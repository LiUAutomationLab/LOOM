"""Self-clinching nuts, studs and standoffs in a sheet (gap audit 2026-12-13, TR-059).

The sizes are the spec pack clinch_fasteners: the hole to punch, the thinnest sheet and the least distance from the hole to the edge, with the maker's table each
row was read from. A click on the sheet drills the hole the part needs; a click in a hole that is there uses it, and the holes like it. A hole of another size
is refused with the size to make. A sheet that is too thin and a hole too near an edge are warnings on the part, with both numbers.

The head of a stud and of a standoff is pressed into the sheet until it is flush: it is not drawn (the metal it moves has no shape of its own), its width is in the
part's properties. The knurl of a nut is not drawn either.
"""
from __future__ import annotations

import math

MM = 1000.0
PACK = 'clinch_fasteners.json'
NAMES = {'nut': 'Self-clinching nut', 'stud': 'Self-clinching stud', 'standoff': 'Self-clinching standoff'}
PUNCH = 8e-5      # metres: the hole may be this much wider than its size (+0.08 in all three tables)


def _row(raw):
    from mtstudio.kernel.geometry_specs import _pack
    table, name = _pack(PACK), str(raw.get('fastener') or '').strip()
    if name not in table:
        raise ValueError(f'Choose the fastener from the list: {", ".join(table)}')
    row = table[name]
    missing = [key for key in ('kind', 'thread', 'hole', 'sheet', 'edge', *{'nut': ('body', 'outside', 'height', 'shank'), 'standoff': ('body',)}.get(row.get('kind'), ())) if not row.get(key)]
    if missing or row['kind'] not in NAMES:
        raise ValueError(f"'{name}' of the table of self-clinching fasteners has no {' and no '.join(missing) or 'kind nut, stud or standoff'}")
    return {'part': name, **row}


def _length(raw, row):
    if row['kind'] == 'nut':
        return 0.0
    length, made = MM * float(raw.get('length') or 0.0), row.get('lengths') or []
    if made and not any(abs(length - value) < 1e-6 for value in made):
        raise ValueError(f"{row['part']} is made {', '.join(f'{value:g}' for value in made)} mm long, sheet included: choose one of these lengths")
    if length <= 0:
        raise ValueError('Give the length of the fastener')
    return length


def _nearest_edge(shape, centre, axis, holes):
    """From the axis of a hole to the nearest edge or bend of the sheet (metres): the faces that stand up from it, other holes left out."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.geometry_hole_fasteners import _at, _dot
    at, best = BRepBuilderAPI_MakeVertex(gp_Pnt(*centre)).Vertex(), math.inf
    for face in faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane:
            way = surface.Plane().Axis().Direction()
            if abs(_dot((way.X(), way.Y(), way.Z()), axis)) > 0.999:
                continue
        elif surface.GetType() == GeomAbs_Cylinder:
            place = surface.Cylinder().Axis().Location()
            place, radius = (place.X(), place.Y(), place.Z()), surface.Cylinder().Radius()
            if any(radius <= hole['widest'] + 1e-6 and math.dist(place, _at(hole['at'], hole['axis'], _dot([a - b for a, b in zip(place, hole['at'])], hole['axis']))) < 1e-5 for hole in holes):
                continue
        best = min(best, BRepExtrema_DistShapeShape(at, face).Value())
    return best


def _drilled(sheet, point, size):
    """The sheet with the hole the fastener needs at a click on its face."""
    from mtstudio.kernel.geometry_hardware import hole_wizard
    return hole_wizard({'solid': sheet, 'at': {'coordinates': list(point)}, 'size': 'M5', 'kind': 'simple', 'diameter': size, 'depth': 0.0})


def _part(row, length, start, way, material):
    """One fastener: `start` is where the axis meets the face it stands on, `way` points out of that face; a stud and a standoff reach back through the sheet."""
    from mtstudio.kernel.geometry_hole_fasteners import _at
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    from mtstudio.kernel.geometry_thread import thread_spec
    d = float(row['thread'][1:]) / MM
    number = row['part'] if row['kind'] == 'nut' else f"{row['part']}-{length:g}"
    if row['kind'] == 'nut':
        turns = [(-row['shank'], 0.0, row['body']), (0.0, row['height'], row['outside'])]
    else:
        turns = [(0.0, length, MM * d if row['kind'] == 'stud' else row['body'])]
    solid = native_solid({'op': 'clinch_part', 'origin': list(start), 'axis': list(way), 'turns': [[low / MM, high / MM, wide / 2 / MM] for low, high, wide in turns],
                          'bore': 0.0 if row['kind'] == 'stud' else d / 2})
    solid['properties'] = {'Part number': number, 'Description': f"{NAMES[row['kind']]} {row['thread']}" + (f' x {length:g}' if length else ''),
                           'Thread': thread_spec(row['thread'], 'coarse', internal=row['kind'] != 'stud')['designation']}
    if row.get('head'):
        solid['properties']['Head in the sheet'] = f"{row['head']:g} mm wide, flush"
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def make_clinch_part(spec):
    from mtstudio.kernel.geometry_hardware import _cylinder
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    shape = None
    for low, high, radius in spec['turns']:
        piece = _cylinder(spec['origin'], spec['axis'], low, high, radius)
        shape = piece if shape is None else _boolean_shape('union', shape, piece)
    if spec['bore']:
        low, high = spec['turns'][0][0], spec['turns'][-1][1]
        shape = _boolean_shape('difference', shape, _cylinder(spec['origin'], spec['axis'], low - 0.0005, high + 0.0005, spec['bore']))
    return _single_solid(shape, 'Self-clinching fastener')


def op_clinch_fasteners(raw):
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_component_copies import _off_wall
    from mtstudio.kernel.geometry_hole_alignment import holes_of
    from mtstudio.kernel.geometry_hole_fasteners import _at, _dot, _like, _warn
    from mtstudio.kernel.geometry_model_options import _pts
    sheet, row = raw['solid'], _row(raw)
    length, wide, picks = _length(raw, row), row['hole'] / MM, _pts(raw, 'at')
    if not picks:
        raise ValueError('Click the sheet where a fastener goes, or a hole that is there')
    wanted = []      # (a point on the axis, the way the fastener stands out)
    for pick in picks:
        point = [float(value) for value in pick]
        holes = holes_of(gc.shape_of_input(sheet, 'sheet'))
        hole = min(holes, key=lambda row: _off_wall(point, row), default=None)
        fresh = hole is None or _off_wall(point, hole) > 2e-4
        if fresh:      # no hole here yet
            sheet = _drilled(sheet, point, wide)
            holes = holes_of(gc.shape_of_input(sheet, 'sheet'))
            hole = min(holes, key=lambda row: _off_wall(point, row))
        bore = 2 * hole['radius']
        if not wide - 1e-6 <= bore <= wide + PUNCH + 1e-6 or 2 * hole['widest'] > wide + PUNCH + 1e-6:
            raise ValueError(f"{row['part']} needs a plain hole of {row['hole']:g} mm and this one is {2 * MM * hole['widest']:g} mm: change the hole, or click the sheet where there is none")
        along = _dot([a - b for a, b in zip(point, hole['at'])], hole['axis'])
        way = [-c for c in hole['axis']] if along - hole['from'] < hole['to'] - along else list(hole['axis'])
        if raw.get('otherSide'):
            way = [-c for c in way]
        for found in _like(holes, hole) if raw.get('every') is not False and not fresh else [hole]:
            if not any(math.dist(found['at'], at) < 1e-6 for at, _ in wanted):
                wanted.append((found['at'], way))
    shape = gc.shape_of_input(sheet, 'sheet')
    holes, parts = holes_of(shape), []
    for at, way in wanted:
        hole = min(holes, key=lambda row: _off_axis(at, row))
        low, high = sorted(_dot([a - b for a, b in zip(_at(hole['at'], hole['axis'], hole[end]), at)], way) for end in ('from', 'to'))
        thick = MM * (high - low)
        if length and length <= thick:
            raise ValueError(f"{row['part']}-{length:g} is {length:g} mm long with its part in the sheet, and the sheet is {thick:.3g} mm: it would not stand out")
        part = _part(row, length, _at(at, way, low if length else high), way, str(raw.get('material') or 'Steel'))
        if thick < row['sheet'] - 1e-6:
            _warn(part, f"{row['part']} needs a sheet of {row['sheet']:g} mm or more and this one is {thick:.3g} mm")
        edge = MM * _nearest_edge(shape, _at(at, way, (low + high) / 2), way, holes)
        if edge < row['edge'] - 1e-6:
            _warn(part, f"The hole is {edge:.3g} mm from an edge or bend, centre to edge, and {row['part']} needs {row['edge']:g} mm: the sheet can bulge there")
        parts.append(part)
    return {'solid': sheet, 'parts': parts, 'count': len(parts), 'hole': wide}


def _off_axis(point, hole):
    from mtstudio.kernel.geometry_hole_fasteners import _at, _dot
    return math.dist(point, _at(hole['at'], hole['axis'], _dot([a - b for a, b in zip(point, hole['at'])], hole['axis'])))
