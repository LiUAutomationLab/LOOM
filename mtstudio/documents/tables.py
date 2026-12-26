"""Typed tables: a table is a function from conditions to values, so its cells must be numbers with units, not text (docs/architecture/MT_DOCUMENTS.md §15.4, G2).

A column heading may end in a unit, `"Torque [Nm]"` or `"Torque (Nm)"`. The unit applies to every numeric cell of that column. A cell is read as

    quantity   5.5, 5,5 mm            a number, with the column's unit unless it writes its own
    range      3.4 - 4.8, 3,4 to 4,8  low and high, in one unit
    bound      <= 25 mm, min 3        one side of an interval
    tolerance  18 ± 2, 18 +/- 2 Nm, 12 +0.4 -0.2   a range that also keeps the value in the middle of it (`nominal`)

and anything else (M5, steel, STD 3066) stays text: a key. A decimal comma is read as a decimal point. Nothing is guessed: a cell that does not
read as one of these is text, and a column unit that is not a unit the harness knows is not applied.
"""
from __future__ import annotations

import re

from mtstudio.harness import units

HEADING_UNIT = re.compile(r'\s*[\[(]\s*([^\[\]()]+?)\s*[\])]\s*$')
NUMBER = r'[-+]?\d+(?:[.,]\d+)?'
UNIT = r'[A-Za-zµμ°%][A-Za-z0-9µμ°%/²³·]*'
BOUND_WORDS = {'≤': '<=', '<=': '<=', '≥': '>=', '>=': '>=', '<': '<', '>': '>', '=': '==', 'max': '<=', 'max.': '<=', 'min': '>=', 'min.': '>='}
QUANTITY = re.compile(rf'^\s*({NUMBER})\s*({UNIT})?\s*$')
RANGE = re.compile(rf'^\s*({NUMBER})\s*({UNIT})?\s*(?:-|–|—|\.\.\.?|to)\s*({NUMBER})\s*({UNIT})?\s*$', re.I)
BOUND = re.compile(rf'^\s*(≤|<=|≥|>=|<|>|=|max\.?|min\.?)\s*({NUMBER})\s*({UNIT})?\s*$', re.I)

PLUS_MINUS = re.compile(rf'^\s*({NUMBER})\s*({UNIT})?\s*(?:±|\+/-|\+-)\s*(\d+(?:[.,]\d+)?)\s*({UNIT})?\s*$')
UNEVEN = re.compile(rf'^\s*({NUMBER})\s+([-+]\d+(?:[.,]\d+)?)\s*(?:/\s*|\s)([-+]\d+(?:[.,]\d+)?)\s*({UNIT})?\s*$')   # 12 +0.4 -0.2, 12 +0.2 +0.4


def number(text: str) -> float:
    return float(text.replace(',', '.'))


def split_heading(heading: str) -> tuple[str, str | None]:
    """('Torque', 'Nm') for 'Torque [Nm]'; the heading unchanged and None when it ends in no known unit."""
    match = HEADING_UNIT.search(heading or '')
    if match and units.known(match.group(1)):
        return heading[:match.start()].strip(), units.label(match.group(1))
    return (heading or '').strip(), None


def _unit(word: str | None, default: str | None) -> str | None:
    """The unit a cell means: its own when it is a known unit, else the column's. None when the cell's own unit is not one we know."""
    if word and word.strip():
        if len(word.strip()) == 1 and word.strip().islower() and word.strip() not in 'msgtlh':   # a lower-case letter after a value is a footnote mark (27 a), not an ampere
            return None
        return units.label(word) if units.known(word) else None
    return units.label(default) if default else ''


# 1,000 is a thousand in English and one in Swedish; 2,5 and 0,125 are plain decimal commas. A number that could be either is kept as text.
THOUSANDS = re.compile(r'(?<![\d.,])[1-9]\d{0,2}(?:,\d{3})+(?![\d.,])')


def parse_value(text: str, default_unit: str | None = None) -> dict | None:
    """The typed reading of a cell, or None when it is text. See the module docstring for the three kinds."""
    text = (text or '').strip()
    if not text or THOUSANDS.search(text):
        return None
    match = RANGE.match(text)
    if match:
        first_unit, second_unit = match.group(2), match.group(4)
        unit = _unit(second_unit or first_unit, default_unit)
        if unit is None or (first_unit and second_unit and units.normal(first_unit) != units.normal(second_unit)):
            return None
        low, high = number(match.group(1)), number(match.group(3))
        return {'kind': 'range', 'low': min(low, high), 'high': max(low, high), 'unit': unit}
    match = PLUS_MINUS.match(text)
    if match:
        first_unit, second_unit = match.group(2), match.group(4)
        unit = _unit(second_unit or first_unit, default_unit)
        if unit is None or (first_unit and second_unit and units.normal(first_unit) != units.normal(second_unit)):
            return None
        return _around(number(match.group(1)), -number(match.group(3)), number(match.group(3)), unit)
    match = UNEVEN.match(text)
    if match:
        unit = _unit(match.group(4), default_unit)
        return None if unit is None else _around(number(match.group(1)), number(match.group(2)), number(match.group(3)), unit)
    match = BOUND.match(text)
    if match:
        unit = _unit(match.group(3), default_unit)
        return None if unit is None else {'kind': 'bound', 'op': BOUND_WORDS[match.group(1).lower()], 'value': number(match.group(2)), 'unit': unit}
    match = QUANTITY.match(text)
    if match:
        unit = _unit(match.group(2), default_unit)
        return None if unit is None else {'kind': 'quantity', 'value': number(match.group(1)), 'unit': unit}
    return None


