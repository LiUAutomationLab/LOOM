"""One component node (audit AS-014, 2026-12-09): an inserted part is one module (the file link: its class is the part file), and where it is
placed is written on that module as four optional bindings (mtstudio/language/mt_place.py, docs/proposals/COMPONENT_ONE_STATEMENT.md):

    module Kitchen.Cup cup;
    cup.placeDx = 100 mm; cup.placeDy = 0 mm; cup.placeDz = 5 mm; cup.placeAngle = 90 deg;

Files written before that place a part with a PlaceSolid that reads it (`cup_place_solid`); that form is still read and still edited, and a
file is never rewritten on open. The node is {name, class, file, transform: {dx, dy, dz, angle} texts, placement: the module that places it
(the part itself when it has the bindings, its PlaceSolid, or ''), form: 'bindings' | 'module' | ''}.

  component.node   read: the node of one component
  component.place  edit: its transform. A part placed by bindings, or not placed yet, gets the bindings; a part placed by a PlaceSolid keeps
                   that PlaceSolid and it is edited.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.language import mt_place

PLACE = 'Geometry.Operations.PlaceSolid'
KEYS = ('dx', 'dy', 'dz', 'angle')


def place_solid_of(source: str, name: str, modules: list | None = None) -> tuple[str, dict]:
    """(the PlaceSolid that places component `name`, its transform texts) or ('', {}): the older two-module form."""
    if modules is None:
        from mtstudio.studio.studio_commands import list_modules
        modules = list_modules(source)
    for row in modules:
        if row.get('class') == PLACE and not row.get('suppressed') and re.fullmatch(re.escape(name) + r'\.\w+', str((row.get('bindings') or {}).get('solid', '')).strip()):
            return row['name'], {key: str(row['bindings'][key]).strip() for key in KEYS if key in (row.get('bindings') or {})}
    return '', {}


def placement_of(source: str, name: str, modules: list | None = None) -> tuple[str, dict]:
    """(the module that places component `name`, its transform texts) or ('', {}). The bindings on the part are read first (then the module
    is the part itself), then a PlaceSolid that reads it."""
    if modules is None:
        from mtstudio.studio.studio_commands import list_modules
        modules = list_modules(source)
    row = next((row for row in modules if row.get('name') == name and not row.get('suppressed')), None)
    texts = mt_place.texts((row or {}).get('bindings'))
    if texts:
        return name, texts
    return place_solid_of(source, name, modules)


def node(root: Path, source: str, name: str) -> dict:
    from mtstudio.studio import studio_commands as sc
    row = sc._row(source, name)
    method = next((m for m in sc._current_catalog(root)['methods'] if m.get('qualified_class') == row['class']), {})
    module, transform = placement_of(source, name)
    return {'name': name, 'class': row['class'], 'file': method.get('source_path') or '', 'placement': module,
            'form': ('bindings' if module == name else 'module') if module else '',
            'transform': {key: transform.get(key, '0 deg' if key == 'angle' else '0 mm') for key in KEYS}}


def place(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio import studio_commands as sc
    name = params['name']
    sc._row(source, name)
    unit = lambda key, value: f"{value} {'deg' if key == 'angle' else 'mm'}" if re.fullmatch(r'\s*[-+]?\d+(\.\d+)?\s*', str(value)) else str(value)
    wanted = {key: unit(key, params[key]) for key in KEYS if params.get(key) not in (None, '')}
    if not wanted:
        raise ValueError('Give the transform: dx, dy, dz (mm) or angle (deg)')
    module, _ = placement_of(source, name)
    if module and module != name:      # placed by a PlaceSolid (written before the bindings): that one is edited, the file keeps its form
        changed = sc.edit_module(root, source, {'name': module, 'bindings': wanted})[0]
    else:
        method = sc._method(root, sc._row(source, name)['class'])
        if not mt_place.placeable(method):
            raise ValueError(f'{name} has no solid to place')
        module = name
        changed = sc.edit_module(root, source, {'name': name, 'bindings': {mt_place.FROM_PLACE_SOLID[key]: value for key, value in wanted.items()}})[0]
    text = ', '.join(f'{key} {value}' for key, value in wanted.items())
    return changed, f'Placed {name}: {text} ({"on the part" if module == name else module})', {'name': name, 'placement': module}
