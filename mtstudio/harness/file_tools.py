"""File tools for agents: make a new part, assembly, document or drawing, save a draft as a new file, keep several files open and move
between them, and pull modules out into a part of their own (user, 2026-12-10: "an agent in a part that needs an assembly should open a
new assembly, not write the assembly inside the part").

How they keep a person in charge, as the draft tools do:
  - a new file is written as the untouched starter the File > New dialog writes (ui/starters), through the same checks (create_file);
    everything the agent puts in it is a draft step, proposed and reviewed like any other change;
  - save as copies the file as it is on disk under a new name; the draft's changes follow as draft steps, still unreviewed;
  - extracting modules writes a class made only of what was there, and refuses if the geometry would change (studio_extraction);
  - studio_submit hands in every file with changes, one proposal each; a proposal that is rejected removes a file the agent made, if it is
    still exactly as it was made and nothing else uses it (runs.drop_created).
The open drafts live in context.state['drafts'] (path -> Draft); context.state['draft'] is the one the draft tools act on."""
from __future__ import annotations

import re
from difflib import get_close_matches
from pathlib import Path

from mtstudio.harness import draft_tools  # noqa: F401  (the file tools work on the draft tools' drafts)
from mtstudio.harness.draft import FILE_STEPS
from mtstudio.harness.drawing_draft import open_draft
from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source

KINDS = ('part', 'assembly', 'document', 'drawing')
NAME = re.compile(r'^[A-Z][A-Za-z0-9_]*$')


def drafts(context: ToolContext) -> dict:
    """The open drafts by path; the current one is always among them."""
    held = context.state.setdefault('drafts', {})
    current = context.state.get('draft')
    if current is not None and current.source_path not in held:
        held[current.source_path] = current
    return held


def created(context: ToolContext) -> dict:
    """The files this agent made: path -> the text it made them with (a proposal carries its own, so a rejection can take it back)."""
    return context.state.setdefault('created', {})


def _project(context: ToolContext, project: str, new: bool = False, pinned: bool = True) -> str:
    """The project a file goes in. One that does not exist is refused with the names close to it, so a mistyped name never makes a stray
    project; with `new` it is let through, and _new makes it. `pinned` false: a run in the person's own window may name another project (file_kind.py)."""
    from mtstudio.harness.outside_agent import project_of
    name = str(project or '').strip()
    if not name:
        current = context.state.get('draft')
        name = project_of(current.source_path) if current is not None else ''
    if not name:
        raise ToolError('Say which project the file goes in.', hint='project: a folder under User Library (studio_projects lists them), or a new name with new_project=true in file_new, or open a model of it first.')
    if not re.fullmatch(r'[^\\/:*?"<>|]+', name) or name in ('.', '..'):   # a plain folder name: no '..' or path into another project (TL-002)
        raise ToolError(f'{name!r} is not a project name.', hint='The name of a folder under User Library (studio_projects lists them).')
    pinned = pinned and context.state.get('pinned_project') or ''
    if pinned and name != pinned:
        raise ToolError(f'This agent works in {pinned} only, so no file is made in {name}.', hint=f'Make it in {pinned}.')
    library = Path(context.root) / 'User Library'
    if not new and not (library / name).is_dir():
        have = {item.name.lower(): item.name for item in library.iterdir() if item.is_dir() and not item.name.startswith('.')} if library.is_dir() else {}
        close = [have[key] for key in get_close_matches(name.lower(), have, n=3, cutoff=0.7)]
        raise ToolError(f'There is no project {name!r}.', hint=(f'Did you mean {" or ".join(close)}? ' if close else '')
                        + f'For a new design, file_new with project="{name}" and new_project=true makes the project with the file. studio_projects lists the projects there are.',
                        corrected=None if close or not re.fullmatch(r'[A-Za-z_]\w*', name) else {'new_project': True})
    return name


def _make_project(context: ToolContext, name: str) -> bool:
    """Make the project unless it is there already: True when this call made it."""
    from mtstudio.studio.studio_server import create_project
    if (Path(context.root) / 'User Library' / name).is_dir():
        return False
    try:
        create_project(Path(context.root), name)
    except (ValueError, OSError) as error:
        raise ToolError(str(error), hint='Choose another project name: nothing was written.') from error
    return True


