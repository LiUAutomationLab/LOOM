"""Versions: a git history for each User Library project, kept beside the library rather than inside it.

Every project gets its own repository in `output/versions/<project>.git`, with the project folder as its working tree. The
Studio's own repository (which also tracks the library) is never touched: no `.git` folder is created inside the library.
This history is what agents will later work on in branches, so nothing reaches your files without a merge you approve.

Only fixed git commands run, never through a shell. Revisions and paths from the browser are checked before git sees them.
The semantic diff compares two versions of an MT file as MT: objects, parameters and bindings, using the same extractor as the
knowledge index, so a change reads as "rib7 added; ox of rib6 changed" rather than as lines of text.
"""
from __future__ import annotations

import difflib
import base64
import hashlib
import json
import zlib
import os
import re
import shutil
import sqlite3
import subprocess
import threading
from contextlib import closing
from functools import wraps
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from mtstudio.studio.studio_library import library_projects

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
REVISION = re.compile(r'[0-9a-f]{4,40}|[A-Za-z0-9][A-Za-z0-9._/-]{0,80}')
BRANCH = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,40}(?:/[A-Za-z0-9][A-Za-z0-9._-]{0,40})?')
FIELD = '\x1f'
WORKING = 'working'
EMPTY = 'none'
USER_NAME, USER_EMAIL = 'LOOM user', 'mt-studio@localhost'


# One git command sequence at a time per project. `git status` takes .git/index.lock for a moment, and a save's checkpoint that
# ran `git add` just then failed, and was dropped without a word (checkpoint_after_save never blocks a save). Re-entrant, because
# checkpoint calls _commit_all and status under it.
_LOCKS: dict[tuple[str, str], threading.RLock] = {}
_LOCKS_LOCK = threading.Lock()


def _git_lock(root: Path, project) -> threading.RLock:
    with _LOCKS_LOCK:
        return _LOCKS.setdefault((str(Path(root).resolve()), str(project)), threading.RLock())


def _one_at_a_time(function):
    @wraps(function)
    def run(root, project, *arguments, **options):
        with _git_lock(root, project):
            return function(root, project, *arguments, **options)
    return run


def _project(root: Path, project) -> tuple[Path, Path]:
    """The project's folder and its history folder; refuse anything that is not an existing User Library project."""
    if not isinstance(project, str) or project not in library_projects(root):
        raise ValueError('Choose a project from the User Library.')
    folder = root.resolve() / 'User Library' / project
    return folder, root.resolve().parent / 'output' / 'versions' / f'{project}.git'


def _run(root: Path, project, *arguments: str, timeout: int = 60, author: str | None = None, input_text=None) -> subprocess.CompletedProcess:
    executable = shutil.which('git')
    if not executable:
        raise ValueError('Git is not installed on this computer, or it is not on the PATH.')
    folder, history = _project(root, project)
    environment = {**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'LC_ALL': 'C'}
    if author:   # an agent or a named person commits under its own name, so the history shows who proposed what
        environment['GIT_AUTHOR_NAME'] = author
        if author.lower().startswith('agent'):   # a person keeps this computer's Git email
            environment['GIT_AUTHOR_EMAIL'] = 'agent@mt-studio.localhost'
    try:
        return subprocess.run([executable, '--git-dir', str(history), '--work-tree', str(folder), '-c', 'core.autocrlf=false', '-c', 'core.quotepath=off', *arguments],
                              cwd=str(folder), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout,
                              env=environment, creationflags=NO_WINDOW, input=input_text, stdin=subprocess.DEVNULL if input_text is None else None)
    except subprocess.TimeoutExpired as error:
        raise ValueError('Git did not answer in time.') from error


def _ok(result: subprocess.CompletedProcess, doing: str) -> str:
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or '').strip()
        raise ValueError(f'Could not {doing}.' + (f'\n{detail[-400:]}' if detail else ''))
    return (result.stdout or '').strip()


