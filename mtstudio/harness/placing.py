"""Page 22, phases 2 to 4: the step agent's answers for pieces, holes and sketches carry relations, not coordinates.

The model still chooses the class and its sizes in the piece's own frame. What it no longer writes is where:
- **pieces** (phase 2): a class whose Point input moves its solid rigidly (measured: tools/probe_point_moves.py, point_moves.json) loses
  that input; the answer gives `place`, one entry per direction (x, y, z): one end, both ends, or centred on a body. The harness builds
  the piece at the origin, measures it, resolves the relations (relations.resolve) and writes the point that puts it there;
- **holes** (phase 3): HoleAtPoints loses `at`; the answer gives `hole`: the face the holes enter, and for each hole two relations
  that fix it on that face ("12 in from base.left", "centred on base"). HoleSolid (it drills only down) is offered as HoleAtPoints;
- **sketches and profiles** (phase 4): a class with a `plane` input loses it; the answer gives `on`, a named flat face (or a standard
  plane). The harness writes a PlaneFromFace on it and says what u and v are on that face. ExtrudeClosedProfile loses plane, distance,
  reverse, fromPlane and startOffset; the answer gives `extent` (a depth, through the part, or up to a face) and the harness works out
  the distance and the side from the profile's plane and the step's role.

Everything here is pure: references and boxes in, schemas, points and numbers out (the step agent does the building).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from mtstudio.harness import relations

POINT_MOVES = Path(__file__).resolve().parents[2] / 'docs' / 'feature_registry' / 'point_moves.json'
HOLE_CLASS = 'Geometry.Operations.HoleAtPoints'
HOLE_SOLID = 'Geometry.Operations.HoleSolid'
EXTRUDE = 'Geometry.Solids.ExtrudeClosedProfile'
FACE_PLANE = 'Geometry.Planes.PlaneFromFace'
SKETCH = 'Geometry.Sketches.Sketch'
EXTRUDE_PLACED = ('plane', 'distance', 'reverse', 'fromPlane', 'startOffset')   # the extrude inputs the extent replaces
SPEC_RELATIONS = ('inside', 'beyond', 'at', 'centred')       # what fixes a hole along one direction on its face
STANDARD = {'XY': (2, 1), 'XZ': (1, 1), 'YZ': (0, 1)}        # a standard plane: (its normal axis, way); it lies at 0
THROUGH_MM = relations.THROUGH_MM

PLACE_WORDS = ('Say where the piece goes with "place", not with a point: for each direction, x (left to right), y (front to back) and '
               'z (bottom to top), ONE of: {"end": E} one face of the piece placed (its size is the class\'s own); {"ends": [E, E]} both '
               'faces of that direction placed (when the description says "overall", "up to", "between" or gives both ends; the class\'s '
               'size must agree); or {"centred_on": body}. E is {"relation", "mine", "to", "mm"}: ' + '; '.join(
                   f'{name}: {relations.vocabulary.meaning("relation", name)}' for name in relations.END_RELATIONS)
               + '. mine is a face of the new piece (left, right, front, back, bottom, top); to is a face named below, or frame.x / '
               'frame.y / frame.z with mm the coordinate the description gives. Never work out a coordinate yourself.')
HOLE_WORDS = ('Holes: say the face they go in with "enters", and each hole with two relations that fix it on that face, one for each '
              'direction across the face: {"relation": "inside", "to": "base.left", "mm": 12} (12 in from that face), "beyond", "at" '
              '(to frame.x / frame.y / frame.z, mm the coordinate the description gives) or {"relation": "centred", "to": "base"} (in the '
              'middle of a body or face). diameter and depth are the class\'s (depth 0: through).')
SKETCH_WORDS = ('A sketch or profile sits "on" a face named below (or XY, XZ, YZ); the harness writes the plane. Its coordinates are '
                'u and v on that face, from the frame origin projected onto it, as the face list says.')
EXTENT_WORDS = ('An extrude says how far with "extent": {"depth": mm} (from its sketch\'s face: into the part for a cut, out of it '
                'for an add), {"through": true} (all the way through the part), or {"up_to": face}. The harness takes the plane from the '
                'profile and the side from the role.')


class Refused(ValueError):
    """An answer that cannot be placed as it is; the words go back to the model."""


# ---- which classes are placed how -----------------------------------------------------------------------------------------
_moves: dict | None = None


def piece_inputs() -> dict:
    """{class: its Point input that moves the solid rigidly}, from the probe's measured facts; a class with two such inputs is left out
    (which one would the place be written into?)."""
    global _moves
    if _moves is None:
        try:
            classes = json.loads(POINT_MOVES.read_text(encoding='utf-8'))['classes']
        except (OSError, ValueError, KeyError):
            classes = {}
        _moves = {}
        for name, inputs in (classes or {}).items():
            short = name.rsplit('.', 1)[-1]
            if short.endswith('Joint') or short.startswith('Mate'):     # joints and mates place parts of an assembly: phase 7
                continue
            moving = [port for port, row in (inputs or {}).items() if row.get('moves')]
            if len(moving) == 1:
                _moves[name] = moving[0]
    return _moves


def kind_of(class_name: str, option: dict | None = None) -> str | None:
    """'piece', 'hole', 'extrude', 'on' (a sketch or profile on a plane) or None (placed as before)."""
    if class_name in piece_inputs():
        return 'piece'
    if class_name == HOLE_CLASS:
        return 'hole'
    if class_name == EXTRUDE:
        return 'extrude'
    # only a sketch and the profile classes sit `on` a face: the first bench gave it to every class with a plane input, and the 10
    # ExtrudeCutThroughAll answers it reached all broke (their plane means something else)
    if class_name == SKETCH or class_name.rsplit('.', 1)[-1].endswith('Profile'):
        inputs = ((option or {}).get('properties') or {}).get('inputs') or {}
        if option is None or 'plane' in (inputs.get('properties') or {}):
            return 'on'
    return None


# ---- schemas ----------------------------------------------------------------------------------------------------------------
def faces_of(refs: dict, real: tuple = ()) -> list[str]:
    """Face references a place may name: every face but the datum planes. `real`: when given, only these (faces that exist, for a pick)."""
    names = [name for name, row in refs.items() if row['kind'] == 'face' and not row.get('plane')]
    return [name for name in names if name in real] if real else names


def place_schema(refs: dict, bodies: list[str]) -> dict:
    """A piece's place: x, y and z, each required, each one end, both ends, or centred on a body; each end offers only the piece's
    two faces of that direction and the references of that direction (and its frame coordinate). Sizes are the class's own."""
    directions = {}
    for number, axis in enumerate(relations.AXES):
        end = relations._end_schema(number, refs, relations.DIRECTION_SIDES[number])
        forms = [{'type': 'object', 'additionalProperties': False, 'required': ['end'], 'properties': {'end': end}},
                 {'type': 'object', 'additionalProperties': False, 'required': ['ends'],
                  'properties': {'ends': {'type': 'array', 'minItems': 2, 'maxItems': 2, 'items': end}}}]
        if bodies:
            forms.append({'type': 'object', 'additionalProperties': False, 'required': ['centred_on'],
                          'properties': {'centred_on': {'type': 'string', 'enum': list(bodies)}}})
        directions[axis] = {'anyOf': forms}
    return {'type': 'object', 'additionalProperties': False, 'required': list(relations.AXES), 'properties': directions}


