"""One MT class as a contract and as the JSON schema of one call (docs/harness/17, sections 1 and 2b).

The .mt class is the only source of truth. Nothing here is written or stored by hand: a contract is read from the class file and cached by
the file's content hash, so an edited class is never answered from an old copy.

    contract('Geometry.SheetMetal.EdgeFlange', root)     inputs (type, required, default, unit, range, choices), outputs, summary, use when
    schema(contract, names)                              the JSON schema one call must fit; `names` are the references that exist now
    choice_schema([c1, c2, ...], names)                  one call of any of several classes (the classes found for a step)
    validate(call, schema)                               what is wrong with a call, as sentences (empty when it fits)
    to_mt(call, contract, refs)                          the call as plain MT lines
    rules(contract)                                      what the class must change (the step's own test) and the errors it is known for

Values are written the way a person reads them: lengths in mm, angles in degrees. References (a solid, a plane, a point on an edge) are names
of things that already exist, so with `names` the model can only point at what is there.
"""
from __future__ import annotations

import json
import ast
import math
import re
import threading

from mtstudio.language.kg2_methods import _block
from mtstudio.language.mt_words import input_now
from pathlib import Path
from mtstudio.language.path_scope import mt_files

LENGTH = {'m': 1000.0, 'cm': 10.0, 'mm': 1.0, 'um': 0.001, 'in': 25.4, 'ft': 304.8}
ANGLE = {'deg': 1.0, 'rad': 57.29577951308232}
VALUE_TYPES = {   # MT type: (JSON type, the unit a value is written in, a word for it)
    'Length': ('number', 'mm', 'a length in mm'), 'Angle': ('number', 'deg', 'an angle in degrees'), 'Real': ('number', '', 'a number'),
    'Ratio': ('number', '', 'a ratio'), 'Integer': ('integer', '', 'a whole number'), 'Boolean': ('boolean', '', 'true or false'),
    'String': ('string', '', 'text'), 'Time': ('number', 's', 'a time in seconds'), 'Mass': ('number', 'kg', 'a mass in kg'),
    'Force': ('number', 'N', 'a force in newtons'), 'Speed': ('number', 'm/s', 'a speed in m/s'),
}
UNIT_WORDS = {'mm': 'mm', 'deg': 'deg', 's': 's', 'kg': 'kg', 'N': 'N', 'm/s': 'm/s'}
STANDARD_PLANES = ('XY', 'XZ', 'YZ')
GENERIC = re.compile(r'(^|<|,)\s*[A-Z]\s*(>|,|$)|^Method\b|^Bindings$|^Type$')   # T, List<T>, Method<T,R>: not one call's worth
MODULE_NAME = r'^[A-Za-z_][A-Za-z0-9_]{0,40}$'
_cache: dict = {}
_index: dict = {}
_lock = threading.Lock()


class SchemaError(ValueError):
    pass


# ---- where a class lives -------------------------------------------------------------------------------------------------
def standard_root(root) -> Path:
    root = Path(root)
    return root if root.name == 'Standard Library' else root / 'Standard Library'


def class_files(root) -> dict:
    """Qualified name -> file, for every class in the Standard Library. Rebuilt when a file is added or removed."""
    from mtstudio.language import kg2_methods
    import time
    base = standard_root(root).resolve()
    with _lock:      # listed at most every 2 s: reading the whole library asked for it once per class (1 126 listings, 23 s of 24)
        if _index.get('base') == str(base) and time.monotonic() - _index.get('listed', -1e9) < 2.0:
            return _index['files']
    files = sorted(mt_files(base))
    key = (str(base), len(files), max((path.stat().st_mtime_ns for path in files), default=0))
    with _lock:
        if _index.get('key') != key:
            _index.clear()
            _index['key'] = key
            _index['files'] = {kg2_methods._qualified(base, path): path for path in files}
        _index.update(base=str(base), listed=time.monotonic())
        return _index['files']


def find(qualified: str, root) -> Path:
    files = class_files(root)
    if qualified in files:
        return files[qualified]
    short = qualified.rsplit('.', 1)[-1]
    matches = [name for name in files if name.rsplit('.', 1)[-1] == short]
    if len(matches) == 1:
        return files[matches[0]]
    raise SchemaError(f'No class {qualified} in the library' + (f' (did you mean {", ".join(matches[:4])}?)' if matches else ''))


# ---- the contract --------------------------------------------------------------------------------------------------------
def _number(expression) -> tuple[float, str] | None:
    if isinstance(expression, dict) and expression.get('kind') == 'number':
        return float(expression['value']), expression.get('unit') or ''
    if isinstance(expression, dict) and expression.get('kind') == 'unary' and expression.get('op') == '-':
        inner = _number(expression.get('operand') or expression.get('value'))
        return (-inner[0], inner[1]) if inner else None
    return None


def to_display(value: float, unit: str, mt_type: str) -> float:
    """A value as the model writes it: lengths in mm, angles in degrees, everything else as it is."""
    if mt_type == 'Length':
        return value * LENGTH.get(unit or 'm', 1000.0)
    if mt_type == 'Angle':
        return value * ANGLE.get(unit or 'rad', ANGLE['rad'])
    return value


def _clean(value: float) -> float:
    return float(f'{value:.10g}')


def _input(row: dict) -> dict:
    mt_type = row['type']
    item = mt_type[5:-1] if mt_type.startswith('List<') and mt_type.endswith('>') else mt_type
    out = {'name': row['name'], 'type': mt_type, 'required': bool(row['required']), 'optional': bool(row['optional']),
           'list': item != mt_type, 'item': item, 'kind': 'value' if item in VALUE_TYPES else 'reference'}
    if row.get('unless'):                       # `required unless solids`: this input or that one (RigidJoint solid / solids)
        out['unless'] = row['unless']
    if out['kind'] == 'value':
        out['unit'] = VALUE_TYPES[item][1]
    number = _number(row.get('expression'))
    if number is not None:
        out['default'] = _clean(to_display(number[0], number[1], item))
    elif row.get('default') is not None:
        out['default'] = row['default'].strip().strip('"') if item == 'String' else row['default']
    domain = row.get('domain')
    if isinstance(domain, dict) and domain.get('kind') == 'list':
        items = domain.get('items') or []
        numbers = [_number(entry) for entry in items]
        if len(items) == 2 and all(numbers) and item in VALUE_TYPES and VALUE_TYPES[item][0] in ('number', 'integer'):
            out['range'] = [_clean(to_display(value, unit, item)) for value, unit in numbers]
        elif items and all(isinstance(entry, dict) and entry.get('kind') == 'string' for entry in items):
            out['choices'] = [entry['value'] for entry in items]
    elif isinstance(domain, dict) and domain.get('kind') == 'call' and domain.get('name') == 'specNames':   # domain specNames("frame_profiles"): a pack's names
        packs = [entry.get('value') for entry in domain.get('arguments') or [] if isinstance(entry, dict) and entry.get('kind') == 'string']
        if packs and packs[0]:
            out['spec'] = packs[0]
    return out


def contract(qualified: str, root) -> dict:
    """The class as the step loop needs it, read from its .mt file and cached by the file's content hash."""
    from mtstudio.language import kg2_methods
    from mtstudio.harness import class_facts as _facts
    path = find(qualified, root)
    base = standard_root(root).resolve()
    text = path.read_text(encoding='utf-8-sig')
    beside = _facts.companion_text(path)          # the class's knowledge file (docs/harness/19): part of what the contract is
    import hashlib
    digest = hashlib.sha256((text + '\0' + beside).encode('utf-8')).hexdigest()
    key = (str(path), digest)
    with _lock:
        if key in _cache:
            return _cache[key]
    held = _disk_get(base, path, digest)
    if held is not None:          # read before by this code: the parse is skipped (695 classes in ~1 s instead of ~15 s)
        result = _finish(held, root)
        with _lock:
            _cache[key] = result
        return result
    template = kg2_methods.parse_mt(path, base, source=text)
    name = kg2_methods._qualified(base, path)
    used = re.search(r'useWhen\s+"((?:[^"\\]|\\.)*)"', text) or re.search(r'useWhen\s+"((?:[^"\\]|\\.)*)"', beside)   # the class file's own first, then its
    # knowledge file's: 34 classes had theirs only there, and no agent saw it (2026-12-19)
    inputs = [_input(row) for row in template.get('parameters') or []]
    for row in (template.get('method_signature') or {}).get('geometry_inputs') or []:   # `input Point startPoint cardinality [1, 1];`
        if any(entry['name'] == row['name'] for entry in inputs):
            continue
        low, high = row.get('minimum'), row.get('maximum')
        many = high is None or (isinstance(high, int) and high > 1)
        inputs.append(_input({'name': row['name'], 'type': f'List<{row["type"]}>' if many else row['type'], 'required': bool(low and low >= 1),
                              'optional': not (low and low >= 1), 'expression': None, 'default': None, 'domain': None}))
    outputs = [{'name': row['name'], 'type': row['type']} for row in (template.get('method_signature') or {}).get('outputs') or []]
    why_not = ''
    generic = [row['name'] for row in inputs if GENERIC.search(row['type'])]
    if generic:
        why_not = f'takes a generic or method input ({", ".join(generic)}): not one call with fixed types'
    elif not outputs:
        why_not = 'has no outputs: nothing for a later step to use'
    result = {'class': name, 'path': path.relative_to(base.parent).as_posix(), 'hash': digest, 'summary': template.get('summary') or '',
              'use_when': used.group(1) if used else '', 'inputs': inputs, 'outputs': outputs, 'expressible': not why_not, 'why_not': why_not,
              'facts': _facts.merge(_facts.parse(text), _facts.parse(beside)),   # returns, effects, works, notFor, input meanings, rules
              'aliases': [*_facts.aliases(text), *_facts.aliases(beside)]}   # the other words people use for it (the class finder reads them, page 19)
    for entry in result['inputs']:          # what each input means, from the class's knowledge (docs/harness/19, item 3)
        about = (result['facts'].get('about') or {}).get(entry['name'])
        if about:
            entry['about'] = about
    result['requires'] = requires(result)
    _disk_put(base, path, digest, result)
    result = _finish(result, root)
    with _lock:
        for old in [entry for entry in _cache if entry[0] == str(path)]:
            del _cache[old]          # an edited class: its old contract is never read again
        _cache[key] = result
    return result


def _finish(held: dict, root) -> dict:
    """A contract with what depends on the library it is read in: its root, and the words a text input takes from the catalogs."""
    import copy
    result = copy.deepcopy(held)
    result['root'] = str(root)
    for entry in result['inputs']:          # the words a text input takes, from the kernel's catalogs (item 4)
        known = words_of(result, entry, root)
        if known:
            entry['words'] = (', '.join(known['words'][:40]) + (' ...' if len(known['words']) > 40 else '')
                              + (' (several joined with commas)' if known['many'] else '') + (f'; {known["also"]}' if known['also'] else ''))
    return result


