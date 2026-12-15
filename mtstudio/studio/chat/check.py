"""What the Chat shows beside a part built from a drawing, so a person can see at a glance whether it is the part on the paper.

    pictures   the built part from the front, top, right and iso, the way a drawing lays them out (third-angle: the top view's
               bottom edge is the front), to put next to the drawing.
    ticks      the stated sizes against the built part, one row each with a tick or a cross: overall size, each view's size, the
               stated volume, each hole (size, axis, place), and a point inside each added feature that must be material.
    choices    what the drawing leaves open and the harness can find by itself, asked as a choice instead of guessed: a feature that
               spans only part of the part's depth may sit at the front, the back or the middle (the `test` part, 2026-12-07: the tower
               was put at the front, the drawing has it at the back; volume and box are the same either way, so no check could see it).
               An answer moves the feature in the spec and the part is rebuilt without a model.
    validation the part measured against the spec dimension by dimension along straight lines (harness/validator.against_spec):
               "N of M dimensions match", the mismatches with the drawing's value and the part's, and what could not be checked.

Coordinates are the spec's: millimetres, x right, y back (y = 0 is the front), z up.
"""
from __future__ import annotations

import base64
import copy
from pathlib import Path

# name: (direction from the part to the eye, up on the picture)
VIEWS = {'front': ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0)), 'top': ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
         'right': ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), 'iso': ((0.62, -0.62, 0.48), (0.0, 0.0, 1.0))}
PLANE_AXES = {'XY': (0, 1, 2), 'XZ': (0, 2, 1), 'YZ': (1, 2, 0)}   # plane: (a, b, depth) as indexes of x, y, z
AXIS_NAMES = ('x', 'y', 'z')
SIDE_WORDS = {0: ('left', 'right'), 1: ('front', 'back'), 2: ('bottom', 'top')}
TOL = 0.2   # mm