def hole_schema(refs: dict, faces: list[str], bodies: list[str]) -> dict:
    targets = [*faces_of(refs), *bodies, *relations.FRAME]
    spec = {'type': 'object', 'additionalProperties': False, 'required': ['relation', 'to', 'mm'], 'properties': {
        'relation': {'type': 'string', 'enum': list(SPEC_RELATIONS)}, 'to': {'type': 'string', 'enum': list(dict.fromkeys(targets))},
        'mm': {'type': 'number'}}}
    return {'type': 'object', 'additionalProperties': False, 'required': ['enters', 'holes'], 'properties': {
        'enters': {'type': 'string', 'enum': list(faces)},
        'holes': {'type': 'array', 'minItems': 1, 'items': {'type': 'array', 'minItems': 2, 'maxItems': 2, 'items': spec}}}}


def extent_schema(faces: list[str]) -> dict:
    forms = [{'type': 'object', 'additionalProperties': False, 'required': ['depth'], 'properties': {'depth': {'type': 'number', 'exclusiveMinimum': 0}}},
             {'type': 'object', 'additionalProperties': False, 'required': ['through'], 'properties': {'through': {'type': 'boolean', 'const': True}}}]
    if faces:
        forms.append({'type': 'object', 'additionalProperties': False, 'required': ['up_to'], 'properties': {'up_to': {'type': 'string', 'enum': list(faces)}}})
    return {'anyOf': forms}


def hidden_inputs(contract: dict) -> tuple:
    """The inputs of a class the harness writes from the relation answer: left out of its card as well as its schema."""
    names = {entry['name'] for entry in contract.get('inputs') or []}
    kind = kind_of(contract['class'], {'properties': {'inputs': {'properties': {name: {} for name in names}}}})
    if kind == 'piece':
        return (piece_inputs()[contract['class']],)
    if kind == 'hole':
        return ('at',)
    if kind == 'extrude':
        return tuple(name for name in EXTRUDE_PLACED if name in names)
    if kind == 'on':
        return ('plane',)
    return ()


