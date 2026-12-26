"""Run outcomes over time, and a trace export (audit HB-031).

`stats(root, project, by)` reads every run of a project (harness/runs/*.json) and groups them by model, kind, skill or week: how many runs,
how they ended (proposed, applied, rejected, failed or stopped), the guard codes met most often, the median seconds and the tokens. So a
person can see that one model with one skill fails its checks most of the time this week.

`export(root, project)` writes the runs as JSON Lines, one line per run and one per tool call of its trace, for a notebook or a trace tool
(each line says its kind: 'run' or 'call'). Nothing here changes a run.

    python -m mtstudio.harness.run_stats <Project> [--by model|kind|skill|week] [--export out.jsonl] [--library model_library]
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path

BY = ('model', 'kind', 'skill', 'week')
ENDS = {'proposed': 'proposed', 'merged': 'applied', 'rejected': 'rejected', 'failed': 'failed', 'cancelled': 'stopped', 'answered': 'answered'}


def _runs(root, project: str) -> list[dict]:
    from mtstudio.harness import runs
    out = []
    for path in sorted(runs.folder(root, project).glob('*.json')):
        try:
            out.append(json.loads(path.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            continue
    return out


def _week(run: dict) -> str:
    try:
        year, week, _ = datetime.fromisoformat(str(run.get('created') or '')[:19]).isocalendar()
    except ValueError:
        return 'unknown'
    return f'{year}-W{week:02d}'


def _keys(run: dict, by: str) -> list[str]:
    if by == 'model':
        return [run.get('model') or 'unknown']
    if by == 'kind':
        return [run.get('kind') or 'agent']
    if by == 'week':
        return [_week(run)]
    skills = [row.get('name') if isinstance(row, dict) else str(row) for row in run.get('skills_given') or []]
    return [name for name in skills if name] or ['(no skill)']


def stats(root, project: str, by: str = 'model') -> dict:
    """The project's runs grouped `by` model, kind, skill or week: counts by how they ended, top guard codes, median seconds, tokens."""
    if by not in BY:
        raise ValueError(f'Group by one of: {", ".join(BY)}.')
    groups: dict = {}
    for run in _runs(root, project):
        if run.get('status') in ('queued', 'running', 'checking', 'waiting'):
            continue
        for key in _keys(run, by):
            groups.setdefault(key, []).append(run)
    rows = []
    for key, group in groups.items():
        ends = Counter(ENDS.get(run.get('status'), run.get('status') or 'unknown') for run in group)
        guards = Counter(row.get('code') for run in group for row in run.get('guards') or [] if isinstance(row, dict) and row.get('level') == 'fail' and row.get('code'))
        seconds = [float((run.get('usage') or {}).get('seconds') or 0) for run in group]
        tokens = sum(int((run.get('usage') or {}).get('tokens_in') or 0) + int((run.get('usage') or {}).get('tokens_out') or 0) for run in group)
        good = ends.get('proposed', 0) + ends.get('applied', 0) + ends.get('answered', 0)
        rows.append({'key': key, 'runs': len(group), 'ends': dict(ends), 'good_share': round(good / len(group), 2),
                     'top_guards': [{'code': code, 'count': count} for code, count in guards.most_common(3)],
                     'median_seconds': round(statistics.median(seconds), 1) if seconds else 0.0, 'tokens': tokens})
    rows.sort(key=lambda row: row['key'], reverse=by == 'week')
    if by != 'week':
        rows.sort(key=lambda row: -row['runs'])
    return {'project': project, 'by': by, 'rows': rows}


def export(root, project: str, out: Path) -> int:
    """The project's runs as JSON Lines: one 'run' line each (what it was asked, how it ended, its usage and guards) and one 'call' line
    per tool call of its trace. Returns the number of lines."""
    lines = 0
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8') as handle:
        for run in _runs(root, project):
            head = {'kind': 'run', 'run': run.get('id'), 'project': project, 'model': run.get('model'), 'run_kind': run.get('kind') or 'agent',
                    'task': run.get('task'), 'status': run.get('status'), 'created': run.get('created'), 'updated': run.get('updated'),
                    'usage': run.get('usage') or {}, 'budget': run.get('budget') or {}, 'guards': [row.get('code') for row in run.get('guards') or [] if isinstance(row, dict)],
                    'skills': [row.get('name') if isinstance(row, dict) else row for row in run.get('skills_given') or []], 'steps': len(run.get('script') or [])}
            handle.write(json.dumps(head, ensure_ascii=False, default=str) + '\n')
            lines += 1
            for call in run.get('trace') or []:
                handle.write(json.dumps({'kind': 'call', 'run': run.get('id'), **call}, ensure_ascii=False, default=str) + '\n')
                lines += 1
    return lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Run outcomes over time for a project, or its runs as JSON Lines.')
    parser.add_argument('project')
    parser.add_argument('--by', choices=BY, default='model')
    parser.add_argument('--export', default='')
    parser.add_argument('--library', default='model_library')
    args = parser.parse_args(argv)
    root = Path(args.library).resolve()
    if args.export:
        print(f'{export(root, args.project, Path(args.export))} lines written to {args.export}')
        return 0
    for row in stats(root, args.project, args.by)['rows']:
        ends = ', '.join(f'{name} {count}' for name, count in sorted(row['ends'].items()))
        guards = ', '.join(f"{guard['code']} {guard['count']}" for guard in row['top_guards'])
        print(f"{row['key']:<28} {row['runs']:>4} runs  {int(row['good_share'] * 100):>3}% good  {ends}  median {row['median_seconds']} s"
              + (f"  {row['tokens']:,} tokens" if row['tokens'] else '') + (f'  guards: {guards}' if guards else ''))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
