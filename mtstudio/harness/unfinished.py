"""Work an agent did not hand in, kept instead of lost (user, 2027-01-02: a watch of 26 parts stood only in one session's memory for 100 minutes).

Three ways it was lost before, and what keeps it now:
  - the Studio restarted: every open draft is kept with its session after each call, not only the current one (freeze, thaw);
  - the agent's app closed or its session ran out: the files it made and its open drafts are put away whole (put_away) before the files go;
  - a page's unsaved changes lived in that browser alone: a copy of each is kept on disk too (keep_page, pages).

    freeze(state)                   the drafts and the product under way, as JSON
    thaw(root, state, record)       the same back in a session's state
    put_away(root, state)           a session ended: its files and drafts as one bundle; its id, or ''
    listing(root)                   what is put away, newest first
    bring_back(root, id)            its files written again where they were; its drafts for the caller to open
    take_up(context, id)            an agent goes on with it: put away, or still held by a session that went quiet

Bundles are kept DAYS days. They live in the library's `.unfinished` folder, beside `.mcp-sessions`: this machine only, never in Git."""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

DAYS = 30
QUIET = 300      # seconds since a session's last call before another one may take its work up
MAX_PAGE = 8_000_000
ID = re.compile(r'[A-Za-z0-9_-]{8,64}')
STEP = ('command', 'params', 'summary', 'revision')


def _folder(root) -> Path:
    return Path(root) / '.unfinished'


def _write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, default=str), encoding='utf-8')
    temporary.replace(path)


def _read(path: Path) -> dict:
    try:
        found = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


# ---- the drafts of a session ------------------------------------------------------------------------------------------------------------
def _drafts(state: dict) -> dict:
    """Every open draft by path: the current one, those set aside, and the assembly while a part of it is open."""
    rows = [*(state.get('drafts') or {}).values(), state.get('product_home'), state.get('draft')]
    return {draft.source_path: draft for draft in rows if draft is not None}


def _frozen(draft) -> dict:
    return {'kind': getattr(draft, 'kind', 'model'), 'source_path': draft.source_path, 'base': draft.base, 'source': draft.source, 'start': getattr(draft, 'start', 0),
            'script': [{key: step[key] for key in STEP if key in step} for step in draft.script]}


def freeze(state: dict) -> dict:
    current, home = state.get('draft'), state.get('product_home')
    return {'drafts': [_frozen(draft) for draft in _drafts(state).values()], 'current': current.source_path if current is not None else '',
            'product': {'home': home.source_path if home is not None else '', 'part': state.get('product_part') or '', 'empty': state.get('product_empty'), 'used': bool(state.get('product_used'))}}


def _thawed(root, row: dict):
    """The draft with its text as it was. It is not replayed: a step that a changed library refuses would cost the whole draft."""
    from mtstudio.harness.draft import Draft
    from mtstudio.harness.drawing_draft import DrawingDraft
    draft = (DrawingDraft if row.get('kind') == 'drawing' else Draft)(root, row['source_path'], row['base'])
    if row.get('source') is not None:
        draft.source, draft.script = row['source'], list(row.get('script') or [])
        draft.refresh()
    else:      # kept by a Studio from before 2027-01-02: only its steps
        for step in row.get('script') or []:
            draft.apply(step['command'], step.get('params'))
    if row.get('start'):
        draft.start = row['start']
    return draft


def thaw(root, state: dict, record: dict) -> list[str]:
    """Put the kept drafts back in `state`. -> the paths of drafts that could not be read."""
    rows = record.get('drafts')
    if rows is None:
        rows = [record['draft']] if record.get('draft') else []
    made, lost = {}, []
    for row in rows:
        try:
            made[row['source_path']] = _thawed(root, row)
        except (OSError, ValueError, KeyError, TypeError):
            lost.append(str(row.get('source_path') or ''))
    current = made.get(record['current'] if 'current' in record else (rows[0]['source_path'] if rows else ''))
    product = record.get('product') or {}
    home = made.get(product.get('home') or '')
    if product.get('part') and home is None:
        current = None      # its assembly is gone: a part alone has no place to be finished in
    if current is not None:
        state['draft'] = current
    if home is not None and product.get('part') and current is not None:
        state.update(product_home=home, product_part=product['part'])
        if product.get('empty'):
            state['product_empty'] = tuple(product['empty'])
    elif home is not None:
        state['draft'] = home
    if product.get('used'):
        state['product_used'] = True
    held = {path: draft for path, draft in made.items() if draft is not state.get('product_home')}
    if held:
        state['drafts'] = held
    return lost


