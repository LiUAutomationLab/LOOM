"""Watched values: numbers of a model a person wants to keep an eye on, each with the range it must stay in.

Other CAD programs call these sensors. A watch names one quantity of one evaluator (the mass, the thinnest wall, the gap between two parts, a tolerance
stack's smallest result), so anything the Studio can measure can be watched, and the same evaluators the Brief and the agents use do the measuring.
After each change of the model the Studio measures them again and says which left their range. They are kept with the project in
`<project>/harness/watches.json`; the agents read them (`watch.values`) and no agent tool writes them.

A watch differs from a requirement of the Brief: it is a person's own alarm while they model, not something the design must prove.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

from mtstudio.harness import brief as briefs

FILE = ('harness', 'watches.json')
LIMIT = 40


def clean(row) -> dict:
    from mtstudio.harness import builtin  # noqa: F401  (registers the evaluators)
    from mtstudio.harness import evaluators
    if not isinstance(row, dict) or not str(row.get('file') or '').strip():
        raise ValueError('A watched value needs the model it belongs to.')
    evaluator = evaluators.get(str(row.get('evaluator') or ''))
    if evaluator.id == 'watch.values':
        raise ValueError('The watched values cannot watch themselves.')
    output = next((item for item in evaluator.outputs if item.quantity == row.get('quantity')), None)
    if output is None or output.kind == 'text':
        raise ValueError(f'{evaluator.label} reports no value {row.get("quantity")!r} that can be watched.')
    args = {key: value for key, value in (row.get('args') or {}).items() if value not in (None, '')}
    evaluators._arguments(evaluator, args)
    out = {'name': str(row.get('name') or '').strip()[:80] or f'{evaluator.label}: {output.quantity.replace("_", " ")}', 'file': str(row['file']).replace('\\', '/'),
           'evaluator': evaluator.id, 'quantity': output.quantity, **({'args': args} if args else {})}
    if output.kind == 'bool':
        return {**out, 'wanted': row.get('wanted') is not False}
    for key in ('low', 'high'):
        value = row.get(key)
        if value is None or value == '':
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError('A limit must be a number.')
        out[key] = float(value)
    if out.get('low', -math.inf) > out.get('high', math.inf):
        raise ValueError('The lowest value allowed is above the highest.')
    return out


def _file(root, project) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*FILE)


def read(root, project, file: str | None = None) -> list[dict]:
    """The watched values of a project (of one model of it, when `file` is given)."""
    try:
        path = _file(root, project)
    except ValueError:
        return []
    if not path.is_file():
        return []
    try:
        from mtstudio.harness.evaluators import KEPT_BEFORE, named
        rows = [named(clean(row), KEPT_BEFORE) for row in json.loads(path.read_text(encoding='utf-8')).get('watches', [])[:LIMIT]]
    except (OSError, ValueError, AttributeError, KeyError) as error:
        raise ValueError(f'The watched values file is damaged ({error}).') from error
    return rows if file is None else [row for row in rows if row['file'] == str(file).replace('\\', '/')]


def _same(a, b) -> bool:
    return (a['file'], a['name'].lower()) == (b['file'], b['name'].lower())


def save(root, project, row) -> list[dict]:
    """Add a watched value, or replace the one of the same name on the same model."""
    from mtstudio.harness.evaluators import KEPT_NOW, named
    row, rows = named(clean(row), KEPT_NOW), read(root, project)
    at = next((i for i, old in enumerate(rows) if _same(old, row)), None)
    if at is None and len(rows) >= LIMIT:
        raise ValueError(f'A project watches up to {LIMIT} values. Take some away first.')
    return _write(root, project, [*rows, row] if at is None else [*rows[:at], row, *rows[at + 1:]])


def remove(root, project, file, name) -> list[dict]:
    return _write(root, project, [row for row in read(root, project) if not _same(row, {'file': str(file).replace('\\', '/'), 'name': str(name)})])


def _write(root, project, rows) -> list[dict]:
    path = _file(root, project)
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_suffix('.json.tmp')
    scratch.write_text(json.dumps({'watches': rows}, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    os.replace(scratch, path)
    return rows


def check(context, rows) -> list[dict]:
    """Each row with its value now: {'value', 'unit', 'state': 'ok' | 'low' | 'high' | 'wrong' | 'unknown', 'note'}. The model is built once."""
    from mtstudio.harness import builtin, evaluators  # noqa: F401
    out = []
    for row in rows:
        found = next((item for item in evaluators.run(row['evaluator'], context, row.get('args')) if item['quantity'] == row['quantity']), None)
        value = found and found['value']
        state = 'ok'
        if found is None or found['status'] != 'ok' or value is None:
            state = 'unknown'      # never counted as in range: a value that cannot be measured is said to be so
        elif 'wanted' in row:
            state = 'ok' if bool(value) is row['wanted'] else 'wrong'
        elif value < row.get('low', -math.inf) - abs(row.get('low', 0.0)) * 1e-9:
            state = 'low'
        elif value > row.get('high', math.inf) + abs(row.get('high', 0.0)) * 1e-9:
            state = 'high'
        output = next(item for item in evaluators.get(row['evaluator']).outputs if item.quantity == row['quantity'])
        out.append({**row, 'value': value, 'unit': output.unit, 'state': state, 'note': (found or {}).get('note') or ''})
    return out
