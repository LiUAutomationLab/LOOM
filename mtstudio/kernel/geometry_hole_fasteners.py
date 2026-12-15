"""Fasteners that read their holes (gap audit 2026-12-13, AS-118 and TR-072): click one hole through the parts, and that hole and every like it gets a
screw of the size that fits, long enough for the parts it clamps, with its washers and nut.

What is read, for each hole on its own:
  the parts     every part with a round hole on the same axis, one after the other
  the thread    the part at an end whose hole is tapped (its hole record, or the tap drill of the size the other holes fit): the screw goes into it, no nut
  the size      the tapped hole's, else the biggest screw whose close clearance hole (ISO 273) goes into the smallest hole
  the head end  away from the tapped part; else the end nearest the click; else the end with the counterbore or countersink; else the top
  the length    the shortest standard one that stands `pastNut` pitches past the nut (EN 1090-2 asks for one), or has `engagement` screw diameters in a thread

A hole that cannot take the screw is refused in words, and what is doubtful (little thread, a gap between the parts) is a warning on the screw.
"""
from __future__ import annotations

import math

MM = 1000.0
HEADS = {'socket head': ('screw', 'ISO 4762'), 'hex head': ('bolt', 'ISO 4017'), 'countersunk': ('countersunk screw', 'ISO 10642'), 'button head': ('button head screw', 'ISO 7380-1')}
NUTS = ('auto', 'hex nut', 'lock nut', 'none')
WASHERS = ('auto', 'both', 'under the head', 'under the nut', 'none')
IN_LINE = 0.0005      # metres: holes this close to one axis are one joint (a misaligned pair is the hole check's to tell)
BREAK = 0.02          # metres: parts further apart than this along the axis are not one joint


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _at(point, axis, t):
    return [p + t * a for p, a in zip(point, axis)]


def _word(raw, key, allowed):
    value = str(raw.get(key) or allowed[0]).strip()
    if value not in allowed:
        raise ValueError(f'{key} is one of {", ".join(allowed)} (got {value})')
    return value


def _members(read, origin, way):
    """The holes on this axis, in order: [{'part', 'solid', 'hole', 'low', 'high', 'size'}]: low and high along `way` from `origin`, size the thread a hole
    record names. `read` is [(solid, its holes)]."""
    rows = []
    for number, (solid, holes) in enumerate(read):
        for hole in holes:
            if abs(_dot(hole['axis'], way)) < 1 - 1e-6:
                continue
            away = [a - b for a, b in zip(hole['at'], origin)]
            along = _dot(away, way)
            if math.dist(away, [along * c for c in way]) > IN_LINE:
                continue
            same = _dot(hole['axis'], way) > 0
            low, high = (along + hole['from'], along + hole['to']) if same else (along - hole['to'], along - hole['from'])
            rows.append({'part': number, 'solid': solid, 'hole': hole, 'low': low, 'high': high, 'size': _thread(solid, origin, way, hole)})
    return sorted(rows, key=lambda row: row['low'])


def _thread(solid, origin, way, hole):
    """The size of the thread this hole was tapped with, from the hole records, or None."""
    for record in solid.get('holes') or []:
        if record.get('kind') == 'tapped' and abs(_dot(record['direction'], way)) > 1 - 1e-6 and abs(record['diameter'] / 2 - hole['radius']) < 1e-4:
            away = [a - b for a, b in zip(record['position'], origin)]
            if math.dist(away, [_dot(away, way) * c for c in way]) <= IN_LINE:
                return str(record.get('size') or '') or None
    return None


def _joint(members, seed):
    """The run of members that the seed hole belongs to."""
    first = last = next(i for i, row in enumerate(members) if row['hole'] is seed)
    while first and members[first]['low'] - members[first - 1]['high'] < BREAK:
        first -= 1
    while last + 1 < len(members) and members[last + 1]['low'] - members[last]['high'] < BREAK:
        last += 1
    return members[first:last + 1]


def fitting_size(bore):
    """The biggest metric screw whose close clearance hole is no wider than a bore (metres), or None."""
    from mtstudio.kernel.geometry_hardware import HOLES, INCH, SIZES
    found = [size for size in SIZES if size not in INCH and HOLES[size][3] / MM <= bore + 2e-5]
    return max(found, key=lambda size: HOLES[size][0]) if found else None


