"""Import a materials table exported from Granta EduPack (CSV, or tab/semicolon separated text) for private use.

The data stays on the student's own machine in <library>/materials_imported.json, which is git-ignored, so a
licensed database is never committed or shipped. Imported rows only ADD materials: a name that already exists in
the built-in (confirmed) list is left exactly as it is.
"""
import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

IMPORT_FILE = 'materials_imported.json'
SOURCE = 'EduPack import'

# field -> (header keywords all of which must appear, unit table: unit -> factor to the field's unit, offset)
_DENSITY = {'kg/m3': 1, 'mg/m3': 1000, 'g/cm3': 1000, 'kg/l': 1000, 'lb/ft3': 16.0185, 'lb/in3': 27679.9}
_STRESS_MPA = {'mpa': 1, 'gpa': 1000, 'pa': 1e-6, 'ksi': 6.89476, 'psi': 0.00689476, 'n/mm2': 1}
_MODULUS_GPA = {'gpa': 1, 'mpa': 0.001, 'pa': 1e-9, 'msi': 6.89476, 'ksi': 0.00689476, 'psi': 6.89476e-6}
FIELD_RULES = [
    ('density', ['density'], _DENSITY, 'kg/m3'),
    ('youngs_gpa', ['young'], _MODULUS_GPA, 'gpa'),
    ('yield_mpa', ['yield'], _STRESS_MPA, 'mpa'),
    ('ultimate_mpa', ['tensile', 'strength'], _STRESS_MPA, 'mpa'),
    ('poisson', ['poisson'], {'': 1}, ''),
    ('conductivity_w_mk', ['thermal', 'conductivity'], {'w/m.k': 1, 'w/m/k': 1, 'w/mk': 1, 'btu.ft/hr.ft2.f': 1.7307}, 'w/m.k'),
    ('specific_heat_j_kgk', ['specific', 'heat'], {'j/kg.c': 1, 'j/kg.k': 1, 'j/kgk': 1, 'kj/kg.k': 1000, 'btu/lb.f': 4186.8}, 'j/kg.c'),
    ('cte_um_mk', ['expansion'], {'ustrain/c': 1, 'um/m.c': 1, 'um/m.k': 1, '1e-6/k': 1, 'ustrain/k': 1, 'strain/c': 1e6}, 'ustrain/c'),
    ('max_temp_c', ['max', 'service', 'temperature'], {'c': 1, 'k': 1, 'f': 1}, 'c'),
    ('cost_usd_kg', ['price'], {'usd/kg': 1, 'eur/kg': 1, 'gbp/kg': 1, 'usd/tonne': 0.001, 'eur/tonne': 0.001, 'usd/lb': 2.20462, '': 1}, 'usd/kg'),
    ('embodied_energy_mj_kg', ['embodied', 'energy'], {'mj/kg': 1, 'kj/kg': 0.001, 'gj/tonne': 1}, 'mj/kg'),
    ('co2_kg_kg', ['co2'], {'kg/kg': 1, 't/t': 1, 'kg/tonne': 0.001}, 'kg/kg'),
    ('recycled_pct', ['recycled', 'content'], {'%': 1, '': 1}, '%'),
]
CATEGORY_COLOURS = {'metal': '#a9adb1', 'polymer': '#d9d6cc', 'elastomer': '#2c2d30', 'ceramic': '#e7e2d6',
                    'composite': '#3a3d42', 'natural': '#b98e5c', 'hybrid': '#9aa0a6'}


def _norm_unit(text):
    text = text.lower().replace('µ', 'u').replace('μ', 'u').replace('°', '').replace('^', '').replace('·', '.')
    text = re.sub(r'[\s*]', '', text).replace('³', '3').replace('²', '2')
    return text


def _split_header(header):
    """'Density (Mg/m^3) min' -> ('density min', 'mg/m3', 'min'). 'Maximum service temperature' is one value, not a range end."""
    text = header.strip()
    unit = ''
    found = re.search(r'[\(\[]([^\)\]]*)[\)\]]', text)
    if found:
        unit = _norm_unit(found.group(1))
        text = (text[:found.start()] + ' ' + text[found.end():]).strip()
    low = re.sub(r'\s+', ' ', text.lower())
    if re.search(r'max(imum)? service temp', low) and not re.search(r'(^|\s)(min|low|high)$', low) and not low.endswith('temperature max'):
        return low, unit, 'mid'
    tokens = re.split(r'[\s_]+', low)
    side = 'min' if tokens[-1] in {'min', 'low', 'minimum'} else 'max' if tokens[-1] in {'max', 'high', 'maximum'} else 'mid'
    return low, unit, side


