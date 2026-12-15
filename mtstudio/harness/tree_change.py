"""Stage 7 of the pipeline (docs/harness/23 section 8): a change goes back to its node, not to the start.

An assembly plan (`plan`: the pieces, the interfaces, the parts and the last solve) is kept with the turn. A change in words ("make the
plate 20 mm thick", "leave a 5 mm gap under the bracket", "weld it instead") is read by one schema-forced call into one of three kinds,
its piece and interface chosen from enums of the real ones:

  * `size`: a piece's size along x, y or z. The piece's class must take that size as an input (`params`, e.g. {"z": "sizeZ"}); the
    assembly then sets it on the component. A piece whose class has no such input is asked about, not faked;
  * `gap`: an interface's number (a gap, or how far in or out);
  * `joint`: an interface pair's joint kind, and the size for a bolt or pin.

Code applies it, solves the assembly again from the interfaces and says what moved and what stayed: when the plate gets thicker, the
bracket standing on it moves up and nothing else does. A change that names no piece the plan has, or two equally, is a question.

    read(client, plan, text)        the change as {'kind', 'piece', 'axis', 'value', 'interface', 'joint', 'size'}, checked
    apply(plan, change)             {'plan', 'moved', 'stayed', 'issues', 'questions'} (no model, no kernel)
"""
from __future__ import annotations

import json

from mtstudio.harness import assembly_stage, interfaces
from mtstudio.harness import vocabulary as vocab
from mtstudio.harness.request_record import parse

KINDS = ('size', 'gap', 'joint')


def schema(plan: dict) -> dict:
    ids = [piece['id'] for piece in plan['pieces']]
    return {'type': 'object', 'additionalProperties': False, 'required': ['kind', 'piece', 'axis', 'value', 'interface', 'joint', 'size'],
            'properties': {'kind': {'type': 'string', 'enum': list(KINDS)}, 'piece': {'type': 'string', 'enum': ids},
                           'axis': {'type': 'string', 'enum': ['x', 'y', 'z', '']}, 'value': {'type': 'number'},
                           'interface': {'type': 'integer', 'minimum': -1, 'maximum': max(0, len(plan['interfaces']) - 1)},
                           'joint': {'type': 'string', 'enum': ['', *vocab.JOINT_KINDS]}, 'size': {'type': 'string', 'enum': ['', *interfaces.SIZES]}}}


def _describe(plan: dict) -> str:
    lines = ['Pieces: ' + '; '.join(f"{piece['id']} ({piece['name']}), size x {_size(plan, piece['id'])[0]:g}, y {_size(plan, piece['id'])[1]:g}, "
                                    f"z {_size(plan, piece['id'])[2]:g} mm" for piece in plan['pieces'] if piece['id'] in plan['solved']['placed'])]
    lines.append('Interfaces:')
    for index, row in enumerate(plan['interfaces']):
        faces = f"{row['a']}.{row['a_face']} {row['relation']} {row['b']}.{row['b_face']}" if row['b_face'] else f"{row['a']} {row['relation']} on {row['b']} along {row['a_face']}"
        lines.append(f"{index}: {faces}{' ' + format(row['mm'], 'g') + ' mm' if row['mm'] else ''}, {row['joint']}{' ' + row['size'] if row['size'] else ''}")
    return '\n'.join(lines)


SYSTEM = """You read one change to an assembly that is already placed. Kinds:
size: a piece's size along x, y or z becomes value (mm). Give piece, axis, value; interface -1.
gap: the number of one interface (a gap, how far in or out) becomes value (mm). Give interface (its index) and value; piece is either side.
joint: the joint of one interface's two pieces becomes joint (and size for a bolt or a pin). Give interface, joint, size.
x is right, y is back, z is up: thickness of a flat piece lying down and height are z. Answer with the JSON only."""


