"""Document settings kept in the MT file: display units, precision, design properties, named views and the file's rules
(angle and mass units, a default material, sheet metal thickness and bend radius, the drawing projection).

They live in the class's own ``descriptor { ... }`` block (and the description in ``about { summary }``), so
they travel with the file and read as plain MT. The parser accepts any ``descriptor`` key, but ``role``, ``execution``,
``usage`` and ``designId`` change how a class is read, and a mistyped key would be accepted silently. So only the keys
below can be written by a command, each checked, and nothing else in the block is touched.
"""
from __future__ import annotations

import math
import re

from mtstudio.language.mt_source_document import replace_section, sections, statements

UNITS = ('mm', 'cm', 'm', 'in', 'ft')
TEXT_KEYS = ('project', 'part_number', 'revision', 'author', 'organization', 'license')
DESCRIPTION = 'description'                       # stored as `about { summary "..." }`, the class summary
# Rules: what the file says angles and masses are shown in and how its drawings are projected (fixed choices), what a body
# without its own material is made of (a name from materials.json), and the sheet metal thickness and bend radius new sheet
# metal features start with (a length with its unit, kept as written).
CHOICES = {'angle_units': ('deg', 'rad', 'dms'), 'mass_units': ('g', 'kg', 'lb'), 'projection': ('first', 'third'), 'drawing_standard': ('ISO', 'ASME'), 'general_tolerance': ('f', 'm', 'c', 'v')}
MATERIAL = 'material'
LENGTH_KEYS = ('sheet_thickness', 'bend_radius')
K_FACTOR = 'k_factor'                              # where the neutral axis sits in a bend, 0 to 1; kept as written
LENGTH = re.compile(r'(\d+(?:\.\d+)?(?:[eE]-?\d+)?)\s*(mm|cm|m|in)')
METRES = {'mm': 0.001, 'cm': 0.01, 'm': 1.0, 'in': 0.0254}
ROLE = 'role'                                       # what kind of model this is: Part or Assembly (a bare word, not text); Document and Declaration files keep theirs
ROLES = ('Part', 'Assembly')
KEYS = ('units', 'precision', *TEXT_KEYS, DESCRIPTION, *CHOICES, MATERIAL, *LENGTH_KEYS, K_FACTOR, ROLE)
MAX_TEXT = 4096                                    # characters in one text property
MAX_VIEWS = 64
MAX_NAME = 80
STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')
STATEMENT = re.compile(r'\s*([A-Za-z_]\w*)\s+(.*?)\s*;?\s*$', re.S)


def _unquote(text: str) -> str:
    return re.sub(r'\\(.)', r'\1', text)


def _quote(text: str) -> str:
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'


def _block(source: str, name: str):
    found = [row for row in sections(source) if row['name'] == name]
    return next((row for row in found if row['word'] == name), found[0] if found else None)      # an older document has `about` and `naturalLanguage`: the summary is in the last


def _read_block(source: str, name: str) -> dict[str, str]:
    """``{key: expression text}`` for the statements of one section, in order."""
    row = _block(source, name)
    found: dict[str, str] = {}
    for text in statements(row['body']) if row else []:
        match = STATEMENT.fullmatch(text)
        if match:
            found[match[1]] = match[2]
    return found


def _write_block(source: str, name: str, values: dict[str, str]) -> str:
    """Rewrite one section with ``values`` (key -> expression text), one statement per line, keys in the given order."""
    lines = []
    for key, expression in values.items():
        if '\n' in expression:   # a list: one entry per line
            lines.append(f'    {key} {expression};')
        else:
            lines.append(f'    {key} {expression};')
    return replace_section(source, name, '\n'.join(lines))


def _views_from(expression: str | None) -> list[dict]:
    views = []
    for text in STRING.findall(expression or ''):
        parts = _unquote(text).split(' ', 6)
        if len(parts) != 7:
            continue
        try:
            numbers = [float(value) for value in parts[:6]]
        except ValueError:
            continue
        views.append({'name': parts[6], 'position': numbers[:3], 'target': numbers[3:]})
    return views


def _views_expression(views: list[dict]) -> str:
    def number(value: float) -> str:
        return f'{value:.6g}' if abs(value) >= 1e-9 else '0'   # a camera on an axis carries rounding noise like 7e-18; a nanometre is nothing here
    rows = [_quote(' '.join(number(float(value)) for value in (*view['position'], *view['target'])) + ' ' + view['name']) for view in views]
    return '[\n' + ',\n'.join(f'      {row}' for row in rows) + '\n    ]'


# The section cuts kept with a named view (audit PF-060, 2026-12-08): `viewSections` in the descriptor, one JSON row per view that has them,
# so `views` keeps its old form. A view saved with no cut has section null; a view with no row (older files) leaves the cut as it is.
VIEW_SECTIONS = 'viewSections'
SECTION_AXES = ('x', 'y', 'z')


def _clean_section(section):
    if section is None:
        return None
    if not isinstance(section, dict):
        raise ValueError('A view section must be an object or null')

    def fraction(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError('A section position must be a number from 0 to 1')
        return min(1.0, max(0.0, number))

    def cut(row):
        if row.get('axis') not in SECTION_AXES:
            raise ValueError('A section cuts across x, y or z')
        return {'axis': row['axis'], 'position': fraction(row.get('position', 0.5)), 'flip': bool(row.get('flip'))}
    extra = [cut(row) for row in (section.get('extra') or [])[:2] if isinstance(row, dict)]
    plane = section.get('plane')
    if isinstance(plane, dict):
        numbers = [*(plane.get('origin') or []), *(plane.get('normal') or [])]
        if len(numbers) != 6 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in numbers):
            raise ValueError('A section plane needs origin and normal, three numbers each')
        return {'plane': {'origin': [float(v) for v in numbers[:3]], 'normal': [float(v) for v in numbers[3:]]}, 'position': fraction(section.get('position', 0.5)), 'extra': extra}
    return {**cut(section), 'extra': extra}


def _sections_from(expression) -> dict:
    import json
    found = {}
    for text in STRING.findall(expression or ''):
        try:
            row = json.loads(_unquote(text))
            found[str(row['name'])] = _clean_section(row.get('section'))
        except (ValueError, KeyError, TypeError):
            continue
    return found


