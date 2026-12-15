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
QUICK_SECONDS = 120   # a hosted reader's call is not waited for longer (27 readings, 2026-12-12: no call over two minutes ever gave a right part)
STATUS_PATH = ('harness', 'spec_status.json')

FORMAT = """Write the part as JSON, millimetres and degrees, in this shape:
{
  "title": "short name",
  "origin": "where x, y, z = 0 is on the part, in words",
  "overall": {"x": length, "y": width, "z": height},          // the finished part's size along each axis
  "views": [{"name": "front", "axes": "XZ", "width": w, "height": h}],   // each view's outer size, as that view's own dimensions show it
  "stated": {"volume_mm3": v},                               // only if the drawing itself states a volume (or leave it out)
  "not_to_scale": "NTS",                                     // only if the sheet prints that it is not to scale: its words, as printed (or leave it out)
  "features": [ ... ],                                       // in building order; the first one adds material
  "dimensions": [{"id": "D1", "name": "base length", "value": 80, "view": "top", "along": "x", "confidence": "sure"}],   // "along": the axis it measures along (leave out for a diameter or radius); every one is checked against the part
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
A picture can show several parts that belong together (a jar with its stopper, a lamp on its foot), and the person can ask for all of them. Then the spec is the
whole: "overall" spans everything asked for, and each part has its features in its place. Never write one part and call the rest context.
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


REPLY_KEPT = 8000   # characters of a failed round's reply kept in spec_status.json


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
   dimensions fix its size and its position, and which face it sits on. For every slot, notch, pocket and cut say which faces it opens
   through (through from front to back, open at the top, on the left side only ...) and how you know: a cut shown as a gap in a view's
   outline runs through in that view's depth; one shown only by hidden lines, or a closed outline inside the view, is blind; a notch that
   shows in one side view only is on that side only. Say whether the part is turned (round in the top view) or prismatic, and do not
   add curves, waists or tapers the views do not draw.
4. Check: the overall length, width and height from the dimensions, the same seen from every view; if the drawing states a volume, a
   rough estimate from your features. Never work a size out from that volume, and never change a size to meet it: an estimate that
   misses it means a dimension was read wrong, so read the dimensions again. A size the drawing does not give is a question.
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


def quick_for(client) -> bool:
    """Whether this reader stops as soon as its part fits the drawing, and the person is asked when it does not, instead of looking again
    and again: a hosted model. (Without the reading in words first, kimi-k3 got 3 of 12 sheets right and not 6, so that step stays.)"""
    name = str(getattr(client, 'model', '') or '').lower()
    return name.endswith(('cloud', ':cloud')) or name.split('/')[-1].startswith(('claude', 'gpt-', 'gemini'))


def _stalled(error: Exception) -> bool:
    return isinstance(error, TimeoutError) or 'timed out' in str(error).lower()


def settled(result: dict) -> bool:
    """Whether another reading could only do harm: no issue at all, or a part that lies on the drawing's lines and has the volume the sheet
    states. What is left is then the reader's own list of dimensions, not the part."""
    return result['ok'] or proved(result)


def proved(result: dict) -> bool:
    """Whether the sheet itself says the part is right: it lies on the drawing's lines and has the volume the sheet states."""
    fit, geometry = result.get('fit'), result.get('geometry')
    stated = ((result.get('spec') or {}).get('stated') or {}).get('volume_mm3')
    return bool(fit and fit['fits'] and geometry and stated and abs(geometry['volume_mm3'] - stated) <= part_spec.VOLUME_TOLERANCE * stated)


def closer(now: dict, was: dict) -> bool:
    """Whether the part lies nearer the drawing than it did (its overlay score, or its volume when the sheet gives one)."""
    def off(result):
        stated, geometry = ((result.get('spec') or {}).get('stated') or {}).get('volume_mm3'), result.get('geometry')
        return abs(geometry['volume_mm3'] - stated) if stated and geometry else 0.0
    if was.get('fit') and not now.get('fit'):   # no longer judged by its lines: what is left is in the numbers, and not asked about yet
        return True
    return ((now.get('fit') or {}).get('score') or 0) > ((was.get('fit') or {}).get('score') or 0) or off(now) < off(was)


def stored_result(stored: dict) -> dict:
    """A saved spec's check in the form `settled` takes."""
    found = stored.get('check') or {}
    return {'ok': bool(found.get('ok')), 'issues': list(found.get('issues') or []), 'fit': found.get('drawing_fit'), 'geometry': found.get('geometry'), 'spec': stored}


