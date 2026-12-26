"""A weld between two parts of an assembly as one line of MT (docs: Welds as a joint, 2026-12-23).

    weld tube to plate size 4 mm;
    weld rib.parts to plate size 3 mm process "TIG" as ribWeld;

It says that the two parts are held together for good, and lays the beads where they touch. It never moves a part: the mates put the parts in place,
and the weld reads them there. A part is named by its module; `.parts` or another output may follow when the part gives several.

The parser makes a line the row a `module Geometry.Joints.WeldJoint` statement makes, as mt_mate_lines does for a mate; `texts` gives its inputs as
the long form writes them. `weld_line` on the row says it was written as a line."""
from __future__ import annotations

WORD = 'weld'
CLASS = 'Geometry.Joints.WeldJoint'
VALUES = ('size', 'process')


def starts(parser, word) -> bool:
    """`weld.size = 4 mm;` is an input of a module called weld; `weld tube to plate` is a weld."""
    return word == WORD and getattr(parser, 'in_algorithm', False) and parser.peek() not in {'.', '=', '(', ';', None}


def _part(parser):
    from mtstudio.language.mt_mate_lines import _end
    begin = parser.next_offset()
    names = [parser.name()]
    if parser.peek() == '.':
        parser.take('.')
        names.append(parser.name())
        if parser.peek() == '.':
            parser.fail(f'A weld joins two whole parts, not faces: write {WORD} {names[0]} to the other part', begin)
    return {'part': names[0], 'port': names[1] if len(names) > 1 else '', 'span': [begin, _end(parser)]}


def read(parser, start, line) -> dict:
    """The row of the line whose `weld` is taken, up to its `;`."""
    from mtstudio.language.mt_mate_lines import _end, _value
    if getattr(parser, 'loop_depth', 0):
        parser.fail(f'A weld line stands by itself in the steps, not inside a loop or an if: use the module {CLASS} there', start)
    said = {'a': _part(parser), 'values': {}}
    if parser.peek() != 'to':
        parser.fail(f"After the part write to and the part it is welded to; found '{parser.peek()}'")
    parser.take()
    said['b'], name = _part(parser), None
    while parser.peek() != ';':
        token = parser.take()
        word = token[1]
        if word == 'as':
            name = parser.name()
        elif word in VALUES:
            if word in said['values']:
                parser.fail(f"'{word}' is written twice in this line", token[2])
            said['values'][word] = _value(parser)
        else:
            parser.fail(f"'{word}' is not a word of a weld line: size, process and as may follow the second part", token[2])
    parser.take(';')
    return {'kind': 'module', 'class': CLASS, 'id': name or '', 'bindings': {}, 'binding_spans': {}, 'source_section': 'algorithm',
            'weld_line': said, 'line': line, 'span': [start, _end(parser)]}


def _bodies(end, ports):
    """(the expression, the text) of all the bodies of a part, as a list."""
    from mtstudio.language.mt_mate_lines import LISTS, _ref
    known = ports.get(end['part'], {})
    port = end['port'] or ('solid' if 'solid' in known or not known else next(iter(known)))
    text, one = f"{end['part']}.{port}", _ref(end['part'], port)
    return (one, text) if known.get(port, port in LISTS) else ({'kind': 'list', 'items': [one]}, f'[{text}]')


def settle(result, source, fail):
    """Give every weld line of a parsed file its name and its inputs. After mt_mate_lines.settle, so that no name is given twice."""
    from mtstudio.language.mt_mate_lines import SUPPRESSED, ports_of
    rows = [row for row in result['body'] if row.get('weld_line')]
    if not rows:
        return
    classes = {row['id']: row['class'] for row in result['body'] if row['kind'] == 'module' and not row.get('weld_line') and not row.get('mate_line')}
    lets = {row['id'] for row in result['body'] if row['kind'] == 'let'}
    ports = ports_of(source, classes)
    taken = {row['id'] for row in result['body'] if row.get('id')} | set(SUPPRESSED.findall(source))
    for row in rows:
        said = row['weld_line']
        for end in (said['a'], said['b']):
            if end['part'] not in classes and end['part'] not in lets:
                import difflib
                near = difflib.get_close_matches(end['part'], sorted(classes), 1)
                fail(f"There is no part called {end['part']}" + (f'. Did you mean {near[0]}?' if near else ''), end['span'][0])
        if said['a']['part'] == said['b']['part']:
            fail(f"Both ends of the weld are {said['a']['part']}: a weld joins two parts", row['span'][0])
        if row['id']:
            said['named'] = True
        else:
            base, number = f"{said['a']['part']}_{WORD}", 1
            while (name := base + (str(number) if number > 1 else '')) in taken:
                number += 1
            row['id'] = name
            taken.add(name)
        texts = {}
        for port, end in (('solidsA', said['a']), ('solidsB', said['b'])):
            row['bindings'][port], texts[port] = _bodies(end, ports)
        for word, (expression, span) in said['values'].items():
            row['bindings'][word], texts[word], row['binding_spans'][word] = expression, source[slice(*span)], span
        row['binding_texts'] = texts
