"""A tool used on one body of a list takes that body's place in the list that is shown.

An end cap on one member of a frame makes a changed copy of that member. The frame went on showing its own copy too, so the member was drawn,
weighed and cut twice (audit TR-009, 2026-12-13). The output of the list is pointed at one `let` line that names what stands in for which item:

    let List<Solid> frame_shown = [if i == 0 then end_cap_1.solid else frame.members[i] for i in range(count(frame.members))];

Nothing is moved or renumbered, so the list keeps its length and order. The line grows with each member that is changed, goes with the last of
them, and belongs to these commands only: any other way of writing it is left alone.
"""
from __future__ import annotations

import re

from mtstudio.language.mt_source_document import mask, sections

WHERE = r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?'
ITEM = re.compile(r'\s*(' + WHERE + r')\s*\[\s*(\d+)\s*\]\s*')
SHOWN = re.compile(r'let List<Solid> (\w+) = \[((?:if (\w+) == \d+ then ' + WHERE + r'(?:\[\d+\])? else )+)(' + WHERE + r')\[\3\] for \3 in range\(count\(\4\)\)\];')
CHANGED = re.compile(r'if \w+ == (\d+) then (' + WHERE + r'(?:\[\d+\])?) else ')
LIST_OUTPUT = r'(output\s+List<Solid>\s+\w+\s+source\s+(?:steps|algorithm)\.)({})(\s*;)'


def _signature(source):
    return next((row for row in sections(source) if row['name'] == 'methodSignature'), None)


def shown_lists(source):
    """The lines of this kind: {start, end, name, base, changed: {item number: what stands there}, variable}."""
    masked = mask(source)
    return [{'start': m.start(), 'end': m.end(), 'name': m.group(1), 'variable': m.group(3), 'base': m.group(4),
             'changed': {int(number): text for number, text in CHANGED.findall(m.group(2))}} for m in SHOWN.finditer(masked)]


def _written(row):
    v, base = row['variable'], row['base']
    changes = ''.join(f'if {v} == {number} then {text} else ' for number, text in sorted(row['changed'].items()))
    return f"let List<Solid> {row['name']} = [{changes}{base}[{v}] for {v} in range(count({base}))];"


def _point_output(source, old, new):
    """The output line of a list shown as `old` reads `new`; None when no output shows it."""
    signature = _signature(source)
    found = signature and re.compile(LIST_OUTPUT.format(re.escape(old))).search(mask(source), signature['open'], signature['end'])
    return source[:found.start(2)] + new + source[found.end(2):] if found else None


def _read_ports(method, bindings):
    """The bindings a class changes or uses up: not the bodies it only looks at (REFERENCE_SOLID_PORTS)."""
    from mtstudio.studio.studio_commands import REFERENCE_SOLID_PORTS
    reference = REFERENCE_SOLID_PORTS.get(method.get('qualified_class'), set()) | {'axisSolid', 'parent', 'parentRest', 'fitTo'}
    return [str(value) for port, value in bindings.items() if port not in reference]


def take_place(source, name, method, bindings):
    """The source with module `name` shown in the place of the one list item it was made from, or None when that is not what it does."""
    from mtstudio.studio import studio_commands as sc
    shown = sc._shown_result(method, bindings)
    if shown is None or shown['type'] != 'Solid':
        return None
    result, rows = f"{name}.{shown['name']}", sc._rows(source)
    if name not in rows:
        return None
    values = _read_ports(method, bindings)
    for row in shown_lists(source):      # a step on a body that already stands in a list: it takes that body's place
        hit = next((number for number, text in row['changed'].items() if any(re.search(r'(?<![\w.])' + re.escape(text) + r'(?![\w\[])', value) for value in values)), None)
        if hit is not None:
            row['changed'][hit] = result
            return _placed(source, row, rows)
    items = [found for found in (ITEM.fullmatch(value) for value in values) if found]
    if len(items) != 1:      # two items of a list made one (a union): the list cannot say that
        return None
    base, number = items[0].group(1), int(items[0].group(2))
    if any(re.search(r'(?<![\w.])' + re.escape(base) + r'(?![\w\[])', value) for value in values):      # it reads the whole list too (a union of all the copies): nothing of the list is left to show
        return None
    row = next((row for row in shown_lists(source) if row['base'] == base), None)
    if row:
        if number in row['changed']:      # the item is already changed by another step: this one is a second version of it, shown beside
            return None
        row['changed'][number] = result
        return _placed(source, row, rows)
    words = set(re.findall(r'\w+', mask(source)))
    stem, count = f"{base.split('.')[0]}_shown", 2
    shown = stem
    while shown in words:
        shown, count = f'{stem}_{count}', count + 1
    changed = _point_output(source, base, shown)
    if changed is None:
        return None
    variable = next(letter for letter in ('i', 'k', 'n', 'item', 'index') if letter not in rows)
    return _placed(changed, {'start': None, 'name': shown, 'variable': variable, 'base': base, 'changed': {number: result}}, sc._rows(changed))