def _sections_expression(found: dict) -> str:
    import json
    rows = [_quote(json.dumps({'name': name, 'section': section}, separators=(',', ':'))) for name, section in found.items()]
    return '[\n' + ',\n'.join(f'      {row}' for row in rows) + '\n    ]'


def _with_sections(views: list[dict], expression) -> list[dict]:
    found = _sections_from(expression)
    return [{**view, 'section': found[view['name']]} if view['name'] in found else view for view in views]


def _store_sections(descriptor: dict, found: dict) -> None:
    if found:
        descriptor[VIEW_SECTIONS] = _sections_expression(found)
    else:
        descriptor.pop(VIEW_SECTIONS, None)


# Display states (gap audit AS-146): what was hidden, faded and coloured when a view was saved, one JSON row for each view. Colours are for the
# picture only: the model keeps its own.
VIEW_STATES = 'viewStates'
COLOUR = re.compile(r'#[0-9a-fA-F]{6}')


def _clean_state(state) -> dict:
    if not isinstance(state, dict):
        raise ValueError('A view keeps display: {hidden: [...], ghost: [...], colours: {body: "#rrggbb"}}')

    def keys(rows):
        rows = sorted({str(key).strip() for key in rows or [] if str(key).strip()})
        if len(rows) > MAX_DISPLAY or any(len(key) > 200 or re.search(r'[\x00-\x1f"\\]', key) for key in rows):
            raise ValueError('A display state names bodies of the model')
        return rows
    colours = state.get('colours') or {}
    if not isinstance(colours, dict) or not all(COLOUR.fullmatch(str(colour)) for colour in colours.values()):
        raise ValueError('A colour is written as #rrggbb')
    keys(colours)
    return {'hidden': keys(state.get('hidden')), 'ghost': keys(state.get('ghost')), 'colours': {key: colours[key] for key in sorted(colours)}}


def _states_from(expression) -> dict:
    import json
    found = {}
    for text in STRING.findall(expression or ''):
        try:
            row = json.loads(_unquote(text))
            found[str(row['name'])] = _clean_state(row)
        except (ValueError, KeyError, TypeError):
            continue
    return found


def _store_states(descriptor: dict, found: dict) -> None:
    import json
    if found:
        descriptor[VIEW_STATES] = _list_expression([json.dumps({'name': name, **state}, separators=(',', ':'), ensure_ascii=False) for name, state in found.items()])
    else:
        descriptor.pop(VIEW_STATES, None)


def _with_states(views: list[dict], expression) -> list[dict]:
    found = _states_from(expression)
    return [{**view, 'display': found[view['name']]} if view['name'] in found else view for view in views]


# The parts a section view leaves whole (gap audit AS-144): `do_not_cut ["*fasteners", "shaft"]`. Nothing written: the fasteners, as on a drawing;
# a list without "*fasteners" cuts them too, and ["*nothing"] cuts everything.
DO_NOT_CUT, UNCUT_FASTENERS, UNCUT_NOTHING = 'do_not_cut', '*fasteners', '*nothing'


def do_not_cut(source: str) -> dict:
    try:
        expression = _read_block(source, 'descriptor').get(DO_NOT_CUT)
    except ValueError:
        expression = None
    if expression is None:
        return {'fasteners': True, 'parts': []}
    rows = [_unquote(text) for text in STRING.findall(expression)]
    return {'fasteners': UNCUT_FASTENERS in rows, 'parts': [row for row in rows if re.fullmatch(r'[A-Za-z_]\w*', row)]}


def set_uncut(root, source: str, params: dict) -> tuple[str, str, dict]:
    """section.uncut: the parts a section view does not cut, as one list: parts [component names], fasteners (true from the start)."""
    from mtstudio.studio.studio_commands import list_modules
    if not isinstance(params.get('parts', []), list):
        raise ValueError('Give parts: [component names] and fasteners: true or false')
    known = {row['name'] for row in list_modules(source)}
    parts = list(dict.fromkeys(str(name) for name in params.get('parts') or []))
    unknown = [name for name in parts if name not in known]
    if unknown:
        raise ValueError(f"No component called '{unknown[0]}'")
    fasteners = params.get('fasteners', True) not in (False, 'false', 0)
    rows = ([UNCUT_FASTENERS] if fasteners else []) + parts
    words = ', '.join((['fasteners'] if fasteners else []) + parts)
    return _store(source, DO_NOT_CUT, [] if rows == [UNCUT_FASTENERS] else rows or [UNCUT_NOTHING]), f'Sections leave whole: {words}' if words else 'Sections cut every part', {}


def _material_names(root) -> list[str]:
    from mtstudio.kernel import materials
    try:
        return sorted(materials.catalog(root))
    except ValueError:
        return []


