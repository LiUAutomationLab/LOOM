"""Make a size of a part an input of it, from the assembly (audit DM-133), so another part or the assembly can set it.

  component.sizes        read: [{step, field, kind, text, input}] the sizes written in the part's own file
  component.make_input   {name, step, field, as?, value?}: the size becomes a parameter of the part's file with the value it has, so nobody else who uses
                         the part sees a change; `value` is what this assembly gives it (40 mm, inputs.w, or plate.width: the size another part has)"""
from __future__ import annotations

import re
from pathlib import Path


def _part(root, source, name):
    from mtstudio.studio import studio_commands as commands
    from mtstudio.studio.replace_part import split_class
    cls, configuration = split_class(commands._row(source, name)['class'])
    if cls.startswith(('Geometry.', 'Collections.')):
        raise ValueError(f'{name} is not a part file: its sizes are inputs already')
    if configuration:
        raise ValueError(f'{name} is in the configuration {configuration}: change its file itself')
    file = Path(root) / commands._method(root, cls)['source_path']
    if 'User Library' not in file.relative_to(root).parts:
        raise ValueError(f'{name} is a Standard Library part and cannot be changed')
    return cls, file


def sizes_of(root, text) -> list[dict]:
    from mtstudio.studio import studio_commands as commands
    from mtstudio.studio.shared_sizes import READS_PARAMETERS, _size
    out = []
    for step, row in commands._rows(text).items():
        for field in row.get('binding_spans', {}):
            found = _size(root, text, step, field) if row.get('class') else None
            if found and READS_PARAMETERS.match(found[1]):
                given = re.fullmatch(r'inputs\.(\w+)', found[1])
                out.append({'step': step, 'field': field, 'kind': found[0], 'text': found[1], 'input': given[1] if given else None})
    return out


def component_sizes(root, payload: dict) -> dict:
    from mtstudio.studio.part_levels import _read
    params = payload.get('params') or {}
    cls, file = _part(root, payload['source'], str(params.get('name') or ''))
    return {'name': params['name'], 'class': cls, 'file': file.relative_to(root).as_posix(), 'sizes': sizes_of(root, _read(file)[1])}


def make_input(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio import studio_commands as commands
    from mtstudio.studio.part_levels import _read, _write, users_of
    from mtstudio.studio.shared_sizes import shared
    name, step, field = str(params.get('name') or ''), str(params.get('step') or ''), str(params.get('field') or '')
    cls, file = _part(root, source, name)
    raw, text = _read(file)
    made = shared(root, text, step, field, str(params.get('as') or '').strip() or None)
    if not made:
        raise ValueError(f'{step}.{field} is not a size of {cls}')
    changed, word = made[0], made[1].split('.')[1]
    value = str(params.get('value') or '').strip()
    if changed != text:
        _write(file, changed, raw)
    try:      # a value the assembly cannot take leaves both files as they were
        if value:
            source = commands.edit_module(root, source, {'name': name, 'bindings': {word: value}})[0]
    except Exception:
        if changed != text:
            file.write_bytes(raw)
        raise
    others = [row for row in users_of(root, cls, str(params.get('source_path') or ''))]
    said = f"{word} is an input of {cls} now" + ('' if changed != text else ' already') + (f', and {name} uses {value}' if value else '')
    if changed != text:
        said += f'. {file.name} is saved' + (f'; {len(others)} other file{"s" if len(others) != 1 else ""} that use it keep the size they had' if others else '')
    return source, said, {'input': word, 'file': file.relative_to(root).as_posix(), 'changed_files': [file.relative_to(root).as_posix()] if changed != text else []}


READ_COMMANDS = {'component.sizes': ("The sizes written in a part's own file, and which are inputs of it", 'name: the part in this assembly', component_sizes)}
EDIT_COMMANDS = {'component.make_input': ("Make a size of a part an input of it, and give it a value from this assembly: a number, inputs.w, or another part's size (plate.width)",
                                          'name; step; field; as?: the name of the input; value?: expression', make_input)}
