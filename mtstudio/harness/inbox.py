"""What needs the person now, across every project (LD-006): proposals and plans waiting for a decision, runs that failed lately, reports
agents drafted, and automations that failed today. One row each, newest first, with where to open it. A person may dismiss a row; the
dismissed ids are kept outside the library (output/agentic/inbox-dismissed.json) and a row comes back only if its state changes."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

FAILED_DAYS = 7          # a failed run stays in the inbox this long
AUTOMATION_HOURS = 24    # an automation that failed, this long
LIMIT = 200


def _dismissed_path(root) -> Path:
    return Path(root).resolve().parent / 'output' / 'agentic' / 'inbox-dismissed.json'


def _dismissed(root) -> set:
    try:
        return set(json.loads(_dismissed_path(root).read_text(encoding='utf-8')))
    except (OSError, ValueError, TypeError):
        return set()


def _parse(stamp) -> datetime | None:
    try:
        at = datetime.fromisoformat(str(stamp))
        return at if at.tzinfo else at.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _projects(root) -> list[str]:
    library = Path(root).resolve() / 'User Library'
    return sorted(path.name for path in library.iterdir() if path.is_dir() and (path / 'harness').is_dir()) if library.is_dir() else []


def items(root, now: datetime | None = None) -> dict:
    """{items: [{id, kind, project, title, detail, at, open: {page, project, run?}}], count}"""
    from mtstudio.harness import automations, runs
    now = now or datetime.now(timezone.utc)
    gone, rows = _dismissed(root), []
    for project in _projects(root):
        try:
            listed = runs.listing(root, project)
        except (OSError, ValueError):
            listed = []
        for run in listed:
            status, at = run.get('status'), run.get('updated') or run.get('created')
            if status in ('proposed', 'planned', 'waiting') and not run.get('undone'):
                kind = {'proposed': 'proposal', 'planned': 'plan', 'waiting': 'question'}[status]
            elif status == 'failed' and (_parse(at) or now) > now - timedelta(days=FAILED_DAYS) and run.get('kind') not in ('helper',):
                kind = 'failed'
            else:
                continue
            rows.append({'id': f'run:{project}:{run["id"]}:{status}', 'kind': kind, 'project': project, 'title': str(run.get('task') or '')[:160],
                         'detail': str(run.get('message') or '')[:200], 'at': at, 'open': {'page': 'proposals', 'project': project, 'run': run['id']}})
        for entry in automations.log(root, project)[:50]:
            at = _parse(entry.get('at'))
            if entry.get('ok') is False and entry.get('overall') != 'skipped' and at and at > now - timedelta(hours=AUTOMATION_HOURS):
                rows.append({'id': f'auto:{project}:{entry.get("what")}:{entry.get("at")}', 'kind': 'automation', 'project': project,
                             'title': f'{entry.get("name") or entry.get("what")} failed', 'detail': str(entry.get('summary') or '')[:200], 'at': entry.get('at'),
                             'open': {'page': 'automations', 'project': project}})
    try:
        from mtstudio.studio import studio_feedback
        for report in studio_feedback.listing(root, status='open')['reports']:
            if str(report.get('reporter') or '').lower().startswith('agent') or report.get('kind') == 'tool':
                rows.append({'id': f'report:{report["id"]}', 'kind': 'report', 'project': '', 'title': str(report.get('title') or '')[:160],
                             'detail': 'drafted by an agent', 'at': report.get('created'), 'open': {'page': 'feedback', 'report': report['id']}})
    except (OSError, ValueError):
        pass
    rows = [row for row in rows if row['id'] not in gone]
    rows.sort(key=lambda row: str(row.get('at') or ''), reverse=True)
    return {'items': rows[:LIMIT], 'count': len(rows)}


def dismiss(root, ident: str) -> dict:
    if not isinstance(ident, str) or not ident or len(ident) > 400:
        raise ValueError('Say which row to dismiss.')
    gone = _dismissed(root) | {ident}
    path = _dismissed_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(sorted(gone)[-2000:]), encoding='utf-8')
    os.replace(temporary, path)
    return items(root)
