"""The validator: a second agent that checks a built part against the task, in a fresh context.

The builder checks its own part (design_agent's VALIDATE turn), but a model checking its own work tends to agree with itself: it probes
the points it meant to build, not the ones the task states. The validator sees only the task (its text, or the drawing) and never how the
part was built. It has two halves:

1. One model call reads the task and writes the checks, as JSON held to a schema (Ollama's structured output): for each feature a point
   that must be solid and one next to it that must be empty, every round hole (diameter, axis, a point on its axis line), and the overall
   box, all in the task's own frame.
2. The harness runs them on the built part: each point is probed in the kernel (part_tools.probe_points), each hole is matched to the
   part's holes (part_grade.match_holes). When the builder chose the frame (a loose description, a drawing), the checks are turned and moved
   onto the part the 24 ways part_grade.aligned_misfit tries, and the way where the most of them hold is kept.

The verdict and the problems come from the kernel's answers, not from the model, and are written in the task's words (the feature names
the model gave). Nothing here changes the model.

Why not a tool loop: the first version let the model call part_probe and write its own verdict. qwen3.8:27b spent its whole reply budget
reasoning about what to check (empty replies after 160-300 s, 2026-12-07, on parts 1.1 and 1.4) and never gave a verdict; the one
structured call takes about 45 s and 400 tokens.

3. With a drawing, it looks (`look`): the drawing and the built part's front, top, right and 3D views go to the model in one structured
   call, which says per view whether the part matches and what differs, and may ask for up to MAX_EXTRA more views (any angle, or a
   section through a point) to settle what the four do not; those come back in one more call. This catches what no probe asks about,
   because the checks are written from the same reading: a feature on the wrong side front to back has the same box, volume and holes
   (the `test` part, 2026-12-07). Bounded calls, not a tool loop, for the reason below.

The create bench (`--validator`) sends the problems back to the builder for a fix round, then grades the part from the kernel as always.
The validator's verdict is never the grade: it is what the builder is told.

4. Against a part spec (`against_spec`, request 47): no model at all. When the drawing has already been read into a spec (the Chat's
   build_from_drawing, a guided plan with stated dimensions, a design-agent run with a spec), the spec's own solid says what every size
   should measure, and the built part is measured along the same lines: "N of M dimensions match", each mismatch with both values, and
   what could not be checked. The Chat's drawing card and reply (studio/chat/check.py, agent.py), the guided steps card (chat/guided.py)
   and the design agent's draft.validate tool (draft_tools.py) all use it.
"""
from __future__ import annotations

import json
import math
import re
import time
from pathlib import Path

from mtstudio.harness import part_grade, part_tools

SYSTEM = ('You turn a part description into checks for a part someone else built. You do not see the part. For each feature the description states '
          '(each block, wall, step, slot, rib, gusset, lug, boss, socket, fin, floor), give one point a few mm inside the feature that must be material '
          'and one point a few mm outside it, next to it, that must be empty (the open side of an L, the gap between fins, just past the end of a wall). '
          'Never put a point on a face. For each round hole give its diameter, its axis and one point on its axis line as [x, y, z]. The axis is the '
          'direction the hole is drilled, the way its centre line runs (a hole down through a plate runs along z), not the line it sits on: '
          '"two holes on the x axis" through a flat flange still run along z. '
          'Give the overall box [xmin, ymin, zmin, xmax, ymax, zmax], and for each feature its own box, named as in its checks, and whether it adds '
          'material (a block, wall, boss, rib, fin) or cuts it away (a hole, socket, slot, pocket, bore). All in millimetres, in the description\'s own axes and origin '
          '(for a drawing: the views and the origin it shows). JSON only.')
POINT = {'type': 'array', 'items': {'type': 'number'}, 'minItems': 3, 'maxItems': 3}
SCHEMA = {'type': 'object', 'required': ['claims', 'holes', 'box_mm', 'features'], 'properties': {
    'features': {'type': 'array', 'items': {'type': 'object', 'required': ['name', 'box_mm', 'kind'], 'properties': {
        'name': {'type': 'string'}, 'box_mm': {'type': 'array', 'items': {'type': 'number'}, 'minItems': 6, 'maxItems': 6},
        'kind': {'type': 'string', 'enum': ['adds', 'cuts']}}}},
    'claims': {'type': 'array', 'items': {'type': 'object', 'required': ['feature', 'point', 'expect'], 'properties': {
        'feature': {'type': 'string'}, 'point': POINT, 'expect': {'type': 'string', 'enum': ['material', 'empty']}}}},
    'holes': {'type': 'array', 'items': {'type': 'object', 'required': ['diameter_mm', 'axis', 'on_axis'], 'properties': {
        'diameter_mm': {'type': 'number'}, 'axis': {'type': 'string', 'enum': ['x', 'y', 'z']}, 'on_axis': POINT}}},
    'box_mm': {'type': 'array', 'items': {'type': 'number'}, 'minItems': 6, 'maxItems': 6}}}
AXES = {'x': (1.0, 0.0, 0.0), 'y': (0.0, 1.0, 0.0), 'z': (0.0, 0.0, 1.0)}
MAX_CLAIMS = 40
MAX_EXTRA = 2   # extra views the look may ask for, in one more call
VIEW_NAMES = ('front', 'top', 'right', 'iso')
LOOK_SYSTEM = ('You compare a built part with its drawing. First list every feature the drawing shows (each slot, hole, step, notch, flat, '
               'boss): in "features", say how it is on the drawing (through or blind, open on which side, how deep, how many) and how it is on '
               'the built part, and whether they match. A slot cut through on the drawing that is a closed pocket on the part, a notch on one side '
               'that is cut on both, a step the part lacks: each is a mismatch, whatever the overall sizes. Then judge each picture. '
               'You get the drawing and pictures of the built part from named sides: front (looking '
               'from the front, x to the right, z up), top (looking down, x to the right, the front at the bottom), right (looking from the right, '
               'the front on the left) and iso (from the front-right, above). Read the drawing\'s views as they are laid out (in a third-angle drawing '
               'the top view is above the front view and its bottom edge is the front). For each picture say whether the part as seen from that side '
               'matches the drawing, and if not, what differs, in a sentence naming the feature and the side (for example: "the steps sit at the front '
               'edge; the drawing has them at the back with an 8 mm ledge in front"). Compare shapes and where features sit, not colours or line weights. '
               f'If the pictures do not settle something, ask for at most {MAX_EXTRA} more views in "more": an angle (azimuth degrees round the vertical from '
               'the front, elevation above the horizon) and, for something inside, a section (a plane normal and a point on it, mm). JSON only.')
