"""Motion as evaluators: does the assembly stand, does a joint reach its angle, does it move without running into itself, and what does it ask of a motor.

They take the joints from the model's own joint steps (`mtstudio.motion.steps`, from the one build every evaluator in a run shares), so a draft is
measured as it is written, not as the file on disk was. A saved model with no joint step falls back to the joints found by nudging (cached per file).

  motion.tip_margin   statics, no simulation: how far the centre of mass is inside the footprint and how far the model can lean before it tips.
  motion.stands       MuJoCo: let go just above a floor, does it come to rest standing, and how far does it tip.
  motion.joint_reach  rebuild at a target value: does the joint get there (inside its limits, and the parts really move that far).
  motion.sweep_clear  rebuild through a joint's range with exact shapes: pairs of parts that run into each other that do not at rest.
  motion.joint_load   MuJoCo inverse dynamics: the torque (or force) a joint needs, swept and held still.

Importing this module registers them.
"""
from __future__ import annotations

import math

import numpy as np

from mtstudio.harness.evaluators import Evaluator, NotApplicable, Output, Unavailable, finding, measurement, register, solid_at

SUPPORT = 0.002   # m: vertices this close to the lowest point are what the model stands on


def _meshes(context):
    meshes, _ = context.built()
    found = {str(m['id']): m for m in meshes if m.get('vertices') and m.get('triangles')}
    if not found:
        raise NotApplicable('The model produced no solids to move.')
    return found


def _source(context):
    if context.source is not None:
        return context.source
    return (context.root / context.source_path).read_text(encoding='utf-8-sig')


def found(context):
    """The joints of the model this context measures: read from its joint steps, or (a saved model with none) found by nudging."""
    def make():
        from mtstudio.motion import discover
        meshes = _meshes(context)
        trace = context.program_trace
        if trace:
            from mtstudio.studio.studio_library_workspace import library_workspace
            options = {'source_override': context.source} if context.source is not None else {}
            params = (library_workspace(context.root, context.source_path, **options).get('geometry') or {}).get('parameters') or []
            read = discover.from_build(meshes, trace, _source(context), [p for p in params if p.get('type') in discover.NUDGE])
            if read['steps'] or context.source is not None:
                return read
        if context.source is not None:
            raise NotApplicable('This draft was built without its step trace, so its joints cannot be read.')
        return discover.discover_cached(context.root, context.source_path)
    return context.memo('motion.found', make)


def _joint(context, name):
    joints = found(context)['joints']
    if not joints:
        raise NotApplicable('The model has no joint driven by a parameter: bind a RevoluteJoint, SliderJoint or RotateJoint angle or offset to one.')
    if not name:
        return joints[0]
    for j in joints:
        if name in (j['parameter'], j.get('step')):
            return j
    raise NotApplicable(f'No joint {name!r}. Joints: ' + ', '.join(j['parameter'] for j in joints))


def _show(j, si):
    """A joint value relative to the reference pose (radians or metres) as the parameter's value (degrees or metres)."""
    return j['default'] + (math.degrees(si) if j['unit'] == 'deg' else si)


def _range(j):
    low, high = j['range']
    return (None if low is None else _show(j, low)), (None if high is None else _show(j, high))


def _locked(found_joints, meshes):
    """The same assembly with every joint held: one rigid body."""
    return {'joints': [], 'base': sorted(meshes), 'fixed': found_joints.get('fixed', []), 'held': []}


# ---------------------------------------------------------------- tip margin
def _hull(points):
    """Convex hull of 2D points, counter-clockwise (monotone chain)."""
    pts = sorted(set(map(tuple, np.round(points, 9))))
    if len(pts) < 3:
        return pts
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def margin_inside(hull, point):
    """Signed distance from a point to the edge of a convex polygon: positive inside, negative outside; and the nearest edge (a, b)."""
    if len(hull) < 3:
        if not hull:
            return -math.inf, None
        if len(hull) == 1:
            return -float(np.linalg.norm(np.subtract(point, hull[0]))), (hull[0], hull[0])
        a, b = np.asarray(hull[0]), np.asarray(hull[1])
        t = np.clip(np.dot(np.subtract(point, a), b - a) / max(np.dot(b - a, b - a), 1e-30), 0, 1)
        return -float(np.linalg.norm(np.subtract(point, a + t * (b - a)))), (hull[0], hull[1])
    best, edge, inside = math.inf, None, True
    for a, b in zip(hull, hull[1:] + hull[:1]):
        a, b = np.asarray(a), np.asarray(b)
        e = b - a
        side = (e[0] * (point[1] - a[1]) - e[1] * (point[0] - a[0])) / np.linalg.norm(e)   # > 0: left of the edge, inside a ccw hull
        inside &= side >= 0
        t = np.clip(np.dot(np.subtract(point, a), e) / np.dot(e, e), 0, 1)
        d = float(np.linalg.norm(np.subtract(point, a + t * e)))
        if d < best:
            best, edge = d, (tuple(a), tuple(b))
    return (best if inside else -best), edge