# ---- contracts kept on disk, by file content and by this code (docs/harness/19): a server or a run reads the library once -------------
_disk: dict = {}
_CODE: list = []


def _code() -> str:
    """The version of the code that reads a contract: a change to it reads every class again."""
    if not _CODE:
        import hashlib
        here = Path(__file__).resolve().parent
        text = ''.join(path.read_text(encoding='utf-8') for path in (here / 'class_schema.py', here / 'class_facts.py',
                                                                       here.parent / 'language' / 'kg2_methods.py'))   # (the parser too)
        _CODE.append(hashlib.sha256(text.encode('utf-8')).hexdigest()[:16])
    return _CODE[0]


def _disk_file(base: Path) -> Path:
    return base.parent / '.mt-held' / f'contracts-{_code()}.json'


def _disk_rows(base: Path) -> dict:
    import os
    if os.environ.get('MT_CONTRACT_CACHE') == '0':
        return {}
    where = str(base)
    with _lock:
        if where not in _disk:
            try:
                _disk[where] = {'rows': json.loads(_disk_file(base).read_text(encoding='utf-8')), 'new': 0}
            except (OSError, ValueError):
                _disk[where] = {'rows': {}, 'new': 0}
        return _disk[where]


def _disk_get(base: Path, path: Path, digest: str) -> dict | None:
    store = _disk_rows(base)
    return (store.get('rows') or {}).get(f'{path.relative_to(base).as_posix()}|{digest}')


def _disk_put(base: Path, path: Path, digest: str, result: dict) -> None:
    store = _disk_rows(base)
    if not store:
        return
    with _lock:
        store['rows'][f'{path.relative_to(base).as_posix()}|{digest}'] = result
        store['new'] += 1
        due = store['new'] >= 50
    if due:
        _disk_save(base)


def _disk_save(base: Path) -> None:
    store = _disk.get(str(base))
    if not store or not store['new']:
        return
    try:
        target = _disk_file(base)
        target.parent.mkdir(parents=True, exist_ok=True)
        with _lock:
            text = json.dumps(store['rows'], ensure_ascii=False)
            store['new'] = 0
        temporary = target.with_suffix('.tmp')
        temporary.write_text(text, encoding='utf-8')
        temporary.replace(target)
    except OSError:
        pass


def _save_all() -> None:
    for where in list(_disk):
        _disk_save(Path(where))


import atexit  # noqa: E402
atexit.register(_save_all)


# ---- the schema of one call ----------------------------------------------------------------------------------------------
def _value_schema(entry: dict) -> dict:
    json_type, unit, word = VALUE_TYPES[entry['item']]
    one: dict = {'type': json_type}
    if entry.get('range'):
        one['minimum'], one['maximum'] = entry['range']
    if entry.get('choices'):
        one = {'type': 'string', 'enum': list(entry['choices'])}
    description = (f"{entry['about']}: " if entry.get('about') else '') + (f"one of: {entry['words']}. " if entry.get('words') else '') + word + (f', default {entry["default"]}' if 'default' in entry else '')
    if entry['list']:
        return {'type': 'array', 'items': one, 'description': f'a list, each {description}'}
    return {**one, 'description': description}


def _reference_schema(entry: dict, names: dict | None) -> dict | None:
    item = entry['item']
    known = list((names or {}).get(item, []))
    if item == 'Plane':
        known = [*known, *[plane for plane in STANDARD_PLANES if plane not in known]]
    if item == 'Point':
        point = {'type': 'object', 'properties': {'x': {'type': 'number'}, 'y': {'type': 'number'}, 'z': {'type': 'number'}},
                 'required': ['x', 'y', 'z'], 'additionalProperties': False, 'description': 'a point in mm'}
        if names is None:
            one = {'anyOf': [point, {'type': 'string', 'description': 'the name of an existing Point'}]}
        else:
            options = [point]
            if known:            # points that exist, and the named faces and edges of the part (part_names)
                options.append({'type': 'string', 'enum': known})
            if names.get('Placement'):   # a point placed in words on a named face: {"on": "base.top", "back": 10}
                options.append({'type': 'object', 'additionalProperties': False, 'required': ['on'],
                                'description': 'a point on a face: its middle, moved so many mm toward right, left, back, front, up or down; '
                                               'or so many mm in from a side of the face (from_left, from_front...), as a drawing dimensions it',
                                'properties': {'on': {'type': 'string', 'enum': list(names['Placement'])},
                                               **{word: {'type': 'number', 'minimum': 0} for word in ('right', 'left', 'back', 'front', 'up', 'down')},
                                               **{word: {'type': 'number', 'minimum': 0} for word in ('from_left', 'from_right', 'from_front', 'from_back',
                                                                                                      'from_bottom', 'from_top')}}})
            one = {'anyOf': options} if len(options) > 1 else point
    elif names is None:
        one = {'type': 'string', 'description': f'the name of an existing {item}'}
    elif item == 'Line':        # an axis: a line that exists, or two points the harness joins with a TwoPointLine
        point = {'type': 'object', 'properties': {axis: {'type': 'number'} for axis in 'xyz'}, 'required': ['x', 'y', 'z'], 'additionalProperties': False}
        between = {'type': 'object', 'additionalProperties': False, 'required': ['from', 'to'], 'description': 'a straight line between two points in mm',
                   'properties': {'from': point, 'to': point}}
        one = {'anyOf': [between, {'type': 'string', 'enum': known}]} if known else between
    elif not known:
        return None              # nothing of that type exists yet: this input cannot be given
    else:
        one = {'type': 'string', 'enum': known, 'description': f'one of the existing {item}s'}
    if entry['list']:
        many = {'type': 'array', 'items': one, **({'minItems': 1} if entry['required'] else {})}
        if names is None:
            return {'anyOf': [many, {'type': 'string', 'description': f'the name of an existing list of {item}s'}]}
        lists = list((names or {}).get(entry['type'], []))
        return {'anyOf': [many, {'type': 'string', 'enum': lists}]} if lists else many
    return one


def schema(contract_: dict, names: dict | None = None) -> dict:
    """The JSON schema of one call of this class. `names`: {MT type: [names that exist now]}; with it, a reference can only be one of
    them (and a required reference with nothing to point at makes the class unusable now: SchemaError)."""
    if not contract_['expressible']:
        raise SchemaError(f'{contract_["class"]} {contract_["why_not"]}')
    properties, required, one_of = {}, [], []
    for entry in contract_['inputs']:
        special = STRUCTURED.get((contract_['class'], entry['name']))
        one = special['schema'] if special else _value_schema(entry) if entry['kind'] == 'value' else _reference_schema(entry, names)
        if one is None:
            if entry['required']:
                raise SchemaError(f'{contract_["class"]} needs a {entry["item"]} for {entry["name"]}, and none exists yet')
            continue
        properties[entry['name']] = one
        if entry['required'] and entry.get('unless'):
            one_of.append([entry['name'], entry['unless']])
        elif entry['required']:
            required.append(entry['name'])
    return {'type': 'object', 'additionalProperties': False, 'required': ['class', 'name', 'inputs'],
            'properties': {'class': {'const': contract_['class']},
                           'name': {'type': 'string', 'pattern': MODULE_NAME, 'description': 'a short camelCase name for this step'},
                           'inputs': {'type': 'object', 'properties': properties, 'required': required, 'additionalProperties': False,
                                      **({'requiredOneOf': one_of} if one_of else {})}}}


def choice_schema(contracts: list, names: dict | None = None) -> dict:
    """One call of any of the classes found for a step; the ones that cannot be called now are left out."""
    options, refused = [], []
    for one in contracts:
        try:
            options.append(schema(one, names))
        except SchemaError as error:
            refused.append(str(error))
    if not options:
        raise SchemaError('None of the classes can be called now: ' + '; '.join(refused[:3]))
    return options[0] if len(options) == 1 else {'anyOf': options}


# ---- checking a call against its schema (the subset schema() writes) -----------------------------------------------------
def settle_choice(value, choices: list):
    """The one choice a near-miss word means, or None (docs/harness/21, class gap 5: qwen wrote `bodies 'one'` for BooleanUnion's
    "one solid"). Accepted: the same word in another case or spacing, the only choice that starts with it or holds it as a word, or the
    only close spelling. Two candidates: None, and the refusal lists the choices."""
    if not isinstance(value, str) or not value.strip() or not all(isinstance(choice, str) for choice in choices):
        return None
    fold = lambda text: re.sub(r'[\s_\-]+', ' ', text).strip().lower()
    word = fold(value)
    for test in (lambda c: fold(c) == word, lambda c: fold(c).replace(' ', '') == word.replace(' ', ''),
                 lambda c: fold(c).startswith(word), lambda c: re.search(rf'\b{re.escape(word)}\b', fold(c))):
        found = [choice for choice in choices if test(choice)]
        if len(found) == 1:
            return found[0]
        if len(found) > 1:
            return None
    import difflib
    close = difflib.get_close_matches(word, [fold(choice) for choice in choices], n=2, cutoff=0.8)
    return next(choice for choice in choices if fold(choice) == close[0]) if len(close) == 1 else None


def validate(value, rule: dict, where: str = 'the call') -> list[str]:
    if 'anyOf' in rule:
        tries = [validate(value, option, where) for option in rule['anyOf']]
        if any(not errors for errors in tries):
            return []
        if isinstance(value, dict) and isinstance(value.get('class'), str):
            for option, errors in zip(rule['anyOf'], tries):   # say what is wrong for the class it names
                if option.get('properties', {}).get('class', {}).get('const') == value['class']:
                    return errors
            return [f'{where}: class must be one of ' + ', '.join(option['properties']['class']['const'] for option in rule['anyOf'] if 'properties' in option)]
        return min(tries, key=len)
    if 'const' in rule and value != rule['const']:
        return [f'{where} must be {json.dumps(rule["const"])}']
    if 'enum' in rule and value not in rule['enum']:
        return [f'{where} must be one of {", ".join(map(str, rule["enum"][:12]))}, not {json.dumps(value)[:60]}']
    kind = rule.get('type')
    checks = {'object': lambda v: isinstance(v, dict), 'array': lambda v: isinstance(v, list), 'string': lambda v: isinstance(v, str),
              'boolean': lambda v: isinstance(v, bool), 'integer': lambda v: isinstance(v, int) and not isinstance(v, bool),
              'number': lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)}
    if kind and not checks[kind](value):
        return [f'{where} must be {"an" if kind[0] in "aeio" else "a"} {kind}, not {json.dumps(value)[:60]}']
    errors = []
    if kind in ('number', 'integer'):
        if 'minimum' in rule and value < rule['minimum']:
            errors.append(f'{where} is {value:g}, below its least value {rule["minimum"]:g}')
        if 'maximum' in rule and value > rule['maximum']:
            errors.append(f'{where} is {value:g}, above its greatest value {rule["maximum"]:g}')
    if kind == 'string' and 'pattern' in rule and not re.match(rule['pattern'], value):
        errors.append(f'{where} must be a short camelCase name (letters and digits, starting lower case)')
    if kind == 'array':
        if len(value) < rule.get('minItems', 0):
            errors.append(f'{where} needs at least {rule["minItems"]} item')
        for index, item in enumerate(value):
            errors.extend(validate(item, rule.get('items', {}), f'{where}[{index}]'))
    if kind == 'object':
        for name in rule.get('required', []):
            if name not in value:
                errors.append(f'{where} is missing {name}')
        for names in rule.get('requiredOneOf', []):      # `required unless`: one of them must be given
            if not any(name in value for name in names):
                errors.append(f'{where} is missing {" or ".join(names)}')
        properties = rule.get('properties', {})
        for name, item in value.items():
            if name not in properties:
                if rule.get('additionalProperties') is False:
                    errors.append(f'{where} has no input called {name}' + (f'; it has {", ".join(sorted(properties))}' if properties else ''))
                continue
            rule_ = properties[name]
            if 'enum' in rule_ and item not in rule_['enum'] and (settled := settle_choice(item, rule_['enum'])) is not None:
                value[name] = item = settled          # a near-miss choice word is taken as the one it means (class gap 5)
            errors.extend(validate(item, rule_, f'{name}' if where == 'inputs' else f'{where}.{name}' if where != 'the call' else name))
    return errors


