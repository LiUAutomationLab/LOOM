"""Make a skill from accepted runs: a person picks 2 to 5 applied proposals of a project and gets a draft skill folder to edit and save.

The draft is worked out from the runs alone, with no model: the `when` words are the words the tasks share, the Method lists the steps
the runs had in common (read from their edit scripts, or from their model diffs when a Chat change kept only its text), each run becomes
a worked example under references/ (its task and an excerpt of the resulting MT), and evals/evals.json holds each run's task with what
it measured as the expected result. When a run kept the whole resulting model and its volume (a Chat change), that model is also an
example (`examples/*.mt` with `// expected volume:`), so the skill's "Run evals" button (studio_agents.skills_evals_start) can build it.

Nothing is written by `draft`: the person edits the text on the Skills page and `save` writes the folder to the project's skills
(`<project>/harness/skills/<name>/`, skills.project_root), where the design agent finds it. `save` never overwrites a skill.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import runs, skills

MIN_RUNS, MAX_RUNS = 2, 5
MAX_FILE = 200_000          # characters of one file a person may save
MAX_FILES = 20
EXCERPT_LINES = 40
EVAL_CHECKS = ('builds', 'bodies', 'volume_mm3', 'tree_issues', 'mate_issues', 'fastener_failures', 'interference', 'flex', 'keeps', 'questions', 'requirements')   # as tools/skill_evals.CHECKS
FILE = re.compile(r'^(SKILL\.md|evals/evals\.json|evals/triggers\.json|references/[a-z0-9][a-z0-9_-]{0,80}\.md|examples/[A-Za-z0-9_][A-Za-z0-9_-]{0,80}\.mt)$')
COMMON = frozenset('add build change set new put give edit want need mm cm deg degree model part one two three'.split())   # words every task has
MODULE = re.compile(r'^\s*module\s+([\w.]+)\s+(\w+)\s*;', re.M)
TOOLS = ['mt.describe_class', 'mt.find_class', 'draft.insert', 'draft.verify', 'draft.measure', 'skill.read']
CHECKS = ['model.builds', 'geometry.mass.volume']


def _applied(run: dict) -> bool:
    applied = run.get('applied') or {}
    return run.get('status') == 'merged' and bool(applied) and not applied.get('rejected')


def applied_runs(root, project: str) -> list[dict]:
    """The project's applied proposals, newest first: what the person can make a skill from."""
    briefs.project_folder(Path(root), project)
    rows = []
    for row in runs.listing(root, project):
        if row.get('status') != 'merged':
            continue
        try:
            run = runs.read(root, project, row['id'])
        except ValueError:
            continue
        if _applied(run):
            rows.append({'id': run['id'], 'task': run.get('task') or '', 'date': (run['applied'].get('at') or run.get('updated') or '')[:10],
                         'kind': run.get('kind') or 'agent', 'source_path': run.get('source_path') or '', 'steps': len(run.get('script') or [])})
    return rows


# ---- reading one run ----------------------------------------------------------------------------------------------------------------

def _final_source(root, run: dict) -> tuple[str, str]:
    """(the MT the run left, where it came from): the proposed model a Chat change kept, else the model file as it is now."""
    if run.get('proposed_source'):
        return run['proposed_source'], 'proposed'
    try:
        path = (Path(root).resolve() / run.get('source_path', '')).resolve()
        if briefs.project_folder(Path(root), run['project']) in path.parents and path.suffix == '.mt' and path.is_file():
            return path.read_text(encoding='utf-8'), 'current'
    except (OSError, ValueError):
        pass
    return '', ''


def _types(source: str) -> dict:
    return {name: kind for kind, name in MODULE.findall(source or '')}


def _verb(command: str) -> str:
    return {'module.insert': 'Add', 'module.edit': 'Set the inputs of', 'module.remove': 'Remove', 'module.rename': 'Rename'}.get(command, command)


def steps_of(run: dict, source: str) -> list[dict]:
    """The run's steps as {key, command, cls, inputs}: from its edit script, or from its model diff when it has no script."""
    types = _types(source)
    rows = []
    for step in run.get('script') or []:
        params = step.get('params') or {}
        name = str(params.get('name') or '')
        cls = str(params.get('class') or types.get(name) or '')
        rows.append({'command': str(step.get('command') or ''), 'cls': cls, 'name': name, 'inputs': sorted((params.get('bindings') or {}).keys())})
    if not rows:
        diff = run.get('diff') or {}
        for key, command in (('added', 'module.insert'), ('changed', 'module.edit'), ('removed', 'module.remove')):
            for item in diff.get(key) or []:
                if (item.get('kind') or 'Module') == 'Module':
                    name = str(item.get('symbol') or '').rsplit('.', 1)[-1]
                    inputs = sorted({str(slot.get('slot') or '').rsplit('.', 1)[-1] for slot in diff.get('bindings') or []
                                     if str(slot.get('slot') or '').startswith(f'{item.get("symbol")}.')})
                    rows.append({'command': command, 'cls': str(item.get('type') or types.get(name) or ''), 'name': name, 'inputs': inputs})
    for row in rows:
        row['key'] = f'{row["command"]} {row["cls"]}'.strip()
    return rows