def _tapped_end(joint):
    """(index of the tapped member, its size), or (None, None). Only a part at an end can be the one the screw goes into."""
    from mtstudio.kernel.geometry_hardware import HOLES
    for index in (len(joint) - 1, 0):
        if joint[index]['size']:
            return index, joint[index]['size']
    if len(joint) > 1:
        for index in (len(joint) - 1, 0):
            others = [row['hole']['radius'] for i, row in enumerate(joint) if i != index]
            size = fitting_size(2 * min(others))
            if size and abs(2 * joint[index]['hole']['radius'] - HOLES[size][2] / MM) < 1e-4:
                return index, size
    return None, None


def _countersink(shape, origin, way):
    """The widest countersink on this axis that opens against `way`: (its radius, where along the axis, its half angle), or None."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cone
    from mtstudio.kernel.geometry_surface_quality import faces
    best = None
    for face in faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cone:
            continue
        cone = surface.Cone()
        axis, place = cone.Axis().Direction(), cone.Axis().Location()
        away = [place.X() - origin[0], place.Y() - origin[1], place.Z() - origin[2]]
        if abs(_dot([axis.X(), axis.Y(), axis.Z()], way)) < 1 - 1e-6 or math.dist(away, [_dot(away, way) * c for c in way]) > IN_LINE:
            continue
        ends = []
        for v in (surface.FirstVParameter(), surface.LastVParameter()):
            point = surface.Value(surface.FirstUParameter(), v)
            from_origin = [point.X() - origin[0], point.Y() - origin[1], point.Z() - origin[2]]
            t = _dot(from_origin, way)
            ends.append((math.dist(from_origin, [t * c for c in way]), t))
        wide, narrow = max(ends), min(ends)
        if wide[1] < narrow[1] and (best is None or wide[1] < best[1]):      # it opens towards the head
            best = (*wide, abs(cone.SemiAngle()))
    return best


def _nearest(read, point):
    """The (part number, hole) a click is on."""
    from mtstudio.kernel.geometry_component_copies import _off_wall
    rows = [(_off_wall(point, hole), number, index) for number, (_, holes) in enumerate(read) for index, hole in enumerate(holes)]
    if not rows:
        raise ValueError('None of the parts has a round hole')
    off, number, index = min(rows)
    hole = read[number][1][index]
    if off > 1e-3 + 0.25 * hole['widest']:
        raise ValueError('There is no round hole at the click: click the wall or the rim of the hole')
    return number, hole


def _like(holes, seed):
    from mtstudio.kernel.geometry_component_copies import SAME_RADIUS, SAME_WAY
    return [hole for hole in holes if abs(hole['radius'] - seed['radius']) <= SAME_RADIUS and abs(hole['widest'] - seed['widest']) <= SAME_RADIUS
            and abs(_dot(hole['axis'], seed['axis'])) >= SAME_WAY]


def op_fasteners_in_holes(raw):
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_hole_alignment import holes_of
    from mtstudio.kernel.geometry_model_options import _pts
    parts = [solid for solid in raw.get('joined') or [] if solid is not None]
    extra = raw.get('holeSolid')
    if isinstance(extra, dict) and not any(extra is solid or extra == solid for solid in parts):
        parts = [extra, *parts]
    if not parts:
        raise ValueError('Give the parts the screws hold together (joined)')
    read = [(solid, holes_of(gc.shape_of_input(solid, 'parts'))) for solid in parts]
    picks = _pts(raw, 'holeAt')
    if picks:
        seeds = []
        for pick in picks:
            point = [float(value) for value in pick]
            number, seed = _nearest(read, point)
            holes = [seed, *(hole for hole in _like(read[number][1], seed) if hole is not seed)] if raw.get('every') is not False else [seed]
            side = _side(read, seed, point)
            count = len(_joint(_members(read, seed['at'], seed['axis']), seed))
            seeds += [(hole, side, count) for hole in holes if not any(hole is other for other, _, _ in seeds)]
    else:      # every hole of the first part that goes on into another part
        seeds = [(hole, None, None) for hole in read[0][1] if len({row['part'] for row in _joint(_members(read, hole['at'], hole['axis']), hole)}) > 1]
        if not seeds:
            raise ValueError('No hole of the first part goes on into another of the parts: click the hole, or give the parts it goes through')
    made, left = [], 0
    for hole, side, count in seeds:
        joint = _joint(_members(read, hole['at'], hole['axis']), hole)
        if count is not None and len(joint) != count:      # a like hole that other parts stand on: not the joint that was clicked
            left += 1
            continue
        made.append(_fastened(raw, read, joint, hole, side))
    if left:
        _warn(made[0][0], f'{left} more hole{"s" if left > 1 else ""} of this size go{"" if left > 1 else "es"} through other parts than the one clicked and got no screw')
    return {'parts': [part for row in made for part in row], 'count': len(made)}


def hole_at(read, point, centre=False):
    """(part number, hole) at a click on the wall or rim of a hole; centre: at the middle of its mouth, where a click on the face round it lands."""
    if not centre:
        return _nearest(read, point)
    rows = []
    for number, (_, holes) in enumerate(read):
        for index, hole in enumerate(holes):
            away = [a - b for a, b in zip(point, hole['at'])]
            along = _dot(away, hole['axis'])
            off = math.dist(away, [along * c for c in hole['axis']])
            if off < 0.25 * hole['radius'] and hole['from'] - 1e-3 <= along <= hole['to'] + 1e-3:
                rows.append((off, number, index))
    if not rows:
        raise ValueError('There is no round hole at the click: click the face round the hole')
    _, number, index = min(rows)
    return number, read[number][1][index]


def fit(read, number, seed, point, size=None, head='socket head', past=1.0, whole=False, sized_only=False):
    """What the hole `seed` of part `number` takes, for the panels of the single fasteners: {'size', 'length' (mm), 'grip' (mm), 'parts': numbers in order, 'tapped'}.
    The same rule as a set of screws in their holes. The head is at the end of the hole nearest `point` and bears on that part; whole: on the first part there is."""
    from mtstudio.kernel import geometry_hardware as hw
    joint = _joint(_members(read, seed['at'], seed['axis']), seed)
    mine = next(i for i, row in enumerate(joint) if row['hole'] is seed)
    along = _dot([a - b for a, b in zip(point, seed['at'])], seed['axis'])
    low_end = along - seed['from'] < seed['to'] - along
    if not whole:
        joint = joint[mine:] if low_end else joint[:mine + 1]
    tapped, found = _tapped_end(joint)
    bores = [2 * row['hole']['radius'] for index, row in enumerate(joint) if index != tapped]
    chosen = hw._fastener_size(size) if size else found or (fitting_size(min(bores)) if bores else None)
    if not chosen:
        raise ValueError(f'The hole is {MM * min(bores):.3g} mm wide: no metric screw from M3 up goes through it')
    if bores and min(bores) <= hw.HOLES[chosen][0] / MM:
        raise ValueError(f'An {chosen} screw does not go through a {MM * min(bores):.3g} mm hole')
    out = {'size': chosen, 'parts': [row['part'] for row in joint], 'tapped': tapped is not None}
    if sized_only or not bores:      # a tapped hole with nothing on it: how long the screw is depends on what it will hold
        return out
    side = [-c for c in seed['axis']] if low_end else list(seed['axis'])
    if whole:
        way = [-c for c in side]
        start = _at(seed['at'], way, _members(read, seed['at'], way)[0]['low'] - 0.05)
        near, far = hw.clamped_stack([read[row['part']][0] for row in joint if row is not (joint[tapped] if tapped is not None else None)], start, way, chosen)
        return {**out, 'grip': MM * (far - near)}
    if tapped is not None and (tapped == 0) == low_end:
        raise ValueError('The head would be at the tapped end: click the hole at its other end')
    rows = [read[index] for index in dict.fromkeys(out['parts'])]
    raw = {'size': chosen, 'head': head, 'washers': 'under the nut' if tapped is None else 'none', 'nut': 'auto', 'pastNut': past}
    return {**out, 'length': MM * _length_of(_fastened(raw, rows, joint, seed, side)[0])}


def _length_of(solid):
    """How long (metres) a screw of the standard tables is, from its build."""
    from mtstudio.kernel.named_faces import own_shape
    return float(own_shape(solid)[0]['length'])


def _side(read, seed, point):
    """The end of the joint nearest the click, as a direction along the seed hole's axis pointing out of that end."""
    joint = _joint(_members(read, seed['at'], seed['axis']), seed)
    along = _dot([a - b for a, b in zip(point, seed['at'])], seed['axis'])
    low, high = joint[0]['low'], max(row['high'] for row in joint)
    return [-c for c in seed['axis']] if along - low < high - along else list(seed['axis'])


