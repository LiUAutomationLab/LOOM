"""Instances of library Declarations: what a workspace saves when it has run something (docs/proposals/LIBRARY_ROOTS.md 3.6, step 4).

A Declaration such as `Optimization.Problem.OptimizationProblem` says what a study is; an instance says what one study was.
An instance is a JSON record:

    {"mtInstance": 1, "class": "Optimization.Problem.OptimizationProblem", "id": "bracket-mass", "title": "...",
     "values": {"budget": 120},                          the class's parameters (and those it inherits)
     "parts": {"variables": [{"class": "Optimization.Problem.DesignVariable", "values": {...}}, ...],
               "result": {"class": "Optimization.Interfaces.StudyResult", "values": {"status": "done"}}},
     "data": {...},                                      what the run produced (tables, curves); kept, not checked
     "about": {"model": "User Library/Bracket/Bracket.mt", "revision": "3f9c..."}, "source": "optimise", "created": "..."}

`parts` are keyed by the module members of the class's `engineering` block: a part is an instance of that module's class,
or of a class that extends it, and a list holds several. A part whose module is an Interface carries that interface's
fields as its values. `check_instance` returns every problem; `save_instance` refuses a record that has any.
A quantity is written as a number in the unit of the class default, or as {"value": 20, "unit": "mm"}.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re

from mtstudio.harness import units as harness_units

VERSION = 1
FOLDER = 'Studies'
NUMBER_TYPES = {'Integer', 'Real', 'Length', 'Mass', 'Angle', 'Ratio', 'Time', 'Speed', 'Force', 'Pressure', 'Area', 'Volume'}


# The library folder Analysis became Simulation on 2026-12-23 (the Analysis workspace checks the model as drawn; these classes are of loads, heat and
# motion). A study saved before that names its classes the old way: it is read with the names of today, and its file is left as it is.
_ANALYSIS_NAME = re.compile(r'^Analysis\.(?=(?:Interfaces|Materials|Idealisation|Loads|Supports|Structural|Dynamics|Thermal|Fluids|Checks)\.)')


def current_class(name):
    """The name a library class has today: `Analysis.Loads.Load` is `Simulation.Loads.Load`. Any other value is returned as it is."""
    return _ANALYSIS_NAME.sub('Simulation.', name) if isinstance(name, str) else name


def with_current_classes(record):
    """A record, and the parts in it, with the class names of today. Only `class` is looked at: values and data are kept as they were saved."""
    if isinstance(record, list):
        return [with_current_classes(item) for item in record]
    if not isinstance(record, dict):
        return record
    changed = {**record, 'class': current_class(record['class'])} if 'class' in record else dict(record)
    if isinstance(record.get('parts'), dict):
        changed['parts'] = {member: with_current_classes(part) for member, part in record['parts'].items()}
    return changed


def read_instance(path: Path) -> dict:
    """One saved study as a record of today's classes."""
    return with_current_classes(json.loads(Path(path).read_text(encoding='utf-8')))


def quantity(expression) -> tuple[float, str] | None:
    """(value, unit) of a parameter's default or bound as the MT parser reads it: `20 s`, `-60 deg` (a minus in front of a number)
    and `10 m/s` (a number in metres divided by s), or None when it is not a plain quantity."""
    expression = expression or {}
    kind = expression.get('kind')
    if kind == 'number':
        return float(expression['value']), expression.get('unit') or ''
    if kind == 'unary' and expression.get('operator') == '-':
        inner = quantity(expression.get('operand'))
        return (-inner[0], inner[1]) if inner else None
    if kind == 'binary' and expression.get('operator') == '/' and (expression.get('right') or {}).get('kind') == 'ref':
        inner, per = quantity(expression.get('left')), '/'.join(expression['right'].get('path') or [])
        return (inner[0], f'{inner[1]}/{per}') if inner and inner[1] and per else None
    return None


def unit_of(row: dict) -> str:
    """The unit a plain number given for this parameter is read in: the unit of its default."""
    found = quantity(row.get('expression'))
    return found[1] if found else ''


def _qualified(root: Path, relative: str) -> str:
    from mtstudio.language.mt_descriptor import qualified_name
    return qualified_name(root, root / relative)


def class_index(catalog: dict) -> dict:
    """{qualified name: {'role', 'extends', 'parameters': {name: row}, 'modules': {member: class}, 'fields': {id: type}}},
    with what each Declaration inherits through `extends` merged in (the class's own entries win)."""
    root = Path(catalog['source_root'])
    own = {}
    for template in catalog['templates']:
        declared = template.get('declaration')
        if not declared:
            continue
        own[_qualified(root, template['source_path'])] = {
            'role': declared['role'], 'extends': declared.get('extends'),
            'parameters': {row['name']: row for row in template.get('parameters', [])},
            'modules': {m['member']: m['class'] for m in declared.get('modules', [])},
            'fields': {f['id']: f['type'] for f in declared.get('fields', [])}}
    index = {}
    for name in own:
        chain, step = [], name
        while step in own and step not in chain:
            chain.append(step)
            step = own[step]['extends']
        merged = {'role': own[name]['role'], 'extends': own[name]['extends'], 'chain': chain, 'parameters': {}, 'modules': {}, 'fields': {}}
        for step in reversed(chain):
            for key in ('parameters', 'modules', 'fields'):
                merged[key].update(own[step][key])
        index[name] = merged
    return index


def _is_a(index: dict, name: str, wanted: str) -> bool:
    return wanted in index.get(name, {}).get('chain', [])


def _range(row: dict):
    domain = row.get('domain') or {}
    items = domain.get('items') or []
    if domain.get('kind') != 'list':
        return None, None
    if items and all(item.get('kind') == 'string' for item in items):
        return [item['value'] for item in items], None
    bounds = [quantity(item) for item in items]
    if len(bounds) == 2 and all(bounds):
        return None, bounds
    return None, None


