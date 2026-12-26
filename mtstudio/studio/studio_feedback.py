"""Feedback: bug reports, ideas and unanswered help questions, kept as small JSON files that are easy to share.

Everything lives in `output/feedback/` beside the library and never leaves the computer unless the person sends it:

    reports/<id>.json   one report, the full record (what the help bot and the digest read)
    reports/<id>.md     the same report, readable by anyone
    signals.json        opt-in counts of errors seen (no steps, no model text), for spotting what goes wrong most
    config.json         where reports are shared to, and whether that happens automatically
    DIGEST.md           the improver's ranked summary, rewritten on request

Sharing has three destinations, so it works without accounts or tokens inside the app:
- a folder (a OneDrive, Teams or network folder that syncs by itself): each report is copied there as JSON and Markdown;
- a webhook (an https address that accepts a JSON POST: a form backend, Teams/Slack workflow, Google Apps Script…);
- a bundle: one JSON file with every report, downloaded and passed on by hand, and imported on the receiving side.
"""
from __future__ import annotations

import json
import re
import shutil
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

KINDS = {'bug': 'Bug', 'idea': 'Idea', 'gap': 'Unanswered question', 'question': 'Question', 'tool': 'Missing tool'}
# A missing tool (2026-12-13): something a design needed and no tool of the agents does. Agentic > Skills lists the open ones beside Describe a skill.
STATUSES = {'open', 'resolved', 'wontfix'}
MAX_TEXT, MAX_STEPS, MAX_TRAIL, MAX_SOURCE = 4000, 30, 60, 200_000
MAX_SHOT = 450_000   # a small JPEG data URL (the 3D view as it looked when Report was clicked), well under the request body limit
SHOT = re.compile(r'^data:image/(?:png|jpeg);base64,[A-Za-z0-9+/=]+$')
ID = re.compile(r'[0-9]{8}-[0-9a-f]{8}')
BUNDLE_FORMAT = 'mt-studio-feedback/1'


def folder(root: Path) -> Path:
    path = root.resolve().parent / 'output' / 'feedback'
    (path / 'reports').mkdir(parents=True, exist_ok=True)
    return path


def scrub(text) -> str:
    """Remove what identifies the computer or a person: home folders, absolute paths, email addresses, tokens."""
    text = str(text or '')
    text = re.sub(r'[A-Za-z]:\\Users\\[^\\\s"\']+', r'<home>', text)
    text = re.sub(r'/(?:home|Users)/[^/\s"\']+', '<home>', text)
    text = re.sub(r'[A-Za-z]:[\\/][^\s"\'<>|]+', '<path>', text)          # any other drive path: D:\Projects\x.mt
    text = re.sub(r'\\\\[\w.$-]+\\[^\s"\'<>|]+', '<path>', text)           # a network share: \\server\share\x
    text = re.sub(r'(?<![\w.:])/(?:usr|opt|var|etc|tmp|mnt|srv|root|private|Volumes|Applications)/[^\s"\'<>|]+', '<path>', text)
    text = re.sub(r'[\w.+-]+@[\w-]+\.[\w.-]+', '<email>', text)
    text = re.sub(r'(https?://)[^/@\s]+@', r'\1', text)
    text = re.sub(r'\b(?:glpat|ghp|sk|xox[abp])-[A-Za-z0-9_-]{10,}', '<token>', text)
    return text


def _clip(value, size=MAX_TEXT) -> str:
    return scrub(' '.join(str(value or '').split()) if size <= 300 else str(value or '').strip())[:size]


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def fingerprint(text) -> str:
    """The same problem in different words or with different numbers, names and paths gets the same key."""
    text = str(text or '').lower().split('\n')[0]
    text = re.sub(r'(["\']).*?\1', '…', text)
    text = re.sub(r'<[^>]+>|[a-z]:\\\S+|/\S+/\S+', '…', text)
    text = re.sub(r'\b[0-9a-f]{6,}\b|\d+(\.\d+)?', '#', text)
    text = re.sub(r'[^a-z#… ]+', ' ', text)
    return ' '.join(text.split()[:14]) or 'unknown'


