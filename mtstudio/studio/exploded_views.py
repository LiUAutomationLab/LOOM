"""Named exploded views of an assembly, kept apart from what is built (gap audit 2026-12-13, AS-140 to AS-142).

The descriptor holds one JSON text for each view: `explodedViews ["{\\"name\\": \\"Service\\", ...}", ...]`:
    {name, trails: true, steps: [{parts: [component names], move: [x, y, z] mm, turn: degrees, axis: [x, y, z], trail: true}]}
The steps open in order; a part in two steps makes both moves. A turn is about the middle of the step's parts. A copy of a pattern is named
`pattern#2` (its second copy); `pattern` alone means every copy.
Only the 3D view reads them (ui/src/explodedViews.js): the build, the checks, the mass and the exports never do.
The older ExplodeSolid steps are features of the model; `explode.take_out` turns them into a view."""
from __future__ import annotations

import json
import math
import re

KEY = 'explodedViews'
MAX_VIEWS, MAX_STEPS, MAX_PARTS, REACH = 40, 400, 500, 1e6      # REACH: 1 km in mm
PART = re.compile(r'[A-Za-z_]\w*(?:#[1-9]\d{0,4})?')
EXPLODE = re.compile(r'(?:^|\.)ExplodeSolids?$')


def _numbers(value, what: str, count: int = 3) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != count:
        raise ValueError(f'{what} is {count} numbers')
    try:
        row = [round(float(v), 6) for v in value]
    except (TypeError, ValueError):
        raise ValueError(f'{what} is {count} numbers') from None
    if not all(math.isfinite(v) and abs(v) <= REACH for v in row):
        raise ValueError(f'{what} is out of range')
    return [int(v) if v == int(v) else v for v in row]


def clean_view(raw) -> dict:
    """A view as it is kept; raises with what is wrong."""
    if not isinstance(raw, dict):
        raise ValueError('An exploded view is {name, steps}')
    name = ' '.join(str(raw.get('name') or '').split())
    if not name or len(name) > 60 or re.search(r'[\x00-\x1f"\\]', name):
        raise ValueError('Give the exploded view a name of 1 to 60 characters, without quotes')
    if not isinstance(raw.get('steps') or [], list) or len(raw.get('steps') or []) > MAX_STEPS:
        raise ValueError(f'steps is a list of at most {MAX_STEPS} steps')
    steps = []
    for number, step in enumerate(raw.get('steps') or [], 1):
        if not isinstance(step, dict):
            raise ValueError(f'Step {number} is {{parts, move}}')
        parts = step.get('parts')
        parts = list(dict.fromkeys(str(part).strip() for part in parts)) if isinstance(parts, list) else []
        if not parts or len(parts) > MAX_PARTS or any(not PART.fullmatch(part) for part in parts):
            raise ValueError(f'Step {number} needs parts: the names of the components it moves')
        row = {'parts': parts, 'move': _numbers(step.get('move') or [0, 0, 0], f'Step {number}: move')}
        turn = _numbers([step.get('turn') or 0], f'Step {number}: turn', 1)[0]
        if turn:
            axis = _numbers(step.get('axis') or [0, 0, 1], f'Step {number}: axis')
            if not any(axis):
                raise ValueError(f'Step {number}: the axis it turns about has no length')
            row.update(turn=turn, axis=axis)
        if step.get('trail') is False:
            row['trail'] = False
        steps.append(row)
    return {'name': name, 'trails': raw.get('trails') is not False, 'steps': steps}


def views_of(source: str) -> list[dict]:
    """The exploded views of a text, a damaged one left out."""
    if KEY not in source:
        return []
    from mtstudio.studio.studio_document import STRING, _read_block, _unquote
    try:
        expression = _read_block(source, 'descriptor').get(KEY) or ''
    except ValueError:
        return []
    views = []
    for text in STRING.findall(expression):
        try:
            views.append(clean_view(json.loads(_unquote(text))))
        except ValueError:
            continue
    return views


def _write(source: str, views: list[dict]) -> str:
    from mtstudio.studio.studio_document import _store
    return _store(source, KEY, [json.dumps(view, separators=(',', ':'), ensure_ascii=False) for view in views])


def _find(views, name) -> int:
    wanted = ' '.join(str(name or '').split())
    at = next((i for i, view in enumerate(views) if view['name'] == wanted), None)
    if at is None:
        raise ValueError(f"No exploded view called '{wanted}'" + (f'. There is: {", ".join(view["name"] for view in views)}' if views else ''))
    return at


def free_view_name(views, wanted: str) -> str:
    taken, name, count = {view['name'] for view in views}, wanted, 1
    while name in taken:
        count += 1
        name = f'{wanted} {count}'
    return name


def save(root, source: str, params: dict) -> tuple[str, str, dict]:
    """explode.save: add an exploded view, or write the one of that name again (`was`: its name before, to rename it in the same go)."""
    from mtstudio.studio.studio_commands import list_modules
    view, views = clean_view(params.get('view')), views_of(source)
    known = {row['name'] for row in list_modules(source)}
    strange = [part for step in view['steps'] for part in step['parts'] if part.split('#')[0] not in known]
    if strange:
        raise ValueError(f"No component called '{strange[0]}'")
    was = ' '.join(str(params.get('was') or view['name']).split())
    at = next((i for i, row in enumerate(views) if row['name'] == was), None)
    if at is None and params.get('was'):
        raise ValueError(f"No exploded view called '{was}'")
    if any(row['name'] == view['name'] and i != at for i, row in enumerate(views)):
        raise ValueError(f"There is an exploded view called {view['name']} already")
    if at is None:
        if len(views) >= MAX_VIEWS:
            raise ValueError(f'A file keeps at most {MAX_VIEWS} exploded views')
        views.append(view)
    else:
        views[at] = view
    return _write(source, views), f"Saved the exploded view {view['name']}", {'view': view}


