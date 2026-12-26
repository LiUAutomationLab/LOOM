"""The work steps of a product (Production > Build; export `steps`): what to do, in order, and the tools for it.

First the parts: one step for each part made, with the operations of its route (geometry_route) in order. Then the putting together: each sub-assembly on
its own, the inner ones first, and the product last. In an assembly the parts go on one by one: in the order of its MT code, but a part waits until
something it touches is there. Screws, bolts, nuts and washers are not steps of their own: a stack of them goes in once every part it holds is there, with
the key or spanner its thread size needs. Welds come after the parts they join. A person can move a step up or down (studio/build_order.py); the assembly
then keeps its order in its descriptor, `build_order ["frame", "top"];`, and that order is followed as it stands.

What the model does not say is said: a part that no screw, weld or Fit note holds gets a note, and no way of joining is made up. No torque is given: it
depends on the grade, the friction and what the thread is cut in. Nothing here checks that a part can be reached or moved into its place.
"""
from __future__ import annotations

import csv
import io
import math
import re
from collections import Counter

ORDER = 'build_order'      # in an assembly's descriptor: the names of its components as they go on
COLUMNS = ['step', 'stage', 'do', 'tools', 'minutes', 'note', 'move']
TOUCH = 2.5e-4             # as the fastener check: parts are often drawn a tenth of a millimetre apart
TOOLS = {'Laser cutter': 'laser cutter', 'Waterjet cutter': 'waterjet cutter', 'Punch press': 'punch press, shear', 'Press brake': 'press brake', 'Saw': 'saw with a stop',
         'Machining centre': 'milling machine', 'Lathe': 'lathe', 'CNC router': 'CNC router', '3D printer': '3D printer', 'Moulding press': 'moulding press', 'Welding bay': 'welder, clamps'}
BENCH = (('sand', 'sandpaper'), ('deburr', 'file or deburring tool'), ('support', 'pliers'), ('gate', 'cutters'))
UNSAID = 'the model does not say how it is held'


def _tool(step, centre):
    return TOOLS.get(centre) or next((tool for word, tool in BENCH if word in step.lower()), 'to choose' if centre == 'To decide' else '')


def _joined(words):
    return ', '.join(dict.fromkeys(filter(None, words)))


# ---------------------------------------------------------------- the parts
def make_steps(rows, named, density, query, root):
    """[row] one for each part made of the product table (geometry_build), with the operations of its route; the batch in `do`."""
    from mtstudio.kernel.geometry_route import route_rows
    out = []
    for row in rows:
        if row['make_or_buy'] == 'buy':
            continue
        ops, tools, minutes, notes = [], [], 0.0, []
        for _, _, _, make, step, centre, _, batch, note in route_rows(row['bodies'][:1], density, {**(query or {}), 'quantity': row['batch']}, root)[0]:
            if centre in ('Inspection', 'Dispatch', 'Stores'):
                continue
            ops.append(step if not ops else step[0].lower() + step[1:])
            tools.append(_tool(step, centre))
            minutes += float(batch)
            note = re.sub(r'\b1 (pierce|bend)s\b', r'1 \1', note)
            boxed = step.startswith('Saw') and re.fullmatch(r'[\d.]+( x [\d.]+)+', note)      # the box of a bar that leans is not its size: the stock names the length
            notes.append('' if boxed or note.startswith('0 mm of cut') else note)
        out.append({'stage': 'Make the parts', 'do': f"{row['batch']} x {named(row['bodies'][0]['step_body'])}: {', then '.join(ops) or row['process']}", 'tools': _joined(tools),
                    'minutes': _minutes(minutes), 'note': '; '.join(dict.fromkeys(filter(None, notes))), 'move': ''})
    return out


def _minutes(value):
    return '' if not value else f'{value:.0f}' if value >= 10 else f'{value:.1f}'


# ---------------------------------------------------------------- putting together
def order_of(source: str) -> list[str]:
    """The order an assembly's text keeps."""
    if ORDER not in source:
        return []
    from mtstudio.studio.studio_document import _read_block
    try:
        return re.findall(r'"([^"\\]+)"', _read_block(source, 'descriptor').get(ORDER) or '')
    except ValueError:
        return []


