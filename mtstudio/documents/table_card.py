"""The card of a table: what an agent needs to read it, in a few lines of MT, instead of a graph of hundreds of nodes (docs/architecture/MT_DOCUMENT_GRAMMAR.md, Tables).

A table written with axes is already its own smallest knowledge graph: the axes are the headers, the cell paths are the edges to their members, a `*` is a group, a `mark` a footnote, `means` a
legend, `view` a rendering hint, `read` the rules. Expanded as nodes and edges (`table_graph.py`) the same table is twenty times the text, which is the wrong thing to hand a small model. The card is the
other direction: the table written as a function, `T-1 "Title" (Axis, Axis) -> Value [unit]`, then one line for each thing that governs how it is read, in the words of the source.

    T-1 "Maximum touch current" (Body contact, Condition, Type) -> Max current [mA]
    axes Body contact: External, Internal | Condition: Normal, Single fault | Type: Isolated, Non-isolated
    view across Condition, Type down Body contact
    read key Body contact, Condition, Type; absent "Not allowed"=forbidden; between refuse
    mark a on Max current: Tested cold
    lines 13: External.Normal.* | 14: External."Single fault".* | 16: Internal.Normal.Isolated mark a
    8 cells; review: written 8

`cell_card` is the same for one cell: the conditions that name it, its value, and what governs it.
"""
from __future__ import annotations

import json

from mtstudio.documents import links, lookup

QUOTE_FREE = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_')


def _w(word) -> str:
    """A name or member written the way the short form writes it: bare when it is one plain word, quoted otherwise."""
    word = str(word)
    return word if word and set(word) <= QUOTE_FREE else json.dumps(word, ensure_ascii=False)


def _table(index: links.Index, ref: str):
    found = index.resolve(ref)
    if found['status'] != 'resolved' or not found['unit'] or found['unit']['kind'] != 'table':
        raise ValueError(found['message'] or f'{ref!r} is not a table. Use a reference such as ISO-273#T-1.')
    doc = index.docs[found['document']['path']]
    return doc, index.unit_of(doc['path'], found['unit']['anchor'])


def _signature(table: dict) -> tuple[list[str], list[str]]:
    """(the names a question gives, the names it gets back): the axes and the values, or for a table of rows the leading text columns and the rest."""
    columns, names = table.get('columns') or [], table.get('column_names') or table.get('columns') or []
    if table.get('signature'):   # declared: no need to infer
        return list(table['signature']['inputs']), list(table['signature']['outputs'])
    if table.get('axes'):
        inputs = [axis['name'] for axis in table['axes']]
        return inputs, [columns[i] for i in range(len(inputs), len(columns))]
    keys = 0
    while keys < len(columns) and columns[keys] == names[keys] and all(not row['cells'][keys].get('typed') and (row['cells'][keys].get('text') or '').strip() for row in table.get('rows') or []):
        keys += 1
    keys = max(keys, 1) if len(columns) > 1 else keys
    return [names[i] for i in range(keys)], [columns[i] for i in range(keys, len(columns))]


def _path(row: dict, table: dict, spread: list[set] | None = None) -> str:
    n = len(table.get('axes') or [])
    return '.'.join('*' if spread and len(spread[i]) > 1 else _w(row['cells'][i].get('text', '').strip()) for i in range(n))