def _number(text):
    text = str(text).strip().replace(',', '.') if str(text).count(',') == 1 and '.' not in str(text) else str(text).strip().replace(',', '')
    found = re.search(r'-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', text)
    return float(found.group(0)) if found else None


def _sniff(text):
    sample = text[:4096]
    counts = {d: sample.count(d) for d in ('\t', ';', ',')}
    delimiter = max(counts, key=counts.get)
    return delimiter if counts[delimiter] else ','


def _columns(header_row, unit_row):
    """Work out which column feeds which field; returns ({field: {'mid'/'min'/'max': (index, factor, offset)}}, unmapped)."""
    plan, used = {}, set()
    for index, raw in enumerate(header_row):
        low, unit, side = _split_header(raw)
        if not unit and unit_row and index < len(unit_row):
            unit = _norm_unit(unit_row[index])
        for field, words, table, default_unit in FIELD_RULES:
            if all(word in low for word in words):
                if field == 'max_temp_c' and 'service' not in low and 'temp' not in low:
                    continue
                if field == 'ultimate_mpa' and 'yield' in low:
                    continue
                factor, offset = table.get(unit, table.get(default_unit, 1)), 0.0
                if field == 'max_temp_c':
                    factor, offset = {'k': (1, -273.15), 'f': (5 / 9, -32 * 5 / 9)}.get(unit, (1, 0.0))
                if field == 'density' and ('relative' in low or 'rel.' in low):
                    continue
                plan.setdefault(field, {}).setdefault(side, (index, factor, offset))
                used.add(index)
                break
    return plan, [h for i, h in enumerate(header_row) if i not in used]


def parse_table(text):
    """Parse an EduPack export. Returns {'materials': {name: row}, 'skipped': [...], 'unmapped': [...], 'fields': [...]}."""
    text = text.lstrip('﻿')
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=_sniff(text)) if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise ValueError('The file has no data rows.')
    header_at = next((i for i, r in enumerate(rows[:10]) if any('density' in c.lower() for c in r)), None)
    if header_at is None:
        raise ValueError('No Density column found. Export the table from EduPack with at least Density and one mechanical property.')
    header, body = rows[header_at], rows[header_at + 1:]
    unit_row = None
    if body and _number(body[0][min(1, len(body[0]) - 1)]) is None and any('/' in c or c.strip() in {'GPa', 'MPa', '%'} for c in body[0]):
        unit_row, body = body[0], body[1:]
    plan, unmapped = _columns(header, unit_row)
    if 'density' not in plan:
        raise ValueError('No Density column found.')
    name_index = next((i for i, h in enumerate(header) if h.strip().lower() in {'material', 'name', 'material name', 'record', 'record name'}), 0)
    family_index = next((i for i, h in enumerate(header) if h.strip().lower() in {'universe', 'family', 'material family', 'class', 'type'}), None)
    out, skipped = {}, []
    for r in body:
        if name_index >= len(r) or not r[name_index].strip():
            continue
        name = re.sub(r'\s+', ' ', r[name_index].strip())
        row = {}
        for field, sides in plan.items():
            values = {}
            for side, (index, factor, offset) in sides.items():
                value = _number(r[index]) if index < len(r) else None
                if value is not None:
                    values[side] = value * factor + offset
            if 'mid' in values:
                row[field] = values['mid']
            elif 'min' in values and 'max' in values:
                row[field] = (values['min'] + values['max']) / 2
            elif values:
                row[field] = next(iter(values.values()))
        if 'density' not in row or not 0 < row['density'] < 30000:
            skipped.append(name)
            continue
        family = (r[family_index].strip().lower() if family_index is not None and family_index < len(r) else '')
        category = next((c for c in CATEGORY_COLOURS if c in family), 'hybrid' if family else 'metal' if row['density'] > 4000 else 'polymer')
        row = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in row.items()}
        out[name] = {**row, 'color': CATEGORY_COLOURS[category], 'category': category, 'source': SOURCE}
    return {'materials': out, 'skipped': skipped, 'unmapped': unmapped, 'fields': sorted(plan)}


