"""Where a new model should go, and what to call it, worked out from what is on disk now (not from a list the page loaded earlier).

A new model goes in the project that was chosen; with none chosen it is a draft (studio_drafts.py): Untitled, Untitled2, ... (blank_files.py). A name is free when no
file or folder of that name is there (Windows ignores case, so neither do we) and no standard-library class has it."""
from __future__ import annotations

from pathlib import Path
from mtstudio.language.path_scope import mt_files

PINNED = 'NewModel'      # the project every new model went in before drafts: its files keep their names
STEM = 'NewModel'


def _taken_names(root: Path, project: str | None, stem: str = STEM) -> set[str]:
    base = Path(root) / 'User Library'
    if project:
        folder = base / project
        return {path.stem.lower() for path in mt_files(folder)} if folder.is_dir() else set()
    taken = {path.name.lower() for path in base.iterdir()} if base.is_dir() else set()   # a new project is a folder of its own
    if (base / PINNED).is_dir():
        taken |= {path.stem.lower() for path in mt_files((base / PINNED))}
    versions = Path(root).resolve().parent / 'output' / 'versions'      # a name used before has its history there: not for a new file
    return taken | ({path.stem.lower() for path in versions.glob(f'{stem}*.git')} if versions.is_dir() else set())


def _standard_names(root: Path) -> set[str]:
    from mtstudio.studio.studio_naming import standard_names
    return {name.lower() for name in standard_names(root)}


def suggest_new_model(root: Path, project: str | None = None, new_project: bool = False) -> dict:
    """{'project': existing project to put the file in, or None for a project of its own, 'draft': that one is a draft, 'name': a free class name,
    'file': name + '.mt', 'places': the project's folder for each kind of file (project_places.py)}. With `project` given the file goes there; with `new_project` it gets a project of its own; with neither, it is a draft."""
    from mtstudio.studio.project_places import new_file_places
    root = Path(root)
    if new_project:
        project = None
    from mtstudio.studio.blank_files import reserved, target
    if reserved(project):      # named from a blank draft: the file goes where that draft goes
        project = target(root, project) or None
        new_project = not project
    from mtstudio.studio.blank_files import STEM as UNTITLED
    stem = STEM if project or new_project else UNTITLED      # a draft's name is one git leaves out
    taken = _taken_names(root, project, stem) | _standard_names(root)
    number = 1
    while True:
        name = stem if number == 1 else f'{stem}{number}'
        if name.lower() not in taken:
            return {'project': project, 'draft': not project and not new_project, 'name': name, 'file': f'{name}.mt', 'places': new_file_places(root, project)}
        number += 1


# The text a new model started with before File > New MT file offered starters (ui/starters/*.mt, generated into ui/src/newFileStarters.js):
# used only when that folder is missing. test_new_model_discard checks the server reads the same starters the app writes.
STARTER = '''MT {name} {{
  descriptor {{ usage Template; }}
  about {{ summary "A new model: one point at the origin. Sketch or build from the Origin section of the Browser."; }}
  outputs {{
    output Point origin source steps.origin.point;
  }}
  parameters {{ }}
  steps {{
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
  }}
}}'''


STARTERS_FOLDER = Path(__file__).resolve().parents[2] / 'ui' / 'starters'   # File > New MT file's starting points (tools/build_new_file_starters.py)


def starter_sources(name: str) -> list[str]:
    """Every text a new model can start with, named `name` as the dialog names it (App.jsx headerFor): the Part starter first, then the
    others of ui/starters; STARTER alone when that folder is not there."""
    import re
    files = sorted(STARTERS_FOLDER.glob('*.mt'), key=lambda path: (path.stem != 'part', path.stem)) if STARTERS_FOLDER.is_dir() else []
    texts = [re.sub(r'^MT\s+[A-Za-z_]\w*', f'MT {name}', path.read_text(encoding='utf-8').replace('\r\n', '\n').rstrip('\n'), count=1) for path in files]
    return texts or [STARTER.format(name=name)]


def starter_source(name: str) -> str:
    """The text the dialog offers first (the Part starter), named `name`."""
    return starter_sources(name)[0]


def _same_text(a: str, b: str) -> bool:
    clean = lambda text: '\n'.join(line.rstrip() for line in text.replace('\r\n', '\n').strip().split('\n'))
    return clean(a) == clean(b)