LOOK_SCHEMA = {'type': 'object', 'required': ['features', 'views', 'more'], 'properties': {
    'features': {'type': 'array', 'items': {'type': 'object', 'required': ['feature', 'drawing', 'built', 'matches'], 'properties': {
        'feature': {'type': 'string'}, 'drawing': {'type': 'string'}, 'built': {'type': 'string'}, 'matches': {'type': 'string', 'enum': ['yes', 'no', 'unsure']}}}},
    'views': {'type': 'array', 'items': {'type': 'object', 'required': ['view', 'matches', 'difference'], 'properties': {
        'view': {'type': 'string'}, 'matches': {'type': 'string', 'enum': ['yes', 'no', 'unsure']}, 'difference': {'type': 'string'}}}},
    'more': {'type': 'array', 'maxItems': MAX_EXTRA, 'items': {'type': 'object', 'required': ['why', 'azimuth', 'elevation'], 'properties': {
        'why': {'type': 'string'}, 'azimuth': {'type': 'number'}, 'elevation': {'type': 'number'},
        'section_normal': POINT, 'section_point_mm': POINT}}}}}


def _apply(turn, move, point):
    return tuple(sum(turn[i][j] * point[j] for j in range(3)) + move[i] for i in range(3))


def _frames(claimed_box: list | None, part_box: list, free: bool) -> list[tuple]:
    """(turn, move) pairs that take the task's frame onto the part's: only the identity when the task fixed the frame; otherwise each of the 24
    turns whose turned box has the part's sides (within 2 mm), moved so the low corners meet (all 24 when none fits, so a wrong-size part is
    still checked)."""
    identity = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    if not free:
        return [(identity, (0.0, 0.0, 0.0))]
    if not claimed_box or len(claimed_box) != 6:
        return [(identity, (0.0, 0.0, 0.0))]
    out, loose = [], []
    want = [part_box[i + 3] - part_box[i] for i in range(3)]
    for turn in part_grade._turns():
        corners = [_apply(turn, (0, 0, 0), (x, y, z)) for x in (claimed_box[0], claimed_box[3]) for y in (claimed_box[1], claimed_box[4]) for z in (claimed_box[2], claimed_box[5])]
        low = [min(c[i] for c in corners) for i in range(3)]
        high = [max(c[i] for c in corners) for i in range(3)]
        move = tuple(part_box[i] - low[i] for i in range(3))
        (out if all(abs((high[i] - low[i]) - want[i]) <= 2.0 for i in range(3)) else loose).append((turn, move))
    return out or loose


def _evaluate(solids, claims, holes, part_holes, turn, move, own=()) -> dict:
    points = [_apply(turn, move, claim['point']) for claim in claims] + [_apply(turn, move, point) for row in own for point in row['points']]
    probes = part_tools.probe_points(solids, [list(point) for point in points]) if points else []
    checks, on_face = [], 0
    for claim, probe in zip(claims, probes):
        if probe['is'] == 'on a face':   # a point on a face says nothing: left out, not failed (but counted: HB-003)
            on_face += 1
            continue
        checks.append({'feature': claim['feature'], 'point': ', '.join(f'{v:g}' for v in claim['point']), 'expected': claim['expect'], 'got': probe['is'],
                       'ok': probe['is'] == claim['expect']})
    rest = probes[len(claims):]
    for row in own:   # the feature is there if any of its own points is solid
        found, rest = [probe['is'] for probe in rest[:len(row['points'])]], rest[len(row['points']):]
        checks.append({'feature': row['feature'], 'point': ', '.join(f'{v:g}' for v in row['points'][0]), 'expected': 'material', 'own': True,
                       'got': 'material' if 'material' in found else 'empty', 'ok': 'material' in found})
    wanted = [{'diameter_mm': hole['diameter_mm'], 'axis': _apply(turn, (0, 0, 0), AXES[hole['axis']]), 'at_mm': _apply(turn, move, hole['on_axis']),
               'as_told': hole} for hole in holes]
    paired = part_grade.match_holes(part_holes, wanted)
    for hole in paired['missing']:
        told = hole['as_told']
        checks.append({'feature': f"{told['diameter_mm']:g} mm hole along {told['axis']}", 'point': ', '.join(f'{v:g}' for v in told['on_axis']),
                       'expected': 'a hole', 'got': 'no hole of that size on that line', 'ok': False})
    for hole in paired['extra']:
        checks.append({'feature': f"{hole['diameter_mm']:g} mm hole", 'point': ', '.join(f'{v:g}' for v in hole['at_mm']), 'expected': 'no hole',
                       'got': 'a hole the task does not ask for', 'ok': False})
    return {'checks': checks, 'held': sum(row['ok'] for row in checks), 'on_face': on_face}


def _overlaps(claims: list, features: list) -> tuple[list, list]:
    """The claims, less the ones the model's own feature boxes say cannot be read (create bench, 2026-12-07). Left-out claims are returned
    to show, never reported as problems.

    - an 'empty' point of a feature that adds material, lying inside another feature that adds material: features overlap (1.8's ridge runs
      over its fins and floor), so "beside the fin" can be inside the ridge (three false problems on 1.8). The empty point of a feature that
      cuts (a socket, a hole) is always kept: it lies inside the body it is cut from by nature (1.4's missing socket was lost when it was not).
    - a 'material' point outside every feature that adds material: the model put it where nothing is meant to be (1.4: "beside the hole"
      under the flange, where there is no flange; 1.12: on the hole's own axis)."""
    rows = [(str(row.get('name') or ''), row['box_mm'], row.get('kind') or 'adds') for row in features
            if isinstance(row, dict) and len(row.get('box_mm') or []) == 6]
    kinds = {name: kind for name, _, kind in rows}
    solid = [(name, box) for name, box, kind in rows if kind != 'cuts']
    inside = lambda point, box: all(min(box[i], box[i + 3]) - 0.01 <= point[i] <= max(box[i], box[i + 3]) + 0.01 for i in range(3))
    kept, skipped = [], []
    for claim in claims:
        reason = None
        if claim['expect'] == 'empty' and kinds.get(claim['feature'], 'adds') != 'cuts':
            other = next((name for name, box in solid if name != claim['feature'] and inside(claim['point'], box)), None)
            reason = other and f'inside {other}'
        elif claim['expect'] == 'material' and solid and not any(inside(claim['point'], box) for _, box in solid):
            reason = 'outside every feature that adds material'
        (skipped if reason else kept).append({**claim, **({'inside': reason} if reason else {})})
    return kept, skipped