def _hardware(mesh):
    """'screw', 'bolt', 'nut' or 'washer' for a standard one, else ''."""
    from mtstudio.kernel.geometry_hardware import INCH_NAMES, NAMES
    said = (mesh.get('properties') or {}).get('Standard')
    return next((kind for names in (NAMES, INCH_NAMES) for kind, (standard, _) in names.items() if said == standard), '')


def _bead(mesh):
    return 'Weld size' in (mesh.get('properties') or {})


def driver(mesh):
    """What turns this screw, bolt or nut."""
    from mtstudio.kernel.geometry_hardware import BOLTS, NUTS, SCREWS
    kind, thread = _hardware(mesh), str((mesh.get('properties') or {}).get('Thread') or '')
    size = re.split(r'[-x ]', thread)[0]
    if kind == 'screw':
        return f'{SCREWS[size][2]:g} mm hex key' if size in SCREWS else f'hex key for {thread or "the screw"}'
    if kind in ('bolt', 'nut'):
        table = BOLTS if kind == 'bolt' else NUTS
        return f'{table[size][0]:g} mm spanner' if size in table else f'spanner for {thread or "the " + kind}'
    return ''


_touching: dict = {}      # (geometry and place of two bodies) -> whether they touch: kept, so moving a step does not measure the product again


class _Touching:
    """Whether bodies touch, each pair measured once and only when their boxes meet."""

    def __init__(self, meshes):
        self.meshes, self.shapes, self.known = meshes, {}, {}

    def shape(self, index):
        if index not in self.shapes:
            from mtstudio.kernel.geometry_export import _shapes
            pairs, _ = _shapes([self.meshes[index]])
            self.shapes[index] = pairs[0][1] if pairs else None
        return self.shapes[index]

    def pair(self, a, b):
        key = (min(a, b), max(a, b))
        if key not in self.known:
            first, second = (self.meshes[index].get('bounds') for index in key)
            near = bool(first and second) and all(first[i] - TOUCH <= second[i + 3] and second[i] - TOUCH <= first[i + 3] for i in range(3))
            kept = tuple((str(self.meshes[index].get('geometry_id')), tuple(self.meshes[index].get('bounds') or ()), self.meshes[index].get('volume')) for index in key)
            if near and kept in _touching:
                near = _touching[kept]
            elif near and self.shape(a) is not None and self.shape(b) is not None:
                from mtstudio.kernel.true_distance import distance
                measure = distance(self.shape(a), self.shape(b))
                near = not measure.IsDone() or measure.Value() <= TOUCH
                if len(_touching) > 20000:
                    _touching.clear()
                _touching[kept] = near
            self.known[key] = near
        return self.known[key]

    def any(self, some, others):
        return any(self.pair(a, b) for a in some for b in others)


def _under(node, chain, roles):
    """(name, link) of the component of the assembly at `node` that a body belongs to: the Component that groups it, else the outermost step."""
    from mtstudio.kernel.mesh_origin import COMPONENT_FILE
    found = []
    for link in chain:
        path = str(link.get('instance_path') or '')
        if path.startswith(node + '.'):
            segments = [re.sub(r'\[\d+\]', '', word) for word in path[len(node) + 1:].split('.')]
            loops = next((k for k, word in enumerate(segments) if not word.startswith('each_')), len(segments))
            if loops == len(segments) - 1:
                found.append(('.'.join(segments), link))
    return next((row for row in found if row[1].get('source_path') == COMPONENT_FILE), None) or (found[-1] if found else None)


