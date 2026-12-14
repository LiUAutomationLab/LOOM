"""A catalogue of named forming tools, as SolidWorks' Design Library has under forming tools: embosses, extruded flanges, lances, louvres and ribs,
each a named tool of standard sizes that is pressed into the base flange at a point and turned by `rotation`.

Each entry is one of the sheet's own forming features (a louver, a bridge, a lance, a forming punch, a flanged or a dished hole, a stiffening rib)
with its sizes fixed, so the flat pattern, its DXF and the cut list see the tool as they see that feature.

Your own tools: a file `forming_tools.json` in the model library (beside materials.json) adds named tools, or replaces built-in ones of the same name:

    {"Vent louvre 50 x 12": {"category": "Louvres", "feature": "louver", "length": 50, "width": 12, "angle": 30}}

sizes in mm, angles in degrees; `feature` is one of FEATURES, and each feature takes the sizes listed there.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

CATEGORIES = ('Embosses', 'Extruded flanges', 'Lances', 'Louvres', 'Ribs')

# feature: (function in its module, the sizes it takes, which of them are angles)
FEATURES = {
    'louver': (('geometry_sheet_forms', 'louver'), ('length', 'width', 'angle'), ('angle',)),
    'bridge': (('geometry_sheet_more', 'bridge'), ('length', 'width', 'height', 'run'), ()),
    'lance': (('geometry_sheet_more', 'lance'), ('length', 'width', 'height', 'run'), ()),
    'punch': (('geometry_sheet_more', 'forming_tool'), ('shape', 'size', 'width', 'height'), ()),
    'flanged hole': (('geometry_sheet_more', 'flanged_hole'), ('diameter', 'height'), ()),
    'dished hole': (('geometry_sheet_more', 'dished_hole'), ('diameter', 'openingDiameter', 'depth'), ()),
    'rib': (('geometry_sheet_more', 'stiffening_rib'), ('length', 'width', 'height', 'run'), ()),
}

# The built-in tools. Extruded holes are the tapping size of the thread (the collar is the sheet's own wall round the tap drill); counter-sink embosses
# seat a 90 degree countersunk screw head (the dish's wall at 45 degrees, its opening the screw's clearance hole).
BUILT_IN = {
    'Dimple 8': {'category': 'Embosses', 'feature': 'punch', 'shape': 'dome', 'size': 8, 'height': 2},
    'Round emboss 10': {'category': 'Embosses', 'feature': 'punch', 'shape': 'round', 'size': 10, 'height': 2},
    'Round emboss 20': {'category': 'Embosses', 'feature': 'punch', 'shape': 'round', 'size': 20, 'height': 3},
    'Square emboss 10': {'category': 'Embosses', 'feature': 'punch', 'shape': 'square', 'size': 10, 'height': 2},
    'Drafted rectangular emboss 30 x 15': {'category': 'Embosses', 'feature': 'punch', 'shape': 'slot', 'size': 30, 'width': 15, 'height': 3},
    'Counter-sink emboss M3': {'category': 'Embosses', 'feature': 'dished hole', 'diameter': 8.4, 'openingDiameter': 3.4, 'depth': 2.5},
    'Counter-sink emboss M4': {'category': 'Embosses', 'feature': 'dished hole', 'diameter': 10.5, 'openingDiameter': 4.5, 'depth': 3},
    'Counter-sink emboss M5': {'category': 'Embosses', 'feature': 'dished hole', 'diameter': 12.5, 'openingDiameter': 5.5, 'depth': 3.5},
    'Counter-sink emboss M6': {'category': 'Embosses', 'feature': 'dished hole', 'diameter': 14.6, 'openingDiameter': 6.6, 'depth': 4},
    'Extruded hole M3': {'category': 'Extruded flanges', 'feature': 'flanged hole', 'diameter': 2.5, 'height': 2.5},
    'Extruded hole M4': {'category': 'Extruded flanges', 'feature': 'flanged hole', 'diameter': 3.3, 'height': 3},
    'Extruded hole M5': {'category': 'Extruded flanges', 'feature': 'flanged hole', 'diameter': 4.2, 'height': 3.5},
    'Extruded hole M6': {'category': 'Extruded flanges', 'feature': 'flanged hole', 'diameter': 5.0, 'height': 4},
    'Lance 18 x 7': {'category': 'Lances', 'feature': 'lance', 'length': 18, 'width': 7, 'height': 3, 'run': 6},
    'Bridge lance 24 x 8': {'category': 'Lances', 'feature': 'bridge', 'length': 24, 'width': 8, 'height': 3, 'run': 3},
    'Card guide 50 x 6': {'category': 'Lances', 'feature': 'bridge', 'length': 50, 'width': 6, 'height': 2.5, 'run': 5},
    'Louvre 24 x 8': {'category': 'Louvres', 'feature': 'louver', 'length': 24, 'width': 8, 'angle': 30},
    'Louvre 40 x 10': {'category': 'Louvres', 'feature': 'louver', 'length': 40, 'width': 10, 'angle': 30},
    'Rib 30 x 6': {'category': 'Ribs', 'feature': 'rib', 'length': 30, 'width': 6, 'height': 2, 'run': 2},
    'Rib 80 x 8': {'category': 'Ribs', 'feature': 'rib', 'length': 80, 'width': 8, 'height': 3, 'run': 3},
}

USER_FILE = 'forming_tools.json'


def _checked(name, entry):
    if not name.strip() or any(mark in name for mark in '"\\\n'):      # the name goes into the model as an MT string: "Extruded hole M4"
        raise ValueError(f'{USER_FILE}: a tool name must be some words without quotes, backslashes or line breaks: {name!r}')
    if not isinstance(entry, dict):
        raise ValueError(f'{USER_FILE}: "{name}" must be an object of a feature and its sizes')
    feature = entry.get('feature')
    if feature not in FEATURES:
        raise ValueError(f'{USER_FILE}: "{name}" has feature {feature!r}; it must be one of: {", ".join(FEATURES)}')
    _, sizes, _ = FEATURES[feature]
    unknown = sorted(set(entry) - set(sizes) - {'feature', 'category', 'summary'})
    if unknown:
        raise ValueError(f'{USER_FILE}: "{name}" gives {", ".join(unknown)}, which a {feature} does not take (it takes {", ".join(sizes)})')
    for key in sizes:
        if key in entry and key != 'shape' and not (isinstance(entry[key], (int, float)) and entry[key] > 0):
            raise ValueError(f'{USER_FILE}: "{name}" {key} must be a number above 0 (mm, or degrees for an angle)')
    return {'category': 'My tools', **entry}


def catalogue(library_root=None):
    """The named tools: the built-in ones, and those in forming_tools.json of the library (which may replace a built-in one). name -> entry."""
    from mtstudio.paths import REPO_ROOT
    table = {name: dict(entry) for name, entry in BUILT_IN.items()}
    for root in filter(None, [library_root, REPO_ROOT / 'model_library']):
        path = Path(root) / USER_FILE
        if path.is_file():
            try:
                extra = json.loads(path.read_text(encoding='utf-8'))
            except ValueError as error:
                raise ValueError(f'{USER_FILE} is not valid JSON: {error}') from error
            if not isinstance(extra, dict):
                raise ValueError(f'{USER_FILE} holds an object of named tools')
            table.update({name: _checked(name, entry) for name, entry in extra.items()})
            break
    return table


def _mm(value):
    return f'{value:g}'


def sizes_text(entry):
    """A tool's sizes in a few words, for the forming-tools drawer: what a toolmaker reads off the die."""
    feature, get = entry['feature'], lambda key, default=0: entry.get(key, default)
    if feature == 'flanged hole':
        return f"hole {_mm(get('diameter'))}, collar {_mm(get('height'))} high"
    if feature == 'dished hole':
        return f"dish {_mm(get('diameter'))}, opening {_mm(get('openingDiameter'))}, {_mm(get('depth'))} deep"
    if feature == 'punch':
        across = f"{_mm(get('size'))} x {_mm(get('width'))}" if get('width') else _mm(get('size'))
        return f"{get('shape', 'round')} {across}, {_mm(get('height'))} high"
    if feature == 'louver':
        return f"{_mm(get('length'))} x {_mm(get('width'))}, open {_mm(get('angle'))} deg"
    return f"{_mm(get('length'))} x {_mm(get('width'))}, {_mm(get('height'))} high"