_PURE_NUMBER = re.compile(r'\s*[<>~≈]?\s*-?\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?\s*%?\s*')
_KNOWN_UNITS = {'gpa', 'mpa', 'pa', 'ksi', 'psi', 'msi', '%', 'c', 'k', 'f', 'w/m.k', 'kg/kg', 'mj/kg', 'usd/kg', 'eur/kg', 'gbp/kg'}


def _factor(field, table, default_unit, unit):
    """(factor, offset) taking a value in ``unit`` to the field's own unit."""
    if field == 'max_temp_c':
        return {'k': (1, -273.15), 'f': (5 / 9, -32 * 5 / 9)}.get(unit, (1, 0.0))
    return table.get(unit, table.get(default_unit, 1)), 0.0


def _unit_in(cells):
    for cell in cells:
        unit = _norm_unit(cell)
        if unit and not _PURE_NUMBER.fullmatch(cell) and ('/' in unit or unit in _KNOWN_UNITS):
            return unit
    return ''


def parse_datasheet(text, fallback_name='Imported material'):
    """One material per file, properties down the rows: a label, then a value (or min and max) and often a unit."""
    text = text.lstrip('\ufeff')
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=_sniff(text)) if any(c.strip() for c in r)]
    name, family, row = fallback_name, '', {}
    for r in rows:
        label = r[0].strip()
        low, label_unit, _ = _split_header(label)
        cells = r[1:]
        numbers = [float(c.strip().lstrip('<>~≈ ').rstrip('% ').replace(',', '.')) for c in cells if _PURE_NUMBER.fullmatch(c)]
        if low in {'name', 'material', 'material name', 'record', 'record name'} and len(r) > 1 and not numbers:
            name = re.sub(r'\s+', ' ', r[1].strip()) or name
            continue
        if low in {'universe', 'family', 'material family'} and len(r) > 1:
            family = r[1].strip().lower()
            continue
        if not numbers:
            continue
        unit = label_unit or _unit_in(cells)
        for field, words, table, default_unit in FIELD_RULES:
            if not all(word in low for word in words) or field in row:
                continue
            if (field == 'ultimate_mpa' and 'yield' in low) or (field == 'density' and ('relative' in low or 'rel.' in low)):
                continue
            factor, offset = _factor(field, table, default_unit, unit)
            row[field] = sum(numbers[:2]) / len(numbers[:2]) * factor + offset
            break
    if 'density' not in row or not 0 < row['density'] < 30000:
        return {'materials': {}, 'skipped': [name], 'unmapped': [], 'fields': []}
    category = next((c for c in CATEGORY_COLOURS if c in family), 'hybrid' if family else 'metal' if row['density'] > 4000 else 'polymer')
    row = {k: round(v, 6) for k, v in row.items()}
    return {'materials': {name: {**row, 'color': CATEGORY_COLOURS[category], 'category': category, 'source': SOURCE}},
            'skipped': [], 'unmapped': [], 'fields': sorted(row)}


def _local(tag):
    return tag.rsplit('}', 1)[-1] if isinstance(tag, str) else ''


def _child_text(element, name):
    for child in element:
        if _local(child.tag) == name:
            return ''.join(child.itertext()).strip()
    return ''


def _matml_units(details):
    """The unit string of a PropertyDetails element: Units@name, or its Unit names joined with their powers."""
    for units in details.iter():
        if _local(units.tag) != 'Units':
            continue
        if units.get('name'):
            return _norm_unit(units.get('name'))
        top, bottom = [], []
        for unit in units:
            if _local(unit.tag) != 'Unit':
                continue
            name = _child_text(unit, 'Name')
            power = _child_text(unit, 'Power')
            (bottom if power.startswith('-') else top).append(name + ('' if power in {'', '1', '-1'} else power.lstrip('-')))
        return _norm_unit('.'.join(top) + ('/' + '.'.join(bottom) if bottom else ''))
    return ''


