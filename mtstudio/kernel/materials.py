"""Engineering materials: density, display colour and basic mechanical data.

Built-in values are typical handbook figures for preliminary design, not
certified data. Add or override materials by creating
``model_library/materials.json``:

    {"My Alloy": {"density": 2810, "color": "#c0c4c8", "youngs_gpa": 71.7,
                  "yield_mpa": 503, "category": "metal"}}
"""
from mtstudio.disk_cache import just_saved
from mtstudio.paths import REPO_ROOT
import json
import os
import re
import time
from pathlib import Path

DEFAULTS = {
    'Steel':              {'density': 7850, 'color': '#8a8d91', 'youngs_gpa': 200.0, 'yield_mpa': 250, 'category': 'metal'},
    'Stainless Steel':    {'density': 8000, 'color': '#b4b8bc', 'youngs_gpa': 193.0, 'yield_mpa': 215, 'category': 'metal'},
    'Aluminium 6061':     {'density': 2700, 'color': '#c9cdd2', 'youngs_gpa': 68.9, 'yield_mpa': 276, 'category': 'metal'},
    'Aluminium 7075':     {'density': 2810, 'color': '#bfc4ca', 'youngs_gpa': 71.7, 'yield_mpa': 503, 'category': 'metal'},
    'Titanium Ti-6Al-4V': {'density': 4430, 'color': '#9ca1a6', 'youngs_gpa': 113.8, 'yield_mpa': 880, 'category': 'metal'},
    'Brass':              {'density': 8500, 'color': '#b5a642', 'youngs_gpa': 100.0, 'yield_mpa': 200, 'category': 'metal'},
    'Copper':             {'density': 8960, 'color': '#b87333', 'youngs_gpa': 117.0, 'yield_mpa': 70, 'category': 'metal'},
    'Carbon Fibre':       {'density': 1600, 'color': '#1d1f22', 'youngs_gpa': 70.0, 'yield_mpa': 600, 'category': 'composite'},
    'Rubber':             {'density': 1100, 'color': '#1b1b1b', 'youngs_gpa': 0.05, 'yield_mpa': 15, 'category': 'elastomer'},
    'Foam':               {'density': 60, 'color': '#2a2a2e', 'youngs_gpa': 0.01, 'yield_mpa': 1, 'category': 'elastomer'},
    'Nylon':              {'density': 1150, 'color': '#e6e2d6', 'youngs_gpa': 2.7, 'yield_mpa': 70, 'category': 'polymer'},
    'ABS Plastic':        {'density': 1050, 'color': '#3a3d42', 'youngs_gpa': 2.3, 'yield_mpa': 40, 'category': 'polymer'},
    'Polyethylene':       {'density': 950, 'color': '#2bb3a3', 'youngs_gpa': 0.8, 'yield_mpa': 25, 'category': 'polymer'},
    'Leather':            {'density': 860, 'color': '#6d4c41', 'youngs_gpa': 0.3, 'yield_mpa': 25, 'category': 'natural'},
    'Oak':                {'density': 750, 'color': '#a47c48', 'youngs_gpa': 11.0, 'yield_mpa': 40, 'category': 'natural'},
    'Walnut':             {'density': 640, 'color': '#5b3a26', 'youngs_gpa': 11.6, 'yield_mpa': 50, 'category': 'natural'},   # black walnut, dried (Wood Handbook)
    'Maple':              {'density': 705, 'color': '#e3c99a', 'youngs_gpa': 12.6, 'yield_mpa': 54, 'category': 'natural'},   # hard maple, dried
    'Boxwood':            {'density': 950, 'color': '#e9d4a3', 'youngs_gpa': 17.0, 'yield_mpa': 60, 'category': 'natural'},   # the classic light chessmen wood
    'Ebony':              {'density': 1120, 'color': '#231c19', 'youngs_gpa': 17.0, 'yield_mpa': 75, 'category': 'natural'},  # the classic dark chessmen wood
    'Felt':               {'density': 300, 'color': '#1f4a2c', 'youngs_gpa': 0.001, 'yield_mpa': 1, 'category': 'natural'},  # wool felt pad
    'Glass':              {'density': 2500, 'color': '#a8d4e6', 'youngs_gpa': 70.0, 'yield_mpa': 50, 'category': 'ceramic'},
    'Concrete':           {'density': 2400, 'color': '#9a9a96', 'youngs_gpa': 30.0, 'yield_mpa': 30, 'category': 'ceramic'},
    'Paper':              {'density': 800, 'color': '#f1eee4', 'youngs_gpa': 3.0, 'yield_mpa': 30, 'category': 'natural'},   # 80 g/m2 copier paper, 0.1 mm thick
    'Human tissue':       {'density': 1100, 'color': '#d9a98c', 'youngs_gpa': 0.01, 'yield_mpa': 1, 'category': 'natural'},   # a limb segment, bone and soft tissue together (Dempster: 1.07 to 1.16 g/cm3)
}
FIELDS = {'density', 'color', 'youngs_gpa', 'yield_mpa', 'category'}
# Optional extra properties (all numbers): ultimate strength MPa, Poisson ratio, conductivity W/mK,
# specific heat J/kgK (with 'specific_heat_source': where the number was read, filled 2026-12-24), expansion um/mK, max service temperature C, rough bulk cost USD/kg, embodied energy MJ/kg, cradle-to-gate
# CO2e kg/kg, recycled content %. 'eco' is one of ECO_TAGS (recycled, bio-based, renewable, low-carbon);
# 'notes' is free text. Sustainability figures are approximate and only for comparing options.
OPTIONAL_NUMBERS = {'ultimate_mpa': (0, 1e5), 'poisson': (0, 0.5), 'conductivity_w_mk': (0, 1e4), 'specific_heat_j_kgk': (1, 1e5),
                    'cte_um_mk': (-10, 1e3), 'max_temp_c': (-300, 4000), 'cost_usd_kg': (0, 1e6),
                    'embodied_energy_mj_kg': (0, 1e3), 'co2_kg_kg': (-100, 500), 'recycled_pct': (0, 100)}