def listing(library_root=None):
    """The catalogue as rows grouped by category (built-in categories first), each with its sizes in words: for the forming-tools drawer and the docs."""
    table = catalogue(library_root)
    order = list(CATEGORIES) + sorted({entry['category'] for entry in table.values()} - set(CATEGORIES))
    return [{'name': name, **entry, 'sizes': sizes_text(entry), 'builtIn': name in BUILT_IN and entry == BUILT_IN[name]}
            for category in order for name, entry in table.items() if entry['category'] == category]


def _find(table, name):
    wanted = ' '.join(str(name or '').split()).lower()
    for key in table:
        if key.lower() == wanted:
            return key
    close = [key for key in table if wanted and wanted in key.lower()]
    hint = f' (did you mean {", ".join(close[:4])}?)' if close else ''
    raise ValueError(f'No forming tool named "{name}" in the catalogue{hint}. The tools are: {", ".join(table)}')


def catalogue_tool(raw):
    """Press the named tool from the catalogue into the base flange at `at`, turned by `rotation`."""
    from mtstudio.kernel.geometry_kernel import _point
    from mtstudio.kernel.geometry_sheet import _add, _mul
    from mtstudio.kernel.geometry_sheet_features import _plane_axes
    from mtstudio.kernel.geometry_sheet import sheet_of
    table = catalogue()
    entry = table[_find(table, raw.get('tool'))]
    (module, function), sizes, angles = FEATURES[entry['feature']]
    made = {'sheet': raw['sheet'], 'at': raw['at'], 'rotation': raw.get('rotation', 0.0)}
    for key in sizes:
        if key in entry:
            value = entry[key]
            made[key] = value if key == 'shape' else math.radians(value) if key in angles else value / 1000
    if entry['feature'] == 'rib':      # a rib runs along a line: centred on the point, along the turned base axis
        u, _, _ = _plane_axes(sheet_of(raw['sheet']), float(raw.get('rotation') or 0.0))
        centre, half = list(_point(raw['at'], 'at')), made.pop('length') / 2
        made['path'] = {'startPoint': {'coordinates': _add(centre, _mul(-half, u))}, 'endPoint': {'coordinates': _add(centre, _mul(half, u))}}
    run = getattr(__import__(f'mtstudio.kernel.{module}', fromlist=['x']), function)
    return run(made)
