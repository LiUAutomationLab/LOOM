"""Guided part creation in the chat (docs/harness/16): ask, plan, build feature by feature.

For "make me a part ..." the model no longer writes MT. It writes a part spec (harness/part_spec.py): the features in building order,
each size marked as stated, assumed or unsure, and the questions it could not decide. The harness checks the spec with no model (real
outlines, a cut that removes something, one solid of the stated size) and sends back what is wrong, a few times. The person then sees:

  * the plan: the feature list, in CAD words ("Extrude the base sketch on XY, 0 to 10 mm");
  * the questions, each with a box to answer, and the assumptions, each editable;
  * Build step by step: spec_mt writes the MT (no model), the kernel builds every step at once, and each step comes back with its
    measurements, a picture, and the MT of the part up to that step, to put in the draft or save as a new part.

Answers go back to the model with the spec it wrote, and it revises the spec: one round, not a new start.
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

NEW_PART = re.compile(r'^\s*(please\s+)?((can|could|would|will)\s+you\s+(please\s+)?)?(make|create|build|design|model|draw)\s+(me\s+)?(a|an|one)\b'
                      r'|\bnew (part|assembly)\b|\bfrom scratch\b|^\s*(i|we)\s+(need|want)\s+(a|an)\s+(new\s+)?\w+', re.I)
ANSWERS = re.compile(r'^\s*Answers to your questions\b', re.I)
MAX_ROUNDS = 3

SPEC_PROMPT = """You turn a person's description of ONE part into a part spec: what the part is, written down before anyone models it.
The Studio builds the part from your spec with no further help, so the spec must say everything about the shape.
Decide what the description leaves open the way an engineer would, and say so: every number you chose goes in "assumptions" with the reason.
Anything you cannot decide sensibly, and that changes the shape, goes in "questions" (at most 3, short, each answerable in a few words).
Never ask again what the person already answered. A size you chose is an assumption they can change, not a question ("Is the width 60 mm?" is not a question).
Mark each dimension "sure" when the description states it and "unsure" when you chose it.
Answer with the JSON only."""


def wants(question: str, context: dict, history: list) -> bool:
    """A request to make a new part, or the answers to the questions of one: the guided route."""
    return follow_up(question, context, history) or bool(NEW_PART.search(question or ''))


def follow_up(question: str, context: dict, history: list) -> bool:
    """The answers to an open card or plan, or a change to what the conversation just made: these continue the guided route whatever
    starts the turn (in the model-led mode too, where no word list picks a new request)."""
    if ANSWERS.search(question or ''):
        return True
    from mtstudio.studio.chat import request as studio_chat_request
    if studio_chat_request.previous_request(history) and not studio_chat_request.NEW_QUESTION.search(question or ''):
        return True   # the reply to the request card's questions, typed instead of picked
    if studio_chat_request.wants_change(question, history):
        return True   # a change to the assembly just built: back to its piece (stage 7)
    plan = previous_plan(history)
    if plan and re.search(r'\b(change|make|set|use|instead|bigger|smaller|wider|longer|thicker|thinner|add|remove)\b', question or '', re.I) \
            and not re.match(r'\s*(what|why|how|which|is|are|does|do)\b', question or '', re.I) and not about_open_model(question, context, plan):
        return True   # a follow-up to a plan still being shaped: revise the spec, not the file
    return False


# "set the open bracket's thickness to 5 mm" after a hook was planned is about the open file, not the plan (audit CS-033)
OPEN_MODEL = re.compile(r'\b(the|this) open\b|\bopen (model|file|part|one|document)\b|\b(this|the|current) (file|model in the file)\b'
                        r'|\bcurrent (model|file|part)\b|\bin the file\b', re.I)


def about_open_model(question: str, context: dict, plan: dict) -> bool:
    """The message names the open model ("the open bracket", "this file") or one of its modules or parameters that the plan does not have."""
    if OPEN_MODEL.search(question or ''):
        return True
    source = (context or {}).get('source') or ''
    names = set(re.findall(r'^\s*module\s+[\w.]+(?:<[^>]*>)?\s+(\w+)\s*;', source, re.M))
    names |= set(re.findall(r'^\s*parameter\s+\w+\s+(\w+)', source, re.M))
    planned = json.dumps((plan or {}).get('spec') or plan or {}, default=str).lower()
    words = set(re.findall(r'[A-Za-z_]\w+', question or ''))
    return any(len(name) >= 4 and name in words and name.lower() not in planned for name in names)


def previous_plan(history: list) -> dict | None:
    """The spec the last turns planned, if the conversation is shaping a part."""
    for turn in reversed(history[-3:]):
        for item in reversed(turn.get('observations') or []):
            if item.get('skill') == 'plan_part' and (item.get('result') or {}).get('spec'):
                return item['result']
    return None


def system_prompt(root, notes: str = '') -> str:
    """The spec prompt; `notes` (sight.build_notes: the short form and the part's skill) go before the format, so the format is the last
    thing the model reads."""
    from mtstudio.harness import spec_reader
    return SPEC_PROMPT + (notes or '') + '\n\n' + spec_reader.FORMAT.replace('from the drawing', 'from the description').replace('the drawing', 'the description') \
        + '\n\n' + spec_reader.EXAMPLE


def first_message(question: str, previous: dict | None) -> str:
    if previous:
        return ('The spec you wrote before:\n' + json.dumps(previous['spec'], ensure_ascii=False) +
                f'\n\nThe person now says: {question}\nRevise the spec: apply what they said, drop the questions they answered, keep the rest. '
                'Send the whole spec as JSON only.')
    return f'Write the part spec for this part. The person says: {question}\nSizes are in millimetres unless they say otherwise. Answer with the JSON only.'


def draft(ask, root, question: str, previous: dict | None, emit=lambda event: None, notes: str = '', answered=()) -> dict:
    """The model writes the spec, the harness checks it and sends back what is wrong, up to MAX_ROUNDS times; the best round is kept.
    `ask(messages)` returns the model's text. `notes`: the routed skill's method and the short form (sight.build_notes)."""
    from mtstudio.harness import part_spec, spec_reader
    messages = [{'role': 'system', 'content': system_prompt(root, notes)}, {'role': 'user', 'content': first_message(question, previous)}]
    best, best_score, rounds = None, None, []
    for number in range(1, MAX_ROUNDS + 1):
        emit({'type': 'status', 'text': 'Writing the part spec' if number == 1 else f'Fixing the spec ({number} of {MAX_ROUNDS})'})
        text = ask(messages)
        messages.append({'role': 'assistant', 'content': text})
        try:
            spec = spec_reader.parse(text)
        except ValueError as error:
            rounds.append({'round': number, 'issues': [str(error)]})
            messages.append({'role': 'user', 'content': f'{error} Send the whole spec again as one JSON object.'})
            continue
        result = part_spec.check(spec, root)
        result = {**result, 'issues': [*result['issues'], *below_ground(result)]}
        result['ok'] = result['ok'] and not below_ground(result)
        rounds.append({'round': number, 'issues': result['issues'][:8]})
        if result.get('spec') is not None:
            score = (result.get('geometry') is None, len(result['issues']))
            if best is None or score <= best_score:
                best, best_score = (spec, result), score
        if result['ok']:
            break
        messages.append({'role': 'user', 'content': 'The harness checked the spec and found:\n- ' + '\n- '.join(result['issues'][:8]) +
                         '\nFix these and send the whole corrected spec as JSON.'})
    if best is None:
        return {'ok': False, 'spec': None, 'issues': rounds[-1]['issues'] if rounds else ['No spec came back.'], 'rounds': rounds,
                'questions': [], 'assumptions': [], 'features': []}
    return plan(best[0], best[1], rounds, answered)


GROUND_MM = 0.5


def below_ground(result: dict) -> list[str]:
    """A part made from words rests on the ground: nothing below z = 0 (the user, 2026-12-11: parts often ended up under the ground plane).
    A drawing's part keeps the drawing's frame, so this is for the new-part spec only."""
    low = ((result.get('geometry') or {}).get('min') or [0, 0, 0])[2]
    if low >= -GROUND_MM:
        return []
    return [f'The part reaches z = {low:g} mm, below the ground. Put it on the ground: the base sits on z = 0 and the part rises in +z '
            '(a plan outline on XY extruded up; a front-view outline on XZ drawn from v = 0 up). Keep it centred in x and y.']


MAX_QUESTIONS = 3
# "Is bracket width 60 mm?", "Should the thickness be 5 mm?": a size the model chose, asked back as yes/no. It is an assumption on the card,
# which the person can change; asked as a question it made a second round of six (the Chat look review, 2026-12-11)
GUESSED_SIZE = re.compile(r'^\s*(is|are|should|shall|will|do you want|would)\b[^?]{0,80}?\d+(?:[.,]\d+)?\s*(mm|cm|m|in|°|deg)\b\s*(\([^)]*\))?\s*\?\s*$', re.I)   # the size ends it
ANSWER_LINE = re.compile(r'^\s*[-*]?\s*(?:\[\d+\]\s*)?(.+?)\s*(?:→|->)\s*.+$')


def answered_questions(question: str, history: list) -> list[str]:
    """The questions the person answered in this message and in earlier turns ("- [0] How is the pipe held? → bolt")."""
    found = []
    for text in [*(str(turn.get('question') or '') for turn in history or []), str(question or '')]:
        if ANSWERS.search(text) or re.match(r'\s*My answers\b', text, re.I):
            found += [match.group(1) for line in text.splitlines() if (match := ANSWER_LINE.match(line))]
    return found


def _words(text: str) -> set:
    return {word for word in re.findall(r'[a-z0-9]+', text.lower()) if len(word) > 2 and word not in {'the', 'and', 'for', 'should', 'how', 'what', 'which', 'with', 'are', 'does'}}


def asks(questions: list, answered=()) -> list:
    """The questions worth putting to the person: none already answered (most of their words shared), no size asked back as yes/no, at most
    MAX_QUESTIONS."""
    done = [_words(text) for text in answered]
    def repeat(text):
        words = _words(text)
        return any(words and old and len(words & old) / min(len(words), len(old)) >= 0.6 for old in done)
    return [text for text in questions if not GUESSED_SIZE.search(str(text)) and not repeat(str(text))][:MAX_QUESTIONS]


def plan(spec: dict, result: dict, rounds: list | None = None, answered=()) -> dict:
    """What the plan card shows: the features in CAD words, the questions, the assumptions, and the spec's own measurements."""
    from mtstudio.harness import part_spec
    clean = part_spec.clean(spec)
    geometry = result.get('geometry') or {}
    steps = {row['feature']: row for row in geometry.get('steps') or []}
    questions = asks(list(dict.fromkeys([*(clean.get('questions') or []), *(result.get('questions') or [])])), answered)
    return {'ok': bool(result.get('ok')), 'spec': clean, 'title': clean.get('title') or 'Part', 'issues': result.get('issues', [])[:8],
            'questions': questions, 'assumptions': list(clean.get('assumptions') or [])[:10], 'rounds': rounds or [],
            'features': [{'id': row['id'], 'kind': row['kind'], 'label': label(row), **({'volume_mm3': steps[row['id']]['volume_mm3'],
                          'change_mm3': steps[row['id']]['change_mm3'], 'bodies': steps[row['id']]['bodies']} if row['id'] in steps else {})}
                         for row in clean['features']],
            'size_mm': geometry.get('size'), 'volume_mm3': geometry.get('volume_mm3'), 'bodies': geometry.get('bodies')}


def _plane_name(plane) -> str:
    if isinstance(plane, str):
        return plane
    if isinstance(plane, dict) and 'face_at' in plane:
        return 'the face at (' + ', '.join(f'{v:g}' for v in plane['face_at']) + ')'
    return 'a sloped plane'


def _span(depth) -> str:
    if isinstance(depth, (list, tuple)) and len(depth) == 2:
        return f'{depth[0]:g} to {depth[1]:g} mm'
    return ''


def label(feature: dict) -> str:
    """A step in the words a CAD tutorial would use."""
    kind, name = feature['kind'], feature['id']
    if kind in ('add', 'cut'):
        verb = 'Extrude' if kind == 'add' else 'Cut'
        if feature.get('revolve'):
            return f"{'Revolve' if kind == 'add' else 'Revolve-cut'} the {name} sketch on {_plane_name(feature.get('plane'))}, {feature['revolve'].get('angle', 360):g}°"
        how = 'through the part' if feature.get('through') else _span(feature.get('depth'))
        shape = 'circle' if 'circle' in (feature.get('profile') or {}) else 'sketch'
        return f"{verb} the {name} {shape} on {_plane_name(feature.get('plane'))}, {how}".rstrip(', ')
    if kind == 'hole':
        depth = 'through' if feature.get('through') else f"{feature.get('depth', 0):g} mm deep"
        extra = ' counterbored' if feature.get('counterbore') else ' countersunk' if feature.get('countersink') else ''
        return f"Drill a Ø{feature.get('diameter', 0):g} mm hole{extra}, {depth} ({name})"
    if kind in ('fillet', 'chamfer'):
        amount = feature.get('size', feature.get('radius' if kind == 'fillet' else 'distance', 0))   # the cleaned spec keeps it as `size`
        size = f"R{amount:g}" if kind == 'fillet' else f"{amount:g} mm"
        count = len(feature.get('edges') or [])
        return f"{'Round' if kind == 'fillet' else 'Chamfer'} {count} edge{'s' if count != 1 else ''} {size} ({name})"
    if kind == 'pattern':
        of = ', '.join(feature.get('of') or [])
        if feature.get('circular'):
            return f"Pattern {of} round an axis: {feature['circular'].get('count')} in all"
        return f"Pattern {of} in a row: {(feature.get('linear') or {}).get('count')} in all"
    if kind == 'mirror':
        return f"Mirror {', '.join(feature.get('of') or [])}"
    if kind == 'op':
        return f"{feature.get('class', 'Operation')} ({name})"
    return name


def reply_text(result: dict) -> str:
    """The chat answer under the plan card: what happens next, in a line or two."""
    if not result.get('spec'):
        return 'I could not write a spec for that part: ' + '; '.join(result.get('issues') or [])[:400]
    parts = [f"Here is the plan for **{result['title']}**: {len(result['features'])} step{'s' if len(result['features']) != 1 else ''}"
             + (f", about {' × '.join(f'{v:g}' for v in result['size_mm'])} mm" if result.get('size_mm') else '') + '.']
    if result.get('questions'):
        parts.append('Answer the questions below (or build with my assumptions), then build it step by step.')
    else:
        parts.append('Check the assumptions, then build it step by step.')
    if result.get('issues'):
        parts.append('The spec still has problems I could not fix: ' + '; '.join(result['issues'][:3]))
    return ' '.join(parts)


# ------------------------------------------------------------------ looking at the pictures
VISION_MODEL = 'qwen3-vl:8b-instruct'   # the drawing critic's default (kernel/drawing_critic.py); MT_VISION_MODEL overrides both


def vision_endpoint(root) -> tuple[str, str]:
    """(Ollama's /api/chat address, the vision model): the chat's Ollama server, the vision model the drawing critic uses."""
    import os
    from mtstudio.studio.chat.service import ModelConfig
    config = ModelConfig.load(Path(root))
    base = (config.base_url if config.provider == 'ollama' and config.base_url else 'http://127.0.0.1:11434').rstrip('/')
    base = base[:-3] if base.endswith('/v1') else base
    return base + '/api/chat', os.environ.get('MT_VISION_MODEL', VISION_MODEL)


def picture_check(root, steps: list, ask=None) -> list:
    """For each step, the vision model's yes or no to one narrow question: does the picture show what the step says? Numbers cannot see a
    hole on the wrong face or a leg standing beside the seat; a picture can. `ask(url, body)` is the HTTP call (a test passes its own)."""
    url, model = vision_endpoint(root)
    if ask is None:
        import urllib.request

        def ask(address, body):
            request = urllib.request.Request(address, data=json.dumps(body).encode('utf-8'), headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(request, timeout=120) as response:   # the chat's own Ollama address (private network or this PC)
                return json.load(response)
    rows = []
    for number, step in enumerate(steps[:12], 1):
        image = str(step.get('image') or '')
        if not image.startswith('data:image/png;base64,') or len(image) > 2_000_000:
            rows.append({'index': number, 'ok': None, 'reason': 'No picture to check.'})
            continue
        question = (f'This is a 3D CAD picture of a part after the step: "{step.get("label", "")}". Does the picture show that step done on the '
                    'part (the right feature, in a sensible place)? Answer "yes" or "no" first, then one short sentence on what you see.')
        body = {'model': model, 'stream': False, 'think': False, 'keep_alive': '10m', 'options': {'temperature': 0, 'num_ctx': 4096},
                'messages': [{'role': 'user', 'content': question, 'images': [image.split(',', 1)[1]]}]}
        try:
            text = ((ask(url, body) or {}).get('message') or {}).get('content', '').strip()
        except Exception as error:   # noqa: BLE001  (no vision model on this server: say so on the step)
            rows.append({'index': number, 'ok': None, 'reason': f'The picture check could not run ({type(error).__name__}): is {model} installed?'})
            continue
        verdict = re.match(r'\W*(yes|no)\b', text, re.I)
        rows.append({'index': number, 'ok': (verdict.group(1).lower() == 'yes') if verdict else None, 'reason': text[:240], 'model': model})
    return rows


# ------------------------------------------------------------------ building, step by step
def build(root, spec: dict, name: str = 'Part', pictures: bool = True) -> dict:
    """Every step built at once, with its measurements, a picture, and the MT of the part up to that step."""
    from mtstudio.harness import part_spec, snapshot, spec_mt
    from mtstudio.language.mt_names import mt_name
    root = Path(root).resolve()
    spec = part_spec.clean(spec)
    result = part_spec.check(spec, root)
    if not result.get('geometry'):
        raise ValueError('The spec does not build: ' + '; '.join(result['issues'][:3]))
    name = mt_name(name or spec.get('title') or 'Part', style='keep', prefix='Part', max_len=60)
    workspace, names = part_spec.build_steps(spec, root)
    meshes = {mesh.get('output_port'): mesh for mesh in (workspace.get('wireframe') or {}).get('meshes') or []}
    measured = {row['feature']: row for row in result['geometry'].get('steps') or []}
    steps = []
    for index, (feature_id, kind) in enumerate(names, 1):
        feature = next(row for row in spec['features'] if row['id'] == feature_id)
        partial = {**spec, 'features': spec['features'][:index]}
        source = spec_mt.source(partial, name, root=root)[0]
        mesh = meshes.get(f'step{index}')
        image = ''
        if pictures and mesh and mesh.get('vertices') and mesh.get('triangles'):
            try:
                png, _ = snapshot.picture([mesh], view='iso', width=360, height=270)
                image = 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
            except Exception:   # noqa: BLE001  (a picture is a help, never a reason to fail the step)
                image = ''
        row = measured.get(feature_id, {})
        bounds = mesh.get('bounds') if mesh else None
        steps.append({'index': index, 'feature': feature_id, 'kind': kind, 'label': label(feature), 'volume_mm3': row.get('volume_mm3'),
                      'change_mm3': row.get('change_mm3'), 'bodies': row.get('bodies'),
                      'size_mm': [round((bounds[i + 3] - bounds[i]) * 1000, 2) for i in range(3)] if bounds else None,
                      'image': image, 'source': source})
    return {'name': name, 'steps': steps, 'ok': bool(result['ok']), 'issues': result['issues'][:6],
            'warnings': [str(w) for w in (workspace.get('warnings') or [])][:3],
            **({'validation': _validation(spec, meshes.get(f'step{len(names)}'))} if spec.get('dimensions') and names else {})}


def _validation(spec: dict, mesh: dict | None) -> dict:
    """The finished part (the last step) against the plan's stated dimensions, one by one (harness/validator.against_spec, no model)."""
    from mtstudio.harness import part_grade, validator
    try:
        solids = part_grade._solids(part_grade._output_shapes({'wireframe': {'meshes': [mesh]}})) if mesh else []
        return validator.against_spec(spec, solids=solids)
    except Exception as error:   # noqa: BLE001  (the steps are still shown)
        return {'verdict': 'unknown', 'matched': 0, 'total': 0, 'rows': [], 'mismatches': [], 'unchecked': [], 'problems': [],
                'summary': f'The dimension check could not run: {type(error).__name__}: {error}'[:300]}
