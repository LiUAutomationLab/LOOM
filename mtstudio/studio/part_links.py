"""Links between the parts of an assembly: an input of one part that reads another (gap audit 2026-12-13, AS-012).

  links.list    read: [{name, input, type, text, reads, state: live | frozen, can_freeze, can_break}] of the whole assembly
  links.freeze  {name?, input?}: the input keeps the value it has now; the link is remembered in the descriptor (frozen_links). No name: all of them
  links.thaw    {name?, input?}: a frozen input reads the other part again
  links.break   {name?, input?}: the link goes for good; the input keeps its value, or its default when it has one that is no body

A mate is not a link in this sense: it holds a part in place and is listed with the mates. A body cannot be written as a value, so a link that reads a
body can be broken, not frozen."""
from __future__ import annotations

import math
import re

from mtstudio.studio.assembly_levels import _sc, set_bindings, words_read

KEY = 'frozen_links'
ROW = re.compile(r'^(\w+)\.(\w+) = (.+)$', re.S)


def _frozen(source) -> dict[tuple[str, str], str]:
    from mtstudio.studio.studio_document import _read_block, _unquote
    text = _read_block(source, 'descriptor').get(KEY) or ''
    found = (ROW.match(_unquote(item)) for item in re.findall(r'"((?:[^"\\]|\\.)*)"', text))
    return {(row[1], row[2]): row[3] for row in found if row}


def _keep(source, rows) -> str:
    from mtstudio.studio.studio_document import _store
    return _store(source, KEY, [f'{name}.{port} = {text}' for (name, port), text in rows.items()]) if rows or KEY in source else source


def links_of(root, source) -> list[dict]:
    from mtstudio.studio.assembly_mates import is_component, is_mate
    sc = _sc()
    rows, modules, frozen = sc._rows(source), {row['name']: row for row in sc.list_modules(source)}, _frozen(source)
    parts, out = {name for name, row in modules.items() if row.get('class') and is_component(row)}, []
    for name in [key for key in rows if key in parts]:
        types = None
        for port, (a, b) in rows[name]['binding_spans'].items():
            text = source[a:b].strip()
            others = _parts_read(source, rows, text, parts, is_mate) - {name}
            held = frozen.get((name, port))
            if not others and not held:
                continue
            if types is None:
                types = {item['name']: item for item in sc._all_inputs(sc._method(root, rows[name]['class']))}
            kind = str(types.get(port, {}).get('type') or '')
            body = kind not in ('Length', 'Angle', 'Real', 'Integer', 'Ratio', 'String', 'Boolean', 'Point', 'List<Point>')
            reads = sorted(others or set(re.findall(r'(?<![\w.])([A-Za-z_]\w*)(?=\.)', held)) & parts)
            out.append({'name': name, 'input': port, 'type': kind, 'text': held or text, 'value': text if held else '', 'reads': reads, 'state': 'frozen' if held else 'live',
                        **_followed(source, rows, held or text), 'can_freeze': not body, 'can_break': not body or not types.get(port, {}).get('required')})
    return out


def _parts_read(source, rows, text, parts, is_mate) -> set[str]:
    """The parts an expression reads, also through the steps in between."""
    todo, seen, out = re.findall(r'(?<![\w.])([A-Za-z_]\w*)(?=\.)', text), set(), set()
    while todo:
        word = todo.pop()
        if word in seen or word not in rows:
            continue
        seen.add(word)
        if word in parts:
            out.add(word)
        elif is_mate({'class': rows[word]['class']}) and 'solid' in rows[word]['binding_spans']:      # the part where its mate leaves it: that part, not what holds it
            todo += re.findall(r'(?<![\w.])([A-Za-z_]\w*)(?=\.)', source[slice(*rows[word]['binding_spans']['solid'])])
        else:
            todo += words_read(source, rows[word])
    return out


def _followed(source, rows, text) -> dict:
    """What a link to the shape of a neighbour follows, in words (Geometry.Assembly.PartLink, in_place_links.py)."""
    step = rows.get(text.split('.')[0]) or {}
    if step.get('class') != 'Geometry.Assembly.PartLink':
        return {}
    said = {port: source[a:b].strip() for port, (a, b) in step['binding_spans'].items()}
    own = next((said[port] for port in ('point', 'line', 'plane') if port in said), None)
    faces = re.findall(r'"([^"]+)"', said.get('faces', ''))
    return {'shape': True, 'says': own or f'{(said.get("take") or "edge").strip(chr(34))} of {said.get("neighbour", "").split(".")[0]}: {" and ".join(dict.fromkeys(faces))}'}


def links_list(root, payload: dict) -> dict:
    return {'links': links_of(root, payload['source'])}


def _chosen(root, source, params, state=None) -> list[dict]:
    rows = [row for row in links_of(root, source) if params.get('name') in (None, '', row['name']) and params.get('input') in (None, '', row['input'])
            and (state is None or row['state'] == state)]
    if not rows:
        raise ValueError('No such link' if params.get('name') else 'There are no such links between the parts')
    return rows


