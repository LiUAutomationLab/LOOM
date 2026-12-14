"""The picture check for the everyday tier of create_bench: does the built part look like the object it was asked to be?

The size-and-fill grader (create_bench.grade_open) cannot tell a dished spoon bowl from a flat one, or a fork with tines from a paddle.
This check draws the part from three sides and asks a model that reads images two things, in two calls:

1. Blind: what everyday object is this? It is told nothing of the task, so it cannot just agree. The answer passes when it contains
   one of the task's names (a spoon may be called a ladle or a scoop).
2. The task's own questions, each with the answer a good build gives, as yes/no. One of them is a control whose right answer is "no"
   ("is it just a plain block or a plain cylinder?"), so a judge that says yes to everything fails it.

The part passes when the blind name matches and every answer is the expected one. The judge is one fixed model for every row, so a
model's parts are never judged by itself alone, and it runs after the bench (`create_bench --judge-pictures`), not inside the timed run.
"""
from __future__ import annotations

import base64
import io
import json
import math
import time
from pathlib import Path

CONTROL = ('Is it just a plain rectangular block or a plain cylinder, with nothing else to it?', 'no')
NAME_SCHEMA = {'type': 'object', 'properties': {'object': {'type': 'string'}}, 'required': ['object']}
VIEWS = ((35, 28), (215, 28), (35, 75))   # azimuth, elevation: front-right above, back-left above, nearly from the top


def answer_schema(count: int) -> dict:
    keys = [f'q{n}' for n in range(1, count + 1)]
    return {'type': 'object', 'properties': {key: {'type': 'string', 'enum': ['yes', 'no']} for key in keys}, 'required': keys}


def _direction(azimuth: float, elevation: float) -> tuple:
    a, e = math.radians(azimuth), math.radians(elevation)
    return (math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e))


def picture(root: Path, source_path: str, source: str) -> str | None:
    """A PNG (base64) of the built part from three sides, side by side; None when it does not build or cannot be drawn."""
    from PIL import Image
    from mtstudio.harness import view_render
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    try:
        built = evaluate_library_workspace(Path(root), {'source_path': source_path, 'source': source})
        scene = view_render.scene_of(built.get('wireframe') or {})
        scene['paths'] = []
        box = view_render.box_of(scene)
        if not scene['bodies'] or not box:
            return None
        views = []
        for azimuth, elevation in VIEWS:
            up = (0.0, 0.0, 1.0) if elevation < 80 else (0.0, 1.0, 0.0)
            camera = view_render.Camera(direction=_direction(azimuth, elevation), up=up).fit_box(box)
            png, _, _ = view_render.render(scene, camera, width=400, height=320, paths=False)
            views.append(Image.open(io.BytesIO(png)))
        strip = Image.new('RGB', (sum(view.width for view in views) + 8 * (len(views) - 1), views[0].height), (200, 204, 210))
        x = 0
        for view in views:
            strip.paste(view, (x, 0))
            x += view.width + 8
        buffer = io.BytesIO()
        strip.save(buffer, format='PNG', optimize=True)
        return base64.b64encode(buffer.getvalue()).decode('ascii')
    except Exception:      # noqa: BLE001  (a part that cannot be drawn fails the check, it does not stop the judging)
        return None


def questions(task: dict) -> list[tuple[str, str]]:
    return [tuple(row) for row in task['look']['questions']] + [CONTROL]


def named(answer: str, names: list[str]) -> bool:
    text = ' ' + ''.join(ch if ch.isalnum() else ' ' for ch in answer.lower()) + ' '
    return any(f' {name.lower()} ' in text or f' {name.lower()}s ' in text for name in names)


def judge(png: str | None, task: dict, client) -> dict:
    """{'pass', 'object', 'named', 'answers': [{question, want, got}], 'seconds'}: the two calls for one drawn part."""
    started = time.monotonic()
    if png is None:
        return {'pass': False, 'object': None, 'named': False, 'answers': [], 'seconds': 0.0, 'error': 'not drawn'}
    note = ('The picture shows one 3D CAD part, drawn from three sides: from the front-right above, from the back-left above, and '
            'from nearly straight above. The arrows in the corners are only the X, Y, Z axes.')
    blind = client.answer([{'role': 'user', 'content': note + ' What everyday object is this part? Answer with the object\'s name in one '
                            'to three words, as JSON {"object": ...}.', 'images': [png]}], NAME_SCHEMA)
    try:
        thing = str(json.loads(blind['content']).get('object', ''))
    except ValueError:
        thing = blind['content'][:80]
    asked = questions(task)
    lines = '\n'.join(f'q{n}: {question}' for n, (question, _) in enumerate(asked, start=1))
    reply = client.answer([{'role': 'user', 'content': f"{note} It is meant to be a {task['object']}. Look at the picture and answer each "
                            f"question yes or no, from what you see, not from what a {task['object']} usually has:\n{lines}", 'images': [png]}],
                          answer_schema(len(asked)))
    try:
        got = json.loads(reply['content'])
    except ValueError:
        got = {}
    answers = [{'question': question, 'want': want, 'got': got.get(f'q{n}')} for n, (question, want) in enumerate(asked, start=1)]
    is_named = named(thing, task['look']['names'])
    return {'pass': is_named and all(row['got'] == row['want'] for row in answers), 'object': thing, 'named': is_named, 'answers': answers,
            'seconds': round(time.monotonic() - started, 1)}


def check(row: dict) -> dict:
    """The result as a grader check, in the shape create_bench's other checks have."""
    return {'pass': row['pass'], 'got': row.get('object'), 'want': 'looks like the object', 'named': row.get('named'),
            'answers': row.get('answers'), 'seconds': row.get('seconds')}
