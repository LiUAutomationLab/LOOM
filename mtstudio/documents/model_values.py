"""What a document can say about a model beyond its parameters: mass, volume, size, material and the parts list (DOC-036, DOC-038).

These come from building the model, which takes seconds, so a document never builds a model while it is read. `measure` builds the
model once and keeps what it found against the model's revision (a hash of its text); `cached` gives it back while the model is
unchanged. A document read before that, or after the model changed, shows the value as not measured yet and says so
(`read()['measure_needed']`), and the page asks the server to measure.

In text: `{Bicycle.mass}`, `{Bicycle.volume}`, `{Bicycle.size}`, `{Bicycle.size_x}` (y, z), `{Bicycle.parts}`, `{Bicycle.material}`.
A table: `table T-3 "Parts list" from Bicycle.parts;` is filled with one line per group of equal parts, as on a drawing.
"""
from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path

OUTPUTS = ('mass', 'volume', 'size', 'size_x', 'size_y', 'size_z', 'parts', 'material')
PARTS_LIST = 'parts'      # `from Bicycle.parts` on a table
# Production tables a document can hold too (Production audit PRD-041): `table T-4 "Cut list" from Frame.cutlist;`, filled from the same outputs as Make
PRODUCTION_TABLES = {'cutlist': ('mtstudio.kernel.geometry_frame', 'cut_list'), 'cost': ('mtstudio.kernel.geometry_cost', 'cost_estimate'),
                     'bends': ('mtstudio.kernel.geometry_sheet', 'bend_table'), 'weldtable': ('mtstudio.kernel.geometry_frame', 'weld_table'),
                     'shopcheck': ('mtstudio.kernel.geometry_shopcheck', 'shop_check'), 'route': ('mtstudio.kernel.geometry_route', 'route_csv')}
TABLE_WORDS = (PARTS_LIST, *PRODUCTION_TABLES)
PARTS_COLUMNS = ('Item', 'Qty', 'Part', 'Material', 'Mass [kg]')
_KEPT: dict = {}           # (root, model) -> what the last measurement found
_GUARD = threading.Lock()


def revision_of(root: Path, model: str) -> str:
    try:
        return hashlib.sha1((Path(root) / model).read_bytes()).hexdigest()[:12]
    except OSError:
        return ''


def cached(root: Path, model: str | None, revision: str | None = None) -> dict | None:
    """What the last measurement of `model` found, if the model has not changed since."""
    if not model:
        return None
    revision = revision or revision_of(root, model)
    with _GUARD:
        found = _KEPT.get((str(Path(root).resolve()), model))
    if not found:
        found = _held(root, model)   # measured before the server started
        if found:
            with _GUARD:
                _KEPT[(str(Path(root).resolve()), model)] = found
    if found and found['revision'] == revision:
        return found
    return None


def _held_file(root: Path, model: str) -> Path | None:
    """`<project>/.mt-held/measured-<Model>-<hash>.json`: what was measured, kept with the project as the build's held results are
    (git-ignored, skipped by the library). MT_HELD=0 keeps it in memory only."""
    import os
    parts = Path(model).parts
    if os.environ.get('MT_HELD', '1') == '0' or len(parts) < 3:
        return None
    return Path(root) / parts[0] / parts[1] / '.mt-held' / f"measured-{Path(model).stem}-{hashlib.sha1(model.encode('utf-8')).hexdigest()[:8]}.json"


def _held(root: Path, model: str) -> dict | None:
    path = _held_file(root, model)
    try:
        found = json.loads(path.read_text(encoding='utf-8')) if path and path.is_file() else None
    except (OSError, ValueError):
        return None
    return found if isinstance(found, dict) and found.get('model') == model and 'revision' in found else None


def _hold(root: Path, model: str, found: dict) -> None:
    path = _held_file(root, model)
    if not path or found.get('error'):   # a failed build is tried again after a restart
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        from mtstudio.documents.library import replace_text
        replace_text(path, json.dumps(found, ensure_ascii=False))
    except OSError:
        pass


def forget(root: Path | None = None) -> None:
    """Drop what was measured (tests, and a library switched under a running server)."""
    with _GUARD:
        if root is None:
            _KEPT.clear()
        else:
            for key in [key for key in _KEPT if key[0] == str(Path(root).resolve())]:
                _KEPT.pop(key, None)


