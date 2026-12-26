"""Look a value up in a table by conditions (docs/architecture/MT_DOCUMENTS.md §15.4, G1 and G2).

A table of a standard answers "what is the clearance hole for M5, normal fit" and "what torque for 5 mm steel, wet". This module does the lookup
deterministically over the typed cells (tables.py), and says plainly when it cannot:

  found       exactly one row fits: the row, the asked value with its unit, a receipt (`ID@REV#T-1[row, column]`), the table's notes, how far to trust it
  no_match    no row fits: what the table does print in each condition column, and the nearest printed values for a number
  ambiguous   several rows fit: which columns tell them apart (`needs`), with the options each offers. The caller asks for exactly those

A condition is a column heading and a value: `{'Size': 'M5', 'Fit': 'medium'}`, or a number that is compared with the column's unit
(`{'Diameter': 5}`) or with its own (`{'Diameter': '0.2 in'}`). A numeric cell matches when its value equals the condition, when its range contains
it, or when its bound allows it. A row is never chosen because it is nearby: a value between two printed rows is `no_match`, with both rows named.
"""
from __future__ import annotations

import math

import re

from mtstudio.documents import applicability, formulas, languages, links, tables
from mtstudio.harness import units

NOTE_KINDS = {'note', 'caution', 'warning'}


class LookupError_(ValueError):
    """A request that cannot be a lookup at all (not a table, an unknown column). `suggestions` says what exists."""

    def __init__(self, message: str, suggestions: list | None = None):
        super().__init__(message)
        self.suggestions = suggestions or []


def _column(table: dict, name: str) -> int:
    names = table.get('column_names') or table.get('columns') or []
    wanted = links.id_key(tables.split_heading(name)[0])
    for index, column in enumerate(names):
        if links.id_key(column) == wanted:
            return index
    raise LookupError_(f'The table has no column {name!r}.', [column for column in names])


def _condition(table: dict, index: int, value) -> dict:
    """A condition value as a typed value or text: numbers take the column's unit, strings may carry their own."""
    column_unit = (table.get('column_units') or [None] * (index + 1))[index]
    difference = {'difference': True} if tables.is_difference((table.get('column_names') or [None] * (index + 1))[index]) else {}   # dT: 10 °C is 10 K
    if isinstance(value, bool):
        raise LookupError_('A condition is a text or a number.')
    if isinstance(value, (int, float)):
        return {'kind': 'quantity', 'value': float(value), 'unit': units.label(column_unit) if column_unit else '', **difference}
    if isinstance(value, dict) and 'value' in value:
        return {'kind': 'quantity', 'value': float(value['value']), 'unit': units.label(value['unit']) if value.get('unit') else (units.label(column_unit) if column_unit else ''), **difference}
    text = str(value).strip()
    typed = tables.parse_value(text, column_unit)
    return {**typed, **difference} if typed and typed['kind'] == 'quantity' else {'kind': 'text', 'text': text}


def _equal(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)


def _fits(cell: dict, wanted: dict) -> bool:
    """Does one cell satisfy one condition?"""
    typed = cell.get('typed')
    if typed and typed.get('kind') == 'formula':   # its value is worked out from the variables, so there is nothing to compare a condition with
        raise LookupError_('That column holds formulas: it is worked out from the variables, not a condition. Give the variables and ask for the column instead.')
    if wanted['kind'] == 'text' or not typed:
        text = wanted.get('text') if wanted['kind'] == 'text' else tables.show(wanted)
        return links.id_key(cell.get('text', '')) == links.id_key(text or '')
    cell_si, want_si = tables.to_si(typed), tables.to_si(wanted)
    if (cell_si is None) != (want_si is None) or (cell_si and cell_si['family'] != want_si['family']):
        return False
    value = want_si['value'] if want_si else wanted['value']
    cell_value = cell_si or typed
    if typed['kind'] == 'range':
        return cell_value['low'] <= value + 1e-12 and value <= cell_value['high'] + 1e-12
    if typed['kind'] == 'bound':
        op, limit = typed['op'], cell_value['value']
        if _equal(value, limit):   # on the limit itself: inside only for a bound that includes it
            return op in {'<=', '>=', '=='}
        return {'<=': value < limit, '>=': value > limit, '<': value < limit, '>': value > limit, '==': False}[op]
    return _equal(value, cell_value['value'])


