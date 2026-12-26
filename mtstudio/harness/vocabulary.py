"""The closed lists the model chooses from, in one file (docs/harness/22; docs/harness/23 section 10). The schemas the model answers in,
the prompt cards, the checks and the telemetry columns are made from these lists, never written again elsewhere. Page 23 adds its
lists (deliverable kinds, document kinds, node sources) here.

Each list is an ordered mapping: value -> its meaning in one line. The lists stay in this Python module (the user's decision,
2026-12-05); a JSON file it loads comes later only if plugins need to add values.
"""
from __future__ import annotations

RELATIONS = {
    'against': 'my face touches that face from outside, facing it (my bottom against base.top: standing on it); mm a gap',
    'flush': 'my face lies in the same plane as that face, facing the same way',
    'inside': 'my face (or my axis) is mm in from that face, toward the part\'s middle',
    'beyond': 'my face is mm out past that face, away from the part',
    'at': 'my face (or my axis) is at a coordinate of the frame (to: frame.x, frame.y or frame.z); copy a stated coordinate',
    'centred': 'centred on that face or piece along one direction (mine: x, y or z)',
    'coaxial': 'my axis lies on that axis (a hole, a round face, an axis)',
    'along': 'my axis runs along a direction (x, y, z), an axis or a face\'s normal',
    'turned': 'turned mm degrees about my axis',
    'through': 'a cutter goes all the way through the part (or a named piece) along its axis',
    'depth': 'a cutter goes mm in from the face it enters',
    'mirror': 'a copy on the other side of a plane',
    'pattern': 'copies by count and spacing: a row along a direction or edge, a grid, or a circle about an axis',
}

ROLES = {
    'add': 'a new piece the harness joins into the part',
    'cut': 'a cutter or hole tool the harness cuts from the part',
    'feature': 'changes the part itself (a hole drilled in it, a fillet, a chamfer, a flange, a pattern of the part)',
    'reference': 'a plane, sketch, profile, point or axis',
    'separate': 'a piece kept apart until a later step joins it (a sub-part)',
}

REFERENCE_KINDS = {
    'face': 'a flat face of a step, by the way it faces: base.top, wall.front, base.top2',
    'round': 'a round face or a hole\'s wall: boss.round, bore.wall',
    'axis': 'the axis of a round face or hole: bore.axis',
    'edge': 'a straight edge where two named faces meet: base.edge(top, front)',
    'rim': 'a round edge where a round face meets a flat one: bore.rim(top)',
    'edge group': 'edges by description: base.top: edges, base: vertical edges, bore: rims',
    'part': 'a face of the whole part\'s box: part.top, part.front',
    'piece': 'a face of the new piece itself (mine): left, right, front, back, bottom, top, axis',
    'frame': 'the frame: frame.x, frame.y, frame.z (coordinates) and frame.YZ, frame.XZ, frame.XY (datum planes)',
}

# Page 23 section 10.1 (agreed 2026-12-05, b576b12a). A weldment is an assembly by default: weld and bond keep the parts as parts.
JOINT_KINDS = {
    'weld': 'parts of a weldment, kept as parts; the weld recorded between them (a weld joint: weld a to b); fused into one body only when asked',
    'bond': 'glued parts, kept as parts; the bond recorded; fused only when asked',
    'bolt': 'kept apart; a fastener from the catalogue through holes the interface makes on both parts',
    'pin': 'kept apart; a pin in coaxial holes; may turn (a joint)',
    'press': 'kept apart; a shaft in a bore with an interference fit',
    'slide': 'kept apart; one part slides over or into the other with a small clearance (a cap on a pen, a lid on a jar); they overlap on purpose',
    'contact': 'kept apart; the parts only touch',
}

INPUT_KINDS = {   # what a request may bring (stage 0); code fills it in, the model never chooses it
    'text': 'the person\'s words, over one or more turns',
    'image': 'a photo or a picture of a part or product',
    'sketch': 'a hand sketch, or a sketch made in the Studio',
    'drawing': 'an engineering drawing (waits for the drawing path; page 23 section 12)',
    'selection': 'what is selected in the open model: a part, a face, a feature',
    'document': 'a document of the project: a specification, a standard, a table',
    'cad file': 'an imported STEP or mesh file',
}

DELIVERABLES = {   # what the request asks for (stage 1); the model may choose several
    'part': 'a new part: one class file built by one feature plan',
    'assembly': 'parts placed and joined by interfaces; a weldment is one',
    'document': 'a document about a part or assembly (which kind: DOCUMENT_KINDS)',
    'change': 'a change to the open model: a size, a feature added or removed, a part swapped',
    'question': 'an answer, with nothing made: goes to the helper',
}