def _markdown(report: dict) -> str:
    lines = [f"# {KINDS.get(report['kind'], 'Report')}: {report['title']}", '',
             f"- **Id:** {report['id']}", f"- **When:** {report['created']}", f"- **Status:** {report['status']}",
             f"- **Where:** {report['context'].get('workspace') or '-'} / {report['context'].get('view') or '-'} / {report['context'].get('file') or 'no file'}",
             f"- **Version:** {report['context'].get('commit') or '-'}"]
    if report['context'].get('picked'):
        made = report['context'].get('made_by')
        lines.append(f"- **Picked:** {report['context']['picked']}{f' (made by {made})' if made else ''}")
    if report.get('same_as'):
        lines.append(f"- **Same as:** {report['same_as']}")
    if report.get('reporter'):
        lines.append(f"- **Reporter:** {report['reporter']}")
    if report.get('screenshot'):
        lines += ['', f"![the 3D view when this was reported]({report['screenshot']})"]
    tool = report['kind'] == 'tool'
    for key, title in (('description', 'What was needed' if tool else 'What happened'), ('expected', 'What the tool should give' if tool else 'Expected'), ('actual', 'Actually')):
        if report.get(key):
            lines += ['', f'## {title}', '', report[key]]
    if report.get('steps'):
        lines += ['', '## Done without it' if tool else '## Steps', ''] + [f'{index}. {step}' for index, step in enumerate(report['steps'], 1)]
    if report.get('errors'):
        lines += ['', '## Errors', ''] + [f'- `{error}`' for error in report['errors']]
    if report.get('trail'):
        lines += ['', '## Recent actions (oldest first)', ''] + [f"- {row.get('t', '')} {row.get('kind', '')}: {row.get('what', '')}" for row in report['trail']]
    if report.get('resolution'):
        lines += ['', '## Resolution', '', report['resolution']]
    if report.get('source'):
        lines += ['', '## MT source attached', '', '```', report['source'], '```']
    return '\n'.join(lines) + '\n'


def _write(root: Path, report: dict) -> dict:
    base = folder(root) / 'reports' / report['id']
    markdown = _markdown(report)        # first: a report it cannot describe must not be left behind as a .json that lists forever
    base.with_suffix('.md').write_text(markdown, encoding='utf-8')
    base.with_suffix('.json').write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding='utf-8')
    return report


def _context(report: dict) -> dict:
    """A report's context, or {} when a hand-made or old file holds something else there."""
    context = report.get('context')
    return context if isinstance(context, dict) else {}


def _list(value) -> list:
    return value if isinstance(value, list) else []       # an imported file may hold a string or a number where a list belongs


def _report(payload: dict) -> dict:
    """A report as it is kept, from what the help bot sent, or from an imported file (which is read the same way: it came from
    another computer and may hold anything)."""
    kind = payload.get('kind') if payload.get('kind') in KINDS else 'bug'
    title = _clip(payload.get('title'), 160) or (_clip(payload.get('question'), 160) if kind == 'gap' else '') or 'Untitled report'
    context = payload.get('context') if isinstance(payload.get('context'), dict) else {}
    report = {
        'format': BUNDLE_FORMAT, 'id': datetime.now().strftime('%Y%m%d') + '-' + uuid.uuid4().hex[:8], 'kind': kind, 'title': title,
        'created': _now(), 'status': 'open',
        'description': _clip(payload.get('description') or payload.get('question')), 'expected': _clip(payload.get('expected')), 'actual': _clip(payload.get('actual')),
        'steps': [_clip(step, 300) for step in _list(payload.get('steps'))[:MAX_STEPS] if str(step).strip()],
        'errors': [_clip(error, 300) for error in _list(payload.get('errors'))[:12] if str(error).strip()],
        'trail': [{'t': _clip(row.get('t'), 30), 'kind': _clip(row.get('kind'), 30), 'what': _clip(row.get('what'), 160)}
                  for row in _list(payload.get('trail'))[-MAX_TRAIL:] if isinstance(row, dict)],
        'context': {key: _clip(context.get(key), 500 if key == 'made_by' else 200) for key in ('workspace', 'view', 'file', 'picked', 'made_by', 'commit', 'browser', 'screen') if context.get(key)},
        'reporter': _clip(payload.get('reporter'), 80),
        'fingerprint': fingerprint((_list(payload.get('errors')) or [None])[0] or title),
        'shared': [], 'resolution': '',
    }
    if isinstance(payload.get('same_as'), str) and ID.fullmatch(payload['same_as']):
        report['same_as'] = payload['same_as']   # an earlier report about the same thing
    if payload.get('include_source') and isinstance(payload.get('source'), str):
        report['source'] = scrub(payload['source'][:MAX_SOURCE])
    screenshot = payload.get('screenshot')
    if isinstance(screenshot, str) and len(screenshot) <= MAX_SHOT and SHOT.match(screenshot):
        report['screenshot'] = screenshot   # never sent through scrub(): it is pixels, not text, and scrub's patterns cannot match it
    return report


