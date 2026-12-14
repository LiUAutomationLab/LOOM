"""The request set for stages 1 and 2 (docs/harness/23, build steps 1 and 2): does the Chat understand what is asked, and start from
the right library part?

Each request in tests/fixtures/request_set.json runs through request_record.understand, then product_tree.propose. The grade comes
from the record and the tree, never from a model:

  deliverables   the set of deliverables is the expected set
  documents      the set of document kinds is the expected set
  root           the tree's top node is the expected kind (or there is no tree, for changes, questions and documents of the open model)
  source         the top node starts from the library (library or variant) or is new, as expected
  project        a start comes from the expected library project
  stated         every expected stated size came back stated (recall); a size the person did not write is never stated (the checks)

    python -m mtstudio.harness.request_bench --model qwen4:35b-a3b --json out.json
    python -m mtstudio.harness.request_bench --model qwen4:35b-a3b --only P06 A01 --think low
    python -m mtstudio.harness.request_bench --table out.json [b.json ...]

Run it alone on the GPU (models side by side thrash).
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from mtstudio.harness import product_tree, request_record

REPO = Path(__file__).resolve().parents[2]
SET = REPO / 'tests' / 'fixtures' / 'request_set.json'
CHECKS = ('deliverables', 'documents', 'root', 'source', 'project', 'stated')


def load(only=None) -> list[dict]:
    rows = json.loads(SET.read_text(encoding='utf-8'))['requests']
    return [row for row in rows if not only or row['id'] in only]


def grade(case: dict, record: dict, tree: dict | None) -> dict:
    expect, out = case['expect'], {}
    out['deliverables'] = set(record['deliverables']) == set(expect['deliverables'])
    out['documents'] = set(record['documents']) == set(expect['documents'])
    nodes = [node for node in (tree or {}).get('nodes', []) if node['kind'] != 'document']
    top = next((node for node in nodes if not node['parent']), None)
    if expect.get('root') is None:
        out['root'] = top is None or (tree or {}).get('telemetry', {}).get('raw', {}).get('nodes', [{}])[0].get('id') == 'model'
    else:   # asking "one part or an assembly?" when the tree and the record disagree is right too: the person decides
        asked = top is not None and any(q['topic'] == 'deliverable' and q['about'] == top['id'] for q in (tree or {}).get('questions') or [])
        out['root'] = bool(top) and (top['kind'] == expect['root'] or asked)
    if expect.get('source'):
        starts = top is not None and top['source'] in ('library', 'variant')
        out['source'] = starts if expect['source'] == 'start' else (top is not None and top['source'] == 'new')
    if expect.get('project'):
        out['project'] = top is not None and top['library'].split('.')[0] == expect['project']
    stated = [row['value'] for row in record['sizes'] if row['status'] == 'stated']
    out['stated'] = all(any(abs(value - want) <= 0.05 for value in stated) for want in expect.get('stated') or [])
    return out


def run_case(case: dict, client, root: Path) -> dict:
    context, started = case.get('context') or {}, time.monotonic()
    try:
        record = request_record.understand(client, case['text'], context)
        tree = product_tree.propose(client, root, record, context)
        checks, error = grade(case, record, tree), ''
    except Exception as problem:   # noqa: BLE001  (a crash is a miss on every check, with its words kept)
        record, tree, checks, error = None, None, {key: False for key in CHECKS}, f'{type(problem).__name__}: {problem}'[:300]
    return {'id': case['id'], 'pass': all(checks.values()), 'checks': checks, 'seconds': round(time.monotonic() - started, 1), 'error': error,
            'model': getattr(client, 'model', ''), 'record': record and {key: record[key] for key in ('deliverables', 'documents', 'subject', 'like', 'sizes', 'questions', 'issues')},
            'tree': tree and {key: tree[key] for key in ('nodes', 'questions', 'issues', 'candidates')}}


def table(rows: list[dict]) -> str:
    lines, by_model = [], {}
    for row in rows:
        by_model.setdefault(row['model'], []).append(row)
    for model, items in by_model.items():
        lines.append(f'{model}: {sum(row["pass"] for row in items)}/{len(items)} pass, median {sorted(row["seconds"] for row in items)[len(items) // 2]} s')
        for check in CHECKS:
            graded = [row['checks'][check] for row in items if check in row['checks']]
            lines.append(f'  {check:13} {sum(graded)}/{len(graded)}')
        for group in ('P', 'A', 'D', 'C', 'Q'):
            members = [row for row in items if row['id'].startswith(group)]
            if members:
                lines.append(f'  {group}: {sum(row["pass"] for row in members)}/{len(members)}')
        asked = [len((row['record'] or {}).get('questions') or []) + len((row['tree'] or {}).get('questions') or []) for row in items]
        lines.append(f'  questions per request: mean {sum(asked) / max(1, len(asked)):.1f}, none on {asked.count(0)}')
        for row in items:
            if not row['pass']:
                lines.append(f'  MISS {row["id"]}: ' + ', '.join(key for key, ok in row['checks'].items() if not ok) + (f' ({row["error"]})' if row['error'] else ''))
    return '\n'.join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--model', default='qwen4:35b-a3b')
    parser.add_argument('--base-url', default='http://127.0.0.1:11434')
    parser.add_argument('--think', default='', help='low, medium, high, or empty for none')
    parser.add_argument('--only', nargs='*')
    parser.add_argument('--json')
    parser.add_argument('--table', nargs='*')
    args = parser.parse_args(argv)
    if args.table:
        print(table([row for path in args.table for row in json.loads(Path(path).read_text(encoding='utf-8'))]))
        return 0
    from mtstudio.harness.model_answerer import OllamaClient
    client = OllamaClient(args.base_url, args.model, think=args.think or False, timeout=600, context=16384)
    rows = []
    for case in load(args.only):
        rows.append(run_case(case, client, REPO / 'model_library'))
        row = rows[-1]
        print(row['id'], 'PASS' if row['pass'] else 'MISS', {key: ok for key, ok in row['checks'].items() if not ok} or '', f'{row["seconds"]} s', row['error'], flush=True)
        if args.json:
            Path(args.json).write_text(json.dumps(rows, indent=1), encoding='utf-8')
    print(table(rows))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
