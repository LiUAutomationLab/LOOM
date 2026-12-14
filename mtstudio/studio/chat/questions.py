"""Questions to the person as a card (ask_person): what the Chat needs to know before it can make or change something.

The model used to write its questions as prose ("Where should the new holes be? Should they follow the same circle...?") and the person typed
the answers back. Now it calls ask_person with up to four questions, each with a few answers to choose from (the one its measurements support
marked recommended, chosen in advance), and, when the answer is a place on the part, a way to point at it in the 3D view. The turn ends there
and the panel shows one card with every question (ui/src/chat/QuestionCard.jsx); the person's choices and points come back as the next message.

An option that is a place can carry `at_mm`: points in the model's coordinates, taken by the model from its tool results (a measured hole
circle, a face centre). The panel previews them as markers in the real 3D view, so no picture of the part has to be drawn. They are checked
here to be finite numbers and, when the part's size is known, to lie near the part; anything else is dropped, never guessed.
"""
from __future__ import annotations

import math

MAX_QUESTIONS = 4
MAX_OPTIONS = 4
MAX_POINTS = 24
POINT_KINDS = ('face', 'edge', 'corner', 'point', 'any')

CONTRACT = {
    'label': 'Questions for you',
    'requires': [],
    'produces': ['QuestionCard'],
    'description': (
        'Ask the person what you need to know before you can make or change something, as one card they answer with clicks. Use this '
        'instead of writing questions in your answer whenever the request leaves a size, a place, a count or a choice open. Up to 4 '
        'questions of a few words, each with 2 to 4 answers of 2 to 4 words to choose from (no explanations in brackets); put the answer your measurements support first and mark it recommended '
        '(for example the size of the existing holes). When the answer is a place on the part (where to put a hole, which face to cut '
        'from), add `point` so the person can click it in the 3D view, and give each place-like option `at_mm`, the points it means in '
        'model coordinates taken from your tool results, so it can be previewed. The person can always type their own answer. After '
        'calling this, stop: their answers come back as the next message.'),
    'parameters': {
        'type': 'object',
        'properties': {
            'intro': {'type': 'string', 'description': 'One short sentence: what you are about to do and why you ask'},
            'questions': {
                'type': 'array', 'maxItems': MAX_QUESTIONS,
                'items': {
                    'type': 'object',
                    'properties': {
                        'text': {'type': 'string', 'description': 'The question in at most 6 words, such as "Which edges to fillet?"'},
                        'options': {
                            'type': 'array', 'maxItems': MAX_OPTIONS,
                            'items': {
                                'type': 'object',
                                'properties': {
                                    'label': {'type': 'string', 'description': 'The answer in 2 to 4 words, such as "6 mm" or "Bottom corners"'},
                                    'recommended': {'type': 'boolean'},
                                    'at_mm': {'type': 'array', 'description': 'For a place: points [x, y, z] in mm in model coordinates',
                                              'items': {'type': 'array', 'items': {'type': 'number'}}},
                                },
                                'required': ['label'],
                            },
                        },
                        'point': {
                            'type': 'object',
                            'description': 'Let the person answer by clicking the part in 3D',
                            'properties': {
                                'kind': {'type': 'string', 'enum': list(POINT_KINDS)},
                                'many': {'type': 'boolean', 'description': 'Several clicks (one per hole, say)'},
                                'label': {'type': 'string', 'description': 'The button in 2 to 4 words, such as "Pick in 3D"'},
                            },
                        },
                    },
                    'required': ['text'],
                },
            },
        },
        'required': ['questions'],
        'additionalProperties': False,
    },
}


def _text(value, limit) -> str:
    return ' '.join(str(value or '').split())[:limit]


def _points(value, box) -> list:
    """Finite [x, y, z] mm triples, near the part when its box is known; at most MAX_POINTS."""
    out = []
    for row in value if isinstance(value, list) else []:
        if not (isinstance(row, (list, tuple)) and len(row) == 3):
            continue
        try:
            point = [float(item) for item in row]
        except (TypeError, ValueError):
            continue
        if not all(math.isfinite(item) for item in point):
            continue
        if box and not all(low - margin <= item <= high + margin for item, (low, high, margin) in zip(point, box)):
            continue   # far outside the part: a guess, not a place on it
        out.append([round(item, 3) for item in point])
        if len(out) >= MAX_POINTS:
            break
    return out


def _box(context) -> list | None:
    """The part's extent per axis with a margin, from the measured box in the context (min x, y, z then max), if there is one."""
    box = (context or {}).get('box_mm')
    if not (isinstance(box, (list, tuple)) and len(box) == 6):
        return None
    try:
        low, high = [float(item) for item in box[:3]], [float(item) for item in box[3:]]
    except (TypeError, ValueError):
        return None
    return [(a, b, max(5.0, 0.25 * (b - a))) for a, b in zip(low, high)]


def clean(arguments: dict, context: dict | None = None) -> dict:
    """The card as the panel shows it, or an error the model can fix."""
    arguments = arguments if isinstance(arguments, dict) else {}
    box = _box(context)
    questions = []
    for index, row in enumerate((arguments.get('questions') or [])[:MAX_QUESTIONS]):
        if not isinstance(row, dict):
            continue
        text = _text(row.get('text'), 160)
        if not text:
            continue
        options, recommended = [], False
        for option in (row.get('options') or [])[:MAX_OPTIONS]:
            if not isinstance(option, dict) or not _text(option.get('label'), 90):
                continue
            item = {'label': _text(option.get('label'), 90)}
            if option.get('recommended') and not recommended:   # one recommended answer per question
                item['recommended'] = recommended = True
            points = _points(option.get('at_mm'), box)
            if points:
                item['at_mm'] = points
            options.append(item)
        point = row.get('point') if isinstance(row.get('point'), dict) else None
        if point:
            kind = point.get('kind') if point.get('kind') in POINT_KINDS else 'any'
            point = {'kind': kind, 'many': bool(point.get('many')), 'label': _text(point.get('label'), 60) or 'Point on the model'}
        if not options and not point:
            continue   # a question with nothing to choose and nothing to point at is a typed answer only: still allowed below
        if options and not recommended:
            options[0]['recommended'] = True   # the first answer is chosen in advance when the model marked none
        questions.append({'id': f'q{index + 1}', 'text': text, 'options': options, **({'point': point} if point else {})})
    if not questions:
        return {'error': 'Give at least one question with answers to choose from or a way to point at the part.'}
    return {'intro': _text(arguments.get('intro'), 200), 'questions': questions}