def shown(cell: dict) -> str:
    """A cell as the table prints it, with its column's unit when the cell does not write one ('2.0 - 2.8' in a Nm column is '2.0 - 2.8 Nm')."""
    typed, text = cell.get('typed'), (cell.get('text') or '').strip()
    if not typed:
        return text
    if not text:
        return tables.show(typed)
    if any(character.isalpha() for character in text):   # the cell writes its own unit, or a word such as max
        return text
    return f"{text} {typed['unit']}" if typed.get('unit') else text


def _printed(table: dict, index: int) -> list[str]:
    seen = []
    for row in table['rows']:
        value = shown(row['cells'][index])
        if value and value not in seen:
            seen.append(value)
    return seen


def _nearest(table: dict, index: int, wanted: dict) -> list[str]:
    """For a number that no row fits: the printed values just below and just above it."""
    if wanted['kind'] != 'quantity':
        return []
    want = tables.to_si(wanted)
    value = want['value'] if want else wanted['value']
    points = []
    for row in table['rows']:
        typed = row['cells'][index].get('typed')
        if not typed:
            continue
        si = tables.to_si(typed) or typed
        for number in ([si['low'], si['high']] if typed['kind'] == 'range' else [si['value']]):
            points.append((number, tables.show(typed)))
    below = max((p for p in points if p[0] < value), default=None, key=lambda p: p[0])
    above = min((p for p in points if p[0] > value), default=None, key=lambda p: p[0])
    return [point[1] for point in (below, above) if point]


def _notes(index: links.Index, doc: dict, table: dict) -> list[dict]:
    units_ = doc['parsed']['units']
    at = next(i for i, unit in enumerate(units_) if unit['anchor'] == table['anchor'])
    notes = []
    for unit in units_[at + 1:]:
        if unit['kind'] in NOTE_KINDS and unit.get('path') == table.get('path'):
            notes.append({'kind': unit['kind'], 'text': unit.get('text') or '', 'ref': links.ref_text(doc['ref'], unit['anchor'])})
        else:
            break
    return notes


def _row(table: dict, row: dict) -> dict:
    names = table.get('column_names') or table.get('columns') or []
    return {name: shown(cell) for name, cell in zip(names, row['cells'])}


