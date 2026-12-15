"""Typed arguments for a project's own Chat commands, and "Save as command" (docs/agentic/PROMPT_COMMANDS.md).

A command file may declare its arguments in the front matter:

    arguments: [{name: target, type: mass, default: "2 kg"}, {name: part, type: module}]

(or one `- {...}` line each under `arguments:`). Types: text, number, length, angle, mass, parameter (a parameter name of the open model),
module (a module name of the open model). The body names them as $target; $ARGUMENTS and $1..$9 still work. Typed values are read in
order (`/lighter 2 kg wall`) or by name (`/lighter part=wall target=2kg`), checked before anything is sent (units by the same unit table
/param reads, names against the open model), and a missing one takes its default; a bad one is a refusal card and nothing is sent.

save_command writes <project>/harness/commands/<name>.md from the Chat's Save as command form: only from the Studio window, never over a
file that exists, never outside the project's commands folder.
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

from mtstudio.harness import units

TYPES = ('text', 'number', 'length', 'angle', 'mass', 'parameter', 'module')
UNIT_TYPES = ('length', 'angle', 'mass')
EXAMPLES = {'number': '3', 'length': '20 mm', 'angle': '15 deg', 'mass': '2 kg', 'parameter': 'width', 'module': 'block', 'text': 'walls'}
ARG_KEYS = ('name', 'type', 'default', 'description')
ARG_NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_]{0,30}$')
RESERVED = frozenset(('ARGUMENTS',))
MAX_ARGUMENTS = 9
NUMBER = re.compile(r'^\s*(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)\s*([^\d\s].*?)?\s*$')   # as chat/slash.py reads /param
_ITEM = re.compile(r'\s*(?:\{([^{}]*)\}|([A-Za-z_]\w*))\s*(?:,|$)')
_PAIR = re.compile(r'\s*([A-Za-z-]+)\s*:\s*(?:"([^"]*)"|\'([^\']*)\'|([^,"\']*?))\s*(?:,|$)')
_ARGS_LINE = re.compile(r'^arguments\s*:(.*)$')
_LIST_LINE = re.compile(r'^\s+-\s*(.*?)\s*$')
_TOKEN = re.compile(r'"[^"]*"|\'[^\']*\'|\S+')
_NAMED = re.compile(r'^([A-Za-z_]\w*)=(.*)$')


class ArgumentError(ValueError):
    """A typed value that cannot be used, or a command that cannot be saved: the message says what to do instead."""


# ---- the front matter ----------------------------------------------------------------------------------------------------------------

def take_arguments(text: str) -> tuple[str, str | None]:
    """(the file without its `arguments` entry, that entry as one `[...]` string or None). The entry is read here because its items hold
    commas and colons, which the SKILL.md front-matter reader (one `key: value` a line, lists of plain words) does not take."""
    text = str(text or '').replace('\r\n', '\n').lstrip('﻿')
    if not text.startswith('---\n'):
        return text, None
    end = text.find('\n---', 4)
    if end < 0:
        return text, None
    lines = text[4:end].split('\n')
    at = next((index for index, line in enumerate(lines) if _ARGS_LINE.match(line)), None)
    if at is None:
        return text, None
    raw, stop = _ARGS_LINE.match(lines[at])[1].strip(), at + 1
    if not raw:   # the block form: one "- {name: ..., type: ...}" line each
        items = []
        while stop < len(lines) and _LIST_LINE.match(lines[stop]):
            items.append(_LIST_LINE.match(lines[stop])[1])
            stop += 1
        raw = '[' + ', '.join(items) + ']'
    rest = lines[:at] + lines[stop:]
    return '---\n' + '\n'.join(rest) + text[end:], raw


def parse_arguments(raw: str, where: str) -> list[dict]:
    """The `arguments` entry as [{name, type, default, description}]; ArgumentError says what is wrong with it."""
    raw = str(raw or '').strip()
    shape = f'{where}: arguments is a list on one line, as [{{name: target, type: mass, default: "2 kg"}}]'
    if not (raw.startswith('[') and raw.endswith(']')):
        raise ArgumentError(shape + '.')
    inner, at, found = raw[1:-1], 0, []
    while inner[at:].strip():
        item = _ITEM.match(inner, at)
        if not item or item.end() == at:
            raise ArgumentError(f'{shape}; could not read it near {inner[at:at + 30].strip()!r}.')
        at = item.end()
        found.append(_pairs(item[1], where) if item[1] is not None else {'name': item[2]})
    rows, seen = [], set()
    for entry in found:
        unknown = sorted(set(entry) - set(ARG_KEYS))
        if unknown:
            raise ArgumentError(f'{where}: {", ".join(unknown)} is not an argument field; the fields are {", ".join(ARG_KEYS)}.')
        name, kind = entry.get('name', ''), entry.get('type') or 'text'
        if not ARG_NAME.match(name) or name in RESERVED:
            raise ArgumentError(f'{where}: argument name {name!r} is not a name (letters, digits and _, not ARGUMENTS).')
        if name in seen:
            raise ArgumentError(f'{where}: argument {name} is given twice.')
        if kind not in TYPES:
            raise ArgumentError(f'{where}: argument {name} has type {kind!r}; the types are {", ".join(TYPES)}.')
        seen.add(name)
        row = {'name': name, 'type': kind, 'default': entry.get('default', ''), 'description': entry.get('description', '')}
        if row['default'] and kind not in ('parameter', 'module'):   # those two are checked against the model when the command runs
            try:
                check_value(row, row['default'], None, '')
            except ArgumentError as error:
                raise ArgumentError(f'{where}: the default of {name}: {error}') from None
        rows.append(row)
    if len(rows) > MAX_ARGUMENTS:
        raise ArgumentError(f'{where}: at most {MAX_ARGUMENTS} arguments.')
    return rows


def _pairs(text: str, where: str) -> dict:
    out, at = {}, 0
    while text[at:].strip():
        pair = _PAIR.match(text, at)
        if not pair or pair.end() == at:
            raise ArgumentError(f'{where}: an argument is {{name: target, type: mass, default: "2 kg"}}; could not read {text.strip()!r}.')
        at = pair.end()
        key = pair[1]
        if key in out:
            raise ArgumentError(f'{where}: {key} is given twice in one argument.')
        out[key] = next(value for value in (pair[2], pair[3], pair[4], '') if value is not None).strip()
    return out


def hint_of(arguments: list[dict]) -> str:
    """The / menu's hint from the argument list: <name: type> for a needed value, [name: type = default] for one with a default."""
    return ' '.join(f'[{row["name"]}: {row["type"]} = {row["default"]}]' if row['default'] else f'<{row["name"]}: {row["type"]}>'
                    for row in arguments)


