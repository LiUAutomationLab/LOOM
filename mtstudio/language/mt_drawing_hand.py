"""Dimensions and symbols a person puts on a sheet by hand (dimensioning audit DM-157), as lines of the drawing's annotations:
  dim D1 between (0 mm, 0 mm, 5 mm) and (60 mm, 0 mm, 5 mm) in V1 along x;
  radius R1 at (4 mm, 0 mm, 5 mm) in V2;   diameter D2 at ...;   chamfer C1 at ...;
  datum A at (...) in V1;   finish "Ra 0.8" at (...) in V1;   gdt flatness 0.1 mm at (...) in V1;   gdt position 0.2 mm diameter M to A B at (...) in V2;
  leader "Mark the part number here" at (...) in V1;
  hole H1 at (...) in V2;   edge "-0.3" at (...) in V1;   balloon B1 at (...) in V1;      what the hole is, the edge by ISO 13715, the number in the parts list
A place is a point on the part, in model coordinates."""
from __future__ import annotations

import re

KINDS = ('dim', 'radius', 'diameter', 'chamfer', 'datum', 'finish', 'gdt', 'leader', 'hole', 'edge', 'balloon')
FORMS = {'dim': 'dim D1 between (x, y, z) and (x, y, z) in V1 along x;', 'radius': 'radius R1 at (x, y, z) in V1;', 'diameter': 'diameter D1 at (x, y, z) in V1;',
         'chamfer': 'chamfer C1 at (x, y, z) in V1;', 'datum': 'datum A at (x, y, z) in V1;', 'finish': 'finish "Ra 0.8" at (x, y, z) in V1;',
         'gdt': 'gdt position 0.2 mm diameter M to A B at (x, y, z) in V1;', 'leader': 'leader "text" at (x, y, z) in V1;',
         'hole': 'hole H1 at (x, y, z) in V1;', 'edge': 'edge "-0.3" at (x, y, z) in V1;', 'balloon': 'balloon B1 at (x, y, z) in V1;'}

EDGE = re.compile(r'[-+\u00b1]\d+(\.\d+)?( [-+]\d+(\.\d+)?)?')


def read(tokens: list[str], length3, length) -> dict:
    """One line as {'kind', 'id', 'points' (mm), 'view', ...}; ValueError with how it is written."""
    kind, rest = tokens[0], list(tokens[1:])
    wrong = ValueError(f'it is written: {FORMS[kind]}')
    row = {'kind': kind, 'id': '', 'points': [], 'view': None, 'along': None}
    if 'along' in rest:
        place = rest.index('along')
        if kind != 'dim' or rest[place + 1:place + 2] not in (['x'], ['y'], ['z']):
            raise wrong
        row['along'] = rest[place + 1]
        del rest[place:place + 2]
    if len(rest) >= 2 and rest[-2] == 'in':
        row['view'] = rest[-1]
        del rest[-2:]
    if kind == 'dim':
        if len(rest) != 5 or rest[1] != 'between' or rest[3] != 'and':
            raise wrong
        row['id'], row['points'] = rest[0], [length3(rest[2]), length3(rest[4])]
        return row
    if len(rest) < 3 or rest[-2] != 'at':
        raise wrong
    row['points'], said = [length3(rest[-1])], rest[:-2]
    if kind in ('finish', 'leader', 'edge'):
        if len(said) != 1 or not said[0].startswith('"'):
            raise wrong
        row['id'] = row['text'] = said[0][1:-1].replace('\\"', '"')
        if not row['text'].strip():
            raise wrong
        if kind == 'edge' and not EDGE.fullmatch(row['text'].strip()):
            raise ValueError('an edge is a number in mm: -0.3 (broken by up to 0.3), +0.2 (a burr of up to 0.2), or two limits: -0.1 -0.5')
    elif kind == 'gdt':
        datums = said[said.index('to') + 1:] if 'to' in said else []
        said = said[:said.index('to')] if 'to' in said else said
        number = next((place for place, word in enumerate(said) if re.match(r'\d', word)), None)
        if not number:
            raise wrong
        row.update(characteristic=' '.join(said[:number]).replace('-', ' '), value=length(said[number]), datums=datums, zone='width', material='none')
        for word in said[number + 1:]:
            if word == 'diameter':
                row['zone'] = 'diameter'
            elif word in ('M', 'L'):
                row['material'] = word
            else:
                raise wrong
        row['id'] = row['characteristic']
    elif len(said) != 1 or not re.fullmatch(r'[A-Za-z]\w*', said[0]):
        raise wrong
    else:
        row['id'] = said[0]
    return row


def write(row: dict) -> str:
    """The line of a row, without its semicolon (the buttons of the sheet write it)."""
    from_mm = lambda c: f'{c:.3f}'.rstrip('0').rstrip('.').replace('-0', '0') if abs(c) < 5e-4 else f'{c:.3f}'.rstrip('0').rstrip('.')
    place = lambda p: '(' + ', '.join(f'{from_mm(c)} mm' for c in p) + ')'
    tail = (f' in {row["view"]}' if row.get('view') else '') + (f' along {row["along"]}' if row.get('along') else '')
    if row['kind'] == 'dim':
        return f'dim {row["id"]} between {place(row["points"][0])} and {place(row["points"][1])}{tail}'
    said = row.get('id', '')
    if row['kind'] in ('finish', 'leader', 'edge'):
        text = str(row.get('text') or '').replace('"', "'").replace('\n', ' ').strip()
        said = f'"{text}"'
    elif row['kind'] == 'gdt':
        said = ' '.join([row['characteristic'].replace(' ', '-'), f'{row["value"]:g} mm', *(['diameter'] if row.get('zone') == 'diameter' else []), *([row['material']] if row.get('material') in ('M', 'L') else []),
                         *(['to', *row['datums']] if row.get('datums') else [])])
    return f'{row["kind"]} {said} at {place(row["points"][0])}{tail}'