# ---- a session ended ----------------------------------------------------------------------------------------------------------------------
def put_away(root, state: dict, record: dict | None = None) -> str:
    """Keep what a session made and never handed in: its files as text, and its drafts with changes. -> the bundle's id, '' when there is nothing to keep."""
    from mtstudio.harness.outside_agent import project_of
    handed = set(state.get('handed_in') or [])
    frozen = record if record is not None and 'drafts' in record else freeze(state)
    drafts = [row for row in frozen.get('drafts') or [] if row.get('script')]
    if record is not None and not drafts and record.get('draft') and record['draft'].get('script'):
        drafts = [record['draft']]
    files = {}
    for path, text in (state.get('created') or {}).items():
        target = Path(root) / path
        if path not in handed and project_of(path) and target.is_file():
            files[path] = target.read_text(encoding='utf-8')
        elif path not in handed and any(row['source_path'] == path for row in drafts):
            files[path] = text
    if not drafts and all(_untouched(path, text) for path, text in files.items()):
        return ''      # only empty starters: nothing was made yet
    paths = [row['source_path'] for row in drafts] or list(files)
    identifier = hashlib.sha1(f'{time.time_ns()}{paths}'.encode()).hexdigest()[:16]
    _write(_folder(root) / f'{identifier}.json', {'id': identifier, 'at': time.time(), 'client': state.get('client_name') or 'outside agent', 'project': project_of(paths[0]),
                                                  'files': files, **{**frozen, 'drafts': drafts}})
    return identifier


def _untouched(path: str, text: str) -> bool:
    from mtstudio.harness.file_tools import _starter
    from mtstudio.harness.tools import ToolError
    for kind in ('part', 'assembly', 'document', 'drawing'):
        try:
            if _starter(kind, Path(path).stem) == text.replace('\r\n', '\n'):
                return True
        except ToolError:      # this kind has no starter file
            continue
    return False


def _bundle(root, identifier: str) -> tuple[Path, dict]:
    if not ID.fullmatch(str(identifier or '')):
        raise ValueError('That is not the id of unfinished work.')
    path = _folder(root) / f'{identifier}.json'
    found = _read(path)
    if not found:
        raise ValueError('That unfinished work is no longer there.')
    return path, found


def _about(row: dict, identifier: str) -> dict:
    drafts = row.get('drafts') or []
    return {'id': identifier, 'at': row.get('at'), 'client': row.get('client') or '', 'project': row.get('project') or '', 'files': len(row.get('files') or {}),
            'drafts': [{'source_path': draft['source_path'], 'steps': len(draft.get('script') or [])} for draft in drafts]}


def sweep(root) -> None:
    """Bundles and page copies older than DAYS days go."""
    for path in [*_folder(root).glob('*.json'), *(_folder(root) / 'pages').glob('*.json')]:
        try:
            if time.time() - path.stat().st_mtime > DAYS * 86400:
                path.unlink(missing_ok=True)
        except OSError:
            continue


def listing(root, project: str = '') -> list[dict]:
    sweep(root)
    rows = [_about(found, path.stem) for path in _folder(root).glob('*.json') if (found := _read(path)) and not found.get('taken')]
    return sorted((row for row in rows if not project or row['project'] == project), key=lambda row: -(row['at'] or 0))


def _write_back(root, files: dict) -> tuple[list[str], list[str]]:
    """The files written again where they were. One that is there and differs is left as it is. -> (written, left)"""
    from mtstudio.harness.draft import inside_library
    from mtstudio.harness.outside_agent import project_of
    written, left = [], []
    for name, text in files.items():
        inside_library(root, name)
        if not project_of(name) or not name.endswith('.mt'):
            continue
        target = Path(root) / name
        if target.is_file():
            if target.read_text(encoding='utf-8') != text:
                left.append(name)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8', newline='')
        written.append(name)
    return written, left


def bring_back(root, identifier: str) -> dict:
    """A person brings it back: the files are written again, the drafts come back as unsaved changes for the page to open. The bundle stays until its days are up."""
    path, found = _bundle(root, identifier)
    written, left = _write_back(root, found.get('files') or {})
    _write(path, {**found, 'taken': 'person'})
    return {'written': written, 'left_as_they_are': left, 'open': (found.get('product') or {}).get('home') or found.get('current') or '', 'project': found.get('project'),
            'drafts': [{'path': row['source_path'], 'source': row['source']} for row in found.get('drafts') or [] if row.get('source') and (Path(root) / row['source_path']).is_file()]}


def drop(root, identifier: str) -> dict:
    """A person discards it."""
    path, _ = _bundle(root, identifier)
    path.unlink(missing_ok=True)
    return {'dropped': identifier}