def tip_margin(meshes, support=SUPPORT):
    """{ margin (m), tip_angle (deg), com_height (m), mass (kg), edge, support_points } of the model standing as drawn, gravity along -z."""
    from mtstudio.motion.sim import body_mass
    mass, centre, _, defaulted = body_mass(meshes, list(meshes))
    if mass <= 0:
        raise NotApplicable('The parts have no volume to weigh.')
    points = np.vstack([np.asarray(m['vertices'], float).reshape(-1, 3) for m in meshes.values()])
    floor = float(points[:, 2].min())
    feet = points[points[:, 2] <= floor + support][:, :2]
    hull = _hull(feet)
    margin, edge = margin_inside(hull, centre[:2])
    height = float(centre[2] - floor)
    angle = math.degrees(math.atan2(margin, height)) if height > 0 else 0.0
    return {'margin': margin, 'tip_angle': angle, 'com_height': height, 'mass': mass, 'edge': edge, 'support_points': len(hull), 'defaulted': defaulted}


def _tip_margin(context, support):
    meshes = _meshes(context)
    out = tip_margin(meshes, float(support))
    note = (f'Statics as drawn, all joints held, gravity along -z: the centre of mass ({out["mass"]:.3g} kg, {out["com_height"]:.3g} m up) against the outline of '
            f'what touches the floor (vertices within {support * 1000:g} mm of the lowest point, {out["support_points"]} corners).')
    if out['defaulted']:
        note += f' {out["defaulted"]} part(s) have no material and are weighed at 1000 kg/m3.'
    found_rows = []
    if out['edge'] and out['margin'] < 0.2 * max(out['com_height'], 1e-9):
        (ax, ay), (bx, by) = out['edge']
        found_rows.append(finding('nearest tipping edge', f'from ({ax:.3f}, {ay:.3f}) to ({bx:.3f}, {by:.3f}) m, {out["margin"] * 1000:.1f} mm from the centre of mass'))
    return [measurement('tip_margin', round(out['margin'], 6), 'm', note=note, findings=found_rows),
            measurement('tip_angle', round(out['tip_angle'], 3), 'deg', note='How far the model can lean over its nearest edge before it tips (negative: it tips as drawn).'),
            measurement('stable', out['margin'] > 0, '', note=note), measurement('com_height', round(out['com_height'], 6), 'm'),
            measurement('mass', round(out['mass'], 6), 'kg')]


# ---------------------------------------------------------------- stands (drop)
def _mujoco():
    try:
        import mujoco  # noqa: F401
    except ImportError as error:
        raise Unavailable('Motion needs MuJoCo: pip install mujoco in the Studio environment.') from error


def _run(call, *args):
    """A sim run with the agent's numbers checked by the sim (audit SIM-014): a refused option is not applicable, with the reason."""
    try:
        return call(*args)
    except ValueError as error:
        raise NotApplicable(str(error)) from error


def _stands(context, height, duration, joints):
    _mujoco()
    if joints not in ('locked', 'free'):
        raise NotApplicable(f'joints is locked or free, not {joints!r}.')
    from mtstudio.motion import sim
    meshes = _meshes(context)
    f = found(context)
    use = f if joints == 'free' else _locked(f, meshes)
    out = _run(sim.drop, meshes, use, {'height': height, 'duration': duration})['summary']
    note = (f'MuJoCo drop from {height * 1000:g} mm, {duration:g} s, joints {joints}' + (f' ({len(f["joints"])} joint(s) free, lightly damped)' if joints == 'free' else '')
            + f'; floor contact only, each part by its convex hull. {out["why"]}')
    return [measurement('stands', out['verdict'] == 'stands', '', note=note), measurement('tilt', out['tilt_deg'], 'deg', note='The base\'s tilt from upright at the end.'),
            measurement('settled_time', out['settled_s'], 's', note='When it came to rest (none: still moving at the end).'),
            measurement('com_drop', out['com_drop_m'], 'm'), measurement('peak_force_per_weight', out['peak_force_per_weight'], 'ratio', note='Largest floor force over the weight: a rough estimate that ignores how stiff the part and the floor are, not for strength.'),
            measurement('verdict', out['verdict'], '', note=out['why'])]


