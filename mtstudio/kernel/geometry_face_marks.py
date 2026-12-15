"""What a face of a part must be like, said on the face itself: a surface finish (audit DM-144), a datum letter (DM-142) and a geometric tolerance frame (DM-143).

A mark is a record on the solid, `face_marks`: {'kind': 'finish' | 'datum' | 'gdt', 'point', 'facing', 'round', 'axis', 'text', ...}. It goes with the
part through later features and moves (geometry_kernel._carry, _transformed), the 3D view draws it, and the drawing puts its symbol on the sheet
(drawing_face_marks.py). The rules are those ISO 1101 / ISO 5459 and ASME Y14.5 share; where they differ the file's sheet standard decides nothing here."""
from __future__ import annotations

import math
import re

#: characteristic: (group, needs a round face, needs a flat face)
CHARACTERISTICS = {
    'straightness': ('form', False, False), 'flatness': ('form', False, True), 'roundness': ('form', True, False), 'cylindricity': ('form', True, False),
    'line profile': ('profile', False, False), 'surface profile': ('profile', False, False),
    'parallelism': ('direction', False, False), 'perpendicularity': ('direction', False, False), 'angularity': ('direction', False, False),
    'position': ('place', False, False), 'concentricity': ('place', True, False), 'symmetry': ('place', False, False),
    'runout': ('runout', True, False), 'total runout': ('runout', False, False)}
#: zones that may be a cylinder, and characteristics that take a material condition
DIAMETER = {'straightness', 'parallelism', 'perpendicularity', 'angularity', 'position', 'concentricity'}
MATERIAL = {'straightness', 'parallelism', 'perpendicularity', 'angularity', 'position', 'flatness'}
SYMBOLS = {'straightness': '\u23e4', 'flatness': '\u23e5', 'roundness': '\u25cb', 'cylindricity': '\u232d', 'line profile': '\u2312', 'surface profile': '\u2313',
           'parallelism': '\u2225', 'perpendicularity': '\u27c2', 'angularity': '\u2220', 'position': '\u2316', 'concentricity': '\u25ce', 'symmetry': '\u232f',
           'runout': '\u2197', 'total runout': '\u2330'}
FINISH = re.compile(r'(?:(Ra|Rz|Rt|Rq|Rmax|N)\s*)?(\d+(?:\.\d+)?)(?:\s*(?:\u00b5m|um))?', re.I)
DATUM = re.compile(r'([A-Z]{1,2})(?:\s*[(/]?\s*([ML])\)?)?')


def _faces(raw):
    """[(point, outward direction, round?, axis or None)] of the faces clicked."""
    from mtstudio.kernel.geometry_construct import picked_face, picks, shape_of_input
    from mtstudio.kernel.geometry_measure import describe
    shape, (points, ways) = shape_of_input(raw.get('solid')), picks(raw)
    if not points:
        raise ValueError('Click a face of the part (at)')
    out = []
    for point, way in zip(points, ways or [None] * len(points)):
        row = describe('face', picked_face(shape, point, way))
        facing = row.get('normal') or (list(way) if way else None)
        if facing is None:
            from mtstudio.kernel.geometry_construct import picked_face as face_at, surface_point
            found = surface_point(face_at(shape, point, way), point)
            facing = list(found[1]) if isinstance(found, (tuple, list)) and len(found) > 1 else [0.0, 0.0, 1.0]
        size = {'radius': row['radius_m'], 'centre': _foot(point, row)} if row.get('type') == 'cylinder' else {}
        out.append((list(point), list(facing), row.get('type') in ('cylinder', 'cone', 'sphere', 'torus'), row.get('axis'), row.get('type'), size))
    return out


def _foot(point, row):
    """The place on the axis of a cylinder beside the point."""
    along = sum((p - a) * d for p, a, d in zip(point, row['axis_point_m'], row['axis']))
    return [a + along * d for a, d in zip(row['axis_point_m'], row['axis'])]


def _marked(raw, records):
    solid = dict(raw['solid'])
    solid['face_marks'] = [*(solid.get('face_marks') or []), *records]
    return solid


def op_surface_finish(raw):
    text = str(raw.get('roughness') or '').strip()
    found = FINISH.fullmatch(text)
    if not found or float(found[2]) <= 0:
        raise ValueError(f"Write the roughness as Ra 0.8, Rz 6.3 or N7 (got '{text}')")
    letter = (found[1] or 'Ra')
    letter = letter.upper() if letter.lower() == 'n' else letter.capitalize()
    word = f'{letter}{found[2]}' if letter == 'N' else f'{letter} {found[2]}'
    removal = str(raw.get('removal') or 'any')
    if removal not in ('any', 'required', 'not allowed'):
        raise ValueError('removal: any, required or not allowed')
    return _marked(raw, [{'kind': 'finish', 'point': p, 'facing': n, 'round': r, 'axis': a, 'text': word, 'process': str(raw.get('process') or '').strip(), 'removal': removal, **size}
                         for p, n, r, a, _, size in _faces(raw)])


