"""Physics as evaluators: a structure under load, and a glider in flight.

Both attach to the evaluator contract exactly like the mass or interference checks, so a requirement can name them, a draft can be
measured with them, and an agent can try to improve them. They are honest about what they are:

  structure.frame   a linear-elastic 3D beam analysis (mtstudio/physics/beam.py) of the model's weldment members under a named load
                    case from the project's harness/loadcases.json. Fidelity analytic: beam theory, rigid joints, normal stress only.
  flight.glide      the existing paper-glider simulation (mtstudio/flight/glide.py). Fidelity estimate: a teaching model.

Importing this module registers them.
"""
from __future__ import annotations

from mtstudio.harness import loadcases, structure
from mtstudio.harness.evaluators import Evaluator, NotApplicable, Output, Unavailable, measurement, register
from mtstudio.physics.beam import Unstable


def _project_of(source_path: str) -> str:
    parts = (source_path or '').replace('\\', '/').split('/')
    return parts[1] if len(parts) > 2 and parts[0] == 'User Library' else ''


def _frame(context, case, default_material, joints, fasteners):
    if (joints or 'welds') not in {'welds', 'touching', 'bodies'}:   # a misspelt choice must not quietly become another one
        raise NotApplicable(f'joints is welds, touching or bodies, not {joints!r}.')
    if (fasteners or 'off') not in {'off', 'pins', 'rigid'}:
        raise NotApplicable(f'fasteners is off, pins or rigid, not {fasteners!r}.')
    project = _project_of(context.source_path)
    if not project:
        raise NotApplicable('Structural analysis needs a model inside a User Library project, which keeps the load cases.')
    cases = loadcases.read(context.root, project)['cases']
    if case not in cases:
        known = ', '.join(sorted(cases)) or 'none yet'
        raise NotApplicable(f'The project has no load case called {case!r} (it has: {known}). Add one in harness/loadcases.json: supports, loads, gravity.')
    meshes, _ = context.built()
    if not meshes:
        raise NotApplicable('The model produced no solids to analyse.')
    try:
        out = structure.analyse(meshes, context.root, cases[case], default_material or None, joints or 'welds', fasteners or 'off')
    except Unstable as error:
        raise NotApplicable(f'Unstable: {error}') from error
    except ValueError as error:   # no members, no material, a point not on the structure: the message says which
        raise NotApplicable(str(error)) from error
    result = out['result']
    note = ' '.join([f'Linear beam theory, rigid joints, normal stress only; load case {case}.', *out['notes']])
    rows = [measurement('max_deflection', result.max_deflection, 'm', note=note),
            measurement('max_stress', result.max_stress / 1e6, 'mpa', note=f'Normal stress (axial plus bending), largest at member {out["worst_member"]}. {note}'),
            measurement('max_von_mises', result.max_von_mises / 1e6, 'mpa', note=f'Normal, shear and torsion stress together, conservatively; largest at member {result.members[result.max_von_mises_member]["name"]}.'),
            measurement('members', out['members'], 'count'), measurement('pieces', out['pieces'], 'count', note='Groups of members that are connected. More than one means load cannot pass between them.'), measurement('mass_modelled', out['mass'], 'kg', note='Only the members that were analysed.'),
            measurement('equilibrium_error', result.equilibrium_error, 'n', note='Reactions plus loads: should be near zero.'), measurement('stable', True, '')]
    unrated = [row['name'] for row in result.members if not row['safety_factor']]
    if unrated and result.min_safety_factor is not None:
        rows[-1]['note'] = (rows[-1].get('note') or '') + f' {len(set(unrated))} member(s) have a material with no yield strength and are left out of the safety factor.'
    if result.min_safety_factor is not None:
        rows.append(measurement('safety_factor', result.min_safety_factor, 'ratio', note='Yield strength over the largest von Mises stress, the weakest member. Not a code check: no buckling, fatigue or joints.'))
    return rows


