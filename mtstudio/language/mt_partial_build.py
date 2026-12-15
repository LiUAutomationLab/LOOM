"""An assembly with one bad mate or one bad part still shows the others (gap audit AS-082 and AS-083, 2026-12-13).

One failure gave no shapes at all, so nothing else could be worked on until it was mended, and a file opened that way showed nothing. Now a mate
or joint that fails leaves its part where it was, the steps after it go on from there, and every output that can be made is shown. The build is
still a failed build: it carries its error, so an export or an agent does not take the picture for a finished model.
"""
from __future__ import annotations

PLACES = ('Geometry.Joints.', 'Geometry.Assembly.Mate')


def left_in_place(runtime, statement, context):
    """What a failed mate or joint hands on: the part it was to move, as it was given. None when it is no mate, or the part itself is missing."""
    from mtstudio.language.mt_composites import method_class
    from mtstudio.language.mt_compute import Datum
    if statement.get('kind') != 'module' or not str(statement.get('class')).startswith(PLACES):
        return None
    arguments, given = statement['bindings'], {}
    for port in ('solid', 'solids', 'parts'):
        if port in arguments:
            try:
                given[port] = runtime.expression(arguments[port], context)
            except (ValueError, KeyError, TypeError):
                return None
    bodies = next((given[port] for port in ('solids', 'parts') if port in given and given[port].value), None)
    first = given.get('solid') or (bodies.value[0] if bodies else None)
    if first is None:
        return None
    kept = {}
    for output in method_class(runtime.catalog, statement['class'])['method_signature']['outputs']:
        if output['type'] == 'Solid' and output['name'] == 'solid':
            kept['solid'] = first
        elif output['type'] == 'List<Solid>':
            kept[output['name']] = bodies if bodies is not None else Datum('List<Solid>', [first])
    return Datum('Record', kept) if kept else None


BODY_PORTS = ('solid', 'base', 'body', 'target', 'targets', 'solids', 'parts')      # what a feature works on, the main one first


def part_before(runtime, definition, env):
    """The bodies of a part with a failed step (gap audit SK-124), {name: value}: what does build, and for an output that waits for the failed step the
    body as it was before it, or the bodies that were to be joined. {} when nothing solid was made yet. The names past the part's own outputs are in
    `extra`: [(name, the output it stands for)]."""
    from mtstudio.language.mt_composites import method_class
    from mtstudio.language.mt_compute import Datum
    rows = {row['id']: row for row in definition.get('mt_body') or [] if row.get('kind') == 'module'}
    lets = {row['id']: row['expression'] for row in definition.get('mt_body') or [] if row.get('kind') == 'let' and row.get('id')}

    def read(node):
        """The bodies an expression gives, or the ones it would have been made from."""
        try:
            value = runtime.expression(node, env)
        except (ValueError, KeyError, TypeError):
            value = None
        if value is not None:
            return [value] if value.type == 'Solid' else list(value.value) if value.type == 'List<Solid>' else []
        if node.get('kind') == 'list':
            return [body for item in node['items'] for body in read(item)]
        if node.get('kind') == 'index':
            return []
        return before(node['path']) if node.get('kind') == 'ref' else []

    def before(path):
        path = [name for name in path if name not in ('geometry', 'algorithm')]
        name = path[0] if path else ''
        if name in seen:      # its bodies are shown already
            return []
        seen.add(name)
        if name in lets:
            return read(lets[name])
        row = rows.get(name)
        if row is None:
            return []
        signature = method_class(runtime.catalog, row['class'])['method_signature']
        ports = {port['name'] for port in [*signature['value_inputs'], *signature['geometry_inputs']] if port['type'] in ('Solid', 'List<Solid>')}
        if row['class'].endswith('Union'):      # what was to be joined: every body of it that is there
            return [body for port in ('target', 'tool', 'tools') if port in row['bindings'] for body in read(row['bindings'][port])]
        for port in BODY_PORTS:
            if port in ports and port in row['bindings']:
                found = read(row['bindings'][port])
                if found:
                    return found
        return []
    made, extra, shown = {}, [], []
    for output in definition['method_signature']['outputs']:
        if output['type'] not in ('Solid', 'List<Solid>') or not output.get('source'):
            continue
        seen: set = set()
        bodies = [body for body in read({'kind': 'ref', 'path': [output.get('source_namespace', 'geometry'), *output['source'].split('.')]})
                  if not any(body is other for other in shown)]
        shown += bodies
        if output['type'] == 'List<Solid>' and bodies:
            made[output['name']] = Datum('List<Solid>', bodies)
            continue
        for number, body in enumerate(bodies):
            name = output['name'] if not number else f'{output["name"]}_{number + 1}'
            made[name] = body
            if number:
                extra.append((name, output['name']))
    return made, extra


def partial_outputs(runtime, signature, env):
    """The outputs of a failed assembly that can be made all the same, {name: value}."""
    from mtstudio.language.mt_compute import cast
    made = {}
    for output in signature['outputs']:
        if output['type'] not in ('Solid', 'List<Solid>', 'Surface') or not output.get('source'):
            continue
        node = {'kind': 'ref', 'path': [output.get('source_namespace', 'geometry'), *output['source'].split('.')]}
        try:
            made[output['name']] = cast(runtime.expression(node, env), output['type'])
        except (ValueError, KeyError, TypeError):
            continue
    return made


def carried(exc, name):
    """What a build error, or one of those it was raised from, carries under `name`."""
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if getattr(exc, name, None) is not None:
            return getattr(exc, name)
        exc = exc.__cause__ or exc.__context__
    return None
