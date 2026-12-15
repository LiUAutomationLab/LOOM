"""Assemble > Arrange and Check: the commands that read or change an assembly through its joint parameters (work package P4).

The MT file is the one source of truth. A joint is posed by a parameter of the model (a mate or joint reads `inputs.crank`), so:

- a position is a JointPosition module in the file: Capture position writes the current values of the joint parameters into one, Revert position sets the
  parameters back to what it holds (one parameter.set, one undo step);
- Reach point changes the joint parameters (damped least squares over rebuilds) until an exposed point output of the model reaches a target, and writes the
  values it found into the file;
- Motion study and Motion trace only read: they rebuild the model at each value of a joint parameter and say what holds, which parts touch or run into
  each other at each frame (contact during motion: exact shapes, BRepExtrema_ShapeProximity first), and where a point goes. Motion trace can also write
  the path it measured into the file as a MotionTrace curve;
- a contact set is a ContactSet module: list, enable, disable and enable all edit its `enabled` input.

Read commands take the request payload (source, source_path, params); edit commands are (root, source, params) like every studio command, and get
`source_path` in params from run_command.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from mtstudio.language.mt_names import mt_name, name_part

JOINT_CLASS = re.compile(r'Mate|(?:Revolute|Slider|Cylindrical|Ball|Planar|PinSlot|Screw|Origin|AsBuilt|Rotate)Joint|ExplodeSolid|GearCoupling|RackPinion|CamFollower|MotionLink|Constrain|Component$')
NUMBER = re.compile(r'^\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*([A-Za-z]*)\s*$')
LENGTH_IN_M = {'m': 1.0, 'cm': 0.01, 'mm': 0.001, 'um': 1e-6, 'in': 0.0254, 'ft': 0.3048}
ANGLE_IN_RAD = {'deg': math.pi / 180, 'rad': 1.0}
MAX_FRAMES = 61


def _sc():
    from mtstudio.studio import studio_commands
    return studio_commands


# ---------------------------------------------------------------- joint parameters
def joint_parameters(source: str) -> list[dict]:
    """Parameters of the model that a joint, coupling or mate reads (directly), with their literal value and unit: [{name, type, default, value, unit}]."""
    sc = _sc()
    classes = {row['name']: row['class'] or '' for row in sc.list_modules(source)}
    found = []
    bound = {row['name']: row.get('bindings') or {} for row in sc.list_modules(source)}
    # a flexible sub-assembly's joint, lifted into this model as <component>_<parameter> (studio component.flexible, audit AS-014)
    lifted = lambda name, user: name.startswith(user + '_') and str(bound.get(user, {}).get(name[len(user) + 1:], '')).strip() == f'inputs.{name}'
    for row in sc.list_parameters(source):
        if not any(JOINT_CLASS.search(classes.get(user, '')) or lifted(row['name'], user) for user in row['users']):
            continue
        literal = NUMBER.match(row['default'] or '')
        found.append({'name': row['name'], 'type': row['type'], 'default': row['default'], 'value': float(literal[1]) if literal else None,
                      'unit': literal[2] if literal else '', 'users': row['users']})
    return found


def _value_text(value: float, unit: str) -> str:
    return f'{float(value):.10g}' + (f' {unit}' if unit else '')


# ---------------------------------------------------------------- positions
_SHIFT = {'dx', 'dy', 'dz'}
_PLACEMENT = {
    'TranslateSolid': _SHIFT, 'RotateSolid': {'axis', 'angle', 'axisSolid', 'axisAt'}, 'PlaceSolid': _SHIFT | {'axis', 'angle', 'space', 'moveGrounded'},
    'PlaceSolids': _SHIFT | {'angle', 'matrix'}, 'PlaceByMatrix': _SHIFT | {f'm{i}{j}' for i in range(1, 4) for j in range(1, 4)},
    'MoveCopy': _SHIFT | {'axis', 'angle', 'about', 'pivot', 'aboutSolid', 'aboutAt', 'matrix'},
    # where a joint stands and where a mate solves from: what dragging a part writes, so a pose of a linkage can be kept and gone back to (2026-12-14)
    'Geometry.Joints.MateSet': {'starts'}, 'Geometry.Joints.Constrain': {'start'},
    **{f'Geometry.Joints.{name}': {'angle'} for name in ('RevoluteJoint', 'RotateJoint', 'ScrewJoint')}, 'Geometry.Joints.SliderJoint': {'offset'},
    **{f'Geometry.Joints.{name}': {'angle', 'offset'} for name in ('CylindricalJoint', 'PinSlotJoint', 'MateSolid', 'MateSolids', 'AsBuiltJoint', 'OriginJoint')},
    'Geometry.Joints.PlanarJoint': {'angle', 'offsetX', 'offsetY'},
    'place': {'placeDx', 'placeDy', 'placeDz', 'placeAngle'},   # a part placed by its own bindings (mtstudio/language/mt_place.py, audit AS-014)
}


def placements(source):
    result, rows = {}, _sc().list_modules(source)
    on_lines = {str(module['bindings'].get('solid') or '').split('.')[0] for module in rows if module.get('mate_line')}      # solved from where they are placed
    for module in rows:
        kind = module['class'].removeprefix('Geometry.Operations.')
        if kind in _PLACEMENT and kind != 'place' and not module.get('made_for'):
            result[module['name']] = {'kind': kind, 'bindings': {k: v for k, v in module['bindings'].items() if k in _PLACEMENT[kind]}}
        elif any(k in _PLACEMENT['place'] for k in module['bindings']):
            result[module['name']] = {'kind': 'place', 'bindings': {k: v for k, v in module['bindings'].items() if k in _PLACEMENT['place']}}
        elif module['name'] in on_lines:
            result[module['name']] = {'kind': 'place', 'bindings': {}}
    return result


def _string_list(text: str | None) -> list[str]:
    return [m.group(1).replace('\\"', '"') for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', text or '')]


def _string(text: str | None) -> str:
    items = _string_list(text)
    return items[0] if items else ''


def positions(source: str) -> list[dict]:
    """Every JointPosition module: {module, name, values: {parameter: expression}, changes: what Revert would change now}."""
    sc = _sc()
    now = {row['name']: (row['default'] or '').strip() for row in sc.list_parameters(source)}
    placed = placements(source)
    rows = []
    for module in sc.list_modules(source):
        if not (module['class'] or '').endswith('Joints.JointPosition'):
            continue
        values = {}
        for line in _string_list(module['bindings'].get('values')):
            name, _, expression = line.partition('=')
            values[name.strip()] = expression.strip()
        changes = {name: value for name, value in values.items() if name in now and now[name] != value}
        missing = sorted(set(values) - set(now))
        moves = {}
        for encoded in json.loads(module['bindings'].get('placements') or '[]'):
            name, kind, saved = json.loads(encoded)
            if name not in placed or placed[name]['kind'] != kind:
                missing.append(name)
                continue
            current = placed[name]['bindings']
            delta = {k: saved.get(k) for k in _PLACEMENT[kind] if current.get(k) != saved.get(k)}
            if delta:
                moves[name] = delta
        rows.append({'module': module['name'], 'name': _string(module['bindings'].get('name')) or 'Home', 'values': values, 'changes': changes,
                     'moves': moves, 'missing': missing})
    return rows


def _quoted(text: str) -> str:
    return '"' + str(text).replace('\\', '\\\\').replace('"', '\\"') + '"'


def capture_position(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Store the current values of the joint parameters (or of `parameters`) as the named position: a JointPosition module, new or updated."""
    sc = _sc()
    name = str(params.get('name') or '').strip()
    if not name:
        raise ValueError('Give the position a name, for example Home')
    wanted = params.get('parameters')
    rows = {row['name']: row for row in sc.list_parameters(source)}
    names = list(wanted) if wanted else [row['name'] for row in joint_parameters(source)]
    placed = {} if wanted else placements(source)
    if placed:
        referenced = {ref for move in placed.values() for expr in move['bindings'].values() for ref in re.findall(r'\binputs\.(\w+)', expr)}
        names += sorted((referenced & rows.keys()) - set(names))
    if not names and not placed:
        raise ValueError('This model has no joint parameters or manually placed parts to capture')
    unknown = [n for n in names if n not in rows]
    if unknown:
        raise ValueError(f"No parameter named {unknown[0]!r}")
    values = '[' + ', '.join(_quoted(f"{n} = {rows[n]['default']}") for n in names) + ']'
    bindings = {'values': values, 'placements': json.dumps([json.dumps([n, move['kind'], move['bindings']]) for n, move in placed.items()])}
    existing = next((row for row in positions(source) if row['name'] == name), None)
    if existing:
        changed, _, _ = sc.edit_module(root, source, {'name': existing['module'], 'bindings': bindings})
        return changed, f'Updated position {name}', {'module': existing['module'], 'values': {n: rows[n]['default'] for n in names}}
    module = 'position_' + (name_part(name).lower() or 'pose')
    changed, _, extra = sc.insert_module(root, source, {'class': 'Geometry.Joints.JointPosition', 'name': module, 'bindings': {'name': _quoted(name), **bindings}})
    return changed, f'Captured position {name}', {**extra, 'values': {n: rows[n]['default'] for n in names}}