def _around(nominal: float, one: float, other: float, unit: str) -> dict:
    low, high = sorted((round(nominal + one, 12), round(nominal + other, 12)))
    return {'kind': 'range', 'low': low, 'high': high, 'nominal': nominal, 'unit': unit}


def expand_axes(table: dict, fail) -> dict:
    """A table written with axes becomes the flat table every reader uses: one column for each axis, then the value columns, and one row for each stated combination.

        axis "Material" "Steel", "Aluminium";  axis "Size" "M5", "M6";  values "Torque [Nm]";
        cell "Steel", all = "3.4 - 4.8";          // all: every member of that axis, so one line can stand for many rows
        rest = "-";                                // every combination no line states

    The axes stay on the unit (`axes`) so a reader knows the dimensions; a combination stated twice is an error, and so is a member the axis does not have."""
    axes, statements = table.get('axes') or [], table.get('statements') or []
    if table.get('columns') or table.get('rows'):
        fail('A table is written with columns and rows, or with axes, values and cells, not both')
    if not axes:
        fail('Cells need axes: write `axis "Name" "Member", "Member";` first')
    values = table.get('values') or ['Value']
    names = [axis['name'] for axis in axes]
    if len(set(names)) != len(names):
        fail('Two axes have the same name')
    combos = [()]
    for axis in axes:
        combos = [combo + (member,) for combo in combos for member in axis['members']]
    order = {combo: k for k, combo in enumerate(combos)}
    stated, rest = {}, None
    for statement in statements:
        if len(statement['cells']) != len(values):
            fail(f"A cell line gives {len(statement['cells'])} values and the table has {len(values)}: {', '.join(values)}", None)
        if statement['members'] is None:
            if rest is not None:
                fail('`rest` is given twice')
            rest = statement
            continue
        if len(statement['members']) != len(axes):
            fail(f"A cell line names {len(statement['members'])} members and the table has {len(axes)} axes: {', '.join(names)}")
        choices = []
        for member, axis in zip(statement['members'], axes):
            if member is not None and member not in axis['members']:
                fail(f"{member!r} is not a member of axis {axis['name']!r}; its members are {', '.join(axis['members'])}")
            choices.append(axis['members'] if member is None else [member])
        covered = [()]
        for options in choices:
            covered = [c + (m,) for c in covered for m in options]
        for combo in covered:
            if combo in stated and not (statement.get('applies') and all(other.get('applies') for other in stated[combo])):   # two lines for one cell are fine only when each holds in its own situation
                fail(f"The cell {', '.join(combo)} is stated twice")
            stated.setdefault(combo, []).append(statement)
    if rest is not None:
        table['rest_unused'] = all(combo in stated for combo in combos)   # said as a warning (library.table_issues, DOC-034)
        for combo in combos:
            stated.setdefault(combo, [rest])
    rows = []
    for combo in sorted(stated, key=order.get):
        for statement in stated[combo]:
            row = {key: value for key, value in statement.items() if key not in {'members', 'cells', 'means'}}
            row['cells'] = [{'text': member} for member in combo] + [dict(cell) for cell in statement['cells']]
            rows.append(row)
    table['columns'] = names + values
    table['rows'] = rows
    read = table.get('read') or {'key': [], 'absent': {}, 'marks': {}, 'between': 'refuse'}
    if not read['key']:
        read['key'] = list(names)   # unless the table says otherwise, a question must name every axis
    table['read'] = read
    table['authored'] = {'statements': len(statements), 'rows': len(rows)}
    table.pop('statements', None)
    return table


def heading_match(written: str, headings: list[str]) -> str | None:
    """The heading a name written in a view or read line stands for, or None. `"Rivet diameter [mm]"` and `"Rivet diameter"` both name the heading `Rivet diameter [mm]`:
    the unit is part of the heading but not of its name, so a line may write either (when both carry a unit it must be the same one)."""
    if written in headings:
        return written
    name, unit = split_heading(written)
    for heading in headings:
        other, other_unit = split_heading(heading)
        if other == name and (unit is None or other_unit is None or unit == other_unit):
            return heading
    return None