def _revision(value) -> str:
    if not isinstance(value, str) or not REVISION.fullmatch(value) or '..' in value or value.startswith('-'):
        raise ValueError('That version is not valid.')
    return value


def _file(root: Path, project, path) -> str:
    """A path inside the project, written with forward slashes and relative to the project folder."""
    if not isinstance(path, str) or not path.strip():
        raise ValueError('Choose a file.')
    folder, _ = _project(root, project)
    relative = path.replace('\\', '/').strip('/')
    prefix = f'User Library/{project}/'
    if relative.startswith(prefix):
        relative = relative[len(prefix):]
    target = (folder / relative).resolve()
    if not target.is_relative_to(folder) or relative.startswith('-'):
        raise ValueError('That file is not in this project.')
    return relative


def tracking(root: Path, project) -> bool:
    _, history = _project(root, project)
    return (history / 'HEAD').is_file()


def overview(root: Path) -> dict:
    """Every User Library project, and whether it has a version history yet."""
    available = bool(shutil.which('git'))
    projects = library_projects(root)
    return {'available': available, 'projects': [{'name': name, 'tracking': available and tracking(root, name)} for name in projects]}


@_one_at_a_time
def start(root: Path, project) -> dict:
    """Start the history: a repository beside the library and a first version of everything in the project."""
    if tracking(root, project):
        return status(root, project)
    _, history = _project(root, project)
    history.parent.mkdir(parents=True, exist_ok=True)
    _ok(_run(root, project, 'init', '--quiet', '--initial-branch=main'), 'start the version history')
    if not _run(root, project, 'config', 'user.name').stdout.strip():
        _ok(_run(root, project, 'config', 'user.name', USER_NAME), 'set the author name')
        _ok(_run(root, project, 'config', 'user.email', USER_EMAIL), 'set the author email')
    _write_exclude(history)
    _EXCLUDED.add(str(history))
    checkpoint(root, project, 'Started the version history')
    return status(root, project)


# What a history never keeps: caches and the harness's own bookkeeping, which change on every run and would fill every version (PG-001,
# HB-021). The Brief, rules, skills, PROJECT.md and attachments stay versioned.
EXCLUDE = ('*.tmp', '__pycache__/', '.mt-held/', 'harness/runs/', 'harness/live/', 'harness/missions/',
           'harness/automations-log.json', 'harness/automations-schedule.json', 'harness/automations-clock*', '*.activity.jsonl', '*.told.jsonl', '*.cancel')
UNTRACK = ('harness/runs', 'harness/live', 'harness/missions', 'harness/automations-log.json', 'harness/automations-schedule.json',
           ':(glob)harness/automations-clock*', ':(glob)**/*.tmp', ':(glob)**/__pycache__/**', ':(glob)**/.mt-held/**',
           ':(glob)**/*.activity.jsonl', ':(glob)**/*.told.jsonl', ':(glob)**/*.cancel')   # the same, as pathspecs, for a history that took them in
_EXCLUDED: set = set()   # histories whose exclude list was checked in this process


def _write_exclude(history: Path) -> bool:
    """Put every EXCLUDE line in the history's info/exclude; True when one was missing."""
    exclude = history / 'info' / 'exclude'
    exclude.parent.mkdir(parents=True, exist_ok=True)
    have = exclude.read_text(encoding='utf-8').splitlines() if exclude.is_file() else []
    missing = [row for row in EXCLUDE if row not in have]
    if missing:
        exclude.write_text('\n'.join([*have, *missing]) + '\n', encoding='utf-8')
    return bool(missing)


def _repair_exclude(root: Path, project) -> None:
    """A history started before EXCLUDE grew: write the list, and stop keeping files it already took in (one version that says so)."""
    _, history = _project(root, project)
    if str(history) in _EXCLUDED or not (history / 'HEAD').is_file():   # only a real history folder (a test may stand in for git)
        return
    _EXCLUDED.add(str(history))
    if not _write_exclude(history):
        return
    if _run(root, project, 'rm', '-r', '--cached', '--quiet', '--ignore-unmatch', '--', *UNTRACK, timeout=120).returncode != 0:
        return
    if _run(root, project, 'diff', '--cached', '--quiet').returncode != 0:
        _run(root, project, 'commit', '--quiet', '--no-verify', '-m', 'Stopped keeping caches and run files in the history', timeout=120)


