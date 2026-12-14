"""Stage 3 of the pipeline (docs/harness/23 section 4): the interfaces of an assembly, written before its parts are placed.

An interface says how two pieces meet, in page 22's words: one relation between a face of each (`against`, `flush`, `inside`,
`beyond`), or a direction (`centred`, `coaxial`), plus a joint kind from `vocabulary.JOINT_KINDS` and, for a bolt or a pin, an ISO
size. The model answers one schema-forced call: the piece ids, faces, relations, joints and sizes are enums, so it cannot make one up.
Code then checks, with no model:

  * both pieces exist and differ; the faces fit the relation; a number only where the relation takes one;
  * every piece is connected to the first one (the ground). A piece with no path to it is asked about ("What is the shelf attached
    to?"), never left floating;
  * a bolt or a pin has a size; without one it is asked (M5, M6, M8, M10).

Pieces are the tree's part nodes, a node with a count of 4 giving leg_1 ... leg_4, so that each copy has its own interfaces.

    pieces(tree)                       the pieces to place, in tree order: [{'id', 'node', 'name', 'source', 'library'}]
    propose(client, record, tree)      {'interfaces', 'pieces', 'questions', 'issues', 'telemetry'}
    check(rows, pieces)                the same checks on any list (no model): (interfaces, issues, questions)
    answer(result, answers)            the person's choices put in by code ({index: choice}); returns the new result
"""
from __future__ import annotations

import json
import time

from mtstudio.harness import vocabulary as vocab
from mtstudio.harness.request_record import parse

FACES = ('left', 'right', 'front', 'back', 'bottom', 'top')
DIRECTIONS = ('x', 'y', 'z')
FACE_RELATIONS = ('against', 'flush', 'inside', 'beyond')
RELATIONS = (*FACE_RELATIONS, 'centred', 'coaxial')     # the relations that hold between parts (page 22 section 7)
TAKES_MM = ('against', 'inside', 'beyond')
SIZES = ('M3', 'M4', 'M5', 'M6', 'M8', 'M10', 'M12')
FASTENED = ('bolt', 'pin')
FITS = ('slide', 'press')   # one piece over or into the other: their boxes overlap on purpose
MAX_QUESTIONS = 3
MAX_PIECES = 24
INVERSE = {'against': 'against', 'flush': 'flush', 'inside': 'beyond', 'beyond': 'inside', 'centred': 'centred', 'coaxial': 'coaxial'}


def pieces(tree: dict) -> list[dict]:
    """The leaf part nodes, each copy its own piece."""
    nodes = tree.get('nodes') or []
    parents = {node['parent'] for node in nodes}
    out = []
    for node in nodes:
        if node['kind'] != 'part' or node['id'] in parents:
            continue
        count = max(1, int(node.get('count') or 1))
        for number in range(1, count + 1):
            out.append({'id': node['id'] if count == 1 else f"{node['id']}_{number}", 'node': node['id'],
                        'name': node['name'] if count == 1 else f"{node['name']} {number}", 'source': node.get('source', 'new'),
                        'library': node.get('library', '')})
    return out[:MAX_PIECES]


def schema(ids: list[str]) -> dict:
    side = {'type': 'string', 'enum': [*FACES, *DIRECTIONS]}
    row = {'type': 'object', 'additionalProperties': False, 'required': ['a', 'a_face', 'relation', 'b', 'b_face', 'mm', 'joint', 'size'],
           'properties': {'a': {'type': 'string', 'enum': ids}, 'a_face': side, 'relation': {'type': 'string', 'enum': list(RELATIONS)},
                          'b': {'type': 'string', 'enum': ids}, 'b_face': {'type': 'string', 'enum': [*FACES, *DIRECTIONS, '']},
                          'mm': {'type': 'number'}, 'joint': {'type': 'string', 'enum': list(vocab.JOINT_KINDS)},
                          'size': {'type': 'string', 'enum': ['', *SIZES]}}}
    return {'type': 'object', 'additionalProperties': False, 'required': ['interfaces'],
            'properties': {'interfaces': {'type': 'array', 'items': row}}}


