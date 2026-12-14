"""Work package P13: SolidCraft's Joint Limits, Drive Joints, Motion Study and Check Contact options that MT lacked, as read commands beside the P4 ones
(mtstudio/motion/assembly_study.py, which they build on and leave as it is):

- joint.find_limits   SolidCraft's Find Limits: from where a joint parameter is now, step it each way until the model stops building (a joint stop, an
                      enabled contact set) or two parts run into each other, then halve the last step `refine` times: the travel the joint really has
- motion.drive        several joint parameters stepped together through their own lists of values in one run, stopping at a budget of builds, at the
                      first frame that does not build, or at the first overlap (stopAt)
- motion.table        a motion study written out: per frame the joint value, whether it builds, the smallest gap, the overlapping pairs and where every
                      point output of the model is, as rows and as CSV text (SolidCraft's Export positions)
- contact.check       (replaces the P4 read command, which it calls) also takes exclude: pairs of parts that may touch, left out of the answer

Read commands take the request payload (source, source_path, params), as assembly_study's do.
"""
from __future__ import annotations

import math
from time import perf_counter

from mtstudio.motion import assembly_study as study

MAX_BUILDS = 400


def _pairs(params) -> set[frozenset]:
    out = set()
    for pair in params.get('exclude') or []:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError('exclude is a list of pairs of part labels: [["part 1", "part 2"], ...]')
        out.add(frozenset(str(item) for item in pair))
    return out


def _overlaps(built, params, excluded):
    from mtstudio.kernel.geometry_contact import contacts
    found, gap = contacts(study._parts(built['meshes'], params.get('parts')), float(params.get('clearance', 0.0)))
    found = [row for row in found if frozenset((row['a'], row['b'])) not in excluded]
    return found, gap


def check_contact(root, payload: dict) -> dict:
    """Check contact with pairs left out: the P4 check, without the pairs listed in exclude (parts that are meant to touch, a pin in its hole)."""
    params = payload.get('params') or {}
    excluded = _pairs(params)
    result = study.check_contact(root, payload)
    if excluded and result.get('ok'):
        result = {**result, 'contacts': [row for row in result['contacts'] if frozenset((row['a'], row['b'])) not in excluded], 'excluded': len(excluded)}
    return result


def _row(source: str, name: str) -> dict:
    row, _ = study._frames(source, {'parameter': name, 'steps': 2})
    return row


def find_limits(root, payload: dict) -> dict:
    """The travel a joint parameter has, each way from its value now: step (in the parameter's unit, default 10 deg or 10 mm) up to travel (default 360 deg
    or 500 mm) until the model does not build or (contacts, default true) two parts overlap, then halve the last step refine times (default 8).
    budget caps the builds (default 200). Each side says its limit (None: free over the whole travel) and what stopped it."""
    params = payload.get('params') or {}
    source, path = payload['source'], payload['source_path']
    row = _row(source, params.get('parameter'))
    angle = row['unit'] in study.ANGLE_IN_RAD
    step = abs(float(params.get('step') or (10.0 if angle else 10.0 if row['unit'] == 'mm' else 0.01)))
    travel = abs(float(params.get('travel') or (360.0 if angle else 500.0 if row['unit'] == 'mm' else 0.5)))
    refine, budget = int(params.get('refine', 8)), min(int(params.get('budget', 200)), MAX_BUILDS)
    if step <= 0 or travel <= 0:
        raise ValueError('step and travel must be above zero')
    check, excluded = params.get('contacts', True), _pairs(params)
    builds = 0

    def verdict(value):
        nonlocal builds
        if builds >= budget:
            raise StopIteration
        builds += 1
        built = study._build(root, path, source, {row['name']: study._value_text(value, row['unit'])})
        if not built['ok']:
            return built['error'] or 'the model does not build'
        if check:
            found, _ = _overlaps(built, params, excluded)
            hit = next((item for item in found if item['state'] == 'overlap'), None)
            if hit:
                return f"{hit['a']} runs into {hit['b']}"
        return None

    start = row['value']
    first = verdict(start)
    if first:
        raise ValueError(f"The model does not hold where {row['name']} is now ({study._value_text(start, row['unit'])}): {first}")
    sides, stopped_by_budget = {}, False
    for sign, side in ((1, 'high'), (-1, 'low')):
        good, bad, reason = start, None, None
        try:
            moved = 0.0
            while moved < travel - 1e-12:
                moved = min(travel, moved + step)
                value = start + sign * moved
                reason = verdict(value)
                if reason:
                    bad = value
                    break
                good = value
            if bad is not None:
                for _ in range(refine):
                    middle = (good + bad) / 2
                    why = verdict(middle)
                    if why:
                        bad, reason = middle, why
                    else:
                        good = middle
        except StopIteration:
            stopped_by_budget = True
        sides[side] = {'limit': good if bad is not None else None, 'text': study._value_text(good, row['unit']) if bad is not None else None,
                       'stoppedBy': reason if bad is not None else None, 'reached': good}
    return {'parameter': row['name'], 'unit': row['unit'], 'from': start, 'low': sides['low'], 'high': sides['high'], 'builds': builds, 'budgetHit': stopped_by_budget}


STOPS = ('failure', 'overlap', 'none')