def _changes(root: Path, project) -> list[dict]:
    rows = []
    result = _run(root, project, 'status', '--porcelain', '--untracked-files=all')
    _ok(result, 'read the changes')
    for line in (result.stdout or '').splitlines():   # not stripped: the first column of a status line can be a space
        if len(line) > 3:
            code = line[:2].strip() or 'M'
            rows.append({'path': line[3:].strip('"'), 'change': {'??': 'added', 'A': 'added', 'D': 'deleted', 'R': 'renamed'}.get(code, 'modified')})
    return rows


@_one_at_a_time
def status(root: Path, project) -> dict:
    if not tracking(root, project):
        return {'project': project, 'tracking': False}
    _repair_exclude(root, project)
    # Four independent git commands, started together: starting a process costs about 30 ms on Windows, so one after the other
    # took 110 ms and together they take about 35. Results are read in the old order, so a failure is the same failure.
    with ThreadPoolExecutor(max_workers=4) as pool:
        head_job = pool.submit(_run, root, project, 'rev-parse', '--short', 'HEAD')
        branch_job = pool.submit(_run, root, project, 'branch', '--show-current')
        branches_job = pool.submit(branches, root, project)
        changes_job = pool.submit(_changes, root, project)
        head = head_job.result()
        branch = _ok(branch_job.result(), 'read the branch')
        return {'project': project, 'tracking': True, 'branch': branch,
                'head': head.stdout.strip() if head.returncode == 0 else '',
                'branches': branches_job.result(), 'changes': changes_job.result()}


def _editor_tag(relative):
    return 'MT-Editor-Path: ' + hashlib.sha256(relative.encode()).hexdigest()


@_one_at_a_time
def checkpoint(root: Path, project, message, *, author: str | None = None, path=None, editor=None) -> dict:
    """Commit everything in the project as one version. Nothing happens when nothing changed."""
    message = ' '.join(str(message or '').split())[:200] or 'Checkpoint'
    if editor is not None:
        relative = _file(root, project, path)
        if not isinstance(editor, dict) or not isinstance(editor.get('source'), str):
            raise ValueError('The editor checkpoint is missing the model source.')
        data = json.dumps(editor, separators=(',', ':')).encode()
        content = base64.b64encode(zlib.compress(data)).decode()
        body = f'{message}\n\n{_editor_tag(relative)}\nMT-Editor-Data: {content}\n'
        _ok(_run(root, project, 'add', '--all', timeout=120), 'add the changes')
        _ok(_run(root, project, 'commit', '--allow-empty', '--quiet', '--no-verify', '-F', '-', input_text=body, author=author), 'save the editor checkpoint')
    elif not _commit_all(root, project, message, author):
        return {**status(root, project), 'done': 'Nothing changed since the last version.', 'committed': False}
    return {**status(root, project), 'done': f'Saved a version: {message}', 'committed': True}


@_one_at_a_time
def _commit_all(root: Path, project, message: str, author: str | None = None) -> bool:
    """Commit everything in the project; False when nothing had changed."""
    _ok(_run(root, project, 'add', '--all', timeout=120), 'add the changes')
    if _run(root, project, 'diff', '--cached', '--quiet').returncode == 0:
        return False
    _ok(_run(root, project, 'commit', '--quiet', '--no-verify', '-m', message, timeout=120, author=author), 'save a version')
    return True


