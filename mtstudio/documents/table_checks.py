"""Golden lookups: a table carries a few cells it must keep giving (docs/architecture/MT_DOCUMENT_GRAMMAR.md, Tables).

    table T-1 "Torque" (Material = Steel, Aluminium; Size = M5, M6) -> "Torque [Nm]" {
      ...
      check Steel.M5 expect 3.4;                         the lookup of Steel and M5 must give 3.4 Nm
      check Tol2 in "Tol" where dT = 10 expect 0.0844;   a column other than the first output, and the variables a formula needs
    }

A check is a lookup written next to the cells and run through the same `doc.lookup` code, so it tests what a person or an agent would get, formulas and `*` lines included. A number is
matched to the decimals it is written with (0.0844 allows a rounding of 0.00005); a range, a bound or a word must match as printed. `run` can test the checks of one table against another (the
newest revision of a standard), which is a regression test for a revision: the cells you rely on still say what they said.
"""
from __future__ import annotations

from mtstudio.documents import tables   # links, lookup and the rest are imported where they are used: the parser imports this module


def _decimals(text: str) -> int | None:
    body = (text or '').strip().split()[0] if (text or '').strip() else ''
    body = body.replace(',', '.')
    if '.' in body and body.replace('.', '', 1).lstrip('+-').isdigit():
        return len(body.split('.')[1])
    return 0 if body.lstrip('+-').isdigit() else None


def validate(table: dict, fail) -> None:
    """The members and variables a check names must exist (checked when the document is read, so a typo in a check is an error and not a pass)."""
    axes = table.get('axes') or []
    variables = {v['name'] for v in table.get('variables') or []}
    outputs = [tables.split_heading(h)[0] for h in table.get('values') or []]
    for check in table.get('checks') or []:
        if axes:
            if len(check['members']) != len(axes) or None in check['members']:
                fail(f"A check names one cell: a member for each of {', '.join(axis['name'] for axis in axes)}, with no *")
            for member, axis in zip(check['members'], axes):
                if member not in axis['members']:
                    fail(f"check names {member!r}, which is not a member of axis {axis['name']!r}; its members are {', '.join(axis['members'])}")
        if check.get('column') and axes and check['column'] not in outputs:
            fail(f"check asks for column {check['column']!r}; the outputs are {', '.join(outputs)}")
        for name in check['where']:
            if name not in variables:
                fail(f"check gives {name!r}, which is not a variable of the table: {', '.join(sorted(variables)) or 'it has none'}")


def _conditions(table: dict, check: dict) -> dict:
    from mtstudio.documents import table_card
    if table.get('axes'):
        where = {axis['name']: member for axis, member in zip(table['axes'], check['members'])}
    else:
        inputs, _ = table_card._signature(table)
        where = dict(zip(inputs, check['members']))
    where.update(check['where'])
    return where


def _matches(expected: str, found: dict, unit: str | None) -> bool:
    from mtstudio.documents import table_diff
    typed = tables.parse_value(expected, unit)
    got = found.get('value') if isinstance(found.get('value'), dict) else None
    if typed and typed['kind'] == 'quantity' and got and got.get('kind') == 'quantity':
        a, b = tables.to_si(typed), tables.to_si(got)
        decimals = _decimals(expected)
        one, two = (a['value'], b['value']) if a and b and a['family'] == b['family'] else (typed['value'], got['value'])
        scale = (a['value'] / typed['value']) if a and typed['value'] else 1.0
        slack = (0.5 * 10 ** -decimals if decimals is not None else 1e-9) * abs(scale or 1.0)
        return abs(one - two) <= max(slack, 1e-12)
    return table_diff._same({'text': expected, 'typed': typed}, {'text': found.get('value_text', ''), 'typed': got})


def run(index, ref: str, against: str | None = None) -> list[dict]:
    """Run the checks written in the table `ref` against that table, or against `against` (another table, for example the same table in a newer revision)."""
    from mtstudio.documents import lookup, table_card
    found = index.resolve(ref)
    if found['status'] != 'resolved' or not found['unit'] or found['unit']['kind'] != 'table':
        raise ValueError(found['message'] or f'{ref!r} is not a table.')
    doc = index.docs[found['document']['path']]
    table = index.unit_of(doc['path'], found['unit']['anchor'])
    target = against or ref
    names = table.get('column_names') or table.get('columns') or []
    n_inputs = len(table['axes']) if table.get('axes') else len(table_card._signature(table)[0])   # variables are not columns
    results = []
    for check in table.get('checks') or []:
        where = _conditions(table, check)
        column = check.get('column') or (names[n_inputs] if len(names) > n_inputs else None)
        label = '.'.join(str(m) for m in check['members']) + (f' in {column}' if check.get('column') else '') + ''.join(f', {k}={v}' for k, v in check['where'].items())
        outcome = {'line': check['line'], 'cell': label, 'expected': check['expect']}
        try:
            got = lookup.lookup(index, target, where, column)
        except (lookup.LookupError_, ValueError) as error:
            results.append({**outcome, 'ok': False, 'got': None, 'message': str(error)})
            continue
        if got['status'] != 'found':
            results.append({**outcome, 'ok': False, 'got': None, 'message': f"the lookup says {got['status']}: {got.get('message', '')}"})
            continue
        unit = (table.get('column_units') or [None] * len(names))[names.index(column)] if column in names else None
        ok = _matches(check['expect'], got, unit)
        results.append({**outcome, 'ok': ok, 'got': got['value_text'], 'message': '' if ok else f"expected {check['expect']}, the table gives {got['value_text']}"})
    return results


def summary(results: list[dict]) -> str:
    bad = [r for r in results if not r['ok']]
    lines = [f'{len(results) - len(bad)} of {len(results)} checks hold'] + [f"line {r['line']}: {r['cell']}: {r['message']}" for r in bad]
    return '\n'.join(lines)
