"""The symbols of the marks on a part's faces, on the sheet (audit DM-142, DM-143, DM-144): surface finish (ISO 21920-1), datum letters (ISO 5459) and
tolerance frames (ISO 1101). The signs are drawn with lines, so every sheet format has them whatever letters its font has."""
from __future__ import annotations

import math

SIZE = 2.5        # letters, mm
HIGH = 5.0        # a cell of the frame, mm


def _sign(out, kind, x, y, role, width):
    """The sign of a characteristic in the square cell whose lower left corner is x, y."""
    c, r = (x + HIGH / 2, y + HIGH / 2), 1.4
    at = lambda dx, dy: (c[0] + dx, c[1] + dy)
    line = lambda a, b: out.line(at(*a), at(*b), width, 'dimension', role)
    arc = lambda a, b, size=r, dy=0.0: out.polyline([at(size * math.cos(math.radians(d)), size * math.sin(math.radians(d)) + dy) for d in range(a, b + 1, 15)], width, 'dimension', role)
    if kind == 'straightness':
        line((-1.6, 0), (1.6, 0))
    elif kind == 'flatness':
        out.polyline([at(-1.8, -0.8), at(0.9, -0.8), at(1.8, 0.8), at(-0.9, 0.8)], width, 'dimension', role, closed=True)
    elif kind == 'roundness':
        out.circle(c, r, width, 'dimension', role)
    elif kind == 'cylindricity':
        out.circle(c, 0.9, width, 'dimension', role); line((-1.9, -1.2), (-0.7, 1.4)); line((0.7, -1.4), (1.9, 1.2))
    elif kind == 'line profile':
        arc(0, 180, 1.5, -0.7)
    elif kind == 'surface profile':
        arc(0, 180, 1.5, -0.7); line((-1.5, -0.7), (1.5, -0.7))
    elif kind == 'parallelism':
        line((-1.1, -1.3), (-0.1, 1.3)); line((0.1, -1.3), (1.1, 1.3))
    elif kind == 'perpendicularity':
        line((-1.5, -1.2), (1.5, -1.2)); line((0, -1.2), (0, 1.4))
    elif kind == 'angularity':
        line((-1.5, -1.2), (1.5, -1.2)); line((-1.5, -1.2), (1.1, 1.0))
    elif kind == 'position':
        out.circle(c, 1.0, width, 'dimension', role); line((-1.8, 0), (1.8, 0)); line((0, -1.8), (0, 1.8))
    elif kind == 'concentricity':
        out.circle(c, 1.5, width, 'dimension', role); out.circle(c, 0.8, width, 'dimension', role)
    elif kind == 'symmetry':
        line((-1.0, 0.9), (1.0, 0.9)); line((-1.7, 0), (1.7, 0)); line((-1.0, -0.9), (1.0, -0.9))
    else:
        for shift in ((0.0,) if kind == 'runout' else (-0.8, 0.8)):
            line((shift - 1.0, -1.3), (shift + 0.9, 1.2)); out.polygon([at(shift + 1.1, 1.5), at(shift + 0.1, 0.9), at(shift + 0.8, 0.4)], 'dimension', role)
        if kind == 'total runout':
            line((-1.8, -1.3), (0.2, -1.3))


def _cells(mark):
    from mtstudio.kernel.geometry_face_marks import _number
    return [('\u00d8' if mark['zone'] == 'diameter' else '') + _number(mark['value']), mark['material'], *mark['datums']]


def _wide(text):
    from mtstudio.kernel.drawing_sheet import text_width
    return max(HIGH, text_width(text, SIZE) + 2.0)


def width_of(mark):
    from mtstudio.kernel.drawing_sheet import text_width
    if mark['kind'] == 'datum':
        return _wide(mark['letter'])
    if mark['kind'] == 'finish':
        return 5.5 + text_width(mark['text'], SIZE) + 1.5 + (text_width(mark['process'], SIZE) if mark['process'] else 0.0)
    value, material, *datums = _cells(mark)
    return HIGH + _wide(value) + (4.0 if material else 0.0) + sum(_wide(text) for text in datums)


def _draw(out, mark, left, y, role, width):
    if mark['kind'] == 'datum':
        wide = _wide(mark['letter'])
        out.rect(left, y, left + wide, y + HIGH, width, 'dimension', role)
        out.text((left + wide / 2, y + (HIGH - SIZE) / 2), mark['letter'], SIZE, 'dimension', role, anchor='middle')
        return
    if mark['kind'] == 'finish':
        foot = (left + 1.8, y)
        out.polyline([(foot[0] - 1.45, y + 2.5), foot, (foot[0] + 2.9, y + 5.0)], width, 'dimension', role)
        if mark['removal'] == 'required':
            out.line((foot[0] - 1.45, y + 2.5), (foot[0] + 1.45, y + 2.5), width, 'dimension', role)
        elif mark['removal'] == 'not allowed':
            out.circle((foot[0], y + 1.7), 0.8, width, 'dimension', role)
        out.line((foot[0] + 2.9, y + 5.0), (left + width_of(mark), y + 5.0), width, 'dimension', role)
        out.text((left + 5.2, y + 1.6), mark['text'] + (f'  {mark["process"]}' if mark['process'] else ''), SIZE, 'dimension', role)
        return
    out.rect(left, y, left + width_of(mark), y + HIGH, width, 'dimension', role)
    _sign(out, mark['characteristic'], left, y, role, width)
    value, material, *datums = _cells(mark)
    x = left + HIGH
    for number, text in enumerate([value, *datums]):
        out.line((x, y), (x, y + HIGH), width, 'dimension', role)
        wide = _wide(text) + (4.0 if material and number == 0 else 0.0)
        out.text((x + 1.0, y + (HIGH - SIZE) / 2), text, SIZE, 'dimension', role)
        if material and number == 0:
            spot = (x + wide - 2.4, y + HIGH / 2)
            out.circle(spot, 1.6, width, 'dimension', role)
            out.text((spot[0], spot[1] - 1.0), material, 2.0, 'dimension', role, anchor='middle')
        x += wide