# 'stress_strain' is a tensile test, for Bending and yielding: [[strain, stress in MPa], ...] of the first length and area, from where yielding starts.
SOURCE_MAX = 80
ECO_TAGS = {'recycled', 'bio-based', 'renewable', 'low-carbon'}
BUILTIN_FILE = Path(__file__).with_name('materials_builtin.json')


def _builtin_rows():
    """The expanded built-in list (typical open handbook values), kept in a JSON file beside this module."""
    return json.loads(BUILTIN_FILE.read_text(encoding='utf-8')) if BUILTIN_FILE.is_file() else {}


def _builtin_table():
    """Expanded rows plus DEFAULTS; a row sharing a name with DEFAULTS only adds its extra fields to it."""
    rows = _builtin_rows()
    table = {name: {**rows.get(name, {}), **row} for name, row in DEFAULTS.items()}
    table.update({name: row for name, row in rows.items() if name not in DEFAULTS})
    return table


def _curve(name, rows):
    number = lambda value: type(value) in {int, float} and 0 < value < 1e5
    if not isinstance(rows, list) or not rows or not all(isinstance(row, (list, tuple)) and len(row) == 2 and all(map(number, row)) for row in rows):
        raise ValueError(f'Material {name!r} stress_strain must be a list of [strain, stress in MPa] pairs above zero')
    if any(after[0] <= before[0] for before, after in zip(rows, rows[1:])):
        raise ValueError(f'Material {name!r} stress_strain must go up in strain')
    return [[float(strain), float(stress)] for strain, stress in rows]


def _validated(name, row):
    if not isinstance(row, dict) or not FIELDS - {'youngs_gpa', 'yield_mpa', 'category'} <= row.keys():
        raise ValueError(f'Material {name!r} needs at least density and color')
    density = row['density']
    if type(density) not in {int, float} or not 0 < density < 30000:
        raise ValueError(f'Material {name!r} density must be a number in kg/m3 between 0 and 30000')
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', str(row['color'])):
        raise ValueError(f'Material {name!r} colour must look like #aabbcc')
    opacity = row.get('opacity', 1)
    if type(opacity) not in {int, float} or not 0 < opacity <= 1:
        raise ValueError(f'Material {name!r} opacity must be a number above 0 and at most 1')
    extra = {}
    for key, (low, high) in OPTIONAL_NUMBERS.items():
        if row.get(key) is None:
            continue
        value = row[key]
        if type(value) not in {int, float} or not low <= value <= high:
            raise ValueError(f'Material {name!r} {key} must be a number between {low} and {high}')
        extra[key] = float(value)
    if row.get('stress_strain') is not None:
        extra['stress_strain'] = _curve(name, row['stress_strain'])
    if row.get('eco') is not None:
        if row['eco'] not in ECO_TAGS:
            raise ValueError(f'Material {name!r} eco must be one of: ' + ', '.join(sorted(ECO_TAGS)))
        extra['eco'] = row['eco']
    if row.get('source'):
        extra['source'] = str(row['source'])[:SOURCE_MAX]
    if row.get('specific_heat_source') and 'specific_heat_j_kgk' in extra:
        extra['specific_heat_source'] = str(row['specific_heat_source'])[:120]
    if row.get('reference'):
        extra['reference'] = str(row['reference'])[:300]
    if row.get('notes'):
        extra['notes'] = str(row['notes'])
    return {'density': float(density), 'color': row['color'].lower(), 'youngs_gpa': row.get('youngs_gpa'),
            'yield_mpa': row.get('yield_mpa'), 'category': row.get('category', 'custom'), **extra,
            **({'opacity': float(opacity)} if opacity < 1 else {})}


def _merge_imported(table, root):
    """Add privately imported rows (EduPack export). A name that already exists (the confirmed built-ins) is
    skipped, so the defaults already agreed stay exactly as they are."""
    path = Path(root) / 'materials_imported.json'
    if not path.is_file():
        return
    try:
        rows = json.loads(path.read_text(encoding='utf-8'))
    except ValueError:
        return
    for name, row in rows.items():
        try:
            clean = _validated(name, row)
        except ValueError:
            continue                      # a bad imported row never breaks the catalog
        if name not in table:         # a name that exists already (the confirmed defaults) is left exactly as it is
            table[name] = clean