def _values(root, path, source) -> dict:
    """{(part, input): the value it was built with}."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    result = authored_workspace(root, path, source)
    if result.get('evaluation_error') or result.get('compilation_error'):
        raise ValueError(str(result.get('evaluation_error') or result.get('compilation_error')))
    return {(parts[1], port): value for entry in (result.get('wireframe') or {}).get('program_trace') or []
            if len(parts := str(entry.get('instance_path') or '').split('.')) == 2 for port, value in (entry.get('inputs') or {}).items()}


def _values_or_kept(root, path, source, rows) -> dict:
    """The values now. An assembly that does not build because such a link lost what it followed gives the ones the parts' files keep, so the link can
    still be frozen or broken."""
    try:
        return _values(root, path, source)
    except ValueError:
        from mtstudio.studio.in_place_links import kept_points
        sc, out = _sc(), {}
        for row in rows:
            default = next((item.get('default') for item in sc._all_inputs(sc._method(root, sc._row(source, row['name'])['class'])) if item['name'] == row['input']), None)
            points = kept_points(default) if row['type'] == 'List<Point>' else None
            if points is None:
                raise
            out[(row['name'], row['input'])] = [{'coordinates': point} for point in points]
        return out


def written(kind: str, value) -> str:
    """A value of a build as it is typed in MT."""
    number = lambda item, scale=1.0: f'{round(item * scale, 9) + 0.0:.12g}'
    if kind == 'Boolean':
        return 'true' if value else 'false'
    if kind == 'String':
        return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"') + '"'
    if kind == 'Length':
        return number(value, 1000) + ' mm'
    if kind == 'Angle':
        return number(math.degrees(value)) + ' deg'
    if kind == 'Point':
        return '{coordinates:[' + ', '.join(number(item, 1000) + ' mm' for item in value['coordinates']) + ']}'
    if kind == 'List<Point>':
        return '[' + ', '.join(written('Point', item) for item in value) + ']'
    if kind in ('Real', 'Integer', 'Ratio'):
        return number(value)
    raise ValueError('a body cannot be written as a value')


def freeze(root, source: str, params: dict) -> tuple[str, str, dict]:
    rows = _chosen(root, source, params, 'live')
    able = [row for row in rows if row['can_freeze']]
    if not able:
        raise ValueError(f'{rows[0]["name"]}.{rows[0]["input"]} reads a body, which cannot be kept as a value: break the link instead')
    values, kept, changed = _values_or_kept(root, params['source_path'], source, able), _frozen(source), source
    for row in able:
        key = (row['name'], row['input'])
        if key not in values:
            raise ValueError(f'The value of {".".join(key)} now cannot be read')
        kept[key] = row['text']
        changed = set_bindings(changed, row['name'], {row['input']: written(row['type'], values[key])})
    left = [f'{row["name"]}.{row["input"]}' for row in rows if not row['can_freeze']]
    return _keep(changed, kept), _said(able, 'keeps its value now', 'keep their values now') + (f'. Still live, they read a body: {", ".join(left)}' if left else ''), {}


def _said(rows, one, many):
    return f'{", ".join(row["name"] + "." + row["input"] for row in rows)} {one if len(rows) == 1 else many}'


def thaw(root, source: str, params: dict) -> tuple[str, str, dict]:
    rows, kept, changed = _chosen(root, source, params, 'frozen'), _frozen(source), source
    for row in rows:
        changed = set_bindings(changed, row['name'], {row['input']: kept.pop((row['name'], row['input']))})
    return _keep(changed, kept), _said(rows, 'follows again', 'follow again'), {}


def break_link(root, source: str, params: dict) -> tuple[str, str, dict]:
    rows, kept, changed, values = _chosen(root, source, params), _frozen(source), source, None
    stuck = [row for row in rows if not row['can_break']]
    if stuck:
        raise ValueError(f'{_said(stuck, "needs", "need")} a body to work on: give another one instead of breaking the link')
    for row in rows:
        key = (row['name'], row['input'])
        if row['state'] == 'live':
            if row['can_freeze']:
                values = _values_or_kept(root, params['source_path'], source, rows) if values is None else values
                from mtstudio.studio.in_place_links import without_link
                changed = without_link(changed, row['name'], row['input'], written(row['type'], values[key]))
            else:
                changed = set_bindings(changed, row['name'], {row['input']: None})
        kept.pop(key, None)
    return _keep(changed, kept), _said(rows, 'is on its own now', 'are on their own now'), {}


WHICH = 'name?; input? (none: all of them)'
READ_COMMANDS = {'links.list': ('The links between the parts of this assembly: inputs of a part that read another part', '', links_list)}
EDIT_COMMANDS = {'links.freeze': ('Freeze links between parts: the input keeps its value now, and the link is remembered', WHICH, freeze),
                 'links.thaw': ('A frozen link follows the other part again', WHICH, thaw),
                 'links.break': ('Break links between parts for good: the input keeps its value', WHICH, break_link)}