def instead_of(class_name: str, hide: tuple) -> str:
    """The card's one line for what the answer gives in place of the hidden inputs."""
    kind = kind_of(class_name) or ('on' if 'plane' in hide else None)
    said = {'piece': 'placement: where it goes, one of the sentences offered (the harness writes ' + ', '.join(hide) + ')',
            'hole': 'hole: the face the holes enter, and two relations for each hole (the harness writes at)',
            'extrude': 'extent: depth, through, or up_to a face (the harness writes ' + ', '.join(hide) + ')',
            'on': 'on: the face (or XY, XZ, YZ) it sits on (the harness writes plane)'}
    return said.get(kind, '')


def _without(option: dict, ports: tuple) -> dict:
    inputs = option['properties']['inputs']
    kept = {**inputs, 'properties': {key: value for key, value in inputs.get('properties', {}).items() if key not in ports}}
    if 'required' in inputs:
        kept['required'] = [key for key in inputs['required'] if key not in ports]
    return {**option, 'properties': {**option['properties'], 'inputs': kept}}


def _adding(option: dict, key: str, rule: dict) -> dict:
    return {**option, 'required': [*option['required'], key], 'properties': {**option['properties'], key: rule}}


def with_relations(schema: dict, refs: dict, bodies: list[str], real_faces: list[str], options: list | None = None, full: bool = False) -> dict:
    """A step's call schema with each placed class's position inputs taken out and its relation answer put in (see the module text).
    Classes placed as before keep their schema. `real_faces`: the faces that exist (part_names), for `on` and `enters`."""
    if 'anyOf' in schema:
        return {**schema, 'anyOf': [with_relations(option, refs, bodies, real_faces, options, full) for option in schema['anyOf']]}
    name = schema.get('properties', {}).get('class', {}).get('const')
    kind = kind_of(name, schema)
    if kind == 'piece':
        bare = _without(schema, (piece_inputs()[name],))
        if options and not full:            # the first answer: one sentence out of the harness's placements
            return _adding(bare, 'placement', choice_schema(options))
        return _adding(bare, 'place', place_schema(refs, bodies))   # a retry after "none of these", or no options to offer
    if kind == 'hole' and real_faces:
        return _adding(_without(schema, ('at',)), 'hole', hole_schema(refs, real_faces, bodies))
    if kind == 'extrude':
        return _adding(_without(schema, EXTRUDE_PLACED), 'extent', extent_schema(faces_of(refs)))
    if kind == 'on':
        return _adding(_without(schema, ('plane',)), 'on', {'type': 'string', 'enum': [*real_faces, *STANDARD]})
    return schema


# ---- phase 2: a piece ---------------------------------------------------------------------------------------------------------
def from_place(place: dict) -> list[dict]:
    """The place's relations, as `relations.resolve` takes them."""
    out = []
    for axis in relations.AXES:
        part = place.get(axis) or {}
        if 'centred_on' in part:
            out.append({'relation': 'centred', 'mine': axis, 'to': part['centred_on'], 'mm': 0})
        elif 'ends' in part:
            out += [dict(end) for end in part['ends']]
        elif part.get('end'):
            out.append(dict(part['end']))
    return out


def piece_point(measured_box, place: dict, refs: dict, part_box=None) -> tuple[dict, dict]:
    """The point to write into the piece's moving input, given its box as built with that input at the origin: ({x, y, z}, the resolved
    place). Raises relations.Unresolved with the questions to ask back."""
    size = [measured_box[number + 3] - measured_box[number] for number in range(3)]
    resolved = relations.resolve(size, from_place(place), refs, part_box=part_box)
    by = relations.shift(measured_box, resolved['box'])
    return {axis: round(value, 6) for axis, value in zip(relations.AXES, by)}, resolved


