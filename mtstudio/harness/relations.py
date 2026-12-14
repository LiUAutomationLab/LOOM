"""Placement by relations (docs/harness/22, phase 0): the model says where a piece goes as relations to named references, and this
module works out the numbers. No model, no kernel: references and boxes in, a box (and the questions to ask back) out.

A relation ties one reference of the new piece ("mine": one of its faces, or its axis) to a reference of the part so far or of the
frame ("to"), with at most one number, a distance the description states. The relations and their meanings are in vocabulary.py;
examples:

    {"relation": "against", "mine": "bottom", "to": "base.top", "mm": 0}
    {"relation": "flush", "mine": "front", "to": "base.front"}
    {"relation": "inside", "mine": "left", "to": "base.left", "mm": 30}
    {"relation": "beyond", "mine": "front", "to": "plate.front", "mm": 8}
    {"relation": "at", "mine": "front", "to": "frame.y", "mm": -58}
    {"relation": "centred", "mine": "x", "to": "base.top"}
    {"relation": "coaxial", "mine": "axis", "to": "bore.axis"}
    {"relation": "along", "mine": "axis", "to": "y"}
    {"relation": "turned", "mine": "axis", "to": "z", "mm": 45}
    {"relation": "through", "mine": "axis", "to": "part"}
    {"relation": "depth", "mine": "top", "to": "base.top", "mm": 12}
    {"relation": "mirror", "mine": "piece", "to": "frame.YZ"}
    {"relation": "pattern", "mine": "piece", "to": "x", "count": 4, "mm": 20}

Resolved here (phase 0): against, flush, inside, beyond, at, centred, coaxial, along (axis-aligned), through, depth. turned, mirror and
pattern are read, checked and kept in the record; their placement is phase 6 (docs/harness/22, build order).

The frame: x right, y back, z up; front is -y. A piece's own faces are named left, right, front, back, bottom, top in that frame after
`along` has turned it; an axis piece's axis is its length direction (a cylinder: its height).
"""
from __future__ import annotations

import math

from mtstudio.harness import vocabulary

RELATIONS = vocabulary.words('relation')      # the list and each relation's meaning: vocabulary.py
SIDES = {'left': (0, -1), 'right': (0, 1), 'front': (1, -1), 'back': (1, 1), 'bottom': (2, -1), 'top': (2, 1)}
OPPOSITE = {'left': 'right', 'right': 'left', 'front': 'back', 'back': 'front', 'bottom': 'top', 'top': 'bottom'}
AXES = 'xyz'
FRAME = ('frame.x', 'frame.y', 'frame.z')
FRAME_PLANES = {'frame.YZ': 0, 'frame.XZ': 1, 'frame.XY': 2}     # the plane x = 0 (YZ), y = 0 (XZ), z = 0 (XY)
TOLERANCE = 1e-6
THROUGH_MM = 1.0       # a through cutter runs this far past both faces it crosses
DEPTH_START_MM = 0.01  # a depth cutter starts this far outside the face it enters


class Unresolved(Exception):
    """A relation that cannot be resolved; `.questions` are the narrow choices to ask back (docs/harness/22, section 5)."""

    def __init__(self, questions: list[dict]):
        super().__init__('; '.join(question['question'] for question in questions))
        self.questions = questions


def question(text: str, options: list[str], about: dict | None = None) -> dict:
    """One closed question: the words, and the answers it takes (an enum for the model's schema)."""
    return {'question': text, 'options': list(dict.fromkeys(options)), 'about': about or {}}


def choice_schema(asked: dict) -> dict:
    return {'type': 'object', 'additionalProperties': False, 'required': ['answer'],
            'properties': {'answer': {'type': 'string', 'enum': asked['options']}}}


