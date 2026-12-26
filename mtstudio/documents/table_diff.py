"""What changed between two revisions of a table, said as changes to cells and not as lines of text (docs/architecture/MT_DOCUMENT_GRAMMAR.md, Tables).

A table written with axes names every cell by the member of each input it sits at, so two revisions of a standard can be compared cell by cell: `Steel.M6 [Torque]: 5.9 - 8.2 Nm -> 6.1 - 8.5 Nm`, a new
member, a removed row, a changed footnote, a symbol that now means something else. A table of rows is compared by its key columns in the same way. How the table is drawn (the view) is a presentation
and is reported apart. The values in the changed cells are compared as numbers with units where they are numbers (5.9 mm and 0.0059 m are the same), and as text otherwise.

Every value a model cites from the older table (a `doc.bind` receipt, `value ... from "ID@A#T-1[M5, Medium]"`) that sits on a changed or removed cell is listed with the parameter it feeds, so
"what does the new revision change in my design" has an answer.
"""
from __future__ import annotations

import re

import json

from mtstudio.documents import links, lookup, table_card, tables


def _same(a: dict, b: dict) -> bool:
    ta, tb = a.get('typed'), b.get('typed')
    if ta and tb and ta['kind'] == tb['kind'] and ta['kind'] != 'formula':
        sa, sb = tables.to_si(ta), tables.to_si(tb)
        if sa and sb and sa['family'] == sb['family']:
            keys = ('low', 'high') if ta['kind'] == 'range' else ('value',) + (('op',) if ta['kind'] == 'bound' else ())
            return all(sa[k] == sb[k] if k == 'op' else abs(sa[k] - sb[k]) <= 1e-9 * max(1.0, abs(sa[k])) for k in keys)
        if ta.get('unit') == tb.get('unit'):
            keys = ('low', 'high') if ta['kind'] == 'range' else ('value',) + (('op',) if ta['kind'] == 'bound' else ())
            return all(ta[k] == tb[k] for k in keys)
    return ' '.join((a.get('text') or '').split()).casefold() == ' '.join((b.get('text') or '').split()).casefold()


def _resolve(index: links.Index, ref: str):
    found = index.resolve(ref)
    if found['status'] != 'resolved' or not found['unit'] or found['unit']['kind'] != 'table':
        raise ValueError(found['message'] or f'{ref!r} is not a table. Use a reference such as ISO-273@A#T-1.')
    doc = index.docs[found['document']['path']]
    return doc, index.unit_of(doc['path'], found['unit']['anchor']), found


def _cells(table: dict) -> tuple[list[str], dict]:
    """(the output column names, key -> {column name -> cell}), a key being the members the cell sits at (and the condition, when two lines state one cell)."""
    inputs, outputs = table_card._signature(table)
    k = len(inputs) - len((table.get('signature') or {}).get('variables') or [])   # variables ("Load [%]") are given in a question, they are not columns of a row
    names = table.get('column_names') or table.get('columns') or []
    out_names = [names[i] for i in range(k, len(names))]
    cells: dict = {}
    for row in table.get('rows') or []:
        key = tuple((c.get('text') or '').strip() for c in row['cells'][:k])
        for condition in row.get('applies') or []:
            key += (f'when {condition["text"]}',)
        if key in cells:   # two rows with the same members: the second is its own row, not a replacement of the first
            n = 2
            while key + (f'#{n}',) in cells:
                n += 1
            key += (f'#{n}',)
        cells[key] = {'row': row, 'values': {out_names[j]: row['cells'][k + j] for j in range(len(out_names))}}
    return out_names, cells


def _path(key: tuple) -> str:
    shown = (f' ({part})' if part.startswith('when ') else f' (row {part[1:]} of these)' if re.fullmatch(r'#\d+', part) else table_card._w(part) for part in key)
    return '.'.join(shown).replace('. (', ' (')