def lookup(index: links.Index, ref: str, where: dict | None = None, column: str | None = None) -> dict:
    """One lookup. Raises LookupError_ for a request that is not a lookup (see above); every other outcome is a result with a `status`."""
    found = index.resolve(ref)
    if found['status'] != 'resolved':
        raise LookupError_(found['message'] or f'{ref!r} does not resolve.', found['suggestions'])
    if not found['unit'] or found['unit']['kind'] != 'table':
        raise LookupError_(f'{ref!r} is not a table. Use a reference such as ISO-273#T-1.')
    doc = index.docs[found['document']['path']]
    table = index.unit_of(doc['path'], found['unit']['anchor'])
    if not table.get('rows'):
        raise LookupError_(f'Table {table["anchor"]} has no rows.')
    back = languages.reverse(doc['parsed'].get('languages'), doc['parsed'])   # a document in more than one language: names given in another language mean the written ones
    if back:
        where = {back.get(key, key): (back.get(value, value) if isinstance(value, str) else value) for key, value in (where or {}).items()}
        column = back.get(column, column) if column else column
    names = table.get('column_names') or table['columns']
    where, env, given = _split_variables(table, where)
    conditions = {_column(table, key): _condition(table, _column(table, key), value) for key, value in (where or {}).items()}
    wanted_column = _column(table, column) if column else None
    if wanted_column is not None and wanted_column in conditions:
        raise LookupError_(f'{column!r} is both a condition and the column asked for.')
    base = {'ref': links.ref_text(doc['ref'], table['anchor']), 'table': table.get('title') or table['anchor'], 'document': doc['title'],
            'columns': [{'name': name, 'unit': unit} for name, unit in zip(names, table.get('column_units') or [None] * len(names))],
            'conditions': {names[i]: tables.show(c) if c['kind'] != 'text' else c['text'] for i, c in conditions.items()},
            'notes': _notes(index, doc, table), 'newer_revisions': found['newer'], **({'reading': reading_line(table)} if table.get('read') else {})}
    whole = applicability.judge(index.root, index, doc, table) if applicability.conditions_of(doc['parsed'], table) else {'applies': True, 'conditions': []}
    if whole['applies'] is False:   # the table itself (or its section) does not apply here: no row of it answers
        failed = [c['text'] for c in whole['conditions'] if c.get('applies') is False]
        return {**base, 'status': 'not_applicable', 'conditions': whole['conditions'], 'message': f"This table does not apply here: {'; '.join(failed)}."}
    fitting = [row for row in table['rows'] if all(_fits(row['cells'][i], c) for i, c in conditions.items())]
    open_conditions = [c['needs'] for c in whole['conditions'] if c.get('needs')]
    for row in list(fitting):   # a row that carries its own condition is dropped when the condition fails, and flagged when it cannot be judged yet
        if row.get('applies'):
            judged = applicability.judge_row(index.root, index, doc, table, row)
            if judged['applies'] is False:
                fitting.remove(row)
            elif judged['applies'] is None:
                open_conditions += [c['needs'] for c in judged['conditions'] if c.get('needs')]
    if not fitting:
        return {**base, 'status': 'no_match', 'printed': {names[i]: _printed(table, i) for i in conditions},
                'nearest': {names[i]: _nearest(table, i, c) for i, c in conditions.items() if _nearest(table, i, c)},
                'message': 'No row fits these conditions. The table prints these values; a value between two rows is not interpolated.'}
    if wanted_column is not None and len({_cell_key(row['cells'][wanted_column]) for row in fitting}) == 1:
        fitting = fitting[:1]   # several rows, but they all say the same about the column asked for
    if len(fitting) > 1:
        differing = [i for i in range(len(names)) if i not in conditions and len({_cell_key(row['cells'][i]) for row in fitting}) > 1
                     and (wanted_column is None or i != wanted_column)]
        return {**base, 'status': 'ambiguous', 'candidates': [{'row': _row(table, row), 'line': row['locator'].get('mt_line')} for row in fitting[:12]],
                'needs': [{'column': names[i], 'options': _printed_in(table, fitting, i)} for i in differing],
                'message': f'{len(fitting)} rows fit. These conditions would settle which one applies.'}
    row = fitting[0]
    key = row_key(row)
    if sum(1 for other in table['rows'] if row_key(other) == key) > 1:   # rows that differ only by a condition: the receipt names this one by its line
        key = f"line {row['locator'].get('mt_line')}"
    result = {**base, 'status': 'found', 'applies': True if not open_conditions else None, **({'conditions_open': open_conditions} if open_conditions else {}), 'row': _row(table, row), 'line': row['locator'].get('mt_line'), 'review': row.get('review') or table.get('review') or 'written',
              'confidence': row.get('confidence')}
    if wanted_column is not None:
        cell = row['cells'][wanted_column]
        result.update(column=names[wanted_column], value=cell.get('typed') or cell.get('text', ''), value_text=shown(cell),
                      receipt=f"{links.ref_text(doc['ref'], table['anchor'])}[{key}, {names[wanted_column]}]")
        if (cell.get('typed') or {}).get('kind') == 'formula':   # the cell is an expression: it needs its variables, and the answer carries how it was worked out
            r = table['rows'].index(row)
            declared = {v['name']: v for v in table.get('variables') or []}
            missing = [declared[name] for name in formulas.required(table, r, wanted_column) if name not in env]
            if missing:
                result.pop('value', None)
                result.update(status='needs_input', value_text=cell['typed']['expression'], needs=[{'variable': v['name'], 'unit': v['unit'] or ''} for v in missing],
                              message=f"{cell['typed']['expression']} is a formula: give " + ', '.join(f"{v['name']}" + (f" in {v['unit']}" if v['unit'] else '') for v in missing) + '.')
                return result
            try:
                number, used = formulas.evaluate(table, r, wanted_column, env)
            except formulas.FormulaError as error:
                raise LookupError_(str(error)) from error
            unit = cell['typed']['unit']
            result.update(value={'kind': 'quantity', 'value': number, 'unit': unit}, value_text=f"{number:.6g}{' ' + unit if unit else ''}",
                          derivation={'expression': cell['typed']['expression'], 'inputs': given, 'cells': [item for item in used[1:]]})
    else:
        result['receipt'] = f"{links.ref_text(doc['ref'], table['anchor'])}[{key}]"
    read = table.get('read') or {}
    marks = [{'marker': m, 'text': read['marks'][m]['text'], 'on': read['marks'][m]['on']} for m in row.get('marks') or [] if m in (read.get('marks') or {})]
    if wanted_column is not None:   # a marker that governs another column is not about this answer
        marks = [m for m in marks if m['on'] in (None, names[wanted_column])]
    if marks:
        result['marks'] = marks
    if wanted_column is not None and (row['cells'][wanted_column].get('text') or '').strip() in (read.get('absent') or {}):
        result['means'] = read['absent'][row['cells'][wanted_column]['text'].strip()]   # what the printed symbol stands for: the table says it, the reader does not guess
    return result