# ---- phase 3: holes -----------------------------------------------------------------------------------------------------------
def hole_points(hole: dict, refs: dict, part_box=None, notes: list | None = None) -> list[dict]:
    """Each hole's point on the face it enters: {x, y, z} in mm. A direction no relation fixes is refused; two centred relations centre
    the hole on the face (or body) both ways. A hole off the face named, but on another that faces the same way, enters that one
    (said in `notes`)."""
    face = refs.get(hole['enters'])
    if face is None or face['kind'] != 'face':
        raise Refused(f'{hole["enters"]} is not a face.')
    normal = face['axis']
    across = [number for number in range(3) if number != normal]
    points = []
    for number, specs in enumerate(hole['holes'], start=1):
        point: list = [None, None, None]
        point[normal] = face['at']
        centred = []
        for spec in specs:
            kind, target, mm = spec['relation'], spec['to'], float(spec.get('mm') or 0)
            ref = refs.get(target)
            if kind == 'centred':
                centred.append(target)
                continue
            if kind == 'at':
                if not (ref and ref['kind'] == 'frame') or ref['axis'] not in across:
                    raise Refused(f'hole {number}: at needs frame.{relations.AXES[across[0]]} or frame.{relations.AXES[across[1]]}, not {target}.')
                axis, value = ref['axis'], mm
            else:
                if not (ref and ref['kind'] == 'face') or ref['axis'] not in across:
                    words = ' or '.join(name for name, row in refs.items() if row['kind'] == 'face' and row['axis'] in across and not row.get('plane'))[:300]
                    raise Refused(f'hole {number}: {kind} needs a face across {hole["enters"]} (such as {words}), not {target}.')
                axis = ref['axis']
                value = ref['at'] - ref['way'] * mm if kind == 'inside' else ref['at'] + ref['way'] * mm
            if point[axis] is not None and abs(point[axis] - value) > 1e-6:
                raise Refused(f'hole {number}: two relations set it along {relations.AXES[axis]}.')
            point[axis] = value
        open_axes = [axis for axis in across if point[axis] is None]
        if centred and not open_axes:
            raise Refused(f'hole {number}: centred on {centred[0]}, but both directions are set already.')
        for index, axis in enumerate(open_axes if centred else []):    # each open direction from a centred relation, in order
            target = centred[min(index, len(centred) - 1)]
            body = part_box if target == 'part' else relations._box_of(refs, target)
            ref = refs.get(target)
            low, high = (body[:3], body[3:]) if body is not None else (ref['low'], ref['high']) if ref and ref['kind'] == 'face' else (None, None)
            if low is None or not (math.isfinite(low[axis]) and math.isfinite(high[axis])):
                raise Refused(f'hole {number}: centred on {target}, which has no middle along {relations.AXES[axis]}.')
            point[axis] = (low[axis] + high[axis]) / 2
        missing = [relations.AXES[axis] for axis in across if point[axis] is None]
        if missing:
            raise Refused(f'hole {number}: nothing fixes it along {" and ".join(missing)}.')
        if not _holds(face, point, across):
            # faces are named after the step that made them: after a pocket is cut, "<cut>.front" is the pocket's wall that faces front,
            # not the part's front (3.4 on the page 22 rerun, a hole along y at x 10 "off topPocket.front"). The hole goes in where the
            # drill meets the part: the outermost face that faces the same way and holds the point.
            where = ', '.join(f'{relations.AXES[axis]} {point[axis]:g}' for axis in across)
            entry = _entry_face(refs, face, point, across)
            if entry is None:
                faces = ', '.join(name for name, row in refs.items() if row['kind'] == 'face' and not row.get('plane')
                                  and row['axis'] == normal and row['way'] == face['way'])[:300]
                raise Refused(f'hole {number} ({where}) is off {hole["enters"]}, and off every face that faces the same way ({faces}).')
            point[normal] = refs[entry]['at']
            if notes is not None:
                notes.append(f'hole {number} ({where}) is off {hole["enters"]}: it enters {entry}, the face it meets there')
        points.append({axis: round(value, 6) for axis, value in zip(relations.AXES, point)})
    return points


def _holds(face: dict, point: list, across: list) -> bool:
    return all(face['low'][axis] - 1e-6 <= point[axis] <= face['high'][axis] + 1e-6 for axis in across)


def _entry_face(refs: dict, face: dict, point: list, across: list) -> str | None:
    """The face a hole meets first, coming in from outside along `face`'s way: of the faces that face the same way and hold the point,
    the outermost; a named face of the part before a box face at the same place."""
    found = [(row['at'] * row['way'], not name.startswith('part.'), name) for name, row in refs.items()
             if row['kind'] == 'face' and not row.get('plane') and row['axis'] == face['axis'] and row['way'] == face['way'] and _holds(row, point, across)]
    return max(found)[2] if found else None


def say_spec(spec: dict) -> str:
    """One relation that fixes a hole, in words: inside block.left 10, centred base."""
    mm = f' {spec["mm"]:g}' if spec['relation'] in ('inside', 'beyond', 'at') else ''
    return f'{spec["relation"]} {spec["to"]}{mm}'


# ---- phase 4: sketches on a face, extrudes by extent ----------------------------------------------------------------------------
def plane_facts(on: str, refs: dict) -> dict:
    """{axis, way, at} of the plane a sketch sits on: a face's (its outward normal), or a standard plane's."""
    if on in STANDARD:
        axis, way = STANDARD[on]
        return {'axis': axis, 'way': way, 'at': 0.0, 'standard': True}
    face = refs.get(on)
    if face is None or face['kind'] != 'face':
        raise Refused(f'{on} is not a flat face.')
    return {'axis': face['axis'], 'way': face['way'], 'at': face['at']}


