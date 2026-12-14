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
"""
from __future__ import annotations

import json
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
LOOK_SYSTEM = ('You compare a built part with its drawing. You get the drawing and pictures of the built part from named sides: front (looking '
               'from the front, x to the right, z up), top (looking down, x to the right, the front at the bottom), right (looking from the right, '
               'the front on the left) and iso (from the front-right, above). Read the drawing\'s views as they are laid out (in a third-angle drawing '
               'the top view is above the front view and its bottom edge is the front). For each picture say whether the part as seen from that side '
               'matches the drawing, and if not, what differs, in a sentence naming the feature and the side (for example: "the steps sit at the front '
               'edge; the drawing has them at the back with an 8 mm ledge in front"). Compare shapes and where features sit, not colours or line weights. '
               f'If the pictures do not settle something, ask for at most {MAX_EXTRA} more views in "more": an angle (azimuth degrees round the vertical from '
               'the front, elevation above the horizon) and, for something inside, a section (a plane normal and a point on it, mm). JSON only.')
LOOK_SCHEMA = {'type': 'object', 'required': ['views', 'more'], 'properties': {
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
    checks = []
    for claim, probe in zip(claims, probes):
        if probe['is'] == 'on a face':   # a point on a face says nothing: left out, not failed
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
    return {'checks': checks, 'held': sum(row['ok'] for row in checks)}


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
    return {'verdict': 'fail' if problems else 'pass', 'problems': problems, 'checks': measured['checks'], 'held': measured['held'],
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
    return {'builds': True, 'held': sum(row['ok'] for row in checks), 'checks': checks, 'problems': [_sentence(row) for row in failed][:12]}


def _bare(data_url: str) -> str:
    return data_url.split(',', 1)[1] if data_url.startswith('data:') else data_url


def look(library: Path, source_path: str, task: str, client, images: list, *, trace: list | None = None) -> dict:
    """The drawing against pictures of the built part: {'problems': [...], 'views': [...], 'extra': [...]}. The model may ask for up to
    MAX_EXTRA more views (any angle, or a section) and sees them in one more call. Empty problems when it cannot answer."""
    from mtstudio.studio.chat import check as studio_chat_check
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    trace = trace if trace is not None else []
    try:
        built = evaluate_library_workspace(Path(library), {'source_path': source_path})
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
        return json.loads(reply.get('content') or '{}'), reply.get('content') or ''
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
    problems = [f"Seen from the {row.get('view') or 'side'}: {str(row.get('difference') or '').strip()}" for row in views
                if row.get('matches') == 'no' and str(row.get('difference') or '').strip()]
    return {'problems': problems[:6], 'views': views, 'extra': [{key: value for key, value in row.items() if key != 'image'} for row in extra]}


def feedback(report: dict) -> str:
    """What the builder is told after a failed check: the problems in the task's words, and that the model already holds its part."""
    lines = '\n'.join(f'- {problem}' for problem in report['problems'])
    return ('A separate checker compared the part you built with the task and found these problems:\n' + lines +
            '\nThe model already holds your part. Fix these problems with the part tools (change, cut or replace the features that are wrong), '
            'check with part_probe, and keep everything the task asks for that is already right.')