# ---------------------------------------------------------------- joint reach
def _value_text(value, unit):
    from mtstudio.motion.assembly_study import _value_text as text
    return text(value, unit)


def _rebuild(context, values):
    from mtstudio.motion.assembly_study import _build
    return _build(context.root, context.source_path, _source(context), values)


def _turn_of(before, after):
    """(angle in radians or shift in metres along the joint) of a part's rigid move from before to after."""
    from mtstudio.motion.discover import axis_angle, rigid_fit
    a, b = np.asarray(before, float).reshape(-1, 3), np.asarray(after, float).reshape(-1, 3)
    r, t, misfit = rigid_fit(a, b)
    return r, t, misfit


def _joint_reach(context, joint, target):
    j = _joint(context, joint)
    low, high = _range(j)
    if target is None:
        target = high if high is not None and abs(high - j['default']) >= abs((low if low is not None else j['default']) - j['default']) else low
        if target is None:
            raise NotApplicable(f'{j["parameter"]} has no limits: give a target.')
    unit = j['unit']
    inside = (low is None or target >= low - 1e-9) and (high is None or target <= high + 1e-9)
    rows_unit = 'deg' if unit == 'deg' else 'm'
    common = [measurement('range_min', low, rows_unit), measurement('range_max', high, rows_unit)]
    if not inside:
        return [measurement('reaches', False, '', note=f'{target:g} {unit} is outside the joint\'s range {low:g} to {high:g} {unit}.'),
                measurement('reached', high if target > (high or 0) else low, rows_unit, note='The nearest limit.'), *common]
    meshes = _meshes(context)
    built = _rebuild(context, {j['parameter']: _value_text(target, unit)})
    if not built['ok']:
        return [measurement('reaches', False, '', note=f'The model does not build at {j["parameter"]} = {target:g} {unit}: {built["error"]}'),
                measurement('reached', None, rows_unit), *common]
    posed = {str(m['id']): m for m in built['meshes']}
    key = max((k for k in j['parts'] if k in posed), key=lambda k: len(meshes[k]['vertices']), default=None)
    if key is None:
        raise NotApplicable(f'The parts {j["parameter"]} moves are not in the model built at the target.')
    from mtstudio.motion.discover import axis_angle
    r, t, misfit = _turn_of(meshes[key]['vertices'], posed[key]['vertices'])
    axis = np.asarray(j['axis'], float)
    if j['type'] == 'hinge':
        turn_axis, angle = axis_angle(r)
        moved = math.degrees(angle) * (1 if float(np.dot(turn_axis, axis)) >= 0 else -1)
    else:
        moved = float(np.dot(t, axis))
    reached = j['default'] + moved
    tolerance = 0.5 if unit == 'deg' else 0.001
    ok = abs(reached - target) <= tolerance and misfit < 1e-4
    label = meshes[key].get('label') or key
    note = (f'Built at {j["parameter"]} = {target:g} {unit}: {label} moved {moved:+.3f} {unit} ' + ('about the joint axis' if j['type'] == 'hinge' else 'along the joint direction')
            + f' (from the {j.get("source", "nudged")} {j.get("step") or ""}).')
    return [measurement('reaches', ok, '', note=note, findings=[] if ok else [finding(label, f'moved to {reached:.3f} {unit}, not {target:g}', solid_at(label, key))]),
            measurement('reached', round(reached, 4), rows_unit, note=note), *common]


