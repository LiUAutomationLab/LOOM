"""How a table looks, as a small graph of parts and boundaries that anything can compose (docs/architecture/MT_TABLE_LOOKS.md).

A table says what it holds (axes, values, cells) and how it is arranged (`view`). Its *look* says what is drawn around that: the lines between its parts, the shading of its parts, the
emphasis of its text. A look is not specific to one table or to one renderer. It is written the same way in any table, in a few `look` statements:

    look grid;                       a preset to start from: plain, rules, grid, bands
    look line groups heavy;          a line on a boundary: <edge> <weight> [solid|dashed|dotted]
    look shade groups alternate soft;   a tone on a part: <part> [alternate] <tone>
    look text heading caps;          emphasis of the text of a part: <part> <emphasis>

The vocabulary is one graph. Its nodes are the PARTS of a table and the BOUNDARIES between them; its edges say which parts a boundary separates and which style sits on which node.
`look_graph` gives that graph to an agent, `resolve` gives the look a renderer draws (every edge and part has a value: the preset first, then the statements in order), and `vocabulary`
lists every word that is allowed. A renderer that draws tables (the Documents workspace, a PDF export, a drawing sheet) reads the resolved look and nothing else.
"""
from __future__ import annotations

# parts: the pieces of a table that can be shaded or have their text set
PARTS = {
    'table': 'the whole table',
    'heading': 'the heading rows, over the value columns',
    'labels': 'the row labels down the left',
    'body': 'the cells that hold values',
    'rows': 'each row of the body',
    'columns': 'each value column',
    'groups': 'the blocks of rows that share the outermost row label',
    'colgroups': 'the blocks of columns that share the outermost column heading',
    'spans': 'a value that spans several columns',
    'notes': 'the footnotes and legends under the table',
}
# boundaries: where a line can be drawn, and which two parts it separates (the second is the outside, for the edge of the table)
EDGES = {
    'outer': ('table', None, 'the top and bottom of the table'),
    'sides': ('table', None, 'the left and right of the table'),
    'heading': ('heading', 'body', 'between the heading and the body'),
    'labels': ('labels', 'body', 'between the row labels and the values'),
    'rows': ('rows', 'rows', 'between one row and the next'),
    'columns': ('columns', 'columns', 'between one value column and the next'),
    'groups': ('groups', 'groups', 'between blocks of rows'),
    'colgroups': ('colgroups', 'colgroups', 'between blocks of columns'),
}
WEIGHTS = ('none', 'hair', 'thin', 'medium', 'heavy')
STYLES = ('solid', 'dashed', 'dotted')
TONES = ('none', 'soft', 'strong', 'accent')
EMPHASES = ('normal', 'bold', 'caps', 'italic')
SHADE_PARTS = ('heading', 'labels', 'groups', 'rows', 'spans')
TEXT_PARTS = ('heading', 'labels', 'spans', 'notes')


def _line(weight: str, style: str = 'solid') -> dict:
    return {'weight': weight, 'style': style}


def _look(lines: dict, shade: dict | None = None, text: dict | None = None) -> dict:
    full = {edge: _line('none') for edge in EDGES}
    full.update({edge: value if isinstance(value, dict) else _line(value) for edge, value in lines.items()})
    shades = {part: {'tone': 'none', 'alternate': False} for part in SHADE_PARTS}
    shades.update({part: {'tone': value[0], 'alternate': bool(value[1])} for part, value in (shade or {}).items()})
    texts = {part: 'normal' for part in TEXT_PARTS}
    texts.update(text or {})
    return {'line': full, 'shade': shades, 'text': texts}


PRESETS = {
    'plain': (_look({}), 'no lines, no shading'),
    'rules': (_look({'outer': 'heavy', 'heading': 'thin', 'groups': 'thin'}, text={'heading': 'caps'}), 'rules only, as a printed standard: heavy at the top and bottom, thin under the headings and between blocks'),
    'grid': (_look({'outer': 'heavy', 'sides': 'heavy', 'heading': 'medium', 'labels': 'thin', 'rows': 'thin', 'columns': 'thin', 'groups': 'medium', 'colgroups': 'medium'},
                   shade={'heading': ('soft', False), 'groups': ('soft', True)}, text={'heading': 'caps'}), 'every cell boxed, heavier at the edge and between blocks, alternate blocks lightly shaded'),
    'bands': (_look({'heading': 'thin', 'colgroups': 'thin'}, shade={'groups': ('soft', True)}, text={'heading': 'caps', 'labels': 'bold'}), 'no box: a guide under the heading, alternate blocks shaded'),
}
DEFAULT_PRESET = 'grid'


def vocabulary() -> dict:
    """Every word a `look` statement may use, for an agent to read before it writes one."""
    return {
        'presets': {name: description for name, (_, description) in PRESETS.items()},
        'statements': ['look <preset>;', 'look line <edge> <weight> [solid|dashed|dotted];', 'look shade <part> [alternate] <tone>;', 'look text <part> <emphasis>;'],
        'edges': {name: description for name, (_, _, description) in EDGES.items()},
        'weights': list(WEIGHTS), 'styles': list(STYLES), 'tones': list(TONES), 'emphases': list(EMPHASES),
        'shade_parts': {part: PARTS[part] for part in SHADE_PARTS}, 'text_parts': {part: PARTS[part] for part in TEXT_PARTS},
        'default': DEFAULT_PRESET,
        'order': 'The preset sets everything first, whatever its place in the table; the other statements then apply in the order written, so a later one wins.',
    }


def _choice(word: str, allowed, what: str, fail) -> str:
    if word not in allowed:
        fail(f"{what}: '{word}' is not one of {', '.join(allowed)}")
    return word