def create(root: Path, payload: dict) -> dict:
    """Save a report from the help bot. Nothing is sent anywhere unless sharing is set to automatic."""
    report = _report(payload)
    _write(root, report)
    settings = load_config(root)
    if settings['auto_share'] and settings['destination']['kind'] != 'none' and payload.get('keep_here') is not True:   # a report drafted with an agent never leaves by itself
        try:
            share(root, [report['id']])
            report = read(root, report['id'])
        except ValueError as error:
            report['share_problem'] = str(error)
    return report


def read(root: Path, report_id) -> dict:
    if not isinstance(report_id, str) or not ID.fullmatch(report_id):
        raise ValueError('That report id is not valid.')
    path = folder(root) / 'reports' / f'{report_id}.json'
    if not path.is_file():
        raise ValueError('That report does not exist.')
    return json.loads(path.read_text(encoding='utf-8'))


def listing(root: Path, kind=None, status=None) -> dict:
    rows = []
    for path in sorted((folder(root) / 'reports').glob('*.json'), reverse=True):
        try:
            report = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if (kind and report.get('kind') != kind) or (status and report.get('status') != status):
            continue
        rows.append({key: report.get(key) for key in ('id', 'kind', 'title', 'created', 'status', 'fingerprint', 'shared', 'resolution', 'reporter')}
                    | {'where': _context(report).get('workspace', ''), 'errors': len(report.get('errors') or [])})
    return {'reports': rows, 'folder': str(folder(root)), 'config': load_config(root)}


def update(root: Path, report_id, status=None, resolution=None) -> dict:
    """Mark a report resolved (with how), so the help bot can answer the next person who meets the same problem."""
    report = read(root, report_id)
    if status is not None:
        if status not in STATUSES:
            raise ValueError('Status is open, resolved or wontfix.')
        report['status'] = status
    if resolution is not None:
        report['resolution'] = _clip(resolution)
    report['updated'] = _now()
    return _write(root, report)


def delete(root: Path, report_id) -> dict:
    read(root, report_id)
    for suffix in ('.json', '.md'):
        (folder(root) / 'reports' / f'{report_id}{suffix}').unlink(missing_ok=True)
    return listing(root)


# Sharing ---------------------------------------------------------------------------------------------------------------

def notify(root: Path, notice: dict) -> str:
    """Send a short notice (an automation's, PG-030) where reports go: POSTed to the webhook, or written as a .json in the shared folder.
    Returns where it went; ValueError when no destination is set or it cannot be reached."""
    destination = load_config(root)['destination']
    if destination['kind'] == 'webhook':
        request = urllib.request.Request(_webhook_target(destination['target']), data=json.dumps(notice).encode('utf-8'), method='POST',
                                         headers={'Content-Type': 'application/json', 'User-Agent': 'MT-Studio-notice'})
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                if response.status >= 300:
                    raise ValueError(f'The webhook answered {response.status}.')
        except urllib.error.HTTPError as error:
            raise ValueError(f'The webhook answered {error.code}.') from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise ValueError('Could not reach the webhook. Check the address and your network.') from None
        return 'the Feedback webhook'
    if destination['kind'] == 'folder':
        target = _folder_target(destination['target']) / 'notices'
        target.mkdir(parents=True, exist_ok=True)
        name = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{re.sub(r'[^a-z0-9]+', '-', str(notice.get('automation') or 'notice').lower())[:40]}.json"
        (target / name).write_text(json.dumps(notice, indent=1, ensure_ascii=False), encoding='utf-8')
        return 'the Feedback folder'
    raise ValueError('Set where notices go first: Agentic > Feedback, a webhook or a shared folder.')


