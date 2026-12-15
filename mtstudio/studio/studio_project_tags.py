"""A project's purpose tag (product, benchmark, demo, study, tool, scratch), kept in the project's own folder as `project.json` so it
travels with the project (copy, Versions, git) instead of living in one browser."""
from __future__ import annotations

import json
import re
from pathlib import Path

TAGS = ('product', 'benchmark', 'demo', 'study', 'tool', 'scratch')   # study: finished showcase work, with its runs saved in Studies/
LISTED = (*TAGS, 'draft')   # draft: a new file with no project yet (studio_drafts.py), set by making or moving one, not picked from the list
FILE = 'project.json'


def _folder(root: Path, project: str) -> Path:
    if not re.fullmatch(r'[^/\:*?"<>|.][^/\:*?"<>|]*', str(project or '')):
        raise ValueError('Give a project name')
    folder = (root.resolve() / 'User Library' / project)
    if not folder.is_dir():
        raise ValueError(f"No project named '{project}'")
    return folder


def _read(folder: Path) -> dict:
    try:
        data = json.loads((folder / FILE).read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def project_tags(root: Path) -> dict[str, str]:
    user = root.resolve() / 'User Library'
    if not user.is_dir():
        return {}
    found = {}
    for folder in sorted(path for path in user.iterdir() if path.is_dir()):
        tag = _read(folder).get('tag')
        if tag in LISTED:
            found[folder.name] = tag
    return found


def set_tag(root: Path, payload: dict) -> dict:
    """Tag one project; an empty tag removes the choice, so the guess from its name applies again."""
    folder, tag = _folder(root, payload.get('project')), payload.get('tag') or None
    if tag is not None and tag not in TAGS:
        raise ValueError(f"A tag is one of {', '.join(TAGS)}")
    data = _read(folder)
    if tag is None:
        data.pop('tag', None)
    else:
        data['tag'] = tag
    path = folder / FILE
    if data:
        path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    elif path.exists():
        path.unlink()
    return {'project': folder.name, 'tag': tag, 'tags': project_tags(root)}
