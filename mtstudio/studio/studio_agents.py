"""The Studio's side of the Agents tab: the skills an agent can use (as files) with their evals, and the models agents run on with their scores.

Skills come from `harness/skills.py`: a project's own skills, then the Standard ones in `skills/`. Running a skill's evals builds every example in
a scratch copy of the Standard Library, as a background job, so the person's library is never written to and the request returns at once.

Models: the model an agent run uses (`studio_harness.agent_status`), the bigger installed models a stuck run is handed to
(`studio_helper_model.escalation_ladder`), and what each model scored on the agent benchmarks (`harness/model_scores.json`, measured results).
"""
from __future__ import annotations

import dataclasses
import json
import re
import shutil
import tempfile
import time
from datetime import date, datetime
from pathlib import Path

from mtstudio.harness import jobs, skills

SCORES = Path(skills.__file__).with_name('model_scores.json')
_EVALS: dict[str, str] = {}   # (project, skill) -> the id of the latest eval job, so the page can show the last result after a reload
EVAL_RESULTS = skills.REPO / 'output' / 'skill_evals'   # tools/skill_evals.py: one JSON line per task, arm (with / without the skill) and model
RESULT_FOLDER = ('harness', 'skill-evals')   # in the project: the last Run evals of each skill, so it outlives a restart and the job history (audit AW-005)
OLD_DAYS = 21   # a benchmark score older than this is marked old on the Models page (audit AW-024)


def _key(project: str, name: str) -> str:
    return f'{project or ""}/{name}'


def _relative(folder: Path, root: Path) -> str:
    for base in (Path(root), skills.REPO):
        try:
            return folder.resolve().relative_to(Path(base).resolve()).as_posix()
        except ValueError:
            continue
    return folder.name


def _result_path(root, project: str, name: str) -> Path:
    library = Path(root) / 'User Library'
    if project:
        from mtstudio.harness import brief as briefs
        briefs.project_folder(Path(root), project)   # refuses a name that is not a User Library project, '..' included (PG-008)
    folder = library.joinpath(project, *RESULT_FOLDER) if project else library / '.skill-evals'
    return folder / (re.sub(r'[^A-Za-z0-9._-]+', '_', name) + '.json')


def _save_result(root, project: str, name: str, job: jobs.Job, rows: list, error: str = '') -> None:
    record = {'status': 'failed' if error else 'cancelled' if job.cancelled else 'done', 'message': job.message, 'error': error, 'rows': rows,
              'finished': time.time(), 'seconds': round(time.time() - (job.started or time.time()), 1), 'skill': name, 'project': project or ''}
    try:
        path = _result_path(root, project, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record, indent=1), encoding='utf-8')
    except OSError:   # an output folder that cannot be written only loses the record, never the result shown now
        pass