def _warn(solid, text):
    solid['warnings'] = [*(solid.get('warnings') or []), text]


def _fastened(raw, read, joint, hole, side):
    """[screw, washers, nut] of one hole."""
    from mtstudio.kernel import geometry_hardware as hw
    from mtstudio.kernel import geometry_construct as gc
    tapped, size = _tapped_end(joint)
    given = str(raw.get('size') or 'auto').strip()
    bores = [2 * row['hole']['radius'] for index, row in enumerate(joint) if index != tapped]
    if not bores:
        raise ValueError('The hole clicked is tapped and no other part stands on it: give the part the screw holds down (joined)')
    if given != 'auto':
        given = hw._fastener_size(given)
        if size and joint[tapped]['size'] and given != size:
            raise ValueError(f'The part is tapped {size}, so a {given} screw does not go in: set size to auto')
        size = given
    size = size or fitting_size(min(bores))
    if not size:
        raise ValueError(f'The hole is {MM * min(bores):g} mm wide: no metric screw from M3 up goes through it')
    d, pitch = hw.HOLES[size][0], hw.HOLES[size][1]
    if min(bores) <= d / MM:
        raise ValueError(f'An {size} screw does not go through a {MM * min(bores):g} mm hole')
    # the way the screw points, into the joint from its head
    way = list(hole['axis'])
    if tapped is not None:
        out = -1 if tapped == len(joint) - 1 else 1
        outward = [out * c for c in way]
    elif side is not None:
        outward = list(side) if _dot(side, way) else [-c for c in way]
    else:
        wide = [row['hole']['widest'] > 1.15 * row['hole']['radius'] or _countersink(gc.shape_of_input(row['solid'], 'parts'), hole['at'], direction)
                for row, direction in ((joint[0], way), (joint[-1], [-c for c in way]))]
        up = max((abs(way[i]), i) for i in (2, 1, 0))[1]
        outward = [-c for c in way] if wide[0] and not wide[1] else way if wide[1] and not wide[0] else [c if way[up] > 0 else -c for c in way]
    way = [-c for c in outward]
    joint = _joint(_members(read, hole['at'], way), hole)
    thread = joint[-1] if tapped is not None else None
    clamped = [row for row in joint if row is not thread]
    return _built(raw, joint, clamped, thread, hole['at'], way, size, d, pitch)