# ---------------------------------------------------------------- sweep clearance
def _sweep_clear(context, joint, steps, start, end, clearance):
    from mtstudio.kernel.geometry_contact import contacts
    from mtstudio.motion.assembly_study import _parts
    j = _joint(context, joint)
    low, high = _range(j)
    start = low if start is None else start
    end = high if end is None else end
    if start is None or end is None:
        raise NotApplicable(f'{j["parameter"]} has no limits: give from and to.')
    count = int(steps)
    if not 2 <= count <= 61:
        raise NotApplicable('steps is between 2 and 61.')
    drawn = list(context.built()[0])
    rest_parts, rest_moves = _parts(drawn, None, drawn)
    memo = {}
    rest, _ = contacts(rest_parts, float(clearance), rest_moves, memo)
    at_rest = {frozenset((c['a'], c['b'])) for c in rest if c['state'] == 'overlap'}
    new, failed, first, worst, frames = {}, [], None, 0.0, 0
    for i in range(count):
        value = start + (end - start) * i / (count - 1)
        built = _rebuild(context, {j['parameter']: _value_text(value, j['unit'])})
        frames += 1
        if not built['ok']:
            failed.append((value, built['error']))
            continue
        parts, moves = _parts(built['meshes'], None, drawn)
        found_rows, _ = contacts(parts, float(clearance), moves, memo)
        for c in found_rows:
            pair = frozenset((c['a'], c['b']))
            if c['state'] != 'overlap' or pair in at_rest:
                continue
            volume = float(c.get('volume') or 0.0)
            if pair not in new:
                new[pair] = (value, volume, c)
                first = value if first is None else first
            worst = max(worst, volume)
    unit = j['unit']
    rows = [finding(f'{c["a"]} and {c["b"]}', f'run into each other from {j["parameter"]} = {value:.3g} {unit} ({volume * 1e6:.3g} cm3 shared)', solid_at(c['a']), solid_at(c['b']))
            for value, volume, c in sorted(new.values(), key=lambda row: row[0])]
    note = (f'{count} frames of {j["parameter"]} from {start:g} to {end:g} {unit}, rebuilt and checked with exact shapes; '
            f'{len(at_rest)} pair(s) that already overlap as drawn (a fastener in its hole) are not counted.')
    if failed:
        note += f' {len(failed)} frame(s) did not build (first at {failed[0][0]:g} {unit}: {failed[0][1][:120]}).'
    return [measurement('new_overlaps', len(new), 'count', note=note, findings=rows), measurement('clear', not new and not failed, '', note=note),
            measurement('first_overlap_at', first, 'deg' if unit == 'deg' else 'm'), measurement('worst_overlap', worst * 1e6, 'cm3'),
            measurement('frames_failed', len(failed), 'count')]


# ---------------------------------------------------------------- joint load
def _joint_load(context, joint, duration):
    _mujoco()
    from mtstudio.motion import sim
    j = _joint(context, joint)
    meshes = _meshes(context)
    out = _run(sim.sweep, meshes, found(context), j['parameter'], {'duration': duration})
    mine = next(row for row in out['summary']['peaks'] if row['joint'] == j['parameter'])
    unit = 'nm' if j['type'] == 'hinge' else 'n'
    note = out['summary']['why'] + ' Rigid bodies, no friction; the base is held.'
    return [measurement('peak_load', mine['peak'], unit, note=note), measurement('hold_load', mine['hold'], unit, note='The most it must give to hold a pose still (gravity only).'),
            measurement('inertia_load', mine['inertia'], unit, note='The most the motion adds on top of holding: speeding up and slowing down.'),
            measurement('hold_at', mine['hold_at'], 'deg' if j['unit'] == 'deg' else 'm', note='Where holding it is hardest.')]


JOINT = {'type': 'text', 'default': '', 'description': 'The joint: its parameter or step name (empty: the first joint)'}