# ---- references --------------------------------------------------------------------------------------------------------------
def box_faces(name: str, box) -> dict:
    """The six faces of a box as references: name.left ... name.top, each {kind, axis, way, at, low, high}."""
    out = {}
    for side, (axis, way) in SIDES.items():
        at = box[axis + 3] if way > 0 else box[axis]
        low, high = list(box[:3]), list(box[3:])
        low[axis] = high[axis] = at                    # a face has no width along its own normal
        out[f'{name}.{side}'] = {'kind': 'face', 'axis': axis, 'way': way, 'at': at, 'low': low, 'high': high}
    return out


def references(named: dict | None = None, boxes: dict | None = None, part_box=None) -> dict:
    """Every reference a relation may name now, by name:
    - the named flat faces of the part that face one of the six ways (part_names: base.top, wall.front ...);
    - the axes of its round faces and holes (bore.axis), from part_names' cylinder rows;
    - part.left ... part.top: the faces of the whole part's box (the part's extremes);
    - the six faces of each named box in `boxes` (pieces and sub-parts by their boxes);
    - frame.x, frame.y, frame.z (coordinates) and frame.YZ, frame.XZ, frame.XY (datum planes)."""
    refs: dict = {}
    for name in FRAME:
        refs[name] = {'kind': 'frame', 'axis': AXES.index(name[-1])}
    for name, axis in FRAME_PLANES.items():
        refs[name] = {'kind': 'face', 'axis': axis, 'way': 1, 'at': 0.0, 'low': [-math.inf] * 3, 'high': [math.inf] * 3, 'plane': True}
    for name, box in (boxes or {}).items():
        refs.update(box_faces(name, box))
    if part_box is not None:
        refs.update(box_faces('part', part_box))
    for row in (named or {}).get('faces') or []:
        if row.get('kind') == 'flat' and row.get('role') in SIDES and row.get('low') is not None:
            axis, way = SIDES[row['role']]
            refs[row['name']] = {'kind': 'face', 'axis': axis, 'way': way, 'at': row['middle'][axis], 'low': list(row['low']),
                                 'high': list(row['high'])}
        if row.get('axis_dir') and row.get('axis_point'):
            owner = row['name'].rsplit('.', 1)[0]
            name = f'{owner}.axis' if f'{owner}.axis' not in refs else f'{owner}.axis{sum(key.startswith(owner + ".axis") for key in refs) + 1}'
            refs[name] = {'kind': 'axis', 'point': list(row['axis_point']), 'dir': list(row['axis_dir']), 'radius': row.get('radius')}
    return refs


def edge_groups(named: dict) -> dict:
    """Edges by description, for fillet, chamfer and flange (docs/harness/22, section 4): {group name: [edge names]}, only groups with an
    edge. Per face: its edges ("base.top: edges"); per step: its vertical and its horizontal edges; the rims of round faces."""
    groups: dict = {}
    for edge in named.get('edges') or []:
        owner = edge['name'].split('.')[0]
        for face in edge.get('faces') or []:
            face_name = face if '.' in face else f'{owner}.{face}'
            groups.setdefault(f'{face_name}: edges', []).append(edge['name'])
        vertical = abs(edge['direction'][2]) > 0.999
        groups.setdefault(f'{owner}: {"vertical" if vertical else "horizontal"} edges', []).append(edge['name'])
    for rim in named.get('rims') or []:
        owner = rim['name'].split('.')[0]
        groups.setdefault(f'{owner}: rims', []).append(rim['name'])
    return {name: sorted(set(edges)) for name, edges in groups.items() if edges}


# ---- the resolver ------------------------------------------------------------------------------------------------------------
def _number(relation: dict) -> float:
    value = relation.get('mm', 0) or 0
    return float(value)