TOLD = """You wrote this part spec from the drawing:
{spec}

The harness checked it and found:
{issues}

The person who has the drawing says:
{said}

Their words win over your reading. Correct what they say is wrong, and whatever follows from it, and leave the rest as it is. Answer with
the whole corrected spec as JSON only."""


def _keep_from_the_sheet(stored: dict, corrected: dict) -> None:
    """What the sheet states (its volume, that it is not to scale) is not a correction's to change: it only marks the finished part."""
    for key in ('stated', 'not_to_scale'):
        if stored.get(key) is not None:
            corrected[key] = stored[key]


def by_its_dimensions(root, project: str, *, by: str = 'the person') -> dict:
    """The person says the drawing is not to scale: from here only its written dimensions count, and nothing is laid over its lines."""
    stored = part_spec.read(root, project)
    spec = {**{key: value for key, value in stored.items() if key != 'check'}, 'not_to_scale': 'Not to scale, the person says'}
    return part_spec.save_version(root, project, spec, note='The drawing is not to scale: its dimensions count, not its lines', by=by)['stored']


def told(root, project: str, said: str, *, client, by: str = 'the person') -> dict:
    """One call: the person's answer about a part that does not fit the drawing, put into the spec. -> the spec as it now stands (as it was
    when the answer could not be used)."""
    import copy
    stored = part_spec.read(root, project)
    pages = part_spec.source_pages(root, project, stored)
    reader = copy.copy(client)
    if getattr(reader, 'timeout', None):
        reader.timeout = min(reader.timeout, QUICK_SECONDS)
    system, _ = messages_for('', list(stored.get('sources') or []), [], root, project)
    ask = {'role': 'user', 'content': TOLD.format(spec=_spec_for_prompt(stored), issues='\n'.join('- ' + row for row in stored_result(stored)['issues'][:8]) or '- nothing',
                                                  said=str(said)[:1500])}   # no picture: 13-49 s and exactly what was said; with it 40 to over 120 s, and no better
    corrected = parse(_chat(reader, [system, ask]).get('content') or '')
    corrected['sources'] = list(stored.get('sources') or [])
    _keep_from_the_sheet(stored, corrected)
    if not part_spec.check(corrected, root, pages).get('geometry'):
        return stored
    return part_spec.save_version(root, project, corrected, note=f'Told by the person: {str(said)[:300]}', by=by)['stored']


LOOK_CLOSER = """Some sizes are still in doubt, and some things were assumed rather than read:
{doubts}
For each assumption, the drawing may show the answer: where a dimension's extension lines start (from an edge, or from the centre),
which view shows the feature's full extent, hidden lines. Name the parts of the drawing you want to see closer to settle them: at most three boxes, each round one view or one group of
dimensions. Give each box as fractions of the whole page, left, top, right, bottom, from 0 to 1 (the page's top left is 0, 0).
Answer with JSON only: {{"looks": [{{"page": 1, "box": [0.1, 0.5, 0.5, 0.9], "why": "the front view's step heights"}}]}}"""

CLOSER = """Here are the close-ups you asked for, enlarged ({names}). Read the dimensions in them again: which two edges does each one
measure between, and do the sizes beside each other add up to the overall ones? Check each assumption against them too. Then send the
whole corrected spec as JSON. Drop a question from "questions", or an assumption from "assumptions", once a close-up settles it (and
change the features if it settles it differently); keep the ones it does not."""
MAX_LOOKS = 3


def doubts_of(result: dict | None, spec: dict | None) -> list[str]:
    """What is still uncertain after the reader's rounds: the check's issues, the reader's own questions and its unsure sizes."""
    rows = list((result or {}).get('issues') or [])
    rows += [str(text) for text in ((result or {}).get('questions') or (spec or {}).get('questions') or [])]
    # an assumption is a guess the drawing may answer: the retest of 2026-12-11 built 1.1's steps "centred in the depth, per the symmetry"
    # while the top view measures them from the back edge, and only its question about the hole was looked at
    rows += [f'You assumed: {text}' for text in (spec or {}).get('assumptions') or [] if str(text).strip()]
    return [row[:300] for row in rows if str(row).strip()][:8]


