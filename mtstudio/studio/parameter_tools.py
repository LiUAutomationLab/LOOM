"""Working with the parameters of a file (dimensioning audit 2026-12-13): the value beside each equation (DM-070), notes (DM-071), rename with every use (DM-072),
the plain name written the right way (DM-067), tolerances (DM-095), a table read back from CSV or JSON (DM-081) and the part at its smallest, middle or
largest size (DM-100). Every edit is text in, text out, as studio_commands.py has it."""
from __future__ import annotations

import csv
import io
import json
import math
import re
from pathlib import Path

from mtstudio.kernel import tolerances
from mtstudio.language.mt_source_document import mask
from mtstudio.language.path_scope import mt_files

NOT_A_NAME = {'true', 'false', 'none', 'pi', 'tau', 'e', 'if', 'then', 'else', 'and', 'or', 'not', 'inputs', 'configuration', 'algorithm'}
BARE = re.compile(r'(?<![\w.])([A-Za-z_]\w*)(?![\w.]|\s*\()')
GIVEN = re.compile(r'\s*(?:=(?!=)|:)')      # after a name: the text gives it a value, it does not read it


def _rows(source):
    from mtstudio.studio.studio_commands import _config_rows
    return _config_rows(source)


def _row(source, name):
    rows = _rows(source)
    found = next((row for row in rows if row['name'] == name), None)
    if not found:
        raise ValueError(f"No parameter named '{name}'. The parameters are: {', '.join(row['name'] for row in rows) or 'none'}.")
    return found


def names_free_for(source: str) -> set[str]:
    """The parameters a step may be given by their plain name: not one a `let` of the file also has."""
    try:
        return {row['name'] for row in _rows(source)} - set(re.findall(r'\blet\s+[\w.<>]+\s+([A-Za-z_]\w*)', mask(source)))
    except ValueError:
        return set()


def with_space(text: str, names, space: str) -> str:
    """A parameter typed by its plain name, as this place reads it: `w * 2` -> `inputs.w * 2` in a step, `parameters.w * 2` in another parameter. Texts in
    quotes, units after a number and names with a dot or a bracket are left alone. So is a name the text gives itself: a size of a list
    (`[width = inputs.width, half = width / 2]`: the second `width` is the size), a field of a record and the variable of a list's `for`."""
    if not isinstance(text, str):
        return text
    names = set(names) - NOT_A_NAME - set(re.findall(r'\bfor\s+(?:each\s+)?([A-Za-z_]\w*)\s+in\b', text))
    if not names:
        return text
    other = r'(?:parameters|configuration)' if space == 'inputs' else r'(?:inputs|configuration)'
    out, sizes, last = [], set(), None      # the sizes named before this one, and this one: it is not read in its own value

    def written(found, part):
        nonlocal last
        name = found[1]
        if GIVEN.match(part, found.end()):
            if part[found.end():].lstrip()[0] == '=':
                sizes.add(last)
                last = name
            return name
        return f'{space}.{name}' if name in names and name not in sizes and not re.search(r'\d\s*$', part[:found.start()]) else name

    for at, part in enumerate(re.split(r'("(?:[^"\\]|\\.)*")', text)):
        if at % 2 == 0:
            part = re.sub(rf'(?<![\w.]){other}\.(\w+)', lambda m: f'{space}.{m[1]}' if m[1] in names else m[0], part)
            part = BARE.sub(lambda m, part=part: written(m, part), part)
        out.append(part)
    return ''.join(out)


# ---------------------------------------------------------------- what a parameter is worth
def worked(source: str) -> dict:
    """{name: {'number', 'unit', 'si'}} of the numeric parameters that can be worked out, {} when they cannot."""
    from mtstudio.language.point_line_evaluator import ANGLE_UNITS, LENGTH_UNITS
    from mtstudio.studio.studio_library_workspace import _worked_out
    try:
        rows = [{'id': row['name'], 'type': row['type'], **({'default': row['expression']} if row['expression'] else {})} for row in _rows(source)]
        done = _worked_out(rows, source)
    except ValueError:
        return {}
    out = {}
    for row in done:
        node, sign = row.get('default') or {}, 1
        if node.get('kind') == 'unary' and node.get('operator') == '-':
            node, sign = node.get('operand') or {}, -1
        if node.get('kind') != 'number':
            continue
        unit, number = node.get('unit') or '', sign * node['value']
        out[row['id']] = {'number': number, 'unit': unit, 'si': number * {**LENGTH_UNITS, **ANGLE_UNITS}.get(unit, 1.0)}
    return out


