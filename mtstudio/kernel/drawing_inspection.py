"""The list of sizes to measure (dimensioning audit DM-150): every size, hole, datum and tolerance frame on a sheet gets a number, with its limits, for the measuring room.
`inspection on;` in the annotations draws the numbers on the sheet too, and the list (CSV) uses the same ones."""
from __future__ import annotations

import csv
import io
import re

COLUMNS = ('No.', 'View', 'Feature', 'On the sheet', 'Size (mm)', 'Smallest (mm)', 'Largest (mm)', 'Tolerance from', 'Measured', 'OK')
_SIZE = re.compile(r'^(?:\d+X\s+)?(\u00d8|R|S\u00d8)?(\d+(?:\.\d+)?)(.*)$')


def limits(text, general=''):
    """{'size', 'low', 'high', 'from'} in mm of what a dimension says, or None when it is no plain size (a thread, a note). `general` is the sheet's general tolerance."""
    from mtstudio.kernel import tolerances
    framed, text = text.startswith('['), text.strip('[]').strip()
    span = re.match(r'^(\u00d8|R)?(\d+(?:\.\d+)?) to (?:\u00d8|R)?(\d+(?:\.\d+)?)', text)
    if span:
        low, high = float(span[2]), float(span[3])
        return {'size': (low + high) / 2, 'low': low, 'high': high, 'from': 'the size'}
    found = _SIZE.match(text)
    if not found or re.match(r'\s*[xX\u00d7]\s*\d', found[3]) and not found[1]:
        return None
    size, rest = float(found[2]), found[3].strip()
    if framed:
        return {'size': size, 'low': None, 'high': None, 'from': 'exact, see the tolerance frame'}
    words = rest.split()
    for count in (2, 1):
        if len(words) < count:
            continue
        try:
            told = tolerances.read(' '.join(words[:count]).replace('/', ' ') if count == 1 and '/' in words[0] and words[0][0] in '+-' else ' '.join(words[:count]), size / 1000)
        except ValueError:
            continue
        if told:
            low, high = tolerances.bounds(told, size / 1000)
            return {'size': size, 'low': None if low == -float('inf') else low * 1000, 'high': None if high == float('inf') else high * 1000, 'from': told.get('text') or words[0]}
    grade = re.search(r'ISO\s*2768\s*-?\s*([fmcv])', str(general or ''), re.I)
    if grade and size:
        try:
            spread = tolerances.iso_2768(size / 1000, grade[1].lower()) * 1000
            return {'size': size, 'low': size - spread, 'high': size + spread, 'from': f'ISO 2768-{grade[1].lower()}'}
        except ValueError:
            pass
    return {'size': size, 'low': None, 'high': None, 'from': ''}


def number(annotator, general='', draw=False):
    """The numbered rows of a dimensioned sheet, in reading order of the views; with `draw` each number is put beside its size."""
    texts = {}
    for entity in annotator.out.items:
        if entity['kind'] == 'text' and entity.get('role'):
            texts.setdefault(entity['role'], []).append(entity)
    rows, seen = [], set()
    order = {frame.id: place for place, frame in enumerate(annotator.ordered())}
    shown = [row for row in annotator.report if row['status'] in ('shown', 'small') and row.get('role') and row['role'] in texts or row['feature'] in ('datum', 'geometric tolerance', 'surface finish') and row['status'] == 'shown']
    for row in sorted(shown, key=lambda row: order.get(row['view'], 99)):
        if row['role'] in seen:      # equal holes share one callout, and one number
            continue
        seen.add(row['role'])
        marked = row['feature'] in ('datum', 'geometric tolerance', 'surface finish')
        entity = (texts.get(row['role']) or [None])[0]
        text = row['quantity'] if marked else ' '.join(item['text'] for item in texts[row['role']])
        if any(entity_is_frame(annotator.out.items, row['role'])) and not marked:
            text = f'[{text}]'
        found = None if marked else limits(text, general)
        rows.append({'number': len(rows) + 1, 'view': row['view'] or '', 'feature': row['feature'], 'text': text, 'role': row['role'], **(found or {'size': None, 'low': None, 'high': None, 'from': ''})})
        if draw and entity:
            _balloon(annotator, entity, rows[-1]['number'])
    return rows


