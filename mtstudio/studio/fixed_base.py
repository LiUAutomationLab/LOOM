"""The fixed part of an assembly (gap audit 2026-12-13, GAP-049, GAP-051, AS-033, AS-036). Ground covered only the parts above it, so it had to
come last and nothing said so; the first part was free until somebody fixed it.

Now one thing grounds a part: it is fixed, in the file's `fixed [...]` list (or a Component's `grounded`), whenever that is said:
  * the first part put in an assembly is fixed by itself (Float frees it);
  * a mate made with the fixed part as the one that moves is turned round, so the other part moves (`turn_round`);
  * fixing a part that mates already place turns those mates round (`fix_mated`), so its neighbour is mated onto it instead."""
from __future__ import annotations

import re

COMPONENT = 'Geometry.Assembly.Component'
ONE_PAIR = re.compile(r'^Geometry\.Joints\.(?:Constrain|(?:Rigid|Revolute|Slider|Cylindrical)Joint)$')     # those that read the same from both sides
OWN_FRAME = {'part': 'parent', 'parent': 'part'}


def _record(source: str) -> dict:
    from mtstudio.studio.assembly_mates import record
    from mtstudio.studio.studio_commands import list_modules
    return record(list_modules(source), source)


def said_fixed(source: str) -> set[str]:
    """The parts somebody (or the first insert) fixed; not the ones that only stand still because others are mated onto them."""
    from mtstudio.studio.studio_commands import list_modules
    from mtstudio.studio.studio_document import fixed_parts
    grounded = {row['name'] for row in list_modules(source) if str((row['bindings'] or {}).get('grounded', '')).strip() == 'true'}
    return grounded | set(fixed_parts(source))


def part_behind(source: str, text) -> str | None:
    """The component a reference like `bush1.solid` (a mate's result) is about."""
    from mtstudio.studio.assembly_mates import record
    from mtstudio.studio.studio_commands import list_modules
    if not text:
        return None
    probe = {'name': '__asked', 'class': 'Geometry.Joints.Constrain', 'line': 10 ** 9, 'bindings': {'solid': str(text)}}
    found = next((row for row in record([*list_modules(source), probe], source)['mates'] if row['name'] == '__asked'), None)
    return found['part'] if found else None


def _swapped(bindings: dict, known) -> dict:
    """The same mate from the other side: from... and to... inputs change places, and so do the part and its parent."""
    out = {}
    for port, text in bindings.items():
        other = {'solid': 'parent', 'parent': 'solid'}.get(port) or (
            'to' + port[4:] if port.startswith('from') and 'to' + port[4:] in known else
            'from' + port[2:] if re.match(r'to[A-Z]', port) and 'from' + port[2:] in known else port)
        if port in ('fromFrame', 'toFrame') and text is not None:
            word = str(text).strip().strip('"')
            text = f'"{OWN_FRAME.get(word, word)}"'
        out[other] = text
    return out


def _other_way(bindings: dict, class_name: str) -> dict:
    """Seen from the other side a joint's turn and slide have the other sign and its stops change places, unless its faces look at each other
    (flip), when both sides read the same."""
    if not class_name.endswith('Joint') or str(bindings.get('flip', 'false')).strip() == 'true':
        return bindings
    minus = lambda text: f'-({text})' if not re.fullmatch(r'0(\.0*)?\s*[a-z]*', str(text).strip()) else text
    out = dict(bindings)
    for port in ('angle', 'offset'):
        low, high = bindings.get(port + 'Min'), bindings.get(port + 'Max')
        out.pop(port + 'Min', None)
        out.pop(port + 'Max', None)
        if port in bindings:
            out[port] = minus(bindings[port])
        if low is not None:
            out[port + 'Max'] = minus(low)
        if high is not None:
            out[port + 'Min'] = minus(high)
    return out


