"""What agents' builds keep getting wrong, and which skill or tool to improve for it.

Every finished build keeps its quality card (run['quality'], build_quality.py) and every run its trace. `report` reads them across the
projects of the library and gives two lists, most frequent first:

    faults     a kind of fault more than one build ended with or had to be told about: which skill should have prevented it, and whether
               the agents had that skill in front of them (then its words or example do not get through) or not (then it is not picked)
    refusals   a tool that refused the same thing more than once: its form or its message does not tell the agent what to send

Only suggestions, each with the runs behind it. Nothing is changed by itself: a person decides, and edits the skill or tool."""
from __future__ import annotations

import json
import re
from pathlib import Path

from mtstudio.harness import build_quality, runs

LEAST = 2           # seen once is an accident
MAX_RUNS = 400      # the newest of the library
SHOWN = 6           # runs named as evidence

# kind of fault -> (the skill that should prevent it, what to put in it, the tool that could make it impossible or say it at once)
# a kind that is left out is nothing a skill should prevent, so the report passes over it: 'redrawn' is only a note to look at the model at that size
CURE = {
    'no-build': ('repair-a-model', 'building after every feature, and stopping at the first error', ''),
    'sketch-broken': ('sketching', 'a closed outline, checked with sketch_solve before it is extruded', 'sketch_solve'),
    'breaks': ('design-intent', 'placing every hole and rib from a parameter, and a resize before finishing', 'draft_flex'),
    'reshapes': ('design-intent', 'placing every hole and rib from a parameter, and a resize before finishing', 'draft_flex'),
    'stays-behind': ('design-intent', 'placing holes from half the length or a set distance from the end', 'part_hole'),
    'limit': ('configurations-and-variants', 'a range on each parameter that matches what the part can take', ''),
    'warnings': ('repair-a-model', 'reading build warnings before finishing', 'draft_measure'),
    'primitives': ('part-modelling', 'one sketched outline extruded, with hole features', 'part_sketch'),
    'copies': ('part-modelling', 'one feature mirrored or patterned', 'part_pattern'),
    'no-parameters': ('design-intent', 'two to eight named sizes in parameters from the start', ''),
    'unused-parameter': ('design-intent', 'binding each parameter as it is added', ''),
    'used-up-output': ('part-modelling', 'taking the step that was used up out of the outputs', ''),
    'mates': ('assembly-mating', 'one fixed base part and a joint for every other part', 'assembly_attach'),
    'overlap': ('assembly-checks', 'an overlap check after the parts are placed, and moving or cutting what runs into another part', 'assembly_attach'),
    'bearing': ('design-architecture', 'the axle and its two supports for every part that turns', 'product_finish'),
    'mesh': ('design-architecture', 'the centre distance worked out from the teeth, the module and the profile shifts', 'product_finish'),
    'swing': ('assembly-checks', 'a whole turn of every part that turns, past the parts round it', 'product_finish'),
    'uneven-grid': ('design-intent', 'slots placed where the cells they make come out equal', 'part_sketch'),
    'half-used-parameter': ('design-intent', 'every section of a loft written from the parameter that sets the size', 'part_loft'),
    'summed-number': ('design-intent', 'a step measured from the step it sits on, offset by the parameter', 'part_sketch'),
    'left-over': ('model-editing', 'removing the steps a change leaves unused', ''),
    'typed-again': ('design-intent', 'writing inputs.<name> where a parameter\'s number is meant', ''),
    'same-number': ('design-intent', 'a parameter for a size used in several steps', ''),
    'names': ('part-modelling', 'naming each step after what it makes', ''),
}


def _runs(root, projects=None):
    base = Path(root) / 'User Library'
    paths = [path for path in base.glob('*/harness/runs/*.json') if not projects or path.parts[-4] in projects]
    for path in sorted(paths, key=lambda item: item.name, reverse=True)[:MAX_RUNS]:
        try:
            run = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):      # being written, or cut
            continue
        if isinstance(run, dict) and run.get('id') and run.get('status') not in runs_open():
            yield run


def runs_open() -> tuple:
    return 'queued', 'running', 'checking'


def skills_of(run: dict) -> set:
    """The skills the agent had in front of it: handed in the opening, or read."""
    had = set(run.get('skills_given') or [])
    for row in run.get('trace') or []:
        if row.get('tool') == 'skill.read' and row.get('ok'):
            found = re.search(r'"name":\s*"([\w-]+)"', str(row.get('args') or ''))
            if found:
                had.add(found[1])
    return had


def _who(run: dict) -> dict:
    return {'run': run['id'], 'project': run.get('project') or '', 'task': ' '.join(str(run.get('task') or '').split())[:120], 'model': run.get('model') or '', 'date': str(run.get('created') or '')[:10]}


def _plain(message: str) -> str:
    """One refusal without its own names and numbers, so the same one is counted as the same."""
    text = re.sub(r'\'[^\']*\'|"[^"]*"|`[^`]*`', '…', str(message))
    text = re.sub(r'(?<!\w)[-+]?\d+(?:\.\d+)?', 'n', text)
    return ' '.join(re.split(r'(?<=[.!?])\s', ' '.join(text.split()))[0].split())[:140]


def _times(count: int, word: str) -> str:
    return f'{count} {word}' + ('' if count == 1 else 's')


