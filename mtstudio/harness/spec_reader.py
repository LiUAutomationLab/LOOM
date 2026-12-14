"""Read a sketch, drawing or photo into a part spec (see part_spec), with the harness checking each attempt.

The model is shown the images and asked for one JSON spec. The harness checks it (outlines, depths, chained dimensions, the features
built into one solid of the stated overall size) and sends back what is wrong, a few times. What is left after the last round is
saved with its issues and questions, for a person to look at before anything is modelled: a misread size is cheap to fix in a table
and expensive to find in a finished model.

`start` runs this in the background and keeps its progress in `<project>/harness/spec_status.json`, so the Studio can show it.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import part_spec, runs

ROUNDS = 3
STATUS_PATH = ('harness', 'spec_status.json')

FORMAT = """Write the part as JSON, millimetres and degrees, in this shape:
{
  "title": "short name",
  "origin": "where x, y, z = 0 is on the part, in words",
  "overall": {"x": length, "y": width, "z": height},          // the finished part's size along each axis
  "views": [{"name": "front", "axes": "XZ", "width": w, "height": h}],   // each view's outer size, as that view's own dimensions show it
  "stated": {"volume_mm3": v},                               // only if the drawing itself states a volume (or leave it out)
  "features": [ ... ],                                       // in building order; the first one adds material
  "dimensions": [{"id": "D1", "name": "base length", "value": 80, "view": "top", "confidence": "sure"}],
  "chains": [{"parts": ["D2", "D3"], "total": "D1"}],      // dimensions in a row that add up to an overall one
  "notes": ["anything the features below cannot make"],
  "assumptions": ["what you decided where the drawing does not say"],
  "questions": ["what you could not read or decide"]
}
Features are the CAD operations, one per step, as a machinist would make the part:
- Extrude: {"id": "base", "kind": "add" or "cut", "plane": P, "profile": {"outline": [[a, b], ...]}, "depth": [from, to]}. A cut may say "through": true instead of a depth.
- Revolve: {"id": "shaft", "kind": "add" or "cut", "plane": P, "profile": {"outline": [...]}, "revolve": {"axis": [[a, b], [a, b]], "angle": 360}}: the half-section beside the axis, spun round it.
- Hole: {"id": "h1", "kind": "hole", "at": [x, y, z], "direction": [x, y, z], "diameter": d, "depth": t or "through": true}, optionally
  "counterbore": {"diameter": D, "depth": t} or "countersink": {"diameter": D, "angle": 90}. "at" is the centre where it enters, "direction" points into the part.
- Fillet / chamfer: {"id": "r1", "kind": "fillet", "radius": r, "edges": [[x, y, z], ...]} or {"kind": "chamfer", "distance": c, "edges": [...]}: a point on each edge (its midpoint).
- Pattern: {"id": "row", "kind": "pattern", "of": ["h1"], "linear": {"direction": [x, y, z], "spacing": s, "count": n}} or
  "circular": {"centre": [x, y, z], "axis": [x, y, z], "count": n, "angle": 360}: n counts the original; copies are added or cut as the original was.
- Mirror: {"id": "m", "kind": "mirror", "of": ["boss"], "plane": {"point": [x, y, z], "normal": [x, y, z]}}.
- Op: {"id": "shell", "kind": "op", "class": "ShellSolid", "inputs": {"thickness": 2, "open": "top"}}: any operation of the Studio's library,
  listed below, with its inputs by name. An op with a Solid input changes the part; one without makes a solid that is added ("result": "add")
  or cut ("result": "cut"). Use the kinds above for plain extrusions, revolves, holes, fillets, patterns and mirrors, and an op for the rest
  (a shell, a rib, a draft, a slot, a thread, a groove, a loft, a sweep).
