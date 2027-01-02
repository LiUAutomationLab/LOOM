"""Tools that let an agent see a model as the Studio does: which projects and models there are, a model's MT, what it builds, a picture of it,
and (propose) handing a changed draft in for a person to review.

They are offered to outside agents over MCP (mcp_server.StudioServer) and are ordinary harness tools, so Studio's own agents may use them too.
Reading and building never change a file. "The draft" is the one this connection opened with draft_open; without a path, a tool works on it
when one is open, else it needs `source_path`.
"""
from __future__ import annotations

import base64
import time
from pathlib import Path

from mtstudio.harness import outside_agent
from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, model_path, register, result, source
from mtstudio.language.path_scope import mt_files

MAX_MT = 120_000
MAX_BODIES = 60


def _target(context: ToolContext, source_path: str):
    """(source_path, draft or None): the open draft when no path is given or the path is the draft's; else a model file, checked."""
    draft = context.state.get('draft')
    if not source_path:
        if draft is None:
            raise ToolError('No draft is open and no model was named.', hint='Give source_path (studio_projects lists the models), or open one with draft_open.')
        return draft.source_path, draft
    if draft is not None and source_path.replace('\\', '/') == draft.source_path:
        return draft.source_path, draft
    file = model_path(context, source_path)
    if not file.is_file():
        raise ToolError(f'There is no model at {source_path}.', hint='studio_projects lists the models of each project.')
    path = file.relative_to(Path(context.root).resolve()).as_posix()
    outside_agent.in_scope(context, path)
    return path, None


def subject(context: ToolContext, source_path: str = ''):
    """The model a read tool looks at: the open draft, or a saved file built as it is (so an agent at 'read', which cannot open a draft,
    can probe, select and measure it) (TL-004)."""
    from mtstudio.harness.draft import Draft
    path, draft = _target(context, source_path)
    return draft if draft is not None else Draft(context.root, path)


def _studio_measure(context: ToolContext, evaluator: str, source_path: str = '', args=None):
    from mtstudio.harness import draft_tools
    return draft_tools._measure(context, evaluator, args or {}, draft=subject(context, source_path))   # TL-004


def _built(context: ToolContext, source_path: str):
    from mtstudio.harness.draft import Draft
    path, draft = _target(context, source_path)
    model = draft if draft is not None else Draft(context.root, path)
    if getattr(model, 'kind', 'model') != 'model':
        raise ToolError(f'{path} is a drawing, not a model: it has no 3D build.', hint='Use draft_state to read a drawing draft.')
    evaluation = model.context()
    meshes, warnings = evaluation.built()
    return path, draft is not None, evaluation, meshes, warnings


def _projects(context: ToolContext, project=''):
    from mtstudio.studio.library_main import assemblies, main_models
    root = Path(context.root)
    pinned = context.state.get('pinned_project') or ''
    folder = root / 'User Library'
    names = [pinned, *sorted(set(context.state.get('imported_projects') or ()) - {pinned})] if pinned else sorted(item.name for item in folder.iterdir() if item.is_dir() and not item.name.startswith('.')) if folder.is_dir() else []
    if project:
        if project not in names:
            raise ToolError(f'There is no project {project!r} an outside agent can open here.', hint='Projects: ' + ', '.join(names[:40]) + '.')
        names = [project]
    rows = []
    for name in names:
        models = sorted(path.relative_to(root).as_posix() for path in mt_files((folder / name))
                        if not any(part.startswith('.') or part in {'harness', 'output'} for part in path.relative_to(folder / name).parts[:-1]))
        found = assemblies(root, models)
        main = main_models(root, models, found).get(name)
        rows.append({'project': name, **({'main': main} if main else {}), 'models': models[:80], 'more': max(0, len(models) - 80)})
    return result({'projects': rows, 'pinned': pinned}, [source('model', 'User Library', 'User Library')])


