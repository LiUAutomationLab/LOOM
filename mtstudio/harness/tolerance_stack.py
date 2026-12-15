"""Tolerance stack-up: how the tolerances of a row of dimensions add up to a gap or a fit.

A stack is a chain of dimensions that adds up to what matters (the gap between a lid and its box): each row adds to it or takes from it, with its own
plus and minus tolerance. Two answers are given:

- worst case: every dimension at its limit at once. Nothing outside it can happen;
- statistical (root sum square): the tolerance of each row is taken as three standard deviations of a centred normal spread, so the range holds
  99.73 % of the assemblies. It is only as good as that assumption.

Stacks are kept with the project in `<project>/harness/stacks.json`, so a person, the Brief and the agents read the same one. A row can take its size
from a length parameter of the model (`parameter`): it then follows the model.
"""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.kernel.tolerances import iso_2768  # noqa: F401  (the one table; also read by the drawing)

FILE = ('harness', 'stacks.json')
LIMIT, ROWS = 60, 60
CLASSES = {'f': 0, 'm': 1, 'c': 2, 'v': 3}
PLAY, POSITION, TILT = re.compile(r'^\s*([A-Z]{1,2}\s?\d{1,2})\s*/\s*([a-z]{1,2}\s?\d{1,2})\s*$'), re.compile(r'^\s*(?:pos(?:ition)?|⌖)\s*(\d.*)$', re.I), re.compile(r'^\s*tilt\s*(\d.*)$', re.I)


def row_band(text: str, size_m: float) -> dict:
    """What a row's tolerance text does to the chain: {plus_m, minus_m, size_m}. Beside the texts kernel/tolerances.py reads (H7, +/-0.1, +0.2 -0.1, 59.9..60.1) a row can be
    (audit DM-141)  H7/g6         the play of a hole and a shaft of this size: the parts may shift half the greatest play either way, and the size itself adds nothing
                    position 0.2  a position tolerance: half the zone either way
                    tilt 0.5      an angle (degrees) over this length: the far end moves length x tan(angle) either way, and the length itself adds nothing"""
    from mtstudio.kernel import tolerances
    found = PLAY.match(text)
    if found:
        fit = tolerances.play(found[1], found[2], size_m)
        if fit['least_m'] < 0:
            raise ValueError(f'{text}: this fit can be tight, so it does not move. Leave the row out, or choose a fit with play such as H7/g6.')
        half = fit['greatest_m'] / 2
        return {'plus_m': half, 'minus_m': half, 'size_m': 0.0, 'what': 'play'}
    found = POSITION.match(text)
    if found:
        half = tolerances.read(found[1])['upper'] / 2
        return {'plus_m': half, 'minus_m': half, 'size_m': size_m, 'what': 'position'}
    found = TILT.match(text)
    if found:
        reach = size_m * math.tan(tolerances.read(found[1], angle=True)['upper'])
        return {'plus_m': reach, 'minus_m': reach, 'size_m': 0.0, 'what': 'tilt'}
    read = tolerances.read(text, size_m)
    if read['lower'] is None or read['upper'] is None:
        raise ValueError(f'{text} leaves one side open, so the chain has no limit. Give both deviations.')
    return {'plus_m': read['upper'], 'minus_m': -read['lower'], 'size_m': size_m, 'what': read['kind']}


