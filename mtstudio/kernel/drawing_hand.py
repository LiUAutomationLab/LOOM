"""Draws what a person put on a sheet by hand (audit DM-157; the lines are read by language/mt_drawing_hand.py), and finds what a click on the sheet points at.

A place is a point on the part. When the model has changed and the part is no longer there, the dimension is not drawn: the sheet says which one to place again."""
from __future__ import annotations

import math

TOUCH = 2e-5      # metres: how near the part a place must be
REACH = 3.0       # paper mm: how near a click must be to a corner or a centre


def _edges(shape):
    """Each edge once."""
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    found, explorer = {}, TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        edge = occ_edge(explorer.Current())
        if not any(edge.IsSame(other) for other in found.setdefault(hash(edge), [])):
            found[hash(edge)].append(edge)
        explorer.Next()
    from OCP.BRep import BRep_Tool
    return [edge for same in found.values() for edge in same if not BRep_Tool.Degenerated_s(edge)]


def _circle(edge):
    """(centre, radius, axis) of a round edge, else None."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle
    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() != GeomAbs_Circle:
        return None
    circle = curve.Circle()
    c, a = circle.Location(), circle.Axis().Direction()
    return (c.X(), c.Y(), c.Z()), circle.Radius(), (a.X(), a.Y(), a.Z())


def snaps(shape):
    """The places of a part a click can mean: [(point, 'corner' | 'centre' | 'middle')]."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    out, seen = [], set()

    def add(point, what):
        key = (what, *(round(c, 7) for c in point))
        if key not in seen:
            seen.add(key)
            out.append((tuple(point), what))
    for edge in _edges(shape):
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        for at, what in ((first, 'corner'), (last, 'corner'), ((first + last) / 2, 'middle')):
            p = curve.Value(at)
            add((p.X(), p.Y(), p.Z()), what)
        found = _circle(edge)
        if found:
            add(found[0], 'centre')
    return out


def pick(shape, frame, spot, kind):
    """The model point a click at paper `spot` means in a view: the nearest corner or centre for a dimension, the nearest place on a line for a symbol. (point, what) or None."""
    best = None
    words = ('corner', 'centre') if kind == 'dim' else ()
    for point, what in snaps(shape) if words else ():
        if what not in words:
            continue
        away = math.dist(frame.paper(frame.local(point)), spot)
        depth = sum(a * b for a, b in zip(point, frame.n))
        if away <= REACH and (best is None or (round(away, 1), -depth) < best[0]):
            best = ((round(away, 1), -depth), point, what)
    if best:
        return best[1], best[2]
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    for edge in _edges(shape):
        curve = BRepAdaptor_Curve(edge)
        if kind in ('radius', 'diameter', 'hole') and _circle(edge) is None:
            continue
        first, last = curve.FirstParameter(), curve.LastParameter()
        for step in range(49):
            p = curve.Value(first + (last - first) * step / 48)
            point = (p.X(), p.Y(), p.Z())
            away = math.dist(frame.paper(frame.local(point)), spot)
            depth = sum(a * b for a, b in zip(point, frame.n))
            if away <= 2 * REACH and (best is None or (round(away, 1), -depth) < best[0]):
                best = ((round(away, 1), -depth), point, 'edge')
    return (best[1], best[2]) if best else None


def _touches(shape, point):
    from mtstudio.kernel.geometry_measure import _gap, _vertex
    if _gap(_vertex(list(point)), shape) <= TOUCH:
        return True
    return any(math.dist(point, where) <= TOUCH for where, what in snaps(shape) if what == 'centre')      # the centre of a hole is in the air


def place(annotator, rows, shape, meshes, lines=()):
    """Every hand-placed row drawn; each that cannot be is a problem of the sheet, with what to do. `lines`: the lines of the parts list, for the balloons."""
    from mtstudio.kernel.drawing_hand_holes import said
    marks = []
    for number, row in enumerate(rows, 1):
        name = f'{row["kind"]} {row["id"]}'.strip()

        def refuse(why):
            annotator.record(name, 'by hand', 'missing', detail=why)
            annotator.problems.append(f'{name} is not on the sheet: {why}.')
        frame = annotator.frames.get(row['view']) if row['view'] else (annotator.ordered() or [None])[0]
        if frame is None:
            refuse(f'there is no view {row["view"]}' if row['view'] else 'there is no view')
            continue
        points = [tuple(c / 1000 for c in point) for point in row['points']]
        if not all(_touches(shape, point) for point in points):
            refuse('the part is not there any more. Take it off and place it again')
            continue
        role = f'view:{frame.id}:hand:{number}'
        try:
            if row['kind'] == 'dim':
                _dimension(annotator, frame, points, row, role, name)
            elif row['kind'] in ('radius', 'diameter', 'chamfer', 'leader', 'hole', 'edge'):
                known = said(annotator.hand_holes, number)      # what the automatic callout would say, with its tolerance
                _note(annotator, frame, points[0], {**row, **known, 'text': known.get('said') or _hole_text(meshes, points[0], shape)} if row['kind'] == 'hole' else {**row, **known}, role, name, shape)
            elif row['kind'] == 'balloon':
                _balloon(annotator, frame, points[0], meshes, lines, role, name)
            else:
                marks.append((row, points[0]))
        except ValueError as exc:
            refuse(str(exc))
    _marks(annotator, marks, shape, meshes)