SYSTEM = """You write how the pieces of an assembly meet, before they are placed. Each interface ties piece a to piece b.
Faces: left, right, front, back, bottom, top (x right, y back, z up; front is -y). Relations:
{relations}
For against, flush, inside and beyond give a face on each piece (a_face, b_face) and mm (a gap, or how far in or out; 0 when none).
For centred give the direction in a_face (x, y or z) and leave b_face empty: a is centred on b along it.
For coaxial give the axis direction in a_face (x, y or z): a and b share an axis along it.
Joints: {joints}
For a bolt or a pin give its ISO size (M3 to M12) when the request says it, else leave size empty and the person is asked.
When one piece slides over or into another (a cap on a pen, a lid on a jar, a sleeve on a shaft), use joint slide: the outer piece's
bottom inside the inner piece's top by the overlap in mm, and coaxial along z. Never put a cap or lid against the top: it fits over it.
Give each piece enough relations to fix it in x, y and z against pieces already fixed; the first piece stays where it is.
Example, a plate with a bracket standing on its middle, bolted with M8:
{{"interfaces": [{{"a": "bracket", "a_face": "bottom", "relation": "against", "b": "plate", "b_face": "top", "mm": 0, "joint": "bolt", "size": "M8"}},
 {{"a": "bracket", "a_face": "x", "relation": "centred", "b": "plate", "b_face": "", "mm": 0, "joint": "bolt", "size": "M8"}},
 {{"a": "bracket", "a_face": "y", "relation": "centred", "b": "plate", "b_face": "", "mm": 0, "joint": "bolt", "size": "M8"}}]}}
Answer with the JSON only."""


def system_prompt() -> str:
    cards = {name: text for name, text in vocab.LISTS['relation'].items() if name in RELATIONS}
    return SYSTEM.format(relations=' '.join(f'{name}: {text}.' for name, text in cards.items()), joints=vocab.card('joint kind'))


def messages_for(record: dict, found: list[dict]) -> list[dict]:
    lines = [f"Request: {record.get('subject') or ''}"]
    sizes = [f"{row['name']} {row['value']:g} {row['unit']}" for row in record.get('sizes') or []]
    if sizes:
        lines.append('Sizes: ' + '; '.join(sizes))
    lines.append('Pieces (id: name): ' + '; '.join(f"{row['id']}: {row['name']}" for row in found))
    return [{'role': 'system', 'content': system_prompt()}, {'role': 'user', 'content': '\n'.join(lines)}]


def _key(row: dict) -> tuple:
    return (row['a'], row['b'], row['relation'], row['a_face'], row['b_face'])


def check(rows: list, found: list[dict]) -> tuple[list[dict], list[str], list[dict]]:
    """The interfaces corrected by rules, what was corrected, and the questions to ask."""
    ids = [row['id'] for row in found]
    names = {row['id']: row['name'] for row in found}
    clean, issues, seen = [], [], set()
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        a, b, relation = row.get('a'), row.get('b'), row.get('relation')
        if a not in ids or b not in ids or a == b:
            issues.append(f'interface {a}-{b}: {"a piece with itself" if a == b else "no such piece"}: dropped')
            continue
        if relation not in RELATIONS:
            issues.append(f'interface {a}-{b}: {relation!r} is not a relation between parts: dropped')
            continue
        a_face, b_face = str(row.get('a_face') or ''), str(row.get('b_face') or '')
        if relation in FACE_RELATIONS and (a_face not in FACES or b_face not in FACES):
            issues.append(f'interface {a}-{b}: {relation} needs a face on each piece: dropped')
            continue
        if relation in ('centred', 'coaxial'):
            if a_face not in DIRECTIONS:
                issues.append(f'interface {a}-{b}: {relation} needs a direction (x, y or z): dropped')
                continue
            b_face = ''
        try:
            mm = float(row.get('mm') or 0)
        except (TypeError, ValueError):
            mm = 0.0
        if relation not in TAKES_MM and mm:
            issues.append(f'interface {a}-{b}: {relation} takes no number: {mm:g} dropped')
            mm = 0.0
        if mm < 0:
            issues.append(f'interface {a}-{b}: a negative distance made positive')
            mm = -mm
        joint = row.get('joint') if row.get('joint') in vocab.JOINT_KINDS else 'contact'
        size = row.get('size') if row.get('size') in SIZES and joint in FASTENED else ''
        out = {'a': a, 'a_face': a_face, 'relation': relation, 'b': b, 'b_face': b_face, 'mm': mm, 'joint': joint, 'size': size}
        if _key(out) in seen:
            continue
        seen.add(_key(out))
        clean.append(out)
    # one joint per pair of pieces: the first one given (a pair bolted on one relation and welded on another is a mistake)
    joints = {}
    for row in clean:
        pair = frozenset((row['a'], row['b']))
        if pair in joints and joints[pair] != row['joint']:
            issues.append(f"{row['a']}-{row['b']}: two joint kinds ({joints[pair]}, {row['joint']}): kept {joints[pair]}")
            row['joint'] = joints[pair]
        joints.setdefault(pair, row['joint'])
    questions = []
    for pair, joint in joints.items():
        if joint in FASTENED and not any(row['size'] for row in clean if frozenset((row['a'], row['b'])) == pair):
            a, b = sorted(pair, key=ids.index)
            questions.append({'topic': 'joint', 'about': f'{a}|{b}', 'kind': 'size', 'words': f'What size {joint} joins the {names[a]} and the {names[b]}?',
                              'options': ['M5', 'M6', 'M8', 'M10'], 'other': ''})
    for group in _unconnected(clean, ids):
        if len(questions) >= MAX_QUESTIONS:
            issues.append('more pieces not connected than can be asked at once')
            break
        piece = group[0]
        reached = [i for i in ids if i not in group][:4]
        questions.append({'topic': 'reference', 'about': piece, 'kind': 'attach', 'words': f'What does the {names[piece]} stand on?',
                          'options': reached, 'other': ''})
    return clean, issues, questions[:MAX_QUESTIONS]