Planes P: "XY" (a = x, b = y, depth along z), "XZ" (a = x, b = z, depth along y), "YZ" (a = y, b = z, depth along x),
{"face_at": [x, y, z]}: the flat face of the part through that point (best for anything on a face: a boss, a pocket, a hole pattern on a
sloped face; the origin is the point, the normal points out of the part, a runs level along the face and b up it, so depth [0, h] stands
out of the face and [-d, 0] goes into it), or any plane
{"origin": [x, y, z], "normal": [x, y, z], "u": [x, y, z]}: a = along u, b = along normal x u, depth along the normal. A sloped face, and
anything on it (a boss, a pocket, a hole), is a sketch on such a plane: origin on the face, normal out of it.
"depth": [from, to] are the two ends along the plane's normal, measured from the plane's origin.
An outline lists its corners in order round the profile. An arc to the next corner is {"to": [a, b], "centre": [a, b], "ccw": true}
(ccw true: counter-clockwise with a to the right and b up; false: clockwise). A circle profile is {"circle": {"centre": [a, b], "diameter": d}}.
Give every dimension you read from the drawing, with "confidence": "unsure" when you are not certain of a number.
Write each view's outer size from that view alone: the checks compare the views with each other and with the features.
Place each feature on the side the drawing shows, in all three directions: y = 0 is the front. In a third-angle drawing (most; the top view
is above the front view) the top view's bottom edge is the front and its top edge the back, and the right view is right of the front view;
in a first-angle drawing (the top view below the front view) it is the other way round. A feature narrower than the part in depth sits
where the top or side view draws it, and a 3D view on the drawing shows which face it is flush with: never put it at the front by default.
Say in "assumptions" which side you put it on and why.
Only list a chain when the drawing shows the parts end to end with nothing between them.
When the harness reports a problem, look at the drawing again. Never change a number just to make a check pass: a misread is fixed by reading.
Use one feature per extrusion: a stepped block is one outline in the view where the steps show, not several boxes.
If the part has something none of these operations can make, leave it out, say what it is in "notes" and ask about it in "questions":
the harness then looks for it in the library and tells you what it found."""

EXAMPLE = """Example. A drawing shows an L-bracket: in the front view an L, 50 long, 40 high, 8 thick everywhere; the depth is 30; one 10 mm hole
through the base, 35 from the left end, in the middle of the depth; an R4 fillet in the inside corner. Origin at the bottom-left-front corner.
{"title": "L-bracket", "origin": "bottom-left-front corner", "overall": {"x": 50, "y": 30, "z": 40},
 "views": [{"name": "front", "axes": "XZ", "width": 50, "height": 40}, {"name": "top", "axes": "XY", "width": 50, "height": 30}],
 "features": [
  {"id": "L", "kind": "add", "plane": "XZ", "profile": {"outline": [[0,0],[50,0],[50,8],[8,8],[8,40],[0,40]]}, "depth": [0, 30]},
  {"id": "hole", "kind": "hole", "at": [35, 15, 8], "direction": [0, 0, -1], "diameter": 10, "through": true},
  {"id": "round", "kind": "fillet", "radius": 4, "edges": [[8, 15, 8]]}],
 "dimensions": [{"id": "D1", "name": "length", "value": 50, "view": "front", "confidence": "sure"},
  {"id": "D2", "name": "height", "value": 40, "view": "front", "confidence": "sure"},
  {"id": "D3", "name": "thickness", "value": 8, "view": "front", "confidence": "sure"},
  {"id": "D4", "name": "depth", "value": 30, "view": "side", "confidence": "sure"},
  {"id": "D5", "name": "hole diameter", "value": 10, "view": "top", "confidence": "sure"},
  {"id": "D6", "name": "hole from left", "value": 35, "view": "top", "confidence": "sure"}],
 "chains": [], "notes": [], "assumptions": ["the hole is centred in the depth"], "questions": []}"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _status_path(root, project) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*STATUS_PATH)


def status(root, project) -> dict:
    target = _status_path(root, project)
    return json.loads(target.read_text(encoding='utf-8')) if target.is_file() else {'status': 'none'}


def _set_status(root, project, **fields) -> dict:
    target = _status_path(root, project)
    target.parent.mkdir(parents=True, exist_ok=True)
    state = {**status(root, project), **fields, 'updated': now()}
    target.write_text(json.dumps(state, indent=2), encoding='utf-8')
    return state