DOCUMENT_KINDS = {   # when a document is asked for ("quote" is left out until there is a cost model)
    'drawing': 'a sheet with views and dimensions of a part or assembly',
    'parts list': 'the parts of an assembly, with counts and library numbers',
    'cut list': 'stock, lengths and flat patterns of sheet and frame parts',
    'build instructions': 'the order to put the assembly together',
    'specification': 'what the design must do: loads, sizes, standards, materials',
    'notes': 'knowledge objects on a part: a note, a warning, a process call-out',
    'presentation': 'render shots of the design (View > Render, Shots)',
}
DOCUMENT_MADE_BY = {   # page 23's "made by" column: who writes each kind
    'drawing': 'the model picks views and sizes that matter; code lays out',
    'parts list': 'code, from the tree',
    'cut list': 'code (Fabricate)',
    'build instructions': 'order from the interfaces; the model writes the words',
    'specification': 'the model writes; values cited from the model',
    'notes': 'the model writes; placed on named features',
    'presentation': 'code',
}

NODE_KINDS = {   # a node of the product tree (stage 2)
    'assembly': 'children: parts, sub-assemblies and the interfaces between them',
    'part': 'one class file; one body, or several only as separate sub-parts before they are joined',
    'document': 'attached to the node it is about',
}

NODE_SOURCES = {   # where a part or assembly comes from (stage 2)
    'library': 'used as it is: a library part, a fastener from the catalogue, a part the person already has',
    'variant': 'the closest library part, copied, then changed by the edit route',
    'new': 'made from nothing by the step agent',
    'imported': 'from a cad file',
}

SIZE_STATUS = {   # each size in the request record (stage 1)
    'stated': 'the person gave it: checked against the build',
    'guessed': 'the model chose it: never checked against; asked about before the build when it matters',
    'answered': 'the person chose it from a question: checked like a stated size',
    'from library': 'taken from a library part or catalogue (an M8 bolt\'s length): checked against that source',
}

QUESTION_TOPICS = {   # what a stage-1 or stage-3 question is about: {topic, about, words, options (2 to 4)}
    'size': 'a guessed size that matters',
    'deliverable': 'what is wanted is unclear',
    'source': 'a library part looks close',
    'joint': 'how two parts join is not said',
    'reference': 'which face, edge or part is meant',
    'count': 'how many: holes, legs, copies',
    'material': 'the material is not said, and a check or document needs it',
}
QUESTION_OPTIONS = {   # page 23's "options are" column: every option is a value the pipeline can use without the model
    'size': 'numbers, the first the model\'s guess',
    'deliverable': 'DELIVERABLES values, or document kinds',
    'source': 'the candidates by name, and new',
    'joint': 'JOINT_KINDS values',
    'reference': 'reference names that exist now',
    'count': 'numbers',
    'material': 'material names from the library',
}

NODE_STATUS = {   # where a node is, shown on its card (stage 7) and recorded in telemetry
    'planned': 'in the tree, not started',
    'asking': 'waiting for the person to answer a question',
    'building': 'its steps are running',
    'built': 'built and its checks pass',
    'built with issues': 'built, and some checks do not pass: the card says which',
    'failed': 'did not build',
    'applied': 'the person applied it to the project',
}

LISTS = {'relation': RELATIONS, 'role': ROLES, 'reference kind': REFERENCE_KINDS, 'joint kind': JOINT_KINDS,
         'input kind': INPUT_KINDS, 'deliverable': DELIVERABLES, 'document kind': DOCUMENT_KINDS, 'node kind': NODE_KINDS,
         'node source': NODE_SOURCES, 'size status': SIZE_STATUS, 'question topic': QUESTION_TOPICS, 'node status': NODE_STATUS}

# The model's answer fields that hold a value of a list, as telemetry columns: field -> list.
ANSWER_COLUMNS = {'role': 'role'}


def words(name: str) -> tuple:
    """The values of one list, in order."""
    return tuple(LISTS[name])


def meaning(name: str, value: str) -> str:
    return LISTS[name][value]


def enum_schema(name: str) -> dict:
    """The JSON schema of one value of a list: an enum, its meanings in the description."""
    values = LISTS[name]
    return {'type': 'string', 'enum': list(values), 'description': '; '.join(f'{value}: {text}' for value, text in values.items())}


def card(name: str) -> str:
    """The list as prompt text: "value: meaning." for each value."""
    return ' '.join(f'{value}: {text}.' for value, text in LISTS[name].items())


def check(name: str, value) -> str:
    """'' when `value` is in the list; else the problem, with the values it takes."""
    return '' if value in LISTS[name] else f'{value!r} is not a {name}: one of {", ".join(LISTS[name])}'


def columns(answer: dict | None) -> dict:
    """The telemetry columns of one model answer: each field that holds a list value."""
    return {field: (answer or {}).get(field) for field in ANSWER_COLUMNS}