def _unconnected(rows: list[dict], ids: list[str]) -> list[list[str]]:
    """The groups of pieces with no path to the first one, each in tree order."""
    if not ids:
        return []
    group = {i: i for i in ids}

    def top(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i
    for row in rows:
        group[top(row['a'])] = top(row['b'])
    ground = top(ids[0])
    out: dict = {}
    for i in ids:
        if top(i) != ground:
            out.setdefault(top(i), []).append(i)
    return list(out.values())


def propose(client, record: dict, tree: dict) -> dict:
    started, found = time.monotonic(), pieces(tree)
    if len(found) < 2:
        return {'interfaces': [], 'pieces': found, 'questions': [], 'issues': ['one piece: no interfaces'], 'telemetry': {}}
    reply = client.answer(messages_for(record, found), schema([row['id'] for row in found]))
    try:
        raw = parse(reply.get('content') or '')
    except (ValueError, json.JSONDecodeError):
        raw = {'interfaces': []}
    rows, issues, questions = check(raw.get('interfaces') or [], found)
    return {'interfaces': rows, 'pieces': found, 'questions': questions, 'issues': issues,
            'telemetry': {'model': getattr(client, 'model', ''), 'seconds': round(time.monotonic() - started, 1), 'raw': raw}}


def answer(result: dict, answers: dict) -> dict:
    """A size question sets the size on that pair's interfaces; an attach question adds "stands on it": the piece's bottom against the
    chosen piece's top, centred on it in x and y (contact). Unanswered questions stay."""
    out = json.loads(json.dumps(result))
    left = []
    for index, question in enumerate(out.get('questions') or []):
        choice = answers.get(index, answers.get(str(index)))
        if choice is None or choice not in question['options']:
            left.append(question)
            continue
        if question['kind'] == 'size':
            pair = set(question['about'].split('|'))
            for row in out['interfaces']:
                if {row['a'], row['b']} == pair:
                    row['size'] = choice
        elif question['kind'] == 'attach':
            piece = question['about']
            out['interfaces'] += [{'a': piece, 'a_face': 'bottom', 'relation': 'against', 'b': choice, 'b_face': 'top', 'mm': 0.0, 'joint': 'contact', 'size': ''},
                                  {'a': piece, 'a_face': 'x', 'relation': 'centred', 'b': choice, 'b_face': '', 'mm': 0.0, 'joint': 'contact', 'size': ''},
                                  {'a': piece, 'a_face': 'y', 'relation': 'centred', 'b': choice, 'b_face': '', 'mm': 0.0, 'joint': 'contact', 'size': ''}]
    out['questions'] = left
    rows, issues, questions = check(out['interfaces'], out['pieces'])
    out.update(interfaces=rows, issues=[*out.get('issues', []), *issues])
    asked = {(q['kind'], q['about']) for q in left}
    out['questions'] = [*left, *[q for q in questions if (q['kind'], q['about']) not in asked]][:MAX_QUESTIONS]
    return out
