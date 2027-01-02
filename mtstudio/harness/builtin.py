"""The first evaluators: wrappers over analyses the Studio already has, so a requirement can be checked and an agent can call them.

Each one reuses the existing code (it does not copy it), declares its quantities and units, and says honestly how far to trust it.
Importing this module registers them. More evaluators (strength, manufacturability, cost, time) attach the same way.
"""
from __future__ import annotations

import csv
import io

from mtstudio.harness.evaluators import Evaluator, NotApplicable, Output, Unavailable, finding, measurement, register, solid_at

MATERIAL_COST_SPREAD = 0.35   # the library's cost_usd_kg is a rough figure: stated as plus or minus 35 %, never as a quote


def _model_builds(context):
    meshes, warnings = context.built()
    return [measurement('builds', bool(meshes), ''), measurement('solids', len(meshes), 'count'), measurement('warnings', len(warnings), 'count',
            note='; '.join(str(w) for w in warnings[:3]))]


def _mass(context):
    parts, skipped = context.parts()
    if not parts:
        raise NotApplicable('The model produced no solids to measure.')
    from mtstudio.kernel.geometry_analysis import mass_properties
    props = mass_properties(parts)
    bounds = props['bounds_m']
    note = f'{props["parts_without_material"]} part(s) have no material and are left out of the mass.' if props['parts_without_material'] else ''
    note = (note + f' {len(skipped)} solid(s) could not be measured.').strip() if skipped else note
    return [measurement('mass', props['total_mass_kg'], 'kg', note=note or 'Density comes from the material table; no tolerance is applied.'),
            measurement('volume', props['total_volume_m3'], 'm3'),
            measurement('size_x', bounds[3] - bounds[0], 'm'), measurement('size_y', bounds[4] - bounds[1], 'm'), measurement('size_z', bounds[5] - bounds[2], 'm'),
            measurement('parts', props['parts'], 'count'), measurement('parts_without_material', props['parts_without_material'], 'count')]


PAIRS_LISTED = 30      # as many as a result names findings


def _interference(context, clearance):
    parts, _ = context.parts()
    if not parts:
        raise NotApplicable('The model produced no solids to measure.')
    from mtstudio.harness import allowances, part_overlaps
    told = part_overlaps.judged(context, parts, clearance=clearance)
    found, real, allowed, damaged, permitted = (told[key] for key in ('found', 'real', 'allowed', 'damaged', 'permitted'))
    if found['truncated'] and not real:   # a search that stopped at its limit and found nothing has not shown there is nothing
        raise Unavailable('The overlap search stopped at its time or pair limit before it finished, so it cannot say there are no overlaps. Measure a smaller part of the model.')
    mm = lambda box: ' x '.join(f'{(box[i + 3] - box[i]) * 1000:.3g}' for i in range(3)) + ' mm'
    size = lambda row: 'they overlap, the volume could not be measured' if row.get('unmeasured') else f'{row["overlap_m3"] * 1e9:.3g} mm3'
    listed = sorted(real, key=lambda row: (bool(row.get('unmeasured')), -row['overlap_m3']))[:PAIRS_LISTED]      # every pair, the largest first: told of four "0 mm3" and a total, a model took the other 14 for press fits (2027-01-02)
    named = '; '.join(f'{row["a"]} x {row["b"]}: {size(row)}, a box of {mm(row["box_m"])} at ({row["centre_m"][0] * 1000:.0f}, {row["centre_m"][1] * 1000:.0f}, {row["centre_m"][2] * 1000:.0f}) mm'
                      for row in listed if row.get('box_m')) or ('; '.join(f'{row["a"]} x {row["b"]}' for row in listed))
    named += f'; and {len(real) - len(listed)} more, smaller' if len(real) > len(listed) else ''
    note = ' '.join(part for part in (named, 'The search stopped at its time or pair limit, so there may be more.' if found['truncated'] else '',
        f'{found["same_group_pairs_left_out"]} pair(s) inside one part were not checked.' if found['same_group_pairs_left_out'] else '',
        f'{found["reference_parts_left_out"]} reference part(s) were left out.' if found['reference_parts_left_out'] else '', damaged) if part)
    if len(parts) == 1:      # 0 of 0 is no good news: say that the check does not fit, and what does
        from mtstudio.studio import fitting_checks
        note = ('Nothing to compare: this needs two or more parts and the model has one.' + fitting_checks.instead(fitting_checks.fitting([mesh for mesh, _ in parts], fitting_checks.source_of(context)), 'interference') + ' ' + note).strip()
    worst = max((row['overlap_m3'] for row in real), default=0.0)
    overlaps = sorted(real, key=lambda row: -row['overlap_m3'])
    return [measurement('interference_count', len(real), 'count', note=note + (f' ({len(allowed)} allowed engagement(s) not counted.)' if allowed else ''),
                        findings=[finding(f'{row["a"]} x {row["b"]}', ('overlap (volume not measured: the exact boolean failed)' if row.get('unmeasured') else f'overlap {row["overlap_m3"] * 1e9:.3g} mm3') + (f', a box of {mm(row["box_m"])}' if row.get('box_m') else ''), solid_at(row['a']), solid_at(row['b'])) for row in overlaps]),
            measurement('interference_volume', sum(row['overlap_m3'] for row in real), 'm3'),
            measurement('worst_overlap', worst, 'm3', note=f'The largest real overlap: {max(real, key=lambda row: row["overlap_m3"])["a"]} x {max(real, key=lambda row: row["overlap_m3"])["b"]}.' if real else ''),
            measurement('allowed_count', len(allowed), 'count', note='; '.join(f'{row["a"]} x {row["b"]} ({row["reason"] or "allowed"})' for row in allowed[:4])),
            measurement('too_close_count', sum(1 for row in found.get('too_close', []) if allowances.judge(row, permitted)[0] != 'accepted'), 'count')]