# ---- an agent goes on with it -------------------------------------------------------------------------------------------------------------
def _quiet(root, own: str) -> list[dict]:
    """The sessions that said nothing for a while and still hold drafts: an agent's app that closed and connected again is a new session beside its old one."""
    rows = []
    for path in (Path(root) / '.mcp-sessions').glob('*.json'):
        try:
            still = time.time() - path.stat().st_mtime
        except OSError:
            continue
        found = _read(path) if path.stem != own and still > QUIET else {}
        if any(row.get('script') for row in found.get('drafts') or []):
            state = found.get('state') or {}
            rows.append({**_about({**found, 'client': state.get('client_name'), 'files': {name: '' for name in state.get('created') or {} if name not in (state.get('handed_in') or [])}}, path.stem),
                         'at': time.time() - still})
    return rows


def waiting(context) -> list[dict]:
    """What this agent may go on with: only in the project it is pinned to, when it is pinned to one."""
    from mtstudio.harness.outside_agent import project_of
    pinned = context.state.get('pinned_project') or ''
    rows = [*_quiet(context.root, context.state.get('session_id') or ''), *listing(context.root)]
    rows = [{**row, 'project': row['project'] or next((project_of(draft['source_path']) for draft in row['drafts'] if project_of(draft['source_path'])), '')} for row in rows]
    return sorted((row for row in rows if not pinned or row['project'] == pinned), key=lambda row: -(row['at'] or 0))


def taken(root, identifier: str) -> bool:
    """Whether another session took this one's work up (its kept file says so): its files are not this one's to clear away any more."""
    path = Path(root) / '.mcp-sessions' / f'{identifier}.json'
    try:
        return path.stat().st_size < 200 and bool(_read(path).get('taken'))
    except OSError:
        return False


def take_up(context, identifier: str) -> dict:
    from mtstudio.harness import outside_agent
    row = next((row for row in waiting(context) if row['id'] == identifier), None)
    if row is None:
        raise ValueError('There is no unfinished work with that id.')
    session = Path(context.root) / '.mcp-sessions' / f'{identifier}.json'
    here = _folder(context.root) / f'{identifier}.json'
    found = _read(here)
    state = found.get('state') or {}
    if not found:
        found = _read(session)
        state = found.get('state') or {}
        made = {name: text for name, text in (state.get('created') or {}).items() if name not in (state.get('handed_in') or [])}
        written, left = [], []
    else:
        made = found.get('files') or {}
        written, left = _write_back(context.root, made)
        made = {name: text for name, text in made.items() if name not in left}
    for draft in found.get('drafts') or []:
        outside_agent.in_scope(context, draft['source_path'])
    context.forget('library')
    lost = thaw(context.root, context.state, found)
    context.state.setdefault('created', {}).update(made)
    context.state.pop('evaluation', None)
    if here.is_file():
        _write(here, {**found, 'taken': 'agent'})
    else:
        _write(session, {'taken': True})
    for draft in _drafts(context.state).values():
        outside_agent.rules(context, draft)
    return {'written': written, 'left_as_they_are': left, 'not_read': lost}


# ---- the unsaved changes of a page ----------------------------------------------------------------------------------------------------------
def _page(root, source_path: str) -> Path:
    from mtstudio.harness.draft import inside_library
    inside_library(root, source_path)
    return _folder(root) / 'pages' / f'{hashlib.sha1(source_path.encode("utf-8")).hexdigest()[:24]}.json'


def keep_page(root, payload: dict) -> dict:
    """The unsaved text of one file, as the page has it now; with no text the copy goes (saved, or discarded)."""
    name, text = str(payload.get('source_path') or ''), payload.get('source')
    if not name.endswith('.mt'):
        raise ValueError('source_path is the .mt file the changes are of.')
    path = _page(root, name)
    if text is None:
        path.unlink(missing_ok=True)
        return {'kept': False}
    if not isinstance(text, str) or len(text) > MAX_PAGE:
        raise ValueError('The unsaved text is missing or too long to keep.')
    _write(path, {'path': name, 'source': text, 'savedAt': int(payload.get('saved_at') or time.time() * 1000)})
    return {'kept': True}


def pages(root) -> list[dict]:
    """The unsaved changes kept on disk, of files that are still there and do not have that text already."""
    rows = []
    for path in (_folder(root) / 'pages').glob('*.json'):
        row = _read(path)
        target = Path(root) / str(row.get('path') or '')
        if row.get('source') and target.is_file() and target.read_text(encoding='utf-8-sig').replace('\r\n', '\n') != row['source'].replace('\r\n', '\n'):
            rows.append(row)
    return sorted(rows, key=lambda row: -row['savedAt'])