def _assemblies(meshes, roles):
    """The assemblies to put together, the inner ones first: [{node, file, copies, components: [{name, bodies, child}]}]; equal ones are one with copies."""
    from mtstudio.kernel.mesh_origin import chain_of
    from mtstudio.kernel.one_line_items import ONE_LINE
    from mtstudio.kernel.part_recognition import in_bought_folder
    nodes = {}
    for index, mesh in enumerate(meshes):
        chain = chain_of(mesh)
        levels = [(str(chain[-1].get('instance_path') or ''), str(chain[-1].get('source_path') or ''))] if chain else [('', '')]
        for link in reversed(chain[:-1]):
            path = str(link.get('source_path') or '')
            if in_bought_folder(path) or in_bought_folder((mesh.get(ONE_LINE) or {}).get('file') if isinstance(mesh.get(ONE_LINE), dict) else ''):
                break
            if path.startswith('User Library/'):
                if not roles.is_assembly(path):
                    break
                levels.append((str(link['instance_path']), path))
        for depth, (node, file) in enumerate(levels):
            name, link = _under(node, chain, roles) or (str(mesh.get('output_port') or mesh.get('label') or 'body').split('[')[0], None)
            child = levels[depth + 1][0] if depth + 1 < len(levels) else ''
            place = nodes.setdefault(node, {'node': node, 'file': file, 'depth': depth, 'components': {}})
            row = place['components'].setdefault(name, {'name': name, 'bodies': [], 'child': child})
            row['bodies'].append(index)
    return sorted(nodes.values(), key=lambda node: -node['depth'])


def _copies(meshes, bodies):
    """How many times the same bodies come back, moved by a pattern: a sub-assembly put in once and copied."""
    from mtstudio.kernel.mesh_origin import chain_of
    counts = Counter((str((chain_of(meshes[index]) or [{}])[0].get('instance_path')), f"{meshes[index].get('volume', 0.0):.9f}") for index in bodies)
    return math.gcd(*counts.values()) if counts else 1


def _once(meshes, bodies, copies):
    """The bodies of the first copy."""
    from mtstudio.kernel.mesh_origin import chain_of
    if copies < 2:
        return bodies
    key = lambda index: (str((chain_of(meshes[index]) or [{}])[0].get('instance_path')), f"{meshes[index].get('volume', 0.0):.9f}")
    total, seen, out = Counter(map(key, bodies)), Counter(), []
    for index in bodies:
        seen[key(index)] += 1
        if seen[key(index)] <= total[key(index)] // copies:
            out.append(index)
    return out


def _in_order(components, order, touching):
    """[(component, the ones there already that it touches)]: the order a person set as it stands, then the rest as they can be put on."""
    place = {name: k for k, name in enumerate(order)}
    waiting = sorted((row for row in components if row['name'] in place), key=lambda row: place[row['name']])
    rest, out = [row for row in components if row['name'] not in place], []
    held = lambda row: [other for other, _ in out if touching.any(row['bodies'], other['bodies'])]
    for row in waiting:
        out.append((row, held(row)))
    while rest:
        row = next((row for row in rest if held(row)), rest[0]) if out else rest[0]
        out.append((row, held(row)))
        rest.remove(row)
        for twin in [other for other in rest if other['what'] == row['what']]:      # equal ones go on together
            on = held(twin)
            if on:
                out.append((twin, on))
                rest.remove(twin)
    return out


def _amounts(names):
    return ', '.join(f'{count} x {name}' for name, count in names.items())


def _stacks(meshes, bodies, touching):
    """The screws, nuts and washers in stacks that touch each other."""
    left, out = list(bodies), []
    while left:
        stack, look = [], [left.pop(0)]
        while look:
            here = look.pop()
            stack.append(here)
            near = [index for index in left if touching.pair(here, index)]
            left = [index for index in left if index not in near]
            look += near
        out.append(stack)
    return out


def _fit_notes(meshes, bodies):
    return _joined(str((meshes[index].get('properties') or {}).get('Fit') or '') for index in bodies)