def entity_is_frame(entities, role):
    """Closed outlines drawn for a size: the frame of a theoretically exact one."""
    return (entity.get('closed') and len(entity.get('points') or ()) == 4 for entity in entities if entity.get('role') == role and entity['kind'] == 'polyline')


def _balloon(annotator, entity, value):
    """The number in a small circle, in the first free place beside the size."""
    from mtstudio.kernel.drawing_sheet import text_width
    x, y = entity['position']
    wide, high, radius = text_width(entity['text'], entity['size']), entity['size'], 3.0
    start = x - {'middle': wide / 2, 'end': wide}.get(entity.get('anchor'), 0.0)
    if entity.get('rotate'):
        low = y - {'middle': wide / 2, 'end': wide}.get(entity.get('anchor'), 0.0)
        spots = [(x - high / 2, low + wide + radius + 1), (x - high / 2, low - radius - 1), (x - high - radius - 1, y), (x + radius + 2, y)]
    else:
        spots = [(start + wide + radius + 1, y + high / 2), (start - radius - 1, y + high / 2), (start + wide / 2, y + high + radius + 1), (start + wide / 2, y - radius - 2)]
    taken = annotator.__dict__.setdefault('balloons', [])
    texts = annotator.__dict__.setdefault('balloon_texts', [_box(item) for item in annotator.out.items if item['kind'] == 'text'])
    _, near = annotator.segment_index()
    from mtstudio.kernel.drawing_layout import _seg_hits_rect, _segments
    lines = annotator.__dict__.setdefault('balloon_lines', [seg for item in annotator.out.items if item['layer'] == 'dimension' and item['kind'] in ('polyline', 'polygon')      # the lines and frames of the sizes and marks
                                                            for seg in _segments(item['points'], item['kind'] == 'polygon' or item.get('closed'))])
    best = None
    for px, py in spots + [(px + dx, py + dy) for px, py in spots for dx, dy in ((7, 0), (-7, 0), (0, 7), (0, -7))]:
        box = (px - radius, py - radius, px + radius, py + radius)
        if any(box[0] < t[2] and t[0] < box[2] and box[1] < t[3] and t[1] < box[3] for t in [*texts, *taken]):
            continue
        hits = sum(1 for seg in near(*box) if seg is not None and _seg_hits_rect(seg, box)) + sum(1 for seg in lines if _seg_hits_rect(seg, box))
        if best is None or hits < best[0]:
            best = (hits, px, py)
        if not hits:
            break
    _, px, py = best or (0, *spots[0])
    taken.append((px - radius, py - radius, px + radius, py + radius))
    annotator.out.circle((px, py), radius, annotator.narrow, 'dimension', f'inspection:{value}')
    annotator.out.text((px, py - 1.25), str(value), 2.5, 'dimension', f'inspection:{value}', anchor='middle')


def _box(entity):
    from mtstudio.kernel.drawing_sheet import text_width
    x, y = entity['position']
    wide, high = text_width(entity['text'], entity['size']), entity['size']
    back = {'middle': wide / 2, 'end': wide}.get(entity.get('anchor'), 0.0)
    return (x - high, y - back, x, y - back + wide) if entity.get('rotate') else (x - back, y, x - back + wide, y + high)


def table(rows) -> bytes:
    """The list as CSV, with empty columns for what is measured."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\r\n')
    writer.writerow(COLUMNS)
    number_text = lambda value: '' if value is None else f'{value:.4f}'.rstrip('0').rstrip('.')
    for row in rows:
        writer.writerow([row['number'], row['view'], row['feature'], row['text'], number_text(row['size']), number_text(row['low']), number_text(row['high']), row['from'], '', ''])
    return b'\xef\xbb\xbf' + out.getvalue().encode('utf-8')


def named_table(rows, stem):
    """The list as a file to download: (bytes, name, content type)."""
    if not rows:
        raise ValueError('There are no sizes on this sheet to list. Set dimensions auto.')
    return table(rows), f'{stem}_inspection.csv', 'text/csv; charset=utf-8'