def _name(name: str) -> str:
    text = str(name or '').strip()
    if not NAME.match(text):
        words = [word for word in re.split(r'[^A-Za-z0-9_]+', text) if word]
        better = ''.join(word[0].upper() + word[1:] for word in words).lstrip('_0123456789')
        better = better[:1].upper() + better[1:]
        raise ToolError(f'{text!r} is not a file name MT can use.', hint='A class name: a capital letter first, then letters, digits or _ (RackAssembly, Bracket_2).',
                        corrected={'name': better} if NAME.match(better) else None)
    return text


def _place(context: ToolContext, project: str, kind: str, name: str) -> str:
    """Where File > New puts it: a part in the project's folder for parts, the first assembly at the top, later ones in Assemblies. A name the project has
    already is refused, wherever that file is."""
    from mtstudio.studio import project_places
    top = f'User Library/{project}/{name}.mt'
    there = [path for path in (top, project_places.part_file(context.root, project, name)) if (Path(context.root) / path).is_file()]
    if there:
        raise ToolError(f'{there[0]} already exists.', hint='Choose another name, or open it with file_switch.')
    folder = project_places.new_file_places(context.root, project)['assembly' if kind == 'assembly' else 'made']
    return f'User Library/{project}/{folder}/{name}.mt' if folder else top


def _starter(kind: str, name: str) -> str:
    from mtstudio.studio.studio_new_model import STARTERS_FOLDER
    path = STARTERS_FOLDER / f'{kind}.mt'
    if not path.is_file():
        raise ToolError(f'The {kind} starter is missing ({path.name}).')
    return re.sub(r'^MT\s+[A-Za-z_]\w*', f'MT {name}', path.read_text(encoding='utf-8').replace('\r\n', '\n'), count=1)


def _open_as_current(context: ToolContext, path: str):
    from mtstudio.harness.outside_agent import in_scope
    in_scope(context, path)   # the pinned project and no '..' (TL-002)
    held = drafts(context)
    if path not in held:
        held[path] = open_draft(context.root, path)
    context.state['draft'] = held[path]
    if context.state.get('outside_rules'):   # an outside agent: the opened file's project rules, however it was opened (TL-001)
        from mtstudio.harness.outside_agent import rules
        rules(context, held[path])
    return held[path]


def _state(draft) -> dict:
    from mtstudio.harness.draft_tools import _state as draft_state
    return draft_state(draft)


def _pointer(context: ToolContext, kind: str) -> dict:
    from mtstudio.harness.file_kind import pointer      # the kind of the file and its skills, said when an agent starts on it
    return pointer(context, kind)


def _write(context: ToolContext, relative: str, text: str) -> None:
    from mtstudio.studio.studio_server import create_file
    try:
        create_file(Path(context.root), relative, text)
    except (ValueError, OSError) as error:
        raise ToolError(str(error), hint='Choose another name: nothing was written.') from error
    created(context)[relative] = text
    context.forget('library')      # the new class is found from now on


def made_by(context: ToolContext, draft) -> dict:
    """The files a draft's proposal made: the draft's own file if the agent made it, and the classes its extraction steps wrote."""
    from mtstudio.harness.outside_agent import project_of
    from mtstudio.studio.project_places import part_file
    made = created(context)
    paths = {draft.source_path} | {part_file(context.root, project_of(draft.source_path), step['params'].get('class_name'))
                                   for step in draft.script if step['command'] in FILE_STEPS}
    from mtstudio.harness import product_tools
    plan = product_tools.load(context.root, draft.source_path)      # the assembly of a planned product: the parts built for it are its files too
    paths |= {product_tools._path(context.root, project_of(draft.source_path), name) for name in (plan or {}).get('built') or {}}
    return {path: text for path, text in sorted(made.items(), key=lambda item: item[0] == draft.source_path) if path in paths}      # its own file last: a part that names its assembly is taken back before it (runs.drop_created)


def others(context: ToolContext, main) -> list:
    """The open drafts with changes besides `main`, files the agent made first (an assembly's new parts before the assembly)."""
    rows = [draft for draft in drafts(context).values() if draft is not main and draft.script]
    return sorted(rows, key=lambda draft: (draft.source_path not in created(context), draft.source_path))