def _stability(context):
    meshes, _ = context.built()
    if not meshes:
        raise NotApplicable('The model produced no solids to measure.')
    from mtstudio.kernel.geometry_statics import stability_report
    try:
        report = stability_report(meshes)
    except ImportError as error:
        raise Unavailable(f'Open CASCADE is not available in this Python: {error}') from error
    if not report['supported']:
        return [measurement('upright', False, '', note=report['reason']), measurement('tip_angle', 0.0, 'deg')]
    return [measurement('upright', bool(report['inside']), '', note=' '.join(report['notes']) or 'Statics only: a rigid body on a flat floor, no friction.'),
            measurement('tip_angle', report['tip_angle_deg'], 'deg')]


def _hole_alignment(context):
    parts, _ = context.parts()
    if not parts:
        raise NotApplicable('The model produced no solids to measure.')
    from mtstudio.kernel.geometry_hole_alignment import hole_alignment
    report = hole_alignment([(str(mesh.get('label') or mesh.get('id')), shape) for mesh, shape in parts])
    rows = report['misaligned']
    if not rows and not report['aligned']:
        raise NotApplicable('No hole of one part carries on in another part, so there is nothing to line up.')
    mm = lambda vector: '(' + ', '.join(f'{c * 1000:.3g}' for c in vector) + ') mm'
    say = lambda row: (f'{row["offset_m"] * 1000:.3g} mm off' + (f', {row["angle_deg"]:.2g} deg tilted' if row['angle_deg'] > 0.1 else '')
                       + f' at {mm(row["at_m"])}; move the second part\'s hole by {mm([-c for c in row["shift_m"]])}')
    return [measurement('misaligned_holes', len(rows), 'count', note='; '.join(f'{row["a"]} x {row["b"]}: {say(row)}' for row in rows[:4]),
                        findings=[finding(f'{row["a"]} x {row["b"]}', say(row), solid_at(row['a'])) for row in rows]),
            measurement('worst_hole_offset', max((row['offset_m'] for row in rows), default=0.0), 'm'), measurement('aligned_holes', report['aligned'], 'count')]


def _fasteners(context):
    meshes, _ = context.built()
    from mtstudio.kernel.geometry_fasteners_check import fastener_check
    try:
        data = fastener_check(meshes)
    except ValueError as error:
        raise NotApplicable(str(error)) from error
    rows = list(csv.DictReader(io.StringIO(data.decode('utf-8'))))
    failing = [row for row in rows if row['status'] == 'fail']
    return [measurement('fastener_failures', len(failing), 'count', note='; '.join(f'{row["part"]}: {row["detail"]}' for row in failing[:3]),
                        findings=[finding(row['part'], row['detail'], solid_at(row['part'])) for row in failing]),
            measurement('fastener_warnings', sum(1 for row in rows if row['status'] == 'warn'), 'count'), measurement('fastener_checks', len(rows), 'count')]


def _routing(context):
    meshes, _ = context.built()
    from mtstudio.kernel.geometry_routecheck import route_check
    try:
        data = route_check(meshes)
    except ValueError as error:
        raise NotApplicable(str(error)) from error
    rows = list(csv.DictReader(io.StringIO(data.decode('utf-8'))))
    failing = [row for row in rows if row['status'] == 'fail']
    open_ends = [row for row in rows if row['check'] == 'ends' and row['status'] != 'ok']
    return [measurement('route_failures', len(failing), 'count', note='; '.join(f'{row["run"]}: {row["detail"]}' for row in failing[:3])),
            measurement('route_warnings', sum(1 for row in rows if row['status'] == 'warn'), 'count'),
            measurement('open_ends', len(open_ends), 'count', note='; '.join(f'{row["run"]}: {row["detail"]}' for row in open_ends[:3])),
            measurement('route_checks', len(rows), 'count')]


