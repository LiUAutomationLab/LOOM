"""Right after a mate: does the part it moved now sit inside any other part (gap audit GAP-075, AS-128, 2026-12-13)? A mate was only compared with its
own parent, so a shaft seated on a bush went 10 mm into the plate under it and nothing was said.

The app asks for this after a mate, joint or placement is made or changed (analysis kind `near-clash`), beside the build, so nothing waits for it. Only the
part the mate moved is measured, against the parts whose boxes meet it, for SECONDS at most. Told are overlaps that are neither expected (a thread in its
hole, two bodies of one part), accepted in the project's Interference list, nor already told by the mate itself."""
from __future__ import annotations

import time

SECONDS = 4.0


def near_clash(root, path, source, bodies, options, warnings=()):
    from mtstudio.harness import allowances, guards
    from mtstudio.kernel.geometry_analysis import _box_of, _boxes_overlap
    from mtstudio.kernel.geometry_mate_check import OVERLAP_FLOOR, OVERLAP_SHARE
    from mtstudio.kernel.interference import body_info, clash, volume
    from mtstudio.kernel.mesh_origin import last_name, mark_parts, top_link
    module = str(options.get('module') or '').strip()
    moved, parent = _sides(source, module)
    empty = {'title': 'Clash after a mate', 'module': module, 'rows': [], 'columns': ['a', 'b', 'overlap_m3'], 'truncated': False}
    if not moved:
        from mtstudio.studio.member_clash import member_clash      # a frame member made beside others (audit TR-008)
        return {**empty, **(member_clash(source, module, bodies) or {})}
    told = any('overlaps its parent' in str(text) for text in warnings)
    meshes = mark_parts([mesh for _, _, mesh, _ in bodies], root)
    places = [last_name((top_link(mesh) or {}).get('instance_path')) or label.split('[')[0] for mesh, (_, label, _, _) in zip(meshes, bodies)]
    shapes, boxes = {}, {}
    for number, (_, _, _, shape) in enumerate(bodies):
        shapes[number], boxes[number] = shape, _box_of(shape)
    info = {number: {**body_info({**mesh, 'id': str(mesh.get('id') or number)}), 'part': ''} for number, mesh in enumerate(meshes)}
    try:
        project = guards.project_of(path)
        rules = allowances.read(root, project) if project else []
    except ValueError:
        rules = []
    started, found, cut = time.monotonic(), {}, False
    for a in (number for number, place in enumerate(places) if place == moved):
        for b, place in enumerate(places):
            if place == moved or (told and place == parent) or meshes[a].get('reference_only') or meshes[b].get('reference_only') or not _boxes_overlap(boxes[a], boxes[b], 0.0):
                continue
            if time.monotonic() - started > SECONDS:
                cut = True
                break
            hit = clash(info, shapes, a, b)
            if not hit or hit['expected']:
                continue
            size = hit['volume'] * 1e-9
            if size <= max(OVERLAP_FLOOR, OVERLAP_SHARE * min(volume(shapes[a]), volume(shapes[b]))):
                continue
            if rules and allowances.judge({'a': bodies[a][1], 'b': bodies[b][1], 'overlap_m3': size}, rules)[0] == 'accepted':
                continue
            row = found.setdefault(place, {'a': moved, 'b': place, 'overlap_m3': 0.0, 'at_m': [value / 1000 for value in hit['at']]})
            row['overlap_m3'] += size
    return {**empty, 'rows': sorted(found.values(), key=lambda row: -row['overlap_m3']), 'truncated': cut}


def _sides(source, module):
    """(the part the mate, joint or placement `module` moved, the part it was mated onto), by their names in the assembly."""
    from mtstudio.studio.assembly_mates import record
    from mtstudio.studio.studio_commands import list_modules
    if not module or not source:
        return None, None
    rows = record(list_modules(source), source)
    mate = next((row for row in rows['mates'] if row['name'] == module), None)
    if mate is not None:
        return mate.get('part'), mate.get('parent')
    return (module, None) if any(row['name'] == module for row in rows['components']) else (None, None)
