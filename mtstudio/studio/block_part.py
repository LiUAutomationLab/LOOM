"""Parts made from the layout of an assembly (audit SK-137, 2026-12-14): the layout is a sketch of the assembly with blocks in it.

  component.blocks      read: {blocks: [{sketch, block, copies: [name], without: [name]}]}: the blocks drawn here; `without`: copies no part stands on yet
  component.from_block  {sketch, block, name, height?}: a part file whose first sketch is the block, and an instance of it on every copy (PlaceSolid with
                        onSketch and copy). The parts follow the sketch. Asked again under the same name, only the copies without a part get one.
The sketch in the part is a copy of the block: after that the part is edited in its own file."""
from __future__ import annotations

import json
import re
from pathlib import Path

from mtstudio.studio import project_places
from mtstudio.studio.assembly_levels import _sc
from mtstudio.studio.new_part import NAME, PART, _millimetres

PLACE = 'Geometry.Operations.PlaceSolid'


def _layouts(source):
    """{sketch: {'blocks': [row of sketch_shapes], 'copies': {copy: (block, scale)}}} of the sketches of this file."""
    from mtstudio.kernel import sketch_blocks
    from mtstudio.studio.sketch_shapes import _of_file, _sketches, _statements
    out = {}
    for row in _of_file(source, 'This file'):
        out.setdefault(row['sketch'], {'blocks': [], 'copies': {}})['blocks'].append(row)
    for name, row in _sketches(source).items():
        for text in _statements(source, row) if name in out else []:
            words = sketch_blocks.tokens(text)
            if words[:1] == ['insert'] and len(words) > 4:
                out[name]['copies'][words[1]] = (words[2], float(words[words.index('scale') + 1]) if 'scale' in words else 1.0)
    return out


def _placed(source, sketch) -> set[str]:
    """The copies of a sketch that a part stands on."""
    sc, out = _sc(), set()
    for row in sc._rows(source).values():
        if row['class'] == PLACE and re.sub(r'\s', '', sc.source_binding(source, row, 'onSketch')) == f'{sketch}.plane':
            out.add(sc.source_binding(source, row, 'copy').strip().strip('"'))
    return out


def blocks(root, payload) -> dict:
    source = payload['source']
    rows = []
    for sketch, found in _layouts(source).items():
        taken = _placed(source, sketch)
        for row in found['blocks']:
            copies = [name for name, (block, _) in found['copies'].items() if block == row['name']]
            rows.append({'sketch': sketch, 'block': row['name'], 'copies': copies, 'without': [name for name in copies if name not in taken]})
    return {'blocks': rows}


def part_text(name, assembly, row, height) -> str:
    """The part file: the block and the blocks it needs, one copy of it at the origin, pulled up."""
    from mtstudio.studio.sketch_shapes import _metres
    loose = next((size['name'] for size in row['sizes'] if _metres(size['value']) is None), None)
    if loose:
        raise ValueError(f'The size {loose} of block {row["name"]} follows something else in the assembly, and a part file cannot read that. Give it a number first')
    lines = ',\n'.join('      ' + json.dumps(text, ensure_ascii=False) for text in [*row['statements'], f'insert shape {row["name"]} 0mm 0mm fixed'])
    sizes = f'\n    outline.sizes = [{", ".join(size["name"] + " = " + size["value"] for size in row["sizes"])}];' if row['sizes'] else ''
    text = PART.replace('[{entities}];', '[\n{entities}\n    ];{sizes}').replace('made in place in {assembly}: {shape}', '{shape} of the layout in {assembly}')
    text = text.replace('the ground plane lies on the face the part was started on', 'the ground plane lies on the layout, and the base point of the block is the origin')
    return text.format(name=name, assembly=assembly, shape=f'block {row["name"]}', height=f'{height:g} mm', entities=lines, sizes=sizes)


def from_block(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.kernel.geometry_export import evaluated_meshes
    from mtstudio.studio.studio_server import create_file
    sc, path = _sc(), str(params.get('source_path') or '')
    sketch, block, name = (str(params.get(key) or '').strip() for key in ('sketch', 'block', 'name'))
    if not NAME.fullmatch(name):
        raise ValueError('Give the part a name: letters, numbers and _, starting with a letter')
    if not path.startswith('User Library/') or len(path.split('/')) < 3:
        raise ValueError('Save the assembly in a project first: the part file goes beside it')
    found = _layouts(source).get(sketch) or {'blocks': [], 'copies': {}}
    row = next((row for row in found['blocks'] if row['name'] == block), None)
    if not row:
        raise ValueError(f'{sketch or "This file"} has no block called {block}. Make one first: select its lines in the sketch, then Make block')
    copies = [copy for copy, (of, _) in found['copies'].items() if of == block and copy not in _placed(source, sketch)]
    scaled = [copy for copy in copies if abs(found['copies'][copy][1] - 1) > 1e-9]
    copies = [copy for copy in copies if copy not in scaled]
    if not copies:
        raise ValueError(f'{", ".join(scaled)} {"is" if len(scaled) == 1 else "are"} drawn at another scale, and a part has one size' if scaled
                         else f'Every copy of {block} has its part' if any(of == block for of, _ in found['copies'].values()) else f'{block} is not used in {sketch}: insert a copy first')
    relative = project_places.part_file(root, path.split('/')[1], name)
    target = Path(root) / relative
    cls = relative.removeprefix('User Library/').removesuffix('.mt').replace('/', '.')
    again = target.is_file() and any(step['class'] == cls for step in sc._rows(source).values()) and f'insert shape {block} ' in target.read_text(encoding='utf-8')
    replay = False
    if not again:
        text = part_text(name, Path(path).stem, row, _millimetres(params.get('height'), 10, 'height'))
        replay = target.is_file() and target.read_text(encoding='utf-8').replace('\r\n', '\n') == text
        if not replay:
            create_file(Path(root), relative, text)
    try:
        if not again:
            try:
                built, why = evaluated_meshes(root, relative), ''
                solid = any(mesh.get('volume') for mesh in built[0])
            except ValueError as failure:
                solid, why = False, f' ({failure})'
            if not solid:
                raise ValueError(f'Block {block} has no closed outline to pull up{why}. Draw the outline of the part in the block, then make the part')
        changed, made = source, []
        for copy in copies:
            changed, _, part = sc.insert_module(root, changed, {'class': cls, 'separate': True})
            changed, _, place = sc.insert_module(root, changed, {'class': PLACE, 'separate': True, 'expose': True, 'bindings': {'solid': f'{part["name"]}.solid', 'onSketch': f'{sketch}.plane', 'copy': f'"{copy}"'}})
            made.append(part['name'])
    except Exception:
        if not again and not replay:
            target.unlink(missing_ok=True)
        raise
    note = f'. Not on {", ".join(scaled)}: drawn at another scale' if scaled else ''
    said = f'{len(made)} more of {name}' if again else f'Made {name}, {len(made)} of it'
    return changed, f'{said}, on {", ".join(copies)} of {sketch}{note}', {'class': cls, 'file': relative, 'sketch': 'outline', 'name': made[0], 'names': made}


READ_COMMANDS = {'component.blocks': ('The sketch blocks of this assembly, with their copies and which of them no part stands on yet', '', blocks)}
EDIT_COMMANDS = {'component.from_block': ('Make a part from a block of a layout sketch: a part file that starts with the block, and an instance on every copy that follows the sketch',
                                          'sketch; block; name; height? (mm)', from_block)}