def excerpt(source: str, names: list[str]) -> str:
    """The lines of the MT that declare or set the modules a run touched (up to EXCERPT_LINES)."""
    wanted = {name for name in names if name}
    lines = []
    for line in (source or '').replace('\r\n', '\n').split('\n'):
        text = line.strip()
        found = MODULE.match(line)
        if (found and found.group(2) in wanted) or any(text.startswith(f'{name}.') for name in wanted):
            lines.append(text)
    if len(lines) > EXCERPT_LINES:
        lines = lines[:EXCERPT_LINES] + [f'// ... {len(lines) - EXCERPT_LINES} more lines']
    return '\n'.join(lines)


# ---- the draft ------------------------------------------------------------------------------------------------------------------------

def _when(tasks: list[str]) -> list[str]:
    """The words at least two tasks share (each counted once per task), most shared first; the commonest words of one task if none."""
    per_task = [list(dict.fromkeys(word for word in skills._terms(task) if word not in COMMON and not any(ch.isdigit() for ch in word) and len(word) > 2))
                for task in tasks]
    counts = Counter(word for words in per_task for word in words)
    shared = [word for word, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])) if count >= 2]
    if not shared:
        shared = [word for words in per_task for word in words[:3]]
    return list(dict.fromkeys(shared))[:8] or ['change']


def _name(when: list[str]) -> str:
    stem = '-'.join(re.sub(r'[^a-z0-9]', '', word) for word in when[:3]).strip('-')
    name = re.sub(r'-+', '-', stem)[:50].strip('-')
    return name if skills.NAME.match(name or '') else 'skill-from-runs'


def _common(per_run: list[list[dict]]) -> tuple[list[dict], list[dict]]:
    """(steps every run took, steps only some of them took), each {key, label, runs, inputs}, in the order the runs took them."""
    places: dict[str, list[float]] = {}
    seen_in: Counter = Counter()
    inputs: dict[str, set] = {}
    sample: dict[str, dict] = {}
    for steps in per_run:
        for index, step in enumerate(steps):
            places.setdefault(step['key'], []).append(index / max(1, len(steps)))
            inputs.setdefault(step['key'], set()).update(step['inputs'])
            sample.setdefault(step['key'], step)
        for key in {step['key'] for step in steps}:
            seen_in[key] += 1

    def row(key):
        step = sample[key]
        label = f'{_verb(step["command"])} {"a " + step["cls"] if step["cls"] else "a module"}'
        if inputs[key]:
            label += f' (inputs: {", ".join(sorted(inputs[key])[:8])})'
        return {'key': key, 'label': label, 'runs': seen_in[key], 'inputs': sorted(inputs[key])}

    order = sorted(places, key=lambda key: (sum(places[key]) / len(places[key]), key))
    every = [row(key) for key in order if seen_in[key] == len(per_run)]
    some = [row(key) for key in order if 1 < seen_in[key] < len(per_run)]
    return every, some


def _expect(run: dict) -> dict:
    after = ((run.get('measures') or {}).get('after')) or {}
    expect = {'builds': True}
    if isinstance(after.get('bodies'), int):
        expect['bodies'] = after['bodies']
    if isinstance(after.get('volume_mm3'), (int, float)) and after['volume_mm3'] > 0:
        expect['volume_mm3'] = [round(float(after['volume_mm3']), 1), 0.5]
    return expect


def _checks(run: dict) -> list[dict]:
    verdicts = ((run.get('after') or {}).get('verdicts')) or []
    return [{key: row.get(key) for key in ('id', 'title', 'verdict', 'value', 'unit')} for row in verdicts if isinstance(row, dict)][:20]


def _example_name(source: str) -> str:
    found = re.search(r'^\s*MT\s+([A-Za-z_]\w*)\s*\{', source or '', re.M)
    return found.group(1) if found else ''