def checkpoint_after_save(root: Path, relative: str) -> str | None:
    """Called after an MT file is saved: if its project keeps a history, record the save as a version. Never blocks the save."""
    parts = relative.replace('\\', '/').split('/')
    if len(parts) < 3 or parts[0] != 'User Library':
        return None
    try:
        if not tracking(root, parts[1]):
            return None
        _repair_exclude(root, parts[1])
        with _git_lock(root, parts[1]):     # the commit and the id read back must be this save's, not one made in between
            # only the new version's id is wanted: not the whole status (four more git commands, 110 ms on every save)
            if not _commit_all(root, parts[1], f'Saved {"/".join(parts[2:])}'):
                return None
            head = _run(root, parts[1], 'rev-parse', '--short', 'HEAD')
            return head.stdout.strip() if head.returncode == 0 else ''
    except (ValueError, OSError):
        return None


def branches(root: Path, project) -> list[dict]:
    rows = []
    output = _run(root, project, 'branch', '--format=%(refname:short)' + FIELD + '%(objectname:short)' + FIELD + '%(HEAD)')
    for line in (output.stdout or '').splitlines():
        name, head, current = (line.split(FIELD) + ['', '', ''])[:3]
        rows.append({'name': name, 'head': head, 'current': current.strip() == '*', 'agent': name.startswith('agent/')})
    return rows


@_one_at_a_time
def create_branch(root: Path, project, name, at='HEAD') -> dict:
    """A new branch at a version, without switching to it: your files stay as they are. Concepts and agents work here."""
    if not isinstance(name, str) or not BRANCH.fullmatch(name) or '..' in name or name.endswith('.lock'):
        raise ValueError('Use letters, digits, dots, dashes or underscores for the branch name, for example concept-b or agent/run-12.')
    _ok(_run(root, project, 'branch', name, _revision(at)), f'create the branch {name}')
    return {**status(root, project), 'done': f'Created the branch {name}.'}


def _branch_name(name) -> str:
    if not isinstance(name, str) or not BRANCH.fullmatch(name) or '..' in name or name.endswith('.lock'):
        raise ValueError('That is not a branch name.')
    return name


@_one_at_a_time
def switch_branch(root: Path, project, name) -> dict:
    """Work on another branch (PG-020): the project's files become that branch's. Refused with unsaved changes: save a version first."""
    name = _branch_name(name)
    if _changes(root, project):
        raise ValueError('There are changes not saved as a version: save a version first, then switch.')
    _ok(_run(root, project, 'switch', '--quiet', name, timeout=120), f'switch to {name}')
    return {**status(root, project), 'done': f'Now on {name}.'}


@_one_at_a_time
def delete_branch(root: Path, project, name, force: bool = False) -> dict:
    """Delete a branch that is not the current one. Without `force`, only one whose versions are in the current branch already."""
    name = _branch_name(name)
    current = _ok(_run(root, project, 'branch', '--show-current'), 'read the branch').strip()
    if name == current:
        raise ValueError('That is the branch you are on: switch to another first.')
    result = _run(root, project, 'branch', '-D' if force else '-d', name)
    if result.returncode != 0:
        raise ValueError(f'{name} has versions the current branch does not: merge it first, or delete it anyway.' if not force else (result.stderr or 'Could not delete it.').strip()[:300])
    return {**status(root, project), 'done': f'Deleted the branch {name}.'}


def compare_branch(root: Path, project, name) -> dict:
    """What a branch changed against the current one, since they parted (PG-020): the files, each with its change; diff() shows one."""
    name = _branch_name(name)
    base = _ok(_run(root, project, 'merge-base', 'HEAD', name), 'find where they parted').strip()
    output = _ok(_run(root, project, 'diff', '--name-status', f'{base}', name), 'compare the branches')
    files = []
    for line in output.splitlines():
        code, *names = line.split('\t')
        if names:
            files.append({'path': names[-1], 'change': {'A': 'added', 'D': 'deleted', 'R': 'renamed'}.get(code[:1], 'modified')})
    ahead = _ok(_run(root, project, 'rev-list', '--count', f'HEAD..{name}'), 'count the versions').strip()
    return {'project': project, 'branch': name, 'base': base[:12], 'ahead': int(ahead or 0), 'files': files}