def _glide(context, speed, angle, height, elevator):
    from mtstudio.flight import glide
    meshes, _ = context.built()
    if not meshes:
        raise NotApplicable('The model produced no solids to fly.')
    try:
        plane = glide.plane_from_meshes(meshes, getattr(context, 'port_results', None))
        flown = glide.simulate(plane, {'speed': speed, 'angle': angle, 'height': height, 'elevator': elevator})
    except ValueError as error:
        raise NotApplicable(str(error)) from error
    summary, notes = flown['summary'], ' '.join(plane.get('notes') or [])
    return [measurement('distance', summary['distance_m'], 'm', note=f'A teaching model: steady coefficients, no wind. {notes}'.strip()), measurement('flight_time', summary['time_s'], 's'),
            measurement('glide_ratio', summary['distance_per_height'], 'ratio', note='Distance flown per metre of launch height.'),
            measurement('landing_speed', summary['landing_speed_m_s'], 'm/s'), measurement('largest_alpha', summary['largest_alpha_deg'], 'deg', note='Above about 25 degrees the wing stalls.'),
            measurement('flies', summary['verdict'] == 'glides', '', note=summary['why']), measurement('verdict', summary['verdict'], '', note=summary['why'])]


def register_physics():
    register(Evaluator('structure.frame', 'Frame under load', 'Stress, deflection and safety factor of the weldment members under a named load case (supports, loads, self-weight), by linear beam theory.',
                       (Output('max_deflection', 'm', 'number', 'Largest displacement of any joint'), Output('max_stress', 'mpa', 'number', 'Largest normal stress in any member'), Output('max_von_mises', 'mpa', 'number', 'Largest stress with shear and torsion included'),
                        Output('safety_factor', 'ratio', 'number', 'Yield strength over the largest von Mises stress, the weakest member'), Output('stable', '', 'bool', 'The supports hold the frame'),
                        Output('members', 'count', 'number', 'Members analysed'), Output('pieces', 'count', 'number', 'Separate connected groups of members'), Output('mass_modelled', 'kg', 'number', 'Mass of the members analysed'),
                        Output('equilibrium_error', 'n', 'number', 'Reactions plus loads, should be near zero')),
                       _frame, requires=('model', 'solids'), fidelity=2, cost={'seconds': 3.0, 'money': 0.0},
                       args={'case': {'type': 'text', 'default': 'default', 'description': 'Name of the load case in the project\'s harness/loadcases.json'},
                             'default_material': {'type': 'text', 'default': '', 'description': 'Material for members that have none (optional; otherwise they stop the analysis)'},
                             'fasteners': {'type': 'text', 'default': 'off', 'description': 'off: bolts, screws and pins are left out; pins: they hold the members they pass through and let them turn about the fastener axis; rigid: they hold them rigidly'},
                             'joints': {'type': 'text', 'default': 'welds', 'description': 'welds: members are joined where they meet and where a weld bead or plate touches two; touching: every pair of touching members is joined too'}}))
    from mtstudio.flight import glide
    register(Evaluator('flight.glide', 'Glider flight', 'How far and how well a hand-thrown glider flies: distance, time, glide ratio, landing speed, and whether it glides, stalls, dives or tumbles.',
                       (Output('distance', 'm', 'number', 'Distance flown'), Output('flight_time', 's', 'number', 'Time in the air'), Output('glide_ratio', 'ratio', 'number', 'Distance per metre of launch height'),
                        Output('landing_speed', 'm/s', 'number', 'Speed at landing'), Output('largest_alpha', 'deg', 'number', 'Largest angle of attack'),
                        Output('flies', '', 'bool', 'It settles into a glide'), Output('verdict', '', 'text', 'glides, stalls, dives or tumbles')),
                       _glide, requires=('model', 'solids'), fidelity=1, cost={'seconds': 4.0, 'money': 0.0},
                       args={'speed': {'type': 'number', 'default': glide.LAUNCH['speed'], 'description': 'Launch speed, m/s'}, 'angle': {'type': 'number', 'default': glide.LAUNCH['angle'], 'description': 'Launch angle above the horizon, degrees'},
                             'height': {'type': 'number', 'default': glide.LAUNCH['height'], 'description': 'Launch height, m'}, 'elevator': {'type': 'number', 'default': glide.LAUNCH['elevator'], 'description': 'Trailing edge bent up, degrees'}}))


register_physics()