def _read_mt(context: ToolContext, source_path=''):
    path, draft = _target(context, source_path)
    if draft is not None:
        text, origin = draft.source, 'draft'
    else:
        from mtstudio.language.mt_source_document import read_source
        text, origin = read_source(Path(context.root) / path), 'file'
    cut = len(text) > MAX_MT
    return result({'source_path': path, 'from': origin, 'mt': text[:MAX_MT], 'cut': cut, 'characters': len(text)}, [source('model', path)])


def _build(context: ToolContext, source_path=''):
    path, of_draft, evaluation, meshes, warnings = _built(context, source_path)
    bodies = []
    for mesh in meshes:
        if not isinstance(mesh, dict):
            continue
        bodies.append({'label': mesh.get('label') or mesh.get('id'), 'kind': mesh.get('kind'), 'material': mesh.get('material'), 'volume_m3': mesh.get('volume'),
                       'bounds_m': mesh.get('bounds'), 'faces': mesh.get('face_count'), 'authored_at': (mesh.get('authored_at') or {}).get('source_path')})
    from mtstudio.harness.model_answerer import _trim
    outputs = _trim(evaluation.port_results) if evaluation.port_results else None
    solids = sum(1 for row in bodies if str(row['kind'] or '').endswith('solid'))
    data = {'source_path': path, 'built': 'draft' if of_draft else 'file', 'builds': bool(bodies), 'bodies': bodies[:MAX_BODIES], 'more_bodies': max(0, len(bodies) - MAX_BODIES),
            'solids': solids, 'warnings': [str(item)[:300] for item in warnings[:20]], 'outputs': outputs}
    return result(data, [source('model', path)])


def _screenshot(context: ToolContext, source_path='', view='iso', width=800, height=600, side=''):
    from mtstudio.harness import snapshot
    view = side or view   # view_look calls it side: either word works here (TL-026)
    path, of_draft, _, meshes, _ = _built(context, source_path)
    try:
        png, facts = snapshot.picture(meshes, view=view, width=width, height=height)
    except ValueError as error:
        raise ToolError(str(error), hint='studio_build says what the model produced and the warnings it raised.') from error
    except ImportError as error:
        raise ToolError(f'Pictures need numpy and Pillow in the Studio\'s Python: {error}') from error
    data = {'source_path': path, 'built': 'draft' if of_draft else 'file', **facts,
            'image': {'mime': 'image/png', 'base64': base64.b64encode(png).decode('ascii')}}
    return result(data, [source('model', path)])


def agent_guards(context: ToolContext, run: dict) -> list[dict]:
    """The hand-in's guards as the agent may see them: none that names a hidden requirement (a practice volume) or reports what newly passes."""
    try:
        hidden = briefs_module().hidden_ids(briefs_module().read(context.root, run['project'])['brief'])
    except (ValueError, KeyError, OSError):
        hidden = set()
    if not hidden:
        return run.get('guards', [])
    return [row for row in run.get('guards', []) if row.get('requirement') not in hidden and row.get('code') not in ('improved', 'not-met')]


def briefs_module():
    from mtstudio.harness import brief
    return brief