@_one_at_a_time
def merge_branch(root: Path, project, name, author: str | None = None) -> dict:
    """Merge a branch into the current one (PG-020). Refused with unsaved changes. When both changed the same lines, nothing is merged
    and the files that clash are named."""
    name = _branch_name(name)
    if _changes(root, project):
        raise ValueError('There are changes not saved as a version: save a version first, then merge.')
    result = _run(root, project, 'merge', '--no-edit', '--no-ff', '-m', f'Merged {name}', name, timeout=120, author=author)
    if result.returncode != 0:
        clashes = _run(root, project, 'diff', '--name-only', '--diff-filter=U').stdout.split()
        _run(root, project, 'merge', '--abort')
        if clashes:
            raise ValueError(f'Not merged: {name} and this branch changed the same lines in {", ".join(clashes[:8])}. Compare them and bring the change over by hand.')
        raise ValueError((result.stderr or result.stdout or 'The merge failed.').strip()[:300])
    return {**status(root, project), 'done': f'Merged {name} into this branch.'}


def history(root: Path, project, path=None, limit=60, *, checkpoints=False, skip=0) -> dict:
    """Versions newest first, across all branches, with their parents (for drawing) and the files each one changed."""
    if not tracking(root, project):
        return {'project': project, 'tracking': False, 'commits': []}
    limit = max(1, min(int(limit or 60), 300))
    hidden = set()
    if checkpoints and path:
        database = _project(root, project)[1] / 'model-checkpoints.sqlite'
        if database.exists():
            with closing(sqlite3.connect(database)) as connection:
                hidden = {row[0] for row in connection.execute('SELECT revision FROM forgotten WHERE path = ?', (_file(root, project, path),))}
    skip = max(0, int(skip or 0)) if not checkpoints else 0   # older versions, a page at a time (PG-020)
    arguments = ['log', '--topo-order', f'--max-count={limit + len(hidden)}', *([f'--skip={skip}'] if skip else []), '--name-status',
                 '--format=' + '\x1e' + FIELD.join(['%H', '%h', '%P', '%an', '%aI', '%ar', '%s', '%D'])]
    arguments.append('HEAD' if checkpoints else '--all')
    logs = []
    if path:
        relative = _file(root, project, path)
        if checkpoints:
            logs.append(_ok(_run(root, project, *arguments, '--grep=^' + _editor_tag(relative) + '$'), 'read editor checkpoints'))
        arguments += ['--', relative]
    logs.append(_ok(_run(root, project, *arguments), 'read the history'))
    commits = []
    seen = set(hidden)
    for chunk in ''.join(logs).split('\x1e'):
        lines = [line for line in chunk.splitlines() if line.strip()]
        if not lines:
            continue
        full, short, parents, author, date, ago, subject, refs = (lines[0].split(FIELD) + [''] * 8)[:8]
        if full in seen:
            continue
        seen.add(full)
        files = []
        for line in lines[1:]:
            code, *names = line.split('\t')
            if names:
                files.append({'path': names[-1], 'change': {'A': 'added', 'D': 'deleted', 'R': 'renamed'}.get(code[:1], 'modified')})
        commits.append({'hash': full, 'short': short, 'parents': parents.split(), 'author': author, 'date': date, 'ago': ago,
                        'subject': subject, 'refs': [ref.strip() for ref in refs.split(',') if ref.strip()], 'files': files,
                        'agent': author.startswith('agent') or author.startswith('Agent')})
    if len(logs) > 1 and logs[0] and logs[1]:
        order = _ok(_run(root, project, 'rev-list', '--topo-order', 'HEAD'), 'order the checkpoints').splitlines()
        rank = {rev: index for index, rev in enumerate(order)}
        commits.sort(key=lambda row: rank[row['hash']])
    return {'project': project, 'tracking': True, 'commits': commits[:limit], 'skip': skip, 'more': len(commits) >= limit}


