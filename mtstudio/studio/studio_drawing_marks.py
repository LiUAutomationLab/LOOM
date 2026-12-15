"""Puts a size or a symbol on a drawing where a person clicked on the sheet (dimensioning audit DM-157): finds the view and the place on the part, and writes the line."""
from __future__ import annotations

import re

NAMES = {'dim': 'D', 'radius': 'R', 'diameter': 'D', 'chamfer': 'C', 'hole': 'H', 'balloon': 'B'}


def _view_at(frames, spot, kind):
    """The view a click is in: a little outside its outline counts, and the view picture whose middle is nearest wins."""
    inside = []
    for frame in frames.values():
        x0, y0, x1, y1 = frame.rect
        if frame.kind in ('view', 'section', 'aux') and x0 - 4 <= spot[0] <= x1 + 4 and y0 - 4 <= spot[1] <= y1 + 4:
            inside.append((abs((x0 + x1) / 2 - spot[0]) + abs((y0 + y1) / 2 - spot[1]), frame))
    if not inside:
        raise ValueError('Click on the part in one of the flat views')
    return min(inside, key=lambda row: row[0])[1]


def place(root, payload: dict) -> dict:
    """payload {source_path, source, kind, spots: [[x, y], ...] (paper mm from the lower left), along, text, characteristic, value (mm), zone, material, datums, letter}.
    Returns {'line', 'view', 'found'}: the statement to add to the annotations. With `find` true only where the click lands."""
    from mtstudio.kernel.drawing_hand import pick
    from mtstudio.language.mt_drawing import parse_drawing
    from mtstudio.language.mt_drawing_hand import KINDS, write
    from mtstudio.studio.studio_drawings import _sheet_of
    kind, spots = str(payload.get('kind') or ''), payload.get('spots') or []
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    if len(spots) != (2 if kind == 'dim' and not payload.get('find') else 1):
        raise ValueError('Click two places on the part' if kind == 'dim' else 'Click one place on the part')
    source = payload['source']
    _, sheet = _sheet_of(root, payload.get('source_path') or None, source)
    frames = sheet.get('frames') or {}
    if not frames:
        raise ValueError('This sheet has no views of a part to put a size on')
    spots = [(float(x), float(y)) for x, y in spots]
    frame, points, found = _view_at(frames, spots[0], kind), [], []
    for spot in spots:
        hit = pick(sheet['compound'], frame, spot, kind)
        if hit is None:
            raise ValueError('There is no round edge there. Click on the circle or the arc' if kind in ('radius', 'diameter', 'hole') else 'There is nothing of the part there. Click on a line or a corner')
        points.append([c * 1000 for c in hit[0]])
        found.append(hit[1])
    reply = {'view': frame.id, 'found': found, 'places': [list(frame.paper(frame.local([c / 1000 for c in point]))) for point in points]}
    if payload.get('find'):
        return reply
    if kind == 'dim' and max(abs(a - b) for a, b in zip(*points)) < 1e-4:
        raise ValueError('That is the same place twice')
    row = {'kind': kind, 'view': frame.id, 'points': points, 'along': None}
    along = str(payload.get('along') or '')
    if kind == 'dim' and along in ('across', 'up'):      # across or up on the paper, as the axis of the part that lies that way
        want = 'h' if along == 'across' else 'v'
        row['along'] = next((axis for axis in 'xyz' if (frame.along(axis) or ('', 0))[0] == want), None)
        if row['along'] is None:
            raise ValueError('This view is turned: only the straight distance can be given')
    if kind in NAMES:
        used, number = set(re.findall(r'\b[A-Z]\d+\b', source)), 1
        while f'{NAMES[kind]}{number}' in used:
            number += 1
        row['id'] = f'{NAMES[kind]}{number}'
    elif kind == 'datum':
        taken = {item['text'] for item in sheet['items'] if item['kind'] == 'text' and ':facemark:' in (item.get('role') or '')}      # the letters on the model's own faces
        row['id'] = str(payload.get('letter') or '').strip().upper() or next(letter for letter in 'ABCDEFGHJKLMNPRSTUVWXYZ' if letter not in taken and not re.search(rf'\bdatum {letter}\b', source))
    elif kind == 'gdt':
        row.update(characteristic=str(payload.get('characteristic') or 'flatness'), value=float(payload.get('value') or 0), zone=str(payload.get('zone') or 'width'),
                   material=str(payload.get('material') or 'none'), datums=[str(text).strip().upper() for text in payload.get('datums') or [] if str(text).strip()])
    else:
        row['text'] = str(payload.get('text') or '')
        if not row['text'].strip():
            raise ValueError({'finish': 'Write the roughness first', 'edge': 'Write the edge first, such as -0.3'}.get(kind, 'Write the note first'))
    reply['line'] = write(row)
    from mtstudio.studio.studio_drawings import render_drawing
    tried = with_line(source, reply['line'])
    problems = parse_drawing(tried)['problems']
    before = set(render_drawing(root, payload.get('source_path') or None, source=source)['warnings'])
    said = problems or [text for text in render_drawing(root, payload.get('source_path') or None, source=tried)['warnings'] if text not in before and 'is not on the sheet' in text]
    if said:
        raise ValueError(said[0])
    return {**reply, 'source': tried}


def with_line(source: str, line: str) -> str:
    """The source with one more line in its annotations (the same edit ui/src/drawing/drawingSource.js makes)."""
    found = re.search(r'(^|\n)([ \t]*)annotations\s*\{([^{}]*)\}', source)
    end = '\r\n' if '\r\n' in source else '\n'
    if not found:
        last = source.rfind('}')
        return f'{source[:last].rstrip()}{end}  annotations {{ {line}; }}{end}{source[last:]}'
    body = found[3]
    added = f'{body.rstrip()}{end}{found[2]}  {line};{end}{found[2]}' if '\n' in body else f'{body.rstrip()} {line}; '
    return source[:found.start(3)] + added + source[found.end(3):]