def measure(root: Path, model: str, *, loader=None) -> dict:
    """Build `model` (a path under the library root) and keep its mass, volume, size, materials and parts list against its revision.
    `loader` stands in for the kernel in tests (see harness.evaluators.Context)."""
    from mtstudio.documents.library import named_lock
    with named_lock(f'measure:{Path(root).resolve()}:{model}'):   # two pages asking at once build the model once
        revision = revision_of(root, model)
        found = cached(root, model, revision)
        if found:
            return found
        found = {'model': model, 'revision': revision, 'values': {}, 'parts_list': None, 'error': None}
        try:
            found.update(_measured(root, model, revision, loader))
        except Exception as error:   # a model that does not build is said on the page, not raised through the read
            found['error'] = f'{Path(model).stem} could not be measured: {error}'
        with _GUARD:
            _KEPT[(str(Path(root).resolve()), model)] = found
        _hold(root, model, found)
        return found


def _measured(root: Path, model: str, revision: str, loader) -> dict:
    from mtstudio.harness.evaluators import Context
    context = Context(root, model, revision=revision, loader=loader)
    meshes, _ = context.built()
    parts, _ = context.parts()
    if not parts:
        raise ValueError('it produced no solids')
    from mtstudio.kernel.geometry_analysis import mass_properties
    props = mass_properties(parts)
    box = props['bounds_m']
    size = [box[i + 3] - box[i] for i in range(3)]
    materials = sorted(name for name in props['by_material'] if name and name != 'unnamed')
    values = {'mass': {'value': props['total_mass_kg'], 'unit': 'kg'}, 'volume': {'value': props['total_volume_m3'], 'unit': 'm3'},
              'size_x': {'value': size[0], 'unit': 'm'}, 'size_y': {'value': size[1], 'unit': 'm'}, 'size_z': {'value': size[2], 'unit': 'm'},
              'size': {'value': None, 'unit': 'm', 'text': ' x '.join(f'{side * 1000:.4g}' for side in size) + ' mm'},
              'parts': {'value': props['parts'], 'unit': ''},
              'material': {'value': None, 'unit': '', 'text': ', '.join(materials) or 'no material set'}}
    note = f"{props['parts_without_material']} part(s) have no material and are not in the mass." if props['parts_without_material'] else ''
    return {'values': values, 'note': note, 'parts_list': _parts_list(meshes), 'tables': _production_tables(meshes, root)}


def _production_tables(meshes: list, root: Path) -> dict:
    """{word: {columns, rows} or {error}} for each production table, as the Make outputs write them (comment lines left out)."""
    import csv
    import importlib
    import io
    found = {}
    for word, (module, name) in PRODUCTION_TABLES.items():
        function = getattr(importlib.import_module(module), name)
        try:
            data = function(meshes, root=root) if word in ('cost', 'route') else function(meshes)
        except ValueError as error:   # the model has nothing of that kind: the page says why
            found[word] = {'error': str(error)}
            continue
        rows = [row for row in csv.reader(io.StringIO(data.decode('utf-8'))) if row and not row[0].startswith('#')]
        found[word] = {'columns': rows[0] if rows else [], 'rows': rows[1:]}
    return found


def _parts_list(meshes: list) -> dict:
    from mtstudio.kernel.drawing_fabrication import bom_table
    from mtstudio.kernel.geometry_export import bom_groups, without_flats
    meshes = without_flats(meshes)
    table = bom_table(meshes, bom_groups(meshes), limit=10_000)
    return {'columns': list(PARTS_COLUMNS), 'rows': [list(row) for row in table['rows']]}


# ----- text -----

def shown(name: str, entry: dict) -> dict | None:
    """{value, unit, text} of one output, in the units a page reads (mm, g or kg, cm3), or None when the model has no such output."""
    value = entry['values'].get(name)
    if value is None:
        return None
    if value.get('text') is not None:
        return {'value': value['value'], 'unit': value['unit'], 'text': value['text']}
    number = value['value']
    if name == 'mass':
        text = f'{number * 1000:.4g} g' if 0 < number < 1 else f'{number:.4g} kg'
    elif name == 'volume':
        text = f'{number * 1e6:.4g} cm3'
    elif name.startswith('size_'):
        text = f'{number * 1000:.4g} mm'
    else:
        text = f'{number:g}'
    return {'value': number, 'unit': value['unit'], 'text': text}


def parts_rows_source(parts_list: dict) -> str:
    """The parts list as table rows in MT, so the page draws it as any other table (the parser sets the cells)."""
    def cell(text):
        return json.dumps(str(text), ensure_ascii=False)   # the parser reads a string as JSON
    lines = ['columns ' + ', '.join(cell(name) for name in parts_list['columns']) + ';']
    lines += ['row ' + ', '.join(cell(text) for text in row) + ';' for row in parts_list['rows']]
    return '\n'.join(lines)
