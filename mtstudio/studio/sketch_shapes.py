"""Shapes to drop in a sketch, and one sketch used in another part (audit SK-030, SK-114, SK-115).

sketch.shapes      the shapes the Insert shape list offers, each as a sketch block with its sizes and a small picture: the ones that come with
                   LOOM (ready_shapes), your own (User Library/SketchShapes) and the blocks of the other sketches of this file
sketch.save_shape  a block kept as your own shape: an MT file with one sketch, which can be opened and edited like any other
sketch.share       gives a sketch out of a part, so that a sketch in an assembly can follow it: one `output Plane` line
sketch.sources     the sketches a derived sketch here can follow: the ones of this file, and the ones the parts give out
"""
from __future__ import annotations

import functools
import json
import math
import re
from pathlib import Path

FOLDER = 'SketchShapes'
SKETCHES = ('Geometry.Sketches.Sketch', 'Geometry.Sketches.ReferenceSketch')
NAME = re.compile(r'[A-Za-z][A-Za-z0-9_]*\Z')
KINDS = {'mm': 'Length', 'cm': 'Length', 'm': 'Length', 'in': 'Length', 'ft': 'Length', 'deg': 'Angle', 'rad': 'Angle'}


# ---------------------------------------------------------------- reading
def _bound(source, row, port):
    span = row['binding_spans'].get(port)
    return source[slice(*span)] if span else ''


def _sketches(source):
    from mtstudio.studio.studio_commands import _rows
    return {name: row for name, row in _rows(source).items() if row['class'] in SKETCHES}


def _statements(source, row):
    """The statements written in a sketch, or [] for a list that is not plain text."""
    return [json.loads(text) for text in re.findall(r'"(?:[^"\\]|\\.)*"', _bound(source, row, 'entities'))]


def _sizes(source, row):
    """[{name, value}] of a sketch's sizes list. A comma inside brackets, as in max(a, b), is part of the value."""
    parts, deep = [''], 0
    for letter in _bound(source, row, 'sizes').strip()[1:-1]:
        deep += (letter in '([') - (letter in ')]')
        if letter == ',' and not deep:
            parts.append('')
        else:
            parts[-1] += letter
    return [{'name': part.split('=', 1)[0].strip(), 'value': part.split('=', 1)[1].strip()} for part in parts if '=' in part]


def _of_file(source, group, only=None):
    """The blocks a file's sketches hold, each with the blocks and the sizes it needs."""
    from mtstudio.kernel import sketch_blocks
    out = []
    for sketch, row in _sketches(source).items():
        if sketch == only:
            continue
        rows = [text for text in _statements(source, row) if sketch_blocks.is_block(text)]
        if not rows:
            continue
        sizes = _sizes(source, row)
        try:
            blocks = sketch_blocks.definitions(rows)
        except ValueError:
            continue      # the sketch itself says what is wrong with it
        texts = {text.split(None, 2)[1]: text for text in rows}
        for name in blocks:
            try:
                needs = sketch_blocks.needed(name, blocks)
            except ValueError:
                continue
            out.append({'name': name, 'title': f'{name} of {sketch}' if group == 'This file' else name, 'group': group, 'sketch': sketch,
                        'statements': [texts[one] for one in needs], 'sizes': _used(sizes, [texts[one] for one in needs])})
    return out


def _used(sizes, texts):
    """The sizes the statements name, and the ones those are worked out from, in their order."""
    words = {word for text in texts for word in re.findall(r'[A-Za-z_]\w*', text)}
    keep = []
    for size in reversed(sizes):
        if size['name'] in words:
            keep.insert(0, size)
            words |= set(re.findall(r'(?<![\w.])[A-Za-z_]\w*', size['value']))
    return keep


# ---------------------------------------------------------------- the pictures
def _metres(value):
    """A size typed as a number with a unit, in metres or radians, or None (it reads a parameter or another size)."""
    found = re.fullmatch(r'\s*(-?\d+(?:\.\d+)?(?:e-?\d+)?)\s*([a-z]*)\s*', str(value))
    if not found:
        return None
    factor = {'mm': 1e-3, 'cm': 1e-2, 'm': 1.0, 'in': 0.0254, 'ft': 0.3048, 'deg': math.pi / 180, 'rad': 1.0}.get(found[2])
    return int(found[1]) if not found[2] and re.fullmatch(r'\d+', found[1]) else float(found[1]) * factor if factor else None


def _kind(value):
    unit = re.search(r'([a-z]*)\s*$', str(value))[1]
    return KINDS.get(unit) or ('Integer' if re.fullmatch(r'\s*\d+\s*', str(value)) else 'Length')