def _dimension(annotator, frame, points, row, role, name):
    from mtstudio.kernel.drawing_sheet import linear_dimension, text_width
    a, b = (frame.local(point) for point in points)
    index = None
    if row['along']:
        lies = frame.along(row['along'])
        if lies is None:
            raise ValueError(f'view {frame.id} does not show the {row["along"]} direction in the paper')
        index = 0 if lies[0] == 'h' else 1
    elif abs(a[1] - b[1]) < 1e-8 or abs(a[0] - b[0]) < 1e-8:
        index = 0 if abs(a[1] - b[1]) < 1e-8 else 1
    value = frame.span(a[index], b[index], index) if index is not None else math.dist(a, b)
    if value < 1e-7:
        raise ValueError('the two points lie on each other in this view')
    pa, pb = frame.paper(a), frame.paper(b)
    text = f'{value * 1000:.3f}'.rstrip('0').rstrip('.')
    wide, rect = text_width(text, 3.5), frame.rect
    if index == 0:
        pa, pb = sorted((pa, pb))
        lines = [rect[3] + step for step in (8, 16, 24, 32)] + [rect[1] - step for step in (8, 16, 24, 32)] + [(pa[1] + pb[1]) / 2 + step for step in (6, -6)]
        places = [((pa[0], level), (pb[0], level)) for level in lines]
    elif index == 1:
        pa, pb = sorted((pa, pb), key=lambda p: p[1])
        lines = [rect[2] + step for step in (8, 16, 24, 32)] + [rect[0] - step for step in (8, 16, 24, 32)] + [(pa[0] + pb[0]) / 2 + step for step in (6, -6)]
        places = [((level, pa[1]), (level, pb[1])) for level in lines]
    else:
        size = math.dist(pa, pb) or 1.0
        n = ((pb[1] - pa[1]) / size, -(pb[0] - pa[0]) / size)
        places = [((pa[0] + n[0] * step, pa[1] + n[1] * step), (pb[0] + n[0] * step, pb[1] + n[1] * step)) for step in (8, -8, 14, -14, 20, -20, 28, -28)]
    fx0, fy0, fx1, fy1 = annotator.frame_rect

    def box(foot):
        (x0, y0), (x1, y1) = foot
        mx, my, half = (x0 + x1) / 2, (y0 + y1) / 2, max(wide / 2, 2.0)
        return min(x0, x1, mx - half) - 1, min(y0, y1, my - (half if index == 1 else 0)) - 1, max(x0, x1, mx + half) + 1, max(y0, y1, my + (half if index == 1 else 0)) + 5

    def free(zone):
        return zone[0] > fx0 + 3 and zone[1] > fy0 + 3 and zone[2] < fx1 - 3 and zone[3] < fy1 - 3 and not any(
            zone[0] < z[2] and z[0] < zone[2] and zone[1] < z[3] and z[1] < zone[3] for z in [*annotator.zones, annotator.keep_out])
    foot = next((foot for foot in places if free(box(foot))), places[0])
    narrow, out = annotator.narrow, annotator.out
    for base, end in zip((pa, pb), foot):      # extension lines from each point to the dimension line
        away = math.dist(base, end)
        if away > 1.5:
            u = ((end[0] - base[0]) / away, (end[1] - base[1]) / away)
            out.line((base[0] + u[0], base[1] + u[1]), (end[0] + 2 * u[0], end[1] + 2 * u[1]), narrow, 'dimension', role, part='ext')
    linear_dimension(_NoExtensions(out), *foot, 0.0, value * 1000, narrow, role, decimals=3)
    annotator.zones.append(box(foot))
    annotator.record(name, f'{text}', 'shown', frame.id, role, 'placed by hand')