def _placed(source, row, rows):
    """The line written where everything it names has been made: after the last of those modules, or where it stood when that is late enough."""
    from mtstudio.studio import studio_commands as sc
    named = [re.match(r'\w+', text).group(0) for text in (row['base'], *row['changed'].values())]
    last = max([sc._ranges(source, rows[key])[-1][1] for key in named if key in rows] or [0])
    if row['start'] is not None:
        if row['start'] >= last:
            return source[:row['start']] + _written(row) + source[row['end']:]
        start, end = sc._line_cut(source, row['start'], row['end'])
        source = source[:start] + source[end:]
        rows = sc._rows(source)
        last = max([sc._ranges(source, rows[key])[-1][1] for key in named if key in rows] or [0])
    at = sc.past_comment(source, last)
    return source[:at] + '\n' + sc._indent(source, rows) + _written(row) + source[at:]


def give_back(source, name):
    """The source without module `name` in any of these lists: the body it was made from stands there again. With no changed item left the list's own
    output is back. The same source when `name` stands in none."""
    from mtstudio.studio import studio_commands as sc
    own = re.compile(re.escape(name) + r'\.\w+')
    for row in reversed(shown_lists(source)):
        for number in [number for number, text in row['changed'].items() if own.fullmatch(text)]:
            spans = (sc._rows(source).get(name) or {}).get('binding_spans', {})
            before = [source[slice(*span)].strip() for span in spans.values()]
            # what it was made from, when that is a changed body itself (a plate on a capped member); else the list's own item
            earlier = next((text for text in before if re.fullmatch(r'[A-Za-z_]\w*\.[A-Za-z_]\w*', text) and _item_of(source, text, row['base']) == number), None)
            if earlier:
                row['changed'][number] = earlier
            else:
                del row['changed'][number]
            if row['changed']:
                source = source[:row['start']] + _written(row) + source[row['end']:]
            else:
                start, end = sc._line_cut(source, row['start'], row['end'])
                source = source[:start] + source[end:]
                source = _point_output(source, row['name'], row['base']) or source
                break
            row = next(item for item in shown_lists(source) if item['name'] == row['name'])
    return source


def _item_of(source, text, base, depth=0):
    """The number of the item of `base` that a module's result was made from, through the modules it went through; None when it was not."""
    from mtstudio.studio import studio_commands as sc
    row = sc._rows(source).get(text.split('.')[0])
    if row is None or depth > 50:
        return None
    for start, end in row['binding_spans'].values():
        value = source[start:end].strip()
        found = ITEM.fullmatch(value)
        if found and found.group(1) == base:
            return int(found.group(2))
        if re.fullmatch(r'[A-Za-z_]\w*\.[A-Za-z_]\w*', value):
            number = _item_of(source, value, base, depth + 1)
            if number is not None:
                return number
    return None


def stands_in(source, name):
    """Whether module `name` is shown in the place of a list item."""
    return any(re.match(r'\w+', text).group(0) == name for row in shown_lists(source) for text in row['changed'].values())