def card(index: links.Index, ref: str) -> str:
    """The card of one table, as text."""
    doc, table = _table(index, ref)
    inputs, outputs = _signature(table)
    rows, read = table.get('rows') or [], table.get('read') or {}
    out = [f'{table["anchor"]} {json.dumps(table.get("title") or table["anchor"], ensure_ascii=False)} ({", ".join(inputs)}) -> {", ".join(outputs) or "?"}']
    if table.get('axes'):
        out.append('axes ' + ' | '.join(f'{axis["name"]}: {", ".join(axis["members"])}' for axis in table['axes']))
    else:
        names = table.get('column_names') or table.get('columns') or []
        shown = []
        for i, name in enumerate(inputs):
            members = list(dict.fromkeys((row['cells'][i].get('text') or '').strip() for row in rows))
            shown.append(f'{name}: ' + ', '.join(members[:10]) + (f', … ({len(members)})' if len(members) > 10 else ''))
        if shown:
            out.append('keys ' + ' | '.join(shown))
    if table.get('variables'):
        out.append('variables ' + ', '.join(v['heading'] for v in table['variables']))
    if table.get('view'):
        out.append('view across ' + (', '.join(_w(a) for a in table['view']['across']) or 'nothing') + (' down ' + ', '.join(_w(d) for d in table['view']['down']) if table['view']['down'] else ''))
    parts = []   # only what differs from the default reading: the signature already says a question names every input and a value between rows is never worked out
    if read.get('key') and list(read['key']) != inputs:
        parts.append('key ' + ', '.join(_w(k) for k in read['key']))
    parts += [f'absent {json.dumps(symbol, ensure_ascii=False)}={meaning}' for symbol, meaning in (read.get('absent') or {}).items()]
    if read.get('between') and read['between'] != 'refuse':
        parts.append('between ' + read['between'] + (f' {_w(read["interpolate"])}' if read.get('interpolate') else ''))
    if parts:
        out.append('read ' + '; '.join(parts))
    for marker, mark in (read.get('marks') or {}).items():
        where = [f'{_path(row, table)}' if table.get('axes') else lookup.row_key(row) for row in rows if marker in (row.get('marks') or [])]
        out.append(f'mark {marker}' + (f' on {mark["on"]}' if mark.get('on') else '') + f': {mark.get("text", "")}' + (f' (at {"; ".join(where[:4])})' if where else ''))
    formulas = []
    n = len(table.get('axes') or [])
    for row in rows:   # the cells that are expressions, as written
        for k, cell in enumerate(row['cells'][n:]):
            if (cell.get('typed') or {}).get('kind') == 'formula':
                formulas.append(f"{_path(row, table)}{'' if len(outputs) == 1 else f' [{outputs[k]}]'} = {cell['typed']['expression']}")
    if formulas:
        out.append('formulas ' + ' | '.join(formulas[:8]) + (f' | … ({len(formulas)})' if len(formulas) > 8 else ''))
    conditions = {}
    for row in rows:
        for condition in row.get('applies') or []:
            conditions.setdefault(condition['text'], []).append(_path(row, table) if table.get('axes') else lookup.row_key(row))
    for text, where in conditions.items():
        out.append(f'when {json.dumps(text, ensure_ascii=False)}: ' + '; '.join(where[:6]))
    if table.get('axes'):   # the lines of the source, with * where a line states several members
        by_line: dict = {}
        for row in rows:
            by_line.setdefault(row['locator'].get('mt_line'), []).append(row)
        stated = []
        for line, group in by_line.items():
            spread = [set((row['cells'][i].get('text') or '').strip() for row in group) for i in range(len(table['axes']))]
            stated.append(f'{line}: {_path(group[0], table, spread)}' + (f' ({len(group)} cells)' if len(group) > 1 else '') + ''.join(f' mark {m}' for m in group[0].get('marks') or []))
        out.append('lines ' + ' | '.join(stated[:12]) + (f' | … ({len(stated)})' if len(stated) > 12 else ''))
    states: dict = {}
    for row in rows:
        states[row.get('review') or 'written'] = states.get(row.get('review') or 'written', 0) + 1
    if table.get('checks'):
        out.append(f'checks {len(table["checks"])} (doc.table_check runs them)')
    out.append(f'{len(rows)} {"cells" if table.get("axes") else "rows"}; review: ' + ', '.join(f'{state} {count}' for state, count in states.items()))
    return '\n'.join(out)


def cell_card(index: links.Index, ref: str, where: dict | None = None, column: str | None = None) -> str:
    """One cell, in a line or two: the conditions that name it, its value, and what governs it. Uses the same lookup as doc.lookup, so it refuses and asks in the same way."""
    doc, table = _table(index, ref)
    found = lookup.lookup(index, ref, where or {}, column)
    given = ', '.join(f'{k}={_w(v)}' for k, v in (where or {}).items())
    if found['status'] != 'found':
        needs = '; '.join((f'{need["column"]}: {", ".join(need["options"])}' if 'column' in need else f'{need["variable"]}' + (f' [{need["unit"]}]' if need.get('unit') else '')) for need in found.get('needs') or [])
        return f'{given or "(no conditions)"} -> {found["status"]}: {found.get("message", "")}' + (f' Needs {needs}.' if needs else '')
    out = f'{given or "(no conditions)"} -> ' + (f'{found["column"]} = {found["value_text"]}' if column else f'row {found["receipt"]}')
    extra = []
    if found.get('derivation'):
        inputs = ', '.join(f'{name}={value}' for name, value in found['derivation']['inputs'].items())
        extra.append(f"formula {found['derivation']['expression']}" + (f' with {inputs}' if inputs else ''))
    if found.get('line') is not None:
        mates = [r for r in table['rows'] if r['locator'].get('mt_line') == found['line']]
        extra.append(f'line {found["line"]}' + (f' (states {len(mates)} cells together)' if len(mates) > 1 else ''))
    for mark in found.get('marks') or []:
        extra.append(f'mark {mark["marker"]}: {mark["text"]}')
    if found.get('means'):
        extra.append(f'means {found["means"]}')
    if found.get('conditions_open'):
        extra.append('open: ' + '; '.join(str(item) for item in found['conditions_open']))
    if found.get('review') and found['review'] != 'written':
        extra.append(f'review {found["review"]}')
    extra.append(f'receipt {found["receipt"]}')
    return out + ' | ' + ' | '.join(extra)