def _fault_row(kind: str, seen: list, known: set) -> dict:
    level, title, why, _ = build_quality.KINDS[kind]
    skill, words, tool = CURE[kind]
    builds = len(seen)
    had = sum(1 for run, _ in seen if skill in skills_of(run))
    left = sum(1 for _, rows in seen if any(not row.get('mended') for row in rows))
    if skill not in known:
        change = f'There is no skill {skill} here: write one that shows {words}.'
    elif had * 2 >= builds:
        change = f'The agents had the skill {skill} in {had} of these {builds} builds and still did it: show {words} in its worked example, not only in its text.'
    else:
        change = f'The skill {skill} was in front of the agent in {f"only {had}" if had else "none"} of these {builds} builds: add the words of these tasks to its "when" line, or let the skills that were picked use it.'
    stayed = sum(1 for run, _ in seen if any(row.get('kind') == kind and not row.get('mended') for row in (run.get('quality') or {}).get('told') or []))
    if tool and stayed:
        change += f' {_times(stayed, "build")} kept the fault after being told: see whether {tool} can do it right by itself, or say it in its answer.'
    return {'kind': kind, 'level': level, 'title': title, 'why': why, 'builds': builds, 'left': left, 'mended': builds - left, 'skill': skill, 'skill_had': had, 'tool': tool if stayed else '', 'suggestion': change,
            'models': sorted({run.get('model') or '' for run, _ in seen} - {''}), 'evidence': [{**_who(run), 'where': rows[0].get('where') or []} for run, rows in seen[:SHOWN]]}


def report(root, projects=None) -> dict:
    from mtstudio.harness import skills
    found, _ = skills.discover(root)
    by_kind, by_tool, read, judged, clean, scores = {}, {}, 0, 0, 0, []
    for run in _runs(root, projects):
        read += 1
        card = run.get('quality')
        if isinstance(card, dict) and isinstance(card.get('faults'), list):
            judged += 1
            scores.append(card.get('score') or 0)
            rows: dict = {}
            for row in card['faults']:
                if not row.get('old') and row.get('kind') in CURE:
                    rows.setdefault(row['kind'], []).append({'where': row.get('where') or [], 'mended': False})
            for row in card.get('told') or []:
                if row.get('mended') and row.get('kind') in CURE:
                    rows.setdefault(row['kind'], []).append({'where': row.get('where') or [], 'mended': True})
            clean += not rows
            for kind, places in rows.items():
                by_kind.setdefault(kind, []).append((run, places))
        for row in run.get('trace') or []:
            if row.get('ok') is False:
                said = str(row.get('result') or '').strip()
                repeat = said.startswith('repeat refused: ')
                key = row.get('tool') or '', _plain(said.removeprefix('repeat refused: '))
                by_tool.setdefault(key, []).append((run, said, repeat))
    faults = [_fault_row(kind, seen, set(found)) for kind, seen in by_kind.items() if len(seen) >= LEAST]
    faults.sort(key=lambda row: (-row['builds'] * build_quality.OFF[row['level']], row['title']))
    refusals = []
    for (tool, plain), seen in by_tool.items():
        if len(seen) < LEAST or not plain:
            continue
        builds = list({run['id']: run for run, _, _ in seen}.values())
        again = any(repeat for _, _, repeat in seen) or len(builds) < len(seen)
        refusals.append({'tool': tool.replace('.', '_'), 'said': plain, 'times': len(seen), 'builds': len(builds), 'example': seen[0][1].removeprefix('repeat refused: ')[:300],
                         'suggestion': ('The same agent was refused again after reading this: the message does not get it past the problem. Let it name the exact form or value to send, or let the tool take what was sent.'
                                        if again else 'Different agents run into this: show the right form in the tool\'s description or example.'),
                         'models': sorted({run.get('model') or '' for run in builds} - {''}), 'evidence': [_who(run) for run in builds[:SHOWN]]})
    refusals.sort(key=lambda row: (-row['times'], row['tool']))
    return {'runs': read, 'judged': judged, 'clean': clean, 'mean_score': round(sum(scores) / len(scores)) if scores else None,
            'once': sum(1 for seen in by_kind.values() if len(seen) < LEAST) + sum(1 for seen in by_tool.values() if len(seen) < LEAST),
            'faults': faults, 'refusals': refusals[:30]}


def markdown(data: dict) -> str:
    """The report as text a person can paste into a task or an issue."""
    lines = ['# What the builds show', '', f'{_times(data["runs"], "run")} read, {data["judged"]} with a build quality card'
             + (f', mean score {data["mean_score"]}.' if data['mean_score'] is not None else '.')]
    if data['faults']:
        lines += ['', '## Skills to improve']
        for row in data['faults']:
            lines += ['', f'- **{row["title"]}** ({_times(row["builds"], "build")}, {row["left"]} kept it). {row["suggestion"]}',
                      '  Runs: ' + '; '.join(f'{item["run"]} in {item["project"]}' for item in row['evidence'])]
    if data['refusals']:
        lines += ['', '## Tools to improve']
        for row in data['refusals']:
            lines += ['', f'- **{row["tool"]}** refused {_times(row["times"], "time")} in {_times(row["builds"], "run")}: {row["example"]}', f'  {row["suggestion"]}']
    if not data['faults'] and not data['refusals']:
        lines += ['', 'Nothing happened more than once yet.']
    return '\n'.join(lines) + '\n'

