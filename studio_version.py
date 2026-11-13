"""Release identity shared by the backend and the release command (stdlib only)."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

VERSION_PATTERN = re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-experiment\.([1-9][0-9]*))?\Z')
CHANGELOG_HEADING = re.compile(r'## \[(?P<version>[^\]]+)\](?: [—-] (?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2}))?')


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


def release_history(root):
    """Read the bundled application changelog for both channels."""
    entries = {}
    current = None
    for line in (Path(root) / 'CHANGELOG.md').read_text(encoding='utf-8').splitlines():
        if line.startswith('## '):
            heading = CHANGELOG_HEADING.fullmatch(line)
            if not heading:
                raise ValueError(f'Invalid changelog heading: {line}')
            version, published = heading['version'], heading['date']
            if version in entries:
                raise ValueError(f'Duplicate changelog entry for {version}')
            channel = 'unreleased'
            if version == 'Unreleased':
                if published:
                    raise ValueError('The Unreleased changelog entry must not have a date')
            else:
                channel = 'experimental' if parse_version(version)[1] is not None else 'main'
                if not published:
                    raise ValueError(f'Add a release date to the changelog entry for {version}')
                date.fromisoformat(published)
            current = entries[version] = {'version': version, 'channel': channel, 'date': published, 'changes': []}
        elif current is not None and line.startswith('- '):
            current['changes'].append(line[2:].strip())
        elif current is not None and current['changes'] and line.startswith('  ') and line.strip():
            current['changes'][-1] += ' ' + line.strip()
        elif current is not None and line.strip():
            raise ValueError('Use bulleted application changes under each changelog heading')

    released = [entry for entry in entries.values() if entry['channel'] != 'unreleased']
    if any(not entry['changes'] or not all(entry['changes']) for entry in released):
        raise ValueError('Every released version needs a changelog entry with at least one change')
    released.sort(key=lambda entry: version_order(entry['version']), reverse=True)
    unreleased = entries.get('Unreleased')
    return [unreleased, *released] if unreleased and unreleased['changes'] else released


def check_release_notes(root, version):
    if not (Path(root) / 'CHANGELOG.md').is_file() or not any(entry['version'] == version for entry in release_history(root)):
        raise ValueError(f'Add a dated changelog entry for {version} before tagging the release')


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
    if tag:
        check_release_notes(root, value)
    return value