def _submit(context: ToolContext, task, summary, model=''):
    """Hand in the open draft, or every open file with changes (file tools: a new assembly and its parts), one proposal each."""
    from mtstudio.harness import file_tools, product_tools
    if product_tools.open_part(context):
        raise ToolError(f'The part {product_tools.open_part(context)} is still open.', hint='product_finish() saves it and goes back to the assembly; then hand the assembly in.')
    held = file_tools.drafts(context)
    current = context.state.get('draft')
    pending = [draft for path, draft in sorted(held.items()) if draft.script and draft is not current] + ([current] if current is not None else [])
    if len(pending) <= 1:
        return _submit_one(context, task, summary, model)
    said = []
    for draft in pending:      # every file is looked at before any is handed in: a notice about the second left the first one in, unsaid
        context.state['draft'] = draft
        try:
            if draft.script:
                _look_at_build(context)
        except ToolError as error:
            said.append((str(error), error.hint))
    if said:
        raise ToolError('\n\n'.join(text for text, _ in said), hint=said[0][1], steer=True)
    handed = []
    for draft in pending:
        context.state['draft'] = draft
        if not draft.script:
            continue
        one = _submit_one(context, task, summary, model)
        handed.append(one['data'])
        if one['data']['status'] == 'proposed':
            held.pop(draft.source_path, None)
    context.state['draft'] = None
    last = handed[-1]
    return result({**last, 'runs': handed, 'next': f'{len(handed)} proposals, one per file. A person reviews each in Studio: Orchestrate > Proposals.'},
                  [source('model', row.get('source_path', '')) for row in handed if row.get('source_path')])


def _look_at_build(context: ToolContext) -> None:
    """The round Studio's own agents get (design_agent._quality_round), for an outside one: its first hand-in comes back once with what makes
    the model hard to change. Handing in again goes through, mended or not."""
    from mtstudio.harness import build_quality, product_tools
    draft = context.state.get('draft')
    told = context.state.setdefault('quality_told', {})
    if draft is None or draft.source_path in told:
        return
    card = build_quality.of_draft(draft, edits=len(draft.script), created=not draft.base.strip())
    told[draft.source_path] = build_quality.new_faults(card)
    text = build_quality.round_text(card, build_quality.HAND_IN_AGAIN) if card else ''
    compare = product_tools.compare_once(context, draft)
    if compare:
        raise ToolError('\n\n'.join(said for said in (text, compare) if said), hint='Mend with the draft tools, then studio_submit again: it goes through then.', steer=True)
    if text:
        raise ToolError(text, hint='Mend with the draft tools, check with draft_measure model.quality, then studio_submit again.', steer=True)


def _submit_one(context: ToolContext, task, summary, model=''):
    _look_at_build(context)
    run = outside_agent.submit(context, task, summary, context.state.get('client_name', ''), model)
    run = {**run, 'guards': agent_guards(context, run)}   # the verdicts of an answer key go to the person, not back to the agent
    failed = [row for row in run['guards'] if row['level'] == 'fail'] or ([{}] if run.get('status') == 'failed' else [])
    return result({'run': run['id'], 'project': run['project'], 'source_path': run['source_path'], 'status': run['status'], 'message': run.get('message', ''),
                   'guards': [{key: row[key] for key in ('level', 'code', 'message')} for row in run.get('guards', [])],
                   'next': 'A person reviews it in Studio: Orchestrate > Proposals, then Apply, Reject or open it as a copy to compare.' if not failed else 'Not proposed. Fix what the failing guard says and hand in again (the draft is still open).'},
                  [source('model', run['source_path'])])


IMAGE_SUFFIXES = ('.png', '.jpg', '.jpeg')
MAX_DRAWING_BYTES = 6_000_000