def uv_words(axis: int, way: int) -> str:
    """The sketch axes on a face looking `way` along `axis` (PlaneFromFace: u = world Z x normal, level; v = normal x u; on a face
    looking up or down, u = +X and v = +Y or -Y)."""
    normal = [0.0, 0.0, 0.0]
    normal[axis] = float(way)
    if axis == 2:
        u = (1.0, 0.0, 0.0)
    else:
        u = (-normal[1], normal[0], 0.0)                        # Z x n
    v = (normal[1] * u[2] - normal[2] * u[1], normal[2] * u[0] - normal[0] * u[2], normal[0] * u[1] - normal[1] * u[0])

    def word(vector):
        number = max(range(3), key=lambda n: abs(vector[n]))
        return ('+' if vector[number] > 0 else '-') + 'XYZ'[number]
    return f'u along {word(u)}, v along {word(v)}'


def extrude_inputs(extent: dict, plane: dict, role: str | None, refs: dict, part_box=None) -> dict:
    """distance and reverse for an extrude on `plane` (plane_facts). A cut goes into the part, an add out of it; through and up_to
    work out both from where the part and the face are."""
    axis, way, at = plane['axis'], plane['way'], plane['at']
    if 'depth' in extent:
        inward = role == 'cut'
        if plane.get('standard'):        # on a datum plane a cut goes toward the part's middle; an add goes along the plane's normal
            middle = (part_box[axis] + part_box[axis + 3]) / 2 if part_box is not None else at
            reverse = inward and (1 if middle >= at else -1) != way
        else:
            reverse = inward             # a face's normal points out of the part
        return {'distance': float(extent['depth']), 'reverse': bool(reverse)}
    if extent.get('through'):
        if part_box is None:
            raise Refused('through: there is no part yet to go through.')
        low, high = part_box[axis] - THROUGH_MM, part_box[axis + 3] + THROUGH_MM
        far_up, far_down = (high - at) * way, (low - at) * way          # along the normal: how far each side reaches
        if far_up > 0 and far_down < 0 and not plane.get('standard'):
            return {'distance': round(-far_down, 6), 'reverse': True}    # a face of the part: through goes into it
        if abs(far_up) >= abs(far_down):
            return {'distance': round(abs(far_up), 6), 'reverse': far_up < 0}
        return {'distance': round(abs(far_down), 6), 'reverse': far_down > 0}
    if 'up_to' in extent:
        face = refs.get(extent['up_to'])
        if face is None or face['kind'] != 'face' or face['axis'] != axis:
            raise Refused(f'up_to {extent["up_to"]}: that face is not parallel to the sketch.')
        along = (face['at'] - at) * way
        if abs(along) < 1e-6:
            raise Refused(f'up_to {extent["up_to"]}: the sketch lies on that face already.')
        return {'distance': round(abs(along), 6), 'reverse': along < 0}
    raise Refused('extent must be a depth, through, or up_to a face.')


# ---- the references, in words (no coordinates) ---------------------------------------------------------------------------------
FACING = {(0, -1): 'faces left', (0, 1): 'faces right', (1, -1): 'faces front', (1, 1): 'faces back', (2, -1): 'faces down', (2, 1): 'faces up'}


def reference_words(refs: dict, real: tuple = (), limit: int = 40) -> str:
    """The references a relation may name, with the way each faces and its size, without coordinates (page 22, section 3.1). A sketch
    face says its u and v."""
    lines = []
    for name, row in refs.items():
        if row['kind'] != 'face' or row.get('plane'):
            continue
        sides = [round(row['high'][n] - row['low'][n], 2) for n in range(3) if n != row['axis']]
        size = ' x '.join(f'{value:g}' for value in sides) if all(math.isfinite(value) for value in sides) else ''
        sketch = f'; a sketch on it: {uv_words(row["axis"], row["way"])}' if name in real else ''
        lines.append(f'- {name}: flat, {FACING[(row["axis"], row["way"])]}{", " + size if size else ""}{sketch}')
        if len(lines) >= limit:
            break
    for name, row in refs.items():
        if row['kind'] == 'axis':
            direction = 'xyz'[max(range(3), key=lambda n: abs(row['dir'][n]))]
            lines.append(f'- {name}: an axis along {direction}' + (f', radius {row["radius"]:g}' if row.get('radius') else ''))
    lines.append('- frame.x, frame.y, frame.z: coordinates the description gives; XY, XZ, YZ: the standard planes')
    return '\n'.join(lines)


# ---- placement as one choice (page 22, after the build: "one choice, not a construction") ----------------------------------------
# The qwen4 probes paired the wrong face of the piece when they built relations themselves. So a piece's first answer is ONE sentence
# out of 2 to 4 complete placements the harness writes from the plan's words and the faces that exist; where the words read two ways
# ("20 in from the left": its left face, or its middle?) both are offered. "none of these" opens the full form on the retry.
NONE = 'none of these'
SIDE_WORDS = ('left', 'right', 'front', 'back')
CHOICE_WORDS = ('Where the piece goes: answer "placement" with ONE of the sentences offered (the harness measures the piece and puts it '
                'there; its sizes are the class\'s own). If none of them is what the description says, answer "none of these".')
