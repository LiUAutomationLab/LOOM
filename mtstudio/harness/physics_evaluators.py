"""Physics as evaluators: a structure under load, and a glider in flight.

Both attach to the evaluator contract exactly like the mass or interference checks, so a requirement can name them, a draft can be
measured with them, and an agent can try to improve them. They are honest about what they are:

  structure.frame   a linear-elastic 3D beam analysis (mtstudio/physics/beam.py) of the model's weldment members under a named load
                    case from the project's harness/loadcases.json. Fidelity analytic: beam theory, rigid joints, normal, shear and
                    torsion stress (conservative), and linear buckling of the whole frame.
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


def _fatigue_rows(root, peaks, loading, cycles) -> list:
    """fatigue_factor and fatigue_life for a repeated load (audit SIM-044). peaks: {material name: largest von Mises, Pa}."""
    if not loading:
        return []
    from mtstudio.kernel import materials as library
    from mtstudio.studio.studio_simulation import _fatigue
    rated = []
    for name, peak in peaks.items():
        try:
            found = library.get(name, root)
        except ValueError:
            found = {}
        rated.append((name, (found.get('ultimate_mpa') or 0) * 1e6, str(found.get('category') or ''), peak))
    try:
        worst, _rows = _fatigue(rated, {'loading': loading, 'cycles': float(cycles or 1e6)})
    except ValueError as error:
        raise NotApplicable(str(error)) from error
    if not worst or not worst.get('loading'):   # asked for, but no material could be rated: say so, do not leave it out
        return [measurement('fatigue_rated', False, '', note='Not rated: ' + ' '.join((worst or {}).get('skipped') or ['no material with an ultimate strength']))]
    note = f"{worst['loading']} load, {worst['cycles']:.3g} cycles, {worst['material']}: {worst['note']}"
    rows = [measurement('fatigue_rated', True, '', note=' '.join(worst.get('skipped') or [])),
            measurement('fatigue_factor', worst['factor'] if worst['factor'] is not None else 1e9, 'ratio', note=note)]
    rows.append(measurement('fatigue_life', worst['life_cycles'] if worst['life_cycles'] is not None else 1e12, 'count',
                            note='Cycles to failure at this stress; 1e12 means below the endurance limit. ' + note))
    return rows


def _frame(context, case, default_material, joints, fasteners, mesh_check=False, fatigue_loading='', fatigue_cycles=1e6):
    if (joints or 'welds') not in {'welds', 'touching', 'bodies'}:   # a misspelt choice must not quietly become another one
        raise NotApplicable(f'joints is welds, touching or bodies, not {joints!r}.')
    if (fasteners or 'off') not in {'off', 'pins', 'rigid'}:
        raise NotApplicable(f'fasteners is off, pins or rigid, not {fasteners!r}.')
    project = _project_of(context.source_path)
    if not project:
        raise NotApplicable('Structural analysis needs a model inside a User Library project, which keeps the load cases.')
    cases = loadcases.read(context.root, project)['cases']
    chosen = ''
    if case == 'default' and case not in cases and cases:   # no case of that name: the design combination, or else the first case (audit SIM-032: Optimise asks for 'default')
        case = 'design' if 'design' in cases else next(iter(cases))
        chosen = f'Load case {case} (the project has no case called default).'
    if case not in cases:
        known = ', '.join(sorted(cases)) or 'none yet'
        raise NotApplicable(f'The project has no load case called {case!r} (it has: {known}). Add one in harness/loadcases.json: supports, loads, gravity.')
    meshes, _ = context.built()
    if not meshes:
        raise NotApplicable('The model produced no solids to analyse.')
    try:
        out = structure.analyse(meshes, context.root, loadcases.resolved(cases, case), default_material or None, joints or 'welds', fasteners or 'off', bool(mesh_check))
    except Unstable as error:
        raise NotApplicable(f'Unstable: {error}') from error
    except ValueError as error:   # no members, no material, a point not on the structure: the message says which
        raise NotApplicable(str(error)) from error
    result = out['result']
    note = ' '.join([f'Linear beam theory, rigid joints; normal, shear and torsion stress (conservative) and linear buckling; load case {case}.', *([chosen] if chosen else []), *out['notes']])
    rows = [measurement('max_deflection', result.max_deflection, 'm', note=note),
            measurement('max_stress', result.max_stress / 1e6, 'mpa', note=f'Normal stress (axial plus bending), largest at member {out["worst_member"]}. {note}'),
            measurement('max_von_mises', result.max_von_mises / 1e6, 'mpa', note=f'Normal, shear and torsion stress together, conservatively; largest at member {result.members[result.max_von_mises_member]["name"]}.'),
            measurement('members', out['members'], 'count'), measurement('pieces', out['pieces'], 'count', note='Groups of members that are connected. More than one means load cannot pass between them.'), measurement('mass_modelled', out['mass'], 'kg', note='Only the members that were analysed.'),
            measurement('equilibrium_error', result.equilibrium_error, 'n', note='Reactions plus loads: should be near zero.'), measurement('stable', True, '')]
    unrated = [row['name'] for row in result.members if not row['safety_factor']]
    if unrated and result.min_safety_factor is not None:
        rows[-1]['note'] = (rows[-1].get('note') or '') + f' {len(set(unrated))} member(s) have a material with no yield strength and are left out of the safety factor.'
    rows.append(measurement('equilibrium_moment_error', result.equilibrium_moment_error, 'nm', note='Moments of reactions plus loads about the origin: should be near zero.'))
    try:   # the lowest natural frequency with these supports (audit SIM-012)
        frequencies = out['frame'].modes(1)
    except Exception:
        frequencies = []
    if frequencies:
        rows.append(measurement('first_frequency', frequencies[0], 'hz', note='Lowest natural frequency of the frame with the supports of the case (consistent mass, beam theory).'))
    if result.buckling_factor is not None:
        rows.append(measurement('buckling_factor', result.buckling_factor, 'ratio', note=f'How many times the loads may grow before the frame buckles (linear, whole frame; member {result.buckling_member}). Lateral-torsional and local buckling are not included.'))
    if result.yield_safety_factor is not None:
        rows.append(measurement('yield_safety_factor', result.yield_safety_factor, 'ratio', note='Yield strength over the largest von Mises stress, the weakest member.'))
    if result.min_safety_factor is not None:
        rows.append(measurement('safety_factor', result.min_safety_factor, 'ratio', note=f'The smaller of the yield and the buckling factors ({result.governs} governs). Not a code check: no fatigue, joints or partial factors.'))
    if out.get('mesh_change') is not None:
        rows.append(measurement('mesh_change', out['mesh_change'], 'ratio', note='Change of the largest stress when every member is cut in twice as many pieces.'))
    peaks = {}
    for row, member in zip(result.members, out['frame'].members):
        peaks[member.material.name] = max(peaks.get(member.material.name, 0.0), float(row['max_von_mises']))
    for row in _fatigue_rows(context.root, peaks, fatigue_loading, fatigue_cycles):
        if row['quantity'] in ('fatigue_factor', 'fatigue_life'):
            row['note'] += ' For a frame this is the members away from welds: a welded joint is rated far lower.'
        rows.append(row)
    return rows


def _glide(context, speed, angle, height, elevator, wind=0.0):
    from mtstudio.flight import glide
    meshes, _ = context.built()
    if not meshes:
        raise NotApplicable('The model produced no solids to fly.')
    try:
        plane = glide.plane_from_meshes(meshes, getattr(context, 'port_results', None))
        flown = glide.simulate(plane, {'speed': speed, 'angle': angle, 'height': height, 'elevator': elevator, 'wind': wind})
    except ValueError as error:
        raise NotApplicable(str(error)) from error
    summary, notes, steady = flown['summary'], ' '.join(plane.get('notes') or []), flown['trim']
    air = f'{abs(wind):g} m/s {"head" if wind > 0 else "tail"} wind' if wind else 'still air'
    rows = [measurement('distance', summary['distance_m'], 'm', note=f'A teaching model: steady coefficients, {air}, no roll or yaw. {notes}'.strip()), measurement('flight_time', summary['time_s'], 's'),
            measurement('distance_per_height', summary['distance_per_height'], 'ratio', note='Distance flown per metre of launch height (the throw adds to it: not the glide ratio).'),
            measurement('static_margin', steady['static_margin_percent'], '%', note='How far the centre of mass is ahead of the neutral point, in % of the mean chord; above 0 is stable.')]
    if steady.get('glide_ratio') is not None:   # audit SIM-021: the plane's own glide ratio, lift over drag in the steady glide
        rows += [measurement('trim_glide_ratio', steady['glide_ratio'], 'ratio', note='Lift over drag in the steady glide: metres forward per metre down.'),
                 measurement('trim_speed', steady['speed_m_s'], 'm/s', note='Air speed of the steady glide.')]
    return rows + [
            measurement('landing_speed', summary['landing_speed_m_s'], 'm/s'), measurement('largest_alpha', summary['largest_alpha_deg'], 'deg', note='Above about 25 degrees the wing stalls.'),
            measurement('flies', summary['verdict'] == 'glides', '', note=summary['why']), measurement('verdict', summary['verdict'], '', note=summary['why'])]


def usual_case(root, source_path, case) -> tuple[str, str]:
    """(the load case a Solid stress check uses, what to say about it): 'design' or the first one when the project has no case called default."""
    project = _project_of(source_path)
    if not project:
        raise NotApplicable('Solid stress needs a model inside a User Library project, which keeps the load cases.')
    cases = loadcases.read(root, project)['cases']
    chosen = ''
    if case == 'default' and case not in cases and cases:
        case = 'design' if 'design' in cases else next(iter(cases))
        chosen = f' Load case {case} (the project has no case called default).'
    if case not in cases:
        raise NotApplicable(f'The project has no load case called {case!r} (it has: {", ".join(sorted(cases)) or "none yet"}).')
    return case, chosen


def _solid(context, case, default_material, size, modes, fatigue_loading='', fatigue_cycles=1e6, solver='fitted'):
    """Solid stress on cubes or a fitted mesh (audit SIM-042): the same load cases as the frame check, with faces as normals."""
    from mtstudio.physics.solid_fea import Unsupported
    from mtstudio.studio import studio_simulation
    case, chosen = usual_case(context.root, context.source_path, case)
    try:
        fatigue = {'loading': fatigue_loading, 'cycles': float(fatigue_cycles or 1e6)} if fatigue_loading else None
        answer = studio_simulation.solid(context.root, {'path': context.source_path, 'case': case, 'default_material': default_material or None,
                                                         'size': float(size) if size else None, 'modes': int(modes or 0), 'fatigue': fatigue, 'solver': solver or 'fitted'}, context.built()[0])
    except Unsupported as error:
        raise NotApplicable(f'Unsupported: {error}') from error
    except ValueError as error:
        raise NotApplicable(str(error)) from error
    m = answer['summary']
    fitted = m['solver'] == 'fitted'
    mesh = f"{m['solver_name']}, {m['cells']} ten-node tetrahedra of {m['size_m'] * 1000:.3g} mm" if fitted else f"voxel mesh of {m['cells']} cubes of {m['size_m'] * 1000:.3g} mm, solver {m['solver_name']}"
    note = f"Linear elastic, {mesh}; load case {case}.{chosen} " + ' '.join(m['notes'])
    rows = [measurement('max_von_mises', m['max_von_mises_mpa'], 'mpa', note=note), measurement('max_displacement', m['max_displacement_m'], 'm', note=note),
            measurement('elements' if fitted else 'cubes', m['cells'], 'count'), measurement('reactions_balance', bool(answer['hand_checks'][0]['ok']), '', note=answer['hand_checks'][0]['solver'])]
    if fitted:
        rows += [measurement('mesh_change', m['peak_change'], 'ratio', note='How much the peak stress moved from the first mesh to the finer one.' + (' The peak is at a support or a sharp inside corner, where it has no true value.' if m['peak_kind'] in ('support', 'corner') else '')), measurement('mesh_settled', m['settled'], '', note=note)]
    if m.get('clear_mpa') is not None:
        rows.append(measurement('max_von_mises_away', m['clear_mpa'], 'mpa', note=f"The most stress away from supports and sharp inside corners; it changed by {m['clear_change'] * 100:.1f} % between the two meshes."))
    if m['safety_factor'] is not None:
        rows.append(measurement('safety_factor', m['safety_factor'], 'ratio', note='Yield strength over the largest von Mises stress. ' + note))
    if m['frequencies_hz']:
        rows.append(measurement('first_frequency', m['frequencies_hz'][0], 'hz', note='Lowest natural frequency with the supports of the case.'))
    worst = m.get('fatigue') or {}
    if fatigue_loading and not worst.get('loading'):
        rows.append(measurement('fatigue_rated', False, '', note='Not rated: ' + ' '.join(worst.get('skipped') or ['no material with an ultimate strength'])))
    if worst.get('loading'):
        rows.append(measurement('fatigue_rated', True, '', note=' '.join(worst.get('skipped') or [])))
        note = f"{worst['loading']} load, {worst['cycles']:.3g} cycles, {worst['material']}: {worst['note']}" + (f" {worst['caution']}" if worst.get('caution') else '')
        rows.append(measurement('fatigue_factor', worst['factor'] if worst['factor'] is not None else 1e9, 'ratio', note=note))
        rows.append(measurement('fatigue_life', worst['life_cycles'] if worst['life_cycles'] is not None else 1e12, 'count',
                                note='Cycles to failure at this stress; 1e12 means below the endurance limit. ' + note))
    return rows


def _thermal(context, heat_case, default_material, size):
    """Steady heat conduction on the cubes of Solid stress (audit SIM-043). heat_case is JSON text: temperatures, heat, convection."""
    import json
    from mtstudio.physics.solid_fea import Unsupported
    from mtstudio.studio import studio_simulation
    try:
        case = json.loads(heat_case) if isinstance(heat_case, str) else heat_case
    except ValueError as error:
        raise NotApplicable(f'heat_case is not JSON: {error}') from error
    try:
        answer = studio_simulation.thermal(context.root, {'path': context.source_path, 'thermal': case, 'default_material': default_material or None,
                                                           'size': float(size) if size else None}, context.built()[0])
    except Unsupported as error:
        raise NotApplicable(f'Unsupported: {error}') from error
    except ValueError as error:
        raise NotApplicable(str(error)) from error
    m = answer['summary']
    note = f"Steady conduction, voxel mesh of {m['cells']} cubes of {m['size_m'] * 1000:.3g} mm. " + ' '.join(m['notes'])
    return [measurement('max_temperature', m['max_temperature_c'], 'degc', note=note), measurement('min_temperature', m['min_temperature_c'], 'degc', note=note),
            measurement('heat_in', m['heat_in_w'], 'w'), measurement('to_air', m['to_air_w'], 'w'), measurement('cubes', m['cells'], 'count'),
            measurement('heat_balance', bool(answer['hand_checks'][0]['ok']), '', note=answer['hand_checks'][0]['solver'])]

def register_physics():
    register(Evaluator('structure.frame', 'Frame under load', 'Stress, deflection and safety factor of the weldment members under a named load case (supports, loads, self-weight), by linear beam theory.',
                       (Output('max_deflection', 'm', 'number', 'Largest displacement of any joint'), Output('max_stress', 'mpa', 'number', 'Largest normal stress in any member'), Output('max_von_mises', 'mpa', 'number', 'Largest stress with shear and torsion included'),
                        Output('safety_factor', 'ratio', 'number', 'The smaller of the yield and buckling factors'), Output('yield_safety_factor', 'ratio', 'number', 'Yield strength over the largest von Mises stress'),
                        Output('buckling_factor', 'ratio', 'number', 'How many times the loads may grow before the frame buckles'), Output('stable', '', 'bool', 'The supports hold the frame'),
                        Output('members', 'count', 'number', 'Members analysed'), Output('pieces', 'count', 'number', 'Separate connected groups of members'), Output('mass_modelled', 'kg', 'number', 'Mass of the members analysed'),
                        Output('equilibrium_error', 'n', 'number', 'Reactions plus loads, should be near zero'), Output('equilibrium_moment_error', 'nm', 'number', 'Moments of reactions plus loads, should be near zero'),
                        Output('mesh_change', 'ratio', 'number', 'Change of the largest stress at twice the pieces (only with mesh_check)'),
                        Output('first_frequency', 'hz', 'number', 'Lowest natural frequency with the supports of the case'),
                        Output('fatigue_factor', 'ratio', 'number', 'How many times a repeated load may grow before fatigue failure of the members at the cycles asked (only with fatigue_loading; welds are rated lower)'),
                        Output('fatigue_life', 'count', 'number', 'Cycles to fatigue failure of the members at this load; 1e12: below the endurance limit'), Output('fatigue_rated', '', 'bool', 'A material could be rated for fatigue (it needs an ultimate strength)')),
                       _frame, requires=('model', 'solids'), fidelity=2, cost={'seconds': 3.0, 'money': 0.0},
                       args={'case': {'type': 'text', 'default': 'default', 'description': 'Name of the load case in the project\'s harness/loadcases.json'},
                             'default_material': {'type': 'text', 'default': '', 'description': 'Material for members that have none (optional; otherwise they stop the analysis)'},
                             'fasteners': {'type': 'text', 'default': 'off', 'description': 'off: bolts, screws and pins are left out; pins: they hold the members they pass through and let them turn about the fastener axis; rigid: they hold them rigidly'},
                             'mesh_check': {'type': 'bool', 'default': False, 'description': 'Also solve with twice as many pieces per member and report the change (twice the time)'},
                             'joints': {'type': 'text', 'default': 'welds', 'description': 'welds: members are joined where they meet and where a weld bead or plate touches two; touching: every pair of touching members is joined too'},
                             'fatigue_loading': {'type': 'text', 'default': '', 'description': 'Empty: no fatigue check; pulsating (0 to the load and back) or reversed (the load one way then the other)'},
                             'fatigue_cycles': {'type': 'number', 'default': 1e6, 'description': 'Cycles the frame must last, for the fatigue factor'}}))
    from mtstudio.flight import glide
    register(Evaluator('structure.solid', 'Solid stress', 'Stress, movement and safety factor of solid parts under a named load case, by linear finite elements on a fitted mesh (Gmsh and CalculiX; the usual one) or on cubes (quick); '
                       'also the lowest natural frequency.',
                       (Output('max_von_mises', 'mpa', 'number', 'Largest von Mises stress'), Output('max_displacement', 'm', 'number', 'Largest movement'),
                        Output('safety_factor', 'ratio', 'number', 'Yield strength over the largest von Mises stress'), Output('first_frequency', 'hz', 'number', 'Lowest natural frequency'),
                        Output('cubes', 'count', 'number', 'Cubes in the mesh (solver quick)'), Output('elements', 'count', 'number', 'Tetrahedra in the finer mesh (solver fitted)'),
                        Output('mesh_change', 'ratio', 'number', 'Change of the largest stress from the first mesh to the finer one (solver fitted)'),
                        Output('mesh_settled', '', 'bool', 'That change is at most 5 % and the peak is not at a support or a sharp inside corner (solver fitted)'), Output('max_von_mises_away', 'mpa', 'number', 'The most stress away from supports and sharp inside corners (solver fitted)'), Output('reactions_balance', '', 'bool', 'The reactions carry the loads'),
                        Output('fatigue_factor', 'ratio', 'number', 'How many times a repeated load may grow before fatigue failure at the cycles asked (only with fatigue_loading)'), Output('fatigue_life', 'count', 'number', 'Cycles to fatigue failure at this load; 1e12: below the endurance limit'), Output('fatigue_rated', '', 'bool', 'A material could be rated for fatigue (it needs an ultimate strength)')),
                       _solid, requires=('model', 'solids'), fidelity=3, cost={'seconds': 60.0, 'money': 0.0},
                       args={'case': {'type': 'text', 'default': 'default', 'description': 'Name of the load case in the project\'s harness/loadcases.json (supports and loads on faces: give a normal)'},
                             'default_material': {'type': 'text', 'default': '', 'description': 'Material for parts that have none'},
                             'size': {'type': 'number', 'default': 0, 'description': 'Cube or element size in metres (0: chosen from the part)'},
                             'solver': {'type': 'text', 'default': 'fitted', 'description': 'fitted: the exact shape in curved tetrahedra on two mesh sizes, about a minute, for a stress to rely on; quick: equal cubes, seconds, rough at holes, fillets and curved faces. Quick only when the person agrees to it'},
                             'fatigue_loading': {'type': 'text', 'default': '', 'description': 'Empty: no fatigue check; pulsating (0 to the load and back) or reversed (the load one way then the other)'},
                             'fatigue_cycles': {'type': 'number', 'default': 1e6, 'description': 'Cycles the part must last, for the fatigue factor'},
                             'modes': {'type': 'number', 'default': 1, 'description': 'Natural frequencies to find (0: none)'}}))
    register(Evaluator('thermal.steady', 'Steady temperatures', 'Steady temperatures in solid parts by conduction on a mesh of cubes: faces held at a temperature, '
                       'heat put in and cooling to the air. The hottest and coldest point and where the heat goes.',
                       (Output('max_temperature', 'degc', 'number', 'Highest temperature'), Output('min_temperature', 'degc', 'number', 'Lowest temperature'),
                        Output('heat_in', 'w', 'number', 'Heat put in'), Output('to_air', 'w', 'number', 'Heat that leaves to the air'),
                        Output('cubes', 'count', 'number', 'Cubes in the mesh'), Output('heat_balance', '', 'bool', 'Heat in equals heat out')),
                       _thermal, requires=('model', 'solids'), fidelity=3, cost={'seconds': 5.0, 'money': 0.0},
                       args={'heat_case': {'type': 'text', 'default': '', 'description': 'JSON: {"temperatures": [{"at": [x, y, z], "normal": [nx, ny, nz], "celsius": 20}], '
                                                                                        '"heat": [{"at": [...], "normal": [...], "watts": 5}], "convection": [{"h": 10, "ambient": 20}]} '
                                                                                        '(metres; no "at" on a convection row: the whole outer surface)'},
                             'default_material': {'type': 'text', 'default': '', 'description': 'Material for parts that have none'},
                             'size': {'type': 'number', 'default': 0, 'description': 'Cube size in metres (0: about 9000 cubes)'}}))
    register(Evaluator('flight.glide', 'Glider flight', 'How far and how well a hand-thrown glider flies: distance, time, glide ratio, landing speed, and whether it glides, stalls, dives or tumbles.',
                       (Output('distance', 'm', 'number', 'Distance flown'), Output('flight_time', 's', 'number', 'Time in the air'), Output('distance_per_height', 'ratio', 'number', 'Distance per metre of launch height'), Output('trim_glide_ratio', 'ratio', 'number', 'Lift over drag in the steady glide'),
                        Output('trim_speed', 'm/s', 'number', 'Air speed of the steady glide'), Output('static_margin', '%', 'number', 'Centre of mass ahead of the neutral point, % of chord'),
                        Output('landing_speed', 'm/s', 'number', 'Speed at landing'), Output('largest_alpha', 'deg', 'number', 'Largest angle of attack'),
                        Output('flies', '', 'bool', 'It settles into a glide'), Output('verdict', '', 'text', 'glides, stalls, dives or tumbles')),
                       _glide, requires=('model', 'solids'), fidelity=1, cost={'seconds': 4.0, 'money': 0.0},
                       args={'speed': {'type': 'number', 'default': glide.LAUNCH['speed'], 'description': 'Launch speed, m/s'}, 'angle': {'type': 'number', 'default': glide.LAUNCH['angle'], 'description': 'Launch angle above the horizon, degrees'},
                             'height': {'type': 'number', 'default': glide.LAUNCH['height'], 'description': 'Launch height, m'}, 'elevator': {'type': 'number', 'default': glide.LAUNCH['elevator'], 'description': 'Trailing edge bent up, degrees'},
                             'wind': {'type': 'number', 'default': 0.0, 'description': 'Head wind, m/s (negative: tail wind)'}}))


register_physics()