def _task(context: ToolContext, source_path='', task=''):
    """What Studio's own agent is handed at the start of a run, for an outside agent (2026-12-10: an outside agent over MCP had the same tools
    and skills but was told of neither, and worked cold): the brief, the skill that fits the task with its worked example, the way to build,
    the part spec if there is one, and the project's drawing as a picture."""
    from mtstudio.harness import brief as briefs, design_agent, part_spec
    if not source_path and context.state.get('draft') is None:
        raise ToolError('Name the model (source_path), or open it with draft_open first.', hint='A new design: make its file first with file_new (kind, name, project, and new_project=true '
                        'for a project of its own), then call studio_task again. A model there is: studio_projects lists them.')
    path, draft = _target(context, source_path)
    project = outside_agent.project_of(path)
    if not project:
        raise ToolError(f'{path} is not in a User Library project, so it has no brief.', hint='Open a model under User Library/<Project>/.')
    root = Path(context.root)
    brief = briefs.for_agent(briefs.read(root, project)['brief'])   # an answer key stays hidden
    title = str(brief.get('title') or '')
    wanted = str(task or '').strip() or title
    folder = briefs.project_folder(root, project)
    drawings = sorted(item.name for item in folder.iterdir() if item.is_file() and item.suffix.lower() in IMAGE_SUFFIXES) if folder.is_dir() else []
    from mtstudio.harness.draft import Draft
    model = draft if draft is not None else Draft(root, path)
    modules = [row['name'] for row in getattr(model, 'modules', [])]
    from mtstudio.harness import file_kind
    kind = file_kind.kind_of(model)
    empty = len(modules) <= 1    # only the origin: a part from nothing, built as the create runs build it
    skill_text, led = design_agent.skills_for_task(root, project, ' '.join(part for part in (wanted, title) if part), create=empty, draft=model)
    route = (design_agent.CREATE_SYSTEM + (design_agent.CREATE_SKILL_RULE if led else '')) if empty else design_agent.SYSTEM
    if drawings:
        context.state['drawing_task'] = True    # the hand-in then asks where the sizes came from (reference_tools.source_guards)
        route += design_agent.SOURCES_RULE + ('\n\nThe drawing is the source of every size: read each one from it (an undimensioned size from what the views show, such as '
                  'two edges that are tangent), never from the volume. The brief\'s volume only checks the finished part.' + design_agent.VALIDATE_RULE)
    stored = part_spec.read(root, project)
    spec = part_spec.as_text(stored, (stored.get('check') or {}).get('geometry')) if stored else ''
    requirements = [{key: row.get(key) for key in ('id', 'title', 'priority', 'status', 'quantity', 'check')} for row in brief.get('requirements', [])]
    data = {'project': project, 'source_path': path, 'task': wanted, 'empty_part': empty, 'modules': modules[:60], 'requirements': requirements,
            'drawings': drawings, 'part_spec': spec, 'how_to_build': route, 'skills': skill_text.strip(), 'skill_led': led,
            **({'file_kind': kind, 'skills_for_kind': file_kind.skills_of(root, project, kind)} if kind else {}),
            'next': ('draft_open this model first, then ' if draft is None else '') + 'follow how_to_build and the skill; check with draft_verify'
                    + (', draft_validate' if drawings else '') + ' and studio_screenshot; hand in with studio_submit.'}
    picture = folder / drawings[0] if drawings else None
    if picture is not None and picture.stat().st_size <= MAX_DRAWING_BYTES:
        data['image'] = {'mime': 'image/jpeg' if picture.suffix.lower() in ('.jpg', '.jpeg') else 'image/png', 'base64': base64.b64encode(picture.read_bytes()).decode('ascii')}
        data['image_is'] = drawings[0]
    return result(data, [source('model', path)])


def _continue(context: ToolContext, id=''):
    """Go on with work that was never handed in: the agent's app closed, the session ran out or the Studio restarted (unfinished.py)."""
    from mtstudio.harness import file_tools, unfinished
    rows = unfinished.waiting(context)
    shown = [{'id': row['id'], 'project': row['project'], 'by': row['client'], 'minutes_ago': round((time.time() - (row['at'] or 0)) / 60), 'files_made': row['files'], 'drafts': row['drafts'][:12]} for row in rows[:10]]
    if not str(id or '').strip():
        return result({'unfinished': shown, 'next': 'studio_continue(id="...") opens one as it was left. Take up only what the person asked you to go on with.' if shown else 'Nothing was left unfinished.'}, [source('unfinished', str(len(shown)))])
    mine = [draft.source_path for draft in file_tools.drafts(context).values() if draft.script]
    if mine:
        raise ToolError(f'You have changes of your own open in {", ".join(mine[:3])}.', hint='Hand them in with studio_submit, or close them with file_close, then go on with the earlier work.')
    try:
        told = unfinished.take_up(context, str(id).strip())
    except ValueError as error:
        raise ToolError(str(error), hint='studio_continue() lists what there is.') from error
    draft, part = context.state.get('draft'), product_part(context)
    if draft is None:
        return result({**told, 'next': 'Its files are back. Open one with draft_open.'}, [source('unfinished', str(id))])
    return result({**told, 'current': draft.source_path, 'steps': len(draft.script), **({'open_part': part} if part else {}),
                   'open_files': [{'source_path': path, 'steps': len(row.script)} for path, row in sorted(file_tools.drafts(context).items())],
                   'next': f'product_state() shows the plan; {part} is still open.' if part else 'draft_state shows the model as it was left; product_state the plan, when it has one. Go on from there.'}, [source('model', draft.source_path)])