def close_ups(pages: list[str], looks: list) -> tuple[list[str], list[str]]:
    """The boxes the reader named, cut from the whole pages and enlarged (up to 2.5 times, at most 1600 px a side): (images, names)."""
    import base64
    import io
    from PIL import Image
    images, names = [], []
    for look in (looks or [])[:MAX_LOOKS]:
        try:
            page = Image.open(io.BytesIO(base64.b64decode(pages[max(1, int(look.get('page') or 1)) - 1])))
            left, top, right, bottom = (min(1.0, max(0.0, float(value))) for value in look['box'])
        except Exception:   # a box the reader gave wrongly is skipped, not guessed
            continue
        if right - left < 0.02 or bottom - top < 0.02:
            continue
        width, height = page.size
        pad_x, pad_y = 0.04 * width, 0.04 * height
        piece = page.crop((max(0, int(left * width - pad_x)), max(0, int(top * height - pad_y)),
                           min(width, int(right * width + pad_x)), min(height, int(bottom * height + pad_y))))
        scale = min(2.5, 1600 / max(piece.size))
        if scale > 1:
            piece = piece.resize((int(piece.width * scale), int(piece.height * scale)), Image.LANCZOS)
        buffer = io.BytesIO()
        piece.convert('RGB').save(buffer, format='PNG', optimize=True)
        images.append(base64.b64encode(buffer.getvalue()).decode())
        names.append(str(look.get('why') or f'box {len(names) + 1}')[:80])
    return images, names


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
    """How far a checked spec is from right, smaller is better: no solid at all, then off the drawing's lines, then the number of issues,
    then how far off them, then the volume's miss. The drawing's lines come first: a wrong part can pass every other check."""
    geometry, stated = result.get('geometry'), ((result.get('spec') or {}).get('stated') or {}).get('volume_mm3')
    miss = abs(geometry['volume_mm3'] - stated) / stated if geometry and stated else 0.0
    fit = result.get('fit')
    return (geometry is None, bool(fit and not fit['fits']), len(result['issues']), round(1 - fit['score'], 2) if fit else 0.0, round(miss, 4))


def worse(now: dict, was: dict) -> bool:
    """Whether a corrected reading is further from right than the one it would replace (_score). When only one of them could be laid over
    the drawing, the lines cannot rank them, so they are ranked by their other issues."""
    if bool(now.get('fit')) != bool(was.get('fit')):
        def bare(result):
            on_lines = (result.get('fit') or {}).get('issue')
            return {**result, 'fit': None, 'issues': [row for row in result['issues'] if row != on_lines]}
        now, was = bare(now), bare(was)
    return _score(now) > _score(was)


OVERLAID = """

The picture is the drawing with the part from your spec laid over it: green where an edge lies on a line of the drawing, red where there is
no line under it. Compare the red edges with the drawn ones beside them: which dimension puts them there, and which two edges or centres
does it really run between? Every size comes from a written dimension, never from measuring the lines."""


def _with_overlay(text: str, result: dict | None, pages: list, images: list | None = None) -> dict:
    """A user message; for a part that does not fit the drawing's lines, with the drawing and the part laid over it, so the misread
    place is seen."""
    shown = _overlay(result or {}, pages)
    images = [*(images or []), *shown]
    return {'role': 'user', 'content': text + (OVERLAID if shown else ''), **({'images': images} if images else {})}


def _overlay(result: dict, pages: list) -> list:
    from mtstudio.harness import drawing_overlay
    fit = result.get('fit')
    shown = drawing_overlay.picture(fit, pages) if fit and not fit['fits'] else None
    return [shown] if shown else []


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


def messages_for(note: str, names: list[str], images: list[str], root=None, project: str = '') -> list[dict]:
    ask = ('Read the attached ' + ('drawings' if len(names) > 1 else 'drawing') + f' ({", ".join(names)}) and write the part spec. '
           if names else 'Write the part spec for the part described below. ')
    if note:
        ask += 'The person adds: ' + note
    user = {'role': 'user', 'content': ask + '\nAnswer with the JSON only.'}
    if images:
        user['images'] = images
    return [{'role': 'system', 'content': 'You read engineering drawings and hand sketches of single parts and write down exactly what they say, '
             'before anyone models them. Read every number from the drawing; do not invent sizes. Take sizes as millimetres unless the drawing says '
             'inches (then convert). ' + FORMAT + ('\n\n' + catalogue_text(root) if root else '') + '\n\n' + EXAMPLE
             + (__import__('mtstudio.harness.project_file', fromlist=['prompt']).prompt(root, project) if root else '')}, user]   # the person's PROJECT.md