def turn_round(source: str, class_name: str, bindings: dict, known) -> tuple[dict, str]:
    """(bindings, note): a new mate whose moving part is fixed moves the other part instead."""
    if not class_name.startswith('Geometry.Joints.') or not bindings.get('solid') or not bindings.get('parent') or 'fromPoint' not in known:
        return bindings, ''
    fixed = said_fixed(source)
    if not fixed:
        return bindings, ''
    part, parent = part_behind(source, bindings['solid']), part_behind(source, bindings['parent'])
    if part not in fixed or not parent or parent == part:
        return bindings, ''
    if parent in fixed:
        raise ValueError(f'{part} and {parent} are both fixed in place, so no mate can move them: Float one of them first')
    held = next((row['name'] for row in _record(source)['mates'] if parent in row['parts'] and row['parent'] and row['parent'] != part), None)
    if held:
        raise ValueError(f'{part} is fixed in place and {parent} is placed by {held} already: Float {part} first, or delete {held}')
    rest = [port for port in ('solids', 'more', 'start') if bindings.get(port) not in (None, '', '[]')]
    if rest or not ONE_PAIR.match(class_name):
        raise ValueError(f'{part} is fixed in place: click the face of {parent} first, so {parent} is the part that moves')
    return _other_way(_swapped(bindings, known), class_name), f' ({part} is fixed, so {parent} moves)'


# the mates that put the part's picked frame on the parent's: where the part stood before has no say in where it ends up
SETS_THE_PLACE = re.compile(r'^Geometry\.(?:Assembly\.MateSolid|Joints\.(?:Rigid|Revolute|Slider|Cylindrical|Ball|Planar|PinSlot)Joint)$')


def without_old_place(source: str, mate: str, class_name: str, bindings: dict) -> str:
    """`source` (with the new mate `mate` in it) without the placeDx, placeDy and placeDz of the part it moves. A part is set down beside the others when
    it is inserted; once a mate places it those lines say where it is not. They stay when they still count: a mate that leaves the place open (a
    Constrain, or only parallel), a pick written where the part was seen, or another step that reads the part. placeAngle stays: it turns the part."""
    from mtstudio.studio.studio_commands import _apply, _line_cut, _references, _rows
    word = lambda port: str(bindings.get(port) or '').strip().strip('"')
    part = re.fullmatch(r'\s*([A-Za-z_]\w*)\.\w+\s*', str(bindings.get('solid') or ''))
    if not SETS_THE_PLACE.match(class_name) or word('relation') not in ('', 'coincident') or word('fromFrame') != 'part' or not part:
        return source
    rows = _rows(source)
    row = rows.get(part[1])
    if not row or set(_references(source, part[1], rows)) - {mate, '(model output)'}:
        return source
    spans = [span for port, span in (row.get('binding_statement_spans') or {}).items() if port in ('placeDx', 'placeDy', 'placeDz')]
    return _apply(source, [(*_line_cut(source, *span), '') for span in spans])


def fix_first(root, before: str, changed: str, name: str) -> tuple[str, str]:
    """(source, note): the first part of an assembly stays where it was put."""
    from mtstudio.studio.studio_commands import list_modules
    from mtstudio.studio.studio_document import FIXED, _store, _read_block, fixed_parts
    try:
        role = (_read_block(before, 'descriptor').get('role') or '').strip()
    except ValueError:
        return changed, ''
    if role != 'Assembly' or fixed_parts(before):
        return changed, ''
    from mtstudio.studio.assembly_mates import FASTENERS, is_component
    if any(is_component(row) for row in list_modules(before) if row.get('class')):
        return changed, ''
    row = next((row for row in list_modules(changed) if row['name'] == name), None)
    if not row or not row.get('class') or row['class'] == COMPONENT or not is_component(row) or FASTENERS.match(row['class']):
        return changed, ''
    return _store(changed, FIXED, [name]), f'. {name} is the first part, so it is fixed in place (Float in its menu frees it)'