class _NoExtensions:
    """linear_dimension draws two short extension lines of its own: they are drawn here from the points, so they are left out."""

    def __init__(self, out):
        self.out, self.skip = out, 2

    def line(self, *args, **kwargs):
        if self.skip:
            self.skip -= 1
            return
        self.out.line(*args, **kwargs, part='dim')

    def __getattr__(self, name):
        return getattr(self.out, name)


def _note(annotator, frame, point, row, role, name, shape):
    from mtstudio.kernel.drawing_dimensions import CALLOUT_SIZE
    from mtstudio.kernel.drawing_sheet import text_width
    from mtstudio.kernel.geometry_measure import _gap, _vertex
    tip, radius, centre = frame.paper(frame.local(point)), 0.0, None
    if row['kind'] in ('leader', 'hole', 'edge'):
        text = row['text'].strip()
    elif row['kind'] == 'chamfer':
        text = _chamfer_text(shape, point)
    else:
        rounds = [(abs(found[1]), found) for edge in _edges(shape) for found in (_circle(edge),) if found and _gap(_vertex(list(point)), edge) <= TOUCH]
        if not rounds:
            raise ValueError('there is no round edge at that place')
        centre, size, axis = min(rounds)[1]
        text = ('R' if row['kind'] == 'radius' else '\u00d8') + f'{size * 1000 * (1 if row["kind"] == "radius" else 2):.3f}'.rstrip('0').rstrip('.')
        if frame.looks_along(axis):
            tip, radius = frame.paper(frame.local(centre)), size * frame.scale
            if row['kind'] == 'radius':      # an arc is pointed at where it was clicked: the rest of the circle may not be there
                radius = 0.0
                tip = frame.paper(frame.local(point))
    text = row.get('said') or text
    if row.get('round') and frame.looks_along(row['round'][1]):
        tip, radius = frame.paper(frame.local(row['round'][0])), row['round'][2] * frame.scale
    wide = text_width(text, CALLOUT_SIZE) + (6 if row['kind'] == 'edge' else 2)
    spot = annotator.leader_spot(frame, tip, radius, wide)
    if spot is None:
        raise ValueError('there is no free place for it. Make the sheet larger or the views smaller')
    start, corner, left, right = spot
    annotator.out.line(start, corner, annotator.narrow, 'dimension', role, part='leader')
    annotator.out.line((left, corner[1]), (right, corner[1]), annotator.narrow, 'dimension', role, part='shelf')
    annotator.arrow(start, (start[0] - corner[0], start[1] - corner[1]), role)
    if row['kind'] == 'edge':      # ISO 13715: the value stands in a corner
        annotator.out.line((left + 1.5, corner[1]), (left + 1.5, corner[1] + 5.5), annotator.narrow, 'dimension', role, part='corner')
    annotator.out.text((left + (3 if row['kind'] == 'edge' else 1), corner[1] + 1), text, CALLOUT_SIZE, 'dimension', role)
    annotator.zones.append((min(left, start[0]) - 0.5, min(corner[1], start[1]) - 0.5, max(right, start[0]) + 0.5, max(corner[1] + CALLOUT_SIZE + 1.5, start[1]) + 0.5))
    annotator.record(name, text, 'shown', frame.id, role, 'placed by hand')


def _hole_text(meshes, point, shape):
    """What the drawing says of the hole at a place: its callout, with its thread, head and depth."""
    from mtstudio.kernel.drawing_features import extract
    best = None
    for hole in extract(meshes)['features']:
        if hole['kind'] != 'hole' or not hole.get('axis') or not hole.get('start'):
            continue
        away = [a - b for a, b in zip(point, hole['start'])]
        along = sum(a * b for a, b in zip(away, hole['axis']))
        off = math.hypot(*(a - along * b for a, b in zip(away, hole['axis'])))
        miss = min(abs(off - (hole.get('radius') or 0.0)), off)      # its edge, or its centre
        if miss <= 1e-4 and (best is None or miss < best[0]):
            best = (miss, hole)
    if best is None:
        said = _measured_hole(shape, point)
        if said:
            return said
        raise ValueError('there is no hole at that place. Use Diameter for another round edge')
    return best[1].get('text') or 'hole'


def _measured_hole(shape, point):
    """'\u00d812 THRU' of a round opening no hole step made (a circle in a sketch that was cut), measured on the part; None for a pin or another round edge."""
    from mtstudio.kernel.geometry_assembly_machining import _through
    from mtstudio.kernel.geometry_measure import _gap, _vertex
    rounds = [found for edge in _edges(shape) for found in (_circle(edge),) if found and _gap(_vertex(list(point)), edge) <= TOUCH]
    if not rounds:
        return None
    centre, radius, axis = min(rounds, key=lambda found: found[1])
    size = lambda metres: f'{metres * 1000:.3f}'.rstrip('0').rstrip('.')
    ahead, behind = (_through(shape, centre, way) for way in (axis, [-c for c in axis]))
    if not ahead and not behind:
        return f'\u00d8{size(2 * radius)} THRU'
    if ahead and behind:
        return None
    depth = (ahead or behind)[0][0]
    return f'\u00d8{size(2 * radius)} depth {size(depth)}' if depth > 1e-6 else None


