"""Load cases and the frame check for agents (audit SIM-033, SIM-034): what a person does in Analysis > Strength > Frame check.

    loads.list         the project's load cases (harness/loadcases.json), with what each holds
    loads.save         keep a load case: supports, loads, line loads, self-weight, a factor or a combination of other cases
    structure.ready    "Ready to run?" for a model and a case: what would stop the frame check, before it runs
    solid.ready        before Solid stress: the model builds, how many cubes, a support and a load (no solve)
    thermal.check      steady temperatures in solid parts: held faces, heat in, cooling to the air
    solid.check        Solid stress of solid parts: stress, movement, safety factor, frequencies, reaction balance
    structure.check    run the frame check and read the answer: safety factor and what sets it, buckling, stress, movement, hand checks

The cases are the same file the person's panel and the structure.frame evaluator use, so a case an agent keeps is one a requirement can name.
Points are in model metres, forces in newtons. A point should be on a member's centre line (structure.ready says how far off one is).
"""
from __future__ import annotations

from mtstudio.harness import loadcases
from mtstudio.harness.tools import Param, Tool, ToolError, register, result, source

TOOLS = ['loads.list', 'loads.save', 'structure.ready', 'structure.check', 'solid.ready', 'solid.check', 'thermal.check']


def _project(context, source_path: str = '') -> str:
    parts = str(source_path or '').replace('\\', '/').split('/')
    project = context.project or (parts[1] if len(parts) > 2 and parts[0] == 'User Library' else '')
    if not project:
        raise ToolError('Load cases belong to a User Library project.', hint='Give source_path="User Library/<project>/<model>.mt".')
    return project


def _list(context, source_path: str = ''):
    project = _project(context, source_path)
    cases = loadcases.read(context.root, project)['cases']
    rows = [{'name': name, 'supports': len(case.get('supports') or []), 'loads': len(case.get('loads') or []),
             'line_loads': len(case.get('line_loads') or []), 'gravity': case.get('gravity'), 'factor': case.get('factor', 1.0),
             'combine': case.get('combine') or {}} for name, case in cases.items()]
    return result({'project': project, 'cases': rows, 'fixity': list(loadcases.FIXITY)}, [source('doc', f'User Library/{project}/harness/loadcases.json', 'Load cases')])


def _save(context, name: str, case: dict, source_path: str = ''):
    project = _project(context, source_path)
    try:
        saved = loadcases.save(context.root, project, str(name), case)
    except ValueError as error:
        raise ToolError(str(error), hint='A case is {"supports": [{"at": [x, y, z], "fixity": "fixed"}], "loads": [{"at": [x, y, z], "force": [fx, fy, fz]}], '
                        '"gravity": true}; a line load is {"along": [[x, y, z], [x, y, z]], "per_metre": [qx, qy, qz]}; a combination is {"combine": {"dead": 1.35, "live": 1.5}}.') from None
    return result({'saved': name, 'project': project, 'cases': sorted(saved['cases'])})


def _payload(context, source_path: str, case: str, case_def: dict | None) -> dict:
    from mtstudio.harness.tools import model_path
    model_path(context, source_path)   # inside the library, a .mt file
    if not case and not case_def:
        raise ToolError('Name a load case (loads_list) or give case_def.', hint='structure_ready(source_path="...", case="lift")')
    return {'path': source_path, **({'case': case} if case else {'case_def': case_def})}


def _ready(context, source_path: str, case: str = '', case_def: dict | None = None):
    from mtstudio.studio import studio_simulation
    answer = studio_simulation.check(context.root, _payload(context, source_path, case, case_def))
    answer.pop('lines', None)
    return result(answer)


def _check(context, source_path: str, case: str = '', case_def: dict | None = None, mesh_check: bool = False):
    from mtstudio.studio import studio_simulation
    payload = _payload(context, source_path, case, case_def)
    ready = studio_simulation.check(context.root, payload)
    if not ready['ready']:
        raise ToolError('The frame check cannot run yet: ' + '; '.join(f"{row['label']}: {row['detail']}" for row in ready['checks'] if not row['ok']),
                        hint='Fix what structure_ready reports, then run again.')
    answer = studio_simulation.frame(context.root, {**payload, 'mesh_check': bool(mesh_check)})
    worst = sorted(answer['members'], key=lambda row: -(row['use'] or 0))[:5]
    return result({'summary': answer['summary'], 'most_used_members': worst, 'reactions': answer['reactions'], 'hand_checks': answer['hand_checks']},
                  [source('model', source_path)])