def _number(value, what, low=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or (low is not None and value < low):
        raise ValueError(f'{what} must be a number' + (' of zero or more.' if low == 0 else '.'))
    return float(value)


def clean(stack) -> dict:
    if not isinstance(stack, dict) or not str(stack.get('name') or '').strip():
        raise ValueError('A stack needs a name.')
    rows = stack.get('rows')
    if not isinstance(rows, list) or not rows or len(rows) > ROWS:
        raise ValueError(f'A stack has 1 to {ROWS} rows.')
    out = []
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f'Row {number} is not a dimension.')
        name, parameter, iso = str(row.get('name') or '').strip()[:80], str(row.get('parameter') or '').strip()[:80], str(row.get('iso') or '').strip()
        item = {'name': name or parameter or f'Dimension {number}', 'adds': row.get('adds') is not False}
        if parameter:
            item['parameter'] = parameter
        else:
            item['size_m'] = _number(row.get('size_m'), f'Row {number}: the size', 0)
        written = str(row.get('tolerance') or '').strip()
        if written:
            item['tolerance'] = written[:40]
        elif iso:
            if iso not in CLASSES:
                raise ValueError(f'Row {number}: the ISO 2768 class is f, m, c or v.')
            item['iso'] = iso
        elif row.get('plus_m') is None and row.get('minus_m') is None:
            item['own'] = True      # no tolerance typed: the parameter's own, else the general one of the file, else none
        else:
            item['plus_m'] = _number(row.get('plus_m', 0.0), f'Row {number}: the plus tolerance', 0)
            item['minus_m'] = _number(row.get('minus_m', 0.0), f'Row {number}: the minus tolerance', 0)
        out.append(item)
    limits = {key: _number(stack[key], 'A limit') for key in ('low_m', 'high_m') if stack.get(key) is not None}
    if len(limits) == 2 and limits['low_m'] > limits['high_m']:
        raise ValueError('The smallest result allowed is above the largest.')
    return {'name': str(stack['name']).strip()[:80], 'file': str(stack.get('file') or ''), 'rows': out, **limits}


def solve(stack: dict, sizes: dict | None = None, held: dict | None = None, general: str | None = None) -> dict:
    """The result of a cleaned stack. `sizes`: {parameter: metres} for the rows that follow the model, `held`: {parameter: its tolerance text}, `general`: the file's
    ISO 2768 class, for a row that says no tolerance of its own."""
    rows, nominal, up, down, middle, variance = [], 0.0, 0.0, 0.0, 0.0, 0.0
    for row in stack['rows']:
        if 'parameter' in row and row['parameter'] not in (sizes or {}):
            raise ValueError(f'The model has no length parameter {row["parameter"]} with a plain number as its value.')
        size = float(sizes[row['parameter']]) if 'parameter' in row else row['size_m']
        written, source = row.get('tolerance'), ''
        if row.get('own') and (held or {}).get(row.get('parameter')):
            written = held[row['parameter']]
            source = f'{written}, from the model'
        if written:
            try:
                found = row_band(written, size)
            except ValueError as exc:
                raise ValueError(f'{row["name"]}: {exc}') from exc
            plus, minus, size = found['plus_m'], found['minus_m'], found['size_m']
        elif row.get('iso') or row.get('own') and general and size:
            plus = minus = iso_2768(size, row.get('iso') or general)
            source = '' if row.get('iso') else f'ISO 2768-{general}, from the file'
        else:
            plus, minus = row.get('plus_m', 0.0), row.get('minus_m', 0.0)
        sign = 1.0 if row['adds'] else -1.0
        nominal += sign * size
        up += plus if sign > 0 else minus
        down += minus if sign > 0 else plus
        middle += sign * (plus - minus) / 2
        variance += ((plus + minus) / 6) ** 2
        rows.append({'name': row['name'], 'adds': row['adds'], 'size_m': size, 'plus_m': plus, 'minus_m': minus, **({'from': source} if source else {})})
    sigma, total = math.sqrt(variance), up + down
    for row in rows:
        spread = row['plus_m'] + row['minus_m']
        row['share'] = spread / total if total else 0.0      # of the worst case
        row['share_statistical'] = (spread / 6) ** 2 / variance if variance else 0.0
    low, high, mean = stack.get('low_m'), stack.get('high_m'), nominal + middle
    out = {'name': stack['name'], 'nominal_m': nominal, 'worst_m': [nominal - down, nominal + up], 'statistical_m': [mean - 3 * sigma, mean + 3 * sigma],
           'rows': rows, 'low_m': low, 'high_m': high}
    if low is not None or high is not None:
        def inside(pair):
            return (low is None or pair[0] >= low - 1e-12) and (high is None or pair[1] <= high + 1e-12)

        def below(limit):      # the share of assemblies under a limit
            return 0.5 * (1 + math.erf((limit - mean) / sigma / math.sqrt(2)))
        out['worst_ok'], out['statistical_ok'] = inside(out['worst_m']), inside(out['statistical_m'])
        out['in_limits'] = ((1.0 if high is None else below(high)) - (0.0 if low is None else below(low))) if sigma > 0 else float(inside([mean, mean]))
    return out