def read(root, project: str, *, attachments: list | None, note: str, client, rounds: int = ROUNDS, job=None, describe: bool = True,
         attempts: int = 1, others: list | None = None, progress=None, quick: bool | None = None) -> dict:
    """Ask the model for the spec, check it, send back the issues, up to `rounds` times; keep the best round. With `attempts` above one
    (or `others`, more clients), several readings run at once, each on its own, and the one the check scores best is saved: a model
    reads the same drawing differently from run to run, and the check, not another model, says which reading holds together.

    `quick` (as quick_for says when not given): stop as soon as the part fits the drawing (`settled`), no closer look after the rounds, and
    no call waited for longer than QUICK_SECONDS: 2 calls for a sheet read right, 4 at most. The person's ask of 2026-12-12: the calls
    take too long, and more looks at the same drawing did not turn a wrong reading right."""
    import copy
    from concurrent.futures import ThreadPoolExecutor
    folder = briefs.project_folder(Path(root), project)
    shown = runs._attachments(folder, attachments)
    if not shown and not (note or '').strip():
        raise ValueError('Attach a drawing or sketch, or describe the part.')
    said = str(note or '')
    pages = runs.attachment_images(root, {'project': project, 'attachments': shown})   # the whole pages: close-ups are cut from these
    images, quarters = with_quarters(pages)
    if quarters:
        note = ((note or '').strip() + ' ' if note else '') + ('Each drawing page comes first whole, then as its four quarters at full size '
                                                               '(top left, top right, bottom left, bottom right): read small numbers in the quarters.')
    opening = messages_for((note or '').strip()[:2000], shown, images, root, project)
    quick = bool(pages) and describe and (quick_for(client) if quick is None else quick)
    if quick:
        client = copy.copy(client)
        if getattr(client, 'timeout', None):
            client.timeout = min(client.timeout, QUICK_SECONDS)
    readers = [client] + [copy.copy(client) for _ in range(max(1, int(attempts)) - 1)] + list(others or [])
    alone = len(readers) == 1

    def say(**fields):   # several readers at once share one status line: only the overall progress is shown
        if alone:
            _set_status(root, project, **fields)
            if progress is not None and fields.get('message'):
                progress(fields['message'])

    def attempt(reader, tag: int) -> dict:
        messages, last, best, history, words, checked, gone = list(opening), None, None, [], '', None, False
        if describe and images:   # read in words first: which dimension measures what, how the views fit; then the numbers into the spec
            say(status='reading', message='Reading the drawing in words')
            started = time.monotonic()
            asked = {**messages[1], 'content': messages[1]['content'].replace('\nAnswer with the JSON only.', '') + '\n\n' + DESCRIBE}
            try:
                words = (_chat(reader, [messages[0], asked]).get('content') or '').strip()
            except Exception as error:
                if not quick or not _stalled(error):
                    raise   # it stalled: the spec is asked for without the words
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
            try:
                content = _chat(reader, messages).get('content') or ''
            except Exception as error:
                if last is None:
                    if quick and number < rounds and _stalled(error):
                        history.append({'round': number, 'seconds': round(time.monotonic() - started, 1), 'issues': ['The model did not answer in time.']})
                        continue
                    raise
                gone = True   # a later round stalled: the reading it already gave is kept (three of 12 sheets were lost here, 2026-12-12)
                history.append({'round': number, 'seconds': round(time.monotonic() - started, 1), 'issues': [f'The model did not answer: {_reason(error)[:200]}']})
                say(status='reading', message=f'Attempt {number} of {rounds}: no answer; the best reading so far is kept')
                break
            if content.strip():
                messages.append({'role': 'assistant', 'content': content})
            try:
                spec = parse(content)
            except ValueError as error:
                history.append({'round': number, 'seconds': round(time.monotonic() - started, 1), 'issues': [str(error)], 'reply': content[:REPLY_KEPT]})
                say(status='reading', message=f'Attempt {number} of {rounds}: the reply was not a spec ({str(error)[:120]})')
                messages.append({'role': 'user', 'content': f'{error} Send the whole spec again as one JSON object.'})
                continue
            spec['sources'] = shown
            if part_spec.NOT_TO_SCALE.search(said):
                spec['not_to_scale'] = 'Not to scale, the person says'
            result = part_spec.check(spec, root, pages)
            history.append({'round': number, 'seconds': round(time.monotonic() - started, 1), 'issues': result['issues'],
                            **({} if result['ok'] else {'reply': content[:REPLY_KEPT]})})   # what the model wrote, to see why a round failed
            if result.get('spec') is not None and (last is None or _score(result) <= best):
                checked = result   # the kept round's check: what is still in doubt after the rounds
            first = f": {str(result['issues'][0])[:140]}" if result['issues'] else ''   # which issue, so the person sees what the reader is fixing
            say(status='reading', message=f'Attempt {number} of {rounds}: ' + ('the spec checks out' if result['ok'] else
                f"{len(result['issues'])} issue(s), fixing{first}" if number < rounds else f"{len(result['issues'])} issue(s) left{first}"))
            if result.get('spec') is not None and (last is None or _score(result) <= best):   # keep the best round, not the last: a later round can be worse
                last, best = spec, _score(result)
            if result['ok'] or (quick and settled(result)):
                break
            if quick and number == rounds:
                break
            hints = library_hints(root, spec) if result.get('spec') is not None else ''
            messages.append(_with_overlay('The harness checked the spec and found:\n- ' + '\n- '.join(result['issues']) +
                             ('\n\n' + hints if hints else '') + '\nLook at the drawing again for these, fix them and send the whole corrected spec as JSON.', result, pages))
        doubts = doubts_of(checked, last)
        if pages and doubts and last is not None and not gone and not quick and not (job is not None and job.cancelled):
            # a closer look, as a person would take one: the reader names the views it is unsure of, they are cut out and enlarged, and it
            # reads them again (the human test of 2026-12-11: sizes it asked about were built on a guess, and nobody saw the questions)
            say(status='reading', message=f'Taking a closer look: {len(doubts)} size(s) or question(s) in doubt')
            started = time.monotonic()
            try:
                if messages[-1]['role'] == 'user':   # the last round's issues were not answered: the doubts below say them again
                    messages = messages[:-1]
                messages.append(_with_overlay(LOOK_CLOSER.format(doubts='\n'.join('- ' + row for row in doubts)), checked, pages))
                asked_for = _chat(reader, messages).get('content') or ''
                looks = (parse(asked_for).get('looks') or []) if asked_for.strip() else []
                crops, names = close_ups(pages, looks)
            except Exception:   # noqa: BLE001  (no reply, a limit, an unreadable box: the spec already read is kept)
                crops, names = [], []
            if crops:
                messages += [{'role': 'assistant', 'content': asked_for},
                             {'role': 'user', 'content': CLOSER.format(names='; '.join(names)) + '\nAnswer with the JSON only.', 'images': crops}]
                say(status='reading', message='Reading the close-ups: ' + '; '.join(names))
                try:
                    content = _chat(reader, messages).get('content') or ''
                    spec = parse(content)
                    spec['sources'] = shown
                    if last.get('not_to_scale'):
                        spec['not_to_scale'] = last['not_to_scale']
                    result = part_spec.check(spec, root, pages)
                    if result.get('spec') is not None and _score(result) <= best:
                        last, best, checked = spec, _score(result), result
                    outcome = 'the spec checks out' if result['ok'] else f"{len(result['issues'])} issue(s) left"
                    history.append({'round': len(history), 'seconds': round(time.monotonic() - started, 1), 'issues': result['issues'],
                                    'closer_look': names})
                except Exception as error:   # noqa: BLE001  (a reply that is not a spec, or none: the spec already read is kept)
                    outcome = f'the reply was not a spec ({str(error)[:100]})'
                    history.append({'round': len(history), 'seconds': round(time.monotonic() - started, 1), 'issues': [str(error)], 'closer_look': names})
                say(status='reading', message='After the closer look: ' + outcome)
            else:
                say(status='reading', message='No close-up could be cut from the reply; the spec stays as it was')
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