# ---- the tools ---------------------------------------------------------------------------------------------------------------------
def _new(context: ToolContext, kind, name, project='', subject='', new_project=False):
    kind = str(kind or '').strip().lower()
    if kind not in KINDS:
        raise ToolError(f'kind is one of {", ".join(KINDS)}.')
    if kind == 'drawing':
        return _new_drawing(context, subject or (context.state['draft'].source_path if context.state.get('draft') is not None else ''), name)
    name, project = _name(name), _project(context, project, bool(new_project))
    if new_project and _make_project(context, project):
        try:
            return _new_in(context, kind, name, project)
        except Exception:      # a refused file leaves no empty project behind
            from mtstudio.studio.studio_drafts import _remove_empty
            _remove_empty(Path(context.root) / 'User Library' / project)
            raise
    return _new_in(context, kind, name, project)


def _new_in(context: ToolContext, kind: str, name: str, project: str):
    from mtstudio.studio.blank_files import home
    try:
        project = home(context.root, project, name)      # a named file is a real one: never inside the blank draft that is open
    except (ValueError, OSError) as error:
        raise ToolError(str(error), hint='Choose another name: nothing was written.') from error
    if kind == 'document':
        from mtstudio.documents import library as documents
        try:
            made = documents.new_document_from_source(Path(context.root), project, name, _starter('document', name))
        except (ValueError, OSError) as error:
            raise ToolError(str(error), hint='Choose another name: nothing was written.') from error
        relative = str(made.get('source_path') or made.get('path') or f'User Library/{project}/Documents/{name}.mt')
        created(context)[relative] = _starter('document', name)
        return result({'source_path': relative, 'kind': 'document', **_pointer(context, 'document'), 'next': 'A document is not a draft, and writing into one is a person\'s step (doc_add and doc_edit are not offered to agents): '
                       'read and cite with doc_read and doc_cite, and tell the person what to add (TL-019).'}, [source('model', relative)])
    relative = _place(context, project, kind, name)
    _write(context, relative, _starter(kind, name))
    draft = _open_as_current(context, relative)
    return result({**_state(draft), 'kind': kind, **_pointer(context, kind), 'created': relative, 'open_files': sorted(drafts(context)),
                   'next': 'It is now the open draft: build it with the draft and part tools. ' + (
                       'An assembly holds parts as components (mt_reference topic assembly component).' if kind == 'assembly' else '')},
                  [source('model', relative)])


def _new_drawing(context: ToolContext, subject: str, name=''):
    from mtstudio.studio.studio_drawings import new_drawing
    if not subject:
        raise ToolError('Say which part or assembly the drawing shows (subject).', hint='subject: its path, such as User Library/Project/Part.mt, or open it first.')
    try:
        made = new_drawing(Path(context.root), subject, _name(name) if name else None)
    except (ValueError, OSError) as error:
        raise ToolError(str(error), hint='Nothing was written.') from error
    created(context)[made['source_path']] = made['source']
    draft = _open_as_current(context, made['source_path'])
    return result({**_state(draft), 'kind': 'drawing', **_pointer(context, 'drawing'), 'created': made['source_path'], 'open_files': sorted(drafts(context))}, [source('model', made['source_path'])])