def _built(raw, joint, clamped, thread, origin, way, size, d, pitch):
    """The parts themselves. Everything along the axis is in metres from `origin`; sizes of the tables are in millimetres."""
    from mtstudio.kernel import geometry_hardware as hw
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel import geometry_standard_families as families
    mouth = joint[0]
    sink = _countersink(gc.shape_of_input(mouth['solid'], 'parts'), origin, way)
    start = _at(origin, way, mouth['low'] - 0.05)
    seat, far = hw.clamped_stack([row['solid'] for row in clamped], start, way, size)
    seat, far = seat + mouth['low'] - 0.05, far + mouth['low'] - 0.05
    head = _word(raw, 'head', ('auto', *HEADS))
    if head == 'auto':
        head = 'countersunk' if sink else 'socket head'
    recess = mouth['hole']['widest'] > 1.15 * mouth['hole']['radius'] and seat > mouth['low'] + 1e-5
    washers, nut = _word(raw, 'washers', WASHERS), _word(raw, 'nut', NUTS)
    said, inside, outside, thick = [], *(value / MM for value in hw.WASHERS[size])
    if head == 'countersunk':
        if not sink:
            raise ValueError('A countersunk screw needs a countersunk hole at the head end')
        if abs(math.degrees(sink[2]) - 45) > 1:
            raise ValueError(f'ISO 10642 screws have a 90 degree head and this countersink is {2 * math.degrees(sink[2]):.0f} degrees')
        sharp = families.COUNTERSUNK[size][0] / 2 / MM
        seat = sink[1] + sink[0] - sharp      # where the sharp edge of the head meets the cone
        if sharp - sink[0] > 1e-4:
            said.append(f'The countersink is {2 * MM * sink[0]:.1f} mm wide and the {size} head needs {2 * MM * sharp:.1f}: it stands {MM * (sharp - sink[0]):.1f} mm proud')
        if washers in ('both', 'under the head'):
            raise ValueError('A countersunk head takes no washer')
        top = 0.0
    else:
        if sink and sink[0] > hw.WASHERS[size][1] / 2 / MM and head != 'countersunk':
            raise ValueError('The hole is countersunk: use a countersunk head (head auto chooses it)')
        wide = {'socket head': hw.SCREWS[size][0], 'hex head': hw.BOLTS[size][0] * 2 / math.sqrt(3), 'button head': families.BUTTON.get(size, (0,))[0]}[head] / MM
        if not wide:
            raise ValueError(f'ISO 7380-1 has no {size} button head screw')
        room = 2 * mouth['hole']['widest'] if recess else math.inf
        if wide > room + 1e-6:
            raise ValueError(f'The {size} {head} is {MM * wide:.1f} mm wide and the counterbore {MM * room:.1f} mm')
        under = washers in ('both', 'under the head') or (washers == 'auto' and not recess)
        if under and outside > room:
            raise ValueError(f'An {size} washer is {MM * outside:g} mm wide and does not go into the {MM * room:g} mm counterbore')
        top = thick if under else 0.0
        if not under and wide <= 2 * mouth['hole']['radius'] + 1e-6:
            raise ValueError(f'The {size} {head} is no wider than the hole: it needs a washer')
    grip = far - seat
    made, common = [], {'grade': raw.get('grade'), 'coating': raw.get('coating')}
    if thread is None and nut == 'none':
        raise ValueError('No part is tapped here, so the screw needs its nut: set nut to auto')
    if thread is not None:
        if nut not in ('auto', 'none'):
            raise ValueError('The last part is tapped: the screw goes into it and takes no nut')
        length = _into_thread(raw, size, d, pitch, seat - top, thread, said)
    else:
        lock = nut == 'lock nut'
        height = (families.LOCK_NUTS[size][1] if lock else hw.NUTS[size][1]) / MM
        bottom = thick if washers in ('auto', 'both', 'under the nut') else 0.0
        past = max(0.0, float(raw.get('pastNut') if raw.get('pastNut') is not None else 1.0))
        length = hw.standard_length(MM * (top + grip + bottom + height) + past * pitch, size)
    made.append(_part(head, size, length, _at(origin, way, seat - top), way, raw, common, hw, families))
    if top:
        made.append(_part('washer', size, 0, _at(origin, way, seat - top), way, raw, common, hw, families))
    if thread is None:
        if bottom:
            made.append(_part('washer', size, 0, _at(origin, way, far), way, raw, common, hw, families))
        made.append(_part('lock nut' if lock else 'nut', size, 0, _at(origin, way, far + bottom), way, raw, common, hw, families))
    for first, second in zip(joint, joint[1:]):
        gap = second['low'] - first['high']
        if gap > 5e-5 and not _countersink(gc.shape_of_input(second['solid'], 'parts'), origin, way):
            said.append(f'There is a gap of {MM * gap:.2g} mm between two of the parts this screw holds together')
    for text in said:
        _warn(made[0], text)
    return made


