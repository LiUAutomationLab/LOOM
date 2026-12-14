"""Cable travel from one cable and a joint (tool guide TG-014, 2026-12-09). Cable travel sizes a cable across a moving joint from the same route at
two poses (routeA, routeB). Making those two routes by hand meant posing the joint, routing, posing it again and routing again. Now the user picks
the cable (a Cable run, or the route itself), the joint and the joint's two values, and this command makes the two posed copies:

  the chain   every module between the joint and the route: the joint itself, the modules that read it (a port on the moving part, ...) and so
              on up to the route, the ones the route depends on. A module the route does not depend on, or one the joint does not move, is not
              copied: the copies read it as it is.
  a pose      the chain copied once per pose (names ending _poseA, _poseB), each copy reading the other copies of its pose, and the joint's
              copy driven to the pose's value (its angle, or offset for a slider). The copies only feed the routes: the model's outputs stay.
  the travel  a Cable travel on the two posed routes, with the cable's type, motion, diameter, label and colour taken from the Cable run.

The copies are plain modules: an edit of the original route's own values (its via points, its radius) is not carried over to them; running the
command again makes fresh ones (the old ones can be deleted).

  cable.travel   edit: cable (a Cable run or a route module), joint (module), valueA, valueB (texts; a bare number is deg for an angle, mm for
                 an offset), port? (the joint input the values go to), slack? (mm)
"""
from __future__ import annotations

import re
from pathlib import Path

TRAVEL = 'Geometry.Cables.CableTravel'
CABLE_RUN = 'Geometry.Cables.CableRun'
DRIVES = ('angle', 'offset', 'position', 'angle1', 'tilt', 'driverAngle')      # the input that moves a joint, in the order tried
CABLE_KEYS = ('cableType', 'motion', 'outsideDiameter', 'label', 'color', 'material', 'colour')
REFERENCE = re.compile(r'(?<![\w.])([A-Za-z_]\w*)\.\w+')
NUMBER = re.compile(r'\s*[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?\s*')


def _reads(bindings: dict, names: set) -> set:
    return {found for text in bindings.values() for found in REFERENCE.findall(str(text)) if found in names}


def _walk(start: str, edges: dict) -> set:
    seen, stack = set(), [start]
    while stack:
        name = stack.pop()
        for other in edges.get(name, ()):
            if other not in seen:
                seen.add(other)
                stack.append(other)
    return seen


def _value(text, port: str) -> str:
    value = str(text if text is not None else '').strip()
    if not value:
        raise ValueError('Give the joint value at both poses (valueA and valueB)')
    return f'{value.strip()} {"deg" if "angle" in port.lower() or port == "tilt" else "mm"}' if NUMBER.fullmatch(value) else value


def _renamed(text: str, names: dict) -> str:
    return REFERENCE.sub(lambda found: names[found[1]] + found[0][len(found[1]):] if found[1] in names else found[0], str(text))


def travel(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio import studio_commands as sc
    modules = {row['name']: row for row in sc.list_modules(source) if not row.get('suppressed')}
    cable, joint = str(params.get('cable') or '').strip(), str(params.get('joint') or '').strip()
    if cable not in modules:
        raise ValueError(f'Pick the cable (a Cable run) or its route: {cable or "nothing"} is not a step of this model')
    if joint not in modules:
        raise ValueError(f'Pick the joint the cable crosses: {joint or "nothing"} is not a step of this model')
    row = modules[cable]
    kept = {}
    if row['class'] == CABLE_RUN:
        found = re.fullmatch(r'\s*([A-Za-z_]\w*)\.(\w+)\s*', str((row.get('bindings') or {}).get('route') or ''))
        if not found or found[1] not in modules:
            raise ValueError(f'{cable} does not run on a route step: Cable travel needs the route made by a step (Route, Pipe route)')
        route, port = found[1], found[2]
        kept = {key: text for key, text in (row.get('bindings') or {}).items() if key in CABLE_KEYS}
    else:
        route = cable
        outputs = [out for out in sc._method(root, row['class']).get('outputs', []) if out['type'] == 'Route']
        if not outputs:
            raise ValueError(f'{cable} makes no route: pick a Cable run or a route step (Route, Pipe route)')
        port = outputs[0]['name']
    route_class = sc._method(root, modules[route]['class'])
    if not any(out['name'] == port and out['type'] == 'Route' for out in route_class.get('outputs', [])):
        raise ValueError(f'The cable runs on {route}.{port}, which is not a Route: make its route with Route (Pipe route) to size it over the joint')
    joint_inputs = {item['name'] for item in sc._method(root, modules[joint]['class']).get('parameters', [])}
    drive = str(params.get('port') or '').strip() or next((name for name in DRIVES if name in joint_inputs), '')
    if drive not in joint_inputs:
        raise ValueError(f'{joint} has no input {drive or "that moves it"}: give port, the input of the joint the two values go to')
    values = [_value(params.get('valueA'), drive), _value(params.get('valueB'), drive)]
    # the chain: the joint, what reads it, ... up to the route, and only what the route depends on
    names = set(modules)
    reads = {name: _reads(item.get('bindings') or {}, names) for name, item in modules.items()}
    readers = {}
    for name, read in reads.items():
        for other in read:
            readers.setdefault(other, set()).add(name)
    chain = ({joint} | _walk(joint, readers)) & ({route} | _walk(route, reads))
    if route not in chain or joint not in chain:
        raise ValueError(f'The route {route} does not move with {joint}: pick the joint that moves an end of the route (the part a port is on)')
    order = sorted(chain, key=lambda name: modules[name].get('line') or 0)
    changed, made = source, {}
    after = route
    for suffix, value in zip(('poseA', 'poseB'), values):
        copies = {}
        for name in order:
            copies[name] = sc._free_name(changed, f'{name}_{suffix}')
            bindings = {key: _renamed(text, copies) for key, text in (modules[name].get('bindings') or {}).items()}
            if name == joint:
                bindings[drive] = value
            changed, _, result = sc.insert_module(root, changed, {'class': modules[name]['class'], 'name': copies[name], 'bindings': bindings,
                                                                  'after': after, 'separate': True, 'keepOutputs': True})
            copies[name] = after = result['name']
        made[suffix] = copies
    bindings = {'routeA': f'{made["poseA"][route]}.{port}', 'routeB': f'{made["poseB"][route]}.{port}', **kept}
    if params.get('slack') not in (None, ''):
        bindings['slack'] = _value(params['slack'], 'slack')
    if 'motion' not in bindings:
        bindings['motion'] = '"dynamic"'
    name = sc._free_name(changed, f'{cable}_travel')
    changed, _, result = sc.insert_module(root, changed, {'class': TRAVEL, 'name': name, 'bindings': bindings, 'after': after, 'separate': True, 'expose': True})
    copied = len(order)
    return changed, (f'Cable travel {result["name"]}: {route} at {joint}.{drive} = {values[0]} and {values[1]} ({copied} step{"s" if copied > 1 else ""} '
                     f'copied per pose, ending _poseA and _poseB)'), {'name': result['name'], 'poseA': made['poseA'], 'poseB': made['poseB']}