def resolve_view(table: dict, fail) -> None:
    """A view names axes only, each once; what neither side names goes to the other side (down by default), so one short clause is enough. The result is `across` and `down`, which together hold every axis."""
    axes = [axis['name'] for axis in table.get('axes') or []]
    if not axes:
        fail('A view arranges the axes of a table: write the table with axes first')
    view = table['view']
    for side in ('across', 'down'):
        for index, name in enumerate(view.get(side, [])):
            heading = heading_match(name, axes)
            if heading is None:
                fail(f"view {side} names {name!r}, which is not an axis of the table: {', '.join(axes)}")
            view[side][index] = heading     # the axis as the table spells it, with its unit
    named = view.get('across', []) + view.get('down', [])
    if len(set(named)) != len(named):
        fail('An axis is named twice in the view: it goes across or down, not both')
    rest = [name for name in axes if name not in named]
    if 'across' in view and 'down' not in view:
        table['view'] = {'across': view['across'], 'down': rest}
    elif 'down' in view and 'across' not in view:
        table['view'] = {'across': rest, 'down': view['down']}
    else:
        table['view'] = {'across': view['across'], 'down': view['down'] + rest}


def check_read(table: dict, fail) -> None:
    """A read block may name only what the table has: its keys are axes or columns, a marker governs a column that exists."""
    headings = list(table.get('columns', []))
    names = [split_heading(column)[0] for column in headings]
    read = table['read']
    for index, key in enumerate(read['key']):
        heading = heading_match(key, headings)
        if heading is None:
            fail(f"read key {key!r} is not a column or axis of the table: {', '.join(names)}")
        read['key'][index] = heading     # as the table spells it, so a key that names every axis is the default whichever way it was written
    for marker, mark in read['marks'].items():
        if mark['on'] is not None:
            heading = heading_match(mark['on'], headings)
            if heading is None:
                fail(f"read mark {marker!r} governs {mark['on']!r}, which is not a column of the table: {', '.join(names)}")
            mark['on'] = split_heading(heading)[0]     # a footnote governs a column by its name, without the unit
    if read.get('interpolate') is not None:
        heading = heading_match(read['interpolate'], headings)
        if heading is None:
            fail(f"read between interpolate names {read['interpolate']!r}, which is not a column of the table")
        read['interpolate'] = split_heading(heading)[0]


def apply_types(table: dict) -> dict:
    """Give a parsed table unit its `column_names`, `column_units` and, on every cell that reads as a number, a `typed` value. Done in place."""
    split = [split_heading(column) for column in table.get('columns', [])]
    table['column_names'] = [name for name, _ in split]
    table['column_units'] = [unit for _, unit in split]
    for row in table.get('rows', []):
        for cell, unit, name in zip(row['cells'], table['column_units'], table['column_names']):
            quantity = cell.get('quantity')
            if quantity is not None:
                cell['typed'] = {'kind': 'quantity', 'value': quantity['value'], 'unit': units.label(quantity['unit']) if quantity.get('unit') else (unit or '')}
            else:
                typed = parse_value(cell.get('text', ''), unit)
                if typed is not None:
                    cell['typed'] = typed
            if cell.get('typed') and is_difference(name):
                cell['typed']['difference'] = True
    return table



def is_difference(name: str | None) -> bool:
    """A column of temperature differences ('dT', 'ΔT', 'Temperature rise'), not readings: 10 °C there is 10 K, not 283.15 K."""
    name = (name or '').strip()
    return bool(name) and bool(re.match(r'^(?:d|Δ|delta\s*)[A-ZΘθ]', name) or re.search(r'\b(?:rise|difference|change|increase|drop)\b', name, re.I))


CELSIUS_ZERO = 273.15


def to_si(typed: dict) -> dict | None:
    """The same value in the base unit of its family, for comparing across units. None for a value with no unit, and for a formula (it has no value until its variables are given)."""
    if not typed.get('unit') or typed.get('kind') == 'formula':
        return None
    family = units.family(typed['unit'])
    if family is None:
        return None
    base = next(iter(units.FAMILIES[family]))
    offset = CELSIUS_ZERO if units.normal(typed['unit']) == 'degc' and not typed.get('difference') else 0.0   # a reading of 20 °C is 293.15 K; a difference of 20 °C is 20 K
    scale = lambda value: units.convert(value, typed['unit'], base) + offset   # noqa: E731
    if typed['kind'] == 'range':
        middle = {'nominal': scale(typed['nominal'])} if 'nominal' in typed else {}
        return {**typed, **middle, 'low': scale(typed['low']), 'high': scale(typed['high']), 'unit': base, 'family': family}
    return {**typed, 'value': scale(typed['value']), 'unit': base, 'family': family}


def show(typed: dict | None) -> str:
    """A cell as a person reads it: '5.5 mm', '3.4 - 4.8 Nm', '<= 25 mm'."""
    if not typed:
        return ''
    unit = f" {typed['unit']}" if typed.get('unit') else ''
    if typed['kind'] == 'formula':
        return typed['expression']
    if typed['kind'] == 'range':
        return f"{typed['low']:g} - {typed['high']:g}{unit}"
    if typed['kind'] == 'bound':
        return f"{typed['op']} {typed['value']:g}{unit}"
    return f"{typed['value']:g}{unit}"