def held_tolerances(text: str) -> tuple[dict, str | None]:
    """({parameter: its tolerance text}, the file's general ISO 2768 class or None) of a model text."""
    from mtstudio.language.mt_descriptor import parse_descriptor
    from mtstudio.studio.studio_document import document_properties
    from mtstudio.studio.size_tolerances import toleranced_sizes
    held = {item['id']: item['tolerance'] for item in parse_descriptor(text).get('parameters', []) if item.get('tolerance')}
    return {**{row['parameter']: row['tolerance'] for row in toleranced_sizes(text) if 'parameter' in row}, **held}, document_properties(text).get('general_tolerance')


def parameter_sizes(text: str) -> dict:
    """{parameter: metres} of the lengths a model text declares, at their defaults."""
    from mtstudio.language.mt_descriptor import parse_descriptor
    from mtstudio.studio.parameter_tools import worked      # an equation too: it was left out, and a row could not follow it
    types, values = {item['id']: item['type'] for item in parse_descriptor(text).get('parameters', [])}, worked(text)
    return {name: row['si'] for name, row in values.items() if types.get(name) == 'Length'}


_ROW = re.compile(r'^\s*(?P<sign>[+-])\s*(?P<size>\d+(?:\.\d+)?)\s*(?:(?:\+/-|±)\s*(?P<both>\d+(?:\.\d+)?)|\+\s*(?P<plus>\d+(?:\.\d+)?)\s*/?\s*-\s*(?P<minus>\d+(?:\.\d+)?)|iso\s*(?P<iso>[fmcv])\b|(?P<text>[A-Z]{1,2}\d{1,2}/[a-z]{1,2}\d{1,2}|[A-Za-z]{1,2}\d{1,2}|position\s+[\d.]+|tilt\s+[\d.]+)(?=\s|$))\s*(?P<name>.*?)\s*$')


def from_words(text: str) -> list[dict]:
    """Rows typed as text, in millimetres, for an agent: `+40 +/-0.1 box depth; -38 +0.2/-0.1 board; -1.6 iso m washer`."""
    rows = []
    for piece in re.split(r'[;\n]', str(text or '')):
        if not piece.strip():
            continue
        found = _ROW.match(piece)
        if not found:
            raise ValueError(f'"{piece.strip()[:60]}" is not a row. Write each as: + or - the size in mm, then +/-0.1 or +0.2/-0.1 or iso m or H7 or H7/g6 or position 0.2 or tilt 0.5, then a name.')
        plus, minus = found['both'] or found['plus'], found['both'] or found['minus']
        rows.append({'name': found['name'], 'adds': found['sign'] == '+', 'size_m': float(found['size']) / 1000,
                     **({'tolerance': found['text']} if found['text'] else {'iso': found['iso'].lower()} if found['iso'] else {'plus_m': float(plus) / 1000, 'minus_m': float(minus) / 1000})})
    return rows


def _file(root, project) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*FILE)


def read(root, project) -> list[dict]:
    """The stacks of a project; none when it has none."""
    try:
        file = _file(root, project)
    except ValueError:
        return []
    if not file.is_file():
        return []
    try:
        return [clean(stack) for stack in json.loads(file.read_text(encoding='utf-8')).get('stacks', [])[:LIMIT]]
    except (OSError, ValueError, AttributeError) as error:
        raise ValueError(f'The stacks file is damaged ({error}).') from error


def save(root, project, stack) -> list[dict]:
    """Add a stack, or replace the one of the same name."""
    stack, rows = clean(stack), read(root, project)
    at = next((i for i, row in enumerate(rows) if row['name'].lower() == stack['name'].lower()), None)
    if at is None and len(rows) >= LIMIT:
        raise ValueError(f'A project keeps up to {LIMIT} stacks. Take some away first.')
    return _write(root, project, [*rows, stack] if at is None else [*rows[:at], stack, *rows[at + 1:]])


def remove(root, project, name) -> list[dict]:
    return _write(root, project, [row for row in read(root, project) if row['name'].lower() != str(name).strip().lower()])


def _write(root, project, rows) -> list[dict]:
    file = _file(root, project)
    file.parent.mkdir(parents=True, exist_ok=True)
    scratch = file.with_suffix('.json.tmp')
    scratch.write_text(json.dumps({'stacks': rows}, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    os.replace(scratch, file)
    return rows