def _item_at(frame, point, meshes, lines):
    """The number the parts list gives the part at a place, or None."""
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.geometry_measure import _gap, _vertex
    touched = [index for index, mesh in enumerate(meshes) if _gap(_vertex(list(point)), shape_of(mesh)) <= TOUCH]
    if len(touched) > 1:      # two parts meet there: the one nearer to who looks at this view
        depth = lambda index: max(sum(c * w for c, w in zip([meshes[index]['bounds'][3 * ((k >> i) & 1) + i] for i in range(3)], frame.n)) for k in range(8))
        touched.sort(key=depth, reverse=True)
    return next((number for index in touched for number, (_, row) in enumerate(lines, 1) if index in row['parts']), None)


def balloon_items(rows, frames, meshes, lines):
    """The items with a balloon by hand: the sheet draws no second one for them."""
    first, found = next(iter(frames), None), set()
    for row in rows or () if lines else ():
        if row['kind'] == 'balloon' and (row['view'] or first) in frames:
            found.add(_item_at(frames[row['view'] or first], tuple(c / 1000 for c in row['points'][0]), meshes, lines))
    return found - {None}


def _balloon_spot(annotator, frame, pin, radius):
    """The nearest free centre for a balloon: beside the view when it can, else on it, never over a line, a size or another view."""
    from mtstudio.kernel.drawing_layout import _seg_hits_rect
    fx0, fy0, fx1, fy1 = annotator.frame_rect
    _, near = annotator.segment_index()
    room = radius + 1.0
    taken = [*annotator.zones, annotator.keep_out, *(other.rect for other in annotator.frames.values() if other is not frame)]
    meets = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    inside = None
    for distance in range(10, 121, 4):
        for degrees in (45, 135, 315, 225, 90, 0, 180, 270, 22, 68, 112, 158, 202, 248, 292, 338):
            centre = (pin[0] + distance * math.cos(math.radians(degrees)), pin[1] + distance * math.sin(math.radians(degrees)))
            box = (centre[0] - room, centre[1] - room, centre[0] + room, centre[1] + room)
            if box[0] < fx0 + 2 or box[1] < fy0 + 2 or box[2] > fx1 - 2 or box[3] > fy1 - 2 or any(meets(box, zone) for zone in taken) or any(_seg_hits_rect(seg, box) for seg in near(*box)):
                continue
            if not meets(box, frame.rect):
                return centre
            inside = inside or centre
    return inside


def _balloon(annotator, frame, point, meshes, lines, role, name):
    """The number the parts list gives the part at a place."""
    from mtstudio.kernel.drawing_fabrication import BALLOON_RADIUS
    if not lines:
        raise ValueError('a balloon needs a parts list: a drawing of an assembly of two or more parts')
    number = _item_at(frame, point, meshes, lines)
    if number is None:
        raise ValueError('the part there is not in the parts list')
    pin = frame.paper(frame.local(point))
    centre = _balloon_spot(annotator, frame, pin, BALLOON_RADIUS)
    if centre is None:
        raise ValueError('there is no free place for it. Make the sheet larger or the views smaller')
    away = math.dist(centre, pin) or 1.0
    tail = tuple(c + (p - c) / away * BALLOON_RADIUS for c, p in zip(centre, pin))
    annotator.out.circle(centre, BALLOON_RADIUS, annotator.narrow * 2, 'balloon', role)
    annotator.out.text((centre[0], centre[1] - 1.3), str(number), 3.5, 'text', role, anchor='middle', bold=True)
    annotator.out.line(tail, pin, annotator.narrow, 'balloon', role)
    annotator.out.circle(pin, 0.6, annotator.narrow, 'balloon', role)
    annotator.zones.append((centre[0] - BALLOON_RADIUS - 1, centre[1] - BALLOON_RADIUS - 1, centre[0] + BALLOON_RADIUS + 1, centre[1] + BALLOON_RADIUS + 1))
    annotator.record(name, f'item {number}', 'shown', frame.id, role, 'placed by hand')