def read(client, plan: dict, text: str) -> dict:
    reply = client.answer([{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': f"{_describe(plan)}\n\nThe change: {text}"}], schema(plan))
    try:
        raw = parse(reply.get('content') or '')
    except (ValueError, json.JSONDecodeError):
        raw = {}
    return {'kind': raw.get('kind') if raw.get('kind') in KINDS else '', 'piece': str(raw.get('piece') or ''), 'axis': str(raw.get('axis') or ''),
            'value': raw.get('value'), 'interface': raw.get('interface', -1), 'joint': str(raw.get('joint') or ''), 'size': str(raw.get('size') or ''),
            'words': text}


def _size(plan: dict, piece: str) -> list[float]:
    box = plan['solved']['placed'][piece]['box']
    return [round(box[axis + 3] - box[axis], 6) for axis in range(3)]


def _part(plan: dict, piece_id: str) -> dict:
    piece = next(row for row in plan['pieces'] if row['id'] == piece_id)
    key = piece_id if piece_id in plan['parts'] else piece['node']
    return plan['parts'].setdefault(key, {})


def apply(plan: dict, change: dict) -> dict:
    out = json.loads(json.dumps(plan))
    issues, questions = [], []
    ids = [piece['id'] for piece in out['pieces']]
    names = {piece['id']: piece['name'] for piece in out['pieces']}
    kind = change.get('kind')
    try:
        value = float(change.get('value'))
    except (TypeError, ValueError):
        value = None
    index = change.get('interface')
    index = index if isinstance(index, int) and 0 <= index < len(out['interfaces']) else None
    if kind == 'size':
        piece, axis = change.get('piece'), change.get('axis')
        if piece not in ids or axis not in ('x', 'y', 'z'):
            questions.append({'about': 'piece', 'words': 'Which piece changes size?', 'options': ids[:4]})
        elif value is None or value <= 0:
            questions.append({'about': piece, 'words': f'What size should the {names[piece]} be along {axis}?', 'options': [f'{v:g}' for v in _size(out, piece)][:1]})
        else:
            info = _part(out, piece)
            param = (info.get('params') or {}).get(axis)
            if not param:
                questions.append({'about': piece, 'words': f"The {names[piece]}'s class ({info.get('class')}) has no input for its size along {axis}. "
                                  'Change its own file, or pick another change?', 'options': ['change its file', 'cancel']})
            else:
                axis_number = 'xyz'.index(axis)
                box = list(info['box'])
                box[axis_number + 3] = box[axis_number] + value       # the class grows from its own low end
                info['box'] = box
                info.setdefault('set', {})[param] = value
                node = next(row['node'] for row in out['pieces'] if row['id'] == piece)
                if sum(row['node'] == node for row in out['pieces']) > 1 and piece not in out['parts']:
                    issues.append(f'{piece}: every copy of its part changes (they share one class)')
    elif kind == 'gap':
        if index is None:
            questions.append({'about': 'interface', 'words': 'Which joint does the gap belong to?',
                              'options': [f"{row['a']}-{row['b']}" for row in out['interfaces'] if row['relation'] in interfaces.TAKES_MM][:4]})
        elif out['interfaces'][index]['relation'] not in interfaces.TAKES_MM:
            questions.append({'about': str(index), 'words': f"{out['interfaces'][index]['relation']} takes no distance. Make it a gap (against) or an offset (inside)?",
                              'options': ['against', 'inside']})
        elif value is None or value < 0:
            questions.append({'about': str(index), 'words': 'How big a gap?', 'options': ['0', '1', '2', '5']})
        else:
            out['interfaces'][index]['mm'] = value
    elif kind == 'joint':
        joint = change.get('joint')
        if index is None or joint not in vocab.JOINT_KINDS:
            questions.append({'about': 'interface', 'words': 'Which joint changes, and to what?', 'options': list(vocab.JOINT_KINDS)[:4]})
        else:
            pair = {out['interfaces'][index]['a'], out['interfaces'][index]['b']}
            size = change.get('size') if change.get('size') in interfaces.SIZES else ''
            for row in out['interfaces']:
                if {row['a'], row['b']} == pair:
                    row['joint'], row['size'] = joint, size if joint in interfaces.FASTENED else ''
            rows, more, asked = interfaces.check(out['interfaces'], out['pieces'])
            out['interfaces'] = rows
            issues += more
            questions += asked
    else:
        questions.append({'about': 'kind', 'words': 'Is that a size, a gap or a joint change?', 'options': list(KINDS)})
    for piece, under in (change.get('attach') or {}).items():   # an answer to "what does it stand on?" after the change (audit CS-015)
        if piece in ids and under in ids and piece != under:
            out['interfaces'] += [{'a': piece, 'a_face': 'bottom', 'relation': 'against', 'b': under, 'b_face': 'top', 'mm': 0.0, 'joint': 'contact', 'size': ''},
                                  {'a': piece, 'a_face': 'x', 'relation': 'centred', 'b': under, 'b_face': '', 'mm': 0.0, 'joint': 'contact', 'size': ''},
                                  {'a': piece, 'a_face': 'y', 'relation': 'centred', 'b': under, 'b_face': '', 'mm': 0.0, 'joint': 'contact', 'size': ''}]
    if questions:
        return {'plan': plan, 'changed': [], 'moved': [], 'stayed': [], 'issues': issues, 'questions': questions}
    before = {piece: where['box'] for piece, where in plan['solved']['placed'].items()}
    out['solved'] = assembly_stage.solve(out['pieces'], out['interfaces'], {**out['parts']})
    issues += out['solved']['issues']
    changed = [change['piece']] if kind == 'size' else []
    moved = [piece for piece, where in out['solved']['placed'].items() if piece in before and piece not in changed
             and max(abs(a - b) for a, b in zip(where['box'], before[piece])) > 1e-6]
    stayed = [piece for piece in out['solved']['placed'] if piece not in moved and piece not in changed]
    return {'plan': out, 'changed': changed, 'moved': moved, 'stayed': stayed, 'issues': issues,
            'questions': [{**row, 'solve': True} for row in out['solved']['questions']]}   # asked by the solve: answered by where it stands (attach)
