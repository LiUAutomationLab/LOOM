"""The drawing sheet of a wiring harness (gap audit 2026-12-13, TR-125): the harness laid flat with every length, the wire list and a pin table for each
connector, in a frame with a title block. The same display list as every drawing, so SVG, PDF and DXF come from one layout.

The board is drawn to a standard scale; the segments have their true length at that scale. A harness with several in the model gets one board each, side by side in
the one drawing area, one scale for all."""
from __future__ import annotations

import math
from fractions import Fraction

from mtstudio.kernel.drawing_sheet import (NOTE_SIZE, STANDARD_SCALES, DisplayList, default_fields, draw_frame, draw_notes, draw_table, draw_title_block, frame_rect,
                                           notes_layout, scale_label, sheet_box, tables_layout, text_width, title_block_height)
from mtstudio.kernel.drawing_standards import beside, papers, title_block

GAP = 8.0
LEAST_BOARD = (110.0, 80.0)


def _table(title, columns, rows, left):
    """A table of text whose columns are as wide as their longest words."""
    widths = [max(text_width(text, NOTE_SIZE) for text in (name, *[row[k] for row in rows])) + 4.0 for k, name in enumerate(columns)]
    widths[-1] += max(0.0, text_width(title, NOTE_SIZE) * 1.1 + 2.0 - sum(widths))      # the bold title fits over its table
    return {'title': title, 'columns': columns, 'rows': rows, 'widths': widths, 'left': left, 'role': 'harness'}


def tables_of(models):
    out, several = [], len(models) > 1
    for name, m in sorted(models.items()):
        head = f'{name}: ' if several else ''
        rows = [[w['label'], w['from'], w['fromPin'], w['to'], w['toPin'], w['cable'], w.get('colorName') or '', f"{w['length'] * 1000:.0f}", w['signal']] for w in m['wires']]
        if rows:
            out.append(_table(f'{head}Wires', ['Wire', 'From', 'Pin', 'To', 'Pin', 'Type', 'Colour', 'mm', 'Signal'], rows, [True] * 7 + [False, True]))
        by_label = {w['label']: w for w in m['wires']}
        for c in m['connectors']:
            names = c.get('pinNames') or [str(k + 1) for k in range(c['pins'])]
            pins = [[pin, c['wires'].get(pin, '-'), by_label[c['wires'][pin]]['signal'] if pin in c['wires'] else ''] for pin in names]
            title = f"{head}{c['node']}: {c['housing']}" + (f" {c['part']}" if c['part'] else '')
            out.append(_table(title, ['Pin', 'Wire', 'Signal'], pins, [True, True, True]))
    return out


def _columns(blocks, frame, keep_top):
    """The tables in columns from the right, the first column down to the title block: ([(block, left, bottom)], the left edge of the room they take)."""
    x0, y0, x1, y1 = frame
    right, floor, top, placed, widest = x1 - 3.0, keep_top + GAP, y1 - 6.0, [], 0.0
    for block in blocks:
        if top - block['h'] < floor and widest:
            right, floor, top, widest = right - widest - GAP, y0 + GAP, y1 - 6.0, 0.0
        if top - block['h'] < floor:
            return None
        placed.append((block, right - block['w'], top - block['h']))
        widest, top = max(widest, block['w']), top - block['h'] - GAP / 2
    return placed, right - widest - GAP