def _material_cost(context):
    parts, _ = context.parts()
    if not parts:
        raise NotApplicable('The model produced no solids to measure.')
    from mtstudio.kernel import materials
    from mtstudio.kernel.geometry_analysis import mass_properties
    props = mass_properties(parts)
    if not props['by_material']:
        raise NotApplicable('No part has a material, so there is no mass to price.')
    total, missing = 0.0, []
    for name, row in props['by_material'].items():
        try:
            price = materials.get(name, context.root).get('cost_usd_kg')
        except ValueError:
            price = None
        if price is None:
            missing.append(name)
        else:
            total += row['mass_kg'] * price
    if missing:   # a partial sum would look like a cheap model, so say nothing rather than report a number that is too low
        raise NotApplicable(f'The material table has no price for: {", ".join(sorted(missing))}. Add one to materials.json to estimate the cost.')
    note = "Raw material only, from the library's rough cost per kg: indicative, never a quote. No machining, tooling, labour or margin."
    return [measurement('material_cost', total, 'usd', low=total * (1 - MATERIAL_COST_SPREAD), high=total * (1 + MATERIAL_COST_SPREAD), note=note)]


def _parameter(context, name):
    """A parameter as saved in the model source (its default), with its unit. Requirements in documents use it."""
    from mtstudio.language.mt_descriptor import parse_descriptor
    text = context.source if context.source is not None else (context.root / context.source_path).read_text(encoding='utf-8-sig')   # a draft is measured as written
    model = parse_descriptor(text)
    row = next((item for item in model.get('parameters', []) if item['id'] == name), None)
    if row is None:
        raise NotApplicable(f'{context.source_path} has no parameter {name}.')
    node, sign = row.get('default') or {}, 1.0
    if node.get('kind') == 'unary' and node.get('operator') == '-':
        node, sign = node.get('operand') or {}, -1.0
    if node.get('kind') != 'number':
        raise NotApplicable(f'Parameter {name} has no plain number as its value.')
    return [measurement('value', sign * node['value'], node.get('unit', ''), note=f'Parameter {name} as saved in the model.')]