def read(root: Path, project, path, revision=WORKING) -> str | None:
    """The text of a file at a version (or as it is on disk now). None when the file does not exist there."""
    relative = _file(root, project, path)
    if revision == EMPTY:   # before the first version: nothing
        return None
    if revision == WORKING:
        target = _project(root, project)[0] / relative
        return target.read_text(encoding='utf-8-sig') if target.is_file() else None
    result = _run(root, project, 'show', f'{_revision(revision)}:{relative}')
    return result.stdout if result.returncode == 0 else None


def _graph(root: Path, relative_to_library: str, source: str | None):
    """Objects and bindings of one MT version, keyed for comparison. A version that does not parse gives its error instead."""
    if source is None:
        return {}, {}, None
    from mtstudio.language.kg2_methods import parse_mt
    from mtstudio.language.mt_index_extract import extract
    try:
        record = parse_mt(root.resolve() / relative_to_library, root.resolve(), source=source)
        elements, bindings, _ = extract(source, record)
    except Exception as error:   # an older version may not parse with today's grammar: say so rather than fail the diff
        return {}, {}, str(error).split('\n')[0][:200]
    objects = {row['symbol_path']: row for row in elements if row['kind'] != 'ClassRoot'}
    slots = {}
    for row in bindings:
        slots.setdefault(f"{row['target_path']}.{row['target_slot']}", row['rhs'])
    return objects, slots, None


COMPARED = ('kind', 'mt_type', 'construction_name', 'value_number', 'value_text', 'unit', 'minimum', 'maximum', 'expression_text', 'display_name')


def semantic_diff(root: Path, relative_to_library: str, old: str | None, new: str | None) -> dict:
    """What changed in MT terms: objects and parameters added, removed or changed, and bindings whose expression changed."""
    old_objects, old_slots, old_error = _graph(root, relative_to_library, old)
    new_objects, new_slots, new_error = _graph(root, relative_to_library, new)

    def label(row):
        number = row.get('value_number')
        value = row.get('value_text') or row.get('expression_text') or (f"{number:g} {row.get('unit') or ''}".strip() if isinstance(number, (int, float)) else '')
        return {'symbol': row['symbol_path'], 'kind': row['kind'], 'type': row.get('construction_name') or row.get('mt_type') or '',
                'section': row.get('section') or '', 'value': value}

    changed = []
    for symbol in sorted(set(old_objects) & set(new_objects)):
        fields = [{'field': field, 'before': old_objects[symbol].get(field), 'after': new_objects[symbol].get(field)}
                  for field in COMPARED if old_objects[symbol].get(field) != new_objects[symbol].get(field)]
        if fields:
            changed.append({**label(new_objects[symbol]), 'fields': fields})
    bindings = [{'slot': slot, 'before': old_slots.get(slot), 'after': new_slots.get(slot)}
                for slot in sorted(set(old_slots) | set(new_slots)) if old_slots.get(slot) != new_slots.get(slot)]
    added = [label(new_objects[symbol]) for symbol in sorted(set(new_objects) - set(old_objects))]
    removed = [label(old_objects[symbol]) for symbol in sorted(set(old_objects) - set(new_objects))]
    parameter = lambda row: row['kind'] == 'Parameter' or row['section'] == 'configuration'
    summary = []
    for verb, rows in (('added', added), ('removed', removed), ('changed', changed)):
        if rows:
            names = ', '.join(row['symbol'].rsplit('.', 1)[-1] for row in rows[:4]) + (f' and {len(rows) - 4} more' if len(rows) > 4 else '')
            summary.append(f'{verb} {names}')
    if bindings:
        summary.append(f'{len(bindings)} binding{"s" if len(bindings) != 1 else ""} changed')
    return {'added': added, 'removed': removed, 'changed': changed, 'bindings': bindings,
            'parameters_changed': [row for row in changed if parameter(row)],
            'summary': '; '.join(summary) or 'No change to objects, parameters or bindings.',
            'errors': {key: value for key, value in (('before', old_error), ('after', new_error)) if value}}


