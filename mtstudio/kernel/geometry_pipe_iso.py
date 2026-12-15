"""The isometric drawing of a pipe line: the pipe, the symbols of its fittings, the lengths between them, the spool numbers, a parts list and a cut list, in a
frame with a title block (audit TR-114, 2026-12-14).

Drawn to scale in isometric axes (x to the lower right, y to the upper right, z up). A pipe is drawn to the corner of its elbows and lengths are given from
corner to corner, tee centre, flange face or pipe end, as piping isometrics do. `compose_piping_sheet` makes one sheet as the display list every drawing is
(SVG, PDF and DXF come from it): a drawing with `views { piping; }`. `isometric` is the export: a sheet for every line, one under the other."""
from __future__ import annotations

import math
import re
from fractions import Fraction

from mtstudio.kernel.drawing_sheet import (NOTE_SIZE, STANDARD_SCALES, DisplayList, default_fields, draw_frame, draw_notes, draw_table, draw_title_block, frame_rect,
                                           notes_layout, scale_label, sheet_box, tables_layout, text_width, title_block_height)
from mtstudio.kernel.drawing_standards import beside, papers, title_block
from mtstudio.kernel.geometry_pipe_outputs import components, joints, spools
from mtstudio.kernel.harness_sheet import GAP, _columns, _table

COS, SIN = math.cos(math.radians(30)), math.sin(math.radians(30))
DRAWN = ('valve', 'instrument', 'inline', 'reducer')      # a symbol of their own in place of the pipe
PAD = 24.0      # paper round the pipe for the lengths and the tags


def _flat(p):
    return (p[0] + p[1]) * COS, (p[1] - p[0]) * SIN + p[2]      # right, up


def _legs(rows):
    """The centre lines: [(from, to)], each elbow drawn to its corner, and the points lengths are measured between."""
    legs, marks = [], []
    for row in rows:
        ends = [place for place, _, _ in row['ends']]
        if row['kind'] == 'straight':
            legs.append((ends[0], ends[1]))
            marks += [place for place, _, joint in row['ends'] if joint]
        elif row['kind'] == 'bend':
            legs += [(ends[0], row['centre']), (row['centre'], ends[1])]
            marks.append(row['centre'])
        elif row['branch']:
            legs += [(a, b) for a, b in zip(ends, ends[1:])] + [(row['centre'], row['branch'][0])]
            marks += [row['centre'], row['branch'][0]]
        elif len(ends) == 2 and row['kind'] not in ('gasket', 'coupling'):
            legs.append((ends[0], ends[1]))
            marks += ends
        elif ends and row['kind'] != 'gasket':
            marks.append(ends[0])
    return legs, marks


def _chains(legs, marks, welds):
    """The straight stretches with the points on them to measure between: [(points in order)]. A plain weld in a straight is not measured to."""
    unit = lambda a, b: [(y - x) / math.dist(a, b) for x, y in zip(a, b)]
    lines = []
    for a, b in legs:
        if math.dist(a, b) < 1e-6:
            continue
        d = unit(a, b)
        for line in lines:
            o, w, spans = line
            turn = abs(sum(x * y for x, y in zip(d, w)))
            t = sum((x - y) * z for x, y, z in zip(a, o, w))
            off = math.dist(a, [p + t * q for p, q in zip(o, w)])
            if turn > 1 - 1e-9 and off < 1e-5:
                spans += [t, sum((x - y) * z for x, y, z in zip(b, o, w))]
                break
        else:
            lines.append((a, d, [0.0, math.dist(a, b)]))
    out = []
    for o, w, spans in lines:
        low, high, on = min(spans), max(spans), [min(spans), max(spans)]
        for mark in marks:
            t = sum((x - y) * z for x, y, z in zip(mark, o, w))
            if low < t < high and math.dist(mark, [p + t * q for p, q in zip(o, w)]) < 1e-5 and not any(math.dist(mark, weld) < 1e-4 for weld in welds):
                on.append(t)
        places = []
        for t in sorted(on):
            if not places or t - places[-1] > 5e-4:
                places.append(t)
        out.append([[p + t * q for p, q in zip(o, w)] for t in places])
    return out


def lines_of(meshes):
    """{line tag: its pieces}, the lines that have pipe in them."""
    rows, by_line = components(meshes), {}
    spools(rows)
    for row in rows:
        by_line.setdefault(row['line'] or '(untagged)', []).append(row)
    return {line: members for line, members in sorted(by_line.items()) if any(row['kind'] in ('straight', 'bend') for row in members)}