def load_config(root: Path) -> dict:
    path = folder(root) / 'config.json'
    try:
        saved = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        saved = {}
    destination = saved.get('destination') if isinstance(saved.get('destination'), dict) else {}
    return {'destination': {'kind': destination.get('kind') if destination.get('kind') in {'none', 'folder', 'webhook'} else 'none',
                            'target': str(destination.get('target') or '')},
            'auto_share': bool(saved.get('auto_share')), 'reporter': str(saved.get('reporter') or '')[:80],
            'inbox': str(saved.get('inbox') or '')}


def _folder_target(text) -> Path:
    path = Path(str(text or '').strip()).expanduser()
    if not str(text or '').strip() or not path.is_absolute():
        raise ValueError('Give the full path of a folder, for example a OneDrive or Teams folder that syncs.')
    if not path.is_dir():
        raise ValueError(f'The folder {path} does not exist. Create it first, or pick a folder that syncs.')
    return path


def _webhook_target(text) -> str:
    url = str(text or '').strip()
    if not re.fullmatch(r'https://[A-Za-z0-9.-]+(?::\d+)?(?:/[^\s]*)?', url):
        raise ValueError('A webhook must be an https address.')
    return url


def save_config(root: Path, payload: dict) -> dict:
    current = load_config(root)
    destination = payload.get('destination') if isinstance(payload.get('destination'), dict) else current['destination']
    kind = destination.get('kind') if destination.get('kind') in {'none', 'folder', 'webhook'} else 'none'
    target = str(destination.get('target') or '').strip()
    if kind == 'folder':
        target = str(_folder_target(target))
    elif kind == 'webhook':
        target = _webhook_target(target)
    inbox = str(payload.get('inbox', current['inbox']) or '').strip()
    if inbox:
        inbox = str(_folder_target(inbox))
    saved = {'destination': {'kind': kind, 'target': target if kind != 'none' else ''},
             'auto_share': bool(payload.get('auto_share', current['auto_share'])) and kind != 'none',
             'reporter': _clip(payload.get('reporter', current['reporter']), 80), 'inbox': inbox}
    (folder(root) / 'config.json').write_text(json.dumps(saved, indent=1), encoding='utf-8')
    return load_config(root)


def bundle(root: Path, ids=None) -> dict:
    """Every report (or the chosen ones) in one JSON file: the simplest thing to pass on or upload anywhere."""
    chosen = set(ids or [])
    reports = []
    for path in sorted((folder(root) / 'reports').glob('*.json')):
        try:
            report = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if not chosen or report.get('id') in chosen:
            reports.append(report)
    return {'format': BUNDLE_FORMAT, 'exported': _now(), 'count': len(reports), 'reports': reports}


def shared_here(report: dict, destination: dict) -> bool:
    """Whether a report already went to this destination (its kind and target)."""
    return any(isinstance(row, dict) and row.get('kind') == destination['kind'] and row.get('target', destination.get('target')) == destination.get('target')
               for row in report.get('shared') or [])