# ---- a re-read while the part is built ----------------------------------------------------------------------------------------------
# The spec is a reading, not ground truth (the user, 2026-12-11). When the part and the spec disagree, or a size will not fit while
# sketching, the builder asks the reader to look at that place on the drawing again: it names the boxes to see closer (as in the closer
# look above), reads them, and says whether the spec was misread (a corrected spec, saved as a new version), the spec stands (the part is
# wrong), or the drawing does not settle it (a question for the person). Each run may do this a few times, not in a loop.

MAX_REREADS = 3   # per design-agent run: after that an open question is the person's

REREAD_ASK = """You wrote this part spec from the drawing earlier:
{spec}

While the part was being built, this came up about {about}:
{question}

The spec may have been misread, or it may be right and the part wrong. Look at the drawing again for this only. Name the parts of the
drawing you want to see closer to settle it: at most three boxes, each round one view or one group of dimensions, as fractions of the
whole page, left, top, right, bottom, from 0 to 1 (the page's top left is 0, 0).
Answer with JSON only: {{"looks": [{{"page": 1, "box": [0.1, 0.5, 0.5, 0.9], "why": "the top view's step depth"}}]}}"""

REREAD_ANSWER = """Here {shown}. Read the dimensions about {about} again: which two edges or centres does each one measure between, which view
shows the feature's full extent, and do the sizes beside each other add up to the overall ones? Never choose a size so that a volume or a
mass on the sheet comes out right: that only checks the finished part.
Then answer with JSON only, one of:
{{"verdict": "spec_wrong", "why": "what was misread and what the drawing shows", "spec": {{ the whole corrected spec, in the same shape }}}}
{{"verdict": "spec_right", "why": "what in the drawing confirms the spec"}}
{{"verdict": "ambiguous", "why": "what the drawing does not settle", "question": {{"text": "a short question for the person", "options": ["answer 1", "answer 2"]}}}}"""

