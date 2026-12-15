"""Rewind across saves: a Chat change that was saved since can no longer be taken back in the draft (/undo, Go back to here), so its
card offers the version of the file saved just before the change instead.

The card records, when the change is applied, the file's newest version then (`version`) and the time (`applied_at`). `before_change`
finds that version (or, without an id, the newest version of the file saved at or before `applied_at`), checks that the file was saved
since, and says in MT terms what restoring it would undo (studio_versions.semantic_diff). With `confirm`, the version's text comes back
as a draft for the editor (studio_versions.restore_source): the saved file is never written here; the person saves.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from mtstudio.studio import studio_versions as versions

FIELD = versions.FIELD


def _when(value) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        moment = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _file_versions(root: Path, project, relative: str) -> list[dict]:
    """The versions of one file on the current branch, newest first: {hash, short, date, ago, subject}."""
    output = versions._run(root, project, 'log', '--topo-order', '--format=' + FIELD.join(['%H', '%h', '%cI', '%cr', '%s']), 'HEAD', '--', relative)
    if output.returncode:   # a history with no versions yet
        return []
    rows = []
    for line in output.stdout.splitlines():
        full, short, date, ago, subject = (line.split(FIELD) + [''] * 5)[:5]
        if full:
            rows.append({'hash': full, 'short': short, 'date': date, 'ago': ago, 'subject': subject})
    return rows


def before_change(root: Path, project, path, *, version=None, applied_at=None, confirm=False) -> dict:
    """The version saved just before a Chat change, what restoring it would undo, and (with confirm) its text as a new draft.

    {'found': False, 'reason': 'no-history' | 'no-version' | 'not-saved', 'message'} when there is nothing to restore."""
    root = Path(root)
    relative = versions._file(root, project, path)
    if not versions.tracking(root, project):
        return {'found': False, 'reason': 'no-history', 'project': project, 'path': relative,
                'message': f'{project} keeps no version history, so there is no saved version from before this change. Start one on Versions to rewind across saves later.'}
    rows = _file_versions(root, project, relative)
    index = None
    if version:
        wanted = versions._revision(str(version))
        index = next((i for i, row in enumerate(rows) if row['hash'].startswith(wanted)), None)
    if index is None and (moment := _when(applied_at)):
        index = next((i for i, row in enumerate(rows) if (_when(row['date']) or moment) <= moment), None)
    if index is None:
        return {'found': False, 'reason': 'no-version', 'project': project, 'path': relative,
                'message': f'No version of {relative} was saved before this change, so there is none to restore.'}
    chosen, newer = rows[index], rows[:index]
    saved = versions.read(root, project, relative, versions.WORKING)
    old = versions.read(root, project, relative, chosen['hash'])
    if not newer and versions_same(saved, old):
        return {'found': False, 'reason': 'not-saved', 'project': project, 'path': relative, 'version': chosen['short'],
                'message': 'The change was not saved since, so the saved file is still as it was before it. Use Go back to here or /undo on the draft.'}
    model = versions.semantic_diff(root, f'User Library/{project}/{relative}', saved, old) if relative.endswith('.mt') else None
    named = _checkpoint_name(root, project, relative, rows, index)   # a /checkpoint taken while the file was this version names it
    result = {'found': True, 'project': project, 'path': relative, 'version': chosen['short'], 'hash': chosen['hash'],
              'subject': named or chosen['subject'], 'checkpoint': named, 'ago': chosen['ago'], 'date': chosen['date'], 'saved_since': len(newer), 'model': model,
              'undoes': _undoes(model)}
    if confirm:
        restored = versions.restore_source(root, project, relative, chosen['hash'])
        result.update(source=restored['source'], editor=restored['editor'], restored=True)
    return result


def _checkpoint_name(root: Path, project, relative: str, rows: list[dict], index: int) -> str:
    """The message of the newest named checkpoint of this file (/checkpoint, the Checkpoint dialog: tagged commits that need not change
    the file) made while the file was rows[index], that is after it and before the next version that changed the file. '' for none."""
    end = rows[index - 1]['hash'] if index else 'HEAD'
    output = versions._run(root, project, 'log', '--format=' + FIELD.join(['%H', '%s']), '--grep=^' + versions._editor_tag(relative) + '$',
                           f"{rows[index]['hash']}..{end}")
    if output.returncode:
        return ''
    for line in output.stdout.splitlines():
        full, subject = (line.split(FIELD) + [''])[:2]
        if full and full != end:   # the next version changed the file: it is not of this one
            return subject
    return ''


def versions_same(a, b) -> bool:
    return (a or '').replace('\r\n', '\n').strip() == (b or '').replace('\r\n', '\n').strip()


def _undoes(model) -> list[str]:
    """What restoring undoes, line by line: the semantic diff read from the saved file to the older version."""
    if not model:
        return []
    short = lambda row: row['symbol'].rsplit('.', 1)[-1]
    lines = [f'brings back {short(row)}' for row in model['added']] + [f'removes {short(row)}' for row in model['removed']]
    for row in model['changed']:
        fields = ', '.join(f"{field['field']} {field['after']}" for field in row['fields'][:2] if field['after'] is not None)
        lines.append(f'sets {short(row)} back' + (f' ({fields})' if fields else ''))
    if model['bindings']:
        lines.append(f"{len(model['bindings'])} binding{'s' if len(model['bindings']) != 1 else ''} as before")
    return lines[:8] + ([f'and {len(lines) - 8} more'] if len(lines) > 8 else [])