_DISTANCE = __import__('re').compile(r'(\d+(?:\.\d+)?)\s*(?:mm\s*)?(?:in\s+)?from\s+(?:the\s+)?(?:\w+\s+)?(left|right|front|back)\b')
_FLUSH = __import__('re').compile(r'(?:flush with|at|along|on)\s+(?:the\s+)?(?:\w+\s+)?(left|right|front|back)\s+(?:end|edge|side|face)')


def _rel(relation, mine, to, mm=0):
    return {'relation': relation, 'mine': mine, 'to': to, 'mm': mm}


def _face(target: str, side: str) -> str:
    return f'{target}.{side}'


def _say_direction(number: int, part: dict, target: str) -> str:
    axis_word = ('left to right', 'front to back', 'up and down')[number]
    if 'centred_on' in part:
        return f'centred {axis_word} on {"the part" if part["centred_on"] == "part" else part["centred_on"]}'
    end = part['end']
    kind, mine, to, mm = end['relation'], end['mine'], end['to'], end.get('mm', 0)
    own = 'its middle' if mine == 'axis' else f'its {mine} face'
    if kind == 'against':
        if mine == 'bottom':
            return f'stands on {to}'
        if mine == 'top':
            return f'hangs under {to}'
        return f'touches {to} from outside ({own} against it)'
    if kind == 'flush':
        return f'{own} flush with {to}'
    if kind == 'inside':
        return f'{own} {mm:g} in from {to}'
    if kind == 'beyond':
        return f'{own} {mm:g} out past {to}'
    if kind == 'at':
        return f'{own} at {to[-1]} {mm:g}'
    return f'{kind} {to}'


def sentence(place: dict, target: str = '') -> str:
    return '; '.join(_say_direction(number, place[relations.AXES[number]], target) for number in (2, 0, 1))   # up and down first


def place_options(text: str, refs: dict, bodies: list[str], role: str | None = None, limit: int = 4) -> list[tuple[str, dict]]:
    """2 to 4 complete placements for a piece, as (sentence, place), from the plan row: the coordinates it states first (in its own
    terms), then its words ("on top", "20 in from the left"). The first is the plain reading."""
    worded = _word_options(text, refs, bodies, role, limit)
    stated = stated_options(text, worded[0][1]) if worded else []
    out, seen = [], set()
    for said, place in [*stated, *worded]:
        if said not in seen:
            seen.add(said)
            out.append((said, place))
    return out[:limit]


def _word_options(text: str, refs: dict, bodies: list[str], role: str | None = None, limit: int = 4) -> list[tuple[str, dict]]:
    """Placements from the row's words; on the origin for the first piece."""
    words = ' '.join(text.lower().split())
    if not bodies:              # the first piece: on the origin
        corner = {'x': {'end': _rel('at', 'left', 'frame.x')}, 'y': {'end': _rel('at', 'front', 'frame.y')}, 'z': {'end': _rel('at', 'bottom', 'frame.z')}}
        middle = {'x': {'end': _rel('at', 'axis', 'frame.x')}, 'y': {'end': _rel('at', 'axis', 'frame.y')}, 'z': {'end': _rel('at', 'bottom', 'frame.z')}}
        centre = {**middle, 'z': {'end': _rel('at', 'axis', 'frame.z')}}
        return [(sentence(place), place) for place in (corner, middle, centre)]
    named = [body for body in bodies if body != 'part' and __import__('re').search(rf'\b{__import__("re").escape(body.lower())}\b', words)]
    target = named[0] if named else ('part' if 'part' in bodies else bodies[0])
    if not all(_face(target, side) in refs for side in relations.SIDES):
        target = 'part' if 'part' in bodies else bodies[0]
    # up and down
    if any(word in words for word in ('under', 'below', 'beneath', 'underneath')):
        vertical = [{'end': _rel('against', 'top', _face(target, 'bottom'))}]
    elif role == 'cut':
        vertical = [{'end': _rel('flush', 'top', _face(target, 'top'))}, {'centred_on': target}]
    elif any(word in words for word in ('beside', 'next to', 'in front', 'behind', 'to the left', 'to the right', 'left of', 'right of')):
        vertical = [{'end': _rel('flush', 'bottom', _face(target, 'bottom'))}, {'end': _rel('against', 'bottom', _face(target, 'top'))}]
    else:
        vertical = [{'end': _rel('against', 'bottom', _face(target, 'top'))}]
    # across: x (left, right) and y (front, back)
    across = {0: [], 1: []}
    for number, side_a, side_b, beside_a, beside_b in ((0, 'left', 'right', ('to the left', 'left of'), ('to the right', 'right of', 'beside', 'next to')),
                                                        (1, 'front', 'back', ('in front',), ('behind',))):
        if any(word in words for word in beside_b):
            across[number].append({'end': _rel('against', side_a, _face(target, side_b))})
        elif any(word in words for word in beside_a):
            across[number].append({'end': _rel('against', side_b, _face(target, side_a))})
    for mm, side in _DISTANCE.findall(words):
        number = relations.SIDES[side][0]
        across[number] += [{'end': _rel('inside', side, _face(target, side), float(mm))},
                           {'end': _rel('inside', 'axis', _face(target, side), float(mm))}]
    for side in _FLUSH.findall(words):
        number = relations.SIDES[side][0]
        if not across[number]:
            across[number].append({'end': _rel('flush', side, _face(target, side))})
    for number in (0, 1):
        if not across[number]:
            across[number].append({'centred_on': target})
    # the plain reading first, then each other reading of one direction at a time
    first = {'x': across[0][0], 'y': across[1][0], 'z': vertical[0]}
    places = [first]
    for number, axis in enumerate(relations.AXES):
        for other in (across.get(number) if number < 2 else vertical)[1:]:
            places.append({**first, axis: other})
    if not any(all('centred_on' in place[axis] for axis in 'xy') for place in places):
        places.append({**first, 'x': {'centred_on': target}, 'y': {'centred_on': target}})
    out, seen = [], set()
    for place in places:
        said = sentence(place, target)
        if said not in seen:
            seen.add(said)
            out.append((said, place))
    return out[:limit]


