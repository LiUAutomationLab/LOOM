"""Parts made from inside an assembly (gap audit 2026-12-13, AS-010 and AS-015).

  component.new_part  {name, at, way?, parent?, shape?, width?, depth?, height?}: New part here. A part file of its own in the project (a sketch on
                      its ground plane, pulled up), put in with that sketch on the face clicked and mated there. The sketch is then edited to the
                      shape wanted: the first one is a rectangle or a circle, so the part can be seen, held and mated from the start.
  component.save_out  {name, class_name}: a body drawn in the assembly itself (a virtual part) gets a part file of its own, and an instance of it
                      stands in its place."""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.studio.assembly_levels import WORD, _sc, set_bindings, swap, words_read

PART = '''MT {name} {{
  descriptor {{ role Part; usage Template; }}
  about {{ summary "A part made in place in {assembly}: {shape}."; }}
  outputs {{
    output Solid solid source steps.body.solid;
  }}
  parameters {{
    parameter Length height default {height};
  }}
  steps {{
    // the ground plane lies on the face the part was started on
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = ground.plane;
    outline.entities = [{entities}];
    module Geometry.Solids.ExtrudeClosedProfile body;
    body.profile = outline.profile;
    body.plane = outline.plane;
    body.distance = inputs.height;
  }}
}}
'''
NAME = re.compile(r'[A-Za-z_]\w*')


def _millimetres(value, fallback: float, what: str) -> float:
    found = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*(?:mm)?\s*', str(fallback if value in (None, '') else value))
    if not found or not float(found[1]):
        raise ValueError(f'The {what} is a size in mm, such as 20')
    return float(found[1])


def part_text(name, assembly, shape, width, depth, height) -> str:
    if shape == 'circle':
        entities, words = f'"circle outer O {width / 2:g}mm"', f'a round of {width:g} mm, {height:g} mm high'
    elif shape == 'rectangle':
        x, y = width / 2, depth / 2
        corners = [('a', -x, -y), ('b', x, -y), ('c', x, y), ('d', -x, y)]
        entities = ', '.join([f'"point {key} {px:g}mm {py:g}mm"' for key, px, py in corners] + ['"line front a b"', '"line right b c"', '"line back c d"', '"line left d a"'])
        words = f'a block of {width:g} x {depth:g} mm, {height:g} mm high'
    else:
        raise ValueError('The first shape is a rectangle or a circle')
    return PART.format(name=name, assembly=assembly, shape=words, height=f'{height:g} mm', entities=entities)


def new_part(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.part_snap import snap
    from mtstudio.studio.project_places import part_file
    from mtstudio.studio.studio_server import create_file
    path, name = str(params.get('source_path') or ''), str(params.get('name') or '').strip()
    if not NAME.fullmatch(name):
        raise ValueError('Give the new part a name: letters, numbers and _, starting with a letter')
    if not params.get('at'):
        raise ValueError('Click the face the new part starts on')
    width, depth, height = (_millimetres(params.get(key), fallback, key) for key, fallback in (('width', 20), ('depth', 20), ('height', 10)))
    if not path.startswith('User Library/') or len(path.split('/')) < 3:
        raise ValueError('Save the assembly in a project first: the part file goes beside it')
    relative = part_file(root, path.split('/')[1], name)
    text = part_text(name, Path(path).stem, str(params.get('shape') or 'rectangle'), width, depth, height)
    target = Path(root) / relative
    replay = target.is_file() and target.read_text(encoding='utf-8').replace('\r\n', '\n') == text
    if not replay:
        create_file(Path(root), relative, text)
    cls = relative.removeprefix('User Library/').removesuffix('.mt').replace('/', '.')
    try:
        changed, message, extra = snap(root, source, {'source_path': path, 'class': cls, **{key: params[key] for key in ('at', 'way', 'parent', 'entity') if params.get(key)}})
    except Exception:
        if not replay:
            target.unlink(missing_ok=True)
        raise
    return changed, f'Made {name}. {message}', {**extra, 'class': cls, 'file': relative, 'sketch': 'outline'}


# ---------------------------------------------------------------- a body of the assembly as a part file (AS-015)
def save_out(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.assembly_mates import GROUPING, is_component, is_mate
    from mtstudio.studio.studio_extraction import extract_modules
    sc, name, class_name = _sc(), str(params.get('name') or ''), str(params.get('class_name') or '').strip()
    path, modules = str(params.get('source_path') or ''), {row['name']: row for row in sc.list_modules(source)}
    row = sc._row(source, name)
    if row['class'] == GROUPING:
        source, name = _unwrapped(source, name, row)
    elif is_component(modules[name]):
        raise ValueError(f'{name} has a file of its own already')
    elif is_mate(modules[name]):
        raise ValueError(f'{name} is a mate: choose the body')
    rows, inside = sc._rows(source), [name]
    while True:      # what only this body reads goes with it
        more = [key for key in rows if key not in inside and not is_component(modules[key]) and not is_mate(modules[key])
                and (readers := {other for other in rows if key in words_read(source, rows[other])}) and readers <= set(inside)
                and not re.search(r'\b(?:steps|algorithm)\.' + re.escape(key) + r'\.', source)]
        if not more:
            break
        inside += more
    changed, _, made = extract_modules(root, source, {'class_name': class_name, 'names': inside, 'source_path': path, 'role': 'Part'})
    return changed, f'Saved {name} as the part {class_name}', {'name': made['instance'], 'class': made['class'], 'class_path': made['class_path']}


def _unwrapped(source, name, row) -> tuple[str, str]:
    """(the assembly with a named component of one body read as that body, the step that makes the body)."""
    sc = _sc()
    solids = sc.source_binding(source, row, 'solids')
    found = re.fullmatch(r'\[\s*(\w+)\.(\w+)\s*\]', solids)
    if not found:
        raise ValueError(f'{name} holds several bodies: save them one at a time')
    plain = {'solids', 'name', 'units', 'grounded', 'parent'}
    more = [port for port in row['binding_spans'] if port not in plain]
    if more:
        raise ValueError(f'{name} sets {", ".join(more)} of its own: put that on the body first')
    body = f'{found[1]}.{found[2]}'
    edits = [(*sc._line_cut(source, a, b), '') for a, b in sc._ranges(source, row)]
    changed = sc._apply(source, edits)
    changed = re.sub(r'\boutput\s+List<Solid>(\s+\w+\s+source\s+(?:steps|algorithm)\.)' + re.escape(name) + r'\.parts\s*;', lambda match: f'output Solid{match[1]}{body};', changed)
    changed = swap(changed, WORD + re.escape(name) + r'\.parts\[0\]', body)
    return swap(changed, WORD + re.escape(name) + r'\.parts\b', f'[{body}]'), found[1]


READ_COMMANDS = {}
EDIT_COMMANDS = {
    'component.new_part': ('New part here: a part file of its own, started with a sketch on the face clicked and mated there',
                           'name; at: [x, y, z] (m); way?: [nx, ny, nz]; parent?: the body clicked (module.port); shape?: rectangle | circle; width?; depth?; height? (mm)', new_part),
    'component.save_out': ('A body drawn in the assembly gets a part file of its own, with an instance in its place', 'name: its last step, or the component that names it; class_name', save_out)}
