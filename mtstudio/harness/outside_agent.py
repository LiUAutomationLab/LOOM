"""Outside agents (Claude Code, Claude Desktop, any MCP client): what they may do, and how their work reaches a person.

An outside agent gets the same deal as Studio's own design agents (design_agent.py), decided here in code, not by the agent:

* **A person sets the access**, in `output/mcp/settings.json` beside the library (or the Studio's `--mcp` flag): `off` (the default: the
  Studio answers no outside agent), `read` (look only: find classes, read MT, build, take pictures) or `propose` (also change a draft and
  hand it in). `act` and `reach` tools are never offered: signing, writing packs, fetching from the web
  (`web.search`, `web.open`: an outside agent has a browser of its own) are a person's decisions.
  There is no "everything" level on purpose: nothing an outside agent does reaches a file until a person presses Apply.
* **A person may pin one project** (`project` in the settings). Then the agent can open, read and build only that project's models
  (and the shared Standard Library classes); otherwise any User Library project.
* **Edits happen on a draft in memory**, one per connection, with the commands the in-app agents may use (no unit changes, no class
  extraction), and the project's protected values and allowances enforced at every step (draft_tools._apply).
* **Handing in** (`studio_submit`) files the draft as an agent run in the project's `harness/runs`, measured and guarded by the very
  checks the in-app agents meet (DesignAgent.check_and_propose). It then shows in Studio's Proposals list, where only a person can
  Apply or Reject it.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import tools

LEVELS = ('off', 'read', 'propose')
ALLOW = {'off': (), 'read': ('read',), 'propose': ('read', 'propose')}
DEFAULT = {'access': 'off', 'project': ''}
_FLAG: dict = {}          # set by the Studio's --mcp flag: wins over the file while the Studio runs
_LOCK = threading.Lock()


def settings_path(root) -> Path:
    return Path(root).resolve().parent / 'output' / 'mcp' / 'settings.json'


def set_flag(access: str | None) -> None:
    """The Studio's --mcp flag (off, read, propose); None clears it."""
    if access is None:
        _FLAG.clear()
        return
    if access not in LEVELS:
        raise ValueError(f'--mcp is one of {", ".join(LEVELS)}.')
    _FLAG['access'] = access


def forced() -> str:
    """'flag' or 'environment' when the Studio's start overrides the person's setting (the page says so and cannot change it), else ''."""
    if _FLAG.get('access') in LEVELS:
        return 'flag'
    return 'environment' if os.environ.get('MT_MCP_ACCESS') in LEVELS else ''