ASK_QUICK = 'Tell the person why Fitted could not run and ask whether to use solver quick: seconds, but the peak stress at holes, fillets and curved faces can be well off.'


def _solid_ready(context, source_path: str, case: str = '', case_def: dict | None = None, size: float = 0, solver: str = 'fitted'):
    from mtstudio.studio import studio_simulation
    return result(studio_simulation.solid_check(context.root, {**_payload(context, source_path, case, case_def), **({'size': size} if size else {}), 'solver': solver}))


def _solid_check(context, source_path: str, case: str = '', case_def: dict | None = None, size: float = 0, modes: int = 1, solver: str = 'fitted'):
    from mtstudio.physics.solid_fea import Unsupported
    from mtstudio.studio import studio_simulation
    payload = {**_payload(context, source_path, case, case_def), **({'size': size} if size else {}), 'modes': int(modes or 0), 'solver': solver}
    ready = studio_simulation.solid_check(context.root, payload)
    if not ready['ready']:
        raise ToolError('Solid stress cannot run yet: ' + '; '.join(f"{row['label']}: {row['detail']}" for row in ready['checks'] if not row['ok']),
                        hint=ASK_QUICK if solver == 'fitted' and 'Quick solver' in str(ready['checks']) else 'Fix what solid_ready reports, then run again.')
    try:
        answer = studio_simulation.solid(context.root, payload)
    except Unsupported as error:
        raise ToolError(str(error), hint='Hold more of the part: a whole face, or a reach around the support point.') from error
    except ValueError as error:
        raise ToolError(str(error), hint=ASK_QUICK if solver == 'fitted' else 'Fix what it says, then run again.') from error
    return result({'summary': answer['summary'], 'hand_checks': answer['hand_checks']}, [source('model', source_path)])


def _thermal_check(context, source_path: str, heat_case: dict, size: float = 0, default_material: str = ''):
    from mtstudio.harness.tools import model_path
    from mtstudio.physics.solid_fea import Unsupported
    from mtstudio.studio import studio_simulation
    model_path(context, source_path)
    payload = {'path': source_path, 'thermal': heat_case, **({'size': size} if size else {}), **({'default_material': default_material} if default_material else {})}
    ready = studio_simulation.thermal_check(context.root, payload)
    if not ready['ready']:
        raise ToolError('Thermal cannot run yet: ' + '; '.join(f"{row['label']}: {row['detail']}" for row in ready['checks'] if not row['ok']),
                        hint='Give each part a material with a conductivity, and hold a face at a temperature or cool the part to the air.')
    try:
        answer = studio_simulation.thermal(context.root, payload)
    except Unsupported as error:
        raise ToolError(str(error), hint='Hold a face at a temperature or add cooling to the air.') from error
    return result({'summary': answer['summary'], 'hand_checks': answer['hand_checks']}, [source('model', source_path)])