def choice_schema(options: list[tuple[str, dict]]) -> dict:
    return {'type': 'string', 'enum': [said for said, _ in options] + [NONE]}


# ---- stated coordinates (the first bench, 2026-12-05: qwen4's plan rows give coordinates, and 37 of 37 offers missed) ------------
# "corner at (46,0,8)", "from x=40 to x=50", "x 0–100", "centred at x 10 and z 15", "from (85,0,-20) to (85,0,20)", "at the origin".
# Copying a stated number is what `at` is for; the sentences say it in the row's own terms so the model can recognise its plan.
import re as _re

_NUM = r'([-+]?\d+(?:\.\d+)?)'
_DASH = r'\s*(?:–|—|-|�|to|\.\.\.?|…)\s*'
_SIZE_GUARD = r'(?<![\d.] )(?<![\d.])'   # "20 x 40 x 30" is sizes: an x right after a number is not a coordinate
_RANGE = _re.compile(_SIZE_GUARD + r'\b([xyz])\s*(?:=\s*|from\s+)?' + _NUM + _DASH + r'(?:[xyz]\s*=?\s*)?' + _NUM, _re.I)
_FROM_TO = _re.compile(r'from\s+([xyz])\s*=\s*' + _NUM + r'\s*to\s*(?:[xyz]\s*=\s*)?' + _NUM, _re.I)
_TUPLE = r'\(\s*' + _NUM + r'\s*,\s*' + _NUM + r'\s*,\s*' + _NUM + r'\s*\)'
_LINE = _re.compile(r'from\s+(?:point\s+)?' + _TUPLE + r'\s*to\s*(?:point\s+)?' + _TUPLE, _re.I)
_POINT = _re.compile(_TUPLE)
_VALUE = _re.compile(_SIZE_GUARD + r'\b([xyz])\s*(?:=\s*|\s)' + _NUM + r'\b(?!\s*(?:mm\s*)?(?:–|—|-|�|to)\s*\d)', _re.I)
_LOW, _HIGH = {0: 'left', 1: 'front', 2: 'bottom'}, {0: 'right', 1: 'back', 2: 'top'}