def _own_points(features: list, count: int = 7) -> list:
    """For each feature that adds material, points of the harness's own: inside that feature's box and outside every other feature's box
    (adds or cuts), so only that feature can make them solid (create bench, 2026-12-07). The feature holds if any of them is material.
    Without them a feature can be missing and still pass: on 1.8 the model put every fin and floor point at x = 0, inside the ridge, and a
    part with no fins and no floor passed.

    The points are the `count` nearest the box's centre on an 11 x 11 x 11 grid (2 mm in from the box's faces), spread a fifth of the box
    apart. Several, not one: the box of
    a sloped feature (a gusset, a ridge) is half empty, and its centre can sit on the slope (1.12's gusset). A feature whose box lies wholly
    inside others gets none."""
    rows = [(str(row.get('name') or ''), row['box_mm'], row.get('kind') or 'adds') for row in features
            if isinstance(row, dict) and len(row.get('box_mm') or []) == 6]
    spans = [(name, [(min(box[i], box[i + 3]), max(box[i], box[i + 3])) for i in range(3)], kind) for name, box, kind in rows]
    inside = lambda point, span: all(low - 0.5 <= point[i] <= high + 0.5 for i, (low, high) in enumerate(span))
    out = []
    for name, span, kind in spans:
        if kind == 'cuts' or any(high - low < 1.0 for low, high in span):
            continue
        centre = [(low + high) / 2 for low, high in span]
        axes = [[low + 2 + (high - low - 4) * k / 10 for k in range(11)] if high - low > 4 else [(low + high) / 2] for low, high in span]
        free = [(x, y, z) for x in axes[0] for y in axes[1] for z in axes[2]
                if not any(other != name and inside((x, y, z), other_span) for other, other_span, _ in spans)]
        size = [max(high - low, 1.0) for low, high in span]
        unit = lambda point: [(point[i] - centre[i]) / size[i] for i in range(3)]
        free.sort(key=lambda point: sum(v * v for v in unit(point)))
        picked = []
        for point in free:   # spread out: each a fifth of the box from the others along some side, so they do not all sit on one slope
            if all(max(abs(a - b) for a, b in zip(unit(point), unit(other))) >= 0.19 for other in picked):
                picked.append(point)
            if len(picked) == count:
                break
        if picked:
            out.append({'feature': name, 'points': [[round(v, 2) for v in point] for point in picked]})
    return out


def _sentence(row: dict) -> str:
    if row.get('placement'):
        if row.get('move'):
            move = ', '.join(f'{axis} {value:+g}' for axis, value in zip('xyz', row['move']) if value)
            return (f"The part has the right size but is in the wrong place: it spans {row['got']}, and the task puts it at {row['expected']}. "
                    f"Move it by {move} mm: change the sketch's coordinates (or the offset plane), not the extrude direction.")
        return f"The part spans {row['got']}, but the task's part spans {row['expected']}."
    if row['expected'] == 'a hole':
        return f"The {row['feature']} through {row['point']} is not there: no round hole of that diameter runs on that line."
    if row['expected'] == 'no hole':
        return f"There is a {row['feature']} at {row['point']} that the task does not ask for."
    if row.get('own'):
        return f"{row['feature']}: it is missing. Around {row['point']}, where only the {row['feature']} can be, there is no material."
    return f"{row['feature']}: the point {row['point']} should be {row['expected']} but is {row['got']}."


def check(library: Path, source_path: str, task: str, client, *, images: list | None = None, free_frame: bool = False, seconds: float = 300.0, use_look: bool = True) -> dict:
    """{'verdict': 'pass' | 'fail' | 'unknown', 'problems': [...], 'checks': [...], 'claims': n, 'seconds': s, 'trace': [...]}. 'unknown' when the
    model gives no usable checks. `images` (base64) are the drawing the task shows; `free_frame` when the builder chose the origin and axes."""
    started, trace = time.monotonic(), []
    messages = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': f'The description:\n\n{task}'}]
    if images:
        messages[1]['images'] = list(images)
        messages[1]['content'] += '\n\nThe drawing is attached: read the sizes and the origin from it.'
    try:
        reply = client.answer(messages, SCHEMA)
        trace.append({'tool': 'answer', 'ok': True, 'result': (reply.get('content') or '')[:1500], 'tokens_out': reply.get('tokens_out')})
        found = json.loads(reply.get('content') or '{}')
    except Exception as error:   # noqa: BLE001  (a model that times out or writes no JSON gives no verdict; it never ends the run that asked)
        trace.append({'tool': 'answer', 'ok': False, 'result': f'{type(error).__name__}: {error}'[:300]})
        return {'verdict': 'unknown', 'problems': [], 'checks': [], 'claims': 0, 'seconds': round(time.monotonic() - started, 1), 'trace': trace}
    claims = [row for row in found.get('claims') or [] if isinstance(row, dict) and len(row.get('point') or []) == 3 and row.get('expect') in ('material', 'empty')][:MAX_CLAIMS]
    holes = [row for row in found.get('holes') or [] if isinstance(row, dict) and row.get('axis') in AXES and len(row.get('on_axis') or []) == 3]
    claims, skipped = _overlaps(claims, found.get('features') or [])
    own = _own_points(found.get('features') or [])
    if not claims and not holes and not own and not (found.get('box_mm') and not free_frame):   # a box alone still checks where the part is
        return {'verdict': 'unknown', 'problems': [], 'checks': [], 'claims': 0, 'seconds': round(time.monotonic() - started, 1), 'trace': trace}
    basis = {'claims': claims, 'holes': holes, 'own': own, 'box_mm': found.get('box_mm'), 'free': free_frame}
    measured = recheck(library, source_path, basis)
    problems = measured['problems']
    seen = look(library, source_path, task, client, images, trace=trace) if (use_look and images and measured['builds']) else None
    if seen:
        problems += seen['problems']
    on_face = measured.get('on_face', 0)
    told = len(claims) + len(holes) + len(own)
    unsure = not problems and told > 0 and on_face * 2 > told   # most of what it said lay on a face, so little was measured: not a pass (HB-003)
    if unsure:
        problems_note = f'{told - on_face} of {told} points could be checked ({on_face} lay on a face): not enough to call it a pass.'
    return {'verdict': 'fail' if problems else 'unknown' if unsure else 'pass', 'problems': problems, 'checks': measured['checks'], 'held': measured['held'],
            **({'note': problems_note} if unsure else {}), 'on_face': on_face,
            'claims': len(claims) + len(holes), 'skipped': skipped, 'look': seen, 'basis': basis,
            'seconds': round(time.monotonic() - started, 1), 'trace': trace}