# ---- the call as MT --------------------------------------------------------------------------------------------------------
def _mt_value(value, entry: dict, refs: dict) -> str:
    if isinstance(value, list):
        return '[' + ', '.join(_mt_value(item, {**entry, 'list': False}, refs) for item in value) + ']'
    item = entry['item']
    if entry['kind'] == 'value':
        unit = VALUE_TYPES[item][1]
        if item == 'Boolean':
            return 'true' if value else 'false'
        if item == 'String':
            return json.dumps(value)
        if item == 'Integer':
            return str(int(value))
        return f'{value:g} {UNIT_WORDS[unit]}' if unit else f'{value:g}'
    if item == 'Point' and isinstance(value, dict) and 'on' in value:
        raise SchemaError(f'A point placed on {value["on"]} must be resolved to coordinates before it is written (part_names.place)')
    if item == 'Point' and isinstance(value, dict):
        return f'Pick({value["x"]:g} mm, {value["y"]:g} mm, {value["z"]:g} mm)'
    if value in refs:
        return refs[value]
    if item == 'Plane' and value in STANDARD_PLANES:
        return refs.get(value, f'@plane:{value}')
    raise SchemaError(f'{value} is not a {item} that exists')


def to_mt(call: dict, contract_: dict, refs: dict | None = None) -> list[str]:
    """The call as MT lines: the module and one binding per input. `refs`: {name: 'module.port'} for every name a reference may use.
    A standard plane the model names (XY, XZ, YZ) comes back as '@plane:XY' unless refs gives it; the caller adds its StandardPlane."""
    refs = refs or {}
    by_name = {entry['name']: entry for entry in contract_['inputs']}
    lines = [f'module {contract_["class"]} {call["name"]};']
    for name, value in call['inputs'].items():
        special = STRUCTURED.get((contract_['class'], name))
        if special and isinstance(value, list) and all(isinstance(item, dict) for item in value):
            written = [special['write'](item) for item in value]     # the structured items as the class's own text (one may be two)
            value = [line for one in written for line in (one if isinstance(one, list) else [one])]
        lines.append(f'{call["name"]}.{name} = {_mt_value(value, by_name[name], refs)};')
    return lines


_BINDING = re.compile(r'(?<![\w.])([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*=\s*((?:"(?:[^"\\]|\\.)*"|[^;"])+);')
_QUANTITY = re.compile(r'^(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)\s*([A-Za-z/]*)$', re.I)
_PICK = re.compile(r'^Pick\(\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*([^,]+?)\s*(?:,.*)?\)$')


def _split_list(text: str) -> list[str]:
    items, depth, current = [], 0, ''
    for char in text:
        if char in '([':
            depth += 1
        elif char in ')]':
            depth -= 1
        if char == ',' and depth == 0:
            items.append(current.strip())
            current = ''
        else:
            current += char
    if current.strip():
        items.append(current.strip())
    return items


def _read_value(text: str, entry: dict):
    """An MT binding's text as the value a call holds; None when it is not a literal (a reference or an expression)."""
    text = text.strip()
    if text.startswith('[') and text.endswith(']'):
        return [_read_value(item, {**entry, 'list': False}) for item in _split_list(text[1:-1])]
    item = entry['item']
    if entry['kind'] == 'value':
        if item == 'Boolean' and text in ('true', 'false'):
            return text == 'true'
        if item == 'String' and text.startswith('"') and text.endswith('"'):
            try:
                return json.loads(text)
            except ValueError:
                return None           # "a" + "b": an expression, not one literal
        found = _QUANTITY.match(text)
        if found:
            number, unit = float(found.group(1)), found.group(2)
            value = _clean(to_display(number, unit, item)) if unit else number
            return int(value) if item == 'Integer' else value
        return None
    pick = _PICK.match(text)
    if item == 'Point' and pick:
        coordinates = [_read_value(part, {'item': 'Length', 'kind': 'value', 'list': False}) for part in pick.groups()]
        if all(isinstance(value, float) for value in coordinates):
            return dict(zip('xyz', coordinates))
    return text      # a reference, by its MT text


def calls_from_mt(text: str, contract_: dict) -> list[dict]:
    """The calls of this class in MT bindings (`name.input = value;`), for the inputs the contract knows: a class's checked example read
    as the call a model would write. Values it cannot read as literals (an expression) are left out and listed under 'unread'."""
    by_name = {entry['name']: entry for entry in contract_['inputs']}
    try:
        wanted = schema(contract_)['properties']['inputs']['properties']
    except SchemaError:              # a class no call can use (check_mt reads every module): no item objects to tell apart
        wanted = {}
    calls: dict = {}
    for module, port, value in _BINDING.findall(text):
        if port not in by_name:
            continue
        read = _read_value(value, by_name[port])
        call = calls.setdefault(module, {'class': contract_['class'], 'name': module, 'inputs': {}, 'unread': []})
        # a Sketch's statements ("point s0 17mm 0mm") are the MT form of what a call gives as item objects: not the call's literal
        items = (wanted.get(port) or {}).get('items') or {}
        objects = (wanted.get(port) or {}).get('type') == 'array' and (items.get('type') == 'object' or any(
            choice.get('type') == 'object' for choice in items.get('anyOf') or []))
        if read is None or (isinstance(read, list) and any(item is None for item in read)) or (objects and isinstance(read, list)
                                                                                                  and any(isinstance(item, str) for item in read)):
            call['unread'].append(port)
            continue
        call['inputs'][port] = read
    return list(calls.values())


# ---- rules between inputs: what one input needs of another (page 17, second round) ----------------------------------------
# A JSON schema says what each input may be, not that one input needs another. The classes refuse those calls only when they build
# (first runs on qwen3.8, 2026-11-27: Box "operation cut" without targets, Cylinder axisAt without axisSolid). The rules are read from the
# inputs' names and choices, so every class with the same inputs gets them; check_requires says what is wrong before anything is built.
def requires(contract_: dict) -> list[dict]:
    by_name = {entry['name']: entry for entry in contract_['inputs']}
    out = []
    operation = by_name.get('operation')
    if operation and 'targets' in by_name and operation.get('choices'):
        acting = [choice for choice in operation['choices'] if choice != 'new']
        if acting:
            out.append({'if': 'operation', 'in': acting, 'needs': 'targets',
                        'why': f'operation {" / ".join(acting)} acts on other bodies: name them in targets, or use operation new'})
    for name in by_name:
        # (only when there is no other body the point may be on: a joint's axisAt is on its own solid, and the library's joints give it
        # alone; checked against every call in the library, test_class_knowledge.NoFalseRefusals)
        others = [entry for entry in contract_['inputs'] if entry['item'] == 'Solid' and not entry['list'] and entry['name'] != f'{name[:-2]}Solid']
        if not others and name.endswith('At') and f'{name[:-2]}Solid' in by_name:
            out.append({'if': name, 'needs': f'{name[:-2]}Solid',
                        'why': f'{name} is a point on a face or an edge of {name[:-2]}Solid: give that body too, or leave {name} out'})
    out += derived_rules(contract_)
    for rule in (contract_.get('facts') or {}).get('rules') or []:     # written in the class's knowledge file
        known = {name for item in rule['items'] for name in item} | ({rule['when']['input']} if rule['when'] else set())
        if known <= set(by_name):
            out.append({**rule, 'why': rule_words(rule)})
    return out


# Rules every class with such inputs gets, with nothing written (docs/harness/19, item 3): the same for every class, from its inputs.
SIZE_WORDS = re.compile(r'^(size[XYZ]?|width|height|length|thickness|depth)$')


def derived_rules(contract_: dict) -> list[dict]:
    by_name = {entry['name']: entry for entry in contract_['inputs']}
    out = []
    if 'radius' in by_name and 'diameter' in by_name and by_name['diameter'].get('default') == 0:
        # a diameter that defaults to 0 is the other way to give the radius (Cylinder, CylinderAt); one that has a size of its own is
        # another size (BentTube: the tube's diameter and its bend radius), and both are given in the library's own models
        out.append({'kind': 'atMostOne', 'when': None, 'items': [['radius'], ['diameter']], 'derived': True})
    makes_solid = any(row['type'] == 'Solid' for row in contract_['outputs'])
    sizes = [name for name, entry in by_name.items() if makes_solid and entry['item'] == 'Length' and not entry['list'] and SIZE_WORDS.match(name)
             and entry.get('default') != 0]     # a default of 0 means 'not used' or 'worked out' (a zero the class itself offers is no mistake)
    if sizes:
        out.append({'kind': 'nonzero', 'when': None, 'items': [[name] for name in sizes], 'derived': True})
    for rule in out:
        rule['why'] = rule_words(rule)
    return out


def rule_words(rule: dict) -> str:
    names = [' or '.join(item) for item in rule['items']]
    when = ''
    if rule.get('when'):
        when = f"when {rule['when']['input']} is {' or '.join(rule['when']['equals'])}, " if rule['when'].get('equals') else f"when {rule['when']['input']} is given, "
    return when + {'needs': 'give ' + ' and '.join(names),
                   'atMostOne': 'give at most one of ' + ', '.join(names),
                   'distinct': ', '.join(names) + ' must each be a different thing',
                   'nonzero': ', '.join(names) + ' must not be zero',
                   'anyNonzero': 'not all of ' + ', '.join(names) + ' may be zero'}[rule['kind']]


def _given(value) -> bool:
    return value not in (None, [], '', {})