def add_statement(look: dict, words: list[str], fail) -> None:
    """Add one `look` statement (its words after `look`) to the table's raw look, {'preset': name or None, 'rules': [...]}, checking every word. `fail` raises the parser's error."""
    if not words:
        fail('Write a preset or a rule after `look`, for example look grid; or look line groups heavy;')
    head = words[0]
    if head in PRESETS:
        if len(words) != 1:
            fail(f"look {head} takes nothing after it. Add the changes as their own statements, for example look line groups heavy;")
        look['preset'] = head
    elif head == 'line':
        if not 3 <= len(words) <= 4:
            fail('A line rule is: look line <edge> <weight> [solid|dashed|dotted];')
        edge = _choice(words[1], tuple(EDGES), 'look line edge', fail)
        weight = _choice(words[2], WEIGHTS, 'look line weight', fail)
        style = _choice(words[3], STYLES, 'look line style', fail) if len(words) == 4 else 'solid'
        look.setdefault('rules', []).append({'kind': 'line', 'part': edge, 'weight': weight, 'style': style})
    elif head == 'shade':
        rest = words[1:]
        if len(rest) == 3 and rest[1] == 'alternate':
            part, alternate, tone = rest[0], True, rest[2]
        elif len(rest) == 2:
            part, alternate, tone = rest[0], False, rest[1]
        else:
            fail('A shade rule is: look shade <part> [alternate] <tone>;')
        _choice(part, SHADE_PARTS, 'look shade part', fail)
        _choice(tone, TONES, 'look shade tone', fail)
        look.setdefault('rules', []).append({'kind': 'shade', 'part': part, 'tone': tone, 'alternate': alternate})
    elif head == 'text':
        if len(words) != 3:
            fail('A text rule is: look text <part> <emphasis>;')
        part = _choice(words[1], TEXT_PARTS, 'look text part', fail)
        look.setdefault('rules', []).append({'kind': 'text', 'part': part, 'emphasis': _choice(words[2], EMPHASES, 'look text emphasis', fail)})
    else:
        fail(f"'look {head}' is not a look. Write a preset ({', '.join(PRESETS)}) or line, shade or text")


def resolve(raw: dict | None) -> dict:
    """The look a renderer draws: the preset (grid unless the table names one), then each rule in the order written. Every edge and part has a value."""
    raw = raw or {}
    base = PRESETS[raw.get('preset') or DEFAULT_PRESET][0]
    look = {'line': {k: dict(v) for k, v in base['line'].items()}, 'shade': {k: dict(v) for k, v in base['shade'].items()}, 'text': dict(base['text'])}
    for rule in raw.get('rules') or []:
        if rule['kind'] == 'line':
            look['line'][rule['part']] = _line(rule['weight'], rule['style'])
        elif rule['kind'] == 'shade':
            look['shade'][rule['part']] = {'tone': rule['tone'], 'alternate': rule['alternate']}
        else:
            look['text'][rule['part']] = rule['emphasis']
    look['preset'] = raw.get('preset') or DEFAULT_PRESET
    return look


def statements(raw: dict | None) -> list[str]:
    """The `look` lines of a raw look, as they are written in the table."""
    raw = raw or {}
    lines = [f"look {raw['preset']};"] if raw.get('preset') else []
    for rule in raw.get('rules') or []:
        if rule['kind'] == 'line':
            lines.append(f"look line {rule['part']} {rule['weight']}{'' if rule['style'] == 'solid' else ' ' + rule['style']};")
        elif rule['kind'] == 'shade':
            lines.append(f"look shade {rule['part']} {'alternate ' if rule['alternate'] else ''}{rule['tone']};")
        else:
            lines.append(f"look text {rule['part']} {rule['emphasis']};")
    return lines


def look_graph(resolved: dict) -> dict:
    """The resolved look as nodes and edges.
    nodes  Part (a piece of the table), Boundary (a place a line can go), Line (a weight and style), Fill (a tone, alternating or not), Text (an emphasis)
    edges  SEPARATES (a boundary lies between two parts, or between a part and the outside), HAS_LINE (a boundary is drawn with a line), HAS_FILL (a part is shaded), HAS_TEXT (a part's text is set)"""
    nodes, edges, seen = [], [], set()

    def node(ident: str, kind: str, label: str, **props):
        if ident not in seen:
            seen.add(ident)
            nodes.append({'id': ident, 'kind': kind, 'label': label, **props})
        return ident

    def edge(source: str, target: str, kind: str):
        edges.append({'id': f'e{len(edges)}', 'source': source, 'target': target, 'type': kind})

    for part, description in PARTS.items():
        node(f'part:{part}', 'Part', part, about=description)
    for name, (first, second, description) in EDGES.items():
        boundary = node(f'edge:{name}', 'Boundary', name, about=description)
        edge(boundary, f'part:{first}', 'SEPARATES')
        if second:
            edge(boundary, f'part:{second}', 'SEPARATES')
        line = resolved['line'][name]
        edge(boundary, node(f"line:{line['weight']}:{line['style']}", 'Line', f"{line['weight']} {line['style']}", weight=line['weight'], style=line['style']), 'HAS_LINE')
    for part, shade in resolved['shade'].items():
        if shade['tone'] != 'none':
            edge(f'part:{part}', node(f"fill:{shade['tone']}:{'alt' if shade['alternate'] else 'all'}", 'Fill', f"{'alternate ' if shade['alternate'] else ''}{shade['tone']}", tone=shade['tone'], alternate=shade['alternate']), 'HAS_FILL')
    for part, emphasis in resolved['text'].items():
        if emphasis != 'normal':
            edge(f'part:{part}', node(f'text:{emphasis}', 'Text', emphasis, emphasis=emphasis), 'HAS_TEXT')
    return {'nodes': nodes, 'edges': edges, 'preset': resolved['preset']}