def _placement(box_mm, part_box: list) -> dict | None:
    """The whole part against the box the task gives it: a check row, with a 'move' when the sizes agree and only the place is wrong.
    qwen3.8 drew 1.1's block at y 0 to 28 where the task wants -28 to 0, and blamed the extrude direction (2026-12-08)."""
    if not box_mm or len(box_mm) != 6:
        return None
    want = [float(value) for value in box_mm]
    off = [part_box[i] - want[i] for i in range(3)]
    same_size = all(abs((part_box[i + 3] - part_box[i]) - (want[i + 3] - want[i])) <= 1.0 for i in range(3))
    ok = all(abs(part_box[i] - want[i]) <= 1.0 and abs(part_box[i + 3] - want[i + 3]) <= 1.0 for i in range(3))
    spans = lambda box: ', '.join(f'{axis} {box[i]:g} to {box[i + 3]:g}' for i, axis in enumerate('xyz'))
    return {'feature': 'the whole part', 'point': '', 'expected': spans(want), 'got': spans([round(v, 1) for v in part_box]), 'ok': ok, 'placement': True,
            'move': [round(-v, 1) for v in off] if (same_size and not ok) else None}


def recheck(library: Path, source_path: str, basis: dict) -> dict:
    """The kernel half of `check`, with no model call: the claims, holes and own points a check found, measured on the part as it is now.
    A fix round is measured with it against the same points, so a fix that makes the part worse can be undone. 'held' counts the checks
    that pass (-1 when the part does not build)."""
    solids = part_grade.solids_of(library, source_path)
    if not solids:
        return {'builds': False, 'held': -1, 'checks': [], 'problems': ['The part does not build: there is no solid to check.']}
    part_box = [value * 1000 for value in part_grade._box(solids)]
    part_holes = [hole for solid in solids for hole in part_grade.round_holes(solid)]
    best = max((_evaluate(solids, basis['claims'], basis['holes'], part_holes, turn, move, basis['own'])
                for turn, move in _frames(basis.get('box_mm'), part_box, basis.get('free'))), key=lambda row: row['held'])
    checks = list(best['checks'])
    placed = None if basis.get('free') else _placement(basis.get('box_mm'), part_box)
    if placed:
        checks.append(placed)
    failed = [row for row in checks if not row['ok']]
    told = {row['feature'] for row in failed if not row.get('own')}
    failed = [row for row in failed if not (row.get('own') and row['feature'] in told)]   # one problem per feature (1.12's back wall came twice)
    failed.sort(key=lambda row: not row.get('move'))   # a part that is only in the wrong place: say that first, the misses follow from it
    return {'builds': True, 'held': sum(row['ok'] for row in checks), 'checks': checks, 'problems': [_sentence(row) for row in failed][:12],
            'on_face': best.get('on_face', 0)}


def _bare(data_url: str) -> str:
    return data_url.split(',', 1)[1] if data_url.startswith('data:') else data_url


def look(library: Path, source_path: str, task: str, client, images: list, *, trace: list | None = None, source: str | None = None) -> dict:
    """The drawing against pictures of the built part: {'problems': [...], 'views': [...], 'extra': [...]}. The model may ask for up to
    MAX_EXTRA more views (any angle, or a section) and sees them in one more call. Empty problems when it cannot answer."""
    from mtstudio.studio.chat import check as studio_chat_check
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    trace = trace if trace is not None else []
    try:
        built = evaluate_library_workspace(Path(library), {'source_path': source_path, **({'source': source} if source is not None else {})})   # source: a proposal, not the saved file
        solids = part_grade._solids(part_grade._output_shapes(built))
    except Exception as error:   # noqa: BLE001
        return {'problems': [], 'views': [], 'extra': [], 'error': f'{type(error).__name__}: {error}'[:300]}
    shown = studio_chat_check.pictures(built, solids)
    names = [name for name in VIEW_NAMES if shown.get(name)]
    if not names:
        return {'problems': [], 'views': [], 'extra': []}
    pictures = [_bare(image) for image in images] + [_bare(shown[name]) for name in names]
    words = (f'The task:\n\n{task}\n\nThe first {len(images)} picture(s) are the drawing. Then the built part, in this order: '
             + ', '.join(names) + '.')
    messages = [{'role': 'system', 'content': LOOK_SYSTEM}, {'role': 'user', 'content': words, 'images': pictures}]

    def ask(messages):
        reply = client.answer(messages, LOOK_SCHEMA)
        trace.append({'tool': 'look', 'ok': True, 'result': (reply.get('content') or '')[:1500], 'tokens_out': reply.get('tokens_out')})
        return _json_object(reply.get('content') or ''), reply.get('content') or ''
    try:
        found, said = ask(messages)
        extra = []
        for row in (found.get('more') or [])[:MAX_EXTRA]:
            section = ({'normal': row['section_normal'], 'point_mm': row.get('section_point_mm') or [0, 0, 0]}
                       if len(row.get('section_normal') or []) == 3 else None)
            image = studio_chat_check.picture_at(built, solids, row.get('azimuth') or 0, row.get('elevation') or 0, section)
            if image:
                extra.append({'why': str(row.get('why') or '')[:200], 'azimuth': row.get('azimuth'), 'elevation': row.get('elevation'),
                              'section': bool(section), 'image': image})
        if extra:
            follow = ('Here are the views you asked for, in order: ' + '; '.join(f"{row['why'] or 'view'} (azimuth {row['azimuth']}, elevation "
                      f"{row['elevation']}{', section' if row['section'] else ''})" for row in extra) + '. Give your final answer for every view, '
                      'the four first ones and these, with "more" empty.')
            found, _ = ask(messages + [{'role': 'assistant', 'content': said},
                                       {'role': 'user', 'content': follow, 'images': [_bare(row['image']) for row in extra]}])
    except Exception as error:   # noqa: BLE001  (no answer from the look is no finding, never a failed run)
        trace.append({'tool': 'look', 'ok': False, 'result': f'{type(error).__name__}: {error}'[:300]})
        return {'problems': [], 'views': [], 'extra': []}
    views = [row for row in found.get('views') or [] if isinstance(row, dict)]
    # a model that ignores the format names the keys its own way ("built_part", "match": false; kimi-k3 on the clevis, 2026-12-11): read both
    features = [{'feature': str(row.get('feature') or row.get('name') or 'A feature'), 'drawing': str(row.get('drawing') or '').strip(),
                 'built': str(row.get('built') or row.get('built_part') or row.get('part') or '').strip(), 'matches': _said(row)}
                for row in found.get('features') or [] if isinstance(row, dict)]
    views = [{**row, 'matches': _said(row)} for row in views]
    problems = [f"{row['feature']}: the drawing has {row['drawing']}; the part has {row['built']}" for row in features if row['matches'] == 'no']
    problems += [f"Seen from the {row.get('view') or 'side'}: {str(row.get('difference') or '').strip()}" for row in views
                if row.get('matches') == 'no' and str(row.get('difference') or '').strip()]
    return {'problems': problems[:8], 'views': views, 'features': features, 'extra': [{key: value for key, value in row.items() if key != 'image'} for row in extra]}