def fix_mated(root, source: str, name: str) -> tuple[str, list[str]]:
    """Turn round the mates that place `name`, so the part it was mated to is mated onto it: (source, the parts that now move). ValueError with the
    reason when it cannot be done without guessing."""
    from mtstudio.language.mt_source_document import mask
    from mtstudio.studio.studio_commands import _apply, _line_cut, _ranges, _rows, past_comment, _indent
    found = _record(source)
    holding = [row for row in found['mates'] if name in row['parts'] and row['parent']]
    if not holding:
        return source, []
    words = ' and '.join(row['name'] for row in holding)
    cannot = lambda why: ValueError(f'{name} is placed by {words}, and {why}: delete or suppress {words} first, or fix the part it is mated to')
    parents = list(dict.fromkeys(row['parent'] for row in holding))
    if len(parents) > 1:
        raise cannot(f'those mates hold it to several parts ({", ".join(parents)})')
    base = parents[0]
    if base in said_fixed(source):
        raise ValueError(f'{base}, the part {name} is mated to, is fixed already: Float {base} first')
    if any(not ONE_PAIR.match(row['class']) or row['count'] != 1 or len(row['parts']) != 1 for row in holding):
        raise cannot('a mate of that kind cannot be turned round')
    source, moved = fix_mated(root, source, base)      # the part it is mated to may itself be mated: the whole chain turns round
    rows = _rows(source)
    texts = {row['name']: {port: source[a:b].strip() for port, (a, b) in rows[row['name']]['binding_spans'].items()} for row in holding}
    chain = [row['name'] for row in holding]
    part_text, base_text = texts[chain[0]]['solid'], texts[chain[0]]['parent']
    for at, mate in enumerate(chain):
        own = texts[mate]
        if own.get('parent') != base_text or own.get('solid') != (part_text if at == 0 else f'{chain[at - 1]}.solid'):
            raise cannot('its mates are not one after the other on the same part')
        if any(own.get(port, '"world"').strip('"') == 'world' and own.get(point, '').startswith('Pick(')
               for port, point in (('fromFrame', 'fromPoint'), ('toFrame', 'toPoint'))):
            raise cannot('its picks were written before picks were kept on their parts (pick the faces again)')
        if any(own.get(port) not in (None, '[]') for port in ('solids', 'more', 'start')):
            raise cannot('a mate with more picks cannot be turned round')
    if not re.fullmatch(rf'{name}\.solid', part_text):
        raise cannot('something else changes the part before its mates')
    last, owned, quiet = chain[-1], [name, *chain], mask(source)      # quiet: without the names inside strings
    if re.search(r'\b(?!solid\b)\w', ' '.join(re.findall(rf'\b{re.escape(base)}\.(\w+)', ''.join(
            quiet[a:b] for key, row in rows.items() if key not in owned and key != base for a, b in _ranges(source, row))))):
        raise cannot(f'other steps read {base} in other ways than its body')
    from mtstudio.studio.studio_commands import _method
    lines = []
    for at, mate in enumerate(chain):
        known = {port['name'] for port in _method(root, rows[mate]['class']).get('parameters', [])} | {'solid', 'parent'}
        own = _swapped(texts[mate], known)
        own['solid'], own['parent'] = base_text if at == 0 else f'{chain[at - 1]}.solid', part_text
        own = _other_way(own, rows[mate]['class'])
        lines += [f"module {rows[mate]['class']} {mate};", *(f'{mate}.{port} = {text};' for port, text in own.items())]
    moved_text = '\n'.join(source[a:b] for a, b in _ranges(source, rows[name]))
    if any(re.search(rf'\b{re.escape(key)}\.', moved_text.replace(f'{name}.', '')) for key in rows if key != name):
        raise cannot(f'{name} is made from another part')
    indent = _indent(source, rows)
    spans = [_line_cut(source, a, b) for key in owned for a, b in _ranges(source, rows[key])]
    inside = lambda at: any(a <= at < b for a, b in spans)
    edits = [(a, b, '') for a, b in spans]
    # what drew or read the part after any of its mates reads the part itself: after the turn the steps between them hold the other part
    for text, now in ((base_text, f'{last}.solid'), *((f'{mate}.solid', part_text) for mate in chain)):
        edits += [(m.start(), m.end(), now) for m in re.finditer(rf'(?:(?<![\w.])|(?:(?<=\bsteps\.)|(?<=\balgorithm\.))){re.escape(text)}(?!\w)', quiet) if not inside(m.start())]
    anchor = base_text.split('.')[0]                                # the step that gave the base part as the mates read it
    at = past_comment(source, _ranges(source, rows[anchor])[-1][1])
    block = '\n' + '\n'.join(indent + line.strip() for line in [*moved_text.splitlines(), *lines])
    edits.append((at, at, block))
    return _apply(source, edits), [*moved, base]