@functools.lru_cache(maxsize=256)
def _picture(name, statements, sizes):
    """{path, box} of a block as an SVG path, v up, or {problem}. The numbers are in mm."""
    from mtstudio.kernel import sketch_blocks
    from mtstudio.kernel.sketch_sizes import spread
    values = [{'name': label, 'value': _metres(value), 'kind': _kind(value)} for label, value in sizes]
    try:
        raw = spread({'entities': [*statements, f'insert shape {name} 0 0 fixed'], 'sizes': [row for row in values if row['value'] is not None]})[0]
        made = sketch_blocks.geometry(name, sketch_blocks.definitions(raw['entities']), raw.get('dimensions') or [], raw.get('angles') or [])
    except ValueError as failure:
        return {'problem': str(failure)}
    runs = _runs(made)
    if not runs:
        return {'problem': 'It draws no lines'}
    us, vs = [u for run in runs for u, _ in run], [v for run in runs for _, v in run]
    text = ''.join('M' + 'L'.join(f'{u * 1000:.3f} {-v * 1000:.3f}' for u, v in run) for run in runs)
    return {'path': text, 'box': [round(number * 1000, 3) for number in (min(us), -max(vs), max(us) - min(us), max(vs) - min(vs))]}


def _runs(made):
    """Each edge of a block as a run of points: what a small picture needs."""
    points, radii = made['points'], made['radii']
    helps = {word for row in made['rows'] if row[0] == 'construction' for word in row[1:]}
    out = []
    for row in made['rows']:
        if row[0] in ('construction', 'infinite', 'oneway', 'weight', 'axis') or row[1] in helps:
            continue
        if row[0] == 'line':
            out.append([points[row[2]], points[row[3]]])
        elif row[0] == 'circle':
            (u, v), r = points[row[2]], radii.get(row[1], row[3])
            out.append([(u + r * math.cos(i * math.pi / 24), v + r * math.sin(i * math.pi / 24)) for i in range(49)])
        elif row[0] == 'arc':
            (u, v), a, b = points[row[2]], points[row[3]], points[row[4]]
            r, start, stop = math.dist((u, v), a), math.atan2(a[1] - v, a[0] - u), math.atan2(b[1] - v, b[0] - u)
            turn = (stop - start) % (2 * math.pi) or 2 * math.pi
            turn = turn - 2 * math.pi if 'cw' in row[5:] else turn
            out.append([(u + r * math.cos(start + turn * i / 24), v + r * math.sin(start + turn * i / 24)) for i in range(25)])
        elif row[0] == 'conic':
            out.append(_bend([points[row[2]], points[row[3]], points[row[4]]], float(row[5])))
        else:      # a control-point curve: its points are near enough for a picture this small
            from mtstudio.kernel.sketch_blocks import pole_start
            out.append([points[name] for name in row[pole_start(row):]])
    return out


def _bend(corners, rho):
    (a, q, b), w = corners, rho / (1 - rho)
    at = lambda t: tuple(((1 - t) ** 2 * a[i] + 2 * w * t * (1 - t) * q[i] + t * t * b[i]) / ((1 - t) ** 2 + 2 * w * t * (1 - t) + t * t) for i in (0, 1))
    return [at(i / 12) for i in range(13)]


# ---------------------------------------------------------------- the commands
def shapes(root: Path, payload: dict) -> dict:
    """Every shape the list offers: {shapes: [{name, title, group, statements, sizes, picture}]}."""
    from mtstudio.studio.ready_shapes import SHAPES, shape
    source, only = payload.get('source') or '', (payload.get('params') or {}).get('sketch')
    rows = [shape(name) for name in SHAPES]
    for path in sorted((root / 'User Library' / FOLDER).glob('*.mt')):
        try:
            own = [row for row in _of_file(path.read_text(encoding='utf-8'), 'My shapes') if row['name'].lower() == path.stem.lower()]
        except ValueError as failure:
            own = [{'name': path.stem, 'title': path.stem, 'group': 'My shapes', 'statements': [], 'sizes': [], 'problem': str(failure)}]
        rows += [{**row, 'path': f'User Library/{FOLDER}/{path.name}'} for row in own]
    rows += _of_file(source, 'This file', only) if source else []
    for row in rows:
        picture = {'problem': row['problem']} if row.get('problem') else _picture(row['name'], tuple(row['statements']), tuple((size['name'], size['value']) for size in row['sizes']))
        row.update(picture)
    return {'shapes': rows}