def orientation(relations: list[dict], refs: dict, default: int = 2) -> int:
    """The axis (0, 1, 2) a piece's own axis runs along: `along` a direction word, a frame axis, an axis reference or a face's normal;
    `coaxial` with an axis; else `default` (the class's own, z for a cylinder standing up)."""
    for relation in relations:
        if relation.get('relation') == 'along':
            target = relation.get('to')
            if target in ('x', 'y', 'z'):
                return AXES.index(target)
            ref = refs.get(target)
            if ref and ref['kind'] in ('face', 'frame'):
                return ref['axis']
            if ref and ref['kind'] == 'axis':
                return _axis_of(ref['dir'], target)
            raise Unresolved([question(f'Along what does {relation.get("mine", "it")} run?', ['x', 'y', 'z'])])
    for relation in relations:
        if relation.get('relation') == 'coaxial' and refs.get(relation.get('to'), {}).get('kind') == 'axis':
            return _axis_of(refs[relation['to']]['dir'], relation['to'])
    return default


def _axis_of(direction, name: str) -> int:
    axis = max(range(3), key=lambda number: abs(direction[number]))
    if abs(abs(direction[axis]) - 1) > 1e-6:
        raise Unresolved([question(f'{name} is slanted; a slanted axis is placed in a later phase. Which frame axis is meant?', ['x', 'y', 'z'])])
    return axis