def product_part(context: ToolContext) -> str:
    from mtstudio.harness import product_tools
    return product_tools.open_part(context)


def _feature_record(context: ToolContext, id):
    from mtstudio.studio import feature_registry
    row = feature_registry.get(id)
    if row is None:
        near = feature_registry.search(id, limit=5)
        raise ToolError(f'There is no feature record {id!r}.', hint='Find one with app_feature; nearest: ' + ', '.join(item['id'] for item in near) + '.' if near else 'Find one with app_feature.')
    return result({**row, 'where': feature_registry.where(row)}, [source('feature', row['id'], row.get('name', ''))])


def register_all() -> None:
    register(Tool('studio.projects', 'List projects and models', 'The User Library projects an agent may open here, with their .mt models (paths relative to the library); main is the project\'s main model, the one the Library shows first. Start here to find the model to work on.',
                  (Param('project', 'string', 'Only this project (optional)', False),), _projects, returns='{projects: [{project, main, models}], pinned}', example='studio_projects(project="Watch")'))
    register(Tool('studio.read_mt', 'Read a model\'s MT', 'The MT source of a model: of the open draft (as changed so far) when no path is given or the path is the draft\'s, else of the file on disk.',
                  (Param('source_path', 'string', 'The model, relative to the library (optional when a draft is open)', False),), _read_mt, returns='{source_path, from, mt, cut}',
                  example='studio_read_mt(source_path="User Library/Table/TableAssembly.mt")'))
    register(Tool('studio.measure', 'Measure a model', 'Measure a saved model (or the open draft) with one evaluator: mass, interference, wall thickness, stability ... '
                  'with units and status. Changes nothing; works at the read level, where no draft can be opened. eval_list names the evaluators.',
                  (Param('evaluator', 'string', 'The evaluator id, such as geometry.mass'), Param('source_path', 'string', 'The model, relative to the library (optional when a draft is open)', False),
                   Param('args', 'object', 'Its arguments (optional)', False, default={})),
                  _studio_measure, returns='{evaluator, revision, results: [{quantity, value, unit, low, high, status}]}', example='studio_measure(evaluator="geometry.mass", source_path="User Library/Demo/Plate.mt")'))
    register(Tool('studio.build', 'Build a model', 'Build a model (the open draft, or a file) with the kernel and report what it made: the bodies with material, volume and bounds in metres, warnings, and the outputs the model publishes. Changes nothing.',
                  (Param('source_path', 'string', 'The model, relative to the library (optional when a draft is open)', False),), _build, returns='{builds, solids, bodies, warnings, outputs}', example='studio_build(source_path="User Library/Project/Model.mt")'))
    register(Tool('studio.screenshot', 'Picture of a model', 'A shaded picture (PNG) of a model, the open draft or a file, from one side: iso, front, back, left, right, top or bottom. Use it to check that a change looks right.',
                  (Param('source_path', 'string', 'The model, relative to the library (optional when a draft is open)', False),
                   Param('view', 'string', 'Where to look from', False, enum=('iso', 'front', 'back', 'left', 'right', 'top', 'bottom'), default='iso'),
                   Param('width', 'integer', 'Picture width in pixels (64 to 1600)', False, default=800), Param('height', 'integer', 'Picture height in pixels (64 to 1600)', False, default=600),
                   Param('side', 'string', 'The same as view, in view_look\'s word', False, enum=('', 'iso', 'front', 'back', 'left', 'right', 'top', 'bottom'), default='')),
                  _screenshot, returns='{image, view, size_m, bodies}', example='studio_screenshot(view="iso")'))
    register(Tool('studio.submit', 'Hand the draft in', 'Hand the changed draft in for a person to review: it is measured against the project brief and checked by the same guards as Studio\'s own agents, then shows in Studio under Agents > Proposals, where only a person can Apply or Reject it. Nothing is saved before that.',
                  (Param('task', 'string', 'What the change is for, in a sentence (the person reads this first)'), Param('summary', 'string', 'What you changed and why, briefly. Numbers you quote must be ones the tools showed you.'),
                   Param('model', 'string', 'The name of your model, such as "muse-ember-1.1": a person comparing proposals from several agents on one model tells them apart by it', False, default='')),
                  _submit, access='propose', returns='{run, status, guards, next}', example='studio_submit(task="Make the table 900 mm wide", summary="Set width to 900 mm; it builds and the legs still meet the top.")'))
    register(Tool('studio.continue', 'Go on with unfinished work', 'Work an agent made here and never handed in (its app closed, or the Studio restarted). Without id: what there is. '
                  'With id: its files and drafts are open again as they were left, in this session.', (Param('id', 'string', 'The id from the list', False, default=''),),
                  _continue, access='propose', returns='{unfinished: [{id, project, by, minutes_ago, files_made, drafts}]}, or {current, steps, open_part, open_files, next}', example='studio_continue()'))
    register(Tool('studio.task', 'Start here: the task, its skill and its drawing', 'What Studio\'s own agents are handed before they start, for the model you will change: '
                  'the project brief (the requirements the hand-in is measured against), the skill that fits your task with a worked example that builds, '
                  'how to build (the tools in order), the part spec if there is one, and the project\'s drawing as a picture. Call it first, with your task in a sentence.',
                  (Param('source_path', 'string', 'The model, relative to the library (optional when a draft is open)', False),
                   Param('task', 'string', 'Your task in a sentence, such as "build the gear rack in the drawing" (picks the skill; default: the brief\'s title)', False)),
                  _task, returns='{requirements, how_to_build, skills, drawings, part_spec, image, next}',
                  example='studio_task(source_path="User Library/CloudTest/Part.mt", task="build the part in the drawing")'))
    register(Tool('app.feature_record', 'Read a feature record', 'The whole record of one feature from the feature registry (by the id app_feature returned): what it does, its inputs, where it is in the ribbon, examples.',
                  (Param('id', 'string', 'The record id, from app_feature'),), _feature_record, returns='{id, kind, name, where, ...}', example='app_feature_record(id="<id from app_feature>")'))


register_all()
from mtstudio.harness import calc_tools, reference_tools  # noqa: E402,F401  (calc_evaluate, calc_solve, mt_reference, part_sources: offered over MCP with these)
from mtstudio.harness import variant_tools  # noqa: E402,F401  (studio_variants: the what-if sweep and compare, Review > What if for agents)
from mtstudio.harness import simulation_tools  # noqa: E402,F401  (loads_*, structure_ready, structure_check: the frame check for agents, SIM-033)
from mtstudio.harness import optimise_tools  # noqa: E402,F401  (optimise_*: set up, check, run, follow and read studies, OPT-027)
from mtstudio.harness import robotics_tools  # noqa: E402,F401  (robot_*: the Robotics workspace for agents: describe, solve, plan, program, export)
from mtstudio.harness import import_tools  # noqa: E402,F401  (file_import_step, file_import_status: a STEP file on this computer into the library)