def _save_as(context: ToolContext, name, keep_changes=True):
    current = context.state.get('draft')
    if current is None:
        raise ToolError('No draft is open.', hint='Open the model with draft_open, or make one with file_new.')
    if getattr(current, 'kind', 'model') != 'model':
        raise ToolError('Save as is for parts and assemblies.', hint='For a drawing, make a new one with file_new kind=drawing.')
    name = _name(name)
    from mtstudio.harness.outside_agent import project_of
    project = project_of(current.source_path)
    if not project:
        raise ToolError('Save as works in a User Library project.', hint='Open a model under User Library/<Project>/.')
    folder = str(Path(current.source_path).parent.as_posix())
    relative = f'{folder}/{name}.mt'
    old = Path(current.source_path).stem
    text = re.sub(r'^MT\s+' + re.escape(old) + r'\b', f'MT {name}', current.base.replace('\r\n', '\n'), count=1)   # the file as it is on disk
    _write(context, relative, text)
    held = drafts(context)
    copy = _open_as_current(context, relative)
    moved, failed = 0, []
    if keep_changes:
        for step in current.script:
            try:
                copy.apply(step['command'], step['params'])
                moved += 1
            except ValueError as error:
                failed.append(f"{step['command']}: {str(error)[:160]}")
        if not failed:      # the changes now belong to the new file: the original goes back to how it is on disk
            held.pop(current.source_path, None)
            current.source, current.script = current.base, []
            current.refresh()
    return result({**_state(copy), 'created': relative, 'from': current.source_path, 'steps_moved': moved, 'steps_failed': failed,
                   'open_files': sorted(held),
                   'next': 'The new file is the open draft; the original is unchanged.' if not failed else
                           'Some steps did not carry over (listed); the original draft keeps all of them.'}, [source('model', relative)])


def _switch(context: ToolContext, source_path):
    path = str(source_path or '').strip()
    if not path:
        raise ToolError('Name the file to switch to.', hint='file_list shows the open files.')
    try:
        draft = _open_as_current(context, path)
    except ValueError as error:
        raise ToolError(str(error), hint='Use the path of a .mt file relative to the library, such as User Library/Project/Model.mt.') from error
    from mtstudio.harness.file_kind import kind_of
    return result({**_state(draft), **_pointer(context, kind_of(draft)), 'open_files': sorted(drafts(context))}, [source('model', path)])


def _close(context: ToolContext, source_path='', discard=False):
    """Close an open file (TL-012). One with changes is closed only with discard: its changes are thrown away and studio_submit no longer
    hands it in. The current file passes to another open one, or none."""
    held = drafts(context)
    current = context.state.get('draft')
    path = str(source_path or '').strip() or (current.source_path if current is not None else '')
    if path not in held:
        raise ToolError(f'{path or "No file"} is not open.', hint='file_list shows the open files.')
    steps = len(held[path].script)
    if steps and not discard:
        raise ToolError(f'{path} has {steps} change(s): closing it throws them away.', hint='Hand it in with studio_submit, or call file_close again with discard=true.')
    held.pop(path)
    if current is not None and current.source_path == path:
        others = sorted(held)
        if others:
            context.state['draft'] = held[others[0]]
        else:
            context.state.pop('draft', None)
    now = context.state.get('draft')
    return result({'closed': path, 'changes_dropped': steps, 'current': now.source_path if now is not None else '', 'open_files': sorted(held)}, [source('model', path)])


def _revert(context: ToolContext):
    """The open draft back to its file as it is on disk: every change of this draft is thrown away (TL-012)."""
    current = context.state.get('draft')
    if current is None:
        raise ToolError('No draft is open.', hint='Open one with draft_open or file_switch.')
    steps = len(current.script)
    drafts(context).pop(current.source_path, None)
    context.state.pop('draft', None)   # else drafts() puts the changed draft back before it is opened again
    try:
        draft = _open_as_current(context, current.source_path)
    except ValueError as error:
        context.state['draft'] = drafts(context)[current.source_path] = current   # it could not be read again: keep the draft as it was
        raise ToolError(f'The file could not be read again, so the draft is as it was: {error}') from error
    return result({**_state(draft), 'changes_dropped': steps, 'open_files': sorted(drafts(context))}, [source('model', draft.source_path)])


def _list(context: ToolContext):
    current = context.state.get('draft')
    rows = [{'source_path': path, 'current': current is not None and path == current.source_path, 'steps': len(draft.script),
             'made_by_you': path in created(context), 'kind': getattr(draft, 'kind', 'model')} for path, draft in sorted(drafts(context).items())]
    return result({'open_files': rows, 'made_files': sorted(created(context)),
                   'handing_in': 'studio_submit proposes every open file with steps, one proposal each.'})