# ---- reading and checking typed values -----------------------------------------------------------------------------------------------

def _unquote(text: str) -> str:
    return text[1:-1] if len(text) >= 2 and text[0] == text[-1] and text[0] in '"\'' else text


def read_values(arguments: list[dict], args: str, command: str) -> dict:
    """{name: the value as typed, or None when not given}: in order, or as name=value; a bare number followed by a unit word is one
    value ("2 kg"); a last text argument takes the rest of the words. Words left over are refused."""
    by_name = {row['name']: row for row in arguments}
    tokens = _TOKEN.findall(str(args or ''))
    values: dict = {}

    def with_unit(row, value, words, at):   # "2" then "kg": one value
        if row['type'] in UNIT_TYPES and at < len(words) and NUMBER.match(value) and not NUMBER.match(value)[2] \
                and units.family(words[at]) is not None:
            return f'{value} {words[at]}', at + 1
        return value, at

    loose, at = [], 0   # name=value first, wherever it stands; the rest fill the arguments not named, in order
    while at < len(tokens):
        named = _NAMED.match(tokens[at])
        at += 1
        if not (named and named[1] in by_name):
            loose.append(tokens[at - 1])
            continue
        if named[1] in values:
            raise ArgumentError(f'{named[1]} is given twice.')
        values[named[1]], at = with_unit(by_name[named[1]], _unquote(named[2]), tokens, at)
    extra, at = [], 0
    while at < len(loose):
        row = next((item for item in arguments if item['name'] not in values), None)
        if row is None:
            extra = loose[at:]
            break
        value, at = _unquote(loose[at]), at + 1
        if row['type'] == 'text' and row is [item for item in arguments if item['name'] not in values][-1]:   # the last one takes the rest
            value, at = ' '.join([value, *(_unquote(word) for word in loose[at:])]).strip(), len(loose)
        value, at = with_unit(row, value, loose, at)
        values[row['name']] = value
    if extra:
        raise ArgumentError(f'/{command} takes {hint_of(arguments)}; {" ".join(extra)!r} is more than it takes.')
    return {row['name']: values.get(row['name']) for row in arguments}


