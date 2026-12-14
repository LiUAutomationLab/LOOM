"""Automations: work the harness does on its own when something happens in a project. The first: verify the Brief when a model is saved.

`<project>/harness/automations.json` holds what a person switched on (`{"verify_on_save": true}`); nothing an agent calls writes it.
After a save of a .mt file in a project that has it on and has requirements, `after_save` queues one background job (jobs.MANAGER, one at
a time per file) that measures the saved model against the Brief, records the verdicts in the evidence ledger like Verify does, and keeps a
short history in `harness/automations-log.json` that the Agentic Automations page shows. It never changes a model.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness.guards import project_of

FILE = ('harness', 'automations.json')
LOG = ('harness', 'automations-log.json')
KEEP = 40
KNOWN = {'verify_on_save': False}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix='.auto-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(data, stream, indent=2)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def read(root, project: str) -> dict:
    """The project's switches (all off when it has none). A damaged file reads as all off and says so."""
    out = {**KNOWN, 'problem': ''}
    try:
        path = briefs.project_folder(Path(root), project).joinpath(*FILE)
    except ValueError:
        return out
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            out.update({key: bool(data.get(key, default)) for key, default in KNOWN.items()})
        except (OSError, ValueError, AttributeError) as error:
            out['problem'] = f'The automations file is damaged ({error}); everything is off until it is fixed.'
    return out


def write(root, project: str, settings: dict) -> dict:
    """A person's switches, saved whole. Only the Studio window's route calls this."""
    if not isinstance(settings, dict):
        raise ValueError('Send the automations as an object.')
    unknown = set(settings) - set(KNOWN)
    if unknown:
        raise ValueError(f'Unknown automation: {", ".join(sorted(unknown))}.')
    clean = {key: bool(settings.get(key, default)) for key, default in KNOWN.items()}
    _write_json(briefs.project_folder(Path(root), project).joinpath(*FILE), clean)
    if any(clean.values()):   # work that runs on its own needs the history to go back to
        from mtstudio.harness import history
        history.ensure(root, project)
    return read(root, project)


def log(root, project: str) -> list[dict]:
    try:
        path = briefs.project_folder(Path(root), project).joinpath(*LOG)
        return json.loads(path.read_text(encoding='utf-8')).get('entries', []) if path.is_file() else []
    except (OSError, ValueError, AttributeError):
        return []


def _append(root, project: str, entry: dict) -> None:
    rows = [entry, *log(root, project)][:KEEP]
    _write_json(briefs.project_folder(Path(root), project).joinpath(*LOG), {'entries': rows})


def verify_now(root, project: str, source_path: str) -> dict:
    """Measure the saved model against the Brief and keep the outcome in the log. Returns the log entry."""
    from mtstudio.harness import verification
    started = _now()
    try:
        report = verification.verify(root, project, source_path, record=True)
        verdicts = report.get('verdicts') or []
        summary = report.get('summary') if isinstance(report.get('summary'), dict) else {}   # verification.summarise: overall, explanation, counts
        counts = {name: value for name, value in (summary.get('counts') or {}).items() if value}
        failing = [f'{row["id"]} {row.get("title", "")}'.strip() for row in verdicts if row.get('verdict') == 'fail'][:6]
        entry = {'at': started, 'what': 'verify_on_save', 'source_path': source_path, 'ok': not counts.get('fail') and not counts.get('error'),
                 'overall': str(summary.get('overall') or ''), 'counts': counts, 'failing': failing,
                 'summary': str(summary.get('explanation') or (f'{len(verdicts)} requirement(s) checked' if verdicts else 'No requirement could be measured'))[:300]}
    except Exception as error:   # noqa: BLE001  (a failed check is logged, never raised into a save)
        entry = {'at': started, 'what': 'verify_on_save', 'source_path': source_path, 'ok': False, 'counts': {}, 'failing': [], 'summary': f'Could not verify: {error}'[:300]}
    _append(root, project, entry)
    return entry


def after_save(root, source_path: str) -> str:
    """Called after every save: queue a Brief check when the file's project asked for one. Returns the job id, or '' when nothing was queued."""
    project = project_of(source_path)
    if not project or not str(source_path).endswith('.mt'):
        return ''
    if not read(root, project).get('verify_on_save'):
        return ''
    try:
        if not briefs.read(Path(root), project)['brief'].get('requirements'):
            return ''
    except ValueError:
        return ''
    from mtstudio.harness import jobs
    try:
        job = jobs.MANAGER.submit('automation', f'Verify {Path(source_path).name} against the Brief', lambda job: verify_now(root, project, source_path),
                                  exclusive_key=f'verify-on-save:{source_path}')
    except ValueError:   # one is already queued or running for this file: it will see a save at most a moment old
        return ''
    return job.id