def _eval_state(project: str, name: str, root=None) -> dict | None:
    job_id = _EVALS.get(_key(project, name))
    if job_id:
        try:
            job = jobs.MANAGER.get(job_id)
            return {**job.describe(), 'rows': job.result if isinstance(job.result, list) else []}
        except ValueError:   # forgotten by the job manager: the saved record below
            pass
    if root is None:
        return None
    try:
        saved = json.loads(_result_path(root, project, name).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return {**saved, 'saved': True}


def _latest_eval_rows() -> list[tuple[dict, float]]:
    """Every row of tools/skill_evals.py's JSON lines files, oldest file first, with its file's time."""
    found = []
    try:
        files = sorted(EVAL_RESULTS.glob('*.jsonl'), key=lambda path: path.stat().st_mtime)
    except OSError:
        return found
    for path in files:
        try:
            stamp, text = path.stat().st_mtime, path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        for line in text.splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and row.get('skill') and row.get('model') and row.get('arm') in ('with', 'without'):
                found.append((row, stamp))
    return found


def judged() -> dict:
    """What tools/skill_evals.py measured, newest result per skill, model, arm and task: {skill: [{model, with: {passed, of}, without: {...}, date}]}
    and {model: {with, without, skills, date}} over every skill (audit AW-006, AW-024)."""
    latest = {}
    for row, stamp in _latest_eval_rows():
        latest[(row['skill'], row['model'], row['arm'], row.get('task') or '')] = (bool(row.get('pass')), stamp)
    per_skill: dict = {}
    for (skill, model, arm, _task), (passed, stamp) in latest.items():
        cell = per_skill.setdefault(skill, {}).setdefault(model, {'model': model, 'with': {'passed': 0, 'of': 0}, 'without': {'passed': 0, 'of': 0}, 'stamp': 0})
        cell[arm]['of'] += 1
        cell[arm]['passed'] += passed
        cell['stamp'] = max(cell['stamp'], stamp)
    per_model: dict = {}
    for skill, models_ in per_skill.items():
        for model, cell in models_.items():
            total = per_model.setdefault(model, {'model': model, 'with': {'passed': 0, 'of': 0}, 'without': {'passed': 0, 'of': 0}, 'skills': 0, 'stamp': 0})
            for arm in ('with', 'without'):
                total[arm]['passed'] += cell[arm]['passed']
                total[arm]['of'] += cell[arm]['of']
            total['skills'] += 1
            total['stamp'] = max(total['stamp'], cell['stamp'])
    day = lambda stamp: datetime.fromtimestamp(stamp).date().isoformat() if stamp else ''   # noqa: E731
    return {'skills': {skill: sorted(({**{k: v for k, v in cell.items() if k != 'stamp'}, 'date': day(cell['stamp'])} for cell in models_.values()), key=lambda row: row['model'])
                       for skill, models_ in per_skill.items()},
            'models': {model: {**{k: v for k, v in row.items() if k != 'stamp'}, 'date': day(row['stamp'])} for model, row in per_model.items()}}


def _tasks(skill) -> int:
    """How many tasks the skill is judged on, with and without it (its evals/evals.json)."""
    try:
        return len(json.loads((Path(skill.folder) / 'evals' / 'evals.json').read_text(encoding='utf-8')).get('tasks') or [])
    except (OSError, ValueError, AttributeError):
        return 0


def _placeholder(skill) -> bool:
    """A skill written to be revised later says so in its description or first lines (audit AW-007)."""
    return 'a placeholder' in skill.description.lower() or any(line.strip().lower().startswith('placeholder') for line in skill.body.splitlines()[:12])


def skills_list(root: Path, project: str = '') -> dict:
    """Every skill a design agent in this project can use, narrowest scope first, with the problems of the ones that could not be read."""
    found, problems = skills.discover(root, project or None)
    measured = judged()['skills']
    rows = [{'name': skill.name, 'description': skill.description, 'when': list(skill.when), 'tools': list(skill.tools), 'checks': list(skill.checks),
             'uses': list(skill.uses), 'scope': skill.scope, 'folder': _relative(skill.folder, root), 'invocable': skill.invocable,
             'references': list(skill.references), 'placeholder': _placeholder(skill),
             'examples': [{'name': example.name, 'volume_mm3': example.volume_mm3} for example in skill.examples],
             'evals': _eval_state(project, skill.name, root), 'tasks': _tasks(skill), 'judged': measured.get(skill.name, [])}
            for skill in sorted(found.values(), key=lambda item: (item.scope != 'project', item.name))]
    where = skills.project_root(root, project)
    return {'project': project or '', 'skills': rows, 'problems': problems,
            'project_folder': _relative(where, root) if where is not None else '', 'standard_folder': _relative(skills.STANDARD, root)}


def _run(skill: skills.Skill, standard_library: Path, job: jobs.Job) -> list[dict]:
    scratch = Path(tempfile.mkdtemp(prefix='skill-evals-'))
    try:
        library = scratch / 'model_library'
        shutil.copytree(standard_library, library / 'Standard Library')
        rows = []
        for index, example in enumerate(skill.examples):
            if job.cancelled:
                break
            job.update(index / len(skill.examples), f'Building {example.name} ({index + 1} of {len(skill.examples)})')
            rows += skills.run_evals(dataclasses.replace(skill, examples=(example,)), library)
        passed = sum(1 for row in rows if row['pass'])
        job.update(1.0, f'{passed} of {len(rows)} examples build to their declared volume')
        return rows
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def skills_evals_start(root: Path, project: str, name: str) -> dict:
    """Start building every example of one skill and comparing its volume; returns the job. One eval of a skill at a time."""
    _result_path(root, project, str(name or ''))   # a project that is not one is refused before anything runs (PG-008)
    found, _ = skills.discover(root, project or None)
    skill = found.get(str(name or ''))
    if skill is None:
        raise ValueError(f'There is no skill {name!r} here.')
    if not skill.examples:
        raise ValueError(f'The skill {skill.name} has no examples to check. Add complete .mt models under its examples folder, each starting with // expected volume: <number> mm3.')
    standard = Path(root) / 'Standard Library'
    if not standard.is_dir():
        raise ValueError('The Standard Library is not in this library, so the examples cannot be built.')
    def work(job):
        try:
            rows = _run(skill, standard, job)
        except Exception as error:
            _save_result(root, project, skill.name, job, [], f'{type(error).__name__}: {error}')
            raise
        _save_result(root, project, skill.name, job, rows)
        return rows
    job = jobs.MANAGER.submit('skill-evals', f'Evals of {skill.name}', work, exclusive_key=f'skill-evals:{_key(project, skill.name)}')
    _EVALS[_key(project, skill.name)] = job.id
    return {'skill': skill.name, 'evals': _eval_state(project, skill.name, root)}


def skills_evals_read(project: str, name: str, root=None) -> dict:
    return {'skill': name, 'evals': _eval_state(project, name, root)}


def scores() -> dict:
    """The measured benchmark results per model, newest first within a model."""
    try:
        data = json.loads(SCORES.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'benchmarks': {}, 'scores': []}
    rows = sorted(data.get('scores', []), key=lambda row: (row.get('model', ''), row.get('date', '')))
    today = date.today()
    for row in rows:   # how old each score is: a pick made from a month-old score is said to be (audit AW-024)
        try:
            row['age_days'] = (today - date.fromisoformat(str(row.get('date') or ''))).days
        except ValueError:
            row['age_days'] = None
        row['old'] = row['age_days'] is not None and row['age_days'] > OLD_DAYS
    dates = sorted(str(row.get('date')) for row in rows if row.get('date'))
    return {'benchmarks': data.get('benchmarks', {}), 'scores': rows, 'newest': dates[-1] if dates else '', 'old_days': OLD_DAYS}


def models(root: Path, preferred: str = '') -> dict:
    """The model agent runs use, the ladder a stuck run climbs, and the scores of every model measured. Asking Ollama can take a few seconds."""
    from mtstudio.studio import studio_harness, studio_helper_model as roles
    agent = studio_harness.agent_status(root, preferred)
    ladder = []
    if agent['ready']:
        try:
            ladder = [row['model'] for row in roles.escalation_ladder(root, {'base_url': agent['endpoint'], 'model': agent['model']})]
        except Exception:   # Ollama went away between the two calls: no ladder rather than an error
            ladder = []
    return {'agent': agent, 'ladder': ladder, **scores(), 'skill_evals': judged()['models']}


# ---- missions -------------------------------------------------------------------------------------------------------------------------

LIVE_RUNS = {'queued', 'running', 'checking'}
OUTCOME = ('working', 'waiting', 'planned', 'proposed', 'merged', 'rejected', 'failed', 'cancelled', 'answered')   # a mission shows the first of these any of its runs is in


def _node(row: dict, rows: dict, children: dict, parent: dict | None) -> dict:
    link = '' if parent is None else 'asked' if row.get('kind') == 'helper' else 'handed over' if parent.get('continued_by') == row['id'] else 'continued'
    usage = row.get('usage') or {}
    return {'id': row['id'], 'task': row.get('task') or '', 'model': row.get('model') or '', 'status': row.get('status') or '', 'message': row.get('message') or '',
            'created': row.get('created') or '', 'updated': row.get('updated') or '', 'variant': row.get('variant') or 0, 'angle': row.get('angle') or '',
            'mode': row.get('mode') or '', 'kind': row.get('kind') or 'agent', 'link': link, 'steps': row.get('steps') or 0, 'undone': bool(row.get('undone')), 'budget': row.get('budget') or {},
            'usage': {key: usage.get(key, 0) for key in ('edit_steps', 'tool_calls', 'seconds')},
            **({'answer': row.get('summary') or ''} if row.get('kind') == 'helper' else {}),   # a helper's answer is shown in the tree: it has nothing to open
            'children': [_node(rows[child], rows, children, row) for child in sorted(children.get(row['id'], []), key=lambda key: rows[key].get('created') or '')]}


def _walk(node: dict):
    yield node
    for child in node['children']:
        yield from _walk(child)


def missions(root: Path, project: str) -> dict:
    """The project's agent runs as missions: one per ask. Variants of one ask are one mission; a run continued from another (by a person, or handed over to a
    bigger model on its own) sits under the run it continued. Read only: the tree view of the Proposals page."""
    from mtstudio.harness import runs
    listed = runs.listing(root, project)
    rows = {row['id']: row for row in listed}
    children: dict[str, list] = {}
    for row in listed:
        if row.get('parent') in rows:
            children.setdefault(row['parent'], []).append(row['id'])
    roots = [row for row in listed if row.get('parent') not in rows]
    grouped: dict[str, list] = {}
    for row in roots:
        grouped.setdefault(row.get('group') or row['id'], []).append(row)
    result = []
    for key, members in grouped.items():
        members.sort(key=lambda row: row.get('variant') or 0)
        tops = [_node(row, rows, children, None) for row in members]
        every = [node for top in tops for node in _walk(top)]
        statuses = {'working' if node['status'] in LIVE_RUNS else node['status'] for node in every}
        used = {name: round(sum(node['usage'][name] or 0 for node in every), 1) for name in ('edit_steps', 'tool_calls', 'seconds')}
        result.append({'id': key, 'kind': 'variants' if members[0].get('group') else 'single', 'task': members[0].get('task') or '', 'source_path': members[0].get('source_path') or '',
                       'created': min(node['created'] for node in every), 'updated': max(node['updated'] for node in every), 'runs': len(every),
                       'models': sorted({node['model'] for node in every if node['model']}), 'outcome': next((name for name in OUTCOME if name in statuses), 'failed'),
                       'used': used, 'budget_seconds': sum((node['budget'] or {}).get('seconds') or 0 for node in every if node['kind'] not in ('chat', 'step-build', 'helper')),
                       'from_chat': all(node['kind'] in ('chat', 'step-build', 'helper') for node in every), 'tree': tops})   # budget_seconds 0: no limit (runs.DEFAULT_BUDGET)
    result.sort(key=lambda mission: mission['created'], reverse=True)
    return {'project': project, 'missions': result, 'live': any(mission['outcome'] == 'working' for mission in result)}