def edge_lines(solids: list, samples: int = 16) -> list:
    """Every edge of the solids as a polyline of points in metres (a straight edge is its two ends)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    out = []
    for solid in solids or []:
        explorer = TopExp_Explorer(solid, TopAbs_EDGE)
        while explorer.More():
            curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
            explorer.Next()
            first, last = curve.FirstParameter(), curve.LastParameter()
            count = 1 if curve.GetType() == GeomAbs_Line else samples
            points = [curve.Value(first + (last - first) * i / count) for i in range(count + 1)]
            out.append([(p.X(), p.Y(), p.Z()) for p in points])
    return out


def pictures(built: dict, solids: list | None = None, size: tuple = (400, 300)) -> dict:   # 4:3, as Camera.fit_box frames
    """{view: PNG data URL} for a built model (evaluate_library_workspace's result), its edges drawn as a drawing shows them;
    {} when there is nothing to draw."""
    from mtstudio.harness import view_render
    try:
        scene = view_render.scene_of(built.get('wireframe') or {})
        scene['paths'] = []
        if solids:
            scene['edges'] = edge_lines(solids)
        box = view_render.box_of(scene)
        if not scene['bodies'] or not box:
            return {}
        out = {}
        for name, (direction, up) in VIEWS.items():
            camera = view_render.Camera(direction=direction, up=up).fit_box(box)
            png, _, _ = view_render.render(scene, camera, width=size[0], height=size[1], paths=False, outlines=True)
            out[name] = 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
        return out
    except Exception:   # noqa: BLE001  (no pictures is a missing extra, not a failed proposal)
        return {}


def picture_at(built: dict, solids: list | None, azimuth: float, elevation: float, section: dict | None = None,
               size: tuple = (400, 300)) -> str | None:
    """One view from any side (azimuth round z from the front, elevation above the horizon, degrees), optionally cut by a section
    {'normal': [x, y, z], 'point_mm': [x, y, z]}: a PNG data URL, or None."""
    import math
    from mtstudio.harness import view_render
    try:
        scene = view_render.scene_of(built.get('wireframe') or {})
        scene['paths'] = []
        if solids and not section:
            scene['edges'] = edge_lines(solids)
        box = view_render.box_of(scene)
        if not scene['bodies'] or not box:
            return None
        a, e = math.radians(float(azimuth)), math.radians(max(-89.0, min(89.0, float(elevation))))
        direction = (math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e))
        camera = view_render.Camera(direction=direction, up=(0.0, 0.0, 1.0)).fit_box(box)
        cut = None
        if section:
            cut = {'normal': list(section.get('normal') or (0, 0, 1)), 'point_m': [v / 1000 for v in (section.get('point_mm') or (0, 0, 0))]}
        png, _, _ = view_render.render(scene, camera, width=size[0], height=size[1], paths=False, outlines=not section, section=cut)
        return 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
    except Exception:   # noqa: BLE001
        return None


# ------------------------------------------------------------------ ticks
def _row(name: str, stated, measured, ok: bool, note: str = '') -> dict:
    return {'name': name, 'stated': stated, 'measured': measured, 'ok': bool(ok), **({'note': note} if note else {})}


def _num(value) -> str:
    return f'{round(float(value), 2):g}'


def _inside(polygon: list, point: tuple) -> bool:
    x, y, inside = point[0], point[1], False
    for (x0, y0), (x1, y1) in zip(polygon, polygon[1:] + polygon[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _corners(profile: dict) -> list:
    """The outline's corners as (a, b); an arc counts by its end point (enough for an inside point)."""
    out = []
    for item in (profile or {}).get('outline') or []:
        point = item.get('to') if isinstance(item, dict) else item
        if isinstance(point, (list, tuple)) and len(point) == 2:
            out.append((float(point[0]), float(point[1])))
    return out


def _taken_away(point, later: list) -> bool:
    """Whether a later cut or hole removes `point`: the middle of a three-armed plate is where its centre hole goes (Problem 1.13,
    2026-12-11: "Inside plate: material vs empty" on a correct plate)."""
    for feature in later:
        if feature.get('kind') == 'hole':
            at, way = [float(v) for v in feature.get('at') or (0, 0, 0)], [float(v) for v in feature.get('direction') or (0, 0, 1)]
            norm = sum(c * c for c in way) ** 0.5 or 1.0
            way = [c / norm for c in way]
            gap = [p - a for p, a in zip(point, at)]
            along = sum(g * c for g, c in zip(gap, way))
            if sum((g - along * c) ** 2 for g, c in zip(gap, way)) ** 0.5 <= float(feature.get('diameter') or 0) / 2 + 0.5:
                return True
        elif feature.get('kind') == 'cut':
            axes = PLANE_AXES.get(feature.get('plane')) if isinstance(feature.get('plane'), str) else None
            corners = _corners(feature.get('profile') or {})
            if axes and len(corners) >= 3 and _inside(corners, (point[axes[0]], point[axes[1]])):
                depth = feature.get('depth')
                if feature.get('through') or not isinstance(depth, (list, tuple)) or len(depth) != 2                         or min(depth) - 0.5 <= point[axes[2]] <= max(depth) + 0.5:
                    return True
    return False


def inside_point(feature: dict, later: list | None = None):
    """A point (x, y, z) inside an extruded feature on a standard plane and not taken away by a `later` cut or hole, or None when it
    has none we can find."""
    axes = PLANE_AXES.get(feature.get('plane')) if isinstance(feature.get('plane'), str) else None
    depth = feature.get('depth')
    corners = _corners(feature.get('profile') or {})
    if not axes or not isinstance(depth, (list, tuple)) or len(depth) != 2 or len(corners) < 3:
        return None
    xs, ys = [c[0] for c in corners], [c[1] for c in corners]
    middle = (sum(xs) / len(xs), sum(ys) / len(ys))
    candidates = [middle]
    for a, b in corners:   # just inside each corner, towards the middle, then halfway from the middle to each corner (an arm, a lug)
        candidates.append((a + 0.5 * (1 if a < max(xs) else -1), b + 0.5 * (1 if b < max(ys) else -1)))
    candidates += [((a + middle[0]) / 2, (b + middle[1]) / 2) for a, b in corners]
    for a, b in candidates:
        if _inside(corners, (a, b)):
            point = [0.0, 0.0, 0.0]
            point[axes[0]], point[axes[1]], point[axes[2]] = a, b, (float(depth[0]) + float(depth[1])) / 2
            if not _taken_away(point, later or []):
                return tuple(point)
    return None


def ticks(spec: dict, measured: dict, solids: list | None = None) -> list[dict]:
    """Stated against built, one row per thing the spec states. `measured` is part_grade.measure's result (holes as a list)."""
    from mtstudio.harness import part_spec
    rows = []
    box = measured.get('box_mm') or []
    size = [box[i + 3] - box[i] for i in range(3)] if len(box) == 6 else []
    overall = spec.get('overall') or {}
    for index, axis in enumerate(AXIS_NAMES):
        if overall.get(axis) is not None and size:
            rows.append(_row(f'Overall {axis}', _num(overall[axis]), _num(size[index]), abs(float(overall[axis]) - size[index]) <= TOL))
    for view in spec.get('views') or []:
        axes = PLANE_AXES.get(str(view.get('axes') or '').upper())
        if not axes or not size or not part_spec.whole_view(view):   # a detail or section is not the part's size
            continue
        for key, index in (('width', axes[0]), ('height', axes[1])):
            if view.get(key) is not None:
                rows.append(_row(f'{str(view.get("name") or "view").capitalize()} view {key}', _num(view[key]), _num(size[index]),
                                 abs(float(view[key]) - size[index]) <= TOL))
    stated = (spec.get('stated') or {}).get('volume_mm3')
    if stated and measured.get('volume_mm3'):
        volume = float(measured['volume_mm3'])
        rows.append(_row('Volume (stated on the drawing)', f'{float(stated):.0f} mm³', f'{volume:.0f} mm³', abs(volume - float(stated)) <= max(part_spec.VOLUME_TOLERANCE * float(stated), 1.0),
                         f'{100 * (volume - float(stated)) / float(stated):+.1f} %'))
    holes = list(measured.get('holes') or []) if isinstance(measured.get('holes'), list) else []
    for feature in spec.get('features') or []:
        if feature.get('kind') != 'hole':
            continue
        at, way, diameter = feature.get('at') or [0, 0, 0], feature.get('direction') or [0, 0, 1], float(feature.get('diameter') or 0)
        found = None
        for hole in holes:
            d = hole.get('axis') or (0, 0, 1)
            parallel = abs(abs(sum(a * b for a, b in zip(d, way))) - (sum(c * c for c in way) ** 0.5)) < 1e-3
            if not parallel or abs(float(hole.get('diameter_mm') or 0) - diameter) > 0.05:
                continue
            foot = hole.get('at_mm') or (0, 0, 0)   # the axis point nearest the origin: compare across the axis only
            gap = [float(at[i]) - float(foot[i]) for i in range(3)]
            along = sum(g * c for g, c in zip(gap, d))
            off = sum((g - along * c) ** 2 for g, c in zip(gap, d)) ** 0.5
            if off <= TOL:
                found = hole
                break
        axis = AXIS_NAMES[max(range(3), key=lambda i: abs(way[i]))]
        place = ', '.join(_num(value) for value in at)
        rows.append(_row(' '.join(part for part in ('Hole', '' if str(feature.get('id') or '').lower() == 'hole' else str(feature.get('id') or ''), f'Ø{_num(diameter)} along {axis}') if part), f'at {place}',
                         'found' if found else 'not found', found is not None))
    if solids:
        from mtstudio.harness import part_tools
        features = list(spec.get('features') or [])
        for at, feature in enumerate(features):
            if feature.get('kind') not in ('add', 'cut'):
                continue
            point = inside_point(feature, features[at + 1:] if feature.get('kind') == 'add' else [])
            if point is None:
                continue
            state = part_tools.probe_points(solids, [list(point)])[0]['is']
            want = 'material' if feature.get('kind') == 'add' else 'empty'
            if feature.get('kind') == 'add' and state == 'on a face':
                state = 'material'
            rows.append(_row(f'Inside {feature.get("id") or feature.get("kind")}', want, state, state == want,
                             'at ' + ', '.join(_num(v) for v in point)))
    return rows


# ------------------------------------------------------------------ choices
def choices(spec: dict) -> list[dict]:
    """Questions with choices for what the spec placed by assumption: an added extrusion after the first that spans only part of the
    part's extent along its depth axis. Each choice is a depth range the answer puts into the spec."""
    overall = spec.get('overall') or {}
    out = []
    for index, feature in enumerate(spec.get('features') or []):
        if index == 0 or feature.get('kind') != 'add' or not isinstance(feature.get('plane'), str):
            continue
        axes = PLANE_AXES.get(feature['plane'])
        depth = feature.get('depth')
        if not axes or not isinstance(depth, (list, tuple)) or len(depth) != 2:
            continue
        axis = axes[2]
        full = overall.get(AXIS_NAMES[axis])
        low, high = sorted(float(v) for v in depth)
        span = high - low
        if not full or span >= float(full) - TOL or span <= 0:
            continue
        full = float(full)
        near, far = SIDE_WORDS[axis]
        options = [{'id': 'near', 'label': f'At the {near} ({AXIS_NAMES[axis]} 0 to {_num(span)})', 'depth': [0.0, span]},
                   {'id': 'far', 'label': f'At the {far} ({AXIS_NAMES[axis]} {_num(full - span)} to {_num(full)})', 'depth': [full - span, full]},
                   {'id': 'middle', 'label': f'In the middle ({AXIS_NAMES[axis]} {_num((full - span) / 2)} to {_num((full + span) / 2)})',
                    'depth': [(full - span) / 2, (full + span) / 2]}]
        current = next((option['id'] for option in options if abs(option['depth'][0] - low) <= TOL), 'other')
        name = feature.get('id') or f'feature {index + 1}'
        out.append({'id': f'place:{name}', 'feature': name,
                    'question': f'The {name} is {_num(span)} mm deep and the part is {_num(full)} mm along {AXIS_NAMES[axis]}. '
                                f'Where does it sit? Look at the top or side view, or the 3D view on the drawing.',
                    'options': options, 'current': current})
    return out


def apply_choices(spec: dict, answers: dict) -> dict:
    """The spec with each answered placement put in; answers is {question id: option id}."""
    out = copy.deepcopy(spec)
    asked = {row['id']: row for row in choices(spec)}
    for key, option_id in (answers or {}).items():
        row = asked.get(key)
        option = next((o for o in (row or {}).get('options', []) if o['id'] == option_id), None)
        if not option:
            continue
        for feature in out.get('features') or []:
            if (feature.get('id') or '') == row['feature']:
                feature['depth'] = list(option['depth'])
                out.setdefault('assumptions', []).append(f'{row["feature"]} placed {option["label"]}, as the person chose in the Chat')
    return out


def _asks(questions: list) -> list:
    """The reader's questions as the Chat asks any: at most three, none asking back a size it chose ("Is lower section height 33 mm?" is
    an assumption the person can change, not a question; the clevis card asked six, two of them so)."""
    from mtstudio.studio.chat import guided
    return guided.asks(questions)


def review(root, source_path: str, source: str, spec: dict) -> dict:
    """Pictures, ticks and choices for a built spec: what the drawing card shows. The part is built once for all three."""
    from mtstudio.harness import part_grade
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    out = {'pictures': {}, 'ticks': [], 'choices': choices(spec), 'questions': _asks([str(q) for q in ((spec.get('check') or {}).get('questions') or spec.get('questions') or [])]),   # its own and its unsure sizes
           'assumptions': [str(a) for a in (spec.get('assumptions') or [])][:6]}
    try:
        built = evaluate_library_workspace(Path(root), {'source_path': source_path, 'source': source})
        shapes = part_grade._output_shapes(built)
        measured, solids = part_grade._measure_shapes(shapes, built), part_grade._solids(shapes)
    except Exception as error:   # noqa: BLE001
        return {**out, 'error': f'The part did not build for the comparison: {error}'[:300]}
    done = {**out, 'pictures': pictures(built, solids), 'ticks': ticks(spec, measured, solids), 'validation': validation(spec, solids)}
    return {**done, 'verdict': verdict(done, spec)}


def verdict(review: dict, spec: dict) -> dict:
    """One answer for the card: does the part match the drawing? It gathers every check, so one lenient check can no longer show a
    green tick over another's failures (the clevis, 2026-12-11: "5 of 5 dimensions match" in green while 6 of 10 stated sizes failed
    and the spec check said three dimensions were not on the part; the 5 were the only ones measured). The view look adds its findings
    when it ran (chat/agent.py puts them in after). -> {ok, reasons, unchecked}."""
    reasons = []
    wrong = [row for row in review.get('ticks') or [] if not row.get('ok')]
    if wrong:
        reasons.append(f"{len(wrong)} of {len(review['ticks'])} stated sizes differ: " + ', '.join(f"{row['name']} {row['stated']} vs {row['measured']}" for row in wrong[:4]))
    checked = review.get('validation') or {}
    if checked.get('mismatches'):
        many = len(checked['mismatches'])
        reasons.append(f"{many} dimension{'s' if many > 1 else ''} differ{'' if many > 1 else 's'}: " + '; '.join(
            f"{row.get('name')}: drawing {row.get('expected')}, part {row.get('measured')}" for row in checked['mismatches'][:4]))
    missing = [text for text in ((spec.get('check') or {}).get('issues') or []) if 'is not on the part' in text]
    if missing:
        reasons.append(f"{len(missing)} dimension{'s are' if len(missing) > 1 else ' is'} not on the part: " + ', '.join(text.split(' (')[0].replace('Dimension ', '') for text in missing[:6]))
    other = [text for text in ((spec.get('check') or {}).get('issues') or []) if 'is not on the part' not in text]
    if other:
        reasons.append(f'{len(other)} other problems in the reading: ' + other[0][:160])
    unchecked = len(checked.get('unchecked') or [])
    return {'ok': not reasons, 'reasons': reasons, 'unchecked': unchecked}


def validation(spec: dict, solids: list) -> dict:
    """The built part against the drawing's spec dimension by dimension (harness/validator.against_spec: no model, well under a
    second): what the card's "N of M dimensions match" and the reply's plain word on a mismatch come from."""
    from mtstudio.harness import validator
    try:
        return validator.against_spec(spec, solids=solids)
    except Exception as error:   # noqa: BLE001  (the card still shows the pictures and ticks)
        return {'verdict': 'unknown', 'matched': 0, 'total': 0, 'rows': [], 'mismatches': [], 'unchecked': [], 'problems': [],
                'summary': f'The dimension check could not run: {type(error).__name__}: {error}'[:300]}