VERDICTS = {'spec_wrong': 'changed', 'spec_right': 'stands', 'ambiguous': 'ambiguous'}


def _spec_for_prompt(stored: dict) -> str:
    """The spec as the reader wrote it, without the check's results and the bookkeeping."""
    kept = {key: value for key, value in stored.items() if key not in ('check', 'sources', 'accepted')}
    return json.dumps(kept, indent=1)[:12000]


def reread(root, project: str, *, about: str, question: str, client, pages: list[str] | None = None, by: str = '', progress=None) -> dict:
    """Look at one place of the drawing again and settle whether the spec was misread there.
    -> {verdict: changed | stands | ambiguous | unread, about, why, changes, version, question, looks, spec_text, issues}.
    `changed` saves the corrected spec as a new version (part_spec.save_version); `ambiguous` adds the question to the spec's questions,
    where the Spec panel shows it to the person; `unread` keeps the spec as it is (no reply, no JSON, a correction that does not build)."""
    import copy
    say = progress or (lambda text: None)
    stored = part_spec.read(root, project)
    if not stored:
        raise ValueError('This project has no part spec to read again.')
    sources = list(stored.get('sources') or [])
    if pages is None:
        pages = runs.attachment_images(root, {'project': project, 'attachments': sources}) if sources else []
    if not pages:
        raise ValueError('The spec names no drawing to look at again (it was written by hand, or its pictures are gone).')
    about, question = ' '.join(str(about or 'the part').split())[:200], ' '.join(str(question or '').split())[:800]
    reader = copy.copy(client)   # _chat may switch its thinking: the builder's own client keeps its settings
    images, quarters = with_quarters(pages)
    note = ('Each drawing page comes first whole, then as its four quarters at full size (top left, top right, bottom left, bottom right).'
            if quarters else '')
    system, _ = messages_for(note, sources, [], root, project)
    laid = part_spec.check({key: value for key, value in stored.items() if key != 'check'}, None, pages)
    asked = _with_overlay(REREAD_ASK.format(spec=_spec_for_prompt(stored), about=about, question=question or '(no detail given)'), laid, pages, images)
    say(f'Looking at the drawing again: {about}')
    out = {'about': about, 'verdict': 'unread', 'why': '', 'changes': [], 'version': None, 'question': None, 'looks': [], 'issues': []}
    wanted, looks = '', []
    try:
        wanted = _chat(reader, [system, asked]).get('content') or ''
        looks = (parse(wanted).get('looks') or []) if wanted.strip() else []
    except Exception:   # noqa: BLE001  (no boxes: the answer is read from the whole page)
        looks = []
    crops, names = close_ups(pages, looks)
    out['looks'] = names
    shown = (f'are the close-ups you asked for, enlarged ({"; ".join(names)})' if crops else
             'is the whole drawing again (no close-up could be cut from your boxes)')
    messages = [system, asked, {'role': 'assistant', 'content': wanted or '{"looks": []}'},
                {'role': 'user', 'content': REREAD_ANSWER.format(shown=shown, about=about), **({'images': crops} if crops else {})}]
    try:
        answer = parse(_chat(reader, messages).get('content') or '')
    except Exception as error:   # noqa: BLE001
        out['why'] = f'The reader gave no answer that could be read ({str(error)[:160]}); the spec stays as it is.'
        return out
    verdict = VERDICTS.get(str(answer.get('verdict') or '').strip().lower(), 'unread')
    out['why'] = ' '.join(str(answer.get('why') or '').split())[:600]
    if verdict == 'changed':
        corrected = answer.get('spec')
        if not isinstance(corrected, dict) or not corrected.get('features'):
            out.update(verdict='unread', why=(out['why'] + ' ' if out['why'] else '') + '(The reader said the spec was wrong but sent no whole spec; it stays as it is.)')
            return out
        corrected['sources'] = sources
        _keep_from_the_sheet(stored, corrected)
        checked = part_spec.check(corrected, root, pages)
        if checked.get('spec') is None or not checked.get('geometry'):
            out.update(verdict='unread', issues=list(checked.get('issues') or [])[:6],
                       why=(out['why'] + ' ' if out['why'] else '') + '(The corrected reading does not build, so the spec stays as it is.)')
            return out
        found = part_spec.changes(stored, corrected)
        if not found:
            out['verdict'] = 'stands'
        elif worse(part_spec.check(corrected, None, pages), laid):   # it builds, but agrees less with itself or the sheet: one dropped the hole it had dimensions for (Problem 1.1, 2026-12-13)
            out.update(verdict='unread', issues=list(checked.get('issues') or [])[:6],
                       why=(out['why'] + ' ' if out['why'] else '') + '(The corrected reading fits the drawing and its own dimensions less well, so the spec stays as it is.)')
            return out
        else:
            saved = part_spec.save_version(root, project, corrected, note=f'Re-read {about}: {out["why"] or question}', by=by or getattr(client, 'model', '') or 'the reader')
            out.update(verdict='changed', changes=saved['changes'], version=saved['version'], issues=list((saved['stored'].get('check') or {}).get('issues') or [])[:6])
            stored = saved['stored']
    elif verdict == 'ambiguous':
        asked_row = answer.get('question') if isinstance(answer.get('question'), dict) else {'text': str(answer.get('question') or out['why'] or question)}
        text = ' '.join(str(asked_row.get('text') or '').split())[:300] or f'What does the drawing mean for {about}?'
        options = [' '.join(str(row).split())[:60] for row in (asked_row.get('options') or []) if str(row).strip()][:4]
        out.update(verdict='ambiguous', question={'text': text, 'options': options, 'about': about})
        if text not in [str(row) for row in stored.get('questions') or []]:   # the Spec panel lists the spec's questions for the person
            spec = {key: value for key, value in stored.items() if key != 'check'}
            spec['questions'] = [*(stored.get('questions') or []), text + (f' ({" / ".join(options)})' if options else '')]
            saved = part_spec.save_version(root, project, spec, note=f'Question for the person about {about}: {out["why"] or text}', by=by or 'the reader')
            out['version'] = saved['version']
            stored = saved['stored']
    else:
        out['verdict'] = verdict
    found = stored.get('check') or {}
    out['spec_text'] = part_spec.as_text(stored, found.get('geometry'))[:6000]
    say({'changed': f'The spec was misread at {about}: corrected (version {out["version"]})', 'stands': f'The drawing confirms the spec at {about}',
         'ambiguous': f'The drawing does not settle {about}: a question for the person'}.get(out['verdict'], 'The re-read settled nothing'))
    return out


def start(root, project: str, *, attachments: list | None, note: str, client, manager=None, attempts: int = 1) -> dict:
    """Read the drawing in the background; poll `status` and `part_spec.read`."""
    from mtstudio.harness.jobs import MANAGER
    briefs.project_folder(Path(root), project)
    runs._attachments(briefs.project_folder(Path(root), project), attachments)   # refused now, not in the background
    job = (manager or MANAGER).submit('spec-read', f'Read the drawing for {project}', lambda job: read(root, project, attachments=attachments, note=note, client=client, job=job, attempts=attempts),
                                      exclusive_key=f'spec:{project}'.lower())
    return _set_status(root, project, status='reading', message='Waiting to start', job=job.id, attachments=list(attachments or []), history=[])