def register_all():
    register(Tool('loads.list', 'List load cases', 'The load cases of the project: supports, loads, self-weight, factors and combinations. Use them by name in structure_check '
                  'and in a structure.frame requirement.', (Param('source_path', 'string', 'A model of the project, such as User Library/Frames/Rack.mt', False),), _list,
                  returns='{project, cases: [{name, supports, loads, line_loads, gravity, factor, combine}], fixity}', example='loads_list(source_path="User Library/Frames/Rack.mt")'))
    register(Tool('loads.save', 'Keep a load case', 'Keep a load case in the project, under a name, for the frame check. Points in metres on member centre lines, forces in newtons. '
                  'fixity is fixed, pinned, roller_x, roller_y or roller_z (the roller moves along that axis). Self-weight: "gravity": true, or a factor. "factor" scales the case; '
                  '"combine" {name: factor} adds saved cases.',
                  (Param('name', 'string', 'The case name, such as lift'), Param('case', 'object', 'The case, as described'),
                   Param('source_path', 'string', 'A model of the project', False)), _save, access='act',
                  returns='{saved, project, cases}',
                  example='loads_save(name="lift", source_path="User Library/Frames/Rack.mt", case={"supports": [{"at": [0, 0, 0], "fixity": "fixed"}], "loads": [{"at": [0.4, 0.3, 0], "force": [0, 0, -500]}], "gravity": true})'))
    register(Tool('structure.ready', 'Ready to run?', 'Before a frame check: does the model build, are members found, has every member a material, is every support and load on a member. '
                  'Runs no solve.', (Param('source_path', 'string', 'The model, a weldment frame'), Param('case', 'string', 'A saved case name', False),
                                     Param('case_def', 'object', 'A case not saved: supports and loads, as loads_list shows them', False, default={})), _ready,
                  returns='{ready, checks: [{label, ok, detail}]}', example='structure_ready(source_path="User Library/Frames/Rack.mt")'))
    register(Tool('structure.check', 'Frame check', 'Run the frame check of a weldment frame under a load case: the safety factor (the smaller of yield and buckling) and what sets it, '
                  'the buckling factor, the most stress and movement, the mass, the most used members, reactions, and checks a person can make by hand.',
                  (Param('source_path', 'string', 'The model, a weldment frame'), Param('case', 'string', 'A saved case name', False),
                   Param('case_def', 'object', 'A case not saved', False, default={}),
                   Param('mesh_check', 'boolean', 'Also solve with every member cut in two and report how much the answer changed', False, default=False)), _check,
                  returns='{summary, most_used_members, reactions, hand_checks}',
                  example='structure_check(source_path="User Library/Frames/Rack.mt", case="lift")'))
    case_params = (Param('source_path', 'string', 'The model: solid parts'), Param('case', 'string', 'A saved case name', False),
                   Param('case_def', 'object', 'A case not saved: supports and loads with "normal" (the face, as its outward direction) and "radius" (m, how far round '
                         'the point; none: the whole flat face)', False, default={}),
                   Param('size', 'number', 'Element or cube size in metres (0: chosen for the part)', False, default=0))
    register(Tool('thermal.check', 'Steady temperatures', 'Steady temperatures in solid parts by conduction on a mesh of cubes: the hottest and coldest point, '
                  'where the heat goes, and a heat balance. No radiation, no heating up over time.',
                  (Param('source_path', 'string', 'The model: solid parts with materials that have a conductivity'),
                   Param('heat_case', 'object', 'temperatures [{at, normal?, radius?, celsius}], heat [{at, normal?, radius?, watts}], convection [{h W/m2K, ambient C, at?, normal?, radius?}]; '
                         'points in metres; a convection row with no "at" cools the whole outer surface'),
                   Param('size', 'number', 'Cube size in metres (0: about 9000 cubes)', False, default=0),
                   Param('default_material', 'string', 'Material for parts that have none', False, default='')), _thermal_check,
                  returns='{summary, hand_checks}',
                  example='thermal_check(source_path="User Library/Brackets/Bracket.mt", heat_case={"heat": [{"at": [0.1, 0, 0.01], "normal": [1, 0, 0], "watts": 5}], "convection": [{"h": 10, "ambient": 20}]})'))
    solver_param = Param('solver', 'string', 'fitted (the usual one): the exact shape in curved tetrahedra on two mesh sizes, about a minute; quick: equal cubes, seconds, rough at holes, fillets and curved faces. When fitted cannot run, say why and ask the person before using quick', False, default='fitted')
    register(Tool('solid.ready', 'Ready to run Solid stress?', 'Before Solid stress: does the model build, is the solver on this computer, is the part held and loaded. Runs no solve.',
                  (*case_params, solver_param), _solid_ready, returns='{ready, checks: [{label, ok, detail}], size}', example='solid_ready(source_path="User Library/Project/Model.mt")'))
    register(Tool('solid.check', 'Solid stress', 'Linear stress of solid parts, on a fitted mesh (the usual one: also how much the peak moved between two meshes) or on cubes (quick): the most von Mises stress and where, the safety factor against yield, the most '
                  'movement, the lowest natural frequencies, and whether the reactions carry the loads. Peaks at sharp corners and support edges grow with finer cubes.',
                  (*case_params, solver_param, Param('modes', 'number', 'Natural frequencies to find (0: none)', False, default=1)), _solid_check,
                  returns='{summary, hand_checks}',
                  example='solid_check(source_path="User Library/Brackets/Bracket.mt", case_def={"supports": [{"at": [0, 0, 0.01], "normal": [-1, 0, 0]}], "loads": [{"at": [0.1, 0, 0.01], "normal": [1, 0, 0], "force": [0, 0, -500]}]})'))


register_all()
