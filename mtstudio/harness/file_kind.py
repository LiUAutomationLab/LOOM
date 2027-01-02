"""Part, assembly or document: the agent of a live build decides what the person asked for (the user, 2026-12-12).

A live build works in the one file that is open, so before this an assembly could end in a file marked Part, a second thing could be
built over the first, and a document could not be made at all. Three tools, only in a live build (access `screen`, by `grant`):

    file.kind        say whether the open file is a part or an assembly (its descriptor's `role`): an edit of the draft like any other.
    file.start_new   what was asked for is a new part or assembly and the open file holds something else: the window opens a new file of
                     that kind and the build goes on there (ui/src/chat/liveHandoff.js). Nothing is made here.
    document.write   write a document of the project (User Library/<project>/Documents/<name>.mt). It never replaces a file, except the
                     one this same run wrote.

`settle` is the net under file.kind: a build that connected parts in a file marked Part is marked an assembly at the end.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source

IDS = ('file.kind', 'file.start_new', 'document.write')
ROLES = {'part': 'Part', 'assembly': 'Assembly'}
_ROLE = re.compile(r'\bdescriptor\s*\{[^}]*\brole\s+(\w+)\s*;')
# what connects parts, as ui/src/modelKind.js reads a file with no role
CONNECTS = re.compile(r'^Geometry\.(?:Joints\.(?!(?:ContactSet|JointOrigin|JointPosition|OriginPoint|OriginJoint|RotateJoint)$)\w+|Assembly\.(?:Component|ComponentsFromBodies|MateSolids?))$')

RULE = ('\n\nFirst decide what the person asks for: a part (one solid piece, however many features), an assembly (separate pieces that fit, '
        'fasten or move together) or a document (a specification, a report, instructions, a table of values). A part or an assembly: if '
        'the open file is the one to work in, call file_kind when its kind is not right yet; if it already holds another model, leave that '
        'alone and call file_start_new. A document: write it with document_write; the open model stays as it is. A change to the open model '
        'or a question needs none of these. An open file called Untitled is a blank draft in no project yet: say what it is with file_kind and '
        'give it a name; it is put in the project under that name when you are done. When the person wants it in another project, or in one of its own, give '
        'project to file_kind (a blank draft) or file_start_new, with new_project=true for one that is not there yet. When the words fit two kinds and it matters, ask with ask_person.')


def grant(context: ToolContext) -> tuple:
    context.granted |= set(IDS)
    return IDS


def role_of(text: str) -> str:
    found = _ROLE.search(text or '')
    return found.group(1) if found else ''


# The skills to read first for each kind of file, in this order; a project's own skill with that kind comes before them.
FIRST = {'part': ('part-modelling',), 'assembly': ('assembly-structure', 'assembly-mating'), 'document': ('write-from-the-product',), 'drawing': ('assembly-drawings',)}
MAX_FITS = 6
# an assembly's own one-step tools (harness/assembly_tools.py), told where the kind of the file is told
ASSEMBLY = ('Its one-step tools: part_component makes bodies a part, assembly_place(fixed=true) fixes the base, assembly_attach moves a part onto a face of another and holds it, '
            'assembly_repeat copies a part, assembly_fasten puts screws in holes, part_material gives a part its weight, assembly_group makes a sub-assembly, '
            'assembly_explode an exploded view, and assembly_state says how every part is held.')


def kind_of(draft) -> str:
    """part, assembly, document or drawing: what the file says it is, else what it holds; '' for an unmarked file with nothing that tells."""
    if getattr(draft, 'kind', 'model') == 'drawing':
        return 'drawing'
    said = role_of(draft.source).lower()
    if said in FIRST:
        return said
    return 'assembly' if any(CONNECTS.match(str(row.get('class') or '')) for row in draft.modules) else 'part' if draft.modules else ''


def skills_of(root, project, kind: str) -> dict:
    """{'read_first': [...], 'when_it_fits': [...]}: the skills whose `kinds` name this kind of file (skills/README.md), {} when there are none."""
    from mtstudio.harness import skills
    try:
        found, _ = skills.discover(root, project)
    except (OSError, ValueError):
        return {}
    mine = [skill for skill in found.values() if kind in skill.kinds]
    own = sorted(skill.name for skill in mine if skill.scope == 'project')
    lead = [name for name in FIRST.get(kind, ()) if any(skill.name == name for skill in mine) and name not in own]
    rest = sorted(skill.name for skill in mine if skill.name not in own and skill.name not in lead)
    return {key: names for key, names in (('read_first', own + lead), ('when_it_fits', rest[:MAX_FITS])) if names}


def pointer(context: ToolContext, kind: str) -> dict:
    """What a tool that opens, makes or switches to a file adds to its answer: the kind of the file and the skills for it."""
    if not kind:
        return {}
    names = skills_of(context.root, _project(context), kind)
    return {'file_kind': kind, **({'skills': {**names, 'read_with': 'skill_read'}} if names else {}), **({'tools': ASSEMBLY} if kind == 'assembly' else {})}


def opening_line(root, project, kind: str, tools: bool = False) -> str:
    """The same, as one line of a run's first message."""
    names = skills_of(root, project, kind) if kind else {}
    if not names:
        return ''
    first, fits = ', '.join(names.get('read_first', [])), ', '.join(names.get('when_it_fits', []))
    return (f'\n\nThis file is {"an" if kind[0] in "aeiou" else "a"} {kind}.' + (f' The skill{"s" if "," in first else ""} for that: {first} (skill_read).' if first else '')
            + (f' When it fits the task: {fits}.' if fits else '') + (f' {ASSEMBLY}' if tools and kind == 'assembly' else ''))