def _roots(library_root):
    return list(filter(None, [library_root, REPO_ROOT / 'model_library']))


RECHECK_SECONDS = 1.0   # the files are looked at again after this long, not on every lookup: a stat costs about a millisecond here, and a bicycle looks up 750 times


def _signature(library_root):
    """Which version of each file the catalog is built from (name, modified time, size; None when the file is absent)."""
    parts = []
    for path in [BUILTIN_FILE] + [Path(root) / name for root in _roots(library_root) for name in ('materials_imported.json', 'materials.json')]:
        try:
            stat = os.stat(path)
            parts.append((str(path), stat.st_mtime_ns, stat.st_size, just_saved([(path, stat.st_mtime_ns)]).get(path)))
        except OSError:
            parts.append((str(path), None, None))
    return tuple(parts)


_CHECKED = {}   # library root -> (when the files were last looked at, their signature)


def _current_signature(library_root):
    now = time.monotonic()
    seen = _CHECKED.get(str(library_root))
    if seen and now - seen[0] < RECHECK_SECONDS:
        return seen[1]
    signature = _signature(library_root)
    _CHECKED[str(library_root)] = (now, signature)
    return signature


_CATALOG_CACHE = {}   # (library root, signature) -> the validated table, built once per version of the files


def invalidate(library_root=None):
    """Forget the cached signature and table for this root. Call right after writing materials.json or materials_imported.json
    yourself (an import, a clear): the once-a-second recheck in _current_signature only protects against restating on every
    lookup, it is not meant to hide a change you just made from the very next call."""
    key = str(library_root)
    _CHECKED.pop(key, None)
    for cached in [k for k in _CATALOG_CACHE if k[0] == key]:
        del _CATALOG_CACHE[cached]


def _table(library_root=None):
    """The catalog table, shared: read it, do not change it (catalog() hands out copies). Assigning a material looks one up for every body, and the model
    of a bicycle has 750 of them: building the table each time (parsing the JSON, validating 130 rows) was a tenth of every rebuild."""
    key = (str(library_root), _current_signature(library_root))
    table = _CATALOG_CACHE.get(key)
    if table is None:
        if len(_CATALOG_CACHE) > 8:
            _CATALOG_CACHE.clear()
        table = _CATALOG_CACHE[key] = _build_catalog(library_root)
    return table


def catalog(library_root=None):
    """Built-in materials plus those in <library_root>/materials.json (which may override). A copy: the caller may change it."""
    return {name: dict(row) for name, row in _table(library_root).items()}


def _build_catalog(library_root=None):
    table = {name: _validated(name, row) for name, row in _builtin_table().items()}
    for root in filter(None, [library_root, REPO_ROOT / 'model_library']):
        _merge_imported(table, root)
        path = Path(root) / 'materials.json'
        if path.is_file():
            try:
                extra = json.loads(path.read_text(encoding='utf-8'))
            except ValueError as exc:
                raise ValueError(f'{path.name} is not valid JSON: {exc}') from exc
            table.update({name: _validated(name, row) for name, row in extra.items()})
            break
    return table


# A material name may end in a colour finish: "Aluminium 7075 #5b2638" is Aluminium 7075 (its density, strength, bill-of-materials
# line) painted or anodised that colour; "Glass #a9d6c16b" also gives an opacity (the last two hex digits, 00-ff). So a model picks
# a standard material and still looks the way it should, without a material of its own per colour.
FINISH = re.compile(r'^(.*\S)\s+(#[0-9a-fA-F]{6})([0-9a-fA-F]{2})?$')


def split_finish(name):
    """(material name, '#rrggbb' or None, opacity or None) for a name that may end in a colour finish."""
    match = FINISH.match(str(name).strip())
    if not match:
        return str(name).strip(), None, None
    alpha = match.group(3)
    return match.group(1), match.group(2).lower(), (int(alpha, 16) / 255 if alpha else None)


def _short_name(name, table):
    """The one material a short name can mean: "ABS" is "ABS Plastic", "nylon 66" is "Nylon 66". None when none or several start with it ("Steel S")."""
    word = name.casefold()
    for match in (lambda known: known == word, lambda known: known.startswith(word + ' ')):
        found = [known for known in table if match(known.casefold())]
        if found:
            return found[0] if len(found) == 1 else None
    return None


def get(name, library_root=None):
    table = _table(library_root)
    if name in table:
        return {'name': name, **table[name]}
    base, color, opacity = split_finish(name)
    if base not in table:
        base = _short_name(base, table) or base
        if base in table and color is None:
            return {'name': base, **table[base]}
    if color is None or base not in table:
        raise ValueError(f'Unknown material {base!r}. Known materials: ' + ', '.join(sorted(table)))
    row = {'name': base, **table[base], 'color': color, 'finish': color}
    if opacity is not None:
        row.pop('opacity', None)
        if opacity < 1:
            row['opacity'] = max(opacity, 0.01)
    return row


def rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