def check_value(row: dict, raw, model_text: str | None, command: str) -> str:
    """The value to put in the message for one argument, or ArgumentError saying what to type. `model_text`: the open model's text, for
    parameter and module names (None when no model is open)."""
    name, kind = row['name'], row['type']
    value = str(raw).strip() if raw is not None else ''
    if not value:
        value = str(row.get('default') or '').strip()
        if not value:
            raise ArgumentError(f'{name} is missing: write /{command} {hint_of([row])}, such as /{command} {EXAMPLES[kind]}.' if command
                                else f'{name} is missing.')
    if kind == 'text':
        return value
    if kind == 'number':
        found = NUMBER.match(value)
        if not found or (found[2] or '').strip() not in ('', '%'):
            raise ArgumentError(f'{name} is a number, such as {EXAMPLES["number"]}; {value!r} is not one.')
        return f'{found[1]}{(found[2] or "").strip()}'
    if kind in UNIT_TYPES:
        found = NUMBER.match(value)
        if not found:
            raise ArgumentError(f'{name} is a {kind}, such as {EXAMPLES[kind]}; {value!r} is not one.')
        unit = (found[2] or '').strip()
        if not unit:   # a bare number is taken in the unit of the default
            default = NUMBER.match(str(row.get('default') or ''))
            unit = (default[2] or '').strip() if default else ''
            if not unit:
                raise ArgumentError(f'{name} is a {kind}: write it with its unit, such as {EXAMPLES[kind]}.')
        family = units.family(unit)
        if family is None:
            raise ArgumentError(f'{unit} is not a unit. Write {name} with a unit such as {EXAMPLES[kind]}.')
        if family != kind:
            raise ArgumentError(f'{name} is a {kind}, such as {EXAMPLES[kind]}; {value} is a {family}.')
        return f'{found[1]} {unit}'
    if model_text is None:
        raise ArgumentError(f'Open a model first: {name} is a {kind} name of the open model.')
    from mtstudio.studio.studio_commands import list_modules, list_parameters
    names = ([item['name'] for item in list_parameters(model_text)] if kind == 'parameter'
             else [item['name'] for item in list_modules(model_text) if not item.get('suppressed')])
    if value not in names:
        near = difflib.get_close_matches(value, names, n=3, cutoff=0.5)
        raise ArgumentError(f'There is no {kind} {value} in the open model.' + (f' Did you mean {", ".join(near)}?' if near else '')
                            + (f' The {kind}s are: {", ".join(names[:12])}{"…" if len(names) > 12 else ""}.' if names else f' It has no {kind}s.'))
    return value


def checked_values(arguments: list[dict], args: str, command: str, model_text) -> dict:
    """{name: the checked value} for every argument. `model_text` may be a function giving the open model's text, called only when a
    parameter or module argument needs it."""
    typed = read_values(arguments, args, command)
    text, read = None, False
    out = {}
    for row in arguments:
        if row['type'] in ('parameter', 'module') and not read:
            text, read = (model_text() if callable(model_text) else model_text), True
        out[row['name']] = check_value(row, typed[row['name']], text, command)
    return out


def fill_named(body: str, values: dict) -> str:
    """$name of each argument replaced by its value; other $words ($ARGUMENTS, $1, a price in dollars) are left for chat/slash.py fill."""
    return re.sub(r'\$([A-Za-z_]\w*)', lambda found: values[found[1]] if found[1] in values else found[0], body)


# ---- Save as command ------------------------------------------------------------------------------------------------------------------