def document_properties(source: str, root=None) -> dict:
    """What the Browser's Document Settings and Named Views show: units, precision, design properties, saved views and the
    rules; with the library root, also the material names a default material can be chosen from."""
    try:
        descriptor = _read_block(source, 'descriptor')
        summary = _read_block(source, 'naturalLanguage').get('summary')
    except ValueError:
        return {'layout': None, 'units': None, 'precision': None, 'properties': {}, 'views': [], 'folders': [], 'favourites': [], 'tags': {}, 'binder': [], ROLLBACK: None, **{key: None for key in (*CHOICES, MATERIAL, *LENGTH_KEYS, K_FACTOR)},
                **({'materials': _material_names(root)} if root is not None else {})}
    from mtstudio.studio import open_parts      # which parts the window builds, and which it draws simplified (AS-150, AS-151)
    units = _unquote(STRING.fullmatch(descriptor.get('units', '')).group(1)) if STRING.fullmatch(descriptor.get('units', '')) else None
    precision = int(descriptor['precision']) if re.fullmatch(r'\d', descriptor.get('precision', '')) else None
    properties = {key: _unquote(match.group(1)) for key in TEXT_KEYS if (match := STRING.fullmatch(descriptor.get(key, '')))}
    if summary and (match := STRING.fullmatch(summary)):
        properties[DESCRIPTION] = _unquote(match.group(1))
    text = {key: _unquote(match.group(1)) for key in (*CHOICES, MATERIAL, *LENGTH_KEYS) if (match := STRING.fullmatch(descriptor.get(key, '')))}
    k_factor = descriptor.get(K_FACTOR, '')
    rules = {key: text.get(key) if text.get(key) in choices else None for key, choices in CHOICES.items()}
    rules[MATERIAL] = text.get(MATERIAL)
    rules[K_FACTOR] = k_factor if re.fullmatch(r'(?:0(?:\.\d+)?|1(?:\.0+)?)', k_factor) else None
    rules.update({key: text.get(key) if text.get(key) and LENGTH.fullmatch(text[key]) else None for key in LENGTH_KEYS})
    from mtstudio.studio.component_marks import marks_of
    from mtstudio.studio.layout_parts import layout_names
    from mtstudio.studio.model_sizes import marked as marked_sizes
    from mtstudio.studio.exploded_views import KEY as EXPLODED, views_of
    from mtstudio.studio.studio_configurations import configurations_of
    return {'layout': _layout_from(descriptor.get(LAYOUT)), 'units': units if units in UNITS else None, 'precision': precision, 'properties': properties, 'views': _with_states(_with_sections(_views_from(descriptor.get('views')), descriptor.get(VIEW_SECTIONS)), descriptor.get(VIEW_STATES)), 'doNotCut': do_not_cut(source), 'notOpen': open_parts.not_open(source), 'simplified': open_parts.simplified(source),
            'folders': _folders_from(descriptor.get('folders')), 'favourites': _favourites_from(descriptor.get('favourites')),
            'tags': _tags_from(descriptor.get('tags')), 'binder': _binder_from(descriptor.get('binder')), ROLLBACK: _rollback_from(descriptor.get(ROLLBACK)), FREEZE: _rollback_from(descriptor.get(FREEZE)), 'display': display_settings(source), FIXED: fixed_parts(source), LIGHTWEIGHT: lightweight_components(source), **marks_of(source), 'layout_parts': layout_names(source), 'drawingSizes': marked_sizes(source), EXPLODED: views_of(source), COMPONENT_ORDER: component_order(source), **rules, **configurations_of(source), **({'materials': _material_names(root)} if root is not None else {})}


def length_metres(text: str | None) -> float | None:
    """A rule's length (\"2 mm\") in metres, or None."""
    match = LENGTH.fullmatch(text or '')
    return float(match[1]) * METRES[match[2]] if match else None


def _checked(key: str, value, root=None) -> str | None:
    """The expression text for one property, or None to remove it; raises for a bad key or value."""
    if key not in KEYS:
        raise ValueError(f"'{key}' is not a document property. Allowed: {', '.join(KEYS)}")
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if key == ROLE:
        if value not in ROLES:
            raise ValueError(f'role must be one of {", ".join(ROLES)}')
        return str(value)
    if key == 'units':
        if value not in UNITS:
            raise ValueError(f'units must be one of {", ".join(UNITS)}')
        return _quote(value)
    if key == 'precision':
        if not re.fullmatch(r'[0-6]', str(value).strip()):
            raise ValueError('precision is a whole number of decimals from 0 to 6')
        return str(value).strip()
    if key in CHOICES:
        if value not in CHOICES[key]:
            label = {'angle_units': 'Angles', 'mass_units': 'Mass', 'projection': 'Projection', 'drawing_standard': 'Drawing standard', 'general_tolerance': 'General tolerance'}[key]
            raise ValueError(f'{label} must be one of {", ".join(CHOICES[key])}')
        return _quote(value)
    if key == MATERIAL:
        names = _material_names(root) if root is not None else []
        if str(value) not in names:
            raise ValueError(f"Unknown material {value!r}: choose one from materials.json")
        return _quote(str(value))
    if key == K_FACTOR:
        text = str(value).strip()
        if not re.fullmatch(r'(?:0(?:\.\d+)?|1(?:\.0+)?)', text):
            raise ValueError('K-factor is a number from 0 to 1, such as 0.44')
        return text
    if key in LENGTH_KEYS:
        text = ' '.join(str(value).split())
        match, metres = LENGTH.fullmatch(text), length_metres(text)
        if metres is None or not 0 < metres <= 1:
            label = {'sheet_thickness': 'Sheet thickness', 'bend_radius': 'Bend radius'}[key]
            raise ValueError(f'{label} is a length above zero and up to 1 m, with its unit: 2 mm, 0.08 in')
        return _quote(f'{match[1]} {match[2]}')
    text = str(value).strip()
    if len(text) > MAX_TEXT:
        raise ValueError(f'{key} is longer than {MAX_TEXT} characters')
    if re.search(r'[\x00-\x08\x0b-\x1f]', text):
        raise ValueError(f'{key} has a control character')
    return _quote(' '.join(text.split()) if key != DESCRIPTION else text.replace('\r', '').replace('\n', ' '))


def set_properties(root, source: str, params: dict) -> tuple[str, str, dict]:
    values = params.get('values')
    if not isinstance(values, dict) or not values:
        raise ValueError('Give values: {property: text}; empty text removes a property')
    checked = {key: _checked(key, value, root) for key, value in values.items()}
    descriptor = _read_block(source, 'descriptor')
    if ROLE in checked and descriptor.get(ROLE) not in (None, *ROLES):
        raise ValueError(f'This file is a {descriptor[ROLE]}: its role stays')
    for key in [key for key in checked if key != DESCRIPTION]:
        if checked[key] is None:
            descriptor.pop(key, None)
        else:
            descriptor[key] = checked[key]
    source = _write_block(source, 'descriptor', descriptor)
    if DESCRIPTION in checked:
        natural = _read_block(source, 'naturalLanguage')
        if checked[DESCRIPTION] is None:
            natural.pop('summary', None)
        else:
            natural['summary'] = checked[DESCRIPTION]
        source = _write_block(source, 'naturalLanguage', natural)
    return source, 'Changed ' + ', '.join(sorted(values)), {}