def _together(meshes, node, order, counted, touching, loose):
    """([(text, tools, note, names of the components that move)], the hardware that holds only one part of it) of one assembly. `loose` is that of its
    sub-assemblies: a screw drawn with the backrest that holds it to the seat goes in when the two are together."""
    from mtstudio.kernel.mesh_origin import last_name
    for row in node['components'].values():
        row['bodies'] = _once(meshes, row['bodies'], node['copies'])
    beads = [index for row in node['components'].values() for index in row['bodies'] if not row['child'] and _bead(meshes[index]) and not meshes[index].get('part_file')]
    hardware = [index for row in node['components'].values() for index in row['bodies'] if (index in loose if row['child'] else _hardware(meshes[index]))]
    parts = []
    for row in node['components'].values():
        bodies = [index for index in row['bodies'] if index not in beads and index not in hardware]
        if row['child']:
            copies = _copies(meshes, bodies)
            what = {f"{node['names'].get(row['child']) or last_name(row['child'])} (as built above)": copies}
        else:
            what = counted(bodies)
        if bodies:
            parts.append({**row, 'bodies': bodies, 'what': what})
    if len(parts) + len(hardware) < 2:
        return [], hardware
    placed = _in_order(parts, order, touching)
    after = {}      # place in the order -> what goes in once that part is there
    where = {index: k for k, (row, _) in enumerate(placed) for index in row['bodies']}
    at = lambda stack: sorted({k for index, k in where.items() if any(touching.pair(index, item) for item in stack)})
    welded = [(bead, at([bead])) for bead in beads]
    if beads:      # all the welds in one step, once every part they join is there
        after[max((on[-1] for _, on in welded if on), default=len(placed) - 1)] = {('weld', True): [([bead], on) for bead, on in welded]}
    up = []
    for stack in _stacks(meshes, hardware, touching):
        on = at(stack)
        if len(on) < 2 and node['depth'] and node['copies'] < 2:
            up += stack
        else:
            after.setdefault(on[-1] if on else len(placed) - 1, {}).setdefault(('fasten', bool(on)), []).append((stack, on))
    joined = {k for groups in after.values() for (_, touches), rows in groups.items() if touches for _, on in rows for k in on[1:]}      # held to something that is there already
    out, k = [], 0
    while k < len(placed):
        row, on = placed[k]
        run = [k]      # equal parts one after the other are one step
        while run[-1] + 1 < len(placed) and placed[run[-1] + 1][0]['what'] == row['what'] and bool(placed[run[-1] + 1][1]) == bool(on):
            run.append(run[-1] + 1)
        names = Counter()
        for j in run:
            names.update(placed[j][0]['what'])
        onto = list(dict.fromkeys(name for j in run for other in placed[j][1] for name in other['what'] if name not in names))
        fits = _fit_notes(meshes, [index for j in run for index in placed[j][0]['bodies']]) if not row['child'] else ''
        note = [fits]
        if k and not on:
            note.append('it touches nothing that is there yet')
        elif k and not fits and not set(run) & joined:
            note.append(UNSAID)
        text = f'Start with {_amounts(names)}' if not k else f"Put {_amounts(names)}" + (f" on {', '.join(onto[:3])}{' and more' if len(onto) > 3 else ''}" if onto else ' in place')
        out.append((text, 'clamps, square' if beads and set(run) & joined and not fits else '', '; '.join(filter(None, note)), [placed[j][0]['name'] for j in run]))
        k = run[-1] + 1
        done = {}
        for j in run:
            for key, rows in after.get(j, {}).items():
                done.setdefault(key, []).extend(rows)
        for (kind, touches), rows in done.items():
            items = [index for stack, _ in rows for index in stack]
            to = list(dict.fromkeys(name for _, on in rows for j in on for name in placed[j][0]['what']))
            if kind == 'weld':
                length = sum(float(re.match(r'[\d.]+', str(meshes[index]['properties'].get('Weld length') or '0'))[0]) for index in items)
                ways = _joined(str(meshes[index]['properties'].get('Process') or '') for index in items)
                out.append((f'Weld: {len(items)} beads, {length:.0f} mm in all', f'{ways} welder, clamps, square'.strip(), 'tack every joint and check it is square before the full welds', []))
            else:
                text = f"Fasten {' to '.join(to[:2]) if len(to) == 2 else ', '.join(to)} with {_amounts(counted(items))}" if to else f'Fit {_amounts(counted(items))}'
                out.append((text, _joined(sorted({driver(meshes[index]) for index in items})), '' if touches else 'these touch no part', []))
    return out, up