def _json_object(text: str) -> dict:
    """The JSON object in a model's answer, also when it comes in a code fence or after a sentence (a look that found the clevis's blind
    slot was thrown away because its JSON was fenced, 2026-12-11)."""
    try:
        return json.loads(text or '{}')
    except ValueError:
        start, end = text.find('{'), text.rfind('}')
        if start < 0 or end <= start:
            raise
        return json.loads(text[start:end + 1])


def _said(row: dict) -> str:
    """yes / no / unsure from "matches": "no" or "match": false, whichever the model wrote."""
    value = row.get('matches', row.get('match'))
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    text = str(value or '').strip().lower()
    return text if text in ('yes', 'no', 'unsure') else {'true': 'yes', 'false': 'no'}.get(text, 'unsure')


def feedback(report: dict) -> str:
    """What the builder is told after a failed check: the problems in the task's words, and that the model already holds its part."""
    lines = '\n'.join(f'- {problem}' for problem in report['problems'])
    return ('A separate checker compared the part you built with the task and found these problems:\n' + lines +
            '\nThe model already holds your part. Fix these problems with the part tools (change, cut or replace the features that are wrong), '
            'check with part_probe, and keep everything the task asks for that is already right.')


# ---- dimension by dimension against a part spec (no model) ---------------------------------------------------------------------
#
# A part built from a drawing (the Chat's build_from_drawing, a guided plan, a design-agent run with a spec) is checked against the
# spec the drawing was read into, one dimension at a time, with no model call: the spec is built on its own (part_spec.build, plain
# prisms and cylinders) and each feature's sizes are measured on that solid and on the built part along the same straight lines.
# A size is the span between two faces of the feature (a slot's width, a block's length, a hole's diameter); where a line leaves the
# feature through another feature's material or into the open (a boss's height on its base, a pocket's depth from an open top), the
# feature's own face is checked where it is instead (its place along the line). A size the spec's own solid does not show on a
# straight line (a sloped or curved outline, a fillet, a revolve, a pattern's copies) is listed as not checked, never guessed.

DIMENSION_TOL = 0.1   # mm


def _unit_vector(vector) -> tuple:
    length = math.sqrt(sum(v * v for v in vector)) or 1.0
    return tuple(v / length for v in vector)


def _axis_word(way) -> str:
    """'x', 'y' or 'z' for a direction along an axis (either sense), else the direction itself."""
    for index, axis in enumerate('xyz'):
        if abs(abs(way[index]) - 1.0) < 1e-6:
            return axis
    return '[' + ', '.join(f'{round(v, 3):g}' for v in way) + ']'


