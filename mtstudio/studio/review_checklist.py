"""Review checklist (audit REV-014, REV-020, REV-021, REV-023, 2026-12-19): the checks that apply to the open model, run in one go, each with a
pass / warn / fail verdict, against the project's check profile; a dated report saved in the project; notes pinned to the model.

Files of a User Library project (`<project>/`):
    harness/review-profile.json   which checks run, their limits, and which must pass ("required")
    harness/review-notes.json     notes pinned to a point of a model: text, who it is for, open or done
    Reviews/<Model> <date>.json   saved reports

The checks themselves are the Inspect analyses (studio_analysis.run_analysis): the checklist only reads their summaries and says what they mean.
"""
from __future__ import annotations

import copy
import json
import time
from datetime import datetime
from pathlib import Path

# The checks in the order they are listed, with their limits. `on`: run it; `required`: the report fails while it fails.
DEFAULT_PROFILE = {'checks': {
    'geometry': {'on': True, 'required': True},
    'self-intersection': {'on': True, 'required': True},
    'interference': {'on': True, 'required': True, 'clearance_mm': 0.0},
    'hole-alignment': {'on': True, 'required': False},
    'thickness': {'on': True, 'required': False, 'minimum_mm': 1.0},
    'sheet-check': {'on': True, 'required': False},
    'draft': {'on': False, 'required': False, 'minimum_deg': 1.0},
    'print-check': {'on': False, 'required': False, 'minimum_mm': 0.8},
    'symmetry': {'on': False, 'required': False},
    'tolerance-status': {'on': False, 'required': False},
    'quality': {'on': True, 'required': False, 'score': 70},
}}
LABELS = {'geometry': 'Geometry check', 'self-intersection': 'Self-intersection', 'interference': 'Interference', 'hole-alignment': 'Hole alignment',
          'thickness': 'Thinnest wall', 'sheet-check': 'Sheet check', 'draft': 'Draft', 'print-check': '3D print check', 'symmetry': 'Symmetry',
          'tolerance-status': 'Tolerance status', 'quality': 'Build quality'}
NOTES_LIMIT = 500


def _folder(root, path):
    from mtstudio.harness import brief as briefs, guards
    project = guards.project_of(path)
    if not project:
        return None
    try:
        return briefs.project_folder(Path(root), project)
    except ValueError:
        return None