def draft(root, project: str, run_ids, name: str = '') -> dict:
    """A draft skill folder from 2 to 5 applied runs of the project: {name, folder, files: {relative path: text}, runs, steps}. Writes nothing."""
    briefs.project_folder(Path(root), project)
    if not isinstance(run_ids, list) or not all(isinstance(item, str) for item in run_ids):
        raise ValueError('Pick the applied runs to make the skill from.')
    run_ids = list(dict.fromkeys(run_ids))
    if not MIN_RUNS <= len(run_ids) <= MAX_RUNS:
        raise ValueError(f'Pick {MIN_RUNS} to {MAX_RUNS} applied runs: a skill is what several accepted runs had in common.')
    picked = []
    for run_id in run_ids:
        run = runs.read(root, project, run_id)   # refuses a malformed id or a run that is not there
        if not _applied(run):
            raise ValueError(f'Run {run_id} was not applied ({run.get("status")}); only accepted runs make a skill.')
        picked.append(run)
    picked.sort(key=lambda run: run.get('created') or '')
    sources = [_final_source(root, run) for run in picked]
    per_run = [steps_of(run, source) for run, (source, _) in zip(picked, sources)]
    tasks = [run.get('task') or '' for run in picked]
    when = _when(tasks)
    name = str(name or '').strip().lower() or _name(when)
    if not skills.NAME.match(name):
        raise ValueError('A skill name is lower-case letters, digits and hyphens, such as hole-patterns.')
    every, some = _common(per_run)
    classes = list(dict.fromkeys(step['cls'] for steps in per_run for step in steps if step['cls']))

    description = (f'How this project did {len(picked)} accepted changes like "{tasks[0][:120]}". '
                   f'Use when a task asks for {", ".join(when[:5])}.').replace('\n', ' ')[:skills.DESCRIPTION_LIMIT]
    files: dict[str, str] = {}
    references, examples, eval_tasks = [], [], []
    for number, (run, (source, origin), steps) in enumerate(zip(picked, sources, per_run), start=1):
        ref = f'run-{number}'
        cut = excerpt(source, [step['name'] for step in steps])
        note = ('the model the run proposed' if origin == 'proposed' else
                f'the model file {run.get("source_path")} as it is now (it may have changed since)' if origin == 'current' else 'no model was kept')
        lines = [f'# Worked example {number}: {run.get("task") or ""}', '',
                 f'Run {run["id"]} ({run.get("kind") or "agent"}), applied {(run["applied"].get("at") or "")[:10]} to `{run.get("source_path")}`.', '',
                 '## Steps', ''] + [f'{index}. {_verb(step["command"])} `{step["cls"] or step["name"]}`' + (f' {step["name"]}' if step['cls'] and step['name'] else '')
                                    + (f' (inputs: {", ".join(step["inputs"])})' if step['inputs'] else '') for index, step in enumerate(steps, start=1)]
        if not steps:
            lines.append('The run kept no steps.')
        lines += ['', f'## Resulting MT (excerpt from {note})', '', '```mt', cut or '// the run changed no module this excerpt can show', '```', '']
        files[f'references/{ref}.md'] = '\n'.join(lines)
        references.append((ref, run.get('task') or ''))
        expect = _expect(run)
        example = _example_name(source)
        if origin == 'proposed' and 'volume_mm3' in expect and example and f'examples/{example}.mt' not in files:
            files[f'examples/{example}.mt'] = (f'// expected volume: {expect["volume_mm3"][0]} mm3\n// From run {run["id"]}: {(run.get("task") or "")[:200]}\n'
                                               + source.replace('\r\n', '\n').rstrip('\n') + '\n')
            examples.append(example)
        eval_tasks.append({'id': ref, 'prompt': run.get('task') or '', 'expect': expect, 'run': run['id'],
                           'why': f'Measured when run {run["id"]} was applied.' if len(expect) > 1 else f'Run {run["id"]} kept no measurement; only "it builds" is expected.',
                           'checks': _checks(run)})

    method = [f'{index}. {step["label"]}' for index, step in enumerate(every, start=1)] or ['The runs had no step in common: read the worked examples and keep what fits.']
    body = [f'# {name.replace("-", " ").capitalize()}', '',
            f'Made from {len(picked)} accepted runs of {project}. A draft: edit it before saving.', '',
            '## Method', '', 'The steps every one of these runs took, in the order they took them:', ''] + method
    if some:
        body += ['', 'Some of the runs also:', ''] + [f'- {step["label"]} ({step["runs"]} of {len(picked)} runs)' for step in some]
    if classes:
        body += ['', '## Classes used', '', ', '.join(f'`{cls}`' for cls in classes[:20])]
    body += ['', '## Worked examples', '', 'Read one with `skill_read` and `reference=<name>`:', '']
    body += [f'- `{ref}`: {task[:160]}' for ref, task in references]
    if examples:
        body += ['', 'Complete models that build: ' + ', '.join(f'`examples/{item}.mt`' for item in examples) + '.']
    front = ['---', f'name: {name}', f'description: {description}', f'when: [{", ".join(when)}]', f'tools: [{", ".join(TOOLS)}]', f'checks: [{", ".join(CHECKS)}]', '---']
    files['SKILL.md'] = '\n'.join(front + body) + '\n'
    files['evals/evals.json'] = json.dumps({'skill': name, 'tasks': eval_tasks}, indent=2, ensure_ascii=False) + '\n'
    where = skills.project_root(root, project)
    return {'name': name, 'folder': f'User Library/{project}/{"/".join(skills.PROJECT)}/{name}', 'exists': bool(where and (where / name).exists()),
            'files': dict(sorted(files.items(), key=lambda item: (item[0] != 'SKILL.md', item[0]))), 'when': when,
            'steps': every, 'some_steps': some, 'runs': [run['id'] for run in picked]}