def _view(params: dict) -> dict:
    name = ' '.join(str(params.get('name', '')).split())
    if not name or len(name) > MAX_NAME or re.search(r'[\x00-\x1f]', name):
        raise ValueError(f'A view needs a name of 1 to {MAX_NAME} characters')
    numbers = [*(params.get('position') or []), *(params.get('target') or [])]
    if len(numbers) != 6 or not all(isinstance(value, (int, float)) and math.isfinite(value) for value in numbers):
        raise ValueError('A view needs position and target, three numbers each')
    view = {'name': name, 'position': [float(v) for v in numbers[:3]], 'target': [float(v) for v in numbers[3:]]}
    if 'section' in params:      # PF-060: the cuts on screen go with the view (null: no cut)
        view['section'] = _clean_section(params.get('section'))
    if params.get('display') is not None:      # AS-146: what is hidden, faded and coloured
        view['display'] = _clean_state(params['display'])
    return view


def save_view(root, source: str, params: dict) -> tuple[str, str, dict]:
    view = _view(params)
    descriptor = _read_block(source, 'descriptor')
    views = [row for row in _views_from(descriptor.get('views')) if row['name'] != view['name']] + [view]
    if len(views) > MAX_VIEWS:
        raise ValueError(f'A model keeps at most {MAX_VIEWS} saved views')
    descriptor['views'] = _views_expression(views)
    found = {name: cut for name, cut in _sections_from(descriptor.get(VIEW_SECTIONS)).items() if name != view['name']}
    if 'section' in view:
        found[view['name']] = view['section']
    _store_sections(descriptor, found)
    states = {name: state for name, state in _states_from(descriptor.get(VIEW_STATES)).items() if name != view['name']}
    if 'display' in view:
        states[view['name']] = view['display']
    _store_states(descriptor, states)
    return _write_block(source, 'descriptor', descriptor), f"Saved view {view['name']}", {}


def delete_view(root, source: str, params: dict) -> tuple[str, str, dict]:
    name = ' '.join(str(params.get('name', '')).split())
    descriptor = _read_block(source, 'descriptor')
    views = _views_from(descriptor.get('views'))
    kept = [row for row in views if row['name'] != name]
    if len(kept) == len(views):
        raise ValueError(f"No saved view named '{name}'")
    if kept:
        descriptor['views'] = _views_expression(kept)
    else:
        descriptor.pop('views', None)
    _store_sections(descriptor, {key: cut for key, cut in _sections_from(descriptor.get(VIEW_SECTIONS)).items() if key != name})
    _store_states(descriptor, {key: state for key, state in _states_from(descriptor.get(VIEW_STATES)).items() if key != name})
    return _write_block(source, 'descriptor', descriptor), f'Deleted view {name}', {}


# ------------------------------------------------------------------ the file's own layout
# A window layout kept in the file (Preferences > Layout > Saved layouts > Keep with this file), for a tutorial or a hand-over. Only how the window is
# arranged (panel widths, which panes are open, ribbon pins, layout.* settings): the model ignores it. Kept as `layout "Name | {json}";`. Opening the file
# asks the person once before it is used (or follows their "A file's own layout" setting); their own layout never changes without that.
LAYOUT = 'layout'
MAX_LAYOUT = 16000
LAYOUT_KEY = re.compile(r'mt-[a-z][a-z-]{1,40}')
LAYOUT_SETTING = re.compile(r'layout\.[A-Za-z][\w.]{0,60}')


def _layout_snapshot(raw) -> dict:
    """Only window keys (mt-...) with text values and layout.* settings with plain values: a file cannot set anything else through its layout."""
    raw = raw if isinstance(raw, dict) else {}
    keys = {key: value for key, value in (raw.get('keys') or {}).items() if isinstance(key, str) and LAYOUT_KEY.fullmatch(key) and isinstance(value, str) and len(value) < 4000} if isinstance(raw.get('keys'), dict) else {}
    settings = {key: value for key, value in (raw.get('settings') or {}).items() if isinstance(key, str) and LAYOUT_SETTING.fullmatch(key)
                and (isinstance(value, (bool, int, float)) or (isinstance(value, str) and len(value) < 200))} if isinstance(raw.get('settings'), dict) else {}
    return {'keys': keys, 'settings': settings}


def _layout_from(expression: str | None) -> dict | None:
    match = STRING.fullmatch(expression or '')
    if not match:
        return None
    name, separator, text = _unquote(match.group(1)).partition(FOLDER_SPLIT)
    if not separator or not name.strip():
        return None
    try:
        import json
        return {'name': name.strip()[:MAX_NAME], 'snapshot': _layout_snapshot(json.loads(text))}
    except ValueError:
        return None


def set_layout(root, source: str, params: dict) -> tuple[str, str, dict]:
    import json
    name = ' '.join(str(params.get('name', '')).split())
    if not name or len(name) > MAX_NAME or FOLDER_SPLIT.strip() in name or re.search(r'[\x00-\x1f]', name):
        raise ValueError(f'A layout needs a name of 1 to {MAX_NAME} characters, without |')
    text = json.dumps(_layout_snapshot(params.get('snapshot')), separators=(',', ':'), sort_keys=True)
    if len(text) > MAX_LAYOUT:
        raise ValueError('That layout is too large to keep in a file')
    descriptor = _read_block(source, 'descriptor')
    descriptor[LAYOUT] = _quote(f'{name}{FOLDER_SPLIT}{text}')
    return _write_block(source, 'descriptor', descriptor), f'This file now keeps the layout {name}', {}


def clear_layout(root, source: str, params: dict) -> tuple[str, str, dict]:
    descriptor = _read_block(source, 'descriptor')
    if LAYOUT not in descriptor:
        raise ValueError('This file keeps no layout')
    descriptor.pop(LAYOUT)
    return _write_block(source, 'descriptor', descriptor), 'This file no longer keeps a layout', {}


# ------------------------------------------------------------------ feature folders
# User folders of the Browser's Features list. They are only how the tree is drawn: the modules and their order do not change. Kept in the
# descriptor as `folders [ "a b c | Folder name", ... ]` (member names first, then the label), so they travel with the file and the model ignores them.
MAX_FOLDERS = 64
FOLDER_SPLIT = ' | '


def _folders_from(expression: str | None) -> list[dict]:
    folders = []
    for text in STRING.findall(expression or ''):
        members, separator, label = _unquote(text).partition(FOLDER_SPLIT)
        if separator and label.strip():
            folders.append({'name': label.strip(), 'members': members.split()})
    return folders


