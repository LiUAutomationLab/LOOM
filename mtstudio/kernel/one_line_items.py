"""A component that stands on one line of the parts list, and the item number of every step of a model (gap audit 2026-12-13, TR-146 and TR-025).

A panel with pressed-in nuts, or any unit that is bought or never taken apart, is one thing to the person who orders it. Its component is marked
One line in parts list (studio/component_marks.py), and an assembly whose parts are all welded together is one without a mark (`welded`): the bodies of one copy are one line, with their summed volume and mass, and equal copies are counted.
"""
from __future__ import annotations

import re

ONE_LINE = 'one_line_in_parts_list'      # on a mesh: {'path', 'name', 'file', 'copied', 'own'} of its component; in an assembly's descriptor: names


def marked(link, chain):
    """What a body keeps of the component that is one line: `copied` when a pattern or a mirror outside it makes copies of it."""
    from mtstudio.kernel.mesh_origin import COPIES, last_name
    path = str(link.get('instance_path') or '')
    outer = next((str(row.get('instance_path')) for row in chain[chain.index(link) + 1:] if COPIES.search(str(row.get('source_path') or ''))), '')
    outer = re.sub(r'\[\d+\]', '[]', outer)      # moved body by body in a loop: the bodies of one unit stay one unit
    file = str(link.get('source_path') or '').removesuffix('.mt')
    return {'path': path, 'name': last_name(path), 'file': '' if file.startswith('Standard Library/') else file, 'copied': outer, 'own': str(chain[0].get('instance_path') or '')}


def one_line_groups(meshes, density=None, skip=lambda mesh: False):
    """({key: row} as bom_groups writes them, {indices of the bodies in them})."""
    from mtstudio.kernel.geometry_export import _form_of, part_columns
    units, turns, used = {}, {}, set()
    for index, mesh in enumerate(meshes):
        unit = mesh.get(ONE_LINE)
        if not isinstance(unit, dict) or skip(mesh):
            continue
        key = (unit['path'], unit['copied'])
        if unit['copied']:      # the same body of the component again is the next copy
            turn = turns.get((*key, unit['own']), 0)
            turns[(*key, unit['own'])] = turn + 1
            key = (*key, turn)
        used.add(index)
        if 'Weld size' not in (mesh.get('properties') or {}):      # its welds are in the weld table, as everywhere
            units.setdefault(key, []).append(index)
    groups = {}
    for (path, *_), members in units.items():
        bodies = [meshes[index] for index in members]
        unit = bodies[0][ONE_LINE]
        weights = [(mesh.get('density') or density) for mesh in bodies]
        volume = sum(mesh.get('volume', 0.0) for mesh in bodies)
        mass = sum(mesh.get('volume', 0.0) * (weight or 0.0) for mesh, weight in zip(bodies, weights))
        materials = sorted({str(mesh.get('material') or '') for mesh in bodies} - {''})
        name = unit['file'].rsplit('/', 1)[-1] or unit['name']
        numbers = {part_columns(mesh)[0] for mesh in bodies}
        same = tuple(sorted((f"{mesh.get('volume', 0.0):.9f}", _form_of(mesh)[2], str(mesh.get('material') or ''), *part_columns(mesh)) for mesh in bodies))
        many = f"{len(bodies)} {'body' if len(bodies) == 1 else 'bodies'}"
        key = (name, 'component', 0.0, (), ', '.join(materials), (numbers.pop() if len(bodies) == 1 else '', name, many + ' that stay together'), (unit['file'] or path, same))
        bounds = [mesh.get('bounds') or [0] * 6 for mesh in bodies]
        size = tuple(round(max(b[k + 3] for b in bounds) - min(b[k] for b in bounds), 6) for k in range(3))
        row = groups.setdefault(key, {'quantity': 0, 'volume': volume, 'size': size, 'density': mass / volume if volume and all(weights) else None, 'parts': []})
        row['quantity'] += 1
        row['parts'] += members
    return groups, used


def items_json(meshes):
    """JSON {'items': {step: [numbers]}}: the numbers in the parts list of what each step of the model makes."""
    import json
    from mtstudio.kernel.cut_items import item_numbers
    from mtstudio.kernel.mesh_origin import chain_of, last_name
    found = {}
    for index, number in item_numbers(meshes).items():
        for link in chain_of(meshes[index])[:-1]:
            if str(link.get('instance_path') or '').count('.') == 1:      # a step of the model itself
                found.setdefault(last_name(link['instance_path']), set()).add(number)
    return json.dumps({'items': {step: sorted(numbers) for step, numbers in found.items()}}).encode('utf-8')