def _broken(rule: dict, inputs: dict, defaults: dict) -> str:
    """What breaks a written or derived rule, in a few words, or ''."""
    when = rule.get('when')
    if when:
        if when.get('equals'):           # `direction=face`: the value given, or the class's default
            if str(inputs.get(when['input'], defaults.get(when['input']))) not in when['equals']:
                return ''
        elif not _given(inputs.get(when['input'])):    # `edgeAt`: only when the call gives it
            return ''
    given = [[name for name in item if _given(inputs.get(name))] for item in rule['items']]
    kind = rule['kind']
    if kind == 'needs':
        missing = [' or '.join(item) for item, have in zip(rule['items'], given) if not have]
        return f"{', '.join(missing)} {'is' if len(missing) == 1 else 'are'} missing" if missing else ''
    if kind == 'atMostOne':
        both = [name for have in given for name in have]
        return f"{' and '.join(both)} are both given" if len(both) > 1 else ''
    if kind == 'distinct':
        seen: dict = {}
        for item in rule['items']:
            for name in item:
                values = inputs.get(name)
                for value in (values if isinstance(values, list) else [values]):
                    if isinstance(value, str) and value:
                        if value in seen and seen[value] != name:
                            return f'{seen[value]} and {name} are both {value}'
                        seen[value] = name
        return ''
    if kind == 'nonzero':
        zero = [name for item in rule['items'] for name in item if isinstance(inputs.get(name), (int, float)) and not isinstance(inputs.get(name), bool) and inputs.get(name) == 0]
        return f"{', '.join(zero)} {'is' if len(zero) == 1 else 'are'} zero" if zero else ''
    if kind == 'anyNonzero':
        values = [inputs.get(name, defaults.get(name)) for item in rule['items'] for name in item]
        return 'they are all zero' if values and all(isinstance(v, (int, float)) and v == 0 for v in values) else ''
    return ''


# ---- the words a text input takes, from the app's own catalogs (docs/harness/19, item 4) ----------------------------------------------
# A String input with no choices in its class (a material, an edge selector, a colour, a thread pitch) still takes only the words the
# kernel reads. They come from the kernel's own tables, so a new material or selector is known the moment the kernel knows it, and every
# class with such an input gets them: nothing is written per class.
HEX = re.compile(r'^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$')
MATERIAL_INPUTS = ('material', 'plateMaterial', 'gasket')            # a gasket is a material of the catalog (geometry_pipe_spec checks it there)
COLOUR_INPUTS = ('colour', 'color', 'pointColour', 'highColour')      # the point cloud's colours go through make.colour_hex as a colour does


def words_of(contract_: dict, entry: dict, root=None, call: dict | None = None) -> dict | None:
    """{'words': [...], 'many': bool, 'also': text} for a String input the kernel reads from a catalog, or None."""
    if entry['item'] != 'String' or entry.get('choices'):
        return None
    name = entry['name']
    if name == 'selector':
        try:
            from mtstudio.kernel import geometry_kernel as kernel
        except Exception:      # noqa: BLE001
            return None
        faces = 'Face' in contract_['class'].rsplit('.', 1)[-1]
        return {'words': list(kernel.FACE_SELECTORS if faces else kernel.SELECTORS), 'many': True, 'also': ''}
    if name in MATERIAL_INPUTS:
        from mtstudio.kernel import materials
        try:
            names = sorted(materials.catalog(root))
        except Exception:      # noqa: BLE001  (no catalog: no list)
            return None
        return {'words': names, 'many': False, 'also': 'a material name may end in a colour, as "Steel #5b2638"'}
    if name in COLOUR_INPUTS:
        try:
            from mtstudio.kernel import geometry_kernel  # noqa: F401  (the kernel first: its operation packages load in order)
            from mtstudio.kernel.ops import make as p6_make
        except Exception:      # noqa: BLE001
            return None
        return {'words': sorted(p6_make.COLOURS), 'many': False, 'also': 'or #rrggbb' + (', or a material name (its colour)' if name in ('colour', 'color') else '')}
    if name == 'pitch':
        return {'words': ['coarse', 'fine'], 'many': False, 'also': 'or one of the size\'s listed pitches in mm'}
    return catalog_words(contract_, entry, call)


# The other catalogs (docs/harness/20, step 3.3): thread and pipe sizes, pipe standards, shop rules, cable types, hole fits and standard
# parts, each from the kernel's own table or spec pack, chosen by the input's name and the class's family. With the call, a word list that
# hangs on another input (a pipe standard's sizes, a standard part family's sizes) is that one's; without it, all of them.
THREADED = {'IsoTappedHole', 'IsoTappedHoleSeries', 'IsoThreadedRod', 'ThreadOnFace', 'BoltStrength'}   # BoltStrength: thread_spec reads its size


def _pack_keys(pack: str) -> list:
    from mtstudio.kernel.geometry_specs import optional_pack
    return [key for key in optional_pack(pack + '.json') if not key.startswith('_')]


def catalog_words(contract_: dict, entry: dict, call: dict | None = None) -> dict | None:
    """{'words', 'many', 'also', 'fold'} for a text input that takes a catalog's words, or None. fold: matched ignoring case and spaces."""
    name, qualified = entry['name'], contract_['class']
    family, short = qualified.split('.')[1] if qualified.count('.') >= 2 else '', qualified.rsplit('.', 1)[-1]
    given = (call or {}).get('inputs') or {}
    try:
        if name == 'size' and short in THREADED:
            if short == 'ThreadOnFace' and str(given.get('form') or 'standard') != 'standard':
                return None          # trapezoidal, acme, buttress: a diameter such as Tr20 or 20
            from mtstudio.kernel import geometry_thread as threads
            words = (['auto'] if short == 'ThreadOnFace' else []) + [*threads.SIZES, *threads.INCH_SIZES, *threads.PIPE_SIZES]
            return {'words': words, 'many': False, 'fold': True, 'also': 'metric M1.6 to M64, inch such as 1/4 or #10, pipe such as G1/4, R1/4 or NPT1/4'
                    + ('; for form trapezoidal, acme or buttress a diameter such as Tr20' if short == 'ThreadOnFace' else '')}
        if name == 'size' and short == 'StandardPart':
            from mtstudio.kernel import geometry_standard_families as more
            from mtstudio.kernel import geometry_standard_parts as parts
            by_family = {'dowel pin': list(parts.DOWEL_PINS), 'ball bearing': list(parts.BEARINGS),
                         'gost 7798-70 hex bolt': list(parts.GOST_HEX), 'gost 5915-70 hex nut': list(parts.GOST_HEX), **more.family_sizes()}
            default = next((other.get('default') for other in contract_['inputs'] if other['name'] == 'family'), '')
            chosen = str(given.get('family') or default or '').strip().lower()
            words = by_family.get(chosen) or list(dict.fromkeys(word for words in by_family.values() for word in words))
            return {'words': words, 'many': False, 'fold': False, 'also': 'a dowel pin by its diameter in mm, a bearing by its number, a screw by its thread, others as listed for the family'}
        if family == 'Pipes' and name in ('size', 'branchSize') and any(other['name'] == 'standard' for other in contract_['inputs']):
            from mtstudio.kernel.geometry_specs import optional_pack
            pack = optional_pack('pipe_sizes.json')
            standard = str(given.get('standard') or '').strip()
            sizes = list((pack.get(standard) or {}).get('sizes') or {}) or list(dict.fromkeys(size for row in pack.values() if isinstance(row, dict)
                                                                                                 for size in (row.get('sizes') or {})))
            return {'words': sizes, 'many': False, 'fold': False, 'also': 'a size of the standard given' + (f' ({standard})' if standard in pack else '')}
        if family == 'Pipes' and name == 'standard' and short not in ('Port', 'PortAt'):
            return {'words': _pack_keys('pipe_sizes'), 'many': False, 'fold': False, 'also': ''}
        if name == 'rule' and family == 'SheetMetal':
            return {'words': _pack_keys('sheet_rules'), 'many': False, 'fold': False, 'also': 'or empty for none'}
        if name == 'rule' and 'Plastic' in short:
            return {'words': _pack_keys('plastic_rules'), 'many': False, 'fold': False, 'also': ''}
        if name == 'cableType':
            return {'words': _pack_keys('cable_types'), 'many': False, 'fold': False, 'also': ''}
        if name == 'cableTypes' and short == 'CableTray':      # type|how many: the type is the pack's (geometry_cable_flat)
            return {'words': _pack_keys('cable_types'), 'many': False, 'fold': False, 'head': True, 'also': 'each written type|how many, as signal 4x0.25|4'}
        if name == 'fit' and family == 'Hardware':
            return {'words': _pack_keys('hole_fits'), 'many': False, 'fold': False, 'also': ''}
        if name == 'continuities':
            from mtstudio.kernel.geometry_surface_create import CONTINUITY
            return {'words': [*CONTINUITY, 'G0', 'G3', 'G4'], 'many': False, 'fold': True, 'also': 'one per boundary curve (G0 is C0; G3 and G4 not with the coons method)'}
        return _more_words(contract_, entry, given, family, short)
    except Exception:      # noqa: BLE001  (a table that cannot be read gives no list)
        return None
    return None


# Catalogs found 2026-12-21 (KNOWLEDGE_COVERAGE.md): each list is the kernel's own, read where the kernel reads it, so the words never drift.
LETTERS = re.compile(r'^[xyz]{1,3}$')        # symmetry, axes: some of x, y and z in any order