def _state(solids, unit: float, point) -> str:
    """'material', 'empty' or 'on a face' at a point in mm; `unit` is mm per unit of the shapes (1 for a spec solid, 1000 for the Studio's)."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    state = 'empty'
    for solid in solids:
        found = BRepClass3d_SolidClassifier(solid, gp_Pnt(*[c / unit for c in point]), 1e-7).State()
        if found == TopAbs_IN:
            return 'material'
        if found == TopAbs_ON:
            state = 'on a face'
    return state


def _ray(solids, unit: float, point, way) -> tuple:
    """(behind, ahead): how far from a point (mm) the nearest face lies backwards and forwards along a direction; None when no face
    lies that way (the line runs into the open)."""
    from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    line = gp_Lin(gp_Pnt(*[c / unit for c in point]), gp_Dir(*way))
    found = []
    for solid in solids:
        crossing = BRepIntCurveSurface_Inter()
        crossing.Init(solid, line, 1e-7)
        while crossing.More():
            found.append(crossing.W() * unit)
            crossing.Next()
    ahead = min((t for t in found if t > 1e-6), default=None)
    behind = min((-t for t in found if t < -1e-6), default=None)
    return behind, ahead


def _plane_spots(feature: dict) -> tuple:
    """(candidate (a, b) points inside the profile, the profile's extent along a, along b, circle?)."""
    from mtstudio.harness import part_spec
    profile = feature['profile']
    if 'circle' in profile:
        (ca, cb), radius = profile['circle']['centre'], profile['circle']['diameter'] / 2
        spots = [(ca, cb)] + [(ca + dx * radius / 2, cb + dy * radius / 2) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        return spots, (ca - radius, ca + radius), (cb - radius, cb + radius), True
    from mtstudio.studio.chat.check import _inside
    polygon = [tuple(point) for point in part_spec._polyline(profile['outline'])]
    a_span = (min(p[0] for p in polygon), max(p[0] for p in polygon))
    b_span = (min(p[1] for p in polygon), max(p[1] for p in polygon))
    centre = ((a_span[0] + a_span[1]) / 2, (b_span[0] + b_span[1]) / 2)
    grid = [(a_span[0] + (a_span[1] - a_span[0]) * i / 10, b_span[0] + (b_span[1] - b_span[0]) * j / 10) for i in range(1, 10) for j in range(1, 10)]
    grid.sort(key=lambda p: ((p[0] - centre[0]) / max(a_span[1] - a_span[0], 1e-9)) ** 2 + ((p[1] - centre[1]) / max(b_span[1] - b_span[0], 1e-9)) ** 2)
    average = (sum(p[0] for p in polygon) / len(polygon), sum(p[1] for p in polygon) / len(polygon))
    spots = [p for p in [centre, average, *grid] if _inside(polygon, p)]
    return spots[:40], a_span, b_span, False


def _line_checks(name: str, feature_id: str, points: list, way, span: tuple, origin_along: float, shape, want: str, what: str) -> tuple:
    """The checks along one direction of one feature, measured on the spec's own solid: a size when some candidate line meets the
    feature's two faces (span), else the place of each face a line meets. `origin_along` is where the feature's own coordinate 0 lies
    along `way` (so a point's position along the line is origin_along + its feature coordinate)."""
    low, high = span
    faces = {}
    for point, along in points:
        behind, ahead = _ray([shape], 1.0, point, way)
        at_low = behind is not None and abs((along - behind) - low) <= 0.01
        at_high = ahead is not None and abs((along + ahead) - high) <= 0.01
        if at_low and at_high:
            return [{'name': name, 'feature': feature_id, 'kind': 'size', 'what': what, 'at': [round(c, 4) for c in point], 'way': list(way),
                     'want': want, 'expected_mm': round(high - low, 4)}], None
        axis = _axis_word(way)
        for end, hit, distance in (('low', at_low, behind), ('high', at_high, ahead)):
            if hit and end not in faces:
                place = origin_along + (low if end == 'low' else high)
                faces[end] = {'name': f'{feature_id} {"start" if end == "low" else "end"} face along {axis}', 'feature': feature_id, 'kind': 'place',
                              'what': what, 'at': [round(c, 4) for c in point], 'way': list(way) if end == 'high' else [-c for c in way], 'want': want,
                              'expected_mm': round(distance, 4), 'place_mm': round(place, 4), 'axis': axis,
                              'sense': -1 if end == 'low' else 1}
    if faces:
        return list(faces.values()), None
    return [], f'{name}: no line through it meets its faces on the drawing\'s own part (it runs out of the part, or into another feature)'


def _feature_checks(feature: dict, shape, reach) -> tuple:
    """(checks, not checked) for one add or cut feature on a plane, or one hole."""
    from mtstudio.harness import part_spec
    fid = feature['id']
    if feature['kind'] == 'hole':
        d = _unit_vector(feature['direction'])
        seed = (1.0, 0.0, 0.0) if abs(d[0]) < 0.9 else (0.0, 1.0, 0.0)
        dot = sum(a * b for a, b in zip(seed, d))
        across = _unit_vector([a - dot * b for a, b in zip(seed, d)])
        start = (feature.get('counterbore') or {}).get('depth', 0.0)
        if feature.get('countersink'):
            outer, inner = feature['countersink']['diameter'] / 2, feature['diameter'] / 2
            start = max(start, (outer - inner) / math.tan(math.radians(feature['countersink']['angle'] / 2)))
        depth = feature.get('depth')
        tries = [start + t for t in (1.0, 2.0, 0.5, 4.0)] + ([depth / 2] if depth else [])
        points = []
        for t in tries:
            if depth and t >= depth:
                continue
            point = tuple(feature['at'][i] + t * d[i] for i in range(3))
            if _state([shape], 1.0, point) == 'empty':
                points.append((point, t))
        if not points:
            return [], [f'Hole {fid}: the drawing\'s own part has no open point on its axis to measure from']
        radius = feature['diameter'] / 2
        rows, skipped = [], []
        found, why = _line_checks(f'{fid} diameter', fid, [(point, 0.0) for point, _ in points], across, (-radius, radius), 0.0, shape, 'empty', 'diameter')
        rows += [row for row in found if row['kind'] == 'size'] or []
        if not rows:
            skipped.append(f'Hole {fid} diameter: not measurable on a straight line across it')
        if depth and not feature.get('through'):
            found, why = _line_checks(f'{fid} depth', fid, [(point, t) for point, t in points], d, (0.0, depth), 0.0, shape, 'empty', 'depth')
            depth_rows = [row for row in found if row['kind'] == 'size' or row['name'].endswith('end face along ' + _axis_word(d))]
            for row in depth_rows:   # a drilled depth reads from where the hole starts: shown as the depth, not a place
                row.update({'name': f'{fid} depth', 'kind': 'depth', 'expected_mm': round(depth, 4), 'from': [round(c, 4) for c in feature['at']],
                            'way': list(d)})
            rows += depth_rows[:1]
            if not depth_rows:
                skipped.append(f'Hole {fid} depth: its bottom is not on a straight line from its axis')
        return rows, skipped
    if feature.get('revolve'):
        return [], [f'{fid}: a revolved feature is not measured line by line']
    plane = feature['plane']
    origin, u, v, n = part_spec.frame(plane)
    spots, a_span, b_span, circle = _plane_spots(feature)
    want = 'material' if feature['kind'] == 'add' else 'empty'
    if feature.get('through'):
        low, high = reach(origin, n)
        depths, d_span = [(low + high) / 2], None
    else:
        low, high = feature['depth']
        depths, d_span = [(low + high) / 2, low + (high - low) / 4, low + 3 * (high - low) / 4], (low, high)
    sizes = [a_span[1] - a_span[0], b_span[1] - b_span[0]] + ([d_span[1] - d_span[0]] if d_span else [])
    margin = min(2.0, 0.2 * min(sizes))   # this far from any face: beside another feature, a small error there would be blamed on this one
    candidates = []
    for d in depths:
        for a, b in spots:
            point = tuple(origin[i] + a * u[i] + b * v[i] + d * n[i] for i in range(3))
            near = [tuple(point[i] + sign * margin * way[i] for i in range(3)) for way in (u, v, n) for sign in (1, -1)]
            if all(_state([shape], 1.0, spot) == want for spot in [point, *near]):
                candidates.append((point, a, b, d))
        if len(candidates) >= 12:
            break
    if not candidates:
        return [], [f'{fid}: the drawing\'s own part has no point inside it ({want}) to measure from (a later feature covers it?)']
    base = lambda way: sum(origin[i] * way[i] for i in range(3))
    rows, skipped = [], []
    lines = [('a', u, a_span, 1), ('b', v, b_span, 2)] if not circle else [('a', u, a_span, 1)]
    if d_span:
        lines.append(('depth', n, d_span, 3))
    for key, way, span, index in lines:
        what = 'diameter' if circle and key == 'a' else 'depth' if key == 'depth' else f'size along {_axis_word(way)}'
        name = f'{fid} {what}'
        found, why = _line_checks(name, fid, [(row[0], row[index]) for row in candidates], tuple(way), span, base(way), shape, want, what)
        rows += found
        if why:
            skipped.append(why)
    return rows, skipped


def dimension_checks(spec: dict) -> dict:
    """What a built part must measure to be the spec's part, worked out on the spec's own solid with no model:
    {'checks': [...], 'unchecked': [...], 'box_mm': [...]}. Each check is a line through a point inside a feature (mm, the spec's frame)
    with the value the spec's solid gives along it. Raises part_spec.SpecError when the spec does not build."""
    from mtstudio.harness import part_spec
    spec = part_spec.clean({key: value for key, value in spec.items() if key not in ('check', 'updated', 'schema', 'units')})
    built = part_spec.build(spec, keep=True)
    shape = built['shape']
    reach = lambda origin, way: part_spec.reach(shape, origin, way)
    checks, unchecked = [], []
    for index, axis in enumerate('xyz'):
        checks.append({'name': f'overall {axis}', 'feature': 'the whole part', 'kind': 'overall', 'axis': index,
                       'expected_mm': round(built['max'][index] - built['min'][index], 4)})
    for feature in spec['features']:
        if isinstance(feature.get('plane'), dict) and 'face_at' in feature['plane']:
            feature = {**feature, 'plane': built['resolved'].get(feature['id']) or feature['plane']}
        if feature['kind'] in ('add', 'cut', 'hole'):
            try:
                found, skipped = _feature_checks(feature, shape, reach)
            except Exception as error:   # noqa: BLE001  (one feature that cannot be measured never stops the others)
                found, skipped = [], [f'{feature["id"]}: could not be measured ({type(error).__name__})']
            checks += found
            unchecked += skipped
        elif feature['kind'] in ('fillet', 'chamfer'):
            unchecked.append(f'{feature["id"]}: the {feature["kind"]} size ({feature["size"]:g} mm) is not measured line by line')
        elif feature['kind'] in ('pattern', 'mirror'):
            unchecked.append(f'{feature["id"]}: the copies of {", ".join(feature["of"])} are not measured one by one (the original is)')
        else:
            unchecked.append(f'{feature["id"]}: a library operation ({feature.get("class")}) is not measured line by line')
    _name_by_dimensions(checks, spec.get('dimensions') or [], unchecked)
    return {'checks': checks, 'unchecked': unchecked, 'box_mm': [*built['min'], *built['max']]}


def _words(text: str) -> set:
    return {word for word in re.findall(r'[a-z]+', str(text).lower()) if len(word) > 2}


def _name_by_dimensions(checks: list, dimensions: list, unchecked: list) -> None:
    """Give each check the name of the drawing's dimension it measures (the same value, the name sharing a word with the feature when
    one does), and list the drawing's dimensions no check measures."""
    used = set()
    for check in checks:
        if check['kind'] not in ('size', 'overall', 'depth'):
            continue
        same = [row for row in dimensions if id(row) not in used and str(row.get('unit') or 'mm') == 'mm'
                and abs(float(row.get('value') or 0) - check['expected_mm']) <= 0.01]
        if not same:
            continue
        near = _words(check['feature']) | _words(check.get('what', ''))
        same.sort(key=lambda row: -len(_words(row.get('name', '') + ' ' + row.get('note', '')) & near))
        row = same[0]
        used.add(id(row))
        check['dimension'] = row.get('name') or row.get('id')
    for row in dimensions:
        if id(row) not in used:
            unchecked.append(f'{row.get("name") or row.get("id")} ({float(row.get("value") or 0):g} {row.get("unit") or "mm"}): no straight '
                             'measurement of the part was matched to it')


def _shown(value) -> str:
    return f'{round(float(value), 2):g} mm'


def moved_onto(spec: dict, solids: list, unit: float = 1000.0) -> list | None:
    """The solids moved, not turned, so that their box meets the spec's; None when the boxes differ in size or already meet. Practice
    Problem 1.17 (2026-12-12) was built right but on the other side of its sketch plane, and 5 of 8 dimensions were called wrong."""
    from mtstudio.harness import part_grade, part_spec
    from OCP.gp import gp_Trsf, gp_Vec
    from OCP.TopLoc import TopLoc_Location
    if not solids:
        return None
    built = part_spec.build(part_spec.clean({key: value for key, value in spec.items() if key not in ('check', 'updated', 'schema', 'units')}), keep=True)
    box = [value * unit for value in part_grade._box(solids)]
    if any(abs((box[i + 3] - box[i]) - (built['max'][i] - built['min'][i])) > 0.5 for i in range(3)):
        return None
    shift = [built['min'][i] - box[i] for i in range(3)]
    if max(abs(value) for value in shift) < 0.01:
        return None
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(*(value / unit for value in shift)))
    return [solid.Moved(TopLoc_Location(move)) for solid in solids]


def measure_dimensions(checks: list, solids: list, unit: float = 1000.0) -> list:
    """Each check measured on the built part's solids (`unit`: mm per unit of the shapes, 1000 for the Studio's metres)."""
    rows = []
    box = None
    for check in checks:
        label = check['name'] + (f' ({check["dimension"]})' if check.get('dimension') and check['dimension'] not in check['name'] else '')
        row = {'name': label, 'feature': check['feature'], 'kind': check['kind'], 'expected_mm': check['expected_mm']}
        if check['kind'] == 'overall':
            if box is None:
                from mtstudio.harness import part_grade
                box = [value * unit for value in part_grade._box(solids)] if solids else []
            measured = box[check['axis'] + 3] - box[check['axis']] if box else None
            rows.append({**row, 'measured_mm': None if measured is None else round(measured, 3), 'expected': _shown(check['expected_mm']),
                         'measured': _shown(measured) if measured is not None else 'no part', 'ok': measured is not None and abs(measured - check['expected_mm']) <= DIMENSION_TOL})
            continue
        point, way = check['at'], check['way']
        got = _state(solids, unit, point) if solids else 'no part'
        if check.get('want') and got != check['want']:
            rows.append({**row, 'measured_mm': None, 'expected': _shown(check['expected_mm']) if check['kind'] != 'place' else f"{check['axis']} {check['place_mm']:g}",
                         'measured': f'{got} at {", ".join(f"{c:g}" for c in point)}', 'ok': False, 'missing': True,
                         'note': f'the {check["feature"]} should be {check["want"]} there'})
            continue
        behind, ahead = _ray(solids, unit, point, way)
        if check['kind'] == 'size':
            measured = None if behind is None or ahead is None else behind + ahead
        elif check['kind'] == 'depth':
            start = sum((point[i] - check['from'][i]) * way[i] for i in range(3))
            measured = None if ahead is None else start + ahead
        else:   # a face's place: how far along the line from the point, as a coordinate
            measured = ahead
        if measured is None:
            rows.append({**row, 'measured_mm': None, 'expected': _shown(check['expected_mm']), 'measured': 'runs out of the part', 'ok': False})
            continue
        if check['kind'] == 'place':
            built_place = check['place_mm'] + check['sense'] * (measured - check['expected_mm'])
            rows.append({**row, 'measured_mm': round(built_place, 3), 'expected_mm': check['place_mm'], 'expected': f"{check['axis']} {check['place_mm']:g}",
                         'measured': f"{check['axis']} {round(built_place, 2):g}", 'ok': abs(measured - check['expected_mm']) <= DIMENSION_TOL})
            continue
        hollow = check['kind'] == 'size' and not check.get('want') and got == 'empty'
        rows.append({**row, 'measured_mm': round(measured, 3), 'expected': _shown(check['expected_mm']), 'measured': _shown(measured),
                     **({'note': 'measured across the hollow at that point, from inside wall to inside wall. For the outside, use the overall size or a point in the wall'} if hollow else {}),
                     'ok': abs(measured - check['expected_mm']) <= DIMENSION_TOL})
    return rows


def estimated(spec: dict | None) -> bool:
    """Whether the spec has no size that was read: each one is marked unsure, as from a photograph. Such a spec is a guess at the sizes, so a part that
    differs from it is not wrong (a carafe was told "overall x: 30 mm against 92 mm" from the guessed width of its cork, 2026-12-14)."""
    sizes = [row for row in (spec or {}).get('dimensions') or [] if isinstance(row, dict)]
    return bool(sizes) and not (spec or {}).get('stated') and all(row.get('confidence') == 'unsure' for row in sizes)


def _given(rows: list) -> tuple:
    """Dimensions a caller states itself (the design agent reading a drawing): {name, value, at: [x, y, z], along: x | y | z}, the
    span of the material or the gap through `at` along the axis. -> (checks, refused)."""
    checks, refused = [], []
    for number, row in enumerate(rows or [], 1):
        try:
            at = [float(c) for c in (row.get('at') or [])]
            way = AXES[str(row.get('along') or '').strip().lower()]
            value = float(row.get('value'))
            if len(at) != 3 or value <= 0:
                raise ValueError
        except (TypeError, ValueError, KeyError, AttributeError):
            refused.append(f'Dimension {number}: give name, value (mm), at [x, y, z] inside the feature and along x, y or z')
            continue
        checks.append({'name': str(row.get('name') or f'dimension {number}')[:80], 'feature': str(row.get('name') or f'dimension {number}')[:80],
                       'kind': 'size', 'at': at, 'way': list(way), 'want': None, 'expected_mm': value})
    return checks, refused


def summary(report: dict) -> str:
    """'8 of 9 dimensions match' (and what was not checked), the line the Chat card and the agent see."""
    if not report.get('total'):
        if any('are estimates' in text for text in report.get('unchecked') or []):
            return 'The picture gives no sizes, so there was nothing to check the part against: the sizes of the spec are estimates.'
        return 'No dimension could be checked against the drawing.'
    text = f"{report['matched']} of {report['total']} dimensions match the drawing"
    if report.get('unchecked'):
        text += f"; {len(report['unchecked'])} could not be checked"
    return text


def against_spec(spec: dict | None, *, solids: list | None = None, root=None, source_path: str = '', source: str | None = None,
                 given: list | None = None, unit: float = 1000.0) -> dict:
    """Check a built part dimension by dimension against the spec its drawing was read into (and any dimensions `given`), with no model:
    {'verdict': 'pass' | 'fail' | 'unknown', 'matched', 'total', 'summary', 'rows', 'mismatches', 'unchecked', 'problems', 'seconds'}.
    The part is `solids` (Studio units, metres) or built from `root`/`source_path` (`source` for text not yet saved)."""
    from mtstudio.harness import part_grade
    started = time.monotonic()
    checks, unchecked = [], []
    if estimated(spec):      # guessed sizes: told, not compared
        sizes = ', '.join(f"{row.get('name') or row.get('id')} {float(row.get('value') or 0):g} {row.get('unit') or 'mm'}" for row in spec['dimensions'][:6])
        unchecked.append(f'The picture gives no sizes: those of the spec are estimates, so the part was not compared with them ({sizes}). Ask the person for the sizes that matter')
    elif spec:
        try:
            found = dimension_checks(spec)
            checks, unchecked = found['checks'], found['unchecked']
        except Exception as error:   # noqa: BLE001  (a spec that does not build checks nothing, and says so)
            unchecked.append(f'The drawing\'s spec does not build on its own, so nothing was measured from it: {error}'[:300])
    own, refused = _given(given or [])
    checks += own
    unchecked += refused
    if solids is None and root is not None and source_path:
        solids = part_grade.solids_of(root, source_path, source)
    if not solids:
        return {'verdict': 'unknown', 'matched': 0, 'total': len(checks), 'rows': [], 'mismatches': [], 'unchecked': unchecked,
                'problems': ['The part does not build: there is nothing to measure.'], 'summary': 'The part does not build: no dimension was checked.',
                'seconds': round(time.monotonic() - started, 2)}
    rows = measure_dimensions(checks, solids, unit)
    mismatches = [row for row in rows if not row['ok']]
    problems = [f"{row['name']}: the drawing has {row['expected']}, the part has {row['measured']}" + (f" ({row['note']})" if row.get('note') else '')
                for row in mismatches]
    report = {'verdict': 'unknown' if not rows else 'fail' if mismatches else 'pass', 'matched': len(rows) - len(mismatches), 'total': len(rows),
              'rows': rows, 'mismatches': mismatches, 'unchecked': unchecked, 'problems': problems, 'seconds': round(time.monotonic() - started, 2)}
    report['summary'] = summary(report)
    return report