def diff(index: links.Index, ref_a: str, ref_b: str | None = None) -> dict:
    """Compare two tables. Without `ref_b` the table is compared with the same table in the newest revision of its document."""
    doc_a, table_a, found_a = _resolve(index, ref_a)
    ref_a_text = links.ref_text(doc_a['ref'], table_a['anchor'])
    if ref_b is None:
        if not found_a['newer']:
            raise ValueError(f'{ref_a_text} has no newer revision in the library. Name the table to compare it with.')
        newest = max(found_a['newer'], key=links.revision_key)
        ref_b = f'{doc_a["id"]}@{newest}#{table_a["anchor"]}'
    doc_b, table_b, _ = _resolve(index, ref_b)
    ref_b_text = links.ref_text(doc_b['ref'], table_b['anchor'])
    changes: list[dict] = []
    lines: list[str] = []

    def add(kind: str, text: str, **extra):
        changes.append({'kind': kind, **extra, 'text': text})
        lines.append(text)

    # the function: inputs, outputs, members, variables
    in_a, out_a = table_card._signature(table_a)
    in_b, out_b = table_card._signature(table_b)
    if in_a != in_b:
        add('signature', f'inputs {", ".join(in_a)} -> {", ".join(in_b)}')
    if out_a != out_b:
        add('signature', f'outputs {", ".join(out_a)} -> {", ".join(out_b)}')
    members_a = {axis['name']: axis['members'] for axis in table_a.get('axes') or []}
    for axis in table_b.get('axes') or []:
        before = members_a.get(axis['name'])
        if before is not None and before != axis['members']:
            plus, minus = [m for m in axis['members'] if m not in before], [m for m in before if m not in axis['members']]
            add('members', f'{axis["name"]}: ' + ', '.join([f'+ {m}' for m in plus] + [f'- {m}' for m in minus]) if plus or minus else f'{axis["name"]}: order changed', axis=axis['name'], added=plus, removed=minus)
    declared_a, declared_b = [v['heading'] for v in table_a.get('variables') or []], [v['heading'] for v in table_b.get('variables') or []]
    if declared_a != declared_b:
        add('signature', f'variables {", ".join(declared_a) or "none"} -> {", ".join(declared_b) or "none"}')

    # the cells
    names_a, cells_a = _cells(table_a)
    names_b, cells_b = _cells(table_b)
    common = [name for name in names_a if name in names_b]
    receipts = {}
    for key, cell in cells_a.items():
        if key not in cells_b:
            add('removed', f'- {_path(key)}', path=_path(key))
            for name in names_a:
                receipts[f'{ref_a_text}[{lookup.row_key(cell["row"])}, {name}]'.replace(' ', '')] = (_path(key), name, 'removed', lookup.shown(cell['values'][name]), '')
            continue
        for name in common:
            before, after = cell['values'][name], cells_b[key]['values'][name]
            if not _same(before, after):
                was, now = lookup.shown(before), lookup.shown(after)
                single = len(common) == 1
                add('changed', f'{_path(key)}{"" if single else f" [{name}]"}: {was} -> {now}', path=_path(key), column=name, was=was, now=now)
                receipts[f'{ref_a_text}[{lookup.row_key(cell["row"])}, {name}]'.replace(' ', '')] = (_path(key), name, 'changed', was, now)
        marks_a, marks_b = cell['row'].get('marks') or [], cells_b[key]['row'].get('marks') or []
        if marks_a != marks_b:
            add('marks', f'{_path(key)}: footnote {", ".join(marks_a) or "none"} -> {", ".join(marks_b) or "none"}', path=_path(key))
    for key, cell in cells_b.items():
        if key not in cells_a:
            add('added', f'+ {_path(key)}: ' + ', '.join(f'{name} {lookup.shown(cell["values"][name])}' for name in names_b), path=_path(key))

    # how the table is read
    read_a, read_b = table_a.get('read') or {}, table_b.get('read') or {}
    for symbol in sorted(set(read_a.get('absent') or {}) | set(read_b.get('absent') or {})):
        was, now = (read_a.get('absent') or {}).get(symbol), (read_b.get('absent') or {}).get(symbol)
        if was != now:
            add('means', f'means {json.dumps(symbol)}: {was or "nothing"} -> {now or "nothing"}', symbol=symbol)
    for marker in sorted(set(read_a.get('marks') or {}) | set(read_b.get('marks') or {})):
        was, now = (read_a.get('marks') or {}).get(marker), (read_b.get('marks') or {}).get(marker)
        if was != now:
            add('footnote', f'footnote {marker}: {(was or {}).get("text", "nothing")} -> {(now or {}).get("text", "nothing")}', marker=marker)
    if (read_a.get('between') or 'refuse') != (read_b.get('between') or 'refuse'):
        add('read', f'between {read_a.get("between") or "refuse"} -> {read_b.get("between") or "refuse"}')
    if table_a.get('view') != table_b.get('view'):
        lines.append('view changed (how it is drawn; the cells are not affected)')
        changes.append({'kind': 'view', 'text': lines[-1]})

    # what a model cites from the older table
    cited = []
    for other in index.docs.values():
        for unit in other['parsed']['units']:
            if unit['kind'] != 'parameter_value' or not unit.get('binds') or not unit.get('from'):
                continue
            hit = receipts.get(unit['from'].replace(' ', ''))
            if hit:
                cited.append({'parameter': unit['binds'], 'by': links.ref_text(other['ref'], unit['anchor']), 'cell': hit[0], 'column': hit[1], 'change': hit[2], 'was': hit[3], 'now': hit[4]})
    for item in cited:
        lines.append(f"cited: {item['parameter']} takes {item['cell']} [{item['column']}], which {'changed ' + item['was'] + ' -> ' + item['now'] if item['change'] == 'changed' else 'is removed'} ({item['by']})")
    head = f'{ref_a_text} -> {ref_b_text}: ' + (f'{len([c for c in changes if c["kind"] != "view"])} changes' if [c for c in changes if c['kind'] != 'view'] else 'no change in the cells')
    return {'from': ref_a_text, 'to': ref_b_text, 'same': not [c for c in changes if c['kind'] != 'view'], 'changes': changes, 'cited': cited, 'text': '\n'.join([head] + lines)}