def register_motion():
    register(Evaluator('motion.tip_margin', 'Tip margin', 'How far the centre of mass sits inside what the model stands on, and how far it can lean before it tips over. Statics, as drawn.',
                       (Output('tip_margin', 'm', 'number', 'Distance from the centre of mass to the nearest tipping edge (negative: outside, it tips)'),
                        Output('tip_angle', 'deg', 'number', 'Lean over the nearest edge that tips it'), Output('stable', '', 'bool', 'The centre of mass is over the footprint'),
                        Output('com_height', 'm', 'number', 'Height of the centre of mass above the lowest point'), Output('mass', 'kg', 'number', 'Mass of all parts')),
                       _tip_margin, requires=('model',), fidelity=2, cost={'seconds': 1.0, 'money': 0.0},
                       args={'support': {'type': 'number', 'default': SUPPORT, 'description': 'Vertices this close to the lowest point (m) are what it stands on'}}))
    register(Evaluator('motion.stands', 'Stands without tipping', 'Let go just above a floor (MuJoCo): does the assembly come to rest standing, and how far does it tip.',
                       (Output('stands', '', 'bool', 'Comes to rest less than 30 degrees from upright'), Output('tilt', 'deg', 'number', 'Tilt from upright at the end'),
                        Output('settled_time', 's', 'number', 'Time to come to rest'), Output('com_drop', 'm', 'number', 'How far the centre of mass came down'),
                        Output('peak_force_per_weight', 'ratio', 'number', 'Largest floor force over the weight, a rough estimate, not for strength'), Output('verdict', '', 'text', 'stands, falls over or still moving')),
                       _stands, requires=('model', 'mujoco'), fidelity=3, cost={'seconds': 5.0, 'money': 0.0},
                       args={'height': {'type': 'number', 'default': 0.02, 'description': 'Drop height above the floor, m'}, 'duration': {'type': 'number', 'default': 3.0, 'description': 'Simulated time, s'},
                             'joints': {'type': 'text', 'default': 'locked', 'description': 'locked: every joint held (does it stand as a whole); free: joints move, lightly damped (does it fold up under its weight)'}}))
    register(Evaluator('motion.joint_reach', 'Joint reaches', 'Rebuild with a joint at a target value: is the target inside the joint\'s limits, and do its parts really move that far.',
                       (Output('reaches', '', 'bool', 'Builds at the target and the parts move there'), Output('reached', 'deg', 'number', 'The value measured from the moved part (metres for a slider)'),
                        Output('range_min', 'deg', 'number', 'Lower limit of the joint'), Output('range_max', 'deg', 'number', 'Upper limit of the joint')),
                       _joint_reach, requires=('model', 'solids'), fidelity=2, cost={'seconds': 10.0, 'money': 0.0},
                       args={'joint': JOINT, 'target': {'type': 'number', 'default': None, 'description': 'Target value in the parameter\'s unit (degrees or metres); empty: the far limit'}}))
    register(Evaluator('motion.sweep_clear', 'No interference through the sweep', 'Drive a joint through its range and rebuild at each frame: pairs of parts that run into each other that do not as drawn.',
                       (Output('new_overlaps', 'count', 'number', 'Pairs of parts that overlap at some frame and not as drawn'), Output('clear', '', 'bool', 'No new overlap and every frame builds'),
                        Output('first_overlap_at', 'deg', 'number', 'Joint value of the first new overlap (metres for a slider)'), Output('worst_overlap', 'cm3', 'number', 'Largest shared volume'),
                        Output('frames_failed', 'count', 'number', 'Frames that did not build (a limit or a failed step)')),
                       _sweep_clear, requires=('model', 'solids'), fidelity=2, cost={'seconds': 90.0, 'money': 0.0},
                       args={'joint': JOINT, 'steps': {'type': 'number', 'default': 7, 'description': 'Frames, 2 to 61'},
                             'start': {'type': 'number', 'default': None, 'description': 'First value (default: the lower limit)'}, 'end': {'type': 'number', 'default': None, 'description': 'Last value (default: the upper limit)'},
                             'clearance': {'type': 'number', 'default': 0.0, 'description': 'Also report pairs closer than this, m'}}))
    register(Evaluator('motion.joint_load', 'Joint load', 'Drive a joint across its range (MuJoCo inverse dynamics, base held): the torque or force it needs moving and held still.',
                       (Output('peak_load', 'nm', 'number', 'Largest torque while moving (N for a slider)'), Output('hold_load', 'nm', 'number', 'Largest torque to hold a pose (N for a slider)'), Output('inertia_load', 'nm', 'number', 'Largest torque the motion adds to holding (N for a slider)'),
                        Output('hold_at', 'deg', 'number', 'Joint value where holding is hardest')),
                       _joint_load, requires=('model', 'mujoco'), fidelity=3, cost={'seconds': 5.0, 'money': 0.0},
                       args={'joint': JOINT, 'duration': {'type': 'number', 'default': 3.0, 'description': 'Time for the sweep out and back, s'}}))


register_motion()