def _tracked_in_git(root: Path, relative: str) -> bool | None:
    """True or False when git answers; None when it cannot be asked (then nothing is deleted)."""
    import subprocess
    try:
        result = subprocess.run(['git', '-C', str(root), 'ls-files', '--', relative], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return False if 'not a git repository' in (result.stderr or '').lower() else None
    return bool(result.stdout.strip())


def _used_elsewhere(root: Path, name: str, own: Path) -> str | None:
    import re
    pattern = re.compile(r'\b' + re.escape(name) + r'\b')
    for path in mt_files((Path(root) / 'User Library')):
        if path.resolve() == own.resolve():
            continue
        try:
            text = re.sub(r'^\s*MT\s+\w+(?:\s+extends\s+[A-Za-z_][\w.]*)?\s*\{', '', path.read_text(encoding='utf-8', errors='ignore'), count=1)   # a file declaring a class of the same name does not use this one
            if pattern.search(text):
                return path.relative_to(root).as_posix()
        except OSError:
            continue
    return None


STARTING_SECONDS = 120      # a run changed this recently counts as working: it may not have its worker yet


def _being_built(root: Path, relative: str) -> bool:
    """Is an agent run still working on this file? A live build's steps are in the browser's draft, so the file on disk stays the starter.
    A run left `running` by a Studio that has since restarted works on nothing: it must not keep the file from being renamed for ever."""
    from datetime import datetime, timezone
    from mtstudio.harness import runs
    from mtstudio.studio.open_files import _key
    project = Path(relative).parts[1]
    for row in runs.listing(root, project):
        if row.get('status') not in runs.WORKING or _key(row.get('source_path') or '') != _key(relative):
            continue
        run = runs.read(root, project, row['id'])
        try:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(run['updated'])).total_seconds()
        except (KeyError, TypeError, ValueError):
            age = 0
        if age < STARTING_SECONDS or runs._alive(run):
            return True
    return False


def discard_untouched(root: Path, relative: str, page: str = '') -> dict:
    """Delete a new model that was never used: in a User Library project or a folder of it (where New file puts parts; NewModel or any other), still exactly the
    starter text for its name, not in git, not used by another model, not open in another Studio page (`page` is the one asking) and not being built by an agent.
    Anything else is kept. Returns {'deleted': bool, 'reason': why it was kept or removed}."""
    import time
    from mtstudio.studio.blank_files import opened_since
    from mtstudio.studio.project_places import is_part_place
    from mtstudio.studio.studio_source_editing import SOURCE_LOCK
    asked, root = time.perf_counter(), Path(root)
    relative = str(relative or '').replace('\\', '/')
    parts = relative.split('/')
    in_project = len(parts) == 3 or len(parts) > 3 and is_part_place(parts[2:-1])
    if not in_project or parts[0] != 'User Library' or parts[1] in ('', '.', '..') or not parts[-1].endswith('.mt'):
        return {'deleted': False, 'reason': 'not a new model (only files in a User Library project or its part folders are removed)'}
    path = root / relative
    if not path.is_file():
        return {'deleted': False, 'reason': 'no such file'}
    name = path.stem
    try:
        text = path.read_text(encoding='utf-8')
    except OSError as error:
        return {'deleted': False, 'reason': f'could not read it: {error}'}
    if not any(_same_text(text, starter) for starter in starter_sources(name)):
        return {'deleted': False, 'reason': 'it has been changed'}
    tracked = _tracked_in_git(root, relative)
    if tracked is None:
        return {'deleted': False, 'reason': 'git could not be asked whether the file is tracked'}
    if tracked:
        return {'deleted': False, 'reason': 'it is tracked in git'}
    user = _used_elsewhere(root, name, path)
    if user:
        return {'deleted': False, 'reason': f'{user} uses it'}
    from mtstudio.studio.open_files import open_elsewhere
    if open_elsewhere(relative, page):
        return {'deleted': False, 'reason': 'it is open in another window'}
    if _being_built(Path(root), relative):
        return {'deleted': False, 'reason': 'a build is working on it'}
    from mtstudio.studio.studio_drafts import clear_empty, holds_more, is_draft
    project = Path(relative).parts[1]
    if is_draft(root, project) and holds_more(root, project, path.resolve()):
        return {'deleted': False, 'reason': 'it has drawings or builds'}
    with SOURCE_LOCK:      # the file and its folder go in one step: New, pressed at that moment, must not find half of it
        if opened_since(relative, asked) or not path.is_file() or path.read_text(encoding='utf-8') != text:
            return {'deleted': False, 'reason': 'it was opened or changed again'}
        path.unlink()
        folder = clear_empty(Path(root), Path(relative).parts[1])
    return {'deleted': True, 'folder': folder, 'reason': 'it was still the empty starter model'}