def _project(context: ToolContext) -> str:
    from mtstudio.harness.outside_agent import project_of
    draft = context.state.get('draft')
    return str(context.state.get('project') or getattr(context, 'project', '') or (project_of(draft.source_path) if draft is not None else '') or '')


def _open(context: ToolContext):
    draft = context.state.get('draft')
    if draft is None:
        raise ToolError('No file is open.')
    return draft


def _is_model(draft) -> bool:
    return getattr(draft, 'kind', 'model') == 'model' and role_of(draft.source) != 'Document'


def _into(context: ToolContext, project, new_project) -> dict:
    """The project the person wants the file in: one that is there, or a new one. {} when none was named. Nothing is made here."""
    from mtstudio.harness import file_tools
    from mtstudio.studio.blank_files import reserved
    from mtstudio.studio.studio_server import project_folder
    name = str(project or '').strip()
    if not name:
        if new_project:
            raise ToolError('Say what the new project is called.', hint='project="Watch", new_project=true.')
        return {}
    name = file_tools._project(context, name, bool(new_project), pinned=False)
    there = (Path(context.root) / 'User Library' / name).is_dir()
    if reserved(name):
        raise ToolError(f'{name} is what a blank draft is called, not a project.', hint='Give the project a name of its own.')
    if not there:
        try:
            project_folder(Path(context.root), name, existing=False)
        except ValueError as error:
            raise ToolError(str(error), hint='Choose another project name: nothing was written.') from error
    return {'project': name, **({} if there else {'new_project': True})}