def _reason(error: Exception) -> str:
    """What Ollama said, in a line: its JSON error when it sent one ("ollama cloud is disabled", "model not found")."""
    body = ''
    try:
        body = error.read().decode('utf-8', 'replace') if hasattr(error, 'read') else ''
        body = json.loads(body).get('error', body) if body.strip().startswith('{') else body
    except Exception:
        pass
    text = str(body or error).strip() or type(error).__name__
    if 'cloud is disabled' in text:
        text += '. Allow cloud models in the Ollama app on this computer (or unset OLLAMA_NO_CLOUD) and sign in with ollama signin.'
    return text[:300]


# The library's own classes that make or change a solid: what a reader may name in an "op" feature. Read from each class's signature,
# so a class added to the library is offered without editing this file. Assemblies, joints, cables, pipes and weldments are not parts.
CATALOGUE_SKIP = ('Geometry.Joints', 'Geometry.Cables', 'Geometry.Pipes', 'Geometry.Weldments', 'Geometry.Decals', 'Geometry.Assembly')
SPEC_TYPES = ('Length', 'Angle', 'Real', 'Integer', 'Number', 'Boolean', 'String', 'Point', 'Line', 'Plane', 'ClosedProfile', 'Profile', 'Solid', 'Curve')


def _givable(kind: str) -> bool:
    return (kind[5:-1] if kind.startswith('List<') else kind) in SPEC_TYPES


def _card(item, full: bool = False) -> str:
    """One class in a line: name(inputs) and the first sentence of what it does."""
    def port(row):
        text = f'{row["name"]}: {row["type"]}'
        return text + (f' = {row["default"]}' if row['default'] and not row['required'] else '') if full else text + ('' if row['required'] else '?')
    summary = re.split(r'(?<=[.;])\s', (item.summary or '').replace('Native ', ''), maxsplit=1)[0][:160 if not full else 600]
    return f'{item.name}({", ".join(port(row) for row in item.inputs)}): {summary}'


def catalogue(root) -> list:
    """The library classes a spec can name: they make or change a solid, and the spec can give each of their inputs."""
    from mtstudio.harness import mtlib
    rows = []
    for item in mtlib.library(Path(root)).classes():
        if item.scope != 'standard' or not item.qualified_name.startswith('Geometry.') or item.namespace in CATALOGUE_SKIP:
            continue
        if not any(row['type'] == 'Solid' for row in item.outputs):
            continue
        if not all(_givable(row['type']) for row in item.inputs if row['required']):
            continue
        rows.append(item)
    return sorted(rows, key=lambda item: (item.namespace, item.name))


def catalogue_text(root) -> str:
    rows = catalogue(root)
    if not rows:
        return ''
    out, namespace = ['Library operations for "op" features (name(inputs; ? = optional): what it does). Lengths in mm, angles in degrees, '
                      'a Point is [x, y, z], a Plane as above, a ClosedProfile is {"plane": P, "outline": [...]}, a Curve is a list of points, '
                      'a Solid input is the id of an earlier add, cut or op feature; the part itself goes into the first Solid input you leave out:'], ''
    for item in rows:
        if item.namespace != namespace:
            namespace = item.namespace
            out.append(f'[{namespace.split(".")[-1]}]')
        out.append('- ' + _card(item))
    return '\n'.join(out)


def library_hints(root, spec: dict, limit: int = 3) -> str:
    """For what the reader said it could not make (its notes and questions): the closest library classes, in full, with a real use."""
    from mtstudio.harness import mtlib
    asked = [str(text)[:300] for text in [*(spec.get('notes') or []), *(spec.get('questions') or [])] if str(text).strip()][:8]
    if not asked:
        return ''
    library, allowed, found = mtlib.library(Path(root)), {item.qualified_name for item in catalogue(root)}, []
    for text in asked:   # each note on its own: one long query matches nothing well
        for item, _ in library.search(text, limit=6, scope='standard'):
            if item.qualified_name in allowed and item not in found:
                found.append(item)
                break
    found = found[:limit]
    if not found:
        return ''
    lines = ['The library has classes that may make what your notes and questions describe; use one as an "op" feature if it fits:']
    for item in found:
        lines.append('- ' + _card(item, full=True))
        use = library.usages(item.qualified_name, limit=1)
        if use:
            lines.append('  Used like this: ' + use[0]['snippet'].replace('\n', ' ')[:400])
    return '\n'.join(lines)