def share(root: Path, ids=None, again: bool = False) -> dict:
    """Send reports to the configured destination and note where each one went. Only the ones not sent there yet, unless `again`
    (a webhook or a shared folder got every listed report twice: PG-015)."""
    settings = load_config(root)
    destination = settings['destination']
    if destination['kind'] == 'none':
        raise ValueError('Choose where reports go first: a folder that syncs, or a webhook.')
    package = bundle(root, ids)
    skipped = 0
    if not again:
        kept = [report for report in package['reports'] if not shared_here(report, destination)]
        skipped, package['reports'] = len(package['reports']) - len(kept), kept
    if not package['reports']:
        return {'sent': 0, 'skipped': skipped, 'destination': destination}
    if destination['kind'] == 'folder':
        target = _folder_target(destination['target'])
        for report in package['reports']:
            for suffix in ('.json', '.md'):
                source = folder(root) / 'reports' / f"{report['id']}{suffix}"
                if source.is_file():
                    shutil.copy2(source, target / source.name)
    else:
        request = urllib.request.Request(_webhook_target(destination['target']), data=json.dumps(package).encode('utf-8'), method='POST',
                                         headers={'Content-Type': 'application/json', 'User-Agent': 'MT-Studio-feedback'})
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                if response.status >= 300:
                    raise ValueError(f'The webhook answered {response.status}.')
        except urllib.error.HTTPError as error:
            raise ValueError(f'The webhook answered {error.code}.') from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise ValueError('Could not reach the webhook. Check the address and your network.') from None
    stamp = {'kind': destination['kind'], 'target': destination.get('target'), 'at': _now()}
    for report in package['reports']:
        report.setdefault('shared', []).append(stamp)
        _write(root, report)
    return {'sent': len(package['reports']), 'skipped': skipped, 'destination': destination}


def _imported(saved: dict) -> dict:
    """An imported report through the same cleaning as a new one (a file with only id and kind used to be written and then fail on
    its missing title), keeping what belongs to the report itself: its id, dates, status, resolution and where it was shared."""
    report = _report({**saved, 'include_source': True})
    report['id'] = saved['id']
    report['created'] = _clip(saved.get('created'), 40) or _now()
    report['status'] = saved.get('status') if saved.get('status') in STATUSES else 'open'
    report['resolution'] = _clip(saved.get('resolution'))
    report['fingerprint'] = _clip(saved.get('fingerprint'), 200) or report['fingerprint']
    report['shared'] = [row for row in saved.get('shared') or [] if isinstance(row, dict)][:50] if isinstance(saved.get('shared'), list) else []
    report['imported'] = _now()
    return report


def import_bundle(root: Path, package) -> dict:
    """The receiving side: merge a bundle (or a single report) into this computer's reports, skipping ones already here."""
    if isinstance(package, dict) and package.get('format') == BUNDLE_FORMAT and 'reports' in package:
        reports = package['reports']
        if not isinstance(reports, list):   # null or a string is not a list of reports (PG-010)
            raise ValueError('That feedback file has no list of reports.')
    elif isinstance(package, dict) and package.get('format') == BUNDLE_FORMAT and 'id' in package:
        reports = [package]
    else:
        raise ValueError('That is not a LOOM feedback file.')
    added = updated = 0
    for report in reports[:5000]:
        if not isinstance(report, dict) or not ID.fullmatch(str(report.get('id', ''))) or report.get('kind') not in KINDS:
            continue
        if (folder(root) / 'reports' / f"{report['id']}.json").is_file():
            if _take_newer(root, report):   # resolved on the other computer: its status and resolution come here too (PG-017)
                updated += 1
            continue
        report = _imported(report)
        _write(root, report)
        added += 1
    return {'added': added, 'updated': updated, 'skipped': len(reports) - added - updated}


def _take_newer(root: Path, incoming: dict) -> bool:
    """Take the status and resolution of an incoming copy that was updated later than the one here and says something else."""
    try:
        here = read(root, incoming['id'])
    except (OSError, ValueError):
        return False
    theirs, ours = str(incoming.get('updated') or ''), str(here.get('updated') or here.get('created') or '')
    status = incoming.get('status') if incoming.get('status') in STATUSES else here.get('status')
    resolution = _clip(incoming.get('resolution')) if isinstance(incoming.get('resolution'), str) else here.get('resolution', '')
    if not theirs or theirs <= ours or (status, resolution) == (here.get('status'), here.get('resolution', '')):
        return False
    here.update(status=status, resolution=resolution, updated=theirs)
    _write(root, here)
    return True


