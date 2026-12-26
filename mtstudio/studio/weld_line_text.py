"""Weld lines as text (language/mt_weld_lines: `weld tube to plate size 4 mm process "TIG" as seam;`).

    edit_weld(source, name, bindings)     the line with those inputs changed; written as a module first when the line has no words for one of them
    as_weld_line(source, name)            a WeldJoint module as a line, when a line says the same
    named_weld(source, old, new)          the line with its name said, for a rename
    keep_weld_names(before, after, gone)  the lines that lost their counted name to a delete say it"""
from __future__ import annotations

import re

from mtstudio.language.mt_weld_lines import CLASS, VALUES, WORD

QUIET = {'avoid': ('', '[]'), 'material': ('', '"Steel"'), 'colour': ('', '""'), 'simple': ('', 'false'), 'size': ('',), 'process': ('',)}      # what a line leaves out
BODY = re.compile(r'^(?:\[\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*\]|([A-Za-z_]\w*)\.([A-Za-z_]\w*))$')


def _sc():
    from mtstudio.studio import studio_commands
    return studio_commands


def welds_of(source: str) -> dict:
    return {name: row for name, row in _sc()._rows(source).items() if row.get('weld_line')}


def _end(source: str, text: str) -> str | None:
    """`tube` or `tube.parts` for the bodies an input reads, or None when they are not those of one part."""
    from mtstudio.language.mt_mate_lines import ports_of
    from mtstudio.language.mt_weld_lines import _bodies
    found = BODY.match(str(text or '').strip())
    if not found:
        return None
    part, port = found[1] or found[3], found[2] or found[4]
    ports = ports_of(source, {name: row['class'] for name, row in _sc()._rows(source).items() if not row.get('mate_line') and not row.get('weld_line')})
    plain = lambda said: re.sub(r'\s+', '', said)
    for written, end in ((part, {'part': part, 'port': ''}), (f'{part}.{port}', {'part': part, 'port': port})):
        if plain(_bodies(end, ports)[1]) == plain(text):
            return written
    return None


def line(source: str, texts: dict, name: str | None) -> str | None:
    """The line that says these inputs, or None when it cannot."""
    ends = [_end(source, texts.get(port)) for port in ('solidsA', 'solidsB')]
    if not all(ends):
        return None
    for port, text in texts.items():
        if port not in ('solidsA', 'solidsB', *VALUES) and str(text or '').strip() not in QUIET.get(port, ()):
            return None
    said = [WORD, ends[0], 'to', ends[1]]
    said += [f'{word} {str(texts[word]).strip()}' for word in VALUES if str(texts.get(word) or '').strip()]
    return ' '.join([*said, *(['as ' + name] if name else [])]) + ';'


def _module(row: dict, texts: dict) -> str:
    return ' '.join([f"module {CLASS} {row['id']};", *(f"{row['id']}.{port} = {str(text).strip()};" for port, text in texts.items() if str(text or '').strip())])


def edit_weld(source: str, name: str, bindings: dict) -> str:
    row = _sc()._row(source, name)
    texts = {**row['binding_texts'], **{port: text for port, text in bindings.items() if text is not None}}
    for port, text in bindings.items():
        if text is None:
            texts.pop(port, None)
    said = line(source, texts, name if row['weld_line'].get('named') else None)
    written = said or _module(row, texts)
    return _sc()._apply(source, [(*row['span'], written)])


def as_weld_line(source: str, name: str) -> tuple[str, bool]:
    """(the text, whether it is a line now). The name stays."""
    sc = _sc()
    row = sc._rows(source).get(name)
    if not row or row['class'] != CLASS or row.get('weld_line'):
        return source, False
    texts = {port: source[start:end] for port, (start, end) in row['binding_spans'].items()}
    said = line(source, texts, name)
    if not said:
        return source, False
    ranges = sc._ranges(source, row)
    if any('//' in source[start:end] for start, end in ranges) or name in sc._repeated(source):      # a comment inside it would be lost; a line stands outside loops
        return source, False
    first = next(((start, end) for start, end in ranges if start <= row['span'][0] < end), ranges[0])
    return sc._apply(source, [(*first, said), *((*sc._line_cut(source, start, end), '') for start, end in ranges if (start, end) != first)]), True


def named_weld(source: str, old: str, new: str) -> str:
    row = _sc()._row(source, old)
    if row['weld_line'].get('named'):
        return source
    return _sc()._apply(source, [(row['span'][1] - 1, row['span'][1] - 1, f' as {old}')])


def keep_weld_names(before: str, after: str, gone: str) -> str:
    """A weld without a name of its own is counted (tube_weld, tube_weld2): when one is taken away, the others keep the names other lines read."""
    was = [(name, before[slice(*row['span'])]) for name, row in welds_of(before).items() if name != gone]
    now = list(welds_of(after).items())
    if len(was) != len(now):
        return after
    edits = [(row['span'][1] - 1, row['span'][1] - 1, f' as {name}') for (name, _), (here, row) in zip(was, now) if name != here and not row['weld_line'].get('named')]
    return _sc()._apply(after, edits) if edits else after


def add_weld(root, source: str, said: str) -> tuple[str, str, dict]:
    """`weld tube to plate size 4 mm;` put at the end of the steps, with the model output that draws its beads."""
    from mtstudio.language.mt_descriptor import parse_descriptor
    sc = _sc()
    before, section = set(welds_of(source)), sc._algorithm(source)
    indent = sc._indent(source, sc._rows(source))
    if sc._one_line(source, section):
        changed = sc._append_line(source, section, f'{said};', indent)
    else:
        at = section['end'] - 1
        while at > section['open'] + 1 and source[at - 1].isspace():
            at -= 1
        changed = source[:at] + f'\n{indent}{said};' + source[at:]
    parse_descriptor(changed)      # what is wrong with the line is said in its own words
    name = next(iter(set(welds_of(changed)) - before), '')
    if not name:
        raise ValueError(f'This is not read as a weld: {said};')
    ends = lambda row: {(row['weld_line'][side]['part'], row['weld_line'][side]['port']) for side in ('a', 'b')}
    made = welds_of(changed)
    twice = next((other for other, row in made.items() if other != name and ends(row) == ends(made[name])), '')
    if twice:      # a second bead on the first: counted twice in the mass and the weld table (an agent laid three, 2026-12-23)
        one, two = (made[name]['weld_line'][side]['part'] for side in ('a', 'b'))
        raise ValueError(f'{one} and {two} are welded already, by {twice}, and that weld follows the parts when they change. To change its size, edit {twice}')
    changed, _ = sc._expose_output(changed, name, sc._method(root, CLASS))
    return changed, f'Welded: {said};', {'name': name}