def _more_words(contract_: dict, entry: dict, given: dict, family: str, short: str) -> dict | None:
    name = entry['name']
    if name == 'size' and short == 'ORingGroove':
        from mtstudio.kernel.geometry_standard_families import O_RINGS
        return {'words': list(O_RINGS), 'many': False, 'fold': False, 'also': 'the ISO 3601 (AS568) number, as 016 or 114'}
    if name == 'size' and short == 'HoseAssembly':
        from mtstudio.kernel.geometry_specs import optional_pack
        pack = optional_pack('hose_sizes.json')
        hose = str(given.get('hoseType') or next((o.get('default') for o in contract_['inputs'] if o['name'] == 'hoseType'), '') or '').strip()
        sizes = list((pack.get(hose) or {}).get('sizes') or {}) or list(dict.fromkeys(size for row in pack.values() if isinstance(row, dict) for size in row.get('sizes') or {}))
        return {'words': sizes, 'many': False, 'fold': False, 'also': f'a size of the hose type ({hose})' if hose in pack else 'a size of the hose type'}
    if name == 'bendTable':
        from mtstudio.kernel import geometry_bend_table as bends
        from mtstudio.kernel.geometry_specs import SPECS, USER_SPECS
        names = sorted({path.stem for folder in (USER_SPECS / bends.FOLDER, SPECS / bends.FOLDER) if folder.is_dir()
                        for path in folder.iterdir() if path.suffix.lower() in bends.KINDS})
        return {'words': names, 'many': False, 'fold': False, 'accept': r'.*\.(csv|xlsx|xls)$',
                'also': 'a table of Specs/bend_tables by its name, or a path to a .csv, .xlsx or .xls file'}
    if name == 'corners' and family == 'Weldments':
        from mtstudio.kernel.geometry_frame import CORNERS
        return {'words': list(CORNERS), 'many': False, 'fold': True, 'also': 'one per corner in path order; an empty entry takes corner'}
    if name == 'constraints' and short == 'AutoPlane':
        from mtstudio.kernel.geometry_auto_construct import CONSTRAINTS
        return {'words': list(CONSTRAINTS), 'many': False, 'fold': True, 'also': 'one per pick; the rest are auto'}
    if name in ('fromEntities', 'toEntities'):
        from mtstudio.kernel.geometry_mechanism import ENTITIES
        return {'words': list(ENTITIES), 'many': False, 'fold': True, 'also': 'one per mate'}
    if name == 'direction' and short == 'IsoCurve':
        return {'words': ['u', 'v'], 'many': False, 'fold': True, 'also': ''}
    if name == 'drawDirection':
        return {'words': ['none', '+x', '-x', '+y', '-y', '+z', '-z'], 'many': False, 'fold': True, 'also': 'the way a mould tool comes off'}
    if name in ('symmetry', 'axes') and short in ('TopologyOptimise', 'AlignSolid'):
        words = (['none'] if name == 'symmetry' else []) + ['x', 'y', 'z', 'xy', 'xz', 'yz', 'xyz']
        return {'words': words, 'many': False, 'fold': True, 'letters': True, 'also': 'some of x, y and z in any order'}
    if entry.get('spec'):         # domain specNames("pack") in the class: the names of that spec pack
        pack = entry['spec']
        words = _pack_keys(pack)
        if not words:
            return None
        return {'words': words, 'many': False, 'fold': pack in ('hole_sizes', 'frame_profiles'),   # the kernel matches these ignoring case
                'also': f'a name of the {pack} spec pack (Specs/{pack}.json; a shop adds its own in User Library/Specs)'}
    return None


def _fold(text: str) -> str:
    return re.sub(r'\s+', '', str(text)).upper()


def check_words(call: dict, contract_: dict, root=None) -> list[str]:
    """A text input given a word its catalog does not have, in words with the words it takes."""
    problems = []
    for entry in contract_['inputs']:
        value = ((call or {}).get('inputs') or {}).get(entry['name'])
        if isinstance(value, list) and value and all(isinstance(item, str) for item in value):
            value = [item for item in value if item.strip()]          # a list of words (continuities): each is checked
        elif not isinstance(value, str) or not value.strip():
            continue
        if not value:
            continue
        known = words_of(contract_, entry, root, call)
        if not known:
            continue
        words = set(known['words'])
        if isinstance(value, list):
            parts = [item.strip() for item in value]
            if known.get('head'):          # type|how many: only the type is a word
                parts = [item.partition('|')[0].strip() for item in parts]
        else:
            parts = [part.strip() for part in value.split(',')] if known['many'] else [value.strip()]
        if known.get('fold'):
            words = {_fold(word) for word in words}
            parts = [_fold(part) for part in parts]
        bad = []
        for part in parts:
            if part in words or (entry['name'] == 'pitch' and re.fullmatch(r'\d+(\.\d+)?\s*(mm)?', part)):
                continue
            if known.get('accept') and re.fullmatch(known['accept'], part, re.I):
                continue
            if known.get('letters') and (LETTERS.fullmatch(part.lower()) or part.lower() == 'none'):
                continue
            if entry['name'] in COLOUR_INPUTS and (HEX.match(part) or part.lower() in words):
                continue
            if entry['name'] in (*MATERIAL_INPUTS, 'colour', 'color'):
                from mtstudio.kernel import materials
                base = materials.split_finish(part)[0] if hasattr(materials, 'split_finish') else part
                try:
                    if base in materials.catalog(root):
                        continue
                except Exception:      # noqa: BLE001
                    continue
            bad.append(part)
        if bad:
            shown = ', '.join(known['words'][:24]) + (' ...' if len(known['words']) > 24 else '')
            problems.append(f'{entry["name"]} {", ".join(map(repr, bad))} is not a word it takes: {shown}' + (f' ({known["also"]})' if known['also'] else '')
                            + ('; several may be joined with commas' if known['many'] else ''))
    return problems


# ---- a call against the part it acts on (docs/harness/19, item 3): the same for every class ------------------------------------------
OFF_BODY = 0.25         # a point further outside the body than a quarter of its size (and 5 mm) is not on it
TOO_BIG = 50.0          # a length over 50 times the part's size (and over 1 m) is a slip of units or digits


def sense(call: dict, contract_: dict, boxes: dict) -> list[str]:
    """What cannot be right in a call given where the bodies are. `boxes`: {solid name: [x0, y0, z0, x1, y1, z1] in mm}. A point input
    (a Point, or x, y and z lengths) far off the body the call acts on, and a length far beyond the part's size, are said; nothing is
    built. Every class with such inputs gets it: nothing is written per class."""
    inputs = (call or {}).get('inputs') or {}
    by_name = {entry['name']: entry for entry in contract_['inputs']}
    body = None
    for entry in contract_['inputs']:          # the body the call acts on: its first Solid input that is given
        if entry['item'] == 'Solid':
            value = inputs.get(entry['name'])
            value = value[0] if isinstance(value, list) and value else value
            if isinstance(value, str) and value in boxes:
                body = value
                break
    problems = []
    if body:
        box = boxes[body]
        size = max(box[3] - box[0], box[4] - box[1], box[5] - box[2], 1e-9)
        slack = max(5.0, OFF_BODY * size)
        points = [(name, value) for name, value in inputs.items() if by_name.get(name, {}).get('item') == 'Point'
                  for value in (value if isinstance(value, list) else [value]) if isinstance(value, dict) and set(value) >= {'x', 'y', 'z'}]
        if all(axis in by_name and by_name[axis]['item'] == 'Length' for axis in 'xyz') and any(axis in inputs for axis in 'xyz'):
            points.append(('x, y, z', {axis: inputs.get(axis, by_name[axis].get('default') or 0) for axis in 'xyz'}))
        for name, point in points:
            out = [max(box[n] - float(point[axis]), float(point[axis]) - box[n + 3], 0.0) for n, axis in enumerate('xyz')]
            if max(out) > slack:
                problems.append(f'{name} ({", ".join(f"{float(point[a]):g}" for a in "xyz")}) is {max(out):g} mm off {body}, which is at '
                                f'x {box[0]:g} to {box[3]:g}, y {box[1]:g} to {box[4]:g}, z {box[2]:g} to {box[5]:g}')
    if boxes:
        part = max(max(box[3] - box[0], box[4] - box[1], box[5] - box[2]) for box in boxes.values())
        for name, value in inputs.items():
            entry = by_name.get(name)
            if entry and entry['item'] == 'Length' and isinstance(value, (int, float)) and not isinstance(value, bool):
                if abs(value) > max(1000.0, TOO_BIG * part):
                    problems.append(f'{name} is {value:g} mm, far beyond the part (its largest size is {part:g} mm): a slip of units or digits?')
    return problems


def check_requires(call: dict, contract_: dict) -> list[str]:
    """The call against its class's input rules and its structured inputs' own rules, in words (empty when it is fine)."""
    inputs = (call or {}).get('inputs') or {}
    problems = []
    defaults = {entry['name']: entry.get('default') for entry in contract_['inputs']}
    for rule in contract_.get('requires') or []:
        if 'kind' in rule:
            broken = _broken(rule, inputs, defaults)
            if broken:
                problems.append(f'{broken}: {rule["why"]}')
            continue
        value = inputs.get(rule['if'])
        on = _given(value) and (value in rule['in'] if 'in' in rule else True)
        if on and not _given(inputs.get(rule['needs'])):
            problems.append(f'{rule["needs"]} is missing: {rule["why"]}')
    for (owner, name), special in STRUCTURED.items():
        if owner == contract_['class'] and isinstance(inputs.get(name), list):
            problems.extend(special['check'](inputs[name]))
    return problems + check_own(call, contract_) + check_words(call, contract_, contract_.get('root'))


# ---- structured inputs: a text input with its own small language, given as objects the harness writes as text ------------
# The Sketch class takes statements in its sketch language ("circle c1 C 16mm"). A string schema says nothing about that language, and
# the model made up its own (first runs: 3 of 23 parts stopped on it). The statements a profile needs are offered as objects instead.
SKETCH_NAME = r'^[A-Za-z][A-Za-z0-9_]{0,20}$'
_POINT_REF = {'type': 'string', 'pattern': r'^[A-Za-z][A-Za-z0-9_.]{0,30}$', 'description': 'a point named before (O is the origin)'}
_EDGE_REF = {'type': 'string', 'pattern': r'^[A-Za-z][A-Za-z0-9_.]{0,30}$', 'description': 'a line, arc or circle named before'}
_MM = {'type': 'number', 'description': 'mm'}
_POSITIVE = {'type': 'number', 'minimum': 0, 'description': 'mm, above zero'}
_NAME = {'type': 'string', 'pattern': SKETCH_NAME}


def _item(kind: str, fields: dict, required: list, description: str) -> dict:
    return {'type': 'object', 'additionalProperties': False, 'description': description, 'required': ['kind', *required],
            'properties': {'kind': {'const': kind}, **fields}}


# The menu is made from the sketch language's one grammar (mtstudio/kernel/sketch_grammar.py), not written here: each form marked
# `menu` is an item, the forms in group 'rule' and 'dim' are the one rule item and the one dim item. Until 2026-12-05 this list was
# written by hand and had 11 of the language's statements (no spline: page 21's chess pieces drew their curves as slots).
from mtstudio.kernel import sketch_grammar as _grammar

_TYPE_SCHEMA = {
    'new': _NAME, 'point': _POINT_REF, 'edge': _EDGE_REF, 'length': _MM, 'number': {'type': 'number'}, 'int': {'type': 'integer'},
    'angle': {'type': 'number', 'description': 'degrees'}, 'text': {'type': 'string'}, 'any': {'type': 'string'},
}


def _field_schema(slot) -> dict:
    if slot.kind == 'flag':
        return {'type': 'boolean'}
    base = {'enum': slot.type.split('|')} if '|' in slot.type else _TYPE_SCHEMA[slot.type]
    return {'type': 'array', 'minItems': slot.many, 'items': base} if slot.many else base


def _menu_fields(form) -> tuple[dict, list]:
    """The JSON fields of a form (its values, flags and optional words with a value), and which are required."""
    fields, required = {}, []
    for slot in form.slots:
        if slot.kind in ('value', 'flag'):
            fields[slot.name] = _field_schema(slot)
            if not slot.optional:
                required.append(slot.name)
        elif slot.kind == 'keyed':
            fields[slot.name] = _field_schema(slot.inner[1])
    for name, (type_, _) in form.after.items():
        fields[name] = _TYPE_SCHEMA[type_]
    return fields, required


MENU_FORMS = {form.menu: form for form in _grammar.FORMS if form.menu}


