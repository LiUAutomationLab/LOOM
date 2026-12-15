"""A layout part (gap audit 2026-12-13, AS-013): a part of points and lines the others are placed on. It is shown, not counted (as Reference only), and
the points it gives are offered as places for the other parts.

  component.layout          {name, layout?}: mark or unmark the part (descriptor lists `layout_parts` and `reference_only`)
  component.layout_points   read: {points: [{part, point, text, position}], targets: [{part, kind, text}]}: the points, lines and planes the layout parts give
A sketch of the assembly itself is a layout too (SK-136): `layout.points.pivot`, `layout.lines.top` and `layout.plane`. A skeleton (SK-138) is a part file
that says `skeleton true`: put into an assembly it is a layout part at once. `output Plane rail source steps.sk.plane;` gives out a whole sketch, read as
`frame.rail.points.pivot`.

  skeleton.publish          {name: step, as?, off?}: a plane, axis, point or sketch of this file is given to the assemblies that use it, or no longer
  component.onto_layout     {name, target, face? | at?, way?}: the part's own origin on a point, its flat face on a plane or its round face on a line; it
                            follows the layout when that moves"""
from __future__ import annotations

import re

from mtstudio.studio.assembly_levels import _sc

KEY = 'layout_parts'


def layout_names(source: str) -> list[str]:
    from mtstudio.studio.studio_document import _read_block
    return re.findall(r'"(\w+)"', _read_block(source, 'descriptor').get(KEY) or '') if KEY in source else []