def drive(root, payload: dict) -> dict:
    """Several joint parameters stepped together: values {parameter: [value, ...]} (in each parameter's unit, all lists the same length). Each frame builds the
    model with the values of that index; the run stops at budget frames, and (stopAt) at the first frame that does not build (failure, the default), at
    the first overlap (overlap; contacts are then checked), or runs every frame (none)."""
    params = payload.get('params') or {}
    values = params.get('values') or {}
    if not isinstance(values, dict) or not values:
        raise ValueError('Give values: {parameter: [value, ...]} for the joints to drive')
    lengths = {len(items) for items in values.values() if isinstance(items, list)}
    if len(lengths) != 1 or not all(isinstance(items, list) for items in values.values()):
        raise ValueError('Give every parameter a list of values of the same length: one value per frame')
    count = lengths.pop()
    stop = str(params.get('stopAt') or 'failure')
    if stop not in STOPS:
        raise ValueError(f"stopAt must be one of: {', '.join(STOPS)}")
    budget = min(int(params.get('budget', study.MAX_FRAMES)), MAX_BUILDS)
    rows = {name: _row(payload['source'], name) for name in values}
    work_seconds = float(params.get('workSeconds', 0))
    intersection_limit = int(params.get('intersectionLimit', 0))
    if not math.isfinite(work_seconds) or work_seconds < 0 or intersection_limit < 0 or budget < 1:
        raise ValueError('Give a positive frame budget and nonnegative work and intersection limits')
    check = stop == 'overlap' or bool(params.get('contacts')) or intersection_limit > 0
    deadline = perf_counter() + work_seconds if work_seconds else None
    intersections = 0
    excluded = _pairs(params)
    frames, stopped = [], None
    for index in range(count):
        if deadline is not None and perf_counter() >= deadline:
            stopped = f'the work budget of {work_seconds:g} seconds'
            break
        if index >= budget:
            stopped = f'the budget of {budget} frames'
            break
        texts = {name: study._value_text(float(values[name][index]), rows[name]['unit']) for name in values}
        built = study._build(root, payload['source_path'], payload['source'], texts)
        frame = {'index': index, 'values': texts, 'ok': built['ok'], 'points': built['points']}
        if not built['ok']:
            frame['error'] = built['error']
        elif check:
            found, gap = _overlaps(built, params, excluded)
            frame.update(contacts=found, gap=gap)
        frames.append(frame)
        intersections += sum(item['state'] == 'overlap' for item in frame.get('contacts', []))
        if intersection_limit and intersections >= intersection_limit:
            stopped = f'the intersection budget of {intersection_limit}'
            break
        if stop == 'failure' and not built['ok']:
            stopped = f'frame {index + 1} does not build'
            break
        if stop == 'overlap' and any(item['state'] == 'overlap' for item in frame.get('contacts') or []):
            stopped = f'frame {index + 1} has an overlap'
            break
    return {'parameters': list(values), 'frames': frames, 'stoppedAt': stopped, 'built': sum(1 for f in frames if f['ok'])}


def _csv(lines):
    def cell(text):
        text = '' if text is None else str(text)
        return f'"{text.replace(chr(34), chr(34) * 2)}"' if any(c in text for c in ',"\n') else text
    return '\n'.join(','.join(cell(item) for item in line) for line in lines) + '\n'


def table(root, payload: dict) -> dict:
    """A motion study as a table: parameter, from, to, steps as for motion.study; per frame the value, ok, gap (m), the overlapping pairs and the x, y, z (m)
    of every point output of the model. rows (JSON) and csv (text) say the same."""
    params = payload.get('params') or {}
    row, values = study._frames(payload['source'], params)
    excluded = _pairs(params)
    frames, names = [], []
    for value in values:
        built = study._build(root, payload['source_path'], payload['source'], {row['name']: study._value_text(value, row['unit'])})
        frame = {'value': value, 'text': study._value_text(value, row['unit']), 'ok': built['ok'], 'points': built['points'], 'gap': None, 'overlaps': []}
        if built['ok'] and params.get('contacts', True):
            found, gap = _overlaps(built, params, excluded)
            frame.update(gap=gap, overlaps=[f"{item['a']} / {item['b']}" for item in found if item['state'] == 'overlap'])
        if not built['ok']:
            frame['error'] = built['error']
        names += [name for name in built['points'] if name not in names]
        frames.append(frame)
    header = [f"{row['name']} ({row['unit']})" if row['unit'] else row['name'], 'builds', 'gap (m)', 'overlaps', *[f'{name} {axis} (m)' for name in names for axis in 'xyz']]
    lines = [header]
    for frame in frames:
        point_cells = [(frame['points'].get(name) or [None] * 3)[k] for name in names for k in range(3)]
        lines.append([f"{frame['value']:.10g}", 'yes' if frame['ok'] else 'no', '' if frame['gap'] is None else f"{frame['gap']:.6g}", '; '.join(frame['overlaps']),
                      *['' if value is None or (isinstance(value, float) and math.isnan(value)) else f'{value:.6g}' for value in point_cells]])
    return {'parameter': row['name'], 'unit': row['unit'], 'rows': frames, 'points': names, 'csv': _csv(lines)}


READ_COMMANDS = {
    'joint.find_limits': ('Find how far a joint parameter can move each way from where it is: until the model stops building or two parts overlap',
                          'parameter; step?; travel?; refine?; budget?; contacts?: true; clearance?; parts?: [label]; exclude?: [[label, label]]', find_limits),
    'motion.drive': ('Step several joint parameters together through their own values in one run, stopping at a budget, a failure or an overlap',
                     'values: {parameter: [value, ...]}; stopAt?: failure | overlap | none; budget?; contacts?; clearance?; parts?; exclude?', drive),
    'motion.table': ('A motion study as a table to export: per frame the joint value, whether it builds, the gap, overlaps and every point output (rows and CSV)',
                     'parameter; from; to; steps?; contacts?; clearance?; parts?; exclude?', table),
    'contact.check': ('Pairs of parts that touch or overlap in the pose the model is in now, leaving out the pairs that may touch',
                      'clearance?: m; parts?: [label]; exclude?: [[label, label]]', check_contact),
}
