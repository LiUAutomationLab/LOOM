"""Evaluators over the Review checks of 2026-12-13: section properties, tolerance stacks, 3D printing, symmetry, gaps and walls, watched values.

The Analysis workspace shows the same analyses to a person (mtstudio/studio/studio_checks.py); both call the same kernel code.
"""
from __future__ import annotations

from mtstudio.harness.evaluators import Evaluator, NotApplicable, Output, finding, measurement, register, solid_at

PLANES = {'XY': (0.0, 0.0, 1.0), 'YZ': (1.0, 0.0, 0.0), 'XZ': (0.0, 1.0, 0.0)}


def _parts(context, body=''):
    """[(name, shape, mesh)] of the model, only the body named `body` when one is (its name, or a wildcard as in the allowances)."""
    import fnmatch
    parts, _ = context.parts()
    rows = [(str(mesh.get('label') or mesh.get('id')), shape, mesh) for mesh, shape in parts]
    if body:
        named = [row for row in rows if row[0].lower() == body.lower()] or [row for row in rows if fnmatch.fnmatchcase(row[0].lower(), body.lower())]
        if not named:
            raise NotApplicable(f'The model has no body {body}. It has: {", ".join(name for name, _, _ in rows[:20])}.')
        rows = named
    if not rows:
        said = context.built()[1]
        raise NotApplicable('The model produced nothing to measure.' + (f' The build says: {str(said[0])[:200]}' if said else ''))
    return rows


def _mm(point):
    return '(' + ', '.join(f'{c * 1000:.3g}' for c in point) + ') mm'


def _section(context, plane, at, body):
    from mtstudio.kernel.geometry_measure import section
    from mtstudio.kernel.geometry_section_properties import section_properties
    normal = PLANES.get(str(plane).strip().upper())
    if normal is None:
        raise ValueError('plane is XY, YZ or XZ.')
    cuts = [section(shape, [c * at for c in normal], normal) for _, shape, _ in _parts(context, body)]
    cuts = [cut for cut in cuts if cut['face'] is not None]
    if not cuts:
        raise NotApplicable(f'The {plane} plane at {at * 1000:g} mm cuts no material.')
    found = section_properties([cut['face'] for cut in cuts], normal, [point for cut in cuts for line in cut['lines'] for point in line])
    a, b = found['axis_names']
    return [measurement('section_area', found['area_m2'], 'm2', note=f'{len(cuts)} bodies cut, taken as one bonded section; its centroid is at {_mm(found["centroid_m"])}.'),
            measurement('second_moment_1', found['principal_m4'][0] * 1e12, 'mm4', note=f'the stiffest way to bend, about the direction {tuple(round(c, 4) for c in found["principal_axes"][0])}'),
            measurement('second_moment_2', found['principal_m4'][1] * 1e12, 'mm4', note=f'the weakest way to bend, about the direction {tuple(round(c, 4) for c in found["principal_axes"][1])}'),
            measurement('second_moment_a', found['second_moment_m4'][0] * 1e12, 'mm4', note=f'about {a} through the centroid'),
            measurement('second_moment_b', found['second_moment_m4'][1] * 1e12, 'mm4', note=f'about {b} through the centroid'),
            measurement('section_modulus', (found['principal_modulus_m3'][1] or 0.0), 'm3', note='The weakest way to bend: second moment over the furthest fibre. Bending stress is the moment divided by this.')]


