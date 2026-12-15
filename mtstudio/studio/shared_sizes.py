"""One size used in two places (audit DM-078, DM-079): `box.sizeX / 2` typed in another field, and two sizes made one.

MT passes outputs between steps, not inputs, so the size both use is a parameter. It is made here, named after the size it came from, and the
first step reads it too: a later change in either place, or under Parameters, changes both."""
from __future__ import annotations

import re

KINDS = ('Length', 'Angle', 'Integer', 'Real', 'Ratio')
REFERENCE = re.compile(r'(?<![\w."])([A-Za-z_]\w*)\.([A-Za-z_]\w*)(?![\w(.])')
READS_PARAMETERS = re.compile(r'^(?:inputs\.\w+|[-+*/().\s]|\d[\d.]*(?:\s*[A-Za-z]+\b)?)+$')


def _size(root, source, module, field):
    """(kind, the text written for it or its class's default, whether it is written) of a numeric input of a step; None when the name is no such input."""
    from mtstudio.studio import studio_commands as commands
    row = commands._rows(source).get(module)
    if not row or not row.get('class'):
        return None
    method = commands._method(root, row['class'])
    known = {p['name']: p for p in method.get('parameters', [])}
    made = {port['name'] for port in (method.get('method_signature') or {}).get('outputs', [])}
    if field not in known or field in made or known[field]['type'] not in KINDS:
        return None
    if field in row.get('binding_spans', {}):
        return known[field]['type'], source[slice(*row['binding_spans'][field])].strip(), True
    default = known[field].get('default')
    return known[field]['type'], default if isinstance(default, str) else '', False


def shared(root, source, module, field, name=None):
    """(source, 'inputs.<parameter>') for a size of a step, making the parameter when the size was a plain value. None for anything else."""
    from mtstudio.studio import studio_commands as commands
    found = _size(root, source, module, field)
    if not found:
        return None
    kind, text, written = found
    if re.fullmatch(r'inputs\.\w+', text):
        return source, text
    if not text or not READS_PARAMETERS.match(text):
        raise ValueError(f'{module}.{field} is worked out from another step ({text or "nothing written"}). Use that step\'s value here instead.')
    base = name or f'{module}{field[:1].upper()}{field[1:]}'
    taken = {row['name'] for row in commands._config_rows(source)} | set(commands._rows(source)) | set(commands._suppressed(source))
    if name and name in taken:
        raise ValueError(f'There is already something called {name} in the file. Choose another name')
    name, count = base, 2
    while name in taken:
        name, count = f'{base}{count}', count + 1
    source = commands._declare(source, name, kind, text)
    row = commands._rows(source)[module]
    if written:
        start, end = row['binding_spans'][field]
        return source[:start] + f'inputs.{name}' + source[end:], f'inputs.{name}'
    return commands.edit_module(root, source, {'name': module, 'bindings': {field: f'inputs.{name}'}})[0], f'inputs.{name}'


def make_parameter(root, source, params):
    """size.parameter {module, field}: one size of a step made a parameter it reads, so a configuration can have its own value for it (DM-136)."""
    module, field = str(params.get('module', '')), str(params.get('field', ''))
    made = shared(root, source, module, field)
    if not made:
        raise ValueError(f'{module}.{field} is not a size of a step')
    name = made[1].split('.')[1]
    return made[0], f'{module}.{field} is the parameter {name}' if made[0] != source else f'{module}.{field} already reads the parameter {name}', {'name': name}


def driven(root, source, module, name):
    """(source, 'x.length') for `sketch.gap` where gap is a named driven size of that sketch (audit DM-041): a Driven size step reads it. None for anything else."""
    from mtstudio.studio import studio_commands as commands
    row = commands._rows(source).get(module)
    if not row or row.get('class') != 'Geometry.Sketches.Sketch':
        return None
    text = source[slice(*row['binding_spans'].get('entities', (0, 0)))]
    found = re.search(rf'"ref (\w+)[^"]*\sname:{name}(?=[\s"])', text)
    if not found:
        return None
    port = 'angle' if found[1] in ('angle', 'corner', 'anglepts', 'arcangle', 'doubleangle') else 'length'
    for step, held in commands._rows(source).items():      # one step per size, read by all who use it
        spans = held.get('binding_spans', {})
        if held.get('class') == 'Geometry.Sketches.DrivenSize' and {source[slice(*spans.get(key, (0, 0)))].strip() for key in ('plane', 'name')} == {f'{module}.plane', f'"{name}"'}:
            return source, f'{step}.{port}'
    source, _, extra = commands.insert_module(root, source, {'class': 'Geometry.Sketches.DrivenSize', 'after': module, 'expose': False,
                                                            'bindings': {'plane': f'{module}.plane', 'name': f'"{name}"'}})
    return source, f"{extra['name']}.{port}"


def lifted(root, source, bindings, editing=None):
    """The bindings with every `step.size` that names an input of a step turned into the parameter both read."""
    out = {}
    for port, text in bindings.items():
        if not isinstance(text, str) or '.' not in text:
            out[port] = text
            continue
        for module, field in {(m[1], m[2]) for m in REFERENCE.finditer(re.sub(r'"(?:[^"\\]|\\.)*"', '""', text))}:
            if module in ('inputs', 'parameters', 'configuration') or (module, field) == (editing, port):
                continue
            made = driven(root, source, module, field) or shared(root, source, module, field)
            if made:
                source, name = made
                text = re.sub(rf'(?<![\w."]){module}\.{field}(?![\w(.])', name, text)
        out[port] = text
    return source, out


def link_sizes(root, source, params):
    """size.link {sizes: [{module, field}, ...]}: the first one's value, as a parameter, in all of them."""
    from mtstudio.studio import studio_commands as commands
    sizes = [(str(row['module']), str(row['field'])) for row in params.get('sizes') or []]
    if len(sizes) < 2 or len(set(sizes)) != len(sizes):
        raise ValueError('Choose two or more different sizes to link')
    kinds = []
    for module, field in sizes:
        found = _size(root, source, module, field)
        if not found:
            raise ValueError(f'{module}.{field} is not a size that can be linked')
        kinds.append(found[0])
    if len(set(kinds)) > 1:
        raise ValueError('A length and an angle cannot be one value. Choose sizes of one kind.')
    source, name = shared(root, source, *sizes[0])
    for module, field in sizes[1:]:
        source = commands.edit_module(root, source, {'name': module, 'bindings': {field: name}})[0]
    short = name.split('.')[1]
    return source, f"Linked {', '.join('.'.join(size) for size in sizes)} as {short}", {'name': short}