def read_coordinates(text: str) -> dict:
    """The coordinates a plan row states, per axis (0, 1, 2): ('ends', low, high), ('face', value) for a low face (a corner), or
    ('value', value) that may be a face or a middle. Ranges and lines first, then points, then single values."""
    words = ' '.join(text.split())
    stated: dict = {}
    for match in _LINE.finditer(words):
        a, b = [float(v) for v in match.groups()[:3]], [float(v) for v in match.groups()[3:]]
        for number in range(3):
            if number not in stated:
                stated[number] = ('ends', min(a[number], b[number]), max(a[number], b[number])) if a[number] != b[number] else ('middle', a[number])
    for match in [*_FROM_TO.finditer(words), *_RANGE.finditer(words)]:
        number = 'xyz'.index(match.group(1).lower())
        low, high = sorted((float(match.group(2)), float(match.group(3))))
        if number not in stated and high > low:
            stated[number] = ('ends', low, high)
    corner = _re.search(r'corner|origin', words, _re.I) is not None
    for match in _POINT.finditer(words):
        for number, value in enumerate(float(v) for v in match.groups()):
            stated.setdefault(number, ('face' if corner else 'value', value))
    if _re.search(r'\b(?:at|from)\s+(?:the\s+)?origin\b', words, _re.I) and not _re.search(r'centred on the origin|centered on the origin', words, _re.I):
        for number in range(3):
            stated.setdefault(number, ('face', 0.0))
    if _re.search(r'cent(?:re|er)d? on the origin', words, _re.I):
        for number in (0, 1):
            stated.setdefault(number, ('middle', 0.0))
    for match in _re.finditer(r'\b(bottom|top|left|right|front|back) face at\s+([xyz])\s*=?\s*' + _NUM, words, _re.I):
        side, number = match.group(1).lower(), 'xyz'.index(match.group(2).lower())
        stated.setdefault(number, ('face' if side in _LOW.values() else 'high', float(match.group(3))))
    for match in _VALUE.finditer(words):
        number = 'xyz'.index(match.group(1).lower())
        stated.setdefault(number, ('value', float(match.group(2))))
    return stated


def _stated_part(number: int, how: str, values: tuple) -> dict:
    if how == 'ends':
        return {'ends': [_rel('at', _LOW[number], f'frame.{"xyz"[number]}', values[0]), _rel('at', _HIGH[number], f'frame.{"xyz"[number]}', values[1])]}
    if how == 'face':
        return {'end': _rel('at', _LOW[number], f'frame.{"xyz"[number]}', values[0])}
    if how == 'high':
        return {'end': _rel('at', _HIGH[number], f'frame.{"xyz"[number]}', values[0])}
    return {'end': _rel('at', 'axis', f'frame.{"xyz"[number]}', values[0])}       # a middle


def _say_stated(place: dict) -> str:
    """A placement made of stated coordinates, in the plan's own terms: a corner, ranges, centres."""
    parts = []
    lows = [place[axis].get('end') for axis in 'xyz']
    if all(end and end['relation'] == 'at' and end['mine'] == _LOW[number] for number, end in enumerate(lows)):
        return 'its lower-left-front corner at ({:g}, {:g}, {:g})'.format(*(end['mm'] for end in lows))
    for number, axis in enumerate('xyz'):
        part = place[axis]
        if 'ends' in part:
            parts.append(f'{axis} from {part["ends"][0]["mm"]:g} to {part["ends"][1]["mm"]:g}')
        elif 'centred_on' in part or part['end']['relation'] != 'at':
            parts.append(_say_direction(number, part, ''))
        elif part['end']['mine'] == 'axis':
            parts.append(f'centred at {axis} {part["end"]["mm"]:g}')
        else:
            parts.append(f'its {part["end"]["mine"]} face at {axis} {part["end"]["mm"]:g}')
    return '; '.join(parts)


def stated_options(text: str, fill: dict) -> list[tuple[str, dict]]:
    """Placements from the coordinates a row states; `fill`: the word reading for the axes it does not state. A single value is read as
    a face or as a middle: both are offered (the middle first when the row says centred, centre or axis)."""
    stated = read_coordinates(text)
    if not stated:
        return []
    middle_first = _re.search(r'cent(?:re|er)|axis|\bat x|\bat y|\bat z', text, _re.I) is not None
    # a round piece's "base at (0,0,0)": centred across its axis, its low end at the value along it
    base = _re.search(r'\bbase (?:at|point)|\bbase cent(?:re|er)', text, _re.I) is not None
    along = _re.search(r'along (?:the )?[+-]?([xyz])\b|\b([xyz])[- ]axis|[+-]([xyz]) direction', text, _re.I)
    length_axis = 'xyz'.index(next(group for group in along.groups() if group).lower()) if along else 2
    readings = [{}, {}]
    for number in range(3):
        if number not in stated:
            readings[0][number] = readings[1][number] = fill['xyz'[number]]
            continue
        how, *values = stated[number]
        if how in ('value', 'face') and base:
            first = 'face' if number == length_axis else 'middle'
            second = 'middle' if first == 'face' else 'face'
            readings[0][number], readings[1][number] = _stated_part(number, first, values), _stated_part(number, second, values)
            continue
        if how == 'value':
            first, second = ('middle', 'face') if middle_first else ('face', 'middle')
            readings[0][number], readings[1][number] = _stated_part(number, first, values), _stated_part(number, second, values)
        else:
            readings[0][number] = readings[1][number] = _stated_part(number, how, values)
    out, seen = [], set()
    for reading in readings:
        place = {axis: reading[number] for number, axis in enumerate('xyz')}
        said = _say_stated(place)
        if said not in seen:
            seen.add(said)
            out.append((said, place))
    return out