def reading_line(table: dict) -> str:
    """The table's read block as one compact line an agent can follow: `key A, B; absent "-"=none; mark a on C; between refuse`."""
    read = table.get('read') or {}
    parts = []
    if read.get('key'):
        parts.append('key ' + ', '.join(read['key']))
    parts += [f'absent "{symbol}"={meaning}' for symbol, meaning in (read.get('absent') or {}).items()]
    parts += [f"mark {marker}" + (f" on {mark['on']}" if mark['on'] else '') for marker, mark in (read.get('marks') or {}).items()]
    parts.append('between ' + (read.get('between') or 'refuse') + (f" {read['interpolate']}" if read.get('interpolate') else ''))
    return '; '.join(parts)


def _split_variables(table: dict, where: dict | None) -> tuple[dict, dict, dict]:
    """(the conditions on columns, the variables' values in the units the table declares, the variables as given). A variable is named like its input, with or without its unit: Load or "Load [%]"."""
    declared = {v['name'].casefold(): v for v in table.get('variables') or []}
    if not declared or not where:
        return where or {}, {}, {}
    rest, env, given = {}, {}, {}
    for key, value in where.items():
        found = declared.get(re.sub(r'\s*\[[^\]]*\]\s*$', '', str(key)).strip().casefold())
        if found is None:
            rest[key] = value
            continue
        typed = tables.parse_value(str(value), found['unit'])
        if typed is None or typed['kind'] != 'quantity':
            raise LookupError_(f"{found['name']} is a measurement: give a number{' in ' + found['unit'] if found['unit'] else ''}, for example {found['name']}: 50{' ' + found['unit'] if found['unit'] else ''}.")
        number = typed['value']
        if typed.get('unit') and found['unit'] and typed['unit'] != found['unit'] and units.known(typed['unit']) and units.known(found['unit']):
            number = units.convert(number, typed['unit'], found['unit'])
        env[found['name']] = number
        given[found['name']] = f"{typed['value']:g}{' ' + typed['unit'] if typed.get('unit') else ''}"
    return rest, env, given


def row_key(row: dict) -> str:
    """What names a row in a receipt: its leading cells that are text (`M5, steel`), or the first cell when the row starts with a number."""
    keys = []
    for cell in row['cells']:
        if cell.get('typed') or not cell.get('text', '').strip():
            break
        keys.append(cell['text'].strip())
    return ', '.join(keys) or row['cells'][0].get('text', '')


def _cell_key(cell: dict):
    typed = cell.get('typed')
    return tables.show(typed) if typed else links.id_key(cell.get('text', ''))


def _printed_in(table: dict, rows: list, index: int) -> list[str]:
    seen = []
    for row in rows:
        value = shown(row['cells'][index])
        if value and value not in seen:
            seen.append(value)
    return seen