def _check_value(name: str, row: dict, value, where: str) -> list[str]:
    kind = row.get('type', '')
    choices, bounds = _range(row)
    if kind == 'String':
        if not isinstance(value, str):
            return [f'{where}{name} is a String, not {value!r}']
        if choices and value not in choices:
            return [f'{where}{name} is one of {", ".join(choices)}, not {value!r}']
        return []
    if kind == 'Boolean':
        return [] if isinstance(value, bool) else [f'{where}{name} is true or false, not {value!r}']
    if kind not in NUMBER_TYPES:
        return []   # lists, points, solids: kept as given
    unit = unit_of(row) or None
    number = value
    if isinstance(value, dict):
        if set(value) - {'value', 'unit'} or not isinstance(value.get('value'), (int, float)) or isinstance(value.get('value'), bool):
            return [f'{where}{name} is written as a number or {{"value": 20, "unit": "mm"}}, not {value!r}']
        try:
            number = harness_units.convert(float(value['value']), value.get('unit') or '', unit or '') if (value.get('unit') or unit) else value['value']
        except ValueError as error:
            return [f'{where}{name}: {error}']
    elif not isinstance(value, (int, float)) or isinstance(value, bool):
        return [f'{where}{name} is a number, not {value!r}']
    if kind == 'Integer' and float(number) != int(number):
        return [f'{where}{name} is a whole number, not {value!r}']
    if bounds:
        (low, low_unit), (high, high_unit) = bounds
        try:
            low_value = harness_units.convert(low, low_unit or unit, unit) if unit else low
            high_value = harness_units.convert(high, high_unit or unit, unit) if unit else high
        except ValueError:
            return []
        if not low_value <= number <= high_value:
            shown = f' {unit}' if unit else ''
            return [f'{where}{name} is {number:g}{shown}, outside [{low_value:g}, {high_value:g}]{shown}']
    return []


def check_instance(catalog: dict, record: dict, *, index: dict | None = None, where: str = '') -> list[str]:
    """Every problem with an instance record, one sentence each; empty when it is a valid instance of its class."""
    index = class_index(catalog) if index is None else index
    problems = []
    if not isinstance(record, dict):
        return [f'{where}an instance is a record with a class, not {record!r}']
    name = record.get('class')
    if name not in index:
        return [f'{where}{name!r} is not a Declaration or Interface of the library']
    view = index[name]
    values = record.get('values') or {}
    if view['role'] == 'Interface':
        allowed = view['fields']
        for key in values:
            if key not in allowed:
                problems.append(f'{where}{name} has no field {key}; its fields are {", ".join(allowed) or "none"}')
    else:
        for key, value in values.items():
            row = view['parameters'].get(key)
            if row is None:
                problems.append(f'{where}{name} has no parameter {key}; its parameters are {", ".join(view["parameters"]) or "none"}')
            else:
                problems.extend(_check_value(key, row, value, where))
    for member, part in (record.get('parts') or {}).items():
        wanted = view['modules'].get(member)
        if wanted is None:
            problems.append(f'{where}{name} has no part {member}; its parts are {", ".join(view["modules"]) or "none"}')
            continue
        for number, item in enumerate(part if isinstance(part, list) else [part]):
            label = f'{where}{member}[{number}]: ' if isinstance(part, list) else f'{where}{member}: '
            if isinstance(item, dict) and item.get('class') in index and not _is_a(index, item['class'], wanted):
                problems.append(f'{label}{item["class"]} is not a {wanted}')
                continue
            problems.extend(check_instance(catalog, item, index=index, where=label))
    if not where and record.get('mtInstance') != VERSION:
        problems.append(f'an instance record says "mtInstance": {VERSION}')
    return problems


def make(class_name: str, values: dict | None = None, parts: dict | None = None, **fields) -> dict:
    """A record; the top-level one also gets an id, title, data, about, source and created when given."""
    record = {'class': class_name, 'values': dict(values or {})}
    if parts:
        record['parts'] = parts
    record.update({key: value for key, value in fields.items() if value is not None})
    return record


def slug(text: str) -> str:
    return re.sub(r'[^A-Za-z0-9._-]+', '-', str(text)).strip('-')[:80] or 'study'


def save_instance(library_root: Path, project_folder: Path, record: dict, *, catalog: dict | None = None) -> Path:
    """Write a checked record to `<project>/Studies/<id>.instance.json` and return the path. Raises ValueError when it is not valid."""
    from mtstudio.language.kg2_methods import compile_catalog
    record = {'mtInstance': VERSION, **with_current_classes(record)}
    record.setdefault('created', datetime.now(timezone.utc).isoformat(timespec='seconds'))
    record.setdefault('id', slug(record.get('title') or record['class'].rsplit('.', 1)[-1]) + '-' + record['created'][:19].replace(':', ''))
    problems = check_instance(catalog or compile_catalog(Path(library_root)), record)
    if problems:
        raise ValueError('The study record is not a valid instance: ' + '; '.join(problems[:6]))
    folder = Path(project_folder) / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'{slug(record["id"])}.instance.json'
    path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    return path


def load_instances(project_folder: Path) -> list[dict]:
    """The saved instances of a project, newest first; a file that does not read is skipped and named in `problems`."""
    rows = []
    for path in sorted((Path(project_folder) / FOLDER).glob('*.instance.json')):
        try:
            record = read_instance(path)
        except (OSError, ValueError) as error:
            rows.append({'path': path.name, 'problems': [str(error)]})
            continue
        rows.append({**record, 'path': path.name})
    return sorted(rows, key=lambda row: row.get('created', ''), reverse=True)