def read_settings(root) -> dict:
    """The person's settings, cleaned. A damaged file means off: a switch that cannot be read is not a yes."""
    values = dict(DEFAULT)
    file = settings_path(root)
    if file.is_file():
        try:
            raw = json.loads(file.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raw = {'access': 'off'}
        if isinstance(raw, dict):
            if raw.get('access') in LEVELS:
                values['access'] = raw['access']
            if isinstance(raw.get('project'), str):
                values['project'] = raw['project'].strip()
    environment = os.environ.get('MT_MCP_ACCESS')
    if environment in LEVELS:
        values['access'] = environment
    if _FLAG.get('access') in LEVELS:
        values['access'] = _FLAG['access']
    return values


def _stored_access(root) -> str:
    """The level the person chose, as the file holds it, without the start's override; off when there is none or it cannot be read."""
    try:
        raw = json.loads(settings_path(root).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return DEFAULT['access'] if not settings_path(root).is_file() else 'off'
    return raw['access'] if isinstance(raw, dict) and raw.get('access') in LEVELS else 'off'


def save_settings(root, values: dict) -> dict:
    """Written by a person in Studio (the API refuses a request from another web page)."""
    access, project = values.get('access'), str(values.get('project') or '').strip()
    if forced() or access is None:   # a level forced by --mcp or MT_MCP_ACCESS is not the person's choice: keep the stored one (PG-004)
        access = _stored_access(root)
    if access not in LEVELS:
        raise ValueError(f'Access is one of {", ".join(LEVELS)}.')
    if project:
        briefs.project_folder(Path(root), project)   # refuses a name that is not a User Library project
    file = settings_path(root)
    with _LOCK:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({'access': access, 'project': project}, indent=2), encoding='utf-8')
    return read_settings(root)


def project_of(source_path: str) -> str:
    """`User Library/<Project>/...` -> Project; '' for anything else."""
    parts = Path(str(source_path or '').replace('\\', '/')).parts
    if any(part in ('..', '.') for part in parts):   # 'User Library/A/../B/x.mt' is a file of B: no project rather than the wrong one (TL-002)
        return ''
    return parts[1] if len(parts) >= 3 and parts[0] == 'User Library' else ''


def imported(context: tools.ToolContext) -> set:
    """The projects this session made with file_import_step: an agent pinned to one project may read the STEP file it was given (import_tools)."""
    return set(context.state.get('imported_projects') or ())


def in_scope(context: tools.ToolContext, source_path: str) -> None:
    """Refuse a path in a User Library project other than the pinned one."""
    pinned = context.state.get('pinned_project') or ''
    if any(part in ('..', '.') for part in Path(str(source_path or '').replace('\\', '/')).parts):
        raise tools.ToolError('A path with .. in it is not opened.', hint='Use the path from the library root, such as User Library/Project/Model.mt.')
    project = project_of(source_path)
    if pinned and project and project != pinned and project not in imported(context):
        asked = Path(source_path).stem
        if 'product_shown' in context.state or context.state.get('ask_person'):   # a build in the Chat (the user, 2026-12-17: "why do i get this sometimes on chat")
            raise tools.ToolError(f'This build stays in {pinned}, so {asked} of {project} was not opened.', hint=f'Work with what is in User Library/{pinned}/ and the Standard Library.')
        raise tools.ToolError(f'This Studio lets outside agents work on {pinned} only.', hint=f'Open a model in User Library/{pinned}/ (studio_projects lists them).')


def policy(context: tools.ToolContext, draft) -> None:
    """The in-app agents' rules, put on a draft an outside agent just opened: the commands it may use, the project's protected values and allowances."""
    rules(context, draft)
    context.state['seen'], context.state['trace'] = [], []


def rules(context: tools.ToolContext, draft) -> None:
    """The rules of the draft's project on the context: commands, protected values, allowances. Called whenever an outside agent's
    current draft changes (draft_open, file_new, file_switch, save as ...), so a file opened another way keeps the same guards (TL-001)."""
    from mtstudio.harness import allowances, protected
    from mtstudio.harness.design_agent import AGENT_COMMANDS
    from mtstudio.harness.drawing_draft import COMMANDS as DRAWING_COMMANDS
    project = project_of(draft.source_path)
    context.state['allowed_commands'] = set(DRAWING_COMMANDS) if getattr(draft, 'kind', 'model') == 'drawing' else set(AGENT_COMMANDS)
    context.state['protected'] = protected.read(context.root, project) if project else []
    context.state['allowances'] = allowances.read(context.root, project) if project else []
    context.state['project'] = context.state['rules_project'] = project
    if project and not context.state.get('pinned_project'):
        context.project = project      # the doc tools read this project's documents now


def rules_for(context: tools.ToolContext, draft) -> tuple[list, list]:
    """(protected values, allowances) that hold for this draft: its own project's, when it is not the project whose rules the
    context holds (a run of project A that opened a file of project B must keep B's rules, HB-005)."""
    held = context.state.get('protected'), context.state.get('allowances')
    project = project_of(getattr(draft, 'source_path', ''))
    if 'rules_project' not in context.state or not project or project == context.state.get('rules_project'):
        return held
    from mtstudio.harness import allowances, protected
    cache = context.state.setdefault('rules_by_project', {})
    if project not in cache:
        cache[project] = (protected.read(context.root, project), allowances.read(context.root, project))
    return cache[project]


def note_call(context: tools.ToolContext, envelope: dict) -> None:
    """Keep what the harness keeps for its own agents: a short trace, and the numbers the tools showed (so the agent may quote them)."""
    from mtstudio.harness import quotes
    from mtstudio.harness.model_answerer import _trim
    trace = context.state.setdefault('trace', [])
    if len(trace) < 80:
        trace.append({'tool': envelope['tool'], 'ok': envelope['ok'], 'args': _trim(envelope.get('args') or {}), 'error': envelope.get('error', '')[:200], 'seconds': envelope.get('seconds', 0)})
    seen = context.state.setdefault('seen', [])
    if envelope['ok'] and len(seen) < 4000:
        try:
            seen += quotes.numbers_in(json.dumps(_trim(envelope['data']), default=str))
        except (TypeError, ValueError):
            pass


def submit(context: tools.ToolContext, task: str, summary: str, client: str = '', model: str = '', *, label: str = '', parent: str = '') -> dict:
    """File the open draft as an agent run for a person to review. Returns the run (status proposed, or failed with the guard that stopped it).
    With `parent` (a Studio agent run that also changed this file, file tools), the run is that run's sibling: labelled as it is, via 'studio'."""
    from mtstudio.harness import runs, verification
    from mtstudio.harness.design_agent import DesignAgent, _empty, _table
    from mtstudio.harness.draft import Draft, fingerprint
    draft = context.state.get('draft')
    if draft is None:
        raise tools.ToolError('No draft is open.', hint='Open a model with draft_open, change it with the draft tools, then hand it in.')
    if not draft.script:
        raise tools.ToolError('The draft has no changes to hand in.', hint='Change it first (draft_set_parameter, draft_set_input, draft_insert, draft_apply).')
    project = project_of(draft.source_path)
    if not project:
        raise tools.ToolError('Only a model in a User Library project can be proposed.', hint='Open a model under User Library/<Project>/.')
    name = ''.join(ch for ch in str(client or 'outside agent') if ch.isprintable())[:60] or 'outside agent'
    model = ''.join(ch for ch in str(model or '') if ch.isprintable()).strip()[:60]
    if model and model.lower() != name.lower():   # one client (OpenCode) runs many models: the proposals must tell them apart (2026-12-10)
        name = f'{name} · {model}'
    try:
        run = runs.create(context.root, project, source_path=draft.source_path, task=task, model=label or f'outside: {name}', budget={'steps': 0, 'seconds': 0})   # an outside agent's own loop sets its length
    except ValueError as error:
        raise tools.ToolError(str(error), hint='Say in task what the change is for, in a sentence.') from error
    run['via'] = 'studio' if parent else 'mcp'
    if parent:
        run['parent'] = parent
    agent = DesignAgent(context, None)
    agent.trace, agent.seen = list(context.state.get('trace', [])), list(context.state.get('seen', []))
    save = lambda message, progress: (run.update(message=message, progress=progress), runs.save(context.root, run))
    runs.move(run, 'start')
    base = Draft(context.root, draft.source_path, draft.base) if getattr(draft, 'kind', 'model') == 'model' else None
    agent.from_nothing = base is not None and _empty(base)      # a part from nothing must end with a solid, whoever builds it
    agent.quality_told = (context.state.get('quality_told') or {}).pop(draft.source_path, None)      # what studio_submit sent back once
    agent.brief = briefs.read(context.root, project)['brief']
    from mtstudio.harness import file_tools
    if parent or draft.source_path in file_tools.created(context):   # the brief is about the project's model: a new part or a file beside the run's own is not measured against it
        agent.brief = {**agent.brief, 'requirements': []}
        run['brief_measured'] = False
    agent.before = verification.verify_brief(agent.brief, base.context()) if agent.brief['requirements'] and base is not None else None
    run['base_revision'], run['base_hash'] = fingerprint(draft.base), DesignAgent._hash(draft.base)
    run['base_source'] = draft.base if len(draft.base) <= 400_000 else None   # what the steps were made on: a copy to compare is made from it even after another proposal is applied
    run['before'] = {'summary': agent.before['summary'], 'verdicts': _table(agent.before)} if agent.before else None
    run['evidence'] = {'before': DesignAgent._record(context.root, run, agent.before)}
    run['usage'].update(edit_steps=len(draft.script), tool_calls=len(agent.trace))
    agent.check_and_propose(context.root, run, draft, ' '.join(str(summary or '').split())[:4000], save)
    from mtstudio.harness import file_tools
    made = file_tools.made_by(context, draft)
    if made:      # a rejection takes these back if they are still as made and nothing else uses them (runs.drop_created)
        run['made_files'] = [{'path': path, 'text': text} for path, text in made.items()]
    run = runs.save(context.root, run)
    if run['status'] == 'proposed':
        context.state.pop('draft', None)     # handed in: the next change starts from the file as it is
        handed = context.state.setdefault('handed_in', [])   # these files are the proposal's now: a rejection takes them back, not the session's end
        handed.extend(path for path in made if path not in handed)
    return run


def drop_unclaimed(root, state: dict) -> list[str]:
    """An outside session ended (closed, expired or pushed out) without handing in some files it made: each is removed if it is still
    exactly as made and nothing else uses it, the rule a rejected proposal follows (runs.drop_created). Returns the paths removed (TL-003)."""
    from mtstudio.harness import runs
    handed, removed = set(state.get('handed_in') or []), []
    waiting = [{'path': path, 'text': text} for path, text in (state.get('created') or {}).items() if path not in handed and project_of(path)]
    while waiting:      # a file another one names goes after it: again until a round takes none
        gone = []
        for row in waiting:
            try:
                gone += runs.drop_created(root, {'project': project_of(row['path']), 'made_files': [row]}, record=False)
            except (OSError, ValueError):
                continue
        if not gone:
            break
        removed += gone
        waiting = [row for row in waiting if row['path'] not in gone]
    return removed