def op_datum_feature(raw):
    letter = str(raw.get('letter') or '').strip().upper()
    if not re.fullmatch(r'[A-Z]{1,2}', letter) or letter in ('I', 'O', 'Q'):
        raise ValueError('A datum is one letter, A to Z, but not I, O or Q')
    if any(mark['kind'] == 'datum' and mark['letter'] == letter for mark in raw['solid'].get('face_marks') or []):
        raise ValueError(f'Datum {letter} is on this part already. Choose another letter')
    faces = _faces(raw)
    if len(faces) != 1:
        raise ValueError('A datum is on one face: click one')
    p, n, r, a, _, size = faces[0]
    return _marked(raw, [{'kind': 'datum', 'letter': letter, 'point': p, 'facing': n, 'round': r, 'axis': a, 'text': letter, **size}])


def op_geometric_tolerance(raw):
    kind = str(raw.get('characteristic') or '').strip().lower()
    if kind not in CHARACTERISTICS:
        raise ValueError(f"characteristic must be one of {', '.join(CHARACTERISTICS)}")
    group, needs_round, needs_flat = CHARACTERISTICS[kind]
    value, zone, material = float(raw.get('tolerance') or 0), str(raw.get('zone') or 'width'), str(raw.get('material') or 'none')
    if value <= 0:
        raise ValueError('The tolerance must be more than 0')
    if zone == 'diameter' and kind not in DIAMETER:
        raise ValueError(f'A {kind} zone has a width, not a diameter')
    if material not in ('none', 'M', 'L'):
        raise ValueError('material: none, M (maximum material) or L (least material)')
    if material != 'none' and kind not in MATERIAL:
        raise ValueError(f'{kind.capitalize()} takes no M or L')
    datums = []
    for text in raw.get('datums') or []:
        found = DATUM.fullmatch(str(text).strip().upper())
        if not found:
            raise ValueError(f"'{text}' is no datum: write A, or A(M)")
        datums.append((found[1], found[2] or ''))
    known = {mark['letter'] for mark in raw['solid'].get('face_marks') or [] if mark['kind'] == 'datum'}
    for letter, _ in datums:
        if letter not in known:
            raise ValueError(f'Datum {letter} is not on this part yet. Put it on a face first')
    if len({letter for letter, _ in datums}) != len(datums) or len(datums) > 3:
        raise ValueError('Give up to three different datums')
    if group == 'form' and datums:
        raise ValueError(f'{kind.capitalize()} is about the face alone and takes no datum')
    if group in ('direction', 'runout') or kind in ('concentricity', 'symmetry'):
        if not datums:
            raise ValueError(f'{kind.capitalize()} needs a datum to measure from')
    records, notes = [], []
    for p, n, r, a, shape, size in _faces(raw):
        if needs_round and not r:
            raise ValueError(f'{kind.capitalize()} is for a round face. This one is {"flat" if shape == "plane" else "not round"}')
        if needs_flat and shape != 'plane':
            raise ValueError(f'{kind.capitalize()} is for a flat face')
        if (zone == 'diameter' or material != 'none') and not r and kind != 'flatness':
            raise ValueError('A diameter zone, M and L are for a hole or a pin: click its round face')
        records.append({'kind': 'gdt', 'characteristic': kind, 'value': value, 'zone': zone, 'material': '' if material == 'none' else material,
                        'datums': [letter + (f'({cond})' if cond else '') for letter, cond in datums], 'point': p, 'facing': n, 'round': r, 'axis': a,
                        'text': frame_text(kind, value, zone, material, datums), **size})
    if kind == 'position' and not datums:
        notes.append('A position with no datum only places the holes of one pattern to each other')
    made = _marked(raw, records)
    if notes:
        made['warnings'] = [*(made.get('warnings') or []), *notes]
    return made


def _number(metres):
    return f'{metres * 1000:.4f}'.rstrip('0').rstrip('.')


def frame_text(kind, value, zone, material, datums):
    cells = [SYMBOLS[kind], ('\u00d8' if zone == 'diameter' else '') + _number(value) + ('' if material in ('none', '') else f'({material})'),
             *(letter + (f'({cond})' if cond else '') for letter, cond in datums)]
    return ' | '.join(cells)


def moved(records, trsf):
    """The marks after the rigid move (or mirror) that carried their part."""
    from OCP.gp import gp_Pnt, gp_Vec
    out = []
    for row in records:
        p = gp_Pnt(*row['point']).Transformed(trsf)
        turn = lambda v: None if v is None else (lambda w: [w.X(), w.Y(), w.Z()])(gp_Vec(*v).Transformed(trsf))
        facing, axis = turn(row.get('facing')), turn(row.get('axis'))
        size = math.hypot(*facing) if facing else 1.0
        centre = gp_Pnt(*row['centre']).Transformed(trsf) if row.get('centre') else None
        out.append({**row, **({'centre': [centre.X(), centre.Y(), centre.Z()]} if centre else {}), 'point': [p.X(), p.Y(), p.Z()], 'facing': [c / size for c in facing] if facing else None, 'axis': axis})
    return out


def lost(shape, records, reach=2e-5):
    """The marks whose face is gone: no face of the finished part is at their place any more."""
    from mtstudio.kernel.geometry_measure import _gap, _vertex
    return [row for row in records if _gap(_vertex(row['point']), shape) > reach]