def _chamfer_text(shape, point):
    """'2 x 45\u00b0' of the flat bevel at a place: how far it goes along a neighbour face and at what angle to it."""
    from mtstudio.kernel.geometry_construct import surface_point
    from mtstudio.kernel.geometry_measure import _gap, _vertex
    from mtstudio.kernel.geometry_surface_recipes import faces
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    flat = []
    for face in faces(shape):
        if BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane:
            flat.append((face, surface_point(face, list(point))[1]))
    for face, normal in flat:
        if _gap(_vertex(list(point)), face) > TOUCH:
            continue
        meeting = []
        for other, way in flat:
            if other is face:
                continue
            cosine = sum(a * b for a, b in zip(normal, way))
            if 0.05 < cosine < 0.95 and _gap(face, other) <= 1e-7:
                meeting.append((math.degrees(math.acos(cosine)), way))
        pair = next(((a, b) for i, a in enumerate(meeting) for b in meeting[i + 1:] if abs(a[0] + b[0] - 90) < 1e-3), None)
        if pair:
            corners = [p for edge in _edges(face) for p in _ends(edge)]
            spread = lambda way: max(sum(x * y for x, y in zip(p, way)) for p in corners) - min(sum(x * y for x, y in zip(p, way)) for p in corners)
            (angle, _), (_, other) = pair
            size = f'{spread(other) * 1000:.3f}'.rstrip('0').rstrip('.')
            return f'{size} x {angle:.2f}'.rstrip('0').rstrip('.') + '\u00b0'
    raise ValueError('there is no flat chamfer between two square faces at that place')


def _ends(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    return [(p.X(), p.Y(), p.Z()) for p in (curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter()))]


def _inside(face, point):
    """(a place a little inside the face beside a point on its edge, the way the face looks there)."""
    from mtstudio.kernel.geometry_construct import surface_point
    from mtstudio.kernel.geometry_measure import _gap, _vertex
    ends = [p for edge in _edges(face) for p in _ends(edge)]
    middle = [sum(p[k] for p in ends) / max(len(ends), 1) for k in range(3)] if ends else list(point)
    for part in (0.02, 0.1, 0.3):
        spot, way = surface_point(face, [a + (b - a) * part for a, b in zip(point, middle)])
        if _gap(_vertex(list(spot)), face) <= TOUCH and all(_gap(_vertex(list(spot)), edge) > 1e-6 for edge in _edges(face)):
            return list(spot), list(way)
    return list(point), list(surface_point(face, list(point))[1])


def _marks(annotator, rows, shape, meshes):
    """Datums, finishes and tolerance frames: the same rules and symbols as the ones made on the model (geometry_face_marks.py)."""
    from mtstudio.kernel import geometry_face_marks as marks
    from mtstudio.kernel.drawing_face_marks import place as draw
    from mtstudio.kernel.geometry_construct import surface_point
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.geometry_measure import _gap, _vertex
    from mtstudio.kernel.geometry_surface_recipes import faces
    known = {id(mesh): dict(mesh) for mesh in meshes}
    for row, point in sorted(rows, key=lambda item: item[0]['kind'] != 'datum'):      # the datums first: a frame may name one further down
        made, why, frame = None, 'it is not on a face of the part', annotator.frames.get(row['view'])
        for mesh in meshes:
            base = known[id(mesh)]
            near = [face for face in faces(shape_of(mesh)) if _gap(_vertex(list(point)), face) <= TOUCH]
            if frame is not None:      # on a line where two faces meet, the one this view sees as a line is meant
                near.sort(key=lambda face: round(abs(sum(a * b for a, b in zip(surface_point(face, list(point))[1], frame.n))), 3))
            for face in near:
                if made:
                    continue
                try:
                    spot, way = _inside(face, point)
                    raw = {'solid': base, 'at': [{'coordinates': spot, 'facing': way}]}
                    if row['kind'] == 'datum':
                        made = marks.op_datum_feature({**raw, 'letter': row['id']})
                    elif row['kind'] == 'finish':
                        made = marks.op_surface_finish({**raw, 'roughness': row['text']})
                    else:
                        made = marks.op_geometric_tolerance({**raw, 'characteristic': row['characteristic'], 'tolerance': row['value'] / 1000, 'zone': row['zone'], 'material': row['material'], 'datums': row['datums']})
                except ValueError as exc:
                    why = str(exc)
            if made:
                known[id(mesh)] = made
                break
        if not made:
            name = f'{row["kind"]} {row["id"]}'
            annotator.record(name, 'by hand', 'missing', detail=why)
            annotator.problems.append(f'{name} is not on the sheet: {why}.')
            continue
        draw(annotator, [{**made['face_marks'][-1], 'point': list(point)}], view=row['view'])