def _into_thread(raw, size, d, pitch, start, thread, said):
    """The standard length (mm) of a screw that begins at `start` and goes into a tapped hole: `engagement` diameters deep, and not onto its floor."""
    from mtstudio.kernel import geometry_hardware as hw
    from mtstudio.kernel.geometry_kernel import shape_of
    wanted = float(raw.get('engagement') or 1.0) * d
    reach = MM * (thread['low'] - start)      # from under the head to the thread
    length = hw.standard_length(reach + wanted, size)
    depth = MM * (thread['high'] - thread['low'])
    if _goes_through(shape_of(thread['solid']), thread):
        return length
    if length > reach + depth:      # it would stand on the floor of the hole
        shorter = [item for item in hw.LENGTHS if item <= reach + depth + 1e-9]
        length = shorter[-1] if shorter else 0
        if length - reach < 2 * pitch:
            raise ValueError(f'The tapped hole is {depth:.1f} mm deep: no standard {size} screw gets a hold in it')
        if length - reach < wanted - 1e-9:
            said.append(f'Only {length - reach:.1f} mm of thread is used ({(length - reach) / d:.1f} times {size}): the tapped hole is {depth:.1f} mm deep')
    return length


def _goes_through(shape, thread):
    """Whether a hole is open at its far end: no material on the axis just past it."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    hole = thread['hole']
    for end, sign in ((hole['to'], 1), (hole['from'], -1)):
        for step in (1e-4, 0.6 * hole['radius'] + 1e-4):      # past a flat floor, and past a drill point
            point = _at(hole['at'], hole['axis'], end + sign * step)
            if BRepClass3d_SolidClassifier(shape, gp_Pnt(*point), 1e-7).State() == TopAbs_IN:
                return False
    return True


def _part(kind, size, length, at, way, raw, common, hw, families):
    from mtstudio.kernel.geometry_fastener_grades import marked
    axis = {'startPoint': {'coordinates': list(at)}, 'endPoint': {'coordinates': _at(at, way, 1.0)}}
    material = str(raw.get('material') or 'Steel')
    if kind in HEADS and HEADS[kind][0] in ('screw', 'bolt') or kind in ('nut', 'washer'):
        part = HEADS[kind][0] if kind in HEADS else kind
        solid = hw.fastener_part({'part': part, 'size': size, 'length': length / MM, 'axis': axis, 'material': material})
    else:
        part = HEADS[kind][0] if kind in HEADS else kind
        solid = families.family_part({'size': size, 'length': length / MM, 'axis': axis, 'material': material}, part)
    return marked(solid, 'nut' if 'nut' in kind else 'washer' if kind == 'washer' else 'screw', common['grade'], common['coating'])