def _extract(context: ToolContext, modules, name):
    current = context.state.get('draft')
    if current is None or getattr(current, 'kind', 'model') != 'model':
        raise ToolError('Open the part or assembly the modules are in first.', hint='draft_open, or file_switch to it.')
    names = modules if isinstance(modules, list) else [item.strip() for item in str(modules or '').split(',') if item.strip()]
    if not names:
        raise ToolError('Name the modules to move into the new part.', hint='draft_state lists the modules.')
    name = _name(name)
    try:
        step = current.apply('module.extract', {'class_name': name, 'names': names})
    except ValueError as error:
        raise ToolError(str(error), hint='Nothing was changed. Choose the modules that make one part together (with what they read), and a new name.') from error
    context.forget('library')
    from mtstudio.harness.outside_agent import project_of
    from mtstudio.studio.project_places import part_file
    relative = part_file(context.root, project_of(current.source_path), name)
    if (Path(context.root) / relative).is_file():
        created(context)[relative] = (Path(context.root) / relative).read_text(encoding='utf-8').replace('\r\n', '\n')
    return result({**_state(current), 'applied': step['summary'], 'created': relative,
                   'next': f'{relative} holds the modules; the model now uses one instance of it. The geometry is the same (checked).'},
                  [source('model', relative)])


def _path(context: ToolContext, source_path) -> str:
    current = context.state.get('draft')
    path = str(source_path or '').strip() or (current.source_path if current is not None else '')
    if not path:
        raise ToolError('Name the file, or open it as the draft.', hint='source_path: such as User Library/Project/Part.mt.')
    return path


def _reads(context: ToolContext, source_path='', drawings=False):
    from mtstudio.studio.model_files import files_of
    path = _path(context, source_path)
    try:
        return result({**files_of(context.root, path, drawings=bool(drawings)), 'zip': 'Pack and go (Manage > Output) makes one zip of these files'}, [source('model', path)])
    except (ValueError, OSError) as error:
        raise ToolError(str(error)) from error


def _used_in(context: ToolContext, source_path=''):
    from mtstudio.studio.model_files import used_in
    path = _path(context, source_path)
    try:
        return result(used_in(context.root, path), [source('model', path)])
    except (ValueError, OSError) as error:
        raise ToolError(str(error)) from error


def _copy_design(context: ToolContext, name, parts='', source_path='', project=''):
    from mtstudio.studio.model_files import copy_design
    path = _path(context, source_path)
    rows = [item.strip() for item in parts.split(',') if item.strip()] if isinstance(parts, str) else parts
    try:
        made = copy_design(Path(context.root), path, _name(name), rows or [], str(project or '').strip() or None)
    except (ValueError, OSError) as error:
        raise ToolError(str(error), hint='Nothing was written. file_reads lists the parts the assembly uses.') from error
    context.forget('library')
    for row in made['created']:
        created(context)[row['path']] = (Path(context.root) / row['path']).read_text(encoding='utf-8').replace('\r\n', '\n')
    return result({**made, 'next': 'file_switch opens a copy as the draft.'}, [source('model', made['source_path'])])