def collect_inbox(root: Path) -> dict:
    """Read every report and bundle that arrived in the inbox folder (for the person collecting from a shared folder)."""
    inbox = load_config(root)['inbox']
    if not inbox:
        raise ValueError('Set the inbox folder first: the shared folder students\' reports arrive in.')
    added = skipped = updated = 0
    for path in sorted(_folder_target(inbox).glob('*.json')):
        try:
            result = import_bundle(root, json.loads(path.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            continue
        added += result['added']; skipped += result['skipped']; updated += result.get('updated', 0)
    return {'added': added, 'updated': updated, 'skipped': skipped}


# Signals and the digest -------------------------------------------------------------------------------------------------

def record_signals(root: Path, events) -> dict:
    """Opt-in counts of errors and friction seen in the app: a key, an example message, a count and where. Nothing else."""
    path = folder(root) / 'signals.json'
    try:
        table = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        table = {}
    for event in (events or [])[:200]:
        if not isinstance(event, dict):
            continue
        kind = event.get('kind') if event.get('kind') in {'error', 'friction', 'gap'} else 'error'
        message = _clip(event.get('message'), 240)
        if not message:
            continue
        key = f'{kind}:{fingerprint(message)}'
        row = table.setdefault(key, {'kind': kind, 'example': message, 'count': 0, 'first': _now(), 'where': {}})
        row['count'] += max(1, min(int(event.get('count') or 1), 1000))
        row['last'] = _now()
        where = _clip(event.get('where'), 40) or '-'
        row['where'][where] = row['where'].get(where, 0) + 1
    path.write_text(json.dumps(table, indent=1, ensure_ascii=False), encoding='utf-8')
    return {'signals': len(table)}


def digest(root: Path, write: bool = False) -> dict:
    """The improver's view: reports and signals grouped by problem, ranked by how often people meet them. Open reports count five times,
    resolved and won't-fix ones once (they are history, not work); DIGEST.md is written only when asked (`write`), never by a page that
    reads it (LD-004)."""
    groups = {}
    for path in (folder(root) / 'reports').glob('*.json'):
        try:
            report = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        key = f"{'gap' if report.get('kind') == 'gap' else 'report'}:{report.get('fingerprint') or fingerprint(report.get('title'))}"
        group = groups.setdefault(key, {'key': key, 'kind': report.get('kind'), 'title': report.get('title'), 'reports': [], 'seen': 0, 'open': 0, 'where': {}})
        group['reports'].append(report['id'])
        group['open'] += report.get('status') == 'open'
        group['closed'] = group.get('closed', 0) + (report.get('status') != 'open')
        where = _context(report).get('workspace') or '-'
        group['where'][where] = group['where'].get(where, 0) + 1
    try:
        signals = json.loads((folder(root) / 'signals.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        signals = {}
    for key, row in signals.items():
        match = next((group for group in groups.values() if group['key'].split(':', 1)[1] == key.split(':', 1)[1]), None)
        if match:
            match['seen'] += row['count']
        else:
            groups[key] = {'key': key, 'kind': row['kind'], 'title': row['example'], 'reports': [], 'seen': row['count'], 'open': 0, 'where': row.get('where', {})}
    weight = lambda group: group['open'] * 5 + group.get('closed', 0) + group['seen']
    ranked = sorted(groups.values(), key=lambda group: (-weight(group), group['title'] or ''))
    for group in ranked:
        group['score'] = weight(group)
    lines = [f'# LOOM feedback digest', '', f'Written {_now()}. Ranked by open reports (x5), closed ones (x1) and times seen in the app.', '']
    for title, rows in (('Problems', [g for g in ranked if g['kind'] not in {'gap', 'idea', 'tool'}]), ('Missing tools', [g for g in ranked if g['kind'] == 'tool']), ('Unanswered help questions', [g for g in ranked if g['kind'] == 'gap']),
                        ('Ideas', [g for g in ranked if g['kind'] == 'idea'])):
        lines += [f'## {title}', '']
        lines += [f"{index}. **{row['title']}**: {len(row['reports'])} report(s), seen {row['seen']} time(s), {row['open']} open; "
                  f"where: {', '.join(f'{k} {v}' for k, v in row['where'].items()) or '-'}" for index, row in enumerate(rows[:30], 1)] or ['None yet.']
        lines.append('')
    if write:
        (folder(root) / 'DIGEST.md').write_text('\n'.join(lines), encoding='utf-8')
    return {'groups': ranked[:100], 'markdown': '\n'.join(lines), 'written': time.time() if write else None}