def resolve(size, relations: list[dict], refs: dict, *, part_box=None, axis_piece: bool = False, default_axis: int = 2) -> dict:
    """Where a piece goes. `size`: its own size along x, y, z after its orientation (0 where two relations give both ends); an axis
    piece's size along its axis may be 0 when `through` or `depth` sets it. Returns {'box', 'axis', 'record', 'notes'}; raises
    Unresolved with the questions to ask back (a conflict, an unknown name, a relation that does not fit its reference)."""
    size = [float(value or 0) for value in size]
    questions, notes = [], []
    for relation in relations:
        if relation.get('relation') not in RELATIONS:
            questions.append(question(f'"{relation.get("relation")}" is not a relation. Which one is meant?', list(RELATIONS)))
        target = relation.get('to')
        if (target not in refs and target not in ('x', 'y', 'z', 'part', 'piece') and not str(target).startswith('frame.')
                and _box_of(refs, str(target)) is None):
            near = [name for name in refs if name.split('.')[0] == str(target).split('.')[0]] or [name for name in refs if '.' in name][:6]
            questions.append(question(f'{target} does not exist now. Which reference is meant?', near[:6] or ['part.top']))
    if questions:
        raise Unresolved(questions)
    axis = orientation(relations, refs, default_axis) if axis_piece else None
    ends: list[dict] = [{}, {}, {}]        # axis -> {'lo' or 'hi': (value, the relation that set it)}
    centre: list = [None, None, None]

    def set_end(number: int, end: str, value: float, relation: dict):
        held = ends[number].get(end)
        if held is not None and abs(held[0] - value) > TOLERANCE:
            side = [word for word, (a, w) in SIDES.items() if a == number and (w > 0) == (end == 'hi')][0]
            raise Unresolved([question(f'Your {side} is set twice: {_say(held[1])} and {_say(relation)}. Which one holds?',
                                       [_say(held[1]), _say(relation)], {'axis': number, 'end': end})])
        ends[number][end] = (value, relation)

    for relation in relations:
        kind, mine, target = relation['relation'], relation.get('mine'), relation.get('to')
        ref = refs.get(target)
        if kind == 'flush' and ref and ref['kind'] == 'frame':   # flush with a frame axis has one reading: at that coordinate
            relation, kind = {**relation, 'relation': 'at'}, 'at'
            notes.append(f'flush with {target} read as at {target} {_number(relation):g}')
        if kind in ('along', 'turned', 'mirror', 'pattern'):
            if kind != 'along':
                notes.append(f'{kind} is kept in the record; its placement comes in a later phase')
            continue
        if kind == 'centred':
            number = AXES.index(mine) if mine in ('x', 'y', 'z') else SIDES[mine][0] if mine in SIDES else None
            body = part_box if target == 'part' else _box_of(refs, str(target)) if ref is None else None   # centred on a whole body
            if number is None or (ref is None and body is None) or (ref is not None and ref['kind'] == 'frame'):
                raise Unresolved([question(f'Centred along which direction, on what? ({_say(relation)})', ['x', 'y', 'z'])])
            low, high = (body[number], body[number + 3]) if body is not None else (ref['low'][number], ref['high'][number])
            if not (math.isfinite(low) and math.isfinite(high)) or high - low <= TOLERANCE:
                raise Unresolved([question(f'{target} has no middle along {AXES[number]}. Centre on which face?',
                                           [name for name, row in refs.items() if row['kind'] == 'face' and not row.get('plane')][:6])])
            centre[number] = (low + high) / 2
            continue
        if kind == 'coaxial':
            if ref is None or ref['kind'] != 'axis':
                raise Unresolved([question(f'coaxial needs an axis; {target} is not one. Which axis?',
                                           [name for name, row in refs.items() if row['kind'] == 'axis'] or ['part.top'])])
            number = _axis_of(ref['dir'], target)
            for other in range(3):
                if other != number:
                    centre[other] = ref['point'][other]
            continue
        if kind == 'through':
            box = part_box if target in ('part', None) else _box_of(refs, target)
            if box is None or axis is None:
                raise Unresolved([question('Through what, along which axis?', ['part'])])
            set_end(axis, 'lo', box[axis] - THROUGH_MM, relation)
            set_end(axis, 'hi', box[axis + 3] + THROUGH_MM, relation)
            continue
        if mine == 'axis':                 # inside / at for an axis: its two other coordinates
            if kind == 'at' and ref and ref['kind'] == 'frame':
                centre[ref['axis']] = _number(relation)
                continue
            if kind == 'inside' and ref and ref['kind'] == 'face':
                centre[ref['axis']] = ref['at'] - ref['way'] * _number(relation)
                continue
            raise Unresolved([question(f'My axis {kind} {target}: say it as inside a face or at a frame coordinate.', ['inside', 'at'])])
        if mine not in SIDES:
            raise Unresolved([question(f'Which face of the piece is "{mine}"?', list(SIDES))])
        number, way = SIDES[mine]
        end = 'hi' if way > 0 else 'lo'
        if kind == 'at':
            if not ref or ref['kind'] != 'frame' or ref['axis'] != number:
                raise Unresolved([question(f'at needs the frame coordinate along your {mine}: frame.{AXES[number]}?', [f'frame.{AXES[number]}'])])
            set_end(number, end, _number(relation), relation)
            continue
        if not ref or ref['kind'] != 'face':
            raise Unresolved([question(f'{kind} needs a face; {target} is not one. Which face?',
                                       [name for name, row in refs.items() if row['kind'] == 'face' and row['axis'] == number][:6])])
        if ref['axis'] != number:
            faces = [name for name, row in refs.items() if row['kind'] == 'face' and row['axis'] == number and not row.get('plane')]
            raise Unresolved([question(f'Your {mine} cannot be {kind} {target}: they face different ways. Which face is meant?', faces[:6] or [target])])
        mm = _number(relation)
        if kind == 'against':
            if ref['way'] == way and not ref.get('plane'):
                raise Unresolved([question(f'Your {mine} against {target}: they face the same way, so they cannot touch. Did you mean flush, or your {OPPOSITE[mine]}?',
                                           ['flush', f'my {OPPOSITE[mine]}'])])
            value = ref['at'] + ref['way'] * mm if not ref.get('plane') else ref['at'] - way * mm
        elif kind == 'flush':
            if ref['way'] != way and not ref.get('plane'):
                raise Unresolved([question(f'Your {mine} flush with {target}: they face opposite ways. Did you mean against, or your {OPPOSITE[mine]}?',
                                           ['against', f'my {OPPOSITE[mine]}'])])
            value = ref['at']
        elif kind == 'inside':
            value = ref['at'] - ref['way'] * mm
        elif kind == 'beyond':
            value = ref['at'] + ref['way'] * mm
        elif kind == 'depth':          # the cutter enters through this face and goes mm in; its other end starts just outside
            value_in = ref['at'] - ref['way'] * mm
            value_out = ref['at'] + ref['way'] * DEPTH_START_MM
            set_end(number, 'lo', min(value_in, value_out), relation)
            set_end(number, 'hi', max(value_in, value_out), relation)
            continue
        else:
            raise Unresolved([question(f'{kind} does not place a face. Which relation is meant?', ['against', 'flush', 'inside', 'beyond', 'at'])])
        set_end(number, end, value, relation)

    low, high = [0.0] * 3, [0.0] * 3
    for number in range(3):
        have = ends[number]
        if 'lo' in have and 'hi' in have:
            low[number], high[number] = sorted((have['lo'][0], have['hi'][0]))
            if size[number] and abs((high[number] - low[number]) - size[number]) > 1e-3:
                both = high[number] - low[number]
                raise Unresolved([question(f'Your size along {AXES[number]} is {size[number]:g}, but your two ends give {both:g}. Which is right?',
                                           [f'size {size[number]:g}', f'ends {both:g}'], {'axis': number})])
            if centre[number] is not None:
                notes.append(f'centred along {AXES[number]} was not needed: both ends are given')
            continue
        if not size[number]:
            raise Unresolved([question(f'The piece has no size along {AXES[number]} and only one end there. Give its size, or its other end.',
                                       ['size', 'other end'], {'axis': number})])
        if 'lo' in have:
            low[number] = have['lo'][0]
        elif 'hi' in have:
            low[number] = have['hi'][0] - size[number]
        else:
            if centre[number] is None:
                centre[number] = _default_centre(number, relations, refs, part_box)
                notes.append(f'nothing placed it along {AXES[number]}: centred on {centre[number][1]}')
                centre[number] = centre[number][0]
            low[number] = centre[number] - size[number] / 2
        high[number] = low[number] + size[number]
    box = [*(round(value, 6) for value in low), *(round(value, 6) for value in high)]
    return {'box': box, 'axis': axis, 'record': [dict(relation) for relation in relations], 'notes': notes}