def _stack(context, name, rows, low_mm, high_mm):
    from mtstudio.harness import guards, tolerance_stack as stacks
    if rows:
        stack = stacks.clean({'name': name or 'stack', 'rows': stacks.from_words(rows), 'low_m': None if low_mm is None else low_mm / 1000, 'high_m': None if high_mm is None else high_mm / 1000})
    else:
        saved = stacks.read(context.root, guards.project_of(context.source_path))
        stack = next((row for row in saved if row['name'].lower() == str(name).lower()), None)
        if stack is None:
            raise NotApplicable(f'This project has no tolerance stack {name!r}. ' + (f'It has: {", ".join(row["name"] for row in saved)}.' if saved else 'Give the rows instead.'))
    text = context.source if context.source is not None else (context.root / context.source_path).read_text(encoding='utf-8-sig')
    found = stacks.solve(stack, stacks.parameter_sizes(text) if any('parameter' in row for row in stack['rows']) else None, *stacks.held_tolerances(text))
    most = max(found['rows'], key=lambda row: row['share'])
    out = [measurement('stack_nominal', found['nominal_m'], 'm'),
           measurement('stack_worst_min', found['worst_m'][0], 'm', note=f'Every dimension at its limit. Most of the spread: {most["name"]} ({most["share"] * 100:.0f} %).'), measurement('stack_worst_max', found['worst_m'][1], 'm'),
           measurement('stack_likely_min', found['statistical_m'][0], 'm', note='Root sum square: each tolerance taken as three standard deviations of a centred spread.'), measurement('stack_likely_max', found['statistical_m'][1], 'm')]
    if 'worst_ok' in found:
        out += [measurement('stack_ok', found['worst_ok'], '', note='The worst case stays inside the limits.' if found['worst_ok'] else 'The worst case leaves the limits.'),
                measurement('stack_yield', found['in_limits'] * 100, '%', note='The share of assemblies inside the limits, under the same assumption.')]
    return out


def _print(context, up, overhang, wall, body):
    from mtstudio.kernel.geometry_print_check import print_check
    ways = {'+Z': (0, 0, 1), '-Z': (0, 0, -1), '+X': (1, 0, 0), '-X': (-1, 0, 0), '+Y': (0, 1, 0), '-Y': (0, -1, 0)}
    way = ways.get(str(up).strip().upper())
    if way is None:
        raise ValueError('up is one of +X, -X, +Y, -Y, +Z, -Z.')
    rows = [(name, print_check(shape, way, limit_deg=overhang, minimum_wall=wall or None)) for name, shape, _ in _parts(context, body)]
    need = [(name, row) for name, row in rows if row['support_area_m2'] > 1e-8]
    thin = [(name, row) for name, row in rows if row.get('thin_points')]

    def say(row):
        better = row['better_up']
        return f'{row["support_area_m2"] * 1e6:.4g} mm2 overhangs, about {row["support_volume_m3"] * 1e9:.4g} mm3 of support, most at {_mm(row["at_m"])}' + (
            f'; standing with {tuple(better["up"])} up it needs {better["support_area_m2"] * 1e6:.4g} mm2' if better else '')
    out = [measurement('support_area', sum(row['support_area_m2'] for _, row in rows), 'm2', note='Seen from below. Short bridges print without support and are counted all the same.',
                       findings=[finding(name, say(row), solid_at(name)) for name, row in need]),
           measurement('support_volume', sum(row['support_volume_m3'] for _, row in rows), 'm3', note='An estimate: straight down to the part or the bed.'),
           measurement('bed_contact', min(row['bed_contact_m2'] for _, row in rows), 'm2', note='The smallest area any body lies on the bed with; 0 is a body that stands on a point or an edge.')]
    if wall:
        out += [measurement('thin_walls', len(thin), 'count', findings=[finding(name, f'{row["min_wall_m"] * 1000:.3g} mm at {_mm(row["min_wall_at_m"])}', solid_at(name)) for name, row in thin])]
    return out


def _symmetry(context, tolerance, body):
    from mtstudio.kernel.geometry_symmetry import symmetry
    planes = symmetry([(name, shape) for name, shape, _ in _parts(context, body)], max(float(tolerance), 1e-7))['planes']
    exact, nearly = [row for row in planes if row['symmetric']], [row for row in planes if row.get('level') == 'nearly']   # REV-003: a plane tried and not symmetric is not 'nearly'
    say = lambda row: f'normal {tuple(round(c, 4) for c in row["normal"])} through {_mm(row["point_m"])}'
    return [measurement('symmetry_planes', len(exact), 'count', note='; '.join(say(row) for row in exact[:6])),
            measurement('nearly_symmetric_planes', len(nearly), 'count', findings=[
                finding(say(row), f'{row["agree"] * 100:.0f} % of the surface agrees; up to {row["deviation_m"] * 1000:.3g} mm off near {_mm(row["at_m"])}; differs: {", ".join(row["differs"][:8])}', solid_at(row['differs'][0]))
                for row in nearly])]