def _line(text, limit: int = 200) -> str:
    """One front-matter value: one line, not read as a list or quoted text."""
    return ' '.join(str(text or '').split())[:limit].lstrip('[').strip('"\'').strip()


def command_text(description: str, body: str, arguments: list, label: str = '') -> str:
    """The file Save as command writes."""
    lines = ['---']
    if _line(label, 80):
        lines.append(f'label: {_line(label, 80)}')
    if _line(description):
        lines.append(f'description: {_line(description)}')
    if arguments:
        items = []
        for row in arguments:
            if not isinstance(row, dict):
                raise ArgumentError('An argument is {name, type, default}.')
            parts = [f'name: {str(row.get("name") or "").strip()}', f'type: {str(row.get("type") or "text").strip()}']
            default = ' '.join(str(row.get('default') or '').split())
            if default:
                if re.search(r'["{}\[\],]', default):
                    raise ArgumentError(f'The default of {row.get("name")} cannot hold quotes, commas or brackets.')
                parts.append(f'default: "{default}"')
            items.append('{' + ', '.join(parts) + '}')
        lines.append('arguments: [' + ', '.join(items) + ']')
    lines.append('---')
    return '\n'.join(lines) + '\n' + str(body or '').replace('\r\n', '\n').strip() + '\n'


def save_command(root, payload: dict, *, from_window: bool = False) -> dict:
    """Write <project>/harness/commands/<name>.md from {project or source_path, name, description, body, arguments, label}. Refused unless
    from the Studio window, with no project, with a bad or taken name (a file there is never overwritten), or a file that would not read."""
    from mtstudio.harness import guards
    from mtstudio.harness.skills import SkillError
    from mtstudio.studio.chat import slash
    if not from_window:   # a person's own command, as the Project memory and Skills pages write theirs (studio_server: X-MT-Transport)
        raise ArgumentError('Commands are saved only from the LOOM window.')
    payload = payload if isinstance(payload, dict) else {}
    path = str(payload.get('source_path') or '').replace('\\', '/')
    project = str(payload.get('project') or '').strip() or (guards.project_of(path) if path.startswith('User Library/') else '')
    folder = slash.commands_folder(Path(root), project) if project else None
    if folder is None:
        raise ArgumentError('Open a model of a User Library project first: a command is saved in the project\'s harness/commands folder.')
    name = str(payload.get('name') or '').strip()
    if not slash.COMMAND_FILE.match(name):
        raise ArgumentError(f'{name or "The name"} is not a command name: lower-case letters, digits and -, up to 40, starting with a letter.')
    if name in slash.BUILTIN_NAMES:
        raise ArgumentError(f'/{name} is a built-in command; pick another name.')
    body = str(payload.get('body') or '').replace('\r\n', '\n').strip()
    if not body:
        raise ArgumentError('The message (the body) is empty.')
    arguments = payload.get('arguments') or []
    if not isinstance(arguments, list):
        raise ArgumentError('arguments is a list.')
    text = command_text(payload.get('description'), body, arguments, payload.get('label') or '')
    try:
        parsed = slash.parse_command(text, name)   # what the / menu will read: refused here rather than listed as a problem later
    except (SkillError, ValueError) as error:
        raise ArgumentError(str(error)) from None
    project_folder = (Path(root) / 'User Library' / project).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    real = folder.resolve()
    if project_folder not in real.parents:   # harness/commands is a link to somewhere else
        raise ArgumentError('The project\'s harness/commands folder is not inside the project; nothing was saved.')
    file = real / f'{name}.md'
    if file.parent != real:
        raise ArgumentError('That name would be saved outside the commands folder; nothing was saved.')
    try:
        with open(file, 'x', encoding='utf-8', newline='\n') as handle:   # 'x': never over a file that is there
            handle.write(text)
    except FileExistsError:
        raise ArgumentError(f'There is already a command /{name} (harness/commands/{name}.md); pick another name. Nothing was overwritten.') from None
    return {'ok': True, 'title': f'Saved /{name}', 'name': name, 'path': f'User Library/{project}/harness/commands/{name}.md',
            'command': {key: value for key, value in parsed.items() if key != 'body'}}
