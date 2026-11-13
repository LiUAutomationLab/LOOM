"""Set/check a release version and create an immutable annotated Git tag."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from studio_version import (
    check_channel, check_release_notes, check_version_files, git_identity,
    parse_version, read_version, release_history, version_order,
)

ROOT = Path(__file__).resolve().parent


def git(root, *arguments):
    # Bundled Python installations may include a working Git beside the runtime.
    bundled = Path(sys.base_prefix).parent / 'bin/fallback/git'
    executable = os.environ.get('LOOM_GIT') or (str(bundled) if bundled.is_file() else shutil.which('git'))
    if not executable:
        raise ValueError('Git is unavailable. Install Git or set LOOM_GIT to its executable.')
    result = subprocess.run([executable, *arguments], cwd=root, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or 'Git command failed')
    return result.stdout.strip()


def set_version(root, value):
    root = Path(root)
    parse_version(value)
    check_channel(value, git_identity(root)[0])
    package_path, lock_path = root / 'ui/package.json', root / 'ui/package-lock.json'
    package = json.loads(package_path.read_text())
    lock = json.loads(lock_path.read_text())
    previous = read_version(root) if (root / 'VERSION').exists() else package['version']
    if version_order(value) < version_order(previous):
        raise ValueError(f'A release version cannot go backwards from {previous} to {value}')
    if '' not in lock.get('packages', {}):
        raise ValueError('Expected a package-lock with root package metadata')
    package['version'] = lock['version'] = lock['packages']['']['version'] = value
    # Parse and validate all inputs before writing; dependency versions stay intact.
    package_path.write_text(json.dumps(package, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    lock_path.write_text(json.dumps(lock, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    (root / 'VERSION').write_text(value + '\n', encoding='utf-8')
    return check_version_files(root)


def tag_version(root, message=None):
    value = check_version_files(root)
    branch = git_identity(root)[0]
    if branch != 'main' and not (branch and branch.endswith('-Experiment-Branch')):
        raise ValueError('Create release tags on main or a named -Experiment-Branch')
    if git(root, 'status', '--porcelain', '--untracked-files=no'):
        raise ValueError('Commit tracked changes before tagging a release')
    tag = 'v' + value
    if git(root, 'tag', '--list', tag):
        raise ValueError(f'{tag} already exists; released versions cannot be overwritten')
    check_release_notes(root, value)
    try:
        git(root, 'cat-file', '-e', 'HEAD:CHANGELOG.md')
    except ValueError as exc:
        raise ValueError('Commit CHANGELOG.md before tagging a release') from exc
    git(root, 'tag', '-a', tag, '-m', message or f'LOOM {tag} ({branch})')
    return tag


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('check')
    update = commands.add_parser('set')
    update.add_argument('version')
    tag = commands.add_parser('tag')
    tag.add_argument('--message')
    args = parser.parse_args()
    try:
        if args.command == 'set':
            print(set_version(args.root, args.version))
        elif args.command == 'tag':
            print(tag_version(args.root, args.message))
        else:
            branch = os.environ.get('CI_COMMIT_BRANCH') or os.environ.get('CI_MERGE_REQUEST_SOURCE_BRANCH_NAME')
            if not os.environ.get('CI_COMMIT_TAG'):
                release_history(args.root)
            print(check_version_files(args.root, branch=branch, tag=os.environ.get('CI_COMMIT_TAG')))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