def _gap(context, a, b):
    from mtstudio.kernel.geometry_body_checks import _distance
    first, second = _parts(context, a), _parts(context, b)
    best = None
    for name, shape, _ in first:
        for other, facing, _ in second:
            if shape is facing:
                continue
            distance, p, q = _distance(shape, facing)
            if distance is not None and (best is None or distance < best[0]):
                best = (distance, name, other, p, q)
    if best is None:
        raise NotApplicable('The distance between these bodies could not be measured.')
    return [measurement('gap', best[0], 'm', note=f'{best[1]} at {_mm(best[3])} to {best[2]} at {_mm(best[4])}. 0 is touching or overlapping: geometry.interference tells which.')]


def _wall(context, body):
    from mtstudio.kernel.geometry_part_colours import thinnest_wall
    rows = [(name, thinnest_wall(shape)) for name, shape, _ in _parts(context, body)]
    rows = [(name, row) for name, row in rows if row['min_wall_m'] is not None]
    if not rows:
        raise NotApplicable('No wall could be measured.')
    name, row = min(rows, key=lambda item: item[1]['min_wall_m'])
    return [measurement('thinnest_wall', row['min_wall_m'], 'm', note=f'{name} at {_mm(row["at_m"])}. Measured straight through the material at {row["places"]} places inside the faces.')]


def _bodies(context, by, body):
    from mtstudio.kernel.geometry_body_checks import body_value
    if by not in ('mass', 'volume', 'area', 'density', 'material'):
        raise ValueError('by is mass, volume, area, density or material.')
    rows = _parts(context, body)
    table = [(name, body_value(shape, mesh, by)) for name, shape, mesh in rows]
    unknown = [name for name, value in table if value is None]
    known = sorted((row for row in table if row[1] is not None), key=lambda row: (-row[1], row[0]) if by != 'material' else (row[1], row[0]))
    unit, factor = {'mass': ('kg', 1.0), 'volume': ('mm3', 1e9), 'area': ('mm2', 1e6), 'density': ('kg/m3', 1.0), 'material': ('', 1.0)}[by]
    if by == 'material':
        groups = {}
        for name, value in known:
            groups.setdefault(value, []).append(name)
        note = '; '.join(f'{value}: {len(names)} ({", ".join(names[:6])}{", ..." if len(names) > 6 else ""})' for value, names in sorted(groups.items(), key=lambda item: -len(item[1])))
    else:
        together = sum(value for _, value in known)
        share = (lambda value: f' ({value / together * 100:.1f} %)') if by != 'density' and together else (lambda value: '')
        note = '; '.join(f'{name}: {value * factor:.5g} {unit}{share(value)}' for name, value in known[:20]) + (f'; and {len(known) - 20} more' if len(known) > 20 else '')
    return [measurement('bodies', len(table), 'count', note=note),
            measurement('bodies_not_known', len(unknown), 'count', note='The mass and the density need a material. ' + ', '.join(unknown[:20]) if unknown else '')]


def _watched(context):
    from mtstudio.harness import guards, watches
    rows = watches.read(context.root, guards.project_of(context.source_path), context.source_path)
    if not rows:
        raise NotApplicable('No value of this model is watched.')
    found = watches.check(context, rows)
    out = [row for row in found if row['state'] in ('low', 'high', 'wrong')]
    unknown = [row for row in found if row['state'] == 'unknown']

    def say(row):
        value = row['value'] if not isinstance(row['value'], float) else float(f'{row["value"]:.6g}')
        allowed = f'wanted {row["wanted"]}' if 'wanted' in row else f'allowed {row.get("low", "any")} to {row.get("high", "any")}'
        return f'{value} {row["unit"]}, {allowed}'
    return [measurement('watched_values', len(found), 'count', note='; '.join(f'{row["name"]}: {say(row)}' for row in found[:12])),
            measurement('out_of_range', len(out), 'count', findings=[finding(row['name'], say(row)) for row in out]),
            measurement('not_measured', len(unknown), 'count', note='; '.join(f'{row["name"]}: {row["note"]}' for row in unknown[:4]))]


BODY = {'type': 'text', 'default': '', 'description': 'One body by its name (or a wildcard such as bracket*); empty is every body'}