def _box_of(refs: dict, name: str):
    faces = {key: row for key, row in refs.items() if key.startswith(f'{name}.') and row['kind'] == 'face'}
    if len(faces) < 6:
        return None
    low = [min(row['low'][axis] for row in faces.values()) for axis in range(3)]
    high = [max(row['high'][axis] for row in faces.values()) for axis in range(3)]
    return [*low, *high]


def _default_centre(number: int, relations: list[dict], refs: dict, part_box) -> tuple[float, str]:
    """A direction no relation placed: centred on the first face the piece stands against, else on the part, else the origin."""
    for relation in relations:
        ref = refs.get(relation.get('to'))
        if ref and ref['kind'] == 'face' and not ref.get('plane') and math.isfinite(ref['low'][number]):
            return (ref['low'][number] + ref['high'][number]) / 2, relation['to']
    if part_box is not None:
        return (part_box[number] + part_box[number + 3]) / 2, 'the part'
    return 0.0, 'the origin'


def _say(relation: dict) -> str:
    mm = f' {relation["mm"]:g}' if isinstance(relation.get('mm'), (int, float)) and relation['relation'] not in ('against', 'flush', 'centred', 'coaxial', 'along', 'through') else ''
    return f'my {relation.get("mine")} {relation.get("relation")} {relation.get("to")}{mm}'