def save_shape(root: Path, payload: dict) -> dict:
    """Keep a block as a shape of your own: User Library/SketchShapes/NAME.mt. A shape of that name already there is never overwritten."""
    from mtstudio.kernel import sketch_blocks
    from mtstudio.studio.studio_server import create_file
    params = payload.get('params') or {}
    name, statements = str(params.get('name') or '').strip(), [str(text) for text in params.get('statements') or []]
    sizes = [{'name': str(row['name']), 'value': str(row['value']).strip()} for row in params.get('sizes') or []]
    if not NAME.match(name):
        raise ValueError('Give the shape a name of letters, digits and _, starting with a letter')
    blocks = sketch_blocks.definitions(statements)
    sketch_blocks.needed(name, blocks)
    loose = [row['name'] for row in sizes if _metres(row['value']) is None]
    if loose:
        raise ValueError(f'The size {loose[0]} of this block follows something else in the model. Give it a number first, then save the shape')
    picture = _picture(name, tuple(statements), tuple((row['name'], row['value']) for row in sizes))
    if picture.get('problem'):
        raise ValueError(picture['problem'])
    title = name[0].upper() + name[1:]
    rows = ',\n'.join('      ' + json.dumps(text, ensure_ascii=False) for text in [*statements, f'insert shape {name} 0mm 0mm fixed'])
    listed = f"    drawing.sizes = [{', '.join(row['name'] + ' = ' + row['value'] for row in sizes)}];\n" if sizes else ''
    text = f'''MT {title} {{
  descriptor {{ version "0.1"; usage Template; }}
  about {{ summary "A shape for sketches: Sketch > Insert shape puts it in as the block {name}."; }}
  outputs {{
    output ClosedProfile profile source steps.drawing.profile;
  }}
  parameters {{ }}
  steps {{
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XY";
    module Geometry.Sketches.Sketch drawing;
    drawing.plane = front.plane;
    drawing.entities = [
{rows}
    ];
{listed}  }}
}}
'''
    relative = f'User Library/{FOLDER}/{title}.mt'
    if (root / relative).exists():
        raise ValueError(f'You have a shape called {title} already. Give this one another name')
    create_file(root, relative, text, create_project=not (root / 'User Library' / FOLDER).exists())
    return {'path': relative, 'name': name}


def _shared(source):
    """{sketch: the output that gives it out} of a part's text."""
    sketches = _sketches(source)
    return {found[2]: found[1] for found in re.finditer(r'\boutput\s+Plane\s+(\w+)\s+source\s+(?:steps|algorithm)\.(\w+)\.plane\s*;', source) if found[2] in sketches}


def share(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Give a sketch out of this part: `output Plane NAME_plane source steps.NAME.plane;`."""
    from mtstudio.language.mt_source_document import sections
    name = str(params.get('name') or '')
    if name not in _sketches(source):
        raise ValueError(f'There is no sketch called {name} in this file')
    there = _shared(source).get(name)
    if there:
        return source, f'{name} is given out as {there} already', {'output': there}
    from mtstudio.studio.studio_commands import _free_name
    section = next(row for row in sections(source) if row['name'] == 'methodSignature')
    label = _free_name(source, name + '_plane')
    at = section['end'] - 1
    changed = source[:at] + f'\n    output Plane {label} source steps.{name}.plane;\n' + source[at:]
    return changed, f'Sketch {name} can be used in other parts now', {'output': label}


def sources(root: Path, payload: dict) -> dict:
    """The sketches a derived sketch can follow: {sources: [{reference, label}], closed: [{component, part, sketch}]}. `closed`: sketches of the
    parts that are not given out yet (sketch.share in the part does that)."""
    from mtstudio.studio.chat.request import class_path
    from mtstudio.studio.studio_commands import _rows
    source, sketch = payload['source'], (payload.get('params') or {}).get('sketch')
    found, closed = [{'reference': f'{name}.plane', 'label': name} for name in _sketches(source) if name != sketch], []
    for name, row in _rows(source).items():
        if not row['class'].count('.') or row['class'].startswith('Geometry.'):
            continue
        path = class_path(root, row['class'])
        if not path or not path.is_file():
            continue
        text = path.read_text(encoding='utf-8')
        given = _shared(text)
        for inner in _sketches(text):
            if inner in given:
                found.append({'reference': f'{name}.{given[inner]}', 'label': f'{name}: {inner}'})
            else:
                closed.append({'component': name, 'part': row['class'], 'sketch': inner})
    return {'sources': found, 'closed': closed}


EDIT_COMMANDS = {
    'sketch.share': ('Give a sketch out of this part, so a derived sketch in an assembly can follow it', 'name', share),
}
READ_COMMANDS = {
    'sketch.shapes': ('The ready shapes, your own shapes and the blocks of this file that a sketch can insert, each with its statements, sizes and outline', 'sketch? (leave this one out)', shapes),
    'sketch.save_shape': ('Keep a sketch block as a shape of your own, in User Library/SketchShapes', 'name; statements: [the block, and the blocks it needs first]; sizes?: [{name, value}]', save_shape),
    'sketch.sources': ('The sketches a derived sketch here can follow, in this file and given out by its parts', 'sketch? (leave this one out)', sources),
}
