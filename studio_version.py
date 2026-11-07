"""Release identity shared by the backend and the release command (stdlib only)."""
from __future__ import annotations

import json
import re
from pathlib import Path

VERSION_PATTERN = re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-experiment\.([1-9][0-9]*))?\Z')


def parse_version(value):
    """Project SemVer policy: X.Y.Z or X.Y.Z-experiment.N (N starts at 1)."""
    match = VERSION_PATTERN.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ValueError('Version must be X.Y.Z or X.Y.Z-experiment.N without leading zeroes')
    major, minor, patch, experiment = match.groups()
    return tuple(map(int, (major, minor, patch))), int(experiment) if experiment else None


def version_order(value):
    core, experiment = parse_version(value)
    return (*core, int(experiment is None), experiment or 0)


def read_version(root):
    value = (Path(root) / 'VERSION').read_text(encoding='utf-8').strip()
    parse_version(value)
    return value


def git_identity(root):
    """Read ordinary/linked worktree metadata without requiring Git on PATH."""
    marker = Path(root) / '.git'
    try:
        if marker.is_file():
            prefix, separator, location = marker.read_text().strip().partition(':')
            if prefix != 'gitdir' or not separator:
                return None, None
            git_dir = (Path(root) / location.strip()).resolve()
        else:
            git_dir = marker
        head = (git_dir / 'HEAD').read_text().strip()
        if not head.startswith('ref: '):
            return None, head if re.fullmatch(r'[0-9a-f]{40,64}', head) else None
        reference = head.removeprefix('ref: ')
        if '..' in Path(reference).parts or not reference.startswith('refs/'):
            return None, None
        branch = reference.removeprefix('refs/heads/')
        common = git_dir
        if (git_dir / 'commondir').is_file():
            common = (git_dir / (git_dir / 'commondir').read_text().strip()).resolve()
        for directory in [git_dir, common]:
            path = directory / reference
            if path.is_file():
                commit = path.read_text().strip()
                return branch, commit if re.fullmatch(r'[0-9a-f]{40,64}', commit) else None
        packed = common / 'packed-refs'
        for line in packed.read_text().splitlines() if packed.is_file() else []:
            if line and not line.startswith(('#', '^')):
                commit, name = line.split(' ', 1)
                if name == reference:
                    return branch, commit
        return branch, None
    except (OSError, ValueError):
        return None, None


def check_channel(value, branch):
    _, experiment = parse_version(value)
    if branch == 'main' and experiment is not None:
        raise ValueError('main requires a version without -experiment.N')
    if branch and branch.endswith('-Experiment-Branch') and experiment is None:
        raise ValueError('Experimental branches require -experiment.N')


def application_version(root):
    value = read_version(root)
    branch, commit = git_identity(root)
    return {'version': value, 'channel': 'experimental' if parse_version(value)[1] is not None else 'main',
            'branch': branch, 'commit': commit[:7] if commit else None}


def check_version_files(root, branch=None, tag=None):
    root = Path(root)
    value = read_version(root)
    package = json.loads((root / 'ui/package.json').read_text())
    lock = json.loads((root / 'ui/package-lock.json').read_text())
    if any(v != value for v in (package.get('version'), lock.get('version'), lock.get('packages', {}).get('', {}).get('version'))):
        raise ValueError('VERSION, ui/package.json and ui/package-lock.json are out of sync; run release_version.py set')
    check_channel(value, branch if branch is not None else git_identity(root)[0])
    if tag and tag != f'v{value}':
        raise ValueError(f'Release tag {tag} does not match VERSION ({value})')
    return value
