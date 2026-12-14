"""Tools that let an agent see a model as the Studio does: which projects and models there are, a model's MT, what it builds, a picture of it,
and (propose) handing a changed draft in for a person to review.

They are offered to outside agents over MCP (mcp_server.StudioServer) and are ordinary harness tools, so Studio's own agents may use them too.
Reading and building never change a file. "The draft" is the one this connection opened with draft_open; without a path, a tool works on it
when one is open, else it needs `source_path`.
"""
from __future__ import annotations

import base64
from pathlib import Path

from mtstudio.harness import outside_agent
from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, model_path, register, result, source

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
    root = Path(context.root)
    pinned = context.state.get('pinned_project') or ''
    folder = root / 'User Library'
    names = [pinned] if pinned else sorted(item.name for item in folder.iterdir() if item.is_dir() and not item.name.startswith('.')) if folder.is_dir() else []
    if project:
        if project not in names:
            raise ToolError(f'There is no project {project!r} an outside agent can open here.', hint='Projects: ' + ', '.join(names[:40]) + '.')
        names = [project]
    rows = []
    for name in names:
        models = sorted(path.relative_to(root).as_posix() for path in (folder / name).rglob('*.mt')
                        if not any(part.startswith('.') or part in {'harness', 'output'} for part in path.relative_to(folder / name).parts[:-1]))
        rows.append({'project': name, 'models': models[:80], 'more': max(0, len(models) - 80)})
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


def _screenshot(context: ToolContext, source_path='', view='iso', width=800, height=600):
    from mtstudio.harness import snapshot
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


def _submit(context: ToolContext, task, summary):
    run = outside_agent.submit(context, task, summary, context.state.get('client_name', ''))
    failed = [row for row in run.get('guards', []) if row['level'] == 'fail']
    return result({'run': run['id'], 'project': run['project'], 'status': run['status'], 'message': run.get('message', ''),
                   'guards': [{key: row[key] for key in ('level', 'code', 'message')} for row in run.get('guards', [])],
                   'next': 'A person reviews it in Studio: Agents > Proposals, then Apply or Reject.' if not failed else 'Not proposed. Fix what the failing guard says and hand in again (the draft is still open).'},
                  [source('model', run['source_path'])])


def _feature_record(context: ToolContext, id):
    from mtstudio.studio import feature_registry
    row = feature_registry.get(id)
    if row is None:
        near = feature_registry.search(id, limit=5)
        raise ToolError(f'There is no feature record {id!r}.', hint='Find one with app_feature; nearest: ' + ', '.join(item['id'] for item in near) + '.' if near else 'Find one with app_feature.')
    return result({**row, 'where': feature_registry.where(row)}, [source('feature', row['id'], row.get('name', ''))])


def register_all() -> None:
    register(Tool('studio.projects', 'List projects and models', 'The User Library projects an agent may open here, with their .mt models (paths relative to the library). Start here to find the model to work on.',
                  (Param('project', 'string', 'Only this project (optional)', False),), _projects, returns='{projects: [{project, models}], pinned}'))
    register(Tool('studio.read_mt', 'Read a model\'s MT', 'The MT source of a model: of the open draft (as changed so far) when no path is given or the path is the draft\'s, else of the file on disk.',
                  (Param('source_path', 'string', 'The model, relative to the library (optional when a draft is open)', False),), _read_mt, returns='{source_path, from, mt, cut}',
                  example='studio_read_mt(source_path="User Library/Table/SimpleTable.mt")'))
    register(Tool('studio.build', 'Build a model', 'Build a model (the open draft, or a file) with the kernel and report what it made: the bodies with material, volume and bounds in metres, warnings, and the outputs the model publishes. Changes nothing.',
                  (Param('source_path', 'string', 'The model, relative to the library (optional when a draft is open)', False),), _build, returns='{builds, solids, bodies, warnings, outputs}'))
    register(Tool('studio.screenshot', 'Picture of a model', 'A shaded picture (PNG) of a model, the open draft or a file, from one side: iso, front, back, left, right, top or bottom. Use it to check that a change looks right.',
                  (Param('source_path', 'string', 'The model, relative to the library (optional when a draft is open)', False),
                   Param('view', 'string', 'Where to look from', False, enum=('iso', 'front', 'back', 'left', 'right', 'top', 'bottom'), default='iso'),
                   Param('width', 'integer', 'Picture width in pixels (64 to 1600)', False, default=800), Param('height', 'integer', 'Picture height in pixels (64 to 1600)', False, default=600)),
                  _screenshot, returns='{image, view, size_m, bodies}'))
    register(Tool('studio.submit', 'Hand the draft in', 'Hand the changed draft in for a person to review: it is measured against the project brief and checked by the same guards as Studio\'s own agents, then shows in Studio under Agents > Proposals, where only a person can Apply or Reject it. Nothing is saved before that.',
                  (Param('task', 'string', 'What the change is for, in a sentence (the person reads this first)'), Param('summary', 'string', 'What you changed and why, briefly. Numbers you quote must be ones the tools showed you.')),
                  _submit, access='propose', returns='{run, status, guards, next}', example='studio_submit(task="Make the table 900 mm wide", summary="Set width to 900 mm; it builds and the legs still meet the top.")'))
    register(Tool('app.feature_record', 'Read a feature record', 'The whole record of one feature from the feature registry (by the id app_feature returned): what it does, its inputs, where it is in the ribbon, examples.',
                  (Param('id', 'string', 'The record id, from app_feature'),), _feature_record, returns='{id, kind, name, where, ...}'))


register_all()