DESCRIBE = """Before any JSON, read the drawing in words. Answer in this order, briefly, in plain text:
1. Views: each view's name, which axes it shows (front = XZ, top = XY, side = YZ, section, detail), and its outer width and height.
2. Dimensions: every number on the drawing, one a line: its value, the view it is in, and exactly what it runs between (from which edge or
   centre to which). Mark the ones you are not sure of with (?). Say which dimensions are in a row and add up to an overall one.
3. Shape: what the part is, then each feature in building order (base block, step, slope, boss, pocket, hole, fillet ...), saying which
   dimensions fix its size and its position, and which face it sits on.
4. Check: the overall length, width and height from the dimensions, the same seen from every view; if the drawing states a volume, a
   rough estimate from your features.
Do not write the spec yet."""

TILE_FROM = 1400   # px: a page this tall or taller also goes as four overlapping quarters at full size


def with_quarters(images: list[str]) -> tuple[list[str], int]:
    """Each large page, then its four quarters (overlapping a sixth), so small dimension text is read at full size however the model
    scales the whole page. Returns the images and how many quarters were added."""
    import base64
    import io
    from PIL import Image
    out, added = [], 0
    for text in images:
        out.append(text)
        try:
            page = Image.open(io.BytesIO(base64.b64decode(text)))
        except Exception:
            continue
        width, height = page.size
        if height < TILE_FROM and width < TILE_FROM:
            continue
        pad_x, pad_y = width // 6, height // 6
        for top in (0, height // 2 - pad_y):
            for left in (0, width // 2 - pad_x):
                piece = page.crop((left, top, min(width, left + width // 2 + pad_x), min(height, top + height // 2 + pad_y)))
                buffer = io.BytesIO()
                piece.save(buffer, format='PNG', optimize=True)
                out.append(base64.b64encode(buffer.getvalue()).decode())
                added += 1
    return out, added


def _chat(client, messages: list) -> dict:
    """One call with thinking on: reading a drawing is reasoning. A model that cannot think is asked again without it."""
    if getattr(client, 'think', None) is False:
        client.think = 'low'   # some reasoning, not minutes of it: at high, five images and a drawing took kimi past ollama.com's time limit
    try:
        reply = client.chat(messages, [])
        if not (reply.get('content') or '').strip() and getattr(client, 'think', False):
            # qwen3.8 can spend the whole reply thinking and write no text (the Chat run of 2026-12-07: four rounds, all empty).
            # Ask once more without thinking; the thinking it did is not sent back, so the plain answer starts fresh.
            saved, client.think = client.think, False
            try:
                reply = client.chat(messages, [])
            finally:
                client.think = saved
        return reply
    except Exception as error:
        if getattr(client, 'think', False) and 'think' in _reason(error).lower():
            client.think = False
            return client.chat(messages, [])
        raise


def _score(result: dict) -> tuple:
    """How far a checked spec is from right, smaller is better: no solid at all, then the number of issues, then the volume's miss."""
    geometry, stated = result.get('geometry'), ((result.get('spec') or {}).get('stated') or {}).get('volume_mm3')
    miss = abs(geometry['volume_mm3'] - stated) / stated if geometry and stated else 0.0
    return (geometry is None, len(result['issues']), round(miss, 4))


def parse(text: str) -> dict:
    """The JSON object in a model's reply: inside a code fence or not, with // comments dropped."""
    text = re.sub(r'```(?:json)?', '', text or '')
    start, end = text.find('{'), text.rfind('}')
    if start < 0 or end <= start:
        raise ValueError('The reply holds no JSON object.')
    body = re.sub(r'(?m)\s//[^\n"]*$', '', text[start:end + 1])
    try:
        return json.loads(body)
    except json.JSONDecodeError as error:
        raise ValueError(f'The JSON does not parse: {error.msg} at line {error.lineno}.') from None


def messages_for(note: str, names: list[str], images: list[str], root=None) -> list[dict]:
    ask = ('Read the attached ' + ('drawings' if len(names) > 1 else 'drawing') + f' ({", ".join(names)}) and write the part spec. '
           if names else 'Write the part spec for the part described below. ')
    if note:
        ask += 'The person adds: ' + note
    user = {'role': 'user', 'content': ask + '\nAnswer with the JSON only.'}
    if images:
        user['images'] = images
    return [{'role': 'system', 'content': 'You read engineering drawings and hand sketches of single parts and write down exactly what they say, '
             'before anyone models them. Read every number from the drawing; do not invent sizes. Take sizes as millimetres unless the drawing says '
             'inches (then convert). ' + FORMAT + ('\n\n' + catalogue_text(root) if root else '') + '\n\n' + EXAMPLE}, user]


def read(root, project: str, *, attachments: list | None, note: str, client, rounds: int = ROUNDS, job=None, describe: bool = True,
         attempts: int = 1, others: list | None = None, progress=None) -> dict:
    """Ask the model for the spec, check it, send back the issues, up to `rounds` times; keep the best round. With `attempts` above one
    (or `others`, more clients), several readings run at once, each on its own, and the one the check scores best is saved: a model
    reads the same drawing differently from run to run, and the check, not another model, says which reading holds together."""
    import copy
    from concurrent.futures import ThreadPoolExecutor
    folder = briefs.project_folder(Path(root), project)
    shown = runs._attachments(folder, attachments)
    if not shown and not (note or '').strip():
        raise ValueError('Attach a drawing or sketch, or describe the part.')
    images, quarters = with_quarters(runs.attachment_images(root, {'project': project, 'attachments': shown}))
    if quarters:
        note = ((note or '').strip() + ' ' if note else '') + ('Each drawing page comes first whole, then as its four quarters at full size '
                                                               '(top left, top right, bottom left, bottom right): read small numbers in the quarters.')
    opening = messages_for((note or '').strip()[:2000], shown, images, root)
    readers = [client] + [copy.copy(client) for _ in range(max(1, int(attempts)) - 1)] + list(others or [])
    alone = len(readers) == 1

    def say(**fields):   # several readers at once share one status line: only the overall progress is shown
        if alone:
            _set_status(root, project, **fields)
            if progress is not None and fields.get('message'):
                progress(fields['message'])

    def attempt(reader, tag: int) -> dict:
        messages, last, best, history, words = list(opening), None, None, [], ''
        if describe and images:   # read in words first: which dimension measures what, how the views fit; then the numbers into the spec
            say(status='reading', message='Reading the drawing in words')
            started = time.monotonic()
            asked = {**messages[1], 'content': messages[1]['content'].replace('\nAnswer with the JSON only.', '') + '\n\n' + DESCRIBE}
            words = (_chat(reader, [messages[0], asked]).get('content') or '').strip()
            history.append({'round': 0, 'seconds': round(time.monotonic() - started, 1), 'issues': [] if words else ['The reading in words came back empty.'],
                            'described': words[:4000]})
        if describe and images and words:   # an empty reading is not put into the talk: an empty assistant turn made every later reply empty too
            messages = [messages[0], asked, {'role': 'assistant', 'content': words},
                        {'role': 'user', 'content': 'Now write the part spec from your reading above, as JSON only. Where the reading and the drawing disagree, '
                                                    'the drawing wins.'}]
        for number in range(1, rounds + 1):
            if job is not None:
                if job.cancelled:
                    break
                if alone:
                    job.update((number - 1) / rounds, f'Reading the drawing, attempt {number} of {rounds}')
            say(status='reading', message=f'Writing the part spec, attempt {number} of {rounds}')
            started = time.monotonic()
            content = _chat(reader, messages).get('content') or ''
            if content.strip():
                messages.append({'role': 'assistant', 'content': content})
            try:
                spec = parse(content)
            except ValueError as error:
                history.append({'round': number, 'seconds': round(time.monotonic() - started, 1), 'issues': [str(error)]})
                messages.append({'role': 'user', 'content': f'{error} Send the whole spec again as one JSON object.'})
                continue
            spec['sources'] = shown
            result = part_spec.check(spec, root)
            history.append({'round': number, 'seconds': round(time.monotonic() - started, 1), 'issues': result['issues']})
            say(status='reading', message=f'Attempt {number} of {rounds}: ' + ('the spec checks out' if result['ok'] else
                f"{len(result['issues'])} issue(s), fixing" if number < rounds else f"{len(result['issues'])} issue(s) left"))
            if result.get('spec') is not None and (last is None or _score(result) <= best):   # keep the best round, not the last: a later round can be worse
                last, best = spec, _score(result)
            if result['ok']:
                break
            hints = library_hints(root, spec) if result.get('spec') is not None else ''
            messages.append({'role': 'user', 'content': 'The harness checked the spec and found:\n- ' + '\n- '.join(result['issues']) +
                             ('\n\n' + hints if hints else '') + '\nLook at the drawing again for these, fix them and send the whole corrected spec as JSON.'})
        return {'spec': last, 'score': best, 'history': history, 'model': getattr(reader, 'model', ''), 'attempt': tag}

    if not alone:
        if job is not None:
            job.update(0.0, f'{len(readers)} readings of the drawing at once')
        _set_status(root, project, status='reading', message=f'{len(readers)} readings of the drawing at once')
    outcomes, failures = [], []
    with ThreadPoolExecutor(max_workers=len(readers)) as pool:
        for future in [pool.submit(attempt, reader, tag) for tag, reader in enumerate(readers, 1)]:
            try:
                outcomes.append(future.result())
            except Exception as error:   # the model is not there, cloud models are switched off, a limit was reached
                failures.append(_reason(error))
    kept = [row for row in outcomes if row['spec'] is not None]
    history = [{**step, 'attempt': row['attempt'], 'model': row['model']} for row in outcomes for step in row['history']] if not alone else (outcomes[0]['history'] if outcomes else [])
    if not kept:
        if failures and not outcomes:
            _set_status(root, project, status='failed', message=f'{getattr(client, "model", "The model")} could not be reached: {failures[0]}', history=history)
            raise ValueError(f'The drawing reader could not be reached: {failures[0]}')
        _set_status(root, project, status='failed', message='The model gave no spec that could be read.', history=history)
        raise ValueError('The model gave no spec that could be read: ' + ('; '.join(history[-1]['issues']) if history else 'no reply.'))
    chosen = min(kept, key=lambda row: row['score'])
    try:
        stored = part_spec.write(root, project, chosen['spec'])
    except part_spec.SpecError as error:
        _set_status(root, project, status='failed', message=str(error), history=history)
        raise
    attempts_seen = [{'attempt': row['attempt'], 'model': row['model'], 'score': list(row['score']) if row['score'] else None} for row in outcomes]
    message = 'Ready to check' if stored['check']['ok'] else f'{len(stored["check"]["issues"])} issue(s) to fix'
    if not alone:
        message += f' (best of {len(outcomes)} readings: number {chosen["attempt"]}' + (f', {chosen["model"]}' if chosen['model'] else '') + ')'
    _set_status(root, project, status='done', message=message, history=history, model=chosen['model'] or getattr(client, 'model', ''), attempts=attempts_seen)
    return {**stored, 'history': history, 'attempts': attempts_seen, 'chosen': chosen['attempt']}


def start(root, project: str, *, attachments: list | None, note: str, client, manager=None, attempts: int = 1) -> dict:
    """Read the drawing in the background; poll `status` and `part_spec.read`."""
    from mtstudio.harness.jobs import MANAGER
    briefs.project_folder(Path(root), project)
    runs._attachments(briefs.project_folder(Path(root), project), attachments)   # refused now, not in the background
    job = (manager or MANAGER).submit('spec-read', f'Read the drawing for {project}', lambda job: read(root, project, attachments=attachments, note=note, client=client, job=job, attempts=attempts),
                                      exclusive_key=f'spec:{project}'.lower())
    return _set_status(root, project, status='reading', message='Waiting to start', job=job.id, attachments=list(attachments or []), history=[])
