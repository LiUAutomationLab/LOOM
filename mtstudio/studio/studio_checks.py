"""The Review checks added on 2026-12-13, as studio_analysis answers: colour by value, 3D print check, symmetry, tolerance stack-up, watched values.

The numbers come from the same kernel code the agents' evaluators use (mtstudio/harness/check_evaluators.py). studio_analysis.run_analysis calls these.
"""
from __future__ import annotations

from pathlib import Path

from mtstudio.studio.studio_analysis import _float, _overlay_mesh, _vector

RED, BLUE, GREEN = '#d9453b', '#2f6fd6', '#3aa05a'
BY = {'mass': ('Mass', 'kg'), 'density': ('Density', 'kg/m3'), 'volume': ('Volume', 'm3'), 'area': ('Surface area', 'm2'), 'size': ('Largest size', 'm'), 'material': ('Material', '')}
MATERIAL_COLOURS = ('#4c78a8', '#f58518', '#54a24b', '#b279a2', '#e0c341', '#72b7b2', '#9d755d', '#ff9da6', '#7f7f7f', '#d67195', '#439894', '#b79a20')


def by_value(bodies, options):
    """Every body in one colour by a number of its own (mass, density, volume, area, size) or by its material."""
    from mtstudio.kernel.geometry_body_checks import body_value
    from mtstudio.kernel.geometry_surface_quality import analysis_mesh
    by = str(options.get('by') or 'mass')
    if by not in BY:
        raise ValueError('by must be one of: ' + ', '.join(BY))
    label, unit = BY[by]
    rows = [(body, name, shape, body_value(shape, mesh, by)) for body, name, mesh, shape in bodies]
    known = [value for *_, value in rows if value is not None]
    unknown = len(rows) - len(known)
    if by == 'material':
        names = sorted(set(known), key=lambda name: (-known.count(name), name))
        classes = [{'label': f'{name} ({known.count(name)})', 'color': MATERIAL_COLOURS[i % len(MATERIAL_COLOURS)]} for i, name in enumerate(names)] + (
            [{'label': f'No material ({unknown})', 'color': '#c9ced1'}] if unknown else [])
        legend, shade = {'type': 'classes', 'classes': classes}, lambda value: names.index(value) if value is not None else len(names)
        summary = [['Materials', len(names), ''], ['Bodies without a material', unknown, '']]
    else:
        legend, shade = {'type': 'range', 'min': min(known, default=0.0), 'max': max(known, default=0.0), 'unit': unit, 'label': label}, lambda value: value
        summary = [['Largest', max(known, default=None), unit], ['Smallest', min(known, default=None), unit]]
        if by in ('mass', 'volume', 'area'):
            summary.append(['Together', sum(known), unit])
        if unknown:
            summary.append(['Not known (no material)', unknown, ''])
    meshes = []
    for body, _, shape, value in rows:
        tone = shade(value)
        meshes.append(_overlay_mesh(body, analysis_mesh(shape, lambda node, tone=tone: tone, angular=0.4)) if tone is not None else None)
    key = {'kg': 'value_kg', 'm3': 'value_m3', 'm2': 'value_m2', 'm': 'value_m'}.get(unit, 'value')
    total = sum(known) if by in ('mass', 'volume', 'area') else 0
    table = [{'body': name, key: value, **({'share': f'{value / total * 100:.1f} %' if value is not None else ''} if total else {})}
             for _, name, _, value in sorted(rows, key=lambda row: (row[3] is None, -row[3] if isinstance(row[3], (int, float)) else 0, str(row[3]), row[1]))]
    return {'title': f'Colour by {label.lower()}', 'summary': summary, 'rows': table, 'columns': list(table[0]) if table else [], 'overlay': {'meshes': [mesh for mesh in meshes if mesh], 'legend': legend}}