def build_steps(meshes, density=None, query=None, root=None):
    """(rows, notes, moves): the rows as COLUMNS; `moves` has for each row None or {file, order, names}, what a move of that step changes."""
    from pathlib import Path
    from mtstudio.kernel.geometry_build import _placed, build_rows
    from mtstudio.kernel.geometry_cost import shop_profile
    from mtstudio.kernel.geometry_export import with_part_files, without_flats
    from mtstudio.kernel.mesh_origin import Roles, listed
    meshes = without_flats(listed(meshes))
    if root is not None and not any(mesh.get('part_file') for mesh in meshes):
        meshes = with_part_files(meshes, root)
    meshes = [{**mesh, 'step_body': index} for index, mesh in enumerate(meshes)]
    roles, made = Roles(root or '.'), shop_profile(query)['quantity']
    label, table = {}, build_rows(meshes, density, query, root)[0]
    for row in table:
        name = re.sub(r'\.0 mm$', ' mm', row['stock']) if row['part'] and row['stock'].startswith(row['part'] + ',') else row['part']
        said = re.split(r'[;,]', row['description'])[0]
        if said and not said.startswith('piece of') and len(said) <= 40:
            name = f'{name} {said}'
        label.update({body['step_body']: name for body in row['bodies']})
    named = lambda index: label.get(index) or re.split(r'[./]', str(meshes[index].get('part_file') or meshes[index].get('label') or 'part'))[-1]

    def counted(bodies):
        groups = {}
        for index in bodies:
            if not _bead(meshes[index]):
                groups.setdefault(named(index), []).append(index)
        return {name: _placed(meshes, group, roles) if meshes[group[0]].get('part_file') else len(group) for name, group in groups.items()}

    rows = make_steps(table, named, density, query, root)
    moves = [None] * len(rows)
    nodes, touching, built, names, loose = _assemblies(meshes, roles), _Touching(meshes), {}, {}, set()
    for node in nodes:      # the inner ones first
        bodies = [index for row in node['components'].values() for index in row['bodies']]
        node['copies'], node['names'] = _copies(meshes, bodies) if node['depth'] else 1, names
        name = names[node['node']] = re.sub(r'\.mt$', '', node['file'].rsplit('/', 1)[-1])
        same = (node['file'], tuple(sorted((component, tuple(sorted(f"{meshes[index].get('volume', 0.0):.9f}" for index in row['bodies']))) for component, row in node['components'].items())))
        path, copies = Path(root or '.') / node['file'], node['copies']
        order = order_of(path.read_text(encoding='utf-8')) if node['file'] and path.is_file() else []
        node['set'] = bool(order)
        node['steps'], up = _together(meshes, node, order, counted, touching, loose)
        loose |= set(up)
        if same in built:
            built[same]['times'] += copies
        else:
            built[same] = {**node, 'title': name if node['depth'] else 'the product', 'times': copies}
    for node in built.values():
        times, steps = node['times'], node['steps']
        can = [k for k, step in enumerate(steps) if step[3]]
        full = [name for step in steps for name in step[3]]
        for k, (text, tools, note, names_here) in enumerate(steps):
            move = ' '.join(way for way, there in (('up', names_here and k != can[0]), ('down', names_here and k != can[-1])) if there) if node['file'].startswith('User Library/') and can else ''
            where = can.index(k) if names_here else 0
            rows.append({'stage': f"Put together {node['title']}" + (f' ({times * made} of them)' if times * made > 1 else ''), 'do': text, 'tools': tools, 'minutes': '', 'note': note, 'move': move})
            moves.append({'file': node['file'], 'order': full, 'names': names_here, 'before': steps[can[where - 1]][3] if where else [],
                          'after': steps[can[where + 1]][3] if where + 1 < len(can) else []} if move else None)
    for number, row in enumerate(rows, 1):
        row['step'] = number
    notes = [f'{len(rows)} steps for {made} product(s).', *(['An order you set is used.'] if any(node['set'] for node in built.values()) else []), 'Times are estimates from the shop profile, for the parts of the whole batch. Putting together has no time: the model does not say.',
             'The order is worked out from which parts touch. It is not checked that a part or a tool can get to its place, and no torque is given.']
    return rows, notes, moves


def steps_csv(meshes, density=None, query=None, root=None):
    rows, notes, _ = build_steps(meshes, density, query, root)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(COLUMNS)
    writer.writerows([[row[column] for column in COLUMNS] for row in rows])
    for note in notes:
        writer.writerow([f'# {note}'])
    return out.getvalue().encode('utf-8')