def _group_arity(group: str) -> dict:
    """{word: (least, most)} names a rule or dim of the group takes (its values, not the dim's value)."""
    out: dict = {}
    for form in _grammar.FORMS:
        if form.group != group:
            continue
        slots = [slot for slot in form.slots if slot.kind == 'value' and slot.name != 'value']
        word = form.pattern.split()[1] if group == 'dim' else form.head
        count = min(len(slots) + (1 if any(slot.many for slot in slots) else 0), 3)     # the rule item has three names: a, b, line
        low, high = out.get(word, (len(slots), count))
        out[word] = (min(low, len(slots)), max(high, min(count, 3)))
    return out


SKETCH_RULES = _group_arity('rule')
SKETCH_DIMS = _group_arity('dim')
_DIM_UNITS = {form.pattern.split()[1]: next(slot.type for slot in form.slots if slot.name == 'value')
              for form in _grammar.FORMS if form.group == 'dim'}
SKETCH_NOT_OFFERED = _grammar.NOT_OFFERED


def _rule_words(group: str) -> str:
    return '; '.join(f'{form.pattern.split(" ", 1)[1] if group == "dim" else form.pattern} ({form.meaning})'
                     for form in _grammar.FORMS if form.group == group)


SKETCH_ITEMS = [
    *(_item(kind, *_menu_fields(form), form.meaning) for kind, form in MENU_FORMS.items()),
    _item('lug', {'name': _NAME, 'u1': _MM, 'v1': _MM, 'u2': _MM, 'v2': _MM, 'cu': _MM, 'cv': _MM, 'radius': _POSITIVE},
          ['name', 'u1', 'v1', 'u2', 'v2', 'cu', 'cv', 'radius'],
          'a closed lug outline: a straight base from (u1, v1) to (u2, v2), two straight sides and a round end of radius about (cu, cv), '
          'the sides tangent to it; the harness works out the tangent points'),       # a harness shape, written as plain statements
    _item('rule', {'rule': {'enum': list(SKETCH_RULES)}, 'a': _EDGE_REF, 'b': _EDGE_REF, 'line': _EDGE_REF}, ['rule', 'a'],
          'a relation, its names in order as a, b, line: ' + _rule_words('rule')),
    _item('dim', {'measure': {'enum': list(SKETCH_DIMS)}, 'a': _EDGE_REF, 'b': _EDGE_REF, 'value': {'type': 'number'}}, ['measure', 'a', 'value'],
          'a size the solver holds (mm; angles in degrees), its names as a, b: ' + _rule_words('dim')),
]
SKETCH_SCHEMA = {'type': 'array', 'minItems': 1, 'items': {'anyOf': SKETCH_ITEMS},
                 'description': 'the sketch, item by item; u, v are mm on the plane: XY u=x v=y, XZ u=x v=z, YZ u=y v=z'}


def _card_entry(item: dict) -> str:
    kind = item['properties']['kind']['const']
    fields = [name + (':[...]' if spec.get('type') == 'array' else '') for name, spec in item['properties'].items() if name != 'kind']
    note = {'axis': ' (the Revolve axis, not outline)', 'offset': ' (copies name.e1 ...)', 'rule': f' ({", ".join(SKETCH_RULES)})',
            'dim': f' ({", ".join(SKETCH_DIMS)}; mm, angles in degrees)'}.get(kind, '')
    return f'{kind}{{{",".join(fields)}}}{note}'


SKETCH_CARD = ', '.join(_card_entry(item) for item in SKETCH_ITEMS)


def _mm(value) -> str:
    return f'{float(value):g}mm'


ORIGIN_WORDS = ('origin', 'Origin', 'ORIGIN')     # the sketch language calls its origin O; the model often says origin


def _token(slot, value) -> str:
    if isinstance(value, list):
        return ' '.join(_token(slot, one) for one in value)
    if slot.type == 'length':
        return _mm(value)
    if slot.type in ('angle', 'number'):
        return f'{float(value):g}'
    if slot.type == 'int':
        return str(int(value))
    return str(value)


def _write_form(form, item: dict) -> list[str]:
    words = [form.head]
    for slot in form.slots:
        if slot.kind == 'word':
            words.append(slot.word)
        elif slot.kind == 'flag':
            if item.get(slot.name):
                words.append(slot.word)
        elif slot.kind == 'keyed':
            if item.get(slot.name) not in (None, ''):
                words += [slot.word, _token(slot.inner[1], item[slot.name])]
        elif slot.kind == 'value':
            if item.get(slot.name) in (None, '', []):
                if not slot.optional:
                    raise SchemaError(f'{form.head} {item.get("name", "")}: {slot.name} is missing; write {form.pattern}')
                continue
            words.append(_token(slot, item[slot.name]))
    out = [' '.join(words)]
    for name, (_, text) in form.after.items():
        if item.get(name) not in (None, ''):
            out.append(text.format(**{**item, name: _mm(item[name])}))
    return out


def write_sketch_item(item: dict) -> str | list[str]:
    item = {key: ('O' if value in ORIGIN_WORDS and key != 'name' else [('O' if one in ORIGIN_WORDS else one) for one in value]
                  if isinstance(value, list) else value) for key, value in item.items()}
    kind = item['kind']
    if kind == 'lug':
        return write_lug(item)
    if kind in ('rule', 'dim'):
        word = item['rule' if kind == 'rule' else 'measure']
        table = SKETCH_RULES if kind == 'rule' else SKETCH_DIMS
        names = [item[key] for key in (('a', 'b', 'line') if kind == 'rule' else ('a', 'b')) if item.get(key)]
        if word not in table:
            raise SchemaError(f'{kind} {word} is not one of {", ".join(table)}')
        low, high = table[word]
        if not low <= len(names) <= high:
            raise SchemaError(f'{kind} {word} takes {low}{"" if low == high else f" or {high}"} names, not {len(names)}: '
                              + '; '.join(form.pattern for form in _grammar.FORMS if form.group == kind
                                          and (form.head if kind == 'rule' else form.pattern.split()[1]) == word))
        if kind == 'rule':
            return f'{word} ' + ' '.join(names)
        value = float(item['value'])
        return f'dim {word} ' + ' '.join(names) + ' ' + (f'{value:g}' if _DIM_UNITS.get(word) == 'angle' else _mm(value))
    form = MENU_FORMS.get(kind)
    if form is None:
        raise SchemaError(f'A sketch item of kind {kind} cannot be written')
    written = _write_form(form, item)
    return written[0] if len(written) == 1 else written


LUG_PARTS = ('A', 'B', 'C', 'T1', 'T2', 'Base', 'Side1', 'Side2', 'End')


def lug_points(item: dict) -> dict:
    """The lug's corners: A and B the base ends, C the centre of the round end, T1 and T2 where the sides touch it (from A and from B),
    and whether the end arc from T2 to T1 runs clockwise. Each side is tangent: of the two tangent points from a base end, the one away
    from the other end (the outside of the lug)."""
    a, b, c, r = (float(item['u1']), float(item['v1'])), (float(item['u2']), float(item['v2'])), (float(item['cu']), float(item['cv'])), float(item['radius'])

    def tangent(point, other):
        dx, dy = point[0] - c[0], point[1] - c[1]
        d = math.hypot(dx, dy)
        if d <= r + 1e-6:
            raise SchemaError(f'lug {item["name"]}: the base end ({point[0]:g}, {point[1]:g}) is inside the round end; the radius must be '
                              f'less than its distance to the centre ({d:g} mm)')
        theta, alpha = math.atan2(dy, dx), math.acos(r / d)
        options = [(c[0] + r * math.cos(theta + way * alpha), c[1] + r * math.sin(theta + way * alpha)) for way in (1, -1)]
        return max(options, key=lambda q: math.hypot(q[0] - other[0], q[1] - other[1]))
    t1, t2 = tangent(a, b), tangent(b, a)
    middle = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    away = math.atan2(c[1] - middle[1], c[0] - middle[0])        # the tip of the round end, away from the base
    start, end = math.atan2(t2[1] - c[1], t2[0] - c[0]), math.atan2(t1[1] - c[1], t1[0] - c[0])
    sweep, tip = (end - start) % (2 * math.pi), (away - start) % (2 * math.pi)
    return {'A': a, 'B': b, 'C': c, 'T1': t1, 'T2': t2, 'cw': not tip <= sweep}


def write_lug(item: dict) -> list[str]:
    """A lug as plain sketch statements, every point fixed where it is worked out: the solver has nothing left to move."""
    name, points = item['name'], lug_points(item)
    lines = [f'point {name}{key} {_mm(round(points[key][0], 4))} {_mm(round(points[key][1], 4))} fixed' for key in ('A', 'B', 'C', 'T1', 'T2')]
    return [*lines, f'line {name}Base {name}A {name}B', f'line {name}Side2 {name}B {name}T2',
            f'arc {name}End {name}C {name}T2 {name}T1' + (' cw' if points['cw'] else ''), f'line {name}Side1 {name}T1 {name}A']


def _refs(item: dict) -> list[tuple[str, str]]:
    """(field, name) for every name the item uses, read from its form's point and edge fields (rule and dim: a, b, line)."""
    if item.get('kind') in ('rule', 'dim'):
        return [(key, item[key]) for key in ('a', 'b', 'line') if isinstance(item.get(key), str)]
    form = MENU_FORMS.get(item.get('kind'))
    out = []
    for slot in (form.slots if form else []):
        if slot.kind == 'value' and slot.type in ('point', 'edge'):
            value = item.get(slot.name)
            out += [(slot.name, one) for one in (value if isinstance(value, list) else [value]) if isinstance(one, str)]
    return out


def _parts(item: dict) -> list[str]:
    if item.get('kind') == 'lug':
        return []
    form = MENU_FORMS.get(item.get('kind'))
    parts = form.parts if form else ()
    return list(parts(item) if callable(parts) else parts)


def check_sketch(items: list) -> list[str]:
    """Every name a sketch item uses was named by an item before it, and no name is used twice; then the arcs and the outline."""
    known, problems = {'O', 'H', 'V', *ORIGIN_WORDS}, []
    for number, item in enumerate(items, 1):
        if not isinstance(item, dict):
            continue
        for field, used in _refs(item):
            if used not in known:
                problems.append(f'sketch item {number} ({item.get("kind")}) {"goes through" if field == "through" else "uses"} {used}, '
                                'which no item before it names')
        name = item.get('name')
        if isinstance(name, str):
            if name in known:
                problems.append(f'sketch item {number} names {name} again: every name once')
            known.add(name)
            if item.get('kind') == 'lug':
                known.update(f'{name}{part}' for part in LUG_PARTS)
            known.update(f'{name}.{part}' for part in _parts(item))
    # the names and the outline's ends first (with hints for models); with the names right, the kernel judges the rest
    return (problems + check_outline(items) + (kernel_problems(items) if not problems else []))[:6]