# ---- audit REV-027 (2026-12-19): the Review checks agents could not call. Each runs the same analysis the Inspect panel shows.
def _panel(context, kind, options):
    from mtstudio.studio.studio_analysis import run_analysis
    return run_analysis(str(context.root), context.source_path, kind, options, context.source)


def _value(result, label, default=None):
    return next((row[1] for row in result.get('summary') or [] if row and row[0] == label), default)


DIRECTION = {'+X': (1, 0, 0), '-X': (-1, 0, 0), '+Y': (0, 1, 0), '-Y': (0, -1, 0), '+Z': (0, 0, 1), '-Z': (0, 0, -1)}


def _reach(context, directions):
    names = [word.strip().upper() for word in str(directions or '+Z').replace(';', ',').split(',') if word.strip()]
    wrong = [name for name in names if name not in DIRECTION]
    if wrong or not names:
        raise NotApplicable(f'Directions must be among +X, -X, +Y, -Y, +Z, -Z (got {", ".join(wrong) or "none"}).')
    result = _panel(context, 'accessibility', {'directions': [DIRECTION[name] for name in names]})
    reached, blocked = _value(result, 'Area reached', 0.0) or 0.0, _value(result, 'Area blocked', 0.0) or 0.0
    worst = sorted(result.get('rows') or [], key=lambda row: -(row.get('blocked_m2') or 0))[:4]
    return [measurement('reached_area', reached, 'm2', note=f'From {", ".join(names)}.'),
            measurement('blocked_area', blocked, 'm2', findings=[finding(row['body'], f'{row["blocked_m2"] * 1e6:.4g} mm2 faces the tool but something is in the way') for row in worst if row.get('blocked_m2')])]


def _tolerance_status(context):
    result = _panel(context, 'tolerance-status', {})
    rows = result.get('rows') or []
    count = lambda state: sum(1 for row in rows if row.get('state') == state)
    return [measurement('faces_toleranced', count('Fully toleranced'), 'count', note=f'{len(rows)} faces in all.'),
            measurement('faces_partly_toleranced', count('Partly toleranced'), 'count'),
            measurement('faces_general_only', count('General tolerance only'), 'count')]


def _compare_version(context, revision):
    try:
        result = _panel(context, 'compare', {'against': 'version', 'revision': str(revision or 'HEAD')})
    except ValueError as error:      # no versions (outside a project, or a new file): not a failure of the model
        raise NotApplicable(str(error)) from error
    added, removed = (_value(result, label, 0.0) or 0.0 for label in ('Added', 'Removed'))
    return [measurement('added_volume', added, 'm3', note=f'Against version {str(revision or "HEAD")[:10]}.'), measurement('removed_volume', removed, 'm3'),
            measurement('same_shape', 1 if _value(result, 'Same shape') == 'yes' else 0, 'count', note='1 when nothing was added or removed.')]


def _repair(context):
    result = _panel(context, 'repair', {})
    rows = result.get('rows') or []
    return [measurement('invalid_bodies', _value(result, 'Invalid', 0) or 0, 'count', findings=[finding(row['body'], row['advice']) for row in rows if row.get('advice') != 'nothing to repair'][:8]),
            measurement('bodies_with_small_solids', _value(result, 'With small solids', 0) or 0, 'count')]


def _fitting(context):
    from mtstudio.studio import fitting_checks
    meshes, _ = context.built()
    fit = fitting_checks.for_agent(fitting_checks.look_closer(fitting_checks.fitting(meshes, fitting_checks.source_of(context)), meshes))
    if not fit['fits']:
        raise NotApplicable(fit['why'])
    left = '; '.join(f'{name}: {why}' for name, why in (fit.get('does_not_fit') or {}).items())
    return [measurement('fitting_checks', len(fit['fits']), 'count', note=f'Open: {fit["open"]}. Fits: ' + '; '.join(f'{row["evaluator"]} ({row["why"]})' for row in fit['fits']) + (f'. Does not fit: {left}' if left else ''))]


