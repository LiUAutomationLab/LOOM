"""Couple two joints by clicking them (gap audit 2026-12-13, AS-062, AS-053): the second one then moves with the first.

A coupling was made by typing: the driver's angle had to read a parameter, a motion link had to read that parameter, and the follower's angle had to read the
link. One command writes all three. What both joints stand at now is kept: nothing jumps when they are coupled.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

WAYS = {'gear': ('deg', 'deg'), 'belt': ('deg', 'deg'), 'linear': ('mm', 'mm'), 'rack': ('deg', 'mm'), 'screw': ('deg', 'mm')}
WORDS = {'deg': 'turns', 'mm': 'slides'}


def _part(module):
    found = re.match(r'\s*\[?\s*([A-Za-z_]\w*)\.', str((module.get('bindings') or {}).get('solid') or (module.get('bindings') or {}).get('solids') or ''))
    return found[1] if found else ''


def joints(source: str) -> list[dict]:
    """The joints whose own value can be read or set: [{name, class, part, ways: ['turns', 'slides'], follows: a joint input that is a formula}]."""
    from mtstudio.motion.joint_drag import free_values
    from mtstudio.studio import studio_commands as sc
    found = []
    for module in sc.list_modules(source):
        if module.get('suppressed') or not module.get('class'):
            continue
        rows, formulas = free_values(source, module)
        if rows or formulas:
            units = [row['unit'] for row in rows] + ['mm' if port.startswith('offset') else 'deg' for port in formulas]
            found.append({'name': module['name'], 'class': module['class'], 'part': _part(module), 'ways': sorted({WORDS[unit] for unit in units}, reverse=True), 'follows': formulas})
    return found


def _number(params, key, default, what):
    try:
        value = float(params.get(key) if params.get(key) not in (None, '') else default)
    except (TypeError, ValueError):
        raise ValueError(f'{what} is a number') from None
    if not math.isfinite(value):
        raise ValueError(f'{what} is a number')
    return value


def _reads(modules: dict, text: str) -> set[str]:
    """The parameters (inputs.x) a value reads, through the modules it names too."""
    found, seen, todo = set(), set(), [text]
    while todo:
        now = todo.pop()
        found.update(re.findall(r'\binputs\.\w+', now))
        for name in re.findall(r'\b([A-Za-z_]\w*)\.', now):
            if name in modules and name not in seen:
                seen.add(name)
                todo.extend(str(value) for value in (modules[name].get('bindings') or {}).values())
    return found


def _body(module):
    """The body a joint moves, as its binding names it: `wheel.solid`."""
    found = re.match(r'\s*\[?\s*([A-Za-z_]\w*\.\w+)', str((module.get('bindings') or {}).get('solid') or (module.get('bindings') or {}).get('solids') or ''))
    return found[1] if found else ''


def _read_ratio(root, source, source_path, gears, relation, name):
    """(the file with a GearRatio step that reads the teeth of both bodies, the ratio it gives now: the follower keeps its place when the two are coupled)."""
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    source = sc.insert_module(root, source, {'class': 'Geometry.Joints.GearRatio', 'name': name,
                                             'bindings': {'driver': gears[0], 'follower': gears[1], **({'kind': '"belt"'} if relation == 'belt' else {})}})[0]
    result = evaluate_library_workspace(root, {'source_path': source_path, 'source': source, 'parameter_values': {}})
    wire = result.get('wireframe') or {}
    for row in wire.get('program_trace') or []:
        if str(row.get('instance_path') or '').split('.')[-1] == name and (row.get('outputs') or {}).get('ratio') is not None:
            return source, float(row['outputs']['ratio'])
    raise ValueError(str(result.get('compilation_error') or result.get('evaluation_error') or wire.get('error') or 'The teeth of the two parts could not be read: type them'))


def couple(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """joint.couple: {driver, follower: joint names; relation: gear | belt | linear | rack | screw; ratio, or driverTeeth and followerTeeth; travel: mm a turn (screw);
    radius: mm (rack); fromParts: the ratio is read from the teeth of the two parts (gear, belt)}."""
    from mtstudio.motion.joint_drag import free_values
    from mtstudio.studio import studio_commands as sc
    driver, follower, relation = (str(params.get(key) or '').strip() for key in ('driver', 'follower', 'relation'))
    if relation not in WAYS:
        raise ValueError(f'relation is one of {", ".join(WAYS)}')
    if not driver or not follower or driver == follower:
        raise ValueError('Click two joints: the one that drives, then the one that follows')
    modules = {row['name']: row for row in sc.list_modules(source)}
    ends = []
    for name, unit in ((driver, WAYS[relation][0]), (follower, WAYS[relation][1])):
        if name not in modules:
            raise ValueError(f'There is no joint {name}')
        rows, formulas = free_values(source, modules[name])
        row = next((row for row in rows if row['unit'] == unit), None)
        formula = next((port for port in formulas if ('mm' if port.startswith('offset') else 'deg') == unit), None)
        if not row and not formula:
            raise ValueError(f'{name} does not {"turn" if unit == "deg" else "slide"}, so it cannot take part in a {relation} coupling' if rows or formulas
                             else f'{name} has no angle or offset of its own to couple')
        ends.append((name, row, formula))
    (_, leads, lead_formula), (_, follows, follow_formula) = ends
    if follow_formula and not follows:
        raise ValueError(f'{follower} already follows {modules[follower]["bindings"][follow_formula]}: take that out first')
    teeth = [int(_number(params, key, 0, 'The number of teeth')) for key in ('driverTeeth', 'followerTeeth')]
    ratio = _number(params, 'ratio', 1, 'The ratio')
    gears = [_body(modules[name]) for name in (driver, follower)] if params.get('fromParts') and relation in ('gear', 'belt') else []
    if gears:
        if not all(gears):
            raise ValueError(f'{driver if not gears[0] else follower} does not say which part it moves: type the teeth instead')
        reads = sc._free_name(source, f'{follower}_teeth')
        source, ratio = _read_ratio(root, source, str(params.get('source_path') or ''), gears, relation, reads)
        teeth = [0, 0]
    if relation in ('gear', 'belt') and any(teeth):
        if min(teeth) <= 0:
            raise ValueError('Give the teeth of both gears, or neither and the ratio')
        ratio = teeth[0] / teeth[1]
    if relation == 'gear' and not gears:
        ratio = -ratio
    length = _number(params, 'radius', 0, 'The pitch radius') / 1000 if relation == 'rack' else _number(params, 'travel', 0, 'The travel') / 1000 / (2 * math.pi) if relation == 'screw' else 0.0
    if relation in ('rack', 'screw') and abs(length) < 1e-9:
        raise ValueError('Give the pitch radius of the pinion' if relation == 'rack' else 'Give the travel for one turn')
    if abs(ratio) < 1e-12:
        raise ValueError('The ratio is not 0')
    text = lead_formula and str(modules[driver]['bindings'][lead_formula]).strip()
    now = None      # a driver that is itself a formula: what it stands at is not known here
    if leads:
        now = leads['value']
        if 'parameter' in leads:
            text = f'inputs.{leads["parameter"]}'
        else:
            kind, word = ('Angle', 'angle') if leads['unit'] == 'deg' else ('Length', 'offset')
            taken = {row['name'] for row in sc.list_parameters(source)} | set(modules)
            name, count = f'{driver}_{word}', 2
            while name in taken:
                name, count = f'{driver}_{word}_{count}', count + 1
            from mtstudio.motion.joint_drag import _text
            source = sc._declare(source, name, kind, _text(leads, now))
            text = f'inputs.{name}'
            source = sc.edit_module(root, source, {'name': driver, 'bindings': {leads['port']: text}})[0]
    if follows.get('parameter') and f'inputs.{follows["parameter"]}' in _reads(modules, text):
        raise ValueError(f'{driver} already moves with {follows["parameter"]}, the value {follower} reads: they would go round in a ring')
    link = sc._free_name(source, f'{follower}_link')
    bindings = {'driverAngle' if WAYS[relation][0] == 'deg' else 'driverLength': text}
    if relation in ('rack', 'screw'):
        bindings.update({'ratio': '0', 'perRadian': f'{1000 * length:.10g} mm'})
        moved, unit, offset = length * (now or 0.0), 'mm', 'offsetLength'
    else:
        bindings['ratio'] = f'{int(teeth[0]) * (-1 if relation == "gear" else 1)} / {teeth[1]}' if any(teeth) and relation in ('gear', 'belt') else f'{ratio:.10g}'
        moved, unit = ratio * (now or 0.0), follows['unit']
        offset = 'offsetAngle' if unit == 'deg' else 'offsetLength'
    if gears:      # the number stays in the parts: change the teeth and the motion follows
        bindings['ratio'] = f'{reads}.ratio'
    rest = follows['value'] - moved if now is not None else 0.0
    if abs(rest) > 1e-9:
        if unit == 'deg':
            rest = math.remainder(rest, 2 * math.pi)
        bindings[offset] = f'{math.degrees(rest):.10g} deg' if unit == 'deg' else f'{1000 * rest:.10g} mm'
    source = sc.insert_module(root, source, {'class': 'Geometry.Joints.MotionLink', 'name': link, 'bindings': bindings})[0]
    source = sc.edit_module(root, source, {'name': follower, 'bindings': {follows['port']: f'{link}.{"angle" if follows["unit"] == "deg" else "length"}'}})[0]
    note = '' if now is not None else f' {follower} starts from where {driver} stands.'
    return source, f'{follower} now follows {driver}.{note}', {'name': link}


READ_COMMANDS = {'joint.list': ('The joints that turn or slide, and which follow another', '', lambda root, payload: {'joints': joints(payload['source'])})}
EDIT_COMMANDS = {'joint.couple': ('Make one joint follow another: gears, a belt, two sliders, a rack or a screw',
                                  'driver, follower: joint names; relation: gear | belt | linear | rack | screw; ratio, or driverTeeth and followerTeeth, or fromParts: true to read the teeth of the two parts; radius: mm (rack); travel: mm a turn (screw)',
                                  couple)}