def parse_matml(text):
    """Read a MatML 3.1 document (what EduPack's MatML export writes): every Material with its BulkDetails Name and
    PropertyData values, whose units and names come from the Metadata PropertyDetails."""
    if re.search(r'<!(DOCTYPE|ENTITY)', text, re.I):
        raise ValueError('This MatML file declares a DOCTYPE or ENTITY, which is not accepted.')
    try:
        root = ET.fromstring(text.lstrip('\ufeff').encode('utf-8'))
    except ET.ParseError as error:
        raise ValueError(f'The MatML file is not valid XML: {error}') from error
    details = {}
    for element in root.iter():
        if _local(element.tag) == 'PropertyDetails' and element.get('id'):
            details[element.get('id')] = (_child_text(element, 'Name').lower(), _matml_units(element))
    out, skipped, fields = {}, [], set()
    for material in root.iter():
        if _local(material.tag) != 'Material':
            continue
        bulk = next((c for c in material if _local(c.tag) == 'BulkDetails'), None)
        if bulk is None:
            continue
        name = re.sub(r'\s+', ' ', _child_text(bulk, 'Name')) or 'MatML material'
        found = {}
        for data in bulk:
            if _local(data.tag) != 'PropertyData' or data.get('property') not in details:
                continue
            label, unit = details[data.get('property')]
            numbers = [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', _child_text(data, 'Data').replace(',', ' '))]
            if not numbers:
                continue
            has_parameter = any(_local(c.tag) == 'ParameterValue' for c in data)
            for field, words, table, default_unit in FIELD_RULES:
                if not all(word in label for word in words) or (field == 'ultimate_mpa' and 'yield' in label) or (field == 'density' and 'relative' in label):
                    continue
                if field in found and (has_parameter or not found[field][1]):
                    break                       # keep the first plain value; a temperature-dependent one only fills a gap
                factor, offset = _factor(field, table, default_unit, unit)
                found[field] = (sum(numbers[:2]) / len(numbers[:2]) * factor + offset, has_parameter)
                break
        row = {field: round(value, 6) for field, (value, _) in found.items()}
        if 'density' not in row or not 0 < row['density'] < 30000:
            skipped.append(name)
            continue
        category = 'metal' if row['density'] > 4000 else 'polymer'
        out[name] = {**row, 'color': CATEGORY_COLOURS[category], 'category': category, 'source': SOURCE}
        fields.update(row)
    return {'materials': out, 'skipped': skipped, 'unmapped': [], 'fields': sorted(fields)}


def parse_any(text, fallback_name='Imported material'):
    """A MatML file, a table with one material per row, or a single-material datasheet: whichever the text looks like."""
    if text.lstrip('\ufeff \t\r\n').startswith('<') and 'matml' in text[:4000].lower():
        return parse_matml(text)
    try:
        table = parse_table(text)
    except ValueError:
        return parse_datasheet(text, fallback_name)
    return table if table['materials'] else parse_datasheet(text, fallback_name)   # a datasheet also has a 'Density' cell


def import_path(library_root):
    return Path(library_root) / IMPORT_FILE


def load_imported(library_root):
    path = import_path(library_root)
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def import_table(library_root, text, replace=False, files=None):
    """Parse and store one text, or several ``files`` ([{'name', 'text'}]). Existing imported rows are kept unless
    ``replace``. Returns a summary for the UI."""
    parts = files or [{'name': 'Imported material', 'text': text}]
    stored = {} if replace else load_imported(library_root)
    added, skipped, unmapped, fields, errors = 0, [], [], set(), []
    for part in parts:
        stem = re.sub(r'\.[A-Za-z0-9]+$', '', str(part.get('name') or 'Imported material'))
        try:
            result = parse_any(str(part.get('text', '')), stem)
        except ValueError as error:
            errors.append(f"{part.get('name') or 'file'}: {error}")
            continue
        stored.update(result['materials'])
        added += len(result['materials'])
        skipped += result['skipped']
        unmapped += [u for u in result['unmapped'] if u not in unmapped]
        fields.update(result['fields'])
    if not added and (errors or skipped):
        raise ValueError(errors[0] if errors else 'No usable density found in the file(s). A datasheet or table needs at least a Density value.')
    import_path(library_root).write_text(json.dumps(stored, indent=1, ensure_ascii=False), encoding='utf-8')
    from mtstudio.kernel import materials
    materials.invalidate(library_root)
    return {'added': added, 'total': len(stored), 'skipped': skipped[:20], 'skipped_count': len(skipped), 'unmapped': unmapped,
            'fields': sorted(fields), 'errors': errors}


def clear_imported(library_root):
    path = import_path(library_root)
    count = len(load_imported(library_root))
    if path.is_file():
        path.unlink()
    from mtstudio.kernel import materials
    materials.invalidate(library_root)
    return {'removed': count}