def register_checks():
    solids = {'requires': ('model', 'solids'), 'fidelity': 0}
    register(Evaluator('section.properties', 'Section properties', 'What a cross-section resists: area, second moments of area (mm4) and section modulus where a plane cuts the model.',
                       (Output('section_area', 'm2', 'number', 'Material in the plane'), Output('second_moment_1', 'mm4', 'number', 'Largest principal second moment'),
                        Output('second_moment_2', 'mm4', 'number', 'Smallest principal second moment'), Output('second_moment_a', 'mm4', 'number', 'Second moment about the first model axis in the plane'),
                        Output('second_moment_b', 'mm4', 'number', 'Second moment about the second model axis in the plane'), Output('section_modulus', 'm3', 'number', 'Smallest principal section modulus')),
                       _section, cost={'seconds': 4.0, 'money': 0.0},
                       args={'plane': {'type': 'text', 'default': 'YZ', 'description': 'XY, YZ or XZ'}, 'at': {'type': 'number', 'default': 0.0, 'description': 'How far the plane stands from the origin along its normal, in metres'}, 'body': BODY}, **solids))
    register(Evaluator('tolerance.stack', 'Tolerance stack-up', 'How the tolerances of a chain of dimensions add up to a gap or fit: the worst case, the likely range and the share inside the limits.',
                       (Output('stack_nominal', 'm', 'number', 'The result at the nominal sizes'), Output('stack_worst_min', 'm', 'number', 'Smallest possible result'), Output('stack_worst_max', 'm', 'number', 'Largest possible result'),
                        Output('stack_likely_min', 'm', 'number', 'Low end of the likely range (three sigma)'), Output('stack_likely_max', 'm', 'number', 'High end of the likely range (three sigma)'),
                        Output('stack_ok', '', 'bool', 'The worst case stays inside the limits'), Output('stack_yield', '%', 'number', 'Share of assemblies inside the limits')),
                       _stack, requires=('model',), fidelity=2, cost={'seconds': 0.2, 'money': 0.0},
                       args={'name': {'type': 'text', 'default': '', 'description': 'A stack saved with the project (Analysis > Check > Tolerance stack-up)'},
                             'rows': {'type': 'text', 'default': '', 'description': 'Or the rows, in mm: "+40 +/-0.1 box depth; -38 +0.2/-0.1 board; -1.6 iso m washer"'},
                             'low_mm': {'type': 'number', 'default': None, 'description': 'Smallest result allowed, mm (with rows)'}, 'high_mm': {'type': 'number', 'default': None, 'description': 'Largest result allowed, mm (with rows)'}}))
    register(Evaluator('print.check', '3D print check', 'Whether parts print as they stand: overhanging area, support needed, contact with the bed, thin walls, and a better way up.',
                       (Output('support_area', 'm2', 'number', 'Area that needs support, seen from below'), Output('support_volume', 'm3', 'number', 'Estimated support material'),
                        Output('bed_contact', 'm2', 'number', 'Smallest area a body lies on the bed with'), Output('thin_walls', 'count', 'number', 'Bodies with a wall under the minimum')),
                       _print, requires=('model', 'solids'), fidelity=1, cost={'seconds': 6.0, 'money': 0.0},
                       args={'up': {'type': 'text', 'default': '+Z', 'description': 'The build direction: +X, -X, +Y, -Y, +Z or -Z'}, 'overhang': {'type': 'number', 'default': 45.0, 'description': 'How far from the vertical a wall may lean out, degrees'},
                             'wall': {'type': 'number', 'default': 0.0, 'description': 'Thinnest wall allowed, in metres; 0 does not measure walls'}, 'body': BODY}))
    register(Evaluator('shape.symmetry', 'Symmetry', 'The planes the model (or one body) is symmetric in, and the planes it nearly is, with the bodies that differ.',
                       (Output('symmetry_planes', 'count', 'number', 'Planes of symmetry'), Output('nearly_symmetric_planes', 'count', 'number', 'Planes where most of the surface agrees but not all')),
                       _symmetry, cost={'seconds': 8.0, 'money': 0.0}, args={'tolerance': {'type': 'number', 'default': 1e-5, 'description': 'How far the two sides may differ, in metres'}, 'body': BODY}, **solids))
    register(Evaluator('geometry.gap', 'Gap between two bodies', 'The shortest distance between two bodies, or two sets of bodies named by a wildcard.',
                       (Output('gap', 'm', 'number', 'Shortest distance'),), _gap, cost={'seconds': 4.0, 'money': 0.0},
                       args={'a': {'type': 'text', 'description': 'The first body, by name or wildcard'}, 'b': {'type': 'text', 'description': 'The second body, by name or wildcard'}}, **solids))
    register(Evaluator('geometry.wall', 'Thinnest wall', 'The thinnest wall of the model or of one body, and where it is.',
                       (Output('thinnest_wall', 'm', 'number', 'Thinnest wall'),), _wall, cost={'seconds': 6.0, 'money': 0.0}, args={'body': BODY}, **solids))
    register(Evaluator('bodies.values', 'Bodies by value', 'Every body by its mass, volume, area, density or material, the largest first: where the mass sits, and which bodies have no material.',
                       (Output('bodies', 'count', 'number', 'Bodies in the model, listed in the note'), Output('bodies_not_known', 'count', 'number', 'Bodies without the value, such as a mass without a material')),
                       _bodies, cost={'seconds': 3.0, 'money': 0.0}, args={'by': {'type': 'text', 'default': 'mass', 'description': 'mass, volume, area, density or material'}, 'body': BODY}, **solids))
    register(Evaluator('watch.values', 'Watched values', 'The values a person watches on this model, what they are now and which have left their range.',
                       (Output('watched_values', 'count', 'number', 'Values watched'), Output('out_of_range', 'count', 'number', 'Values outside their range'), Output('not_measured', 'count', 'number', 'Values that could not be measured')),
                       _watched, cost={'seconds': 10.0, 'money': 0.0}, **solids))

    register(Evaluator('accessibility.reach', 'Tool reach', 'How much of the surface a tool, or a moulding pull, reaches from the given directions, and how much faces it but is blocked.',
                       (Output('reached_area', 'm2', 'number', 'Area reached'), Output('blocked_area', 'm2', 'number', 'Area facing the tool but blocked')), _reach,
                       cost={'seconds': 6.0, 'money': 0.0}, args={'directions': {'type': 'text', 'default': '+Z', 'description': 'Directions, comma separated: +X, -X, +Y, -Y, +Z, -Z'}}, **solids))
    register(Evaluator('tolerance.status', 'Tolerance status', 'How many faces carry their own tolerance (size, form, finish), how many only partly, and how many only the general tolerance.',
                       (Output('faces_toleranced', 'count', 'number', 'Faces fully toleranced'), Output('faces_partly_toleranced', 'count', 'number', 'Faces partly toleranced'),
                        Output('faces_general_only', 'count', 'number', 'Faces with the general tolerance only')), _tolerance_status, cost={'seconds': 3.0, 'money': 0.0}, **solids))
    register(Evaluator('model.compare_version', 'Compare with a version', 'The volume added and removed since a saved version of the model (HEAD: the last commit).',
                       (Output('added_volume', 'm3', 'number', 'Volume added'), Output('removed_volume', 'm3', 'number', 'Volume removed'), Output('same_shape', 'count', 'number', '1 when the shape is the same')),
                       _compare_version, cost={'seconds': 8.0, 'money': 0.0}, args={'revision': {'type': 'text', 'default': 'HEAD', 'description': 'The version: HEAD or a commit'}}, **solids))
    register(Evaluator('model.repair', 'Repair report', 'Bodies that are not valid or carry small solids, and whether RepairSolid would mend them.',
                       (Output('invalid_bodies', 'count', 'number', 'Bodies that are not valid'), Output('bodies_with_small_solids', 'count', 'number', 'Bodies with small solids')),
                       _repair, cost={'seconds': 3.0, 'money': 0.0}, **solids))

    register(Evaluator('model.fitting_checks', 'Checks that fit', 'Which checks fit the open model (one part, a bent plate, sheet metal, an assembly), and which cannot run and why. Ask this first when asked to check or analyse a model without saying what for.',
                       (Output('fitting_checks', 'count', 'number', 'Checks that fit, listed in the note'),), _fitting, requires=('model',), fidelity=0, cost={'seconds': 3.0, 'money': 0.0}))


register_checks()