def diff(root: Path, project, path, before='HEAD', after=WORKING) -> dict:
    """Two versions of one file, compared as text and, for MT files, as a model."""
    relative = _file(root, project, path)
    old, new = read(root, project, relative, before), read(root, project, relative, after)
    text = ''.join(difflib.unified_diff((old or '').splitlines(keepends=True), (new or '').splitlines(keepends=True),
                                        fromfile=f'{before}/{relative}', tofile=f'{after}/{relative}', n=3))
    result = {'project': project, 'path': relative, 'before': before, 'after': after, 'text': text,
              'exists': {'before': old is not None, 'after': new is not None}}
    if relative.endswith('.mt'):
        result['model'] = semantic_diff(root, f'User Library/{project}/{relative}', old, new)
    return result


def _node(text: str) -> str:
    return re.sub(r'["\[\]{}()<>|#;`]', ' ', text)[:60].strip() or ' '


def history_mermaid(root: Path, project, limit=40) -> str:
    """The history as a Mermaid flowchart: one node per version, arrows from parent to child, branch names on their tips."""
    commits = history(root, project, limit=limit)['commits']
    if not commits:
        return 'flowchart LR\n  empty["No versions yet"]'
    short = {row['hash']: row['short'] for row in commits}
    lines = ['flowchart LR']
    for row in reversed(commits):
        refs = [ref.replace('HEAD -> ', '') for ref in row['refs'] if not ref.startswith('tag:')]
        title = _node(row['subject'])
        lines.append(f'  c{row["short"]}["{row["short"]}<br/>{title}"]')
        if refs:
            lines.append(f'  c{row["short"]}:::tip')
            for ref in refs:
                lines.append(f'  r_{re.sub(r"[^A-Za-z0-9_]", "_", ref)}(["{_node(ref)}"]) -.- c{row["short"]}')
        if row['agent']:
            lines.append(f'  c{row["short"]}:::agent')
        for parent in row['parents']:
            if parent in short:
                lines.append(f'  c{short[parent]} --> c{row["short"]}')
    lines += ['  classDef tip stroke-width:3px', '  classDef agent stroke-dasharray: 4 3']
    return '\n'.join(lines)


@_one_at_a_time
def restore_source(root: Path, project, path, revision, *, forget_newer=False) -> dict:
    """Open an older model as a draft, optionally pruning its subsequent checkpoint entries."""
    text = read(root, project, path, _revision(revision))
    if text is None:
        raise ValueError('That file does not exist in that version.')
    relative = _file(root, project, path)
    if forget_newer:
        head = _ok(_run(root, project, 'rev-parse', 'HEAD'), 'read the current version')
        if _run(root, project, 'merge-base', '--is-ancestor', revision, head).returncode:
            raise ValueError('Choose a checkpoint on the current branch.')
        newer = _ok(_run(root, project, 'rev-list', '--ancestry-path', f'{revision}..{head}', '--', relative), 'find newer checkpoints').splitlines()
        newer += _ok(_run(root, project, 'rev-list', '--ancestry-path', '--grep=^' + _editor_tag(relative) + '$', f'{revision}..{head}'), 'find newer editor checkpoints').splitlines()
        database = _project(root, project)[1] / 'model-checkpoints.sqlite'
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute('CREATE TABLE IF NOT EXISTS forgotten (path TEXT, revision TEXT, PRIMARY KEY(path, revision))')
            connection.executemany('INSERT OR IGNORE INTO forgotten VALUES (?, ?)', ((relative, entry) for entry in newer))
    body = _ok(_run(root, project, 'show', '-s', '--format=%b', _revision(revision)), 'read the checkpoint')
    editor = None
    for tag, content in re.findall(r'^(MT-Editor-Path: [a-f0-9]{64})\nMT-Editor-Data: ([A-Za-z0-9+/=]+)$', body, re.M):
        if tag == _editor_tag(relative):
            editor = json.loads(zlib.decompress(base64.b64decode(content)))
            text = editor['source']
    return {'project': project, 'path': relative, 'revision': revision, 'source': text, 'editor': editor}