def revert_position(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Set the joint parameters back to a captured position (by its name or its module)."""
    sc = _sc()
    key = str(params.get('name') or params.get('module') or '').strip()
    row = next((r for r in positions(source) if key in (r['name'], r['module'])), None)
    if row is None:
        known = ', '.join(r['name'] for r in positions(source)) or 'none yet (Capture position makes one)'
        raise ValueError(f"No position called {key!r}. Positions: {known}")
    if row['missing']:
        raise ValueError(f"Position {row['name']} sets {', '.join(row['missing'])}, which the model no longer has")
    if not row['changes'] and not row['moves']:
        return source, f"Already at position {row['name']}", {'changes': {}}
    changed = source
    if row['changes']:
        changed, _, _ = sc.set_parameters(root, changed, {'values': row['changes']})
    for name, bindings in row['moves'].items():
        changed, _, _ = sc.edit_module(root, changed, {'name': name, 'bindings': bindings})
    return changed, f"Reverted to position {row['name']}", {'changes': row['changes'], 'moves': row['moves']}


# ---------------------------------------------------------------- contact sets
def contact_sets(source: str) -> list[dict]:
    rows = []
    for module in _sc().list_modules(source):
        if (module['class'] or '').endswith('Joints.ContactSet'):
            enabled = (module['bindings'].get('enabled') or 'true').strip() != 'false'
            rows.append({'module': module['name'], 'name': _string(module['bindings'].get('name')) or 'Contact set', 'enabled': enabled,
                         'parts': 1 + len([p for p in re.split(r',', (module['bindings'].get('solids') or '').strip('[] ')) if p.strip()])})
    return rows


def set_contact(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Enable or disable one contact set (`name`: its module or its name), or every one (`all`: true)."""
    sc = _sc()
    enabled = bool(params.get('enabled', True))
    sets = contact_sets(source)
    if not sets:
        raise ValueError('This model has no contact sets: add one with Assemble > Check > New contact set')
    chosen = sets if params.get('all') else [r for r in sets if str(params.get('name') or '') in (r['module'], r['name'])]
    if not chosen:
        raise ValueError(f"No contact set called {params.get('name')!r}. Contact sets: {', '.join(r['name'] for r in sets)}")
    for row in chosen:
        if row['enabled'] != enabled:
            source, _, _ = sc.edit_module(root, source, {'name': row['module'], 'bindings': {'enabled': 'true' if enabled else 'false'}})
    what = 'every contact set' if params.get('all') else chosen[0]['name']
    return source, f"{'Enabled' if enabled else 'Disabled'} {what}", {}


# ---------------------------------------------------------------- building the model at joint values
def _build(root: Path, source_path: str, source: str, values: dict[str, str] | None = None) -> dict:
    """The model built with these parameter expressions ({name: '30 deg'}): {ok, error, meshes, points: {output name: [x, y, z]}}."""
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    sc = _sc()
    trial = source
    for name, text in (values or {}).items():
        trial = sc._declare(trial, name, '', text)
    try:
        result = evaluate_library_workspace(root, {'source_path': source_path, 'source': trial, 'parameter_values': {}})
    except ValueError as error:
        return {'ok': False, 'error': str(error)[:400], 'meshes': [], 'points': {}}
    wireframe = result.get('wireframe') or {}
    points = {}
    for row in wireframe.get('points') or []:
        found = re.match(r'geometry_mt_outputs\.(\w+)', str(row.get('id') or ''))
        if found and found[1] not in points:
            points[found[1]] = list(row['coordinates'])
    warnings = result.get('warnings') or []
    return {'ok': not warnings, 'error': '; '.join(warnings)[:400], 'meshes': wireframe.get('meshes') or [], 'points': points}


def _frames(source: str, params: dict) -> tuple[dict, list[float]]:
    rows = {row['name']: row for row in joint_parameters(source)}
    others = {row['name']: row for row in _sc().list_parameters(source)}
    name = params.get('parameter') or (next(iter(rows)) if rows else None)
    if not name:
        raise ValueError('This model has no joint parameters to drive: bind a joint angle or offset to a parameter first')
    if name not in rows:
        if name not in others:
            raise ValueError(f'No parameter named {name!r}')
        literal = NUMBER.match(others[name]['default'] or '')
        if not literal:
            raise ValueError(f'{name} is not a plain value ({others[name]["default"]}): give it a number with a unit to drive it')
        rows[name] = {'name': name, 'value': float(literal[1]), 'unit': literal[2]}
    row = rows[name]
    if row['value'] is None:
        raise ValueError(f'{name} is not a plain value: give it a number with a unit to drive it')
    low, high = float(params.get('from', row['value'])), float(params.get('to', row['value']))
    steps = int(params.get('steps', 13))
    if not 2 <= steps <= MAX_FRAMES:
        raise ValueError(f'steps must be between 2 and {MAX_FRAMES}')
    if params.get('keys'):
        from bisect import bisect_left
        anchors = {}
        for key in params['keys']:
            step, value = key['step'], float(key['value'])
            if type(step) is not int or not 1 <= step <= steps or step in anchors or not math.isfinite(value):
                raise ValueError(f'Each key needs a unique step from 1 to {steps} and a finite joint value')
            anchors[step] = value
        ordered = sorted(anchors)
        values = []
        for step in range(1, steps + 1):
            index = bisect_left(ordered, step)
            a, b = ordered[max(0, index - 1)], ordered[min(index, len(ordered) - 1)]
            values.append(anchors[a] if a == b else anchors[a] + (anchors[b] - anchors[a]) * (step - a) / (b - a))
        return row, values
    return row, [low + (high - low) * i / (steps - 1) for i in range(steps)]


def _interpolate(keys: list, steps: int, what: str) -> list[float]:
    """The value at each step 1..steps through the keys [{step, value}]: straight between keys, held before the first and after the last."""
    from bisect import bisect_left
    anchors = {}
    for key in keys:
        step, value = key.get('step'), float(key.get('value'))
        if type(step) is not int or not 1 <= step <= steps or step in anchors or not math.isfinite(value):
            raise ValueError(f'{what}: each key needs a unique step from 1 to {steps} and a finite joint value')
        anchors[step] = value
    if not anchors:
        raise ValueError(f'{what}: give at least one key')
    ordered, values = sorted(anchors), []
    for step in range(1, steps + 1):
        index = bisect_left(ordered, step)
        a, b = ordered[max(0, index - 1)], ordered[min(index, len(ordered) - 1)]
        values.append(anchors[a] if a == b else anchors[a] + (anchors[b] - anchors[a]) * (step - a) / (b - a))
    return values


def _timeline(source: str, params: dict) -> tuple[list[dict], list[dict]]:
    """A multi-joint timeline (audit AS-027 round 3): tracks [{parameter, keys: [{step, value}]}] over `steps` frames, each joint parameter
    keyed on its own, the ones without a track held where they are. (rows of the tracked parameters, [{name: value} per frame])."""
    steps = int(params.get('steps', 13))
    if not 2 <= steps <= MAX_FRAMES:
        raise ValueError(f'steps must be between 2 and {MAX_FRAMES}')
    rows, columns = [], []
    for track in params['tracks']:
        row, _ = _frames(source, {'parameter': track.get('parameter'), 'steps': steps})
        if any(known['name'] == row['name'] for known in rows):
            raise ValueError(f'{row["name"]} has two tracks: one track per joint')
        rows.append(row)
        columns.append(_interpolate(track.get('keys') or [], steps, row['name']))
    return rows, [{row['name']: column[i] for row, column in zip(rows, columns)} for i in range(steps)]


def _parts(meshes: list[dict], only: list[str] | None = None, drawn: list[dict] | None = None):
    """[(label, shape)] for the contact check. With `drawn` (the meshes of the model as drawn now) also each part's move from there, for
    contacts(moves=...): a 3 x 4 rigid move, or 'changed' when the part is not the drawn part moved rigidly. Returns (parts, moves) then."""
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.motion.viewport import rigid_fit
    before = {str(mesh.get('id')): mesh for mesh in drawn or []}
    parts, moves = [], []
    for mesh in meshes:
        label = str(mesh.get('label') or mesh.get('id'))
        if only and label not in only and str(mesh.get('id')) not in only:
            continue
        if mesh.get('build'):
            try:
                parts.append((label, build_shape(mesh['build'])))
            except Exception:
                continue
            if drawn is not None:
                first = before.get(str(mesh.get('id')))
                fit = rigid_fit(first.get('vertices') or [], mesh.get('vertices') or []) if first else None
                moves.append(fit if fit is not None else 'changed')
    return (parts, moves) if drawn is not None else parts


def check_contact(root: Path, payload: dict) -> dict:
    """Contact at the pose the model is in now: every pair of parts that touch or overlap (Assemble > Check > Check contact)."""
    from mtstudio.kernel.geometry_contact import contacts
    params = payload.get('params') or {}
    built = _build(root, payload['source_path'], payload['source'])
    if not built['ok']:
        return {'ok': False, 'error': built['error'], 'contacts': [], 'gap': None}
    found, gap = contacts(_parts(built['meshes'], params.get('parts')), float(params.get('clearance', 0.0)))
    return {'ok': True, 'contacts': found, 'gap': gap, 'parts': len(built['meshes'])}


def stop_reason(error) -> str:
    """Why a frame did not build, as a status word (audit AS-028): 'contact' when an enabled contact set stopped it (geometry_contact.contact_set),
    'limit' when a joint stop did (geometry_assembly._within), else 'error' (the build failed for another reason)."""
    text = str(error or '')
    if 'Contact set ' in text and ' runs into ' in text:
        return 'contact'
    if 'is outside its limits' in text:
        return 'limit'
    return 'error'


def motion_study(root: Path, payload: dict) -> dict:
    """Drive one joint parameter from `from` to `to` in `steps` frames and rebuild at each: whether it builds (a joint limit or an enabled contact set stops
    it, with the reason), and, with contacts (default true), the pairs of parts that touch or run into each other at that frame and the smallest gap.
    With poses (default true) each frame also has `poses`: {mesh id: 3 x 4 rigid move from the model as drawn now}, for scrubbing the study in the 3D view."""
    from mtstudio.kernel.geometry_contact import contacts
    params = payload.get('params') or {}
    if params.get('tracks'):        # several joints, each keyed on its own (the timeline, AS-027 round 3)
        rows, settings = _timeline(payload['source'], params)
        row = rows[0]
    else:
        row, values = _frames(payload['source'], params)
        rows, settings = [row], [{row['name']: value} for value in values]
    from mtstudio.motion.viewport import frame_poses
    check, clearance, only = params.get('contacts', True), float(params.get('clearance', 0.0)), params.get('parts')
    drawn = _build(root, payload['source_path'], payload['source']) if params.get('poses', True) else None   # the pose of each frame is from the model as drawn now
    frames, memo = [], {}   # memo: pairs that keep their relative place from frame to frame are measured once (geometry_contact.contacts)
    units = {one['name']: one['unit'] for one in rows}
    for setting in settings:
        value = setting[row['name']]
        built = _build(root, payload['source_path'], payload['source'], {name: _value_text(v, units[name]) for name, v in setting.items()})
        frame = {'value': value, 'text': _value_text(value, row['unit']), 'ok': built['ok']}
        if len(rows) > 1:
            frame.update(values=dict(setting), text=', '.join(f'{name} {_value_text(v, units[name])}' for name, v in setting.items()))
        if built['ok'] and drawn and drawn['ok']:
            frame['poses'] = frame_poses(drawn['meshes'], built['meshes'])
        if not built['ok']:
            frame['error'] = built['error']
        elif check and drawn and drawn['ok']:
            parts, moves = _parts(built['meshes'], only, drawn['meshes'])
            found, gap = contacts(parts, clearance, moves, memo)
            frame.update(contacts=found, gap=gap)
        elif check:
            found, gap = contacts(_parts(built['meshes'], only), clearance)
            frame.update(contacts=found, gap=gap)
        frames.append(frame)
    stopped = next((f for f in frames if not f['ok']), None)
    first_hit = next((f for f in frames if any(c['state'] == 'overlap' for c in f.get('contacts') or [])), None)
    for frame in frames:
        if not frame['ok']:
            frame['stop'] = stop_reason(frame.get('error'))
    return {'parameter': row['name'], 'unit': row['unit'], 'parameters': [one['name'] for one in rows], 'frames': frames, 'failed': sum(1 for f in frames if not f['ok']),
            'stops_at': stopped['text'] if stopped else None, 'stop': stopped['stop'] if stopped else None, 'first_overlap': first_hit['text'] if first_hit else None,
            'overlaps': sum(1 for f in frames if any(c['state'] == 'overlap' for c in f.get('contacts') or []))}


def _point_name(source: str, params: dict, key: str = 'point') -> str:
    if isinstance(params.get(key), dict):
        return 'the picked point'
    name = str(params.get(key) or '').strip()
    if not name:
        raise ValueError(f'Name the point to follow ({key}): a Point output of the model (output Point tip source steps.tip.point), or pick one on a part')
    return name


def _point_reader(root: Path, payload: dict, params: dict, key: str = 'point'):
    """How to read the followed point off a built model: by its point output name, or (audit AS-026) a point picked on a part in the 3D view,
    {mesh: the part's mesh id, at: [x, y, z] metres where it was clicked, as the model is now}: it rides on that part, moved by the part's rigid move
    from now (motion.viewport.rigid_fit), so no output has to be written into the model first. Returns (label, read(built) -> [x, y, z] or None)."""
    spec = params.get(key)
    if not isinstance(spec, dict):
        name = _point_name(payload['source'], params, key)
        return name, lambda built: built['points'].get(name)
    from mtstudio.motion.viewport import rigid_fit
    mesh_id, at = str(spec.get('mesh') or ''), [float(c) for c in spec.get('at') or []]
    if not mesh_id or len(at) != 3:
        raise ValueError('A picked point needs the part it is on (mesh) and where (at: [x, y, z] in metres)')
    here = _build(root, payload['source_path'], payload['source'])
    first = next((mesh for mesh in here['meshes'] if str(mesh.get('id')) == mesh_id), None)
    if first is None:
        raise ValueError('The picked part is not in the model as it builds now: pick the point again')
    label = str(spec.get('label') or first.get('label') or mesh_id)

    def read(built):
        mesh = next((row for row in built['meshes'] if str(row.get('id')) == mesh_id), None)
        fit = rigid_fit(first.get('vertices') or [], mesh.get('vertices') or []) if mesh else None
        if fit is None:
            return None
        return [fit[i][0] * at[0] + fit[i][1] * at[1] + fit[i][2] * at[2] + fit[i][3] for i in range(3)]
    return f'the point on {label}', read


def motion_trace(root: Path, payload: dict) -> dict:
    """The path of a point output of the model while one joint parameter goes from `from` to `to`: [{value, point}] (metres); frames that do not build are
    left out and listed."""
    params = payload.get('params') or {}
    point, read = _point_reader(root, payload, params)
    row, values = _frames(payload['source'], params)
    path, skipped = [], []
    for value in values:
        built = _build(root, payload['source_path'], payload['source'], {row['name']: _value_text(value, row['unit'])})
        found = read(built) if built['ok'] else None
        if found is None:
            if built['ok'] and not isinstance(params.get('point'), dict):
                raise ValueError(f"The model has no point output called {point!r}. Point outputs: {', '.join(built['points']) or 'none'} (expose a point of the moving part first, or pick one on a part)")
            skipped.append({'value': value, 'error': built['error'] or 'the picked part changed shape in this frame'})
            continue
        path.append({'value': value, 'point': found})
    length = sum(math.dist(a['point'], b['point']) for a, b in zip(path, path[1:]))
    rates(path)
    return {'parameter': row['name'], 'unit': row['unit'], 'point': point, 'path': path, 'skipped': skipped, 'length': length}


def rates(path: list[dict]) -> list[dict]:
    """Speed and acceleration of a traced point by differencing its frames (audit AS-027, first step): `speed` is how far the point moves per unit
    of the joint parameter (m per deg or per mm, central differences, one-sided at the ends) and `acceleration` how fast that changes (per unit
    squared). They are per unit of the joint, not per second: with the joint driven at a steady rate, multiply by that rate (and by its square).
    Rows are changed in place and returned."""
    count = len(path)
    if count < 2:
        return path
    def velocity(i):
        a, b = path[max(i - 1, 0)], path[min(i + 1, count - 1)]
        step = b['value'] - a['value']
        return [(q - p) / step for p, q in zip(a['point'], b['point'])] if step else [0.0, 0.0, 0.0]
    velocities = [velocity(i) for i in range(count)]
    for i, row in enumerate(path):
        row['speed'] = math.hypot(*velocities[i])
        a, b = max(i - 1, 0), min(i + 1, count - 1)
        step = path[b]['value'] - path[a]['value']
        row['acceleration'] = math.hypot(*[(q - p) / step for p, q in zip(velocities[a], velocities[b])]) if step else 0.0
    return path


def _pick(point) -> str:
    return 'Pick(' + ', '.join(f'{round(c * 1000, 6) + 0.0:.12g} mm' for c in point) + ')'


def _expose_curve(source: str, module: str) -> str:
    """Show the trace in 3D: `output Curve <module> source steps.<module>.curve;` after the model's last output."""
    from mtstudio.language.mt_source_document import mask, sections
    section = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if not section:
        return source
    outputs = [m for m in re.finditer(r'\boutput\b[^;]*;', mask(source)[:section['end']]) if m.start() > section['open']]
    if not outputs or re.search(rf'source\s+(?:steps|algorithm)\.{module}\.curve\s*;', source[section['open']:section['end']]):
        return source
    last = outputs[-1]
    indent = source[source.rfind(chr(10), 0, last.start()) + 1:last.start()]
    return source[:last.end()] + chr(10) + indent + f'output Curve {module} source steps.{module}.curve;' + source[last.end():]


def write_trace(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Motion trace, kept: the measured path written into the model as a MotionTrace curve through the points."""
    sc = _sc()
    traced = motion_trace(root, {'source': source, 'source_path': params['source_path'], 'params': params})
    if len(traced['path']) < 2:
        raise ValueError('Fewer than two frames built: nothing to trace')
    points = '[' + ', '.join(_pick(row['point']) for row in traced['path']) + ']'
    module = mt_name(str(params.get('name') or ('trace_picked' if isinstance(params.get('point'), dict) else f"trace_{traced['point']}")), style='keep', prefix='trace_')      # a trace named "1st" is trace_1st
    existing = next((m for m in sc.list_modules(source) if m['name'] == module and (m['class'] or '').endswith('Joints.MotionTrace')), None)
    if existing:
        changed, _, _ = sc.edit_module(root, source, {'name': module, 'bindings': {'points': points}})
    else:
        changed, _, _ = sc.insert_module(root, source, {'class': 'Geometry.Joints.MotionTrace', 'name': module, 'bindings': {'points': points, 'name': _quoted(module)}})
        changed = _expose_curve(changed, module)
    return changed, f"Traced {traced['point']} over {traced['parameter']}", {'path': traced['path'], 'length': traced['length'], 'module': module}


# ---------------------------------------------------------------- reach point (inverse kinematics by rebuilds)
STEP = {'deg': 0.5, 'rad': 0.5 * math.pi / 180}


def _limits(source: str, name: str, unit: str) -> tuple[float, float]:
    """The tightest angle or offset stops of the joints that read this parameter, in its unit (from their angleMin/angleMax, offsetMin/offsetMax inputs)."""
    sc = _sc()
    low, high = -math.inf, math.inf
    pairs = {'angle': ('angleMin', 'angleMax'), 'offset': ('offsetMin', 'offsetMax'), 'tilt': (None, 'coneAngle'), 'spin': ('spinMin', 'spinMax'),
             'offsetX': ('offsetXMin', 'offsetXMax'), 'offsetY': ('offsetYMin', 'offsetYMax')}
    table = ANGLE_IN_RAD if unit in ANGLE_IN_RAD else LENGTH_IN_M if unit in LENGTH_IN_M else None
    for module in sc.list_modules(source):
        for port, (lo, hi) in pairs.items():
            if not re.fullmatch(rf'\s*(?:inputs\.)?{re.escape(name)}\s*', module['bindings'].get(port) or ''):
                continue
            for key, update in ((lo, 'low'), (hi, 'high')):
                found = NUMBER.match(module['bindings'].get(key) or '') if key else None
                if not found or table is None or (found[2] or unit) not in table:
                    continue
                value = float(found[1]) * table[found[2] or unit] / table[unit]
                if update == 'low':
                    low = max(low, value)
                else:
                    high = min(high, value)
    if math.isinf(low) and math.isinf(high) and unit in ANGLE_IN_RAD:
        span = 360.0 if unit == 'deg' else 2 * math.pi
        return -span, span
    return low, high


def solve_reach(evaluate, start: list[float], steps: list[float], bounds: list[tuple[float, float]], target: list[float], tolerance=1e-5, iterations=40):
    """Damped least squares: joint values q (from start) that bring evaluate(q) (a point, or None when the model does not build there) to target.
    Returns (q, distance left, iterations used)."""
    import numpy as np
    q = np.array(start, float)
    goal = np.array(target, float)
    at = evaluate(list(q))
    if at is None:
        raise ValueError('The model does not build at its current joint values')
    error = goal - np.array(at)
    damping = 1e-3
    used = 0
    for used in range(1, iterations + 1):
        if np.linalg.norm(error) <= tolerance:
            break
        jacobian = np.zeros((3, len(q)))
        for i, h in enumerate(steps):
            trial = q.copy()
            trial[i] = trial[i] + h if trial[i] + h <= bounds[i][1] else trial[i] - h
            moved = evaluate(list(trial))
            if moved is None:
                continue
            jacobian[:, i] = (np.array(moved) - np.array(at)) / (trial[i] - q[i])
        improved = False
        for _ in range(8):
            change = jacobian.T @ np.linalg.solve(jacobian @ jacobian.T + damping * np.eye(3), error)
            trial = np.clip(q + change, [b[0] for b in bounds], [b[1] for b in bounds])
            moved = evaluate(list(trial))
            if moved is not None and np.linalg.norm(goal - np.array(moved)) < np.linalg.norm(error):
                q, at, error = trial, moved, goal - np.array(moved)
                damping = max(damping / 4, 1e-9)
                improved = True
                break
            damping *= 8
        if not improved:
            break
    return list(q), float(np.linalg.norm(error)), used


def reach_point(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Drive the joint parameters (`parameters`, default every joint parameter) so the point output `point` reaches `target` ([x, y, z] in metres) or the
    point output `targetPoint`, within the joints' stops, and write the values found into the model."""
    sc = _sc()
    point, read = _point_reader(root, {'source': source, 'source_path': params['source_path']}, params)
    joints = {row['name']: row for row in joint_parameters(source)}
    names = list(params.get('parameters', [n for n, r in joints.items() if r['value'] is not None]))
    if not names:
        raise ValueError('This model has no joint parameters to drive')
    for name in names:
        if name not in joints or joints[name]['value'] is None:
            raise ValueError(f'{name} is not a joint parameter with a plain value')
    source_path = params['source_path']
    here = _build(root, source_path, source)
    if not here['ok']:
        raise ValueError(f"The model does not build now: {here['error']}")
    start = read(here)
    if start is None:
        raise ValueError(f"The model has no point output called {point!r}. Point outputs: {', '.join(here['points']) or 'none'} (expose a point of the moving part first, or pick one on a part)")
    if params.get('targetPoint'):
        target = here['points'].get(str(params['targetPoint']))
        if target is None:
            raise ValueError(f"The model has no point output called {params['targetPoint']!r}")
    else:
        target = [float(c) for c in params.get('target') or []]
        if len(target) != 3:
            raise ValueError('Give target as [x, y, z] in metres, or targetPoint: a point output of the model')
    axis = str(params.get('axis') or 'free').lower()
    if axis != 'free':
        if axis not in ('x', 'y', 'z'):
            raise ValueError('Choose X, Y or Z for the reach direction')
        target = [target[i] if key == axis else start[i] for i, key in enumerate('xyz')]
    units = [joints[n]['unit'] for n in names]
    steps = [STEP.get(u, 0.0005 / LENGTH_IN_M.get(u, 1.0)) for u in units]
    bounds = [_limits(source, n, u) for n, u in zip(names, units)]
    cache = {}

    def evaluate(q):
        key = tuple(round(v, 9) for v in q)
        if key not in cache:
            built = _build(root, source_path, source, {n: _value_text(v, u) for n, v, u in zip(names, q, units)})
            cache[key] = read(built) if built['ok'] else None
        return cache[key]
    q, left, used = solve_reach(evaluate, [joints[n]['value'] for n in names], steps, bounds, target,
                                float(params.get('tolerance', 1e-5)), int(params.get('iterations', 40)))
    values = {n: _value_text(round(v, 6), u) for n, v, u in zip(names, q, units)}
    changed, _, _ = sc.set_parameters(root, source, {'values': values})
    reached = left <= float(params.get('tolerance', 1e-5)) * 10
    summary = f'Reached the target with {", ".join(names)}' if reached else f'Closest reach: {left * 1000:.3g} mm short of the target'
    return changed, summary, {'reached': reached, 'distance': left, 'values': values, 'iterations': used, 'builds': len(cache)}


def _handles(root: Path, payload: dict) -> dict:
    from mtstudio.motion.viewport import joint_handles
    return joint_handles(root, payload)


# ---------------------------------------------------------------- the commands, for studio_commands
EDIT_COMMANDS = {
    'position.capture': ('Store the current joint parameter values as a named position (a JointPosition module in the file)', 'name; parameters?: [name]', capture_position),
    'position.revert': ('Set the joint parameters back to a captured position', 'name', revert_position),
    'contact.enable': ('Enable or disable a contact set, or all of them', 'name? | all: true; enabled?: true', set_contact),
    'motion.trace_write': ('Trace a point output while a joint parameter moves and keep the path as a MotionTrace curve', 'point (name | {mesh, at}); parameter; from; to; steps?; name?', write_trace),
    'motion.reach': ('Drive joint parameters so a point output reaches a target, within the joint stops, and write the values', 'point (name | {mesh, at}); target: [x, y, z] (m) | targetPoint; parameters?: [name]', reach_point),
}
READ_COMMANDS = {
    'position.list': ('Captured positions with what reverting to each would change', '', lambda root, payload: {'positions': positions(payload['source']), 'joints': joint_parameters(payload['source']), 'placements': list(placements(payload['source']))}),
    'contact.list': ('Contact sets of the model and whether each is enabled', '', lambda root, payload: {'contact_sets': contact_sets(payload['source'])}),
    'contact.check': ('Pairs of parts that touch or overlap in the pose the model is in now', 'clearance?: m; parts?: [label]', check_contact),
    'motion.study': ('Drive a joint parameter across a range: what builds, and which parts touch or run into each other at each frame', 'parameter; from; to; steps?; contacts?; clearance?; parts?; keys?; tracks? ([{parameter, keys: [{step, value}]}]: several joints on one timeline)', motion_study),
    'motion.trace': ('The path of a point output, or of a point picked on a part, while a joint parameter moves', 'point (name | {mesh, at}); parameter; from; to; steps?', motion_trace),
    'motion.handles': ('How each joint parameter moves the parts (turn axis or slide direction per unit, stops), for dragging parts in the 3D view',
                       'parameters?: [name]', _handles),
}