def delete(root, source: str, params: dict) -> tuple[str, str, dict]:
    views = views_of(source)
    gone = views.pop(_find(views, params.get('name')))
    return _write(source, views), f"Deleted the exploded view {gone['name']}", {}


def part_behind(modules: dict, expression) -> str | None:
    """The component an expression such as `jointed.solid` gives: followed back through mates, joints and explode steps to the part they place."""
    from mtstudio.studio.assembly_mates import is_mate
    seen = set()
    found = re.match(r'\s*([A-Za-z_]\w*)\s*\.', str(expression or ''))
    while found and found[1] in modules and found[1] not in seen:
        seen.add(found[1])
        module = modules[found[1]]
        if not (is_mate(module) or EXPLODE.search(module['class'])):
            return found[1]
        found = re.match(r'\s*([A-Za-z_]\w*)\s*\.', str((module.get('bindings') or {}).get('solid') or (module.get('bindings') or {}).get('solids') or '').lstrip(' ['))
    return None


def _value(text, scale: dict, default: float = 0.0) -> float:
    found = re.fullmatch(r'\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*([a-z]*)\s*', str(text if text is not None else default))
    if not found or found[2] not in scale:
        raise ValueError(str(text))
    return float(found[1]) * scale[found[2]]


LENGTHS, ANGLES = {'': 1000.0, 'm': 1000.0, 'mm': 1.0, 'cm': 10.0}, {'': 180 / math.pi, 'deg': 1.0, 'rad': 180 / math.pi}


def take_out(root, source: str, params: dict) -> tuple[str, str, dict]:
    """explode.take_out: the ExplodeSolid steps built into the model become a view (`name`), and leave the model, so it is built together again.
    A step that cannot be read (a list of parts, a factor away from a point) is refused, with its name: nothing changes."""
    from mtstudio.studio import studio_commands as sc
    modules = {row['name']: row for row in sc.list_modules(source)}
    steps = [row for row in modules.values() if EXPLODE.search(row['class'])]
    if not steps:
        raise ValueError('The model has no exploded steps built into it')
    read = []
    for index, row in enumerate(steps):
        b = row.get('bindings') or {}
        part = part_behind(modules, b.get('solid'))
        if row['class'].endswith('ExplodeSolids') or str(b.get('direction') or '').strip('" ') != 'vector' or not part:
            raise ValueError(f"{row['name']} moves away from a point, not along a direction, so it cannot become a step. Delete it in the model and add the step here.")
        try:
            way = [_value(b.get(key), {'': 1.0}) for key in ('dx', 'dy', 'dz')]
            far, turn = _value(b.get('distance'), LENGTHS), _value(b.get('turn'), ANGLES)
            axis = [_value(b.get(key), {'': 1.0}, default) for key, default in (('turnNx', 0.0), ('turnNy', 0.0), ('turnNz', 1.0))]
            order = _value(b.get('step'), {'': 1.0})
        except ValueError as error:
            raise ValueError(f"{row['name']} has a value that is not a plain number ({error}), so it cannot become a step") from None
        size = math.hypot(*way) or 1.0
        read.append((order if order >= 1 else math.inf, index, {'parts': [part], 'move': [far * v / size for v in way], 'turn': turn, 'axis': axis}))
    views = views_of(source)
    view = clean_view({'name': params.get('name') or free_view_name(views, 'Exploded'), 'steps': [step for _, _, step in sorted(read, key=lambda row: row[:2])]})
    if any(row['name'] == view['name'] for row in views):
        raise ValueError(f"There is an exploded view called {view['name']} already")
    changed = source
    trails = [row for row in modules.values() if row['class'].endswith('ExplodeTrail')
              and any(re.search(rf"\b{step['name']}\b", str(text)) for step in steps for text in (row.get('bindings') or {}).values())]
    for row in trails:      # the line of a step that goes: the view draws its own
        changed = sc.delete_module(root, changed, {'name': row['name']})[0]
    for row in reversed(steps):      # what read the moved part reads the part itself again
        changed = re.sub(rf"(?<![\w.]){row['name']}\.solid\b(?!\s*=[^=])|(?:(?<=\bsteps\.)|(?<=\balgorithm\.)){row['name']}\.solid\b", lambda _: row['bindings']['solid'].strip(), changed)
        changed = sc.delete_module(root, changed, {'name': row['name']})[0]
    return _write(changed, [*views, view]), f"{len(steps)} exploded step{'s' if len(steps) != 1 else ''} left the model and became the view {view['name']}", {'view': view}


def rename_part(expression_views: list[dict], old: str, new: str) -> bool:
    """A renamed component keeps its steps; whether anything changed."""
    changed = False
    for view in expression_views:
        for step in view['steps']:
            parts = [new + part[len(old):] if part.split('#')[0] == old else part for part in step['parts']]
            changed, step['parts'] = changed or parts != step['parts'], parts
    return changed
