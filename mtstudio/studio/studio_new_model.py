"""Where a new model should go, and what to call it, worked out from what is on disk now (not from a list the page loaded earlier).

New models start in the NewModel project when it exists (NewModel.mt, NewModel2.mt, ...); otherwise the first one creates a project of that name. A name is free when no
file or folder of that name is there (Windows ignores case, so neither do we) and no standard-library class has it."""
from __future__ import annotations

from pathlib import Path

PINNED = 'NewModel'
STEM = 'NewModel'


def _taken_names(root: Path, project: str | None) -> set[str]:
    base = Path(root) / 'User Library'
    if project:
        folder = base / project
        return {path.stem.lower() for path in folder.rglob('*.mt')} if folder.is_dir() else set()
    return {path.name.lower() for path in base.iterdir()} if base.is_dir() else set()   # a new project is a folder of its own


def _standard_names(root: Path) -> set[str]:
    from mtstudio.studio.studio_naming import standard_names
    return {name.lower() for name in standard_names(root)}


def suggest_new_model(root: Path, project: str | None = None, new_project: bool = False) -> dict:
    """{'project': existing project to put the file in, or None for a new project of its own, 'name': a free class name, 'file': name + '.mt'}.
    With `project` given the file goes there; with `new_project` it gets a project of its own; with neither, NewModel is used when it exists."""
    root = Path(root)
    if not new_project and not project and (root / 'User Library' / PINNED).is_dir():
        project = PINNED
    if new_project:
        project = None
    taken = _taken_names(root, project) | _standard_names(root)
    number = 1
    while True:
        name = STEM if number == 1 else f'{STEM}{number}'
        if name.lower() not in taken:
            return {'project': project, 'name': name, 'file': f'{name}.mt'}
        number += 1


# The text a new model started with before File > New MT file offered starters (ui/starters/*.mt, generated into ui/src/newFileStarters.js):
# used only when that folder is missing. test_new_model_discard checks the server reads the same starters the app writes.
STARTER = '''MT {name} {{
  descriptor {{ usage Template; }}
  naturalLanguage {{ summary "A new model: one point at the origin. Sketch or build from the Origin section of the Browser."; }}
  methodSignature {{
    output Point origin source algorithm.origin.point;
  }}
  configuration {{ }}
  algorithm {{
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
    for path in (Path(root) / 'User Library').rglob('*.mt'):
        if path.resolve() == own.resolve():
            continue
        try:
            text = re.sub(r'^\s*MT\s+\w+(?:\s+extends\s+[A-Za-z_][\w.]*)?\s*\{', '', path.read_text(encoding='utf-8', errors='ignore'), count=1)   # a file declaring a class of the same name does not use this one
            if pattern.search(text):
                return path.relative_to(root).as_posix()
        except OSError:
            continue
    return None


def discard_untouched(root: Path, relative: str) -> dict:
    """Delete a new model that was never used: in a User Library project or its library/ folder (where New file puts parts; NewModel or any other), still exactly the
    starter text for its name, not in git and not used by another model. Anything else is kept. Returns {'deleted': bool, 'reason': why it was kept or removed}."""
    root = Path(root)
    relative = str(relative or '').replace('\\', '/')
    parts = relative.split('/')
    in_project = len(parts) == 3 or (len(parts) == 4 and parts[2] == 'library')
    if not in_project or parts[0] != 'User Library' or parts[1] in ('', '.', '..') or not parts[-1].endswith('.mt'):
        return {'deleted': False, 'reason': 'not a new model (only files in a User Library project or its library folder are removed)'}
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
    path.unlink()
    return {'deleted': True, 'reason': 'it was still the empty starter model'}