# ---- relations from a known box (the gold replay, and a record of a step placed some other way) ---------------------------------
def derive(box, refs: dict, *, prefer: tuple = ('against', 'flush', 'inside', 'beyond')) -> list[dict]:
    """Relations that put a piece exactly on `box`: both ends of each direction, each tied to a face of the part when one lies in that
    plane (against when it faces the piece, flush when it faces the same way), else inside or beyond the nearest face that spans it,
    else at a frame coordinate. Faces of the piece itself are left out (a name starting `piece.`)."""
    out = []
    for side, (number, way) in SIDES.items():
        value = box[number + 3] if way > 0 else box[number]
        faces = [(name, row) for name, row in refs.items() if row['kind'] == 'face' and row['axis'] == number and not row.get('plane')
                 and not name.startswith('piece.')]
        touching = [(name, row) for name, row in faces if abs(row['at'] - value) <= 1e-6]
        chosen = None
        for name, row in touching:
            kind = 'flush' if row['way'] == way else 'against'
            if kind in prefer:
                chosen = {'relation': kind, 'mine': side, 'to': name, 'mm': 0}
                break
        if chosen is None and faces and ('inside' in prefer or 'beyond' in prefer):
            name, row = min(faces, key=lambda item: abs(item[1]['at'] - value))
            mm = (row['at'] - value) * row['way']               # >0: inside the face (toward the middle); <0: beyond it
            kind = 'inside' if mm >= 0 else 'beyond'
            if kind in prefer:
                chosen = {'relation': kind, 'mine': side, 'to': name, 'mm': round(abs(mm), 6)}
        if chosen is None:
            chosen = {'relation': 'at', 'mine': side, 'to': f'frame.{AXES[number]}', 'mm': round(value, 6)}
        out.append(chosen)
    return out


# ---- the answer the model gives: one entry per direction (docs/harness/22, after the qwen4 probe) ----------------------------------
# The qwen4:35b-a3b probe (2026-12-05) left a size at 0 with only one end placed, and centred pieces on a face with no width that way.
# So the answer is made of three directions, each in one of three complete forms, and each form offers only what fits that direction:
#     {"size": 40, "end": <a relation of a left or right face>}         a size and one end
#     {"ends": [<one face's relation>, <the other face's relation>]}     both ends: the size follows
#     {"size": 40, "centred_on": "base"}                                  a size, centred on a whole body (a piece or the part)
END_RELATIONS = ('against', 'flush', 'inside', 'beyond', 'at')
DIRECTION_SIDES = {0: ('left', 'right'), 1: ('front', 'back'), 2: ('bottom', 'top')}
PLACE_WORDS = ('Give each direction (x left to right, y front to back, z bottom to top) in one of three forms: its size and one end '
               '{"size": 40, "end": ...}; both ends {"ends": [..., ...]}, one for each of its two faces that way, with no size; or its size '
               'centred on a whole body '
               '{"size": 40, "centred_on": "base"}. When the description says "overall", "up to", "from the bottom of" or gives two '
               'coordinates, give both ends. An end is {"relation", "mine", "to", "mm"}: ' + '; '.join(
                   f'{name}: {vocabulary.meaning("relation", name)}' for name in END_RELATIONS) + '.')


def _end_schema(number: int, refs: dict, sides: tuple) -> dict:
    faces = [name for name, row in refs.items() if row['kind'] == 'face' and row['axis'] == number and not row.get('plane')]
    return {'type': 'object', 'additionalProperties': False, 'required': ['relation', 'mine', 'to', 'mm'], 'properties': {
        'relation': {'type': 'string', 'enum': list(END_RELATIONS)},
        'mine': {'type': 'string', 'enum': list(sides)},
        'to': {'type': 'string', 'enum': [*faces, f'frame.{AXES[number]}']},
        'mm': {'type': 'number'}}}