def _tables(rows):
    counts, words = {}, {}
    for row in rows:
        if row['kind'] == 'bolt':
            key, quantity, text = row['bolt']['number'], row['bolt']['quantity'], row['bolt']['description']
        elif row['kind'] == 'bolting':
            continue
        elif row['kind'] == 'straight' or row.get('bent'):
            key, quantity, text = row['code'], row['length'], row['description']
        else:
            key, quantity, text = row['code'], 1, row['description']
        counts[key], words[key] = counts.get(key, 0) + quantity, text
    parts = [[f'{value:.2f} m' if isinstance(value, float) else f'{value}', words[key]] for key, value in counts.items()]
    cuts = [[row['spool'], f"{row['length'] * 1000:.1f}"] for row in rows if row['kind'] == 'straight' and not row.get('bent')]
    out = [_table('Parts', ['Number', 'What'], parts, [False, True])]
    if cuts:
        out.append(_table('Pipe, cut lengths', ['Spool', 'mm'], cuts, [True, False]))
    for table in out:
        table['role'] = 'piping'
    return out


def _draw(out, rows, put):
    """The pipe, its symbols, lengths and names; `put` gives the place on the paper of a point in the model."""
    legs, marks = _legs(rows)
    legs = [leg for leg in legs if math.dist(*leg) > 1e-9]
    symbols = {(id(row['ends'][0][0]), id(row['ends'][1][0])) for row in rows if row['kind'] in DRAWN and len(row['ends']) == 2}
    for a, b in legs:
        if (id(a), id(b)) not in symbols:
            out.line(put(a), put(b), 0.7, 'visible', 'piping')

    def side(a, b):
        """Along a leg on the paper, and square to it."""
        (ax, ay), (bx, by) = put(a), put(b)
        long = math.hypot(bx - ax, by - ay) or 1.0
        return (bx - ax) / long, (by - ay) / long, -(by - ay) / long, (bx - ax) / long

    def slanted(ax, ay, bx, by):      # words beside a leg start where the leg runs away from them
        return 'end' if (bx - ax) * (by - ay) > 0 else 'start'
    welds = [place for place, _, a, b, welded in joints(rows) if welded]
    for place in welds:
        x, y = put(place)
        out.polygon([(x + 0.8 * math.cos(k * math.pi / 6), y + 0.8 * math.sin(k * math.pi / 6)) for k in range(12)], 'visible', 'piping:weld')
    for row in rows:
        ends, role = [place for place, _, _ in row['ends']], f"piping:{row['tag'] or row['kind']}"
        if row['kind'] in ('flange', 'blind') and ends:
            a, b = ends[0], ends[1] if len(ends) > 1 else next((other for leg in legs for other in leg if math.dist(other, ends[0]) > 1e-6), ends[0])
            if math.dist(a, b) < 1e-9:
                continue
            _, _, p, q = side(a, b)
            x, y = put(ends[-1])
            out.line((x - 2.6 * p, y - 2.6 * q), (x + 2.6 * p, y + 2.6 * q), 0.7 if row['kind'] == 'flange' else 1.2, 'visible', role)
        elif row['kind'] in DRAWN and len(ends) == 2:
            (ax, ay), (bx, by) = put(ends[0]), put(ends[1])
            u, v, p, q = side(*ends)
            if row['kind'] == 'instrument':
                r, long = 3.0, math.hypot(bx - ax, by - ay) / 2
                middle = ((ax + bx) / 2, (ay + by) / 2)
                out.circle(middle, r, 0.5, 'visible', role)
                if long > r:
                    out.line((ax, ay), (middle[0] - r * u, middle[1] - r * v), 0.7, 'visible', role)
                    out.line((bx, by), (middle[0] + r * u, middle[1] + r * v), 0.7, 'visible', role)
            elif row['kind'] == 'reducer':
                out.polyline([(ax + 2 * p, ay + 2 * q), (bx, by), (ax - 2 * p, ay - 2 * q)], 0.5, 'visible', role, closed=True)
            else:
                out.polyline([(ax + 2.4 * p, ay + 2.4 * q), (bx - 2.4 * p, by - 2.4 * q), (bx + 2.4 * p, by + 2.4 * q), (ax - 2.4 * p, ay - 2.4 * q)], 0.5, 'visible', role, closed=True)
            if row['tag']:
                out.text(((ax + bx) / 2, (ay + by) / 2 + 5.5), row['tag'], NOTE_SIZE, 'text', role, anchor=slanted(ax, ay, bx, by), bold=True)
        elif row['kind'] == 'support':
            x, y = put(row['at'])
            out.polyline([(x, y), (x - 1.6, y - 2.8), (x + 1.6, y - 2.8)], 0.35, 'visible', role, closed=True)
        elif row['kind'] == 'cap' and ends:
            x, y = put(ends[0])
            out.polygon([(x + 1.5 * math.cos(k * math.pi / 6), y + 1.5 * math.sin(k * math.pi / 6)) for k in range(12)], 'visible', role)
    for chain in _chains(legs, marks, welds):      # the lengths, below or to the right of the pipe
        level = 0
        for a, b in zip(chain, chain[1:]):
            (ax, ay), (bx, by) = put(a), put(b)
            _, _, p, q = side(a, b)
            if q > 1e-6 or (abs(q) < 1e-6 and p < 0):
                p, q = -p, -q
            words, off = f'{math.dist(a, b) * 1000:.0f}', 7.0
            fits = text_width(words, 2.5) + 1 < math.hypot(bx - ax, by - ay)
            level = 0 if fits else level % 3 + 1      # a number wider than its length stands further out, its neighbours at other distances
            out.line((ax + off * p, ay + off * q), (bx + off * p, by + off * q), 0.25, 'dimension', 'piping', part='dim')
            for x, y in ((ax, ay), (bx, by)):
                out.line((x + 3.2 * p, y + 3.2 * q), (x + (off + 1.2) * p, y + (off + 1.2) * q), 0.25, 'dimension', 'piping', part='ext')
            turn = math.atan2(by - ay, bx - ax)
            turn = turn - math.pi if turn > math.pi / 2 + 1e-6 else turn + math.pi if turn <= -math.pi / 2 + 1e-6 else turn
            up = (-math.sin(turn), math.cos(turn))
            far = off + 1.3 + (2.5 if up[0] * p + up[1] * q < 0 else 0.0) + 3.4 * level
            if out.upright:      # ASME: read from the bottom of the sheet
                far = off + beside((p, q), text_width(words, 2.5), 2.5) + 3.4 * level
                out.text(((ax + bx) / 2 + far * p, (ay + by) / 2 + far * q - 1.25), words, 2.5, 'dimension', 'piping', anchor='middle')
            else:
                out.text(((ax + bx) / 2 + far * p, (ay + by) / 2 + far * q), words, 2.5, 'dimension', 'piping', anchor='middle', rotate=math.degrees(turn))
    named = {}
    for row in rows:      # the spool number beside its longest piece
        if row['spool'] and row['kind'] == 'straight' and row['length'] > named.get(row['spool'], (0, None))[0]:
            named[row['spool']] = (row['length'], row)
    for number, (_, row) in named.items():
        (ax, ay), (bx, by) = put(row['ends'][0][0]), put(row['ends'][1][0])
        _, _, p, q = side(row['ends'][0][0], row['ends'][1][0])
        if q < -1e-6 or (abs(q) < 1e-6 and p > 0):
            p, q = -p, -q
        out.text(((ax + bx) / 2 + 2.5 * p, (ay + by) / 2 + 2.5 * q), number, NOTE_SIZE, 'text', f'piping:{number}', anchor=slanted(ax, ay, bx, by) if abs(q) > 1e-6 else 'end', bold=True)