def _statement(source, name):
    """The (start, end) of `parameter ... name ...;` and the (start, end) of the comment that is its note, or None: the one after it on its line, else the line above
    it when that line is a comment about this parameter only."""
    masked = mask(source)
    found = re.search(r'\bparameter\s+[\w.<>, ]+?\s+' + re.escape(name) + r'\b[^;]*;', masked)
    if not found:
        raise ValueError(f"No parameter named '{name}'")
    after = re.match(r'[ \t]*//[ \t]?([^\r\n]*)', source[found.end():])
    if after:
        return found.span(), (found.end(), found.end() + after.end()), after[1].strip()
    return found.span(), None, ''


def details(source: str) -> dict:
    """{name: {'value', 'unit', 'note', 'tolerance', 'smallest', 'largest'}} beside what list_parameters says. Sizes are in the unit the default is written in."""
    values, out = worked(source), {}
    try:
        rows = _rows(source)
    except ValueError:
        return {}
    for row in rows:
        item = {}
        value = values.get(row['name'])
        if value:
            item.update(value=float(f"{value['number']:.10g}"), unit=value['unit'])
        note = _statement(source, row['name'])[2]
        if note:
            item['note'] = note
        if row.get('tolerance'):
            item['tolerance'] = row['tolerance']
            try:
                found = tolerances.read(row['tolerance'], value['si'] if value else None, row['type'] == 'Angle')
                if value and found:
                    item['tolerance_kind'] = found['kind']
                    scale = value['si'] / value['number'] if value['number'] else {'mm': 0.001, 'deg': math.pi / 180}.get(value['unit'], 1.0)
                    low, high = tolerances.bounds(found, value['si'])
                    item.update(smallest=None if math.isinf(low) else float(f'{low / scale:.10g}'), largest=None if math.isinf(high) else float(f'{high / scale:.10g}'))
            except ValueError as exc:
                item['tolerance_problem'] = str(exc)
        out[row['name']] = item
    return out