def register_builtin():
    register(Evaluator('model.parameter', 'Model parameter', 'A parameter of the model as saved in its source, with its unit.',
                       (Output('value', '', 'number', 'The parameter value'),),
                       _parameter, requires=('model',), fidelity=0, cost={'seconds': 0.1, 'money': 0.0},
                       args={'name': {'type': 'text', 'description': 'The parameter name, for example span'}}))
    register(Evaluator('model.builds', 'Model builds', 'Whether the model compiles and produces solids, with the warnings it raised.',
                       (Output('builds', '', 'bool', 'The model produced geometry'), Output('solids', 'count', 'number', 'Solids produced'), Output('warnings', 'count', 'number', 'Warnings raised')),
                       _model_builds, requires=('model',), fidelity=0, cost={'seconds': 3.0, 'money': 0.0}))
    register(Evaluator('geometry.mass', 'Mass and size', 'Mass, volume and bounding size from the solids and their materials.',
                       (Output('mass', 'kg', 'number', 'Total mass of parts that have a material'), Output('volume', 'm3', 'number', 'Total volume'),
                        Output('size_x', 'm', 'number', 'Bounding box along x'), Output('size_y', 'm', 'number', 'Bounding box along y'), Output('size_z', 'm', 'number', 'Bounding box along z'),
                        Output('parts', 'count', 'number', 'Solids measured'), Output('parts_without_material', 'count', 'number', 'Solids with no material')),
                       _mass, requires=('model', 'solids'), fidelity=0, cost={'seconds': 4.0, 'money': 0.0}))
    register(Evaluator('geometry.interference', 'Interference', 'Pairs of solids whose volumes overlap, and optionally pairs closer than a clearance.',
                       (Output('interference_count', 'count', 'number', 'Overlapping pairs'), Output('interference_volume', 'm3', 'number', 'Total overlap volume'),
                        Output('worst_overlap', 'm3', 'number', 'The largest single overlap'), Output('allowed_count', 'count', 'number', 'Overlaps a person has allowed in harness/allowances.json'),
                        Output('too_close_count', 'count', 'number', 'Pairs closer than the clearance')),
                       _interference, requires=('model', 'solids'), fidelity=0, cost={'seconds': 10.0, 'money': 0.0},
                       args={'clearance': {'type': 'number', 'default': 0.0, 'description': 'Minimum clearance between parts, in metres; 0 checks overlap only'}}))
    register(Evaluator('geometry.stability', 'Static stability', 'Whether the model stands upright on the ground under its own weight, and the angle it takes to tip.',
                       (Output('upright', '', 'bool', 'The centre of mass is over the footprint'), Output('tip_angle', 'deg', 'number', 'Tilt needed to tip over')),
                       _stability, requires=('model', 'solids'), fidelity=1, cost={'seconds': 5.0, 'money': 0.0}))
    register(Evaluator('assembly.holes', 'Holes line up', 'Holes of neighbouring parts that should be on one line and are not: how far off, where, and the move that mends it.',
                       (Output('misaligned_holes', 'count', 'number', 'Pairs of holes out of line'), Output('worst_hole_offset', 'm', 'number', 'The largest distance between two axes'),
                        Output('aligned_holes', 'count', 'number', 'Pairs of holes in line')),
                       _hole_alignment, requires=('model', 'solids'), fidelity=0, cost={'seconds': 4.0, 'money': 0.0}))
    register(Evaluator('fasteners.fit', 'Fastener fit', 'ISO screws, bolts and nuts: clearance holes, thread engagement, nut and grip checks.',
                       (Output('fastener_failures', 'count', 'number', 'Fit checks that fail'), Output('fastener_warnings', 'count', 'number', 'Fit checks that warn'),
                        Output('fastener_checks', 'count', 'number', 'Fit checks made')),
                       _fasteners, requires=('model', 'solids'), fidelity=0, cost={'seconds': 6.0, 'money': 0.0}))
    register(Evaluator('routing.connections', 'Pipes and cables', 'Pipe and cable runs: ends on ports, bends above the minimum radius, straights, dies and clearance.',
                       (Output('route_failures', 'count', 'number', 'Route checks that fail'), Output('route_warnings', 'count', 'number', 'Route checks that warn'),
                        Output('open_ends', 'count', 'number', 'Run ends that are not on a port'), Output('route_checks', 'count', 'number', 'Route checks made')),
                       _routing, requires=('model', 'solids'), fidelity=0, cost={'seconds': 6.0, 'money': 0.0}))
    register(Evaluator('cost.material', 'Material cost', 'Raw material cost from mass and the library\'s rough price per kg, with a stated spread. Indicative only.',
                       (Output('material_cost', 'usd', 'number', 'Raw material cost'),),
                       _material_cost, requires=('model', 'solids'), fidelity=1, cost={'seconds': 4.0, 'money': 0.0}))


register_builtin()

from mtstudio.harness import physics_evaluators  # noqa: E402,F401  (registers structure.frame and flight.glide)

from mtstudio.harness import fabrication_evaluators  # noqa: E402,F401  (registers the sheet, cost and nesting evaluators)
from mtstudio.harness import project_tools  # noqa: E402,F401  (registers evidence.read, evidence.check_text and project.rules)
from mtstudio.harness import part_spec  # noqa: E402,F401  (registers spec.read)

from mtstudio.harness import drawing_evaluators  # noqa: E402,F401  (registers drawing.redraw and drawing.layout)

from mtstudio.harness import assembly_evaluators  # noqa: E402,F401  (registers assembly.connected, weld.coverage and faces.coplanar)

from mtstudio.harness import model_lints  # noqa: E402,F401  (registers model.lint, sketch.validity, model.feature_volume and sketch.solve)

from mtstudio.harness import table_tools  # noqa: E402,F401  (registers table.read, table.threads, drawing.features and plane.side)

from mtstudio.harness import part_grade  # noqa: E402,F401  (registers part.shape: bodies, round holes, sorted bounding-box sides)
from mtstudio.harness import part_topology  # noqa: E402,F401  (registers part.topology: faces, edges, vertices by kind, round holes)
from mtstudio.harness import motion_evaluators  # noqa: E402,F401  (registers motion.tip_margin, motion.stands, motion.joint_reach, motion.sweep_clear and motion.joint_load)
from mtstudio.harness import robotics_evaluators  # noqa: E402,F401  (registers robot.reach, robot.program and robot.holding)
from mtstudio.harness import check_evaluators  # noqa: E402,F401  (registers section.properties, tolerance.stack, print.check, shape.symmetry, geometry.gap, geometry.wall, bodies.values and watch.values)
from mtstudio.harness import surface_evaluators  # noqa: E402,F401  (registers surface.joints, surface.radius, surface.draft, surface.distance, surface.comb, plastic.mould and surface.faults)
from mtstudio.harness import build_quality  # noqa: E402,F401  (registers model.quality)