def _filed(context: ToolContext, draft, kind: str, name, into: dict) -> dict:
    """A blank draft (blank_files.py) becomes a real file once its kind is said. Its window does that when the run ends: until then the run works on it."""
    from mtstudio.harness.file_tools import _name
    from mtstudio.studio.blank_files import draft_of, reserved
    blank = draft_of(context.root, draft.source_path)
    if not blank:
        if into and into['project'] != _project(context):
            raise ToolError(f'The open file is in the project {_project(context)} already, so it stays there.',
                            hint=f'file_start_new(kind="{kind}", name="...", project="{into["project"]}"{", new_project=true" if into.get("new_project") else ""}) goes on in a new file of that project.')
        return {}
    called = _name(name) if str(name or '').strip() else (context.state.get('filed') or {}).get('name') or ''
    if reserved(called):
        raise ToolError(f'{called} is what a blank file is called.', hint='Name it after what it is, such as WallHook.')
    if into:      # made now: the parts a product gets while it is built go there too (blank_files.home)
        from mtstudio.harness.file_tools import _make_project
        from mtstudio.studio.blank_files import _remember
        _make_project(context, into['project'])
        _remember(Path(context.root).resolve(), blank, into['project'])
    context.state['filed'] = {'kind': kind, 'name': called}
    return {'filed_as': called or 'a name from the request', **into}


def _kind(context: ToolContext, kind: str, name: str = '', project: str = '', new_project: bool = False) -> dict:
    draft = _open(context)
    if not _is_model(draft):
        raise ToolError('The open file is a document, and stays one.', hint=f'file_start_new(kind="{kind}", name="...") opens a new file for it.')
    filed = _filed(context, draft, kind, name, _into(context, project, new_project))
    was = role_of(draft.source)
    if was != ROLES[kind]:
        try:
            draft.apply('document.properties.set', {'values': {'role': ROLES[kind]}})
        except ValueError as error:
            raise ToolError(str(error)) from error
    note = ('Read its skills before you place the pieces: each piece is an output of its own, '
            'one is grounded and the others are joined or mated to it.' if kind == 'assembly' else 'Join the features into one body.')
    return result({'kind': kind, 'was': was or 'not said', 'changed': was != ROLES[kind], **filed, **pointer(context, kind), 'next': note}, [source('model', draft.source_path)])


def _start_new(context: ToolContext, kind: str, name: str, project: str = '', new_project: bool = False) -> dict:
    from mtstudio.harness import design_agent
    from mtstudio.harness.file_tools import _name
    draft = _open(context)
    if draft.script:
        raise ToolError('You have changed the open file already, so the build stays here.', hint='Take your changes back with draft_undo first if they belong in another file.')
    into = _into(context, project, new_project)
    if into.get('project') == _project(context):
        into = {}
    if _is_model(draft) and design_agent._empty(draft) and not into:
        raise ToolError('The open file is empty: build here.', hint=f'file_kind(kind="{kind}") sets what it is.')
    context.state['start_new'] = {'kind': kind, 'name': _name(name), **into}
    return result({**context.state['start_new'], 'next': 'The new file opens in the person\'s window when you stop, and the build goes on there with the same request. '
                   'Make no more calls: reply with one short sentence that says it goes in a new file.'})


def _write(context: ToolContext, name: str, source_text: str) -> dict:
    from mtstudio.documents import library
    from mtstudio.documents.parser import parse_document
    from mtstudio.documents.role import is_drawing_source
    from mtstudio.harness.file_tools import _name
    name, project = _name(name), str(context.state.get('project') or '')
    from mtstudio.studio.blank_files import home
    try:
        project = home(context.root, project, name)      # from a blank draft: in the project it was opened from, else one made for it
    except (ValueError, OSError) as error:
        raise ToolError(f'Not written: {error}', hint='Choose another name.') from error
    path, written = f'User Library/{project}/Documents/{name}.mt', context.state.setdefault('documents', {})
    text = re.sub(r'^(\s*MT\s+)[A-Za-z_]\w*', lambda match: match[1] + name, str(source_text or '').strip() + '\n', count=1)
    if is_drawing_source(text):
        raise ToolError('This tool writes documents, not drawings.', hint='Tell the person a drawing is made with New drawing on the Drawings page.')
    try:
        facts = parse_document(text)['descriptor']
        missing = [key for key in ('id', 'title', 'profile', 'status') if not facts.get(key)]
        if missing:
            raise ValueError(f'its descriptor has no {", ".join(missing)}')
        made = library.write_source(context.root, path, text, create=path not in written)
    except (ValueError, OSError) as error:
        taken = 'already exists' in str(error)
        raise ToolError(f'Not written: {error}', hint='Choose another name: a document that exists is never replaced.' if taken else
                        'Correct that line and send the whole document again. mt_reference(topic="documents") has every form.') from error
    written[path] = str(facts['title'])
    issues = [f"line {row['line']}: {row['message']}" if row.get('line') else row['message'] for row in made.get('issues') or [] if row.get('level') in ('error', 'warning')][:6]
    return result({'source_path': path, 'title': written[path], **({'to_correct': issues} if issues else {}), 'next': 'It is saved and the person can open it from your answer. Say in a few words what it holds and what is still open.'},
                  [source('document', path, written[path])])