def answer_schema(refs: dict, bodies: list[str]) -> dict:
    """The JSON schema of a piece's place: x, y and z, each required, each in one of the three complete forms, each offering only the
    faces of its own direction (and the frame coordinate) and, for centring, only whole bodies."""
    directions = {}
    for number, axis in enumerate(AXES):
        sides = DIRECTION_SIDES[number]
        size = {'type': 'number', 'exclusiveMinimum': 0}
        directions[axis] = {'anyOf': [
            {'type': 'object', 'additionalProperties': False, 'required': ['size', 'end'],
             'properties': {'size': size, 'end': _end_schema(number, refs, sides)}},
            {'type': 'object', 'additionalProperties': False, 'required': ['ends'],     # either face of the piece in either place: a
             'properties': {'ends': {'type': 'array', 'minItems': 2, 'maxItems': 2,     # fixed slot made qwen4 put "my top against
                                     'items': _end_schema(number, refs, sides)}}},     # plate.bottom" in the bottom's slot (v4)
            {'type': 'object', 'additionalProperties': False, 'required': ['size', 'centred_on'],
             'properties': {'size': size, 'centred_on': {'type': 'string', 'enum': list(bodies)}}}]}
    return {'type': 'object', 'additionalProperties': False, 'required': list(AXES), 'properties': directions}


def from_answer(answer: dict) -> tuple[list[float], list[dict]]:
    """A per-direction answer as the size and relations `resolve` takes."""
    size, relations = [0.0, 0.0, 0.0], []
    for number, axis in enumerate(AXES):
        part = answer.get(axis) or {}
        if 'centred_on' in part:
            size[number] = float(part.get('size') or 0)
            relations.append({'relation': 'centred', 'mine': axis, 'to': part['centred_on'], 'mm': 0})
        elif 'ends' in part:
            relations += [dict(end) for end in part['ends']]
        else:
            size[number] = float(part.get('size') or 0)
            if part.get('end'):
                relations.append(dict(part['end']))
    return size, relations


def bodies_of(refs: dict) -> list[str]:
    """The whole bodies a piece may be centred on: every name with six faces (pieces, the part)."""
    owners = {}
    for name, row in refs.items():
        if row['kind'] == 'face' and not row.get('plane') and '.' in name:
            owners.setdefault(name.rsplit('.', 1)[0], 0)
            owners[name.rsplit('.', 1)[0]] += 1
    return [name for name, count in owners.items() if count >= 6]


# ---- writing the resolved place (docs/harness/22, section 3.3) -------------------------------------------------------------------
def shift(measured_box, target_box, tolerance: float = 1e-3) -> list[float]:
    """The move that takes a piece built anywhere (its measured box) onto its resolved box. Its size must already be the target's: a
    size that differs is the class's sizes, not its place, and is refused."""
    for number in range(3):
        got, want = measured_box[number + 3] - measured_box[number], target_box[number + 3] - target_box[number]
        if abs(got - want) > tolerance:
            raise ValueError(f'the piece is {got:g} mm along {AXES[number]} where its relations give {want:g} mm')
    return [round(target_box[number] - measured_box[number], 6) for number in range(3)]


def moved_point(point: dict, by) -> dict:
    """A point input moved by `by` (mm): for an input the probe found to move the solid rigidly (tools/probe_point_moves.py)."""
    return {axis: round(float(point[axis]) + by[number], 6) for number, axis in enumerate(AXES)}


def move_call(name: str, solid: str, by) -> dict:
    """The one generic place: a TranslateSolid step, for a class with no input that moves it rigidly."""
    return {'class': 'Geometry.Operations.TranslateSolid', 'name': name,
            'inputs': {'solid': solid, **{f'd{axis}': by[number] for number, axis in enumerate(AXES) if abs(by[number]) > 1e-9}}}


def record(step: str, relations: list[dict], resolved: dict, written: dict | None = None) -> dict:
    """One step's relation record (kept beside the MT so it can be re-solved later: docs/harness/22, open question 1)."""
    return {'step': step, 'relations': [dict(relation) for relation in relations], 'box': resolved.get('box'), 'axis': resolved.get('axis'),
            'notes': list(resolved.get('notes') or []), **({'written': written} if written else {})}


def comment(relations: list[dict]) -> str:
    """The relations as one MT comment line, written beside the resolved numbers."""
    return '// placed: ' + '; '.join(_say(relation) for relation in relations)