def set_layout(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.component_marks import set_reference
    from mtstudio.studio.studio_document import _store
    name, on = str(params.get('name') or ''), params.get('layout', True) not in (False, 'false', 0)
    _sc()._row(source, name)
    changed = set_reference(root, source, {'name': name, 'reference': on})[0]
    names = [row for row in layout_names(source) if row != name] + ([name] if on else [])
    return _store(changed, KEY, names), f'{name} ' + ('is a layout now: shown, not counted' if on else 'counts as a part again'), {}


KINDS = {'Point': 'point', 'Line': 'line', 'Plane': 'plane'}


def _moved(root, source, name) -> bool:
    """Whether a mate or a move of this file puts the part somewhere else than its own file does."""
    from mtstudio.studio.mate_line_text import lines_of
    if any((row['mate_line'].get('part') or [None])[0] == name for row in lines_of(source).values()):
        return True
    try:
        return _sc().standing_body(root, source, name)[0].split('.')[0] != name
    except ValueError:      # a layout of points alone has no body to move
        return False


def layout_outputs(root, source: str, wire: dict) -> list[dict]:
    """[{part, kind: point | line | plane, port, text: layout.port, value}]: what the layout parts of a built assembly give. A layout part that a mate
    moved is left out: what it gives stays where its own file has it, so a part put on it would stand beside it."""
    sc, names = _sc(), layout_names(source)
    rows = sc._rows(source)
    sketches = own_sketches(rows)
    if not names and not sketches:
        return []
    given = {parts[1]: entry.get('outputs') or {} for entry in wire.get('program_trace') or [] if len(parts := str(entry.get('instance_path') or '').split('.')) == 2}
    found = [{'part': name, 'kind': KINDS[port['type']], 'port': port['name'], 'text': f'{name}.{port["name"]}', 'value': value}
            for name in names if name in rows and not _moved(root, source, name) for port in sc._method(root, rows[name]['class']).get('outputs', [])
            if port['type'] in KINDS and isinstance(value := given.get(name, {}).get(port['name']), dict)]
    found += [{'part': name, 'kind': 'plane', 'port': 'plane', 'text': f'{name}.plane', 'value': plane} for name in sketches if isinstance(plane := given.get(name, {}).get('plane'), dict)]
    return [item for row in found for item in (row, *_drawn(row))]


def own_sketches(rows) -> list[str]:
    return [name for name, row in rows.items() if row['class'] == 'Geometry.Sketches.Sketch']


def _drawn(row) -> list[dict]:
    """The named points and lines of the sketch a plane comes from."""
    drawn = row['value'].get('drawn') if row['kind'] == 'plane' else None
    if not isinstance(drawn, dict) or drawn.get('many'):
        return []
    points = {key: at for key, at in (drawn.get('points') or {}).items() if not key.startswith('_')}
    lines = {key: [points[end] for end in edge['ends']] for key, edge in (drawn.get('edges') or {}).items() if edge['kind'] == 'line' and all(end in points for end in edge['ends'])}
    one = lambda kind, name, value: {'part': row['part'], 'kind': kind, 'port': f'{row["port"]}.{kind}s.{name}',
                                     'text': (row['part'] if row['port'] == 'plane' else row['text']) + f'.{kind}s.{name}', 'value': value}
    return [*(one('point', key, {'coordinates': at}) for key, at in points.items()),
            *(one('line', key, {'startPoint': {'coordinates': a}, 'endPoint': {'coordinates': b}}) for key, (a, b) in lines.items() if not key.startswith('_'))]


def layout_points(root, payload: dict) -> dict:
    from mtstudio.studio.studio_source_editing import authored_workspace
    source = payload['source']
    if not layout_names(source) and not own_sketches(_sc()._rows(source)):
        return {'points': [], 'targets': []}
    found = layout_outputs(root, source, authored_workspace(root, payload['source_path'], source).get('wireframe') or {})
    return {'points': [{'part': row['part'], 'point': row['port'], 'text': row['text'], 'position': row['value']['coordinates']} for row in found
                       if row['kind'] == 'point' and row['value'].get('coordinates')],
            'targets': [{'part': row['part'], 'kind': row['kind'], 'text': row['text']} for row in found]}


def onto_layout(root, source: str, params: dict) -> tuple[str, str, dict]:
    sc, name, target = _sc(), str(params.get('name') or ''), str(params.get('target') or params.get('point') or '')
    part, _, port = target.partition('.')
    sketch = part in own_sketches(sc._rows(source))
    if not sketch and part not in layout_names(source):
        raise ValueError(f'{part or "That"} is not a layout part')
    if re.search(r'(?:^|\.)(points|lines)\.\w+$', port):      # something drawn in a sketch: it has to be there
        there = next((row for row in layout_points(root, {'source': source, 'source_path': params.get('source_path')})['targets'] if row['text'] == target), None)
        kind = there and there['kind']
    else:
        kind = next((KINDS[row['type']] for row in sc._method(root, sc._row(source, part)['class']).get('outputs', []) if row['name'] == port and row['type'] in KINDS), None)
    if not kind:
        raise ValueError(f'{part} gives no point, line or plane called {port}')
    if sketch:
        from mtstudio.studio.output_names import _made_from
        if _made_from(source, part, name):
            raise ValueError(f'{part} is drawn on {name}, so {name} cannot stand on it. Draw the layout on a plane of the assembly')
    elif _moved(root, source, part):
        raise ValueError(f'{part} is moved by a mate here, and what it gives stays where its own file has it. Take the mate of {part} away first')
    reference, body = sc.standing_body(root, source, name)
    if body != 'Solid':
        raise ValueError(f'{name} is a set of bodies: mate one of them')
    if kind == 'point':
        changed, _, made = sc.insert_module(root, source, {'class': 'Geometry.Assembly.MateSolid', 'separate': True, 'bindings': {
            'solid': reference, 'fromPoint': '{coordinates:[0 mm, 0 mm, 0 mm]}', 'fromFrame': '"part"', 'toPoint': target}})
        return changed, f'{name} stands on {port} of {part}', {'mate': made['name']}
    face, at = str(params.get('face') or ''), params.get('at')
    if re.fullmatch(r'[\w.]+', face):
        start = f'Face("{face}")'
    elif isinstance(at, (list, tuple)) and len(at) == 3:
        start = sc._inline_pick(*at, *(params.get('way') or []))
    else:
        raise ValueError(f'{target} is a {kind}: say which {"flat" if kind == "plane" else "round"} face of {name} goes on it')
    changed, _, made = sc.insert_module(root, source, {'class': 'Geometry.Joints.Constrain', 'separate': True, 'framePicks': params.get('source_path'), 'bindings': {
        'solid': reference, 'fromPoint': start, 'toPlane' if kind == 'plane' else 'toLine': target,
        **({'kind': '"concentric"'} if kind == 'line' else {}), **({'flip': 'true'} if params.get('flip') in (True, 'true', 1) else {})}})
    return changed, f'{name} is on {port} of {part}', {'mate': made['name']}


def is_skeleton(source: str) -> bool:
    from mtstudio.studio.studio_document import _read_block
    return _read_block(source, 'descriptor').get('skeleton') == 'true'


def mark_skeleton(root, source: str, name: str, method: dict) -> str:
    """A skeleton just put in is a layout part."""
    path = method.get('source_path') or ''
    try:
        text = (root / path).read_text(encoding='utf-8') if path else ''
    except OSError:
        return source
    return set_layout(root, source, {'name': name})[0] if 'skeleton' in text and is_skeleton(text) else source


def publish(root, source: str, params: dict) -> tuple[str, str, dict]:
    sc, name = _sc(), str(params.get('name') or '')
    row = sc._row(source, name)
    ports = [port for port in sc._method(root, row['class']).get('outputs', []) if port['type'] in KINDS]
    port = next((item for item in ports if item['name'] == 'plane'), ports[0] if ports else None)
    if not port:
        raise ValueError(f'{name} makes no point, line or plane to give out')
    found = re.compile(r'\boutput\s+\w+\s+(\w+)\s+source\s+(?:steps|algorithm)\s*\.\s*' + name + r'\s*\.\s*' + port['name'] + r'\s*;')
    there = [item[1] for item in found.finditer(sc.mask(source))]
    if params.get('off') in (True, 'true', 1):
        if not there:
            raise ValueError(f'{name} is not given out')
        for label in there:
            source = sc.remove_output(root, source, {'name': label})[0]
        return source, f'{name} is for this file alone again', {}
    if there:
        raise ValueError(f'{name} is given out already, as {there[0]}')
    taken = {item[1] for item in re.finditer(r'\boutput\s+[\w<>, ]+?\s+(\w+)\s*(?:source\b|;)', sc.mask(source))}
    label = str(params.get('as') or name)
    if not re.fullmatch(r'[A-Za-z_]\w*', label) or label in taken:
        raise ValueError(f'{label} is {"the name of another output" if label in taken else "not a name: use letters, digits and _"}')
    from mtstudio.language.mt_source_document import sections
    section = next((item for item in sections(source) if item['name'] == 'methodSignature'), None)
    if not section:
        raise ValueError('This file has no outputs section to give things out with')
    outputs = [item for item in re.finditer(r'\boutput\b[^;]*;', sc.mask(source)[:section['end']]) if item.start() > section['open']]
    line = f'output {port["type"]} {label} source steps.{name}.{port["name"]};'
    if outputs:
        from mtstudio.studio.studio_commands import past_comment
        end = past_comment(source, outputs[-1].end())
        indent = re.match(r'\s*', source[source.rfind('\n', 0, outputs[-1].start()) + 1:outputs[-1].start()])[0]
        changed = source[:end] + '\n' + indent + line + source[end:]
    else:
        changed = source[:section['open'] + 1] + '\n    ' + line + source[section['open'] + 1:]
    return changed, f'{name} can be used in other parts now, as {label}' + (', with its points and lines by name' if row['class'].endswith('.Sketch') else ''), {'output': label}


READ_COMMANDS = {'component.layout_points': ('The points, lines and planes the layout parts give, to place other parts on', '', layout_points)}
EDIT_COMMANDS = {'skeleton.publish': ('Give a plane, axis, point or sketch of this part to the assemblies that use it, or stop giving it', 'name: step; as?: the name to give it; off?: true', publish),
                 'component.layout': ('Layout: a part of points and lines the others are placed on; shown, not counted', 'name; layout?: true | false', set_layout),
                 'component.onto_layout': ('Put a part on a layout part: its own origin on a point, a flat face on a plane, or a round face on a line', 'name; target: layout.port; face?: its name, or at: [x, y, z] m and way: [x, y, z] of a click; flip?', onto_layout)}