def kernel_problems(items: list, solve: bool = True) -> list[str]:
    """The sketch judged by the kernel itself, before the build: the items written as statements, read by the sketch parser (its grammar
    and its checks) and, with `solve`, solved. Its first refusal comes back said against the item that wrote the statement, so the
    harness keeps no geometry rules of its own (docs/sketching/AUTOCAD_SKETCH_COMPARISON_2026-12-05.md, "One grammar, not a second menu")."""
    from mtstudio.kernel import sketch as kernel_sketch
    statements, owner = [], []
    for number, item in enumerate(items, 1):
        if not isinstance(item, dict):
            continue
        try:
            written = write_sketch_item(item)
        except (SchemaError, KeyError, TypeError, ValueError) as error:
            return [f'sketch item {number} ({item.get("kind")}): {error}']
        for text in (written if isinstance(written, list) else [written]):
            statements.append(text)
            owner.append((number, item.get('kind')))
    if not statements:
        return []
    try:
        parsed = kernel_sketch.parse(statements)
        solved = kernel_sketch.solve(parsed, []) if solve else {'solved': True}
        if not solved.get('solved', True):
            said = 'the sketch constraints cannot all be met' + kernel_sketch._unmet(parsed, solved, [], ())
            failed = [text for text in solved.get('failed') or [] if text in statements]
            if failed:
                number, kind = owner[statements.index(failed[0])]
                return [f'sketch item {number} ({kind}): {said}']
            return [said]
    except kernel_sketch.SketchError as error:
        said = str(error)
        found = re.match(r'Sketch statement (\d+) \("[^"]*"\): (.*)', said, re.S)
        if found and 0 < int(found.group(1)) <= len(owner):
            number, kind = owner[int(found.group(1)) - 1]
            return [f'sketch item {number} ({kind}): {found.group(2)}']
        return [said]
    except Exception as error:      # noqa: BLE001  (the kernel failing on its own: said, not raised)
        return [f'the sketch could not be read: {error}']
    return []


def check_arcs(items: list) -> list[str]:
    """An arc that cannot be drawn, said before the build (page 21, the spline rerun: the pawn's and king's head arcs centred on their own
    end, the queen's dome arc with a radius its fixed points did not allow). The kernel's parser decides it now (sketch._fixed_arcs and
    its arc statement); this reads its answer without solving."""
    return [problem for problem in kernel_problems(items, solve=False) if ' arc ' in f' {problem} ' or 'centred' in problem]


def check_outline(items: list) -> list[str]:
    """The outline the lines and arcs draw is closed: every point they end on is the end of two of them, and none starts and ends on
    the same point (second round: 6 of 23 parts stopped on outlines that did not make a profile, the most often full circles with
    tangent lines between them, which end on the circles and close nothing, and an arc from a point to itself)."""
    ends, problems = {}, []
    for number, item in enumerate(items, 1):
        if not isinstance(item, dict) or item.get('kind') not in ('line', 'arc', 'arc3', 'conic', 'spline', 'bspline'):
            continue
        listed = {'spline': 'through', 'bspline': 'control'}.get(item.get('kind'))
        through = item.get(listed) if listed and isinstance(item.get(listed), list) else None
        if listed and not through:
            continue
        start, end = (('O' if value in ORIGIN_WORDS else value) for value in
                      ((through[0], through[-1]) if through else (item.get('from'), item.get('to'))))
        if isinstance(start, str) and start == end:
            problems.append(f'sketch item {number} ({item["kind"]} {item.get("name")}) starts and ends on {start}: it has no length; '
                            f'a full round is a circle')
        for point in (start, end):
            if isinstance(point, str) and '.' not in point:       # a rectangle's or slot's own corners close by themselves
                ends[point] = ends.get(point, 0) + 1
    loose = [point for point, count in ends.items() if count == 1]
    thin = [item.get('name') for item in items if isinstance(item, dict) and item.get('kind') == 'slot'
            and isinstance(item.get('width'), (int, float)) and item['width'] <= 0.5]
    if thin:
        # page 21: every turned chess piece drew its "one smooth curve" as slots 0 to 0.1 mm wide between the points, with no spline
        # item to use, and its outline was left open there
        problems.append(f'{", ".join(map(str, thin[:3]))}: a slot this thin is not a curve; a smooth curve through points is ONE spline item, '
                        '{"kind": "spline", "name": ..., "through": [the points in order]}, its ends joined to the lines before and after')
    if loose:
        problems.append(f'the outline is open at {", ".join(loose[:4])}: each corner of an outline is the end of exactly two lines, arcs or spline ends. '
                        'A line that ends on a circle does not close it: round two centres, draw an arc about each centre between the two '
                        'tangent points instead of the circle')
    return problems


STRUCTURED = {('Geometry.Sketches.Sketch', 'entities'): {
    'schema': SKETCH_SCHEMA, 'write': write_sketch_item, 'check': check_sketch,
    'card': 'sketch items, not text: ' + SKETCH_CARD + '; '
            'u, v in mm on the plane (XY u=x v=y, XZ u=x v=z, YZ u=y v=z); '
            'name each point before a line or arc uses it; a closed outline makes the profile: every corner point ends two lines or arcs. '
            'Example, an arm round two centres (R16 about the origin, R9 about 38, 0): point k{u 38, v 0, fixed}; points a{0, 16}, '
            'b{38, 9}, c{38, -9}, d{0, -16}; line top{a, b}; arc e1{centre k, from b, to c, cw, radius 9}; line bottom{c, d}; '
            'arc e2{centre O, from d, to a, cw, radius 16}; tangent{top, e1}, tangent{top, e2}, tangent{bottom, e1}, tangent{bottom, e2}. '
            'Holes inside it are circles of their own. A slot (two round ends) is ONE slot item and a lug or tab with one round end is '
            'ONE lug item: draw neither with tangents. Example, a lug 40 wide on the base with an R20 end 45 up: '
            'lug{name g, u1 -20, v1 0, u2 20, v2 0, cu 0, cv 45, radius 20}.'}}


# ---- what a call must do: the step's own test, and the errors the class is known for -------------------------------------
REMOVES = re.compile(r'Difference|Cut|Hole|Pocket|Slot|Drill|Counterbore|Countersink|Vent|Louver|Lance|Rip|Shell|Subtract', re.I)
ADDS = re.compile(r'Union|Boss|Flange|Rib|Gusset|Hem|Jog|Tab|Weld|Extrude|Revolve|Sweep|Loft|Pattern|Mirror', re.I)
SHAPES = re.compile(r'Fillet|Chamfer|Round', re.I)
MOVES = re.compile(r'Translate|Rotate|Move|Transform', re.I)
HOLES = re.compile(r'Hole|Drill|Counterbore|Countersink', re.I)


def rules(contract_: dict) -> dict:
    """What a call of the class must change, as checks a step's test reads (volume down / up / same / changes / positive; bodies one /
    same; holes more), and the errors it is known for with what to do. Made from the class's own name, inputs and outputs."""
    short = contract_['class'].rsplit('.', 1)[-1]
    solid_in = any(entry['item'] == 'Solid' and entry['required'] and not entry['list'] for entry in contract_['inputs'])
    solid_out = any(row['type'] == 'Solid' for row in contract_['outputs'])
    effects: dict = {}
    if solid_out and not solid_in:
        effects = {'volume': 'positive', 'bodies': 'one'}
    elif solid_out:
        if HOLES.search(short):
            effects = {'volume': 'down', 'bodies': 'same', 'holes': 'more'}
        elif REMOVES.search(short):
            effects = {'volume': 'down', 'bodies': 'same'}
        elif SHAPES.search(short):
            effects = {'volume': 'changes', 'bodies': 'same'}
        elif MOVES.search(short):
            effects = {'volume': 'same', 'bodies': 'same'}
        elif ADDS.search(short):
            effects = {'volume': 'up', 'bodies': 'one'}
        else:
            effects = {'volume': 'any', 'bodies': 'any'}
    from mtstudio.harness.part_spec import KERNEL_HINTS
    errors = [{'when': pattern.pattern, 'do': hint} for pattern, hint in KERNEL_HINTS
              if (effects.get('volume') == 'down' and 'cut' in hint) or (effects.get('volume') == 'up' and 'touch' in hint)
              or ('Sketch' in short and 'outline' in hint) or ('Sheet' in contract_['class'] and 'sheet' in hint)]
    return {'class': contract_['class'], 'effects': effects, 'errors': errors}


def check_effects(effects: dict, before: dict | None, after: dict) -> list[str]:
    """A step's result against its class's effects: before and after are {'volume_mm3', 'bodies', 'holes'} (before None for the first)."""
    problems = []
    volume, bodies = after.get('volume_mm3') or 0.0, after.get('bodies') or 0
    old = (before or {}).get('volume_mm3') or 0.0
    tiny = max(1e-6 * max(abs(volume), abs(old)), 1e-3)
    want = effects.get('volume')
    if want == 'positive' and volume <= tiny:
        problems.append('it made no solid')
    elif want == 'down' and not volume < old - tiny:
        problems.append('it should remove material, and the volume did not go down')
    elif want == 'up' and not volume > old + tiny:
        problems.append('it should add material, and the volume did not go up')
    elif want == 'changes' and abs(volume - old) <= tiny:
        problems.append('it changed nothing')
    elif want == 'same' and abs(volume - old) > max(1e-4 * abs(old), 1e-2):
        problems.append('it should only move the part, and the volume changed')
    if effects.get('bodies') == 'one' and bodies != 1:
        problems.append(f'the part is {bodies} separate solids, not one')
    elif effects.get('bodies') == 'same' and before is not None and bodies > (before.get('bodies') or 1):
        problems.append(f'it split the part into {bodies} pieces')
    if effects.get('holes') == 'more' and before is not None and len(after.get('holes') or []) <= len(before.get('holes') or []):
        problems.append('it should make a hole, and no new hole is there')
    return problems


def consumers(mt_type: str, root, limit: int = 0) -> list[str]:
    """The classes with an input that takes `mt_type` (or a list of it): what can use an output next (page 17, section 2b; the reverse
    of the knowledge graph's producers)."""
    out = []
    for name in class_files(root):
        try:
            contract_ = contract(name, root)
        except Exception:   # noqa: BLE001  (a class whose file does not read is not offered)
            continue
        if contract_['expressible'] and any(entry['item'] == mt_type for entry in contract_['inputs']):
            out.append(name)
            if limit and len(out) >= limit:
                break
    return out


# ---- MT text checked by the same rules (docs/harness/19): the Chat's change and the helper's example go through what a step goes through
_MODULE_LINE = re.compile(r'^\s*module\s+([A-Za-z_][\w.]*)\s+([A-Za-z_]\w*)\s*;', re.M)