def compose_harness_sheet(meshes, name, size='auto', orientation=None, scale='auto', fields=None, notes=(), standard='ISO', projection='first', template=None):
    from mtstudio.kernel.geometry_harness import _models, board_layout
    models = _models(meshes)
    boards = [(title, m, *board_layout(m)) for title, m in sorted(models.items())]
    blocks = tables_layout(tables_of(models))
    template = template or title_block(standard)
    for paper in (papers(standard)[1:] if size == 'auto' else (size,)):
        width, height, facing = sheet_box(paper, orientation or 'landscape')
        frame = frame_rect(width, height, paper)
        rows, note_height = notes_layout(list(notes), template['width'])
        head = frame[1] + title_block_height(template) + (note_height + 2 if rows else 0)
        found = _columns(blocks, frame, head)
        if not found:
            continue
        placed, edge = found
        # the board: the paper left of the tables, or left of them and above the title block when they are narrower than it
        options = [(frame[0] + GAP, frame[1] + GAP, min(edge, frame[2] - template['width'] - GAP), frame[3] - GAP), (frame[0] + GAP, head + GAP, edge, frame[3] - GAP)]
        area = max(options, key=lambda r: max(0.0, r[2] - r[0]) * max(0.0, r[3] - r[1]))
        if area[2] - area[0] >= LEAST_BOARD[0] and area[3] - area[1] >= LEAST_BOARD[1]:
            break
    else:
        raise ValueError('The wire list and pin tables do not fit the sheet' + ('' if size == 'auto' else f' size {size}: choose a larger one, or auto'))

    pad = (26.0, 12.0)      # room for the node names at the ends
    extents = []
    for _, _, position, _ in boards:
        xs, ys = [p[0] for p in position.values()], [p[1] for p in position.values()]
        extents.append((min(xs), min(ys), max(xs), max(ys)))
    share = (area[2] - area[0]) / len(boards)
    room = lambda s: all((e[2] - e[0]) * 1000 * s <= share - 2 * pad[0] and (e[3] - e[1]) * 1000 * s <= area[3] - area[1] - 2 * pad[1] for e in extents)
    if scale == 'auto':
        chosen = next((s for s in sorted(STANDARD_SCALES, reverse=True) if s <= 1 and room(float(s))), min(STANDARD_SCALES))
    else:
        chosen = scale if isinstance(scale, Fraction) else Fraction(scale)
    warnings = [] if room(float(chosen)) else [f'The harness is longer than the sheet at {scale_label(chosen)}: choose a larger sheet or another scale']

    out = DisplayList(upright=standard == 'ASME')
    zones = draw_frame(out, paper, width, height)
    values = {**default_fields(name, meshes), 'drawing.documentType': 'Wiring harness', 'part.material': '-', **(fields or {})}
    for key in ('drawing.scale', 'sheet.scale'):
        values[key] = scale_label(chosen)
    values['sheet.size'] = paper
    draw_title_block(out, template, (frame[2], frame[1]), values, projection)
    if rows:
        draw_notes(out, rows, frame[2] - template['width'], frame[1] + title_block_height(template) + 2, note_height)
    for number, (block, left, bottom) in enumerate(placed, 1):
        draw_table(out, number, block, left, bottom)
    for k, ((title, m, position, lines), e) in enumerate(zip(boards, extents)):
        middle = (area[0] + share * (k + 0.5), (area[1] + area[3]) / 2)
        s = float(chosen) * 1000
        put = lambda p: (middle[0] + (p[0] - (e[0] + e[2]) / 2) * s, middle[1] - (p[1] - (e[1] + e[3]) / 2) * s)
        if len(boards) > 1:
            out.text((area[0] + share * k + 2, area[3] - 4), title, NOTE_SIZE, 'text', 'harness', bold=True)
        for a, b, segment in lines:
            p, q = put(a), put(b)
            role = f"harness:{segment['name']}"
            out.line(p, q, max(0.7, min(4.0, segment['diameter'] * s)), 'visible', role)
            along = math.atan2(q[1] - p[1], q[0] - p[0])
            if abs(along) > math.pi / 2:
                along -= math.copysign(math.pi, along)      # read from the bottom or the right
            off = 3.0 + segment['diameter'] * s / 2 if segment['diameter'] * s < 4 else 5.0
            spot = ((p[0] + q[0]) / 2 - math.sin(along) * off, (p[1] + q[1]) / 2 + math.cos(along) * off)
            words = f"{segment['length'] * 1000:.0f}" + (f"  {segment['covering']}" if segment.get('covering') else '')
            if text_width(words, 2.5) > math.dist(p, q) and segment.get('covering'):
                words = f"{segment['length'] * 1000:.0f}"
            if out.upright:
                n = (-math.sin(along), math.cos(along))
                far = off - 3.0 + beside(n, text_width(words, 2.5), 2.5, 1.5)
                out.text(((p[0] + q[0]) / 2 + n[0] * far, (p[1] + q[1]) / 2 + n[1] * far - 1.25), words, 2.5, 'dimension', role, anchor='middle')
            else:
                out.text(spot, words, 2.5, 'dimension', role, anchor='middle', rotate=math.degrees(along))
        ends = {c['node'] for c in m['connectors']}
        joined = {splice['node'] for splice in m.get('splices') or []}
        for node, p in position.items():
            x, y = put(p)
            if node in ends:
                out.rect(x - 3.0, y - 3.0, x + 3.0, y + 3.0, 0.5, 'visible', f'harness:{node}')
            elif node in joined:
                out.polygon([(x - 2.2, y), (x, y + 2.2), (x + 2.2, y), (x, y - 2.2)], 'visible', f'harness:{node}')
            else:
                out.circle((x, y), 1.8, 0.5, 'visible', f'harness:{node}')
            ways = [math.atan2(w[1] - y, w[0] - x) for a, b, _ in lines for v, w in ((put(a), put(b)), (put(b), put(a))) if math.dist(v, p_ := (x, y)) < 1e-6 and math.dist(w, p_) > 1e-6]
            apart = lambda turn: min((abs(math.remainder(turn - way, 2 * math.pi)) for way in ways), default=math.pi)
            turn = max((math.pi * k / 2 for k in (3, 1, 0, 2)), key=lambda t: round(apart(t), 6))      # below, above, right, left: where no segment runs
            spot, anchor = {3: ((x, y - 8.0), 'middle'), 1: ((x, y + 4.8), 'middle'), 0: ((x + 5.0, y - 1.75), 'start'), 2: ((x - 5.0, y - 1.75), 'end')}[round(turn / (math.pi / 2))]
            out.text(spot, node, NOTE_SIZE, 'text', f'harness:{node}', anchor=anchor, bold=True)
    missing = [n for _, m, position, _ in boards for n in m['nodes'] if n not in position]
    if missing:
        warnings.append(f"Not on the board, as no segment joins them: {', '.join(missing)}")
    loops = [s['name'] for _, m, _, lines in boards for s in m['segments'] if s['name'] not in {line[2]['name'] for line in lines} and s['a'] not in missing]
    if loops:
        warnings.append(f"Not on the board, as they close a loop: {', '.join(loops)}")
    warnings += [w for m in models.values() for w in m.get('warnings') or []]
    return {'size': paper, 'orientation': facing, 'width': width, 'height': height, 'projection': projection, 'scale': chosen, 'scale_label': scale_label(chosen), 'iso_scale': None,
            'views': [], 'zones': zones, 'frame': frame, 'title_block': (frame[2] - template['width'], frame[1], frame[2], frame[1] + title_block_height(template)),
            'notes': None, 'fields': values, 'items': out.items, 'line_group': (0.5, 0.25), 'warnings': warnings, 'title': name, 'dimensions': 'none', 'redraw': None,
            'board': area}