def _folders_expression(folders: list[dict]) -> str:
    rows = [_quote(' '.join(folder['members']) + FOLDER_SPLIT + folder['name']) for folder in folders]
    return '[\n' + ',\n'.join(f'      {row}' for row in rows) + '\n    ]'


def set_folders(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Replace the folders of the Features list. Members that are not modules of the file are dropped, a feature sits in one folder at most,
    and a folder left with no member goes."""
    from mtstudio.studio.studio_commands import list_modules
    given = params.get('folders')
    if not isinstance(given, list):
        raise ValueError('Give folders: [{name, members: [module names]}]; an empty list removes every folder')
    names = {row['name'] for row in list_modules(source)}
    folders, seen, used = [], set(), set()
    for row in given:
        row = row if isinstance(row, dict) else {}
        name = ' '.join(str(row.get('name', '')).split())
        if not name or len(name) > MAX_NAME or re.search(r'[\x00-\x1f"\\|]', name):
            raise ValueError(f'A folder needs a name of 1 to {MAX_NAME} characters, without " \\ or |')
        if name.lower() in seen:
            raise ValueError(f"There are two folders called '{name}'")
        seen.add(name.lower())
        members = []
        for member in row.get('members') or []:
            if member in names and member not in used:
                used.add(member)
                members.append(member)
        if members:
            folders.append({'name': name, 'members': members})
    if len(folders) > MAX_FOLDERS:
        raise ValueError(f'A model keeps at most {MAX_FOLDERS} folders')
    descriptor = _read_block(source, 'descriptor')
    if folders:
        descriptor['folders'] = _folders_expression(folders)
    else:
        descriptor.pop('folders', None)
    summary = f"Folders: {', '.join(folder['name'] for folder in folders)}" if folders else 'Removed the folders'
    return _write_block(source, 'descriptor', descriptor), summary, {}


# ------------------------------------------------------------------ favourites, tags and the design binder
# Three more things the Browser keeps in the descriptor, none of which the model reads. Favourites: `favourites [ "module:Name", "body:Key" ]`, the rows
# starred in the tree. Tags: `tags [ "Name | tag tag" ]`, free keywords on features, found again by the tree filter. Binder: `binder [ "kind | title | target" ]`,
# notes, links and file paths that belong with the model (kind note, link or file; a note keeps its text in the title).
MAX_FAVOURITES = 256
MAX_TAGS = 16            # tags on one feature
MAX_TAG = 40
MAX_BINDER = 128
MAX_NOTE = 2000
BINDER_KINDS = ('note', 'link', 'file')
FAVOURITE = re.compile(r'(module|body):\S.*')
TAG_BAD = re.compile(r'[\x00-\x1f"\\|\s]')


def _escape(text: str) -> str:
    return text.replace('%', '%25').replace('|', '%7C')


def _unescape(text: str) -> str:
    return text.replace('%7C', '|').replace('%25', '%')


def _list_expression(rows: list[str]) -> str:
    return '[\n' + ',\n'.join(f'      {_quote(row)}' for row in rows) + '\n    ]'


def _favourites_from(expression: str | None) -> list[str]:
    return [row for row in (_unquote(text) for text in STRING.findall(expression or '')) if FAVOURITE.fullmatch(row)]


def _tags_from(expression: str | None) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for text in STRING.findall(expression or ''):
        name, separator, tags = _unquote(text).partition(FOLDER_SPLIT)
        if separator and tags.split():
            found[name] = tags.split()
    return found


def _binder_from(expression: str | None) -> list[dict]:
    rows = []
    for text in STRING.findall(expression or ''):
        parts = [_unescape(part) for part in _unquote(text).split(FOLDER_SPLIT)]
        if len(parts) == 3 and parts[0] in BINDER_KINDS:
            rows.append({'kind': parts[0], 'title': parts[1], 'target': parts[2]})
    return rows


def _store(source: str, key: str, rows: list[str]) -> str:
    descriptor = _read_block(source, 'descriptor')
    if rows:
        descriptor[key] = _list_expression(rows)
    else:
        descriptor.pop(key, None)
    return _write_block(source, 'descriptor', descriptor)


def set_favourites(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Replace the starred rows. Entries are `module:Name` (a feature or sketch) or `body:Key`; a module that is not in the file is dropped."""
    from mtstudio.studio.studio_commands import list_modules
    given = params.get('favourites')
    if not isinstance(given, list):
        raise ValueError('Give favourites: ["module:Name", "body:Key", ...]; an empty list clears them')
    names = {row['name'] for row in list_modules(source)}
    rows = []
    for entry in given:
        entry = str(entry).strip()
        if not FAVOURITE.fullmatch(entry) or re.search(r'[\x00-\x1f"\\]', entry):
            raise ValueError(f"'{entry}' is not a favourite: write module:Name or body:Key")
        if entry in rows or (entry.startswith('module:') and entry[7:] not in names):
            continue
        rows.append(entry)
    if len(rows) > MAX_FAVOURITES:
        raise ValueError(f'A model keeps at most {MAX_FAVOURITES} favourites')
    return _store(source, 'favourites', rows), f'{len(rows)} favourite{"" if len(rows) == 1 else "s"}', {}


def set_tags(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Replace the tags: {module name: [tag, ...]}. A tag is one word of up to 40 characters; modules not in the file are dropped."""
    from mtstudio.studio.studio_commands import list_modules
    given = params.get('tags')
    if not isinstance(given, dict):
        raise ValueError('Give tags: {module: [tag, ...]}; an empty object clears them')
    names = {row['name'] for row in list_modules(source)}
    rows = []
    for name, tags in given.items():
        if name not in names:
            continue
        clean = []
        for tag in tags if isinstance(tags, list) else str(tags).split():
            tag = str(tag).strip()
            if not tag or len(tag) > MAX_TAG or TAG_BAD.search(tag):
                raise ValueError(f"A tag is one word of 1 to {MAX_TAG} characters, without spaces, quotes, | or backslash: '{tag}'")
            if tag.lower() not in {each.lower() for each in clean}:
                clean.append(tag)
        if len(clean) > MAX_TAGS:
            raise ValueError(f'A feature takes at most {MAX_TAGS} tags')
        if clean:
            rows.append(f'{name}{FOLDER_SPLIT}{" ".join(clean)}')
    return _store(source, 'tags', rows), f'Tags on {len(rows)} feature{"" if len(rows) == 1 else "s"}', {}


def set_binder(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Replace the design binder: [{kind: note | link | file, title, target?}]. A note is its text (title); a link or file needs a target."""
    given = params.get('entries')
    if not isinstance(given, list):
        raise ValueError('Give entries: [{kind: note | link | file, title, target?}]; an empty list clears the binder')
    rows = []
    for entry in given:
        entry = entry if isinstance(entry, dict) else {}
        kind, title, target = str(entry.get('kind', '')), str(entry.get('title', '')).replace('\r', '').strip(), str(entry.get('target') or '').strip()
        if kind not in BINDER_KINDS:
            raise ValueError(f'A binder entry is a note, link or file, not {kind!r}')
        if not title or len(title) > MAX_NOTE or re.search(r'[\x00-\x08\x0b-\x1f]', title + target):
            raise ValueError(f'A binder entry needs text of 1 to {MAX_NOTE} characters, without control characters')
        if kind != 'note' and not target:
            raise ValueError(f'A {kind} needs a target: {"a web address" if kind == "link" else "a file path"}')
        if kind == 'note':
            target = ''
        rows.append(FOLDER_SPLIT.join([kind, _escape(' '.join(title.split())), _escape(target)]))
    if len(rows) > MAX_BINDER:
        raise ValueError(f'A binder keeps at most {MAX_BINDER} entries')
    return _store(source, 'binder', rows), f'{len(rows)} binder entr{"y" if len(rows) == 1 else "ies"}', {}


# ------------------------------------------------------------------ construction geometry shown in 3D
# What the 3D view draws of the construction geometry (sketches, profiles, curves, lines, planes, points), as CATIA keeps hide/show in the
# part: `hide_construction [kinds]` hides whole kinds (the view toolbar's button), `hidden [modules]` hides single features and `shown
# [modules]` shows one even after a feature used it (the Browser's eye). Only how the model is drawn: the model, its outputs and its
# interface (outputs) do not change, so a caller of this class sees none of it. ui/src/constructionGeometry.js draws from it.
CONSTRUCTION_KINDS = ('sketches', 'profiles', 'curves', 'lines', 'planes', 'points')
MAX_DISPLAY = 256


def display_settings(source: str) -> dict:
    """What the 3D view draws of the construction geometry. A model that says nothing hides all of it (only the origin is drawn); the
    file keeps what was chosen as `show_construction [kinds]`. `hide_construction [kinds]`, which earlier files carry, is still read: it
    names the kinds that were hidden, so every other kind is shown. `hide_construction` in the reply is always the kinds that are hidden
    now; `explicit` says whether the file chose (any of the keys), or the default holds."""
    descriptor = _read_block(source, 'descriptor')
    words = lambda key: [row for row in (_unquote(text) for text in STRING.findall(descriptor.get(key) or '')) if re.fullmatch(r'[A-Za-z_]\w*', row)]
    if 'show_construction' in descriptor:
        shown = [kind for kind in words('show_construction') if kind in CONSTRUCTION_KINDS]
        hidden_kinds = [kind for kind in CONSTRUCTION_KINDS if kind not in shown]
    elif 'hide_construction' in descriptor:
        hidden_kinds = [kind for kind in words('hide_construction') if kind in CONSTRUCTION_KINDS]
    else:
        hidden_kinds = list(CONSTRUCTION_KINDS)
    bodies = [row for row in (_unquote(text) for text in STRING.findall(descriptor.get('hidden_bodies') or '')) if BODY_KEY.fullmatch(row)]
    return {'hide_construction': hidden_kinds, 'hidden': words('hidden'), 'shown': words('shown'), 'hidden_bodies': bodies[:MAX_DISPLAY],
            'explicit': 'show_construction' in descriptor or 'hide_construction' in descriptor}


# a body the 3D view hid (eye in the Browser, Hide, Hide others): its output key, instance:port, as previewOutputs.js makes it
BODY_KEY = re.compile(r'[A-Za-z_][\w.\[\]]*:[A-Za-z_][\w.\[\]]*')


def set_display(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Change what is drawn: `hide_construction` replaces the hidden kinds; `hide`, `show` or `reset` a module (reset: back to the default,
    hidden again by the kinds, or drawn when the kind is shown and no feature uses it). The model does not change."""
    from mtstudio.studio.studio_commands import list_modules
    current = display_settings(source)
    said = []
    if 'hide_construction' in params:
        kinds = params.get('hide_construction')
        if not isinstance(kinds, list) or any(kind not in CONSTRUCTION_KINDS for kind in kinds):
            raise ValueError(f'hide_construction is a list of: {", ".join(CONSTRUCTION_KINDS)}')
        current['hide_construction'] = [kind for kind in CONSTRUCTION_KINDS if kind in kinds]
        said.append('construction ' + ('shown' if not kinds else 'hidden: ' + ', '.join(current['hide_construction'])))
    if 'hidden_bodies' in params:      # the bodies hidden in the 3D view, kept so the file opens with them hidden (a CAD part keeps hide/show)
        keys = params.get('hidden_bodies')
        if not isinstance(keys, list) or any(not isinstance(key, str) or not BODY_KEY.fullmatch(key) for key in keys):
            raise ValueError('hidden_bodies is a list of body keys, instance:port')
        current['hidden_bodies'] = list(dict.fromkeys(keys))[:MAX_DISPLAY]
        said.append(f'{len(current["hidden_bodies"])} hidden bod{"y" if len(current["hidden_bodies"]) == 1 else "ies"}' if current['hidden_bodies'] else 'all bodies shown')
    names = {row['name'] for row in list_modules(source)}
    for action in ('hide', 'show', 'reset'):
        name = params.get(action)
        if name is None:
            continue
        name = str(name).strip()
        if name not in names:
            raise ValueError(f"No feature called '{name}'")
        current['hidden'] = [row for row in current['hidden'] if row != name] + ([name] if action == 'hide' else [])
        current['shown'] = [row for row in current['shown'] if row != name] + ([name] if action == 'show' else [])
        said.append(f'{name} {"hidden" if action == "hide" else "shown" if action == "show" else "as by default"}')
    if not said:
        raise ValueError('Give hide_construction: [kinds], hidden_bodies: [instance:port], or hide / show / reset: a feature name')
    source = _store(source, 'hidden_bodies', current['hidden_bodies'])
    current['hidden'] = [row for row in current['hidden'] if row in names][:MAX_DISPLAY]   # features deleted since are dropped
    current['shown'] = [row for row in current['shown'] if row in names][:MAX_DISPLAY]
    source = _store(source, 'hide_construction', [])   # the older key goes: what is shown is kept as show_construction
    source = _store(source, 'show_construction', [kind for kind in CONSTRUCTION_KINDS if kind not in current['hide_construction']])
    for key in ('hidden', 'shown'):
        source = _store(source, key, current[key])
    return source, 'Display: ' + '; '.join(said), {}


# ------------------------------------------------------------------ graphics-only components (audit AS-030, 2026-12-08)
# `lightweight ["frame", "rearWheel"];` in the descriptor: those components are not built again while something else is edited or driven
# (mt_call_cache.lightweight); the Browser's toggle writes it. The model's text is otherwise unchanged; unmarking one resolves it.
LIGHTWEIGHT = 'lightweight'


def lightweight_components(source: str) -> list[str]:
    try:
        descriptor = _read_block(source, 'descriptor')
    except ValueError:
        return []
    return [row for row in (_unquote(text) for text in STRING.findall(descriptor.get(LIGHTWEIGHT) or '')) if re.fullmatch(r'[A-Za-z_]\w*', row)]


def lightweight_marks(source: str) -> dict[str, str]:
    """{component: the text of its own lines} for the build (mt_call_cache.lightweight): editing those lines builds it again."""
    names = list(dict.fromkeys([*lightweight_components(source), *frozen_modules(source)]))   # and the frozen features (Round 3 PF-057)
    if not names:
        return {}
    from mtstudio.studio.studio_commands import list_modules
    try:
        modules = {row['name']: row for row in list_modules(source)}
    except Exception:       # a text that does not read: nothing is kept, every component builds
        return {}
    # its place bindings (placeDx ..., AS-014) are not in the mark: the move is applied after the kept call, so moving it does not build it again
    from mtstudio.language.mt_place import is_place_port
    return {name: modules[name]['class'] + '|' + '|'.join(f'{port}={text.strip()}' for port, text in sorted((modules[name].get('bindings') or {}).items())
                                                           if not is_place_port(port))
            for name in names if name in modules and not modules[name].get('suppressed')}


def set_lightweight(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Mark a component graphics only (lightweight: true) or resolve it (false): `name`, or `names` for several at once."""
    from mtstudio.studio.studio_commands import list_modules
    names = [str(params['name']).strip()] if params.get('name') else [str(name).strip() for name in params.get('names') or []]
    if not names:
        raise ValueError('Give name: the component to mark graphics only or resolve')
    known = {row['name'] for row in list_modules(source)}
    missing = [name for name in names if name not in known]
    if missing:
        raise ValueError(f"No component called '{missing[0]}'")
    on = params.get('lightweight', True) not in (False, 'false', 0)
    current = lightweight_components(source)
    rows = list(dict.fromkeys([*current, *names])) if on else [row for row in current if row not in names]
    rows = [row for row in rows if row in known][:MAX_DISPLAY]
    word = 'graphics only: not rebuilt while other parts are edited' if on else 'resolved: built again with the model'
    return _store(source, LIGHTWEIGHT, rows), f'{", ".join(names)} {word}', {'lightweight': rows}


# ------------------------------------------------------------------ fixed parts (audit AS-005 round 3)
# Fix / Float on a part's row. A Component has its own `grounded` input; a part inserted as a plain module (`module Bottle.Cup cup;`) has none, so
# the file keeps it as `fixed ["cup"];` in the descriptor. The assembly check reads it (the part is the base: fixed), and a drag in the 3D view
# leaves a fixed part where it is (motion/part_drag.py). A mate that would move it moves the other part instead (fixed_base.py).
FIXED = 'fixed'
COMPONENT = 'Geometry.Assembly.Component'
COMPONENT_ORDER = 'component_order'


def fixed_parts(source: str) -> list[str]:
    try:
        descriptor = _read_block(source, 'descriptor')
    except ValueError:
        return []
    return [row for row in (_unquote(text) for text in STRING.findall(descriptor.get(FIXED) or '')) if re.fullmatch(r'[A-Za-z_]\w*', row)]


def component_order(source: str) -> list[str]:
    """The order the Browser lists the components in (`component_order [...]`), when it is not the build order (gap audit AS-019)."""
    try:
        return re.findall(r'"([A-Za-z_]\w*)"', _read_block(source, 'descriptor').get(COMPONENT_ORDER) or '')
    except ValueError:
        return []


def set_component_order(root, source: str, params: dict) -> tuple[str, str, dict]:
    """component.order: the Components list in this order (`names`); the build order does not change. No names: the build order again."""
    from mtstudio.studio.studio_commands import list_modules
    if not isinstance(params.get('names'), list):
        raise ValueError('Give names: the components in the order to list them, or [] for the build order')
    built = [row['name'] for row in list_modules(source)]
    names = list(dict.fromkeys(str(name) for name in params['names']))
    unknown = [name for name in names if name not in built]
    if unknown:
        raise ValueError(f"No component called '{unknown[0]}'")
    if len(names) > 2000:
        raise ValueError('That list is too long to keep in a file')
    same = names == sorted(names, key=built.index)
    return _store(source, COMPONENT_ORDER, [] if same else names), 'The components are listed in the build order' if same else 'Changed the order of the Components list', {}


def set_fixed(root, source: str, params: dict) -> tuple[str, str, dict]:
    """component.fix: Fix (fixed: true) or Float (false) a part. A Component gets its `grounded` input; any other part module the descriptor list."""
    from mtstudio.studio.studio_commands import edit_module, list_modules
    name = str(params.get('name') or '').strip()
    rows = {row['name']: row for row in list_modules(source)}
    if name not in rows:
        raise ValueError(f"No part called '{name}'")
    on = params.get('fixed', True) not in (False, 'false', 0)
    word = 'fixed in place' if on else 'floating: free to move'
    if on:
        from mtstudio.studio.fixed_base import fix_mated
        source, turned = fix_mated(root, source, name)      # its mates turn round: the part it was mated to is mated onto it
        if turned:
            word += f'; its mates now move {" and ".join(turned)}'
    if rows[name].get('class') == COMPONENT:
        changed, _, _ = edit_module(root, source, {'name': name, 'bindings': {'grounded': 'true' if on else 'false'}})
        return changed, f'{name} {word}', {'name': name, 'fixed': on}
    current = fixed_parts(source)
    kept = list(dict.fromkeys([*current, name])) if on else [row for row in current if row != name]
    kept = [row for row in kept if row in rows][:MAX_DISPLAY]
    return _store(source, FIXED, kept), f'{name} {word}', {'name': name, 'fixed': on, FIXED: kept}


# ------------------------------------------------------------------ the roll-back bar
# Where the Browser's roll-back bar (the History marker) was left: `rollback "feature";` in the descriptor, so the file opens rolled back
# as it was saved, as a CAD file keeps its rollback state. Only the Studio's view reads it: the model, its outputs and a build of the
# file do not change (the 3D view builds the rolled-back copy, history.upto). No key means the bar is at the end.
ROLLBACK = 'rollback'


def _rollback_from(expression: str | None) -> str | None:
    match = STRING.fullmatch(expression or '')
    return _unquote(match.group(1)) if match else None


def set_rollback(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Keep the roll-back bar's place: after the feature `name`; no name (or null) puts it at the end and removes the key."""
    from mtstudio.studio.studio_commands import list_modules
    name = params.get('name')
    descriptor = _read_block(source, 'descriptor')
    if not name:
        if ROLLBACK not in descriptor:
            return source, 'The roll-back bar is at the end', {}
        descriptor.pop(ROLLBACK)
        return _write_block(source, 'descriptor', descriptor), 'The roll-back bar is at the end', {}
    name = str(name).strip()
    if name not in {row['name'] for row in list_modules(source)}:
        raise ValueError(f"No feature named '{name}' to roll back to")
    descriptor[ROLLBACK] = _quote(name)
    return _write_block(source, 'descriptor', descriptor), f'Rolled back to {name}', {}


NAME_LISTS = ('not_open', 'simplified_box', 'simplified_outline', 'simplified_outer', 'do_not_cut', 'component_order', 'fixed', 'lightweight', 'hidden', 'shown', 'reference_only', 'not_in_parts_list', 'one_line_in_parts_list', 'layout_parts')


def rename_rollback(source: str, old: str, new: str) -> str:
    """A renamed feature keeps the roll-back bar under it, and its place in the lists of names the descriptor keeps (module.rename calls this)."""
    try:
        descriptor = _read_block(source, 'descriptor')
    except ValueError:
        return source
    from mtstudio.studio.model_sizes import renamed      # the sizes marked for the drawing (DM-155)
    after = renamed(source, old, new)
    if after != source:
        source, descriptor = after, _read_block(after, 'descriptor')
    changed = False
    for key in (ROLLBACK, FREEZE):      # the freeze bar follows its feature too (Round 3 PF-057)
        if _rollback_from(descriptor.get(key)) == old:
            descriptor[key] = _quote(new)
            changed = True
    for key in NAME_LISTS:      # fixed, graphics only, reference only ...: the part keeps its marks under its new name
        rows = [_unquote(text) for text in STRING.findall(descriptor.get(key) or '')]
        if old in rows:
            descriptor[key] = _list_expression([new if row == old else row for row in rows])
            changed = True
    source = _write_block(source, 'descriptor', descriptor) if changed else source
    from mtstudio.studio import exploded_views
    views = exploded_views.views_of(source)
    return exploded_views._write(source, views) if exploded_views.rename_part(views, old, new) else source


# ------------------------------------------------------------------ the freeze bar (Round 3 PF-057, 2026-12-09)
# SolidWorks' freeze bar: the features above it are frozen, not rebuilt, so a slow model rebuilds only what is below. Here `freeze "feature";`
# in the descriptor freezes every module from the top of the algorithm down to that feature. The build treats them as it treats a
# graphics-only component (mt_call_cache.lightweight, audit AS-030): each answers with what it gave the last time it was built, even when a
# parameter or a module it reads has changed since; editing its own lines builds it again. Unfreezing (no key) builds them as usual.
FREEZE = 'freeze'


def frozen_modules(source: str) -> list[str]:
    """The modules at or above the freeze bar, in file order (suppressed ones left out); [] when there is no bar."""
    try:
        name = _rollback_from(_read_block(source, 'descriptor').get(FREEZE))
    except ValueError:
        return []
    if not name:
        return []
    from mtstudio.studio.studio_commands import list_modules
    try:
        rows = list_modules(source)
    except Exception:       # a text that does not read: nothing is frozen
        return []
    names = [row['name'] for row in rows]
    if name not in names:
        return []
    return [row['name'] for row in rows[:names.index(name) + 1] if not row.get('suppressed')]


def freeze_bar(source: str) -> str | None:
    try:
        return _rollback_from(_read_block(source, 'descriptor').get(FREEZE))
    except ValueError:
        return None


def set_freeze(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Put the freeze bar under the feature `name` (it and every module above it are not rebuilt); no name removes the bar."""
    from mtstudio.studio.studio_commands import list_modules
    name = params.get('name')
    descriptor = _read_block(source, 'descriptor')
    if not name:
        if FREEZE not in descriptor:
            return source, 'Nothing is frozen', {'frozen': []}
        descriptor.pop(FREEZE)
        return _write_block(source, 'descriptor', descriptor), 'Unfrozen: every feature builds again', {'frozen': []}
    name = str(name).strip()
    if name not in {row['name'] for row in list_modules(source)}:
        raise ValueError(f"No feature named '{name}' to freeze up to")
    descriptor[FREEZE] = _quote(name)
    changed = _write_block(source, 'descriptor', descriptor)
    frozen = frozen_modules(changed)
    return changed, f'Frozen up to {name}: {len(frozen)} feature{"" if len(frozen) == 1 else "s"} not rebuilt', {'frozen': frozen}