def settle(draft) -> bool:
    """A build that connected parts in a file marked Part made an assembly, whether or not the agent said so. True when the mark was changed."""
    if not draft.script or not _is_model(draft) or role_of(draft.source) != 'Part':
        return False
    from mtstudio.studio.studio_commands import list_modules
    connects = lambda rows: any(CONNECTS.match(str(row.get('class') or '')) for row in rows)   # noqa: E731
    if not connects(draft.modules) or connects(list_modules(draft.base)):
        return False
    try:
        draft.apply('document.properties.set', {'values': {'role': 'Assembly'}})
    except ValueError:
        return False
    return True


EXAMPLE = ('MT BracketSpec { descriptor { role Document; id "BR-SPEC-1"; title "Bracket specification"; revision A; status draft; profile norm; '
           'genre specification; origin internal; } about { summary "What the bracket must do."; } document { section "1 Scope" { '
           'paragraph "This covers the wall bracket."; list { item "The bracket"; item "Its screws"; } } section "2 Sizes" { table T-1 "Sizes" '
           '{ columns "Item", "Value [mm]"; row "Width", 100; } } section "3 Requirements" { requirement R-1 shall "Light" { check mass <= 0.5 kg by '
           'geometry.mass; verify analysis; } } } }')


def register_tools() -> None:
    kind = Param('kind', 'string', 'part or assembly', enum=tuple(ROLES))
    PLACE = (Param('project', 'string', 'Only for another project, or a new one', False, default=''),
             Param('new_project', 'boolean', 'The project is new', False, default=False))
    register(Tool('file.kind', 'Set the kind of this file', 'Say what the open file is: a part (one solid piece) or an assembly (separate pieces that fit, fasten or '
                  'move together). Call it before the first feature when the kind is not right yet. The label above the person\'s code follows it.',
                  (kind, Param('name', 'string', 'Only for a blank file called Untitled: the name it gets, such as WallHook (a capital letter first)', required=False), *PLACE), _kind, access='screen', returns='{kind, was, changed, skills, next}', example='file_kind(kind="assembly")'))
    register(Tool('file.start_new', 'Build it in a new file', 'The person asks for a new part or assembly and the open file already holds a different model (or is a document): '
                  'a new file of that kind opens in their window and the build goes on there. The open file is left alone. Not for a change to the open model.',
                  (kind, Param('name', 'string', 'The new file and class name, such as WallHook (a capital letter first)'), *PLACE), _start_new, access='screen',
                  returns='{kind, name, next}', example='file_start_new(kind="part", name="WallHook")'))
    register(Tool('document.write', 'Write a document', 'Write a document of this project (a specification, a report, instructions, a table of values) as MT text, and save it '
                  'under Documents. The open model is not touched. A file that exists is never replaced, except one you wrote in this build (send it again to correct it). '
                  'Take sizes of the model from the tools, never from memory. A whole document: ' + EXAMPLE,
                  (Param('name', 'string', 'The file and class name, such as BracketSpec (a capital letter first)'), Param('source', 'string', 'The whole document as MT text')),
                  lambda context, name, source: _write(context, name, source), access='screen', returns='{source_path, title, to_correct, next}'))


register_tools()