# ---------------------------------------------------------------- edits
def set_note(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """The note of a parameter: the comment after it on its line."""
    name, note = params['name'], re.sub(r'\s+', ' ', str(params.get('note') or '')).strip()
    if len(note) > 200:
        raise ValueError('A note is up to 200 characters.')
    (_, end), held, _ = _statement(source, name)
    start, stop = held or (end, end)
    return source[:start] + (f'   // {note}' if note else '') + source[stop:], f'{"Wrote" if note else "Removed"} the note of {name}', {}


def set_tolerance(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """`tolerance "H7"` of a Length or Angle parameter; an empty text takes it away."""
    name, text = params['name'], str(params.get('tolerance') or '').strip()
    row = _row(source, name)
    value = worked(source).get(name)
    shown = ''
    if text:
        if row['type'] not in ('Length', 'Angle'):
            raise ValueError(f'{name} is a {row["type"]}: only a Length or an Angle has a tolerance.')
        shown = tolerances.read(text, value['si'] if value else None, row['type'] == 'Angle')['text']
    (start, end), _, _ = _statement(source, name)
    statement = source[start:end]
    masked = mask(statement)
    held = re.search(r'\btolerance\s+"[^"]*"\s*', statement)
    if held and masked[held.start():held.start() + 9] == 'tolerance':
        statement = statement[:held.start()] + (f'tolerance "{shown}" ' if shown else '') + statement[held.end():]
    elif shown:
        at = re.search(r'\b(default|required|optional)\b', masked)
        if not at or at[1] != 'default':
            raise ValueError(f'{name} has no size of its own yet, so it cannot have a tolerance.')
        statement = statement[:at.start()] + f'tolerance "{shown}" ' + statement[at.start():]
    return source[:start] + statement + source[end:], f'{name}: tolerance {shown}' if shown else f'{name} has no tolerance of its own now', {}


def _other_files(root: Path, source_path: str, source: str, name: str) -> list[str]:
    """The library files that give this class's parameter a value by name (`cover.width = ...`): a rename here would break them."""
    declared = re.search(r'\bMT\s+([A-Za-z_]\w*)', mask(source))
    folder = Path(root) / 'User Library'
    if not declared or not folder.is_dir():
        return []
    found, uses = [], re.compile(r'\bmodule\s+(?:[\w]+\.)*' + re.escape(declared[1]) + r'(?:<[^>]*>)?\s+([A-Za-z_]\w*)')
    here = (Path(root) / source_path).resolve() if source_path else None
    for file in mt_files(folder):
        if '.mt-held' in file.parts or here and file.resolve() == here:
            continue
        try:
            text = file.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        if declared[1] not in text or name not in text:
            continue
        text = mask(text)
        if any(re.search(r'(?<![\w.])' + re.escape(module) + r'\.' + re.escape(name) + r'\s*=', text) for module in uses.findall(text)):
            found.append(file.stem)
    return sorted(set(found))


def rename(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """A parameter's new name, with every place that reads it: the steps, the other parameters, the signature, the configurations and their rules."""
    from mtstudio.language.mt_names import check_name
    from mtstudio.studio.studio_commands import NAME, _rows as modules, _suppressed
    from mtstudio.studio.studio_configurations import KEY, RULES_KEY, configurations_of, save_configurations
    old, new = params['name'], str(params.get('new_name') or '').strip()
    _row(source, old)
    if new == old:
        raise ValueError('The new name is the same as the old one')
    if not NAME.match(new):
        raise ValueError('A name starts with a letter and uses letters, digits and underscores.')
    check_name(new, 'parameter name')
    if any(row['name'] == new for row in _rows(source)):
        raise ValueError(f"There is already a parameter called '{new}'")
    if new in modules(source) or new in _suppressed(source):
        raise ValueError(f"'{new}' is already the name of a step")
    users = _other_files(root, params.get('source_path') or '', source, old)
    if users:
        raise ValueError(f"{', '.join(users[:4])} {'give' if len(users) > 1 else 'gives'} {old} a value by this name, so renaming it here would break {'them' if len(users) > 1 else 'it'}. Take that line out there first.")
    masked, word = mask(source), re.escape(old)
    spots = {match.span(1) for match in re.finditer(r'(?<![\w.])(?:inputs|parameters|configuration)\.(' + word + r')\b', masked)}
    spots |= {match.span(1) for match in re.finditer(r'\bparameter\s+[\w.<>, ]+?\s+(' + word + r')\b', masked)}
    spots |= {match.span(1) for match in re.finditer(r'\bvalue\s+[\w.<>, ]+?\s+(' + word + r')\s+source\s+(?:parameters|configuration)\.', masked)}
    spots |= {match.span(1) for match in re.finditer(r'\brequired\s+unless\s+(' + word + r')\b', masked)}
    spots |= {match.span(1) for match in re.finditer(r'//[^\n]*?(?<![\w.])inputs\.(' + word + r')\b', source)}       # a suppressed step is kept as a comment
    changed = source
    for start, end in sorted(spots, reverse=True):
        changed = changed[:start] + new + changed[end:]
    table = configurations_of(changed)
    if any(old in row.get('values', {}) for row in table[KEY]) or any(re.search(rf'\b{word}\b', row['rule']) for row in table[RULES_KEY]):
        rows = [{**row, 'values': {new if key == old else key: text for key, text in row['values'].items()}} for row in table[KEY]]
        rules = [{**row, 'rule': re.sub(rf'(?<![\w.]){word}\b', new, row['rule'])} for row in table[RULES_KEY]]
        changed, _, _ = save_configurations(root, changed, {'rows': rows, 'rules': rules})
    from mtstudio.studio.model_sizes import renamed      # its mark for the drawing (DM-155)
    changed = renamed(changed, old, new)
    return changed, f'Renamed {old} to {new} in {len(spots)} places', {'name': new, 'places': len(spots)}


def build_at(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """The file with every toleranced parameter at its smallest, middle or largest size. Meant to be previewed, not kept: the tolerance stands beside the size it was
    made for."""
    side = str(params.get('size') or '').strip().lower()
    if side not in ('smallest', 'middle', 'largest'):
        raise ValueError('size is smallest, middle or largest')
    from mtstudio.studio.studio_commands import _declare
    changed, moved, left = source, [], []
    for name, row in details(source).items():
        if not row.get('tolerance'):
            continue
        low, high = row.get('smallest'), row.get('largest')
        text = None if low is None or high is None or row.get('tolerance_kind') == 'basic' else {'smallest': low, 'largest': high, 'middle': (low + high) / 2}[side]
        if text is None or (_row(source, name).get('expression') or {}).get('kind') not in ('number', 'unary'):
            left.append(name)
            continue
        changed = _declare(changed, name, '', f"{text:.10g} {row['unit']}")
        changed = re.sub(r'(\bparameter\s+\w+\s+' + re.escape(name) + r'\b[^;"]*?)tolerance\s+"[^"]*"\s*', r'\1', changed, count=1)
        moved.append(name)
    if not moved:
        raise ValueError('No parameter has a tolerance with two limits yet. Give a size one in the Tolerance column, such as H7 or +/-0.1.')
    return changed, f'At the {side} size: {", ".join(moved)}', {'moved': moved, 'left': left}


# ---------------------------------------------------------------- a table read back
COLUMNS = {'name': 'name', 'parameter': 'name', 'type': 'type', 'expression': 'expression', 'value': 'value', 'default': 'expression', 'equation': 'expression', 'tolerance': 'tolerance',
           'note': 'note', 'comment': 'note', 'used by': '', 'usedby': '', 'unit': 'unit'}
TYPES = ('Length', 'Angle', 'Real', 'Integer', 'Ratio')


def table_rows(text: str) -> list[dict]:
    """The rows of a parameter table: JSON, or CSV with comma, semicolon or tab between the cells (spreadsheets write all three). Without a heading line the columns are name,
    then value."""
    text = str(text or '').lstrip('\ufeff')
    if not text.strip():
        raise ValueError('The file is empty.')
    if text.startswith('PK'):
        raise ValueError('This is an Excel workbook. Save the sheet as CSV and choose that file.')
    if text.lstrip()[0] in '[{':
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise ValueError(f'The JSON cannot be read: {exc}') from exc
        if isinstance(data, dict):
            data = data.get('parameters') or [{'name': key, 'expression': value} for key, value in data.items()]
        rows = [{COLUMNS.get(str(key).strip().lower(), ''): str(cell if cell is not None else '') for key, cell in row.items()} for row in data if isinstance(row, dict)]
    else:
        first = text.splitlines()[0]
        mark = max(';\t,', key=first.count)
        lines = [line for line in csv.reader(io.StringIO(text), delimiter=mark) if any(cell.strip() for cell in line)]
        heads = [COLUMNS.get(cell.strip().lower()) for cell in lines[0]]
        if 'name' in heads:
            lines = lines[1:]
        else:
            heads = ['name', 'expression', 'note']
        rows = [{head: cell.strip() for head, cell in zip(heads, line) if head} for line in lines]
        if mark == ';':      # a sheet that parts cells with ; writes a decimal comma
            for row in rows:
                for key in ('expression', 'value'):
                    if key in row:
                        row[key] = re.sub(r'(?<![\d,])(\d+),(\d+)(?![\d,])', r'\1.\2', row[key])
    out = []
    for row in rows:
        row.pop('', None)
        expression = row.get('expression') or row.get('value') or ''
        if row.get('unit') and re.fullmatch(r'\s*-?[\d.]+\s*', expression):
            expression = f'{expression.strip()} {row["unit"].strip()}'
        if row.get('name'):
            out.append({key: value for key, value in {'name': row['name'].strip(), 'type': row.get('type', '').strip(), 'expression': expression.strip(), 'tolerance': row.get('tolerance'),
                                                      'note': row.get('note')}.items() if value is not None})
    if not out:
        raise ValueError('No parameter was found. Write one per line: name, value.')
    return out


def _kind_of(expression: str, source: str = '') -> str:
    """The type of a new parameter whose table says none, from its unit or from what it reads."""
    if source and re.search(r'[A-Za-z_]\w*', re.sub(r'\d\s*(mm|cm|m|in|ft|deg|rad)\b', '', expression)):
        from mtstudio.language.mt_compute import ComputeRuntime, Datum
        from mtstudio.studio.studio_body_editing import parse_expression
        types, values = {row['name']: row['type'] for row in _rows(source)}, worked(source)
        try:
            return ComputeRuntime({'methods': [], 'source_root': '.'}).expression(parse_expression(with_space(expression, types, 'parameters')),
                                                                                  {'configuration': Datum('Record', {name: Datum(types[name], row['si']) for name, row in values.items()})}).type
        except (ValueError, KeyError, TypeError):
            pass
    if re.search(r'\d\s*(deg|rad)\b', expression):
        return 'Angle'
    if re.search(r'\d\s*(mm|cm|m|in|ft)\b', expression):
        return 'Length'
    return 'Integer' if re.fullmatch(r'\s*-?\d+\s*', expression) else 'Real'


def table_changes(source: str, text: str) -> list[dict]:
    """What reading a table would do, one row each: {name, change: new | changed | same | refused, before, after, why}. Parameters the table does not name are left alone."""
    from mtstudio.studio.studio_commands import NAME, _in_unit_of, _rows as modules
    from mtstudio.studio.studio_body_editing import parse_expression
    held, seen, out = {row['name']: row for row in _rows(source)}, set(), []
    extra = details(source)
    for row in table_rows(text):
        name, expression = row['name'], row['expression']
        item = {'name': name, 'type': held[name]['type'] if name in held else row['type'] or _kind_of(expression, source), 'before': held[name]['default'] if name in held else None, 'after': expression}
        why = None
        if name in seen:
            why = 'is in the table twice'
        elif not NAME.match(name):
            why = 'is no usable name'
        elif not expression:
            why = 'has no value'
        elif name not in held and name in modules(source):
            why = 'is already the name of a step'
        elif item['type'] not in TYPES:
            why = f'has the type {item["type"]}, which a table cannot hold'
        else:
            try:
                parse_expression(expression)
                if name in held:
                    item['after'] = _in_unit_of(source, name, expression)
            except ValueError:
                why = 'is no value MT can read. Write it as 25 mm, 30 deg or wide / 2'
        seen.add(name)
        for key in ('tolerance', 'note'):
            if row.get(key) is not None and (row[key] or '') != (extra.get(name, {}).get(key) or ''):
                item[key] = row[key].strip()
        squeezed = [re.sub(r'\s+', '', str(value or '')) for value in (item['before'], item['after'])]
        out.append({**item, 'change': 'refused' if why else 'new' if name not in held else 'same' if squeezed[0] == squeezed[1] and not {'tolerance', 'note'} & set(item) else 'changed', **({'why': why} if why else {})})
    return out


def read_table(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """The values, tolerances and notes of a table into the file, in one step. New names become parameters. A row that cannot be used stops the whole reading."""
    rows = table_changes(source, params.get('text'))
    bad = [row for row in rows if row['change'] == 'refused']
    if bad and not params.get('skip_refused'):
        raise ValueError('; '.join(f"{row['name']} {row['why']}" for row in bad[:5]))
    from mtstudio.studio.studio_commands import _declare
    use, changed = [row for row in rows if row['change'] in ('new', 'changed')], source
    names = {row['name'] for row in _rows(source)} | {row['name'] for row in use}
    for row in use:
        changed = _declare(changed, row['name'], row['type'], with_space(row['after'], names, 'parameters'))
    for row in use:
        if 'tolerance' in row:
            changed, _, _ = set_tolerance(root, changed, {'name': row['name'], 'tolerance': row['tolerance']})
        if 'note' in row:
            changed, _, _ = set_note(root, changed, {'name': row['name'], 'note': row['note']})
    if not use:
        raise ValueError('The table holds what the file already has: nothing to change.')
    return changed, f'Read {len(use)} parameter{"s" if len(use) != 1 else ""} from a table', {'rows': rows}


EDIT_COMMANDS = {
    'parameter.rename': ('Rename a parameter everywhere it is used (steps, other parameters, configurations, rules)', 'name; new_name', rename),
    'parameter.note': ('Write the note beside a parameter; an empty one takes it away', 'name; note', set_note),
    'parameter.tolerance': ('Give a Length or Angle parameter a tolerance: H7, g6, +/-0.1, +0.2 -0.1, 59.9..60.1, min, max or basic; an empty text takes it away. Drawings, stack-ups and STEP read it',
                            'name; tolerance', set_tolerance),
    'parameter.read_table': ('Read parameters from a CSV or JSON text: changes the values, tolerances and notes it names and adds the new ones', 'text; skip_refused?', read_table),
    'parameter.build_at': ('The model with every toleranced parameter at its smallest, middle or largest size. Use it as a preview, then take it back', 'size: smallest | middle | largest', build_at),
}


def _fit(root, payload) -> dict:
    params = payload.get('params') or {}
    size = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*(mm|cm|m|in)?\s*', str(params.get('size') or ''))
    if not size:
        raise ValueError('Give the size both share, such as 20 mm.')
    metres = float(size[1]) * tolerances.UNITS[size[2] or 'mm']
    found = tolerances.play(params.get('hole'), params.get('shaft'), metres)
    return {**found, 'size_m': metres}


READ_COMMANDS = {
    'parameter.table_changes': ('What reading a parameter table (CSV or JSON text) would change, without changing anything', 'text',
                                lambda root, payload: {'rows': table_changes(payload['source'], (payload.get('params') or {}).get('text'))}),
    'fit.check': ('Play or press of a hole and a shaft of one size from their ISO 286 classes or tolerances', 'size: 20 mm; hole: H7; shaft: g6', _fit),
}