def print_checks(bodies, options):
    from mtstudio.kernel.geometry_print_check import CLASSES, print_check
    up, wall = _vector(options.get('up'), (0, 0, 1)), max(_float(options.get('minimum'), 0.0), 0.0) or None
    bed = options.get('bed') if isinstance(options.get('bed'), (list, tuple)) and len(options['bed']) == 3 else None
    bed = [max(_float(side, 0.0), 0.0) for side in bed] if bed else None
    rows, meshes, markers = [], [], []
    for number, (body, name, _, shape) in enumerate(bodies, 1):
        found = print_check(shape, up, limit_deg=min(max(_float(options.get('limit_deg'), 45.0), 1.0), 89.0), minimum_wall=wall, bed=bed)
        meshes.append(_overlay_mesh(body, found['mesh']))
        problems = []
        if found['support_area_m2'] > 1e-8:
            problems.append('needs support')
            markers.append({'at': found['at_m'], 'label': str(number), 'color': RED, 'row': number})
        if found['bed_contact_m2'] <= 1e-9:
            problems.append('stands on an edge or a point')
        if found.get('thin_points'):
            problems.append('a wall is too thin')
            markers.append({'at': found['min_wall_at_m'], 'label': f'{number} thin', 'color': '#e8b030', 'row': number})
        if found.get('fits') is False:
            problems.append('too big for the printer')
        rows.append({'no': number, 'body': name, 'problems': problems, 'support_area_m2': found['support_area_m2'], 'support_volume_m3': found['support_volume_m3'], 'bed_contact_m2': found['bed_contact_m2'],
                     'height_m': found['height_m'], 'better_up': found['better_up'], **({'min_wall_m': found['min_wall_m']} if wall else {}),
                     'at_m': found['at_m'] if found['support_area_m2'] > 1e-8 else found.get('min_wall_at_m'), 'reach_m': max(found['height_m'], 0.005)})
    rows.sort(key=lambda row: (-len(row['problems']), -row['support_area_m2']))
    ready = sum(1 for row in rows if not row['problems'])
    summary = [['Print as they are' if len(rows) > 1 else 'Prints as it is', ready if len(rows) > 1 else bool(ready), ''], ['Area that needs support', sum(row['support_area_m2'] for row in rows), 'm2'],
               ['Support, about', sum(row['support_volume_m3'] for row in rows), 'm3']]
    if wall:
        summary.append(['Thinnest wall', min((row['min_wall_m'] for row in rows if row['min_wall_m'] is not None), default=None), 'm'])
    return {'title': '3D print check', 'summary': summary, 'rows': rows, 'columns': ['no', 'body', 'support_area_m2', 'bed_contact_m2'],
            'overlay': {'meshes': meshes, 'markers': markers, 'legend': {'type': 'classes', 'classes': CLASSES}}}


def _plane_name(normal):
    for name, axis in (('YZ', 0), ('XZ', 1), ('XY', 2)):
        if abs(normal[axis]) > 1 - 1e-7:
            return f'Parallel to {name}'
    return 'Tilted plane, normal ' + ', '.join(f'{c:.3g}' for c in normal)


def symmetry_planes(bodies, options):
    from mtstudio.kernel.geometry_section_properties import plane_axes
    from mtstudio.kernel.geometry_symmetry import TOLERANCE, symmetry
    from mtstudio.kernel.geometry_analysis import _box_of
    found = symmetry([(name, shape) for _, name, _, shape in bodies], max(_float(options.get('tolerance'), TOLERANCE), 1e-7))
    boxes = [_box_of(shape) for *_, shape in bodies]
    low, high = [min(box[i] for box in boxes) for i in range(3)], [max(box[i + 3] for box in boxes) for i in range(3)]
    corners = [[(low, high)[i >> k & 1][k] for k in range(3)] for i in range(8)]
    rows, lines, markers = [], [], []
    for number, plane in enumerate(found['planes'], 1):
        u, v, _ = plane_axes(plane['normal'])
        at, reach = plane['point_m'], []
        for axis in (u, v):
            along = [sum((c - p) * a for c, p, a in zip(corner, at, axis)) for corner in corners]
            reach.append((min(along) * 1.08, max(along) * 1.08))
        frame = [[p + a * s + b * t for p, a, b in zip(at, u, v)] for s, t in ((reach[0][0], reach[1][0]), (reach[0][1], reach[1][0]), (reach[0][1], reach[1][1]), (reach[0][0], reach[1][1]))]
        lines.append({'points': [*frame, frame[0]], 'color': {'symmetric': GREEN, 'nearly': '#e8913a'}.get(plane.get('level'), '#9aa4ad'), 'width': 2, 'row': number})
        if plane['at_m']:
            markers.append({'at': plane['at_m'], 'label': str(number), 'color': RED, 'row': number})
        rows.append({'no': number, 'plane': _plane_name(plane['normal']), **plane, 'reach_m': max(h - l for l, h in zip(low, high)) * 0.2})
    count = lambda level: sum(1 for row in rows if row.get('level') == level)
    # audit REV-003: "nearly" only when little differs; the other planes tried are counted apart. REV-001: say whether the shape itself was checked.
    summary = [['Planes of symmetry', count('symmetric'), ''], ['Nearly symmetric', count('nearly'), ''], ['Tried, not symmetric', count('not'), ''],
               ['Checked on the exact shape', {'all': 'yes', 'some': 'some planes (time ran out)', 'none': 'no: too many bodies, sampled points only'}.get(found.get('exact'), 'yes'), '']]
    return {'title': 'Symmetry', 'summary': summary, 'rows': rows, 'columns': ['no', 'plane', 'level'], 'exact': found.get('exact'),
            'overlay': {'lines': lines, 'markers': markers, 'ghost': bool(rows), **({'legend': {'type': 'classes', 'classes': [{'label': 'Symmetric', 'color': GREEN}, {'label': 'Nearly', 'color': '#e8913a'}, {'label': 'Not symmetric', 'color': '#9aa4ad'}]}} if rows else {})}}