# ---- saving ---------------------------------------------------------------------------------------------------------------------------

def _check_evals(text: str) -> None:
    try:
        data = json.loads(text)
    except ValueError as error:
        raise ValueError(f'evals/evals.json is not JSON: {error}') from None
    tasks = data.get('tasks') if isinstance(data, dict) else None
    if not isinstance(tasks, list):
        raise ValueError('evals/evals.json holds {"skill": ..., "tasks": [...]}.')
    for task in tasks:
        if not isinstance(task, dict) or not isinstance(task.get('prompt'), str) or not isinstance(task.get('expect'), dict):
            raise ValueError('Each eval task has a prompt and an expect object.')
        unknown = set(task['expect']) - set(EVAL_CHECKS)
        if unknown:
            raise ValueError(f'An eval expects {", ".join(sorted(unknown))}, which no check measures ({", ".join(EVAL_CHECKS)}).')


def _check_triggers(text: str) -> None:
    try:
        data = json.loads(text)
    except ValueError as error:
        raise ValueError(f'evals/triggers.json is not JSON: {error}') from None
    if not isinstance(data, dict) or not all(isinstance(data.get(key), list) and all(isinstance(row, str) for row in data[key]) for key in ('pick', 'skip')):
        raise ValueError('evals/triggers.json holds {"skill": ..., "pick": [tasks], "skip": [tasks]}.')


def save(root, project: str, name: str, files) -> dict:
    """Write a reviewed draft as the project's skill `<project>/harness/skills/<name>/`. Refuses a name in use, a file outside the folder,
    and a SKILL.md, example or evals file the skill loader would not read."""
    briefs.project_folder(Path(root), project)
    base = skills.project_root(root, project)
    name = str(name or '').strip()
    if base is None or not skills.NAME.match(name):
        raise ValueError('A skill name is lower-case letters, digits and hyphens, such as hole-patterns.')
    if not isinstance(files, dict) or 'SKILL.md' not in files or len(files) > MAX_FILES:
        raise ValueError(f'A skill has a SKILL.md and at most {MAX_FILES} files.')
    folder = (base / name).resolve()
    if folder.parent != base.resolve():
        raise ValueError('That skill name leaves the project skills folder.')
    if folder.exists():
        raise ValueError(f'The project already has a skill {name}: choose another name (an existing skill is never overwritten).')
    clean = {}
    for path, text in files.items():
        if not isinstance(path, str) or not FILE.match(path) or not isinstance(text, str):
            raise ValueError(f'{path!r} is not a file a skill holds (SKILL.md, references/*.md, examples/*.mt, evals/evals.json, evals/triggers.json).')
        if len(text) > MAX_FILE:
            raise ValueError(f'{path} is longer than {MAX_FILE} characters.')
        target = (folder / path).resolve()
        if folder not in target.parents:
            raise ValueError(f'{path} leaves the skill folder.')
        clean[target] = text.replace('\r\n', '\n')
        if path.startswith('examples/') and not skills.VOLUME.search(text):
            raise ValueError(f'{path} does not start with "// expected volume: <number> mm3", so its eval could not check it.')
        if path == 'evals/evals.json':
            _check_evals(text)
        if path == 'evals/triggers.json':
            _check_triggers(text)
    meta, _ = skills.parse(files['SKILL.md'], f'project skill {name}/SKILL.md')
    skills.validate(meta, f'project skill {name}/SKILL.md', name)
    try:
        for target, text in clean.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding='utf-8', newline='\n')
        skill = skills.load(folder, 'project')
    except Exception:
        import shutil
        shutil.rmtree(folder, ignore_errors=True)   # half a skill is never left behind
        raise
    return {'name': skill.name, 'folder': f'User Library/{project}/{"/".join(skills.PROJECT)}/{name}', 'files': sorted(path for path in files),
            'examples': [example.name for example in skill.examples]}