def register_tools():
    where = Param('source_path', 'string', 'The file, such as User Library/Project/Assembly.mt; default: the open draft', False, default='')
    register(Tool('file.reads', 'Every file a model reads', 'The classes, STEP and picture files, rules and materials a model reads, followed through its '
                  'parts, with what is missing. Use it before a model is shared, or to see which parts an assembly is made of.',
                  (where, Param('drawings', 'boolean', 'Also the drawings and documents that show its parts', False, default=False)),
                  _reads, returns='{files: [{path, kind, bytes, read_by}], missing, standard}', example='file_reads(source_path="User Library/Project/Model.mt")'))
    register(Tool('file.used_in', 'Where a part is used', 'The assemblies, drawings and documents that use a file, and what uses those in turn. Use it before changing a shared part.',
                  (where,), _used_in, returns='{used_in: [{path, name, kind, project, times}], through}', example='file_used_in(source_path="User Library/Project/Part.mt")'))
    register(Tool('file.copy_design', 'Copy a design', 'Copy an assembly under a new name where the parts you list become new files and the others stay shared with '
                  'the original. A sub-assembly that holds a listed part is copied too. The geometry stays the same.',
                  (Param('name', 'string', 'The new assembly\'s name; the new parts are named after it', pattern=NAME.pattern), Param('parts', 'value', 'Paths of the parts that become new files (file_reads lists them); none: only the assembly', False, default=''),
                   where, Param('project', 'string', 'The project the copy goes in; default: the assembly\'s own', False, default='')),
                  _copy_design, access='propose', returns='{source_path, created, added, shared}', example='file_copy_design(name="RackLong", parts=["User Library/Project/Parts/Made/Shelf.mt"], source_path="User Library/Project/Rack.mt")'))
    register(Tool('file.new', 'Make a new file', 'Make a new part, assembly, document or drawing in a project, from the same starter as File > New, and '
                  'open it as the draft (other open files stay open: file_switch goes back). A part goes in the project\'s folder for parts, the first assembly at its top. Use it when the work needs another file: an assembly to '
                  'put parts together, a part of its own, a document. Nothing is overwritten; a proposal that is rejected takes an untouched new file back.',
                  (Param('kind', 'string', 'part, assembly, document or drawing', enum=KINDS),
                   Param('name', 'string', 'The file and class name, such as RackAssembly (a capital letter first)', pattern=NAME.pattern),
                   Param('project', 'string', 'The project folder under User Library; default: the open draft\'s project', False, default=''),
                   Param('new_project', 'boolean', 'Make the project too, when it does not exist yet: for a new design that gets a project of its own', False, default=False),
                   Param('subject', 'string', 'For a drawing: the part or assembly it shows; default: the open draft', False, default='')),
                  _new, access='propose', returns='{source_path, modules, parameters, created, open_files}', example='file_new(kind="assembly", name="WatchAssembly", project="Watch", new_project=true)'))
    register(Tool('file.save_as', 'Save as a new file', 'Copy the open draft\'s file under a new name in the same folder and open the copy as the draft, '
                  'with the draft\'s changes moved onto it (keep_changes). The original stays as it is on disk. Use it to start a variant or a second part '
                  'from one that exists.',
                  (Param('name', 'string', 'The new file and class name', pattern=NAME.pattern), Param('keep_changes', 'boolean', 'Move the draft\'s changes to the copy (default true)', False, default=True)),
                  _save_as, access='propose', returns='{source_path, created, from, steps_moved, steps_failed, open_files}', example='file_save_as(name="BracketWide")'))
    register(Tool('file.switch', 'Switch to another file', 'Make another file the draft the draft tools act on: one already open (its changes are kept) or '
                  'any model of the library, opened now.', (Param('source_path', 'string', 'The file, such as User Library/Project/Part.mt'),),
                  _switch, access='propose', returns='{source_path, modules, parameters, open_files}', example='file_switch(source_path="User Library/Project/Part.mt")'))
    register(Tool('file.close', 'Close a file', 'Close an open file so studio_submit no longer hands it in. A file with changes is closed only with '
                  'discard=true, which throws its changes away; the current file passes to another open one.',
                  (Param('source_path', 'string', 'The open file (default: the current one)', False), Param('discard', 'boolean', 'Throw its changes away', False, default=False)),
                  _close, access='propose', returns='{closed, changes_dropped, current, open_files}', example='file_close(source_path="User Library/P/Try.mt", discard=true)'))
    register(Tool('draft.revert', 'Throw away the draft\'s changes', 'Put the open draft back to its file as it is on disk: every change you made to it '
                  'is dropped (draft_undo takes back one step at a time). The file itself is never touched.', (),
                  _revert, access='propose', returns='{modules, parameters, changes_dropped, open_files}'))
    register(Tool('file.list', 'Open files', 'The files open as drafts, which one is current, how many changes each has, and the files you made.', (),
                  _list, access='propose', returns='{open_files: [{source_path, current, steps, made_by_you}], made_files}'))
    register(Tool('file.extract_part', 'Move modules into a part of their own', 'Move modules of the open draft into a new reusable part (in the '
                  'project\'s folder for parts) and put one instance of it where they were, so the part can be used again or placed in an assembly. '
                  'Refused if the geometry would change.',
                  (Param('modules', 'value', 'The modules to move, as a list or comma separated'), Param('name', 'string', 'The new part\'s class name', pattern=NAME.pattern)),
                  _extract, access='propose', returns='{created, applied, modules}', example='file_extract_part(modules=["boss", "boss_hole"], name="BossBlock")'))


register_tools()