def _text(root, path, source):
    return source if source is not None else (Path(root) / path).read_text(encoding='utf-8-sig')


def stack_up(root, path, options, source=None):
    """The project's tolerance stacks and the one being looked at (`stack`: the rows as typed, or `name`: a saved one), worked out."""
    from mtstudio.harness import guards, tolerance_stack as stacks
    project = guards.project_of(path)
    text = _text(root, path, source)
    saved, sizes, (held, general) = stacks.read(root, project) if project else [], stacks.parameter_sizes(text), stacks.held_tolerances(text)
    if options.get('between'):      # the two faces of a gap: the chain between them, proposed from the parts that touch (DM-139)
        from mtstudio.harness.stack_from_model import chain
        from mtstudio.kernel.geometry_export import evaluated_meshes
        from mtstudio.studio.studio_analysis import _bodies
        meshes, _ = evaluated_meshes(Path(root), path) if source is None else evaluated_meshes(Path(root), path, source)
        from mtstudio.studio.stack_tolerances import with_tolerances
        return {'title': 'Tolerance stack-up', 'proposed': with_tolerances(root, path, source, chain(_bodies(meshes, None)[0], options['between']), meshes)}
    stack = options.get('stack')
    if not stack and options.get('name'):
        stack = next((row for row in saved if row['name'] == options['name']), None)
    out = {'title': 'Tolerance stack-up', 'stacks': saved, 'parameters': [{'name': name, 'size_m': size, **({'tolerance': held[name]} if name in held else {})} for name, size in sizes.items()], 'general': general, 'can_save': bool(project), 'summary': []}
    if not stack:
        return out
    out['found'] = stacks.solve(stacks.clean({'name': 'Stack', **stack}), sizes, held, general)
    return out


def quality(root, path, options, source=None):
    """How well the model is built (harness/build_quality.py): the sizes changed on copies, the steps read, a score and the faults."""
    from mtstudio.harness import build_quality, builtin  # noqa: F401  (registers the evaluators it asks)
    card = build_quality.review(root, path, _text(root, path, source), seconds=min(max(_float(options.get('seconds'), 60.0), 1.0), 900.0), resized=options.get('resize') is not False)
    return {'title': 'Build quality', 'summary': [], **card}


def watched(root, path, options, source=None):
    """The watched values of this model, measured now. `list`: only what is watched and what can be, without building anything."""
    from mtstudio.harness import guards, watches
    from mtstudio.harness.evaluators import Context
    project = guards.project_of(path)
    rows = watches.read(root, project, path) if project else []
    out = {'title': 'Watched values', 'summary': [], 'can_save': bool(project)}
    if options.get('list'):
        from mtstudio.harness import builtin, evaluators  # noqa: F401
        known = [evaluators.describe(evaluators.REGISTRY[key]) for key in sorted(evaluators.REGISTRY) if key != 'watch.values' and 'network' not in evaluators.REGISTRY[key].requires]
        return {**out, 'rows': rows, 'known': known}
    found = watches.check(Context(root, path, source=source), rows) if rows else []
    return {**out, 'rows': found, 'out_of_range': sum(1 for row in found if row['state'] in ('low', 'high', 'wrong')), 'unknown': sum(1 for row in found if row['state'] == 'unknown')}