def _read_json(file, fallback):
    try:
        return json.loads(Path(file).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return copy.deepcopy(fallback)
    except (OSError, ValueError) as error:
        raise ValueError(f'{Path(file).name} is damaged ({error}): mend or delete it') from error


def _write_json(file, data):
    file = Path(file)
    file.parent.mkdir(parents=True, exist_ok=True)
    temporary = file.with_suffix(file.suffix + '.tmp')
    temporary.write_text(json.dumps(data, indent=2), encoding='utf-8')
    temporary.replace(file)


def clean_profile(profile) -> dict:
    """A profile with every known check and only known keys, numbers as numbers: what is read from the file and what is saved."""
    out = copy.deepcopy(DEFAULT_PROFILE)
    given = (profile or {}).get('checks') if isinstance(profile, dict) else None
    for name, row in (given or {}).items():
        if name not in out['checks'] or not isinstance(row, dict):
            continue
        for key, value in row.items():
            if key not in out['checks'][name]:
                continue
            if isinstance(out['checks'][name][key], bool):
                out['checks'][name][key] = bool(value)
            else:
                try:
                    number = float(value)
                except (TypeError, ValueError):
                    raise ValueError(f'{LABELS[name]}: {key} must be a number')
                if number < 0:
                    raise ValueError(f'{LABELS[name]}: {key} must be zero or more')
                out['checks'][name][key] = number
    return out


def read_profile(root, path) -> tuple[dict, bool]:
    """(profile, saved): the project's profile, or the default one (saved False) for a model outside a project or a project without one."""
    folder = _folder(root, path)
    if folder is None or not (folder / 'harness' / 'review-profile.json').exists():
        return copy.deepcopy(DEFAULT_PROFILE), False
    return clean_profile(_read_json(folder / 'harness' / 'review-profile.json', DEFAULT_PROFILE)), True


def save_profile(root, path, profile) -> dict:
    folder = _folder(root, path)
    if folder is None:
        raise ValueError('Only a model in a User Library project can keep a check profile')
    cleaned = clean_profile(profile)
    _write_json(folder / 'harness' / 'review-profile.json', cleaned)
    return cleaned


# ------------------------------------------------------------------------------------------------------------------------------- verdicts
def _value(result, label, default=None):
    return next((row[1] for row in result.get('summary') or [] if row and row[0] == label), default)


def _mm(metres):
    return f'{metres * 1000:.3g} mm'


def judge(name, result, limits, bodies):
    """(status, text) of one check from its analysis result: status pass, warn, fail or skip (does not apply)."""
    if name == 'geometry':
        failed, warned = _value(result, 'Failed tests', 0) or 0, _value(result, 'Warnings', 0) or 0
        return ('fail', f'{failed} test(s) failed') if failed else ('warn', f'{warned} warning(s)') if warned else ('pass', f'{bodies} bod{"y" if bodies == 1 else "ies"} valid')
    if name == 'self-intersection':
        crossing = _value(result, 'Bodies that cross themselves', 0) or 0
        return ('fail', f'{crossing} bod{"y crosses" if crossing == 1 else "ies cross"} itself') if crossing else ('pass', 'no body crosses itself')
    if name == 'interference':
        c = result.get('coverage') or {}
        if c.get('bodies', bodies) < 2:
            return 'skip', 'one body: nothing to check against'
        open_ = sum(1 for row in result.get('rows') or [] if row.get('state') in ('open', 'changed'))
        if open_:
            return 'fail', f'{open_} open overlap(s) or gap(s)'
        left = []
        if c.get('truncated'):
            left.append(f"stopped after {c.get('pairs_checked')} of {c.get('candidate_pairs')} pairs")
        if c.get('same_group_left_out'):
            left.append(f"{c['same_group_left_out']} pairs inside one part not checked")
        if left:
            return 'warn', 'no overlaps found, but ' + '; '.join(left)
        accepted = sum(1 for row in result.get('rows') or [] if row.get('state') in ('accepted', 'expected'))
        return 'pass', f"no open overlaps in {c.get('pairs_checked', 0)} of {c.get('candidate_pairs', 0)} pairs" + (f' ({accepted} accepted)' if accepted else '')
    if name == 'hole-alignment':
        if bodies < 2:
            return 'skip', 'one body'
        out, aligned = _value(result, 'Out of line', 0) or 0, _value(result, 'In line', 0) or 0
        if not out and not aligned:
            return 'skip', 'no hole carries on into another part'
        return ('fail', f'{out} pair(s) of holes out of line') if out else ('pass', f'{aligned} pair(s) in line')
    if name == 'thickness':
        thinnest, minimum = _value(result, 'Thinnest wall'), limits.get('minimum_mm', 0) / 1000
        unmeasured = _value(result, 'Not measured (too small to sample)')
        if thinnest is None:
            return 'warn', 'not measured'
        if minimum and thinnest < minimum - 1e-9:
            return 'fail', f'thinnest wall {_mm(thinnest)}, under {_mm(minimum)}'
        return ('warn', f'thinnest {_mm(thinnest)}; not measured: {unmeasured}') if unmeasured else ('pass', f'thinnest wall {_mm(thinnest)}' + (f' (limit {_mm(minimum)})' if minimum else ''))
    if name == 'sheet-check':
        parts = _value(result, 'Sheet-metal parts', 0) or 0
        if not parts:
            ask = result.get('ask') or []
            return 'skip', 'no sheet-metal part' + (f'; {ask[0]["part"]} looks like one ({ask[0]["text"]}): open Sheet check to say yes' if ask else '')
        warnings = _value(result, 'Warnings', 0) or 0
        return ('warn', f'{warnings} sheet rule warning(s)') if warnings else ('pass', f'{parts} sheet part(s) within the rules')
    if name == 'draft':
        little, none_, negative = (_value(result, label, 0) or 0 for label in ('Area with too little draft', 'Area with no draft', 'Area with negative draft'))
        if little or none_:
            return 'warn', f'{(little + none_) * 1e6:.0f} mm2 with less than {limits.get("minimum_deg", 1):g} deg of draft'
        return 'pass', 'every face has its draft'
    if name == 'print-check':
        rows = result.get('rows') or []
        bad = [row for row in rows if row.get('problems')]
        return ('warn', f'{len(bad)} bod{"y" if len(bad) == 1 else "ies"} need support or have thin walls') if bad else ('pass', 'prints as it stands')
    if name == 'symmetry':
        planes, nearly = _value(result, 'Planes of symmetry', 0) or 0, _value(result, 'Nearly symmetric', 0) or 0
        return ('pass', f'{planes} plane(s) of symmetry') if planes else ('warn', f'{nearly} plane(s) nearly symmetric') if nearly else ('warn', 'no plane of symmetry')
    if name == 'tolerance-status':
        return 'pass', f"fully toleranced: {_value(result, 'Fully toleranced', '?')}"
    if name == 'quality':
        if not result.get('builds', True):
            return 'fail', 'the model does not build'
        score, least = result.get('score'), limits.get('score', 0)
        faults = len(result.get('faults') or [])
        if score is not None and least and score < least:
            return 'warn', f'score {score} of 100 (limit {least:g}), {faults} fault(s)'
        return 'pass', f'score {score} of 100' + (f', {faults} fault(s)' if faults else '')
    return 'pass', ''


def _options(name, limits):
    if name == 'interference':
        return {'clearance': limits.get('clearance_mm', 0) / 1000, 'budget_seconds': 30}
    if name == 'thickness':
        return {'minimum': limits['minimum_mm'] / 1000} if limits.get('minimum_mm') else {}
    if name == 'draft':
        return {'minimum_deg': limits.get('minimum_deg', 1.0)}
    if name == 'print-check':
        return {'minimum': limits.get('minimum_mm', 0.8) / 1000}
    if name == 'quality':
        return {'resize': False, 'seconds': 30}
    return {}


def run_checklist(root, path, options=None, source=None):
    """Every check the profile turns on, in order; each {name, label, status, text, seconds, required}. With options.profile the limits given
    are used (and kept when options.save_profile); with options.save the report is saved in the project."""
    from mtstudio.studio.studio_analysis import run_analysis
    options = options or {}
    profile, saved = read_profile(root, path)
    if isinstance(options.get('profile'), dict):
        profile = clean_profile(options['profile'])
        if options.get('save_profile'):
            profile, saved = save_profile(root, path, profile), True
    bodies = len(run_analysis(root, path, 'bodies', {}, source).get('bodies') or [])
    checks = []
    for name, limits in profile['checks'].items():
        if not limits.get('on'):
            checks.append({'name': name, 'label': LABELS[name], 'status': 'off', 'text': 'off in the profile', 'seconds': 0, 'required': bool(limits.get('required'))})
            continue
        started = time.monotonic()
        try:
            result = run_analysis(root, path, name, _options(name, limits), source)
            status, text = judge(name, result, limits, bodies)
        except Exception as error:      # a check that cannot run is said, not dropped: the report must not look cleaner than it is
            status, text = 'warn', f'could not run: {error}'
        checks.append({'name': name, 'label': LABELS[name], 'status': status, 'text': text, 'seconds': round(time.monotonic() - started, 2), 'required': bool(limits.get('required'))})
    count = lambda status: sum(1 for row in checks if row['status'] == status)
    blocking = [row['label'] for row in checks if row['required'] and row['status'] == 'fail']
    verdict = 'fail' if blocking else 'warn' if count('fail') or count('warn') else 'pass'
    notes = read_notes(root, path)
    report = {'title': 'Review checklist', 'model': path, 'at': datetime.now().isoformat(timespec='seconds'), 'draft': source is not None, 'verdict': verdict,
              'blocking': blocking, 'checks': checks, 'profile': profile, 'profile_saved': saved, 'notes': notes,
              'summary': [['Verdict', {'pass': 'ready', 'warn': 'ready, with warnings', 'fail': 'not ready: ' + ', '.join(blocking)}[verdict], ''], ['Passed', count('pass'), ''],
                          ['Warnings', count('warn'), ''], ['Failed', count('fail'), ''], ['Do not apply', count('skip'), ''], ['Open notes', sum(1 for note in notes if note['state'] == 'open'), '']],
              'overlay': notes_overlay(notes)}
    if options.get('save'):
        report['saved_as'] = save_report(root, path, report)
    report['reports'] = list_reports(root, path)
    return report


# ------------------------------------------------------------------------------------------------------------------------------- reports
def save_report(root, path, report) -> str:
    folder = _folder(root, path)
    if folder is None:
        raise ValueError('Only a model in a User Library project can keep review reports')
    name = Path(path).stem
    file = folder / 'Reviews' / f"{name} {datetime.now().strftime('%Y-%m-%d %H%M%S')}.json"
    _write_json(file, {key: value for key, value in report.items() if key not in ('overlay', 'reports')})
    return file.relative_to(Path(root)).as_posix()


def list_reports(root, path, limit=8) -> list[dict]:
    folder = _folder(root, path)
    if folder is None or not (folder / 'Reviews').is_dir():
        return []
    rows = []
    for file in sorted((folder / 'Reviews').glob(f'{Path(path).stem} *.json'), reverse=True)[:limit]:
        try:
            data = json.loads(file.read_text(encoding='utf-8'))
            rows.append({'file': file.relative_to(Path(root)).as_posix(), 'at': data.get('at'), 'verdict': data.get('verdict')})
        except (OSError, ValueError):
            rows.append({'file': file.relative_to(Path(root)).as_posix(), 'at': None, 'verdict': 'unreadable'})
    return rows


# ------------------------------------------------------------------------------------------------------------------------------- notes
def _notes_file(root, path):
    folder = _folder(root, path)
    if folder is None:
        raise ValueError('Only a model in a User Library project can keep review notes')
    return folder / 'harness' / 'review-notes.json'


def read_notes(root, path) -> list[dict]:
    folder = _folder(root, path)
    if folder is None:
        return []
    data = _read_json(folder / 'harness' / 'review-notes.json', {'notes': []})
    return [note for note in data.get('notes', []) if note.get('model') == path]


def change_notes(root, path, options) -> dict:
    """options: {add: {text, at_m, body, for, from}} | {done: id} | {reopen: id} | {remove: id}. Returns {notes} of the model."""
    file = _notes_file(root, path)
    data = _read_json(file, {'notes': []})
    notes = data.setdefault('notes', [])
    if isinstance(options.get('add'), dict):
        add = options['add']
        text = str(add.get('text') or '').strip()
        if not text:
            raise ValueError('Write the note')
        at = add.get('at_m')
        if at is not None and not (isinstance(at, (list, tuple)) and len(at) == 3):
            raise ValueError('at_m must be three numbers')
        if len(notes) >= NOTES_LIMIT:
            raise ValueError(f'A project keeps at most {NOTES_LIMIT} notes: remove some done ones')
        number = max((note.get('id', 0) for note in notes), default=0) + 1
        notes.append({'id': number, 'model': path, 'text': text[:500], 'at_m': [float(c) for c in at] if at else None, 'body': str(add.get('body') or ''),
                      'for': str(add.get('for') or ''), 'from': str(add.get('from') or ''), 'state': 'open', 'created': datetime.now().isoformat(timespec='seconds')})
    else:
        for key, state in (('done', 'done'), ('reopen', 'open'), ('remove', None)):
            if key in options:
                found = next((note for note in notes if note.get('id') == options[key] and note.get('model') == path), None)
                if found is None:
                    raise ValueError('No such note')
                if state is None:
                    notes.remove(found)
                else:
                    found['state'] = state
                break
        else:
            raise ValueError('Say add, done, reopen or remove')
    _write_json(file, data)
    mine = [note for note in notes if note.get('model') == path]
    return {'title': 'Review notes', 'notes': mine, 'summary': [], 'overlay': notes_overlay(mine)}


def notes_overlay(notes):
    markers = [{'at': note['at_m'], 'label': f"{note['id']} {note['text'][:40]}", 'color': '#e8913a' if note['state'] == 'open' else '#8a949e'}
               for note in notes if note.get('at_m')]
    return {'markers': markers} if markers else {}