def compose_piping_sheet(meshes, name, line=None, size='auto', orientation=None, scale='auto', fields=None, notes=(), found=None, standard='ISO', projection='first', template=None):
    """One sheet with the isometric of one pipe line: the one asked for, or the first of the model (the others are named in a warning)."""
    found = found or lines_of(meshes)
    if line is None:
        line = next(iter(found))
    if line not in found:
        raise ValueError(f"The model has no pipe line {line!r}. Its lines: {', '.join(found)}")
    rows, template = found[line], template or title_block(standard)
    blocks = tables_layout(_tables(rows))
    for paper in (papers(standard)[1:] if size == 'auto' else (size,)):
        width, height, facing = sheet_box(paper, orientation or 'landscape')
        frame = frame_rect(width, height, paper)
        noted, note_height = notes_layout(list(notes), template['width'])
        head = frame[1] + title_block_height(template) + (note_height + 2 if noted else 0)
        columns = _columns(blocks, frame, head)
        if not columns:
            continue
        placed, edge = columns
        options = [(frame[0] + GAP, frame[1] + GAP, min(edge, frame[2] - template['width'] - GAP), frame[3] - GAP), (frame[0] + GAP, head + GAP, edge, frame[3] - GAP)]
        area = max(options, key=lambda r: max(0.0, r[2] - r[0]) * max(0.0, r[3] - r[1]))
        if area[2] - area[0] >= 110 and area[3] - area[1] >= 80:
            break
    else:
        raise ValueError('The parts list does not fit the sheet' + ('' if size == 'auto' else f' size {size}: choose a larger one, or auto'))
    legs, _ = _legs(rows)
    flat = [_flat(p) for leg in legs for p in leg]
    x0, x1, y0, y1 = min(p[0] for p in flat), max(p[0] for p in flat), min(p[1] for p in flat), max(p[1] for p in flat)
    room = lambda s: (x1 - x0) * 1000 * s <= area[2] - area[0] - 2 * PAD and (y1 - y0) * 1000 * s <= area[3] - area[1] - 2 * PAD
    chosen = next((s for s in sorted(STANDARD_SCALES, reverse=True) if s <= 1 and room(float(s))), min(STANDARD_SCALES)) if scale == 'auto' else scale if isinstance(scale, Fraction) else Fraction(str(scale).replace(':', '/'))
    warnings = [] if room(float(chosen)) else [f'The line is longer than the sheet at {scale_label(chosen)}: choose a larger sheet or another scale']
    others = [other for other in found if other != line]
    out = DisplayList(upright=standard == 'ASME')
    zones = draw_frame(out, paper, width, height)
    values = {**default_fields(name, meshes), 'drawing.documentType': 'Piping isometric', 'part.material': '-', **(fields or {})}
    for key in ('drawing.scale', 'sheet.scale'):
        values[key] = scale_label(chosen)
    values['sheet.size'] = paper
    draw_title_block(out, template, (frame[2], frame[1]), values, projection)
    if noted:
        draw_notes(out, noted, frame[2] - template['width'], frame[1] + title_block_height(template) + 2, note_height)
    for number, (block, left, bottom) in enumerate(placed, 1):
        draw_table(out, number, block, left, bottom)
    out.text((frame[0] + GAP, frame[3] - GAP - 2), line, 5.0, 'text', 'piping', bold=True)
    middle, s = ((area[0] + area[2]) / 2, (area[1] + area[3]) / 2), float(chosen) * 1000

    def put(p):
        u, v = _flat(p)
        return middle[0] + (u - (x0 + x1) / 2) * s, middle[1] + (v - (y0 + y1) / 2) * s
    _draw(out, rows, put)
    corner = (frame[0] + 16, frame[1] + 16)      # the axes
    for axis, label in (((1, 0, 0), 'X'), ((0, 1, 0), 'Y'), ((0, 0, 1), 'Z')):
        u, v = _flat(axis)
        out.line(corner, (corner[0] + 8 * u, corner[1] + 8 * v), 0.35, 'text', 'piping')
        out.text((corner[0] + 11 * u, corner[1] + 11 * v - 1.2), label, 2.5, 'text', 'piping', anchor='middle')
    out.text((frame[0] + 32, frame[1] + 4), 'Lengths in mm. A dot is a weld.', 2.5, 'text', 'piping')
    return {'size': paper, 'orientation': facing, 'width': width, 'height': height, 'projection': projection, 'scale': chosen, 'scale_label': scale_label(chosen), 'iso_scale': None,
            'views': [], 'zones': zones, 'frame': frame, 'title_block': (frame[2] - template['width'], frame[1], frame[2], frame[1] + title_block_height(template)),
            'notes': None, 'fields': values, 'items': out.items, 'line_group': (0.5, 0.25), 'warnings': warnings, 'title': name, 'dimensions': 'none', 'redraw': None,
            'board': area, 'other_lines': others}


def isometric(meshes, name=''):
    """SVG: a sheet for every line tag, one under the other."""
    from mtstudio.kernel.drawing_render import render_svg
    found, body, top, wide = lines_of(meshes), [], 0.0, 0.0
    for line in found:
        sheet = compose_piping_sheet(meshes, name or 'Model', line, found=found)
        text = render_svg(sheet).decode('utf-8')
        body.append(re.sub(r'<svg ([^>]*?)width="[^"]*" height="[^"]*"', lambda m: f'<svg {m.group(1)}y="{top:g}" width="{sheet["width"]:g}" height="{sheet["height"]:g}"', text, count=1))
        top, wide = top + sheet['height'] + 10, max(wide, sheet['width'])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{wide:g}mm" height="{top - 10:g}mm" viewBox="0 0 {wide:g} {top - 10:g}">' + ''.join(body) + '</svg>\n').encode('utf-8')