def check_mt(text: str, root) -> list[str]:
    """What is wrong in MT text, module by module, before it is built: a class the library does not have, an input the class does not
    have, a value out of range or not in its choices, and the class's rules and word lists. Values written as expressions count as given
    and are not checked. Checked against every call in the library's own models (none is refused: test_class_knowledge)."""
    problems = []
    text = text or ''
    found = list(_MODULE_LINE.finditer(text))
    calls: dict = {}          # each module's call, for the rules between modules (a profile and its plane)
    for index, match in enumerate(found):
        kind, name = match.group(1), match.group(2)
        # its bindings: up to the next module of the same name (a module declared in each branch of an if is one module per branch)
        end = next((later.start() for later in found[index + 1:] if later.group(2) == name), len(text))
        part = text[match.start():end]
        try:
            contract_ = contract(kind, root)
        except SchemaError as error:
            if not _anywhere(kind, root):      # a project's own class (User Library) is a class too: only no class at all is said
                problems.append(f'{name}: {error}')
            continue
        except Exception:      # noqa: BLE001  (a class the contract does not read: the build says)
            continue
        own = '\n'.join(line for line in part.splitlines() if re.match(rf'\s*{re.escape(name)}\.', line))
        inputs = {entry['name']: entry for entry in contract_['inputs']}
        for port in dict.fromkeys(input_now(contract_['class'], written) for written in re.findall(rf'(?<![\w.]){re.escape(name)}\.([A-Za-z_]\w*)\s*=', own)):
            if port not in inputs:
                from mtstudio.language import mt_place   # placeDx ... placeAngle on a module that makes a solid (audit AS-014)
                if mt_place.is_place_port(port):
                    if not mt_place.placeable(contract_):
                        problems.append(mt_place.refusal(name, contract_['class'], port))
                    continue
                problems.append(f'{name}: {contract_["class"].rsplit(".", 1)[-1]} has no input {port}; it has {", ".join(inputs)}')
        for call in calls_from_mt(own, contract_):
            if call['name'] != name:
                continue
            for port in call['unread']:
                call['inputs'].setdefault(port, {'expression': True})
            for port, value in call['inputs'].items():
                entry = inputs[port]
                if isinstance(value, (int, float)) and not isinstance(value, bool) and entry.get('range') and not entry['list']:
                    low, high = entry['range']
                    if not low <= value <= high:
                        problems.append(f'{name}.{port} is {value:g}, outside {low:g} to {high:g}{" " + entry["unit"] if entry.get("unit") else ""}')
                if isinstance(value, str) and entry.get('choices') and entry['kind'] == 'value' and value not in entry['choices']:
                    problems.append(f'{name}.{port} is {value!r}; it takes {", ".join(entry["choices"])}')
            problems += [f'{name}: {problem}' for problem in check_requires(call, contract_)]
            calls[name] = (contract_, call)
    return problems + profile_plane_problems(calls)


# ---- the class's own checks, said before the build (sketch-outline rules, docs/harness/20) --------------------------------------------
# A class file's `check` lines stop the build with "MT compute check failed: <the check>" and not the values (RoundedRectangleProfile's
# `check 2 * inputs.cornerRadius < inputs.width;` was 14 of the step agent's misses). The ones that compare scalar inputs are checked
# here first, with the values, so the step agent hears which and why. Read from the class file each time (cached by its hash), so a
# contract held on disk from before still gets them.
_OWN_CHECK = re.compile(r'^\s*check\s+([^;"]+?)\s*(?:,\s*"(?:\\.|[^"\\])*"\s*)?;', re.M)      # without its message: check a > b, "why";
_own_checks: dict = {}
_CHECK_NODES = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.Compare, ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.UnaryOp,
                ast.USub, ast.Constant, ast.Name, ast.Load, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq)
SCALAR = ('Length', 'Angle', 'Real', 'Ratio', 'Integer')


def own_checks(contract_: dict) -> list[dict]:
    """[{'source', 'code', 'names'}]: the class's `check` lines that compare its scalar inputs and numbers, ready to evaluate."""
    key = (contract_['class'], contract_.get('hash'))
    if key in _own_checks:
        return _own_checks[key]
    rows = []
    try:
        text = find(contract_['class'], contract_.get('root') or '').read_text(encoding='utf-8-sig')
    except Exception:      # noqa: BLE001  (no file to read: no checks)
        text = ''
    body = _block(text, 'algorithm') or ''
    scalar = {entry['name'] for entry in contract_['inputs'] if not entry['list'] and entry['item'] in SCALAR}

    def unit(match):
        number, word = float(match.group(1)), match.group(2)
        return repr(number * 1000 if word == 'm' else number)          # lengths are said in mm, angles in degrees
    for found in _OWN_CHECK.finditer(body):
        source = found.group(1).strip()
        code = re.sub(r'\b(\d+(?:\.\d+)?)\s*(mm|m|deg)\b', unit, source)
        code = re.sub(r'\binputs\.([A-Za-z_]\w*)\b', r'\1', code)
        try:
            tree = ast.parse(code, mode='eval')
        except SyntaxError:
            continue
        names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        if not names or not names <= scalar or not all(isinstance(node, _CHECK_NODES) for node in ast.walk(tree)):
            continue
        rows.append({'source': source.replace('inputs.', ''), 'code': compile(tree, '<check>', 'eval'), 'names': sorted(names)})
    _own_checks[key] = rows
    return rows


def check_own(call: dict, contract_: dict) -> list[str]:
    """The class's own checks that this call's values (or the defaults) break."""
    inputs = (call or {}).get('inputs') or {}
    entries = {entry['name']: entry for entry in contract_['inputs']}
    problems = []
    for row in own_checks(contract_):
        values = {}
        for name in row['names']:
            value = inputs.get(name, entries[name].get('default'))
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                break            # an expression or a value the call does not hold: the build checks it
            values[name] = value
        else:
            try:
                holds = bool(eval(row['code'], {'__builtins__': {}}, values))     # noqa: S307  (an expression of numbers and names, checked node by node)
            except ZeroDivisionError:
                holds = False
            if not holds:
                shown = ', '.join(f'{name} {values[name]:g}{(" " + entries[name]["unit"]) if entries[name].get("unit") else ""}' for name in row['names'])
                problems.append(f'{row["source"]} must hold, but {shown}: the class checks it and stops the build')
    return problems


# ---- a profile and the plane it is extruded from (sketch-outline rules, docs/harness/20) ------------------------------------------------
# "Extrusion profile must lie on the supplied plane" was 25 of the step agent's misses, most of them a RoundedRectangleProfile left in its
# default X-Z orientation and extruded from the XY plane. When the plane is a standard plane and the profile's place is written as numbers,
# the two are compared before the build and the fix is said.
STANDARD_NORMALS = {'XY': (0.0, 0.0, 1.0), 'XZ': (0.0, 1.0, 0.0), 'YZ': (1.0, 0.0, 0.0)}
ON_PLANE_UV = {'XY': ('1, 0, 0', '0, 1, 0'), 'XZ': ('1, 0, 0', '0, 0, 1'), 'YZ': ('0, 1, 0', '0, 0, 1')}


def _call_number(call: dict, contract_: dict, name: str):
    value = call['inputs'].get(name, next((entry.get('default') for entry in contract_['inputs'] if entry['name'] == name), None))
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def profile_plane_problems(calls: dict) -> list[str]:
    """`calls`: {module name: (contract, call)} of one MT text. A profile that cannot lie on the standard plane it is extruded from."""
    problems = []
    for name, (contract_, call) in calls.items():
        profile, plane = call['inputs'].get('profile'), call['inputs'].get('plane')
        if not (isinstance(profile, str) and isinstance(plane, str)):
            continue
        plane_module, profile_module = plane.split('.')[0], profile.split('.')[0]
        if plane_module not in calls or profile_module not in calls:
            continue
        plane_contract, plane_call = calls[plane_module]
        if not plane_contract['class'].endswith('.StandardPlane'):
            continue
        orientation = str(plane_call['inputs'].get('orientation') or next((e.get('default') for e in plane_contract['inputs'] if e['name'] == 'orientation'), 'XY')).strip('"')
        normal = STANDARD_NORMALS.get(orientation)
        if normal is None:
            continue
        axis = 'xyz'[normal.index(1.0)]
        profile_contract, profile_call = calls[profile_module]
        kind = profile_contract['class'].rsplit('.', 1)[-1]
        if kind == 'RoundedRectangleProfile':
            u = [_call_number(profile_call, profile_contract, f'u{c}') for c in 'xyz']
            v = [_call_number(profile_call, profile_contract, f'v{c}') for c in 'xyz']
            centre = _call_number(profile_call, profile_contract, f'center{axis.upper()}')
            if None in u or None in v:
                continue
            facing = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            along = abs(sum(a * b for a, b in zip(facing, normal))) / (math.sqrt(sum(a * a for a in facing)) or 1.0)
            if along < 0.999:
                good_u, good_v = ON_PLANE_UV[orientation]
                problems.append(f'{name}: its profile {profile_module} (RoundedRectangleProfile) lies in the plane of its u ({", ".join(f"{c:g}" for c in u)}) and v '
                                f'({", ".join(f"{c:g}" for c in v)}) directions, not on {plane_module} ({orientation}): give {profile_module} u = ({good_u}) and v = ({good_v}), '
                                f'as ux, uy, uz and vx, vy, vz (v defaults to 0, 0, 1, which stands it up in X-Z)')
            elif centre is not None and abs(centre) > 1e-6:
                problems.append(f'{name}: its profile {profile_module} is {centre:g} mm off {plane_module} ({orientation}, at {axis} = 0): give {profile_module}.center{axis.upper()} = 0 mm, '
                                f'or extrude from a plane at {axis} = {centre:g} mm')
        elif kind == 'ClosedPolygonProfile':
            points = profile_call['inputs'].get('points')
            if not isinstance(points, list):
                continue
            off = []
            for ref in points:
                point = ref if isinstance(ref, dict) else None
                if isinstance(ref, str) and ref.split('.')[0] in calls:
                    point_contract, point_call = calls[ref.split('.')[0]]
                    if point_contract['class'].endswith('.PointXYZ'):
                        point = {c: _call_number(point_call, point_contract, c) for c in 'xyz'}
                if not point or point.get(axis) is None:
                    break                     # a point the text does not give as numbers: the build checks it
                if abs(point[axis]) > 1e-6:
                    off.append((ref if isinstance(ref, str) else 'a point', point[axis]))
            else:
                if off:
                    shown = ', '.join(f'{ref.split(".")[0]} at {axis} = {value:g} mm' for ref, value in off[:6])
                    problems.append(f'{name}: its profile {profile_module} has points off {plane_module} ({orientation}, at {axis} = 0): {shown}. '
                                    f'Every point of an outline extruded from {orientation} needs {axis} = 0 mm, or extrude from a plane through the outline')
    return problems


def _anywhere(kind: str, root) -> bool:
    """A class by this name in the whole library (the Standard Library, a project's own library or a user model)."""
    try:
        from mtstudio.harness.mtlib import library
        found, near = library(Path(root)).resolve(kind)
        return bool(found or near)
    except Exception:          # noqa: BLE001  (the library cannot say: do not call it missing)
        return True