NAMES = {'finish': 'surface finish', 'datum': 'datum', 'gdt': 'geometric tolerance'}


def _best_frame(frames, mark):
    """The view that shows the face best: a round one seen along its axis, a flat one from its edge; else the first view."""
    if mark['round'] and mark.get('axis'):
        return next((frame for frame in frames if frame.looks_along(mark['axis'])), frames[0])
    n = mark.get('facing') or [0.0, 0.0, 1.0]
    return next((frame for frame in frames if abs(sum(a * b for a, b in zip(n, frame.n))) < 1e-6), frames[0])


def place(annotator, marks, gone=(), view=None):
    """Each mark with a leader from its face, in the view that shows the face best; the same finish or frame on several faces is drawn at each."""
    frames = annotator.ordered()
    for mark in marks:
        annotator.marked = number = getattr(annotator, 'marked', 0) + 1
        what, label = NAMES[mark['kind']], mark['text']
        if mark in gone:
            annotator.record(what, label, 'missing', detail='its face is gone from the finished part')
            annotator.problems.append(f'The {what} {label} is not on the sheet: its face is gone from the finished part.')
            continue
        if not frames:
            annotator.record(what, label, 'missing', detail='there is no view to put it in')
            continue
        frame = annotator.frames.get(view) or _best_frame(frames, mark)
        tip, role, wide = frame.paper(frame.local(tuple(mark['point']))), f'view:{frame.id}:facemark:{number}', width_of(mark)
        below = 0.0 if mark['kind'] == 'finish' else HIGH / 2      # a frame stands half under its leader's end: that half was not looked at, and a datum letter sat on the part
        seen_round = mark.get('centre') and frame.looks_along(mark['axis'])      # a hole or pin seen along its axis: the leader points at its centre, so the frame is about the axis
        spot = None
        if not seen_round:      # beside the view when a leader can get there without crossing it
            annotator.zones.append(frame.rect)
            spot = annotator.leader_spot(frame, tip, 0.0, wide, below)
            annotator.zones.remove(frame.rect)
            if spot is not None and math.dist(spot[0], spot[1]) > 25:
                spot = None
        if spot is None:
            spot = annotator.leader_spot(frame, frame.paper(frame.local(tuple(mark['centre']))), mark['radius'] * frame.scale, wide, below) if seen_round else annotator.leader_spot(frame, tip, 0.0, wide, below)
        if spot is None:
            x1, y1 = frame.rect[2], frame.rect[3]
            start, corner, left = tip, (x1 + 8, y1 - 8 * number), x1 + 8
        else:
            start, corner, left, right = spot
            left = left if corner[0] <= left + 1e-6 else corner[0] - wide
        y = corner[1] - (0.0 if mark['kind'] == 'finish' else HIGH / 2)
        annotator.out.line(start, corner, annotator.narrow, 'dimension', role, part='leader')
        if mark['kind'] == 'datum':      # the filled triangle stands on the face
            away = math.dist(start, corner) or 1.0
            ux, uy = (corner[0] - start[0]) / away, (corner[1] - start[1]) / away
            annotator.out.polygon([(start[0] - 1.2 * uy, start[1] + 1.2 * ux), (start[0] + 1.2 * uy, start[1] - 1.2 * ux), (start[0] + 2.1 * ux, start[1] + 2.1 * uy)], 'dimension', role)
        else:
            annotator.arrow(start, (start[0] - corner[0], start[1] - corner[1]), role)
        _draw(annotator.out, mark, left, y, role, annotator.narrow)
        annotator.zones.append((min(start[0], left) - 0.5, min(start[1], y) - 0.5, max(left + wide, start[0]) + 0.5, max(start[1], y + HIGH) + 0.5))
        annotator.record(what, label, 'shown', frame.id, role, 'ISO 21920-1 symbol' if mark['kind'] == 'finish' else 'ISO 5459 symbol' if mark['kind'] == 'datum' else 'ISO 1101 frame')


def of_part(meshes):
    """(the marks of a one-part model, those whose face is gone)."""
    from mtstudio.kernel.geometry_face_marks import lost
    from mtstudio.kernel.geometry_kernel import shape_of
    marks, gone = [], []
    for mesh in meshes:
        own = [mark for mark in mesh.get('face_marks') or [] if mark['kind'] != 'size']      # a size read from a STEP file: the drawing measures its own
        marks += own
        if own:
            gone += lost(shape_of(mesh), own)
    return marks, gone
