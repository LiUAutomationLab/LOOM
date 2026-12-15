"""Another part, or another configuration of it, in the place of one that is mated (gap audit 2026-12-13, AS-017, AS-030).

  component.choices   read {name?}: the parts of the library that can go in, the assembly's own project first, with their configurations
  component.replace   {name, class?, configuration?, picks?: {mate: {at, way?, entity?}}}: the part keeps its name, its place and its mates. A mate whose
                      face the new part has not is set aside (suppressed) and named in `lost`, with the part left where its other mates put it
  component.repick    {name: the mate, at, way?, entity?, side?: from | to}: a set-aside mate, or one that stands, goes onto the face clicked

module.replace, which agents and scripts use, still refuses the swap when a mate has lost its face."""
from __future__ import annotations

import re
from pathlib import Path

VARIANT = '.Variant_'


def split_class(class_name: str) -> tuple[str, str]:
    """(the file's class, the configuration put in: '' for the file as it is)."""
    base, _, code = str(class_name or '').partition(VARIANT)
    try:
        return base, bytes.fromhex(code).decode('utf-8') if code else ''
    except ValueError:
        return base, ''


def with_configuration(class_name: str, configuration: str) -> str:
    base = split_class(class_name)[0]
    return base + VARIANT + configuration.encode('utf-8').hex() if configuration else base


def configurations(root, method: dict) -> list[str]:
    from mtstudio.studio.studio_configurations import configurations_of
    try:
        text = (Path(root) / str(method.get('source_path') or '')).read_text(encoding='utf-8-sig')
    except OSError:
        return []
    return [row['name'] for row in configurations_of(text)['configurations']] if 'configurations' in text else []


def choices(root, payload: dict) -> dict:
    from mtstudio.studio import studio_commands as sc
    name, path = str((payload.get('params') or {}).get('name') or ''), str(payload.get('source_path') or '')
    project = path.split('/')[1] if path.startswith('User Library/') and path.count('/') > 1 else ''
    parts = []
    for method in sc._current_catalog(root)['methods']:
        where = str(method.get('source_path') or '')
        if not where.startswith('User Library/') or where == path or '.Variant_' in method['qualified_class'] or not any(row['type'] in ('Solid', 'List<Solid>') for row in sc._interface(method).get('outputs', [])):
            continue
        home = where.split('/')[1]
        parts.append({'class': method['qualified_class'], 'label': method['qualified_class'].rsplit('.', 1)[-1], 'project': home, 'own': home == project,
                      'configurations': configurations(root, method)})
    parts.sort(key=lambda row: (not row['own'], row['project'].lower(), row['label'].lower()))
    out = {'parts': parts}
    if name:
        base, current = split_class(sc._row(payload['source'], name)['class'])
        out.update({'name': name, 'class': base, 'configuration': current, 'configurations': configurations(root, sc._method(root, base))})
    return out


def _build(root, path, source) -> str:
    """'' when the text builds, else what stops it."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    result = authored_workspace(root, path, source)
    return str(result.get('compilation_error') or result.get('evaluation_error') or '')


def set_lost_aside(root, path: str, source: str) -> tuple[str, list[dict]]:
    """(source, [{mate, why}]): the mates that do not build suppressed one after the other, the part passed on as it stood before each."""
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.assembly_mates import is_mate
    lost = []
    while (why := _build(root, path, source)):
        found = re.search(re.escape(path) + r':(\d+):\s*(.*)', why, re.S)
        line = int(found.group(1)) if found else 0
        before = [row for row in sc.list_modules(source) if not row['suppressed'] and row['line'] <= line]
        mate = before[-1] if before else None
        if not mate or not is_mate(mate) or len(lost) > 60:
            raise ValueError(why)
        source = sc.suppress_module(root, source, {'name': mate['name'], 'bypass': True})[0]
        lost.append({'mate': mate['name'], 'why': found.group(2).strip()})
    return source, lost


def turned_faces(root, path: str, source: str, name: str) -> list[dict]:
    """[{mate, why}]: the mates of part `name` whose click now finds a flat face that looks another way: the nearest one was taken, not the one meant."""
    from mtstudio.kernel.geometry_mechanism import _apply_point, _apply_vector, entity, moves_of
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.fixed_base import part_behind
    from mtstudio.studio.mated_copies import _picks
    from mtstudio.studio.part_snap import bodies_of
    out = []
    for key, row in sc._rows(source).items():
        text = lambda port: sc.source_binding(source, row, port).strip()
        for side, body, frame, own in (('from', 'solid', 'fromFrame', 'part'), ('to', 'parent', 'toFrame', 'parent')):
            reference, picks = text(body), _picks(text(f'{side}Point'))
            if len(picks) != 1 or len(picks[0][0]) != 6 or text(f'{side}Entity').strip('"') not in ('', 'face') or part_behind(source, reference) != name:
                continue
            try:
                mesh = bodies_of(root, path, source, reference)[0][1]
                at, way = picks[0][0][:3], picks[0][0][3:]
                if text(frame).strip('"') == own:
                    pose = moves_of({'build': mesh['build']})[0]
                    at, way = _apply_point(pose, at), _apply_vector(pose, way)
                found = entity({'build': mesh['build']}, at, 'face', facing=way, name=(re.search(r'"([^"]*)"\s*\)$', picks[0][1]) or [None, None])[1])
            except (ValueError, IndexError, StopIteration):
                continue      # the build says it in its own words
            if found['kind'] == 'plane' and sum(a * b for a, b in zip(found['d'], way)) < 0.99:
                out.append({'mate': key, 'why': f'{name} has no face there that looks the same way'})
    return out


def replace(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio import studio_commands as sc
    name, path = str(params.get('name') or ''), str(params.get('source_path') or '')
    now = sc._row(source, name)['class']
    base, configuration = split_class(params.get('class') or now)
    if params.get('configuration') is not None:
        configuration = str(params['configuration']).strip()
    known = configurations(root, sc._method(root, base))
    if configuration and configuration not in known:
        raise ValueError(f'{base.rsplit(".", 1)[-1]} has no configuration {configuration!r}' + (f'. It has: {", ".join(known)}' if known else ': it has none'))
    wanted = with_configuration(base, configuration)
    trouble = _build(root, path, source)
    if trouble:
        raise ValueError(f'The assembly does not build now, so it cannot be told which mates the new part loses. Mend this first: {trouble}')
    changed, _, extra = sc.replace_module(root, source, {'name': name, 'class': wanted, 'line': params.get('line')})
    if extra['missing']:
        raise ValueError(f'Other steps read {", ".join(extra["missing"])} of {name}, and {base.rsplit(".", 1)[-1]} does not give it')
    named = set_lost_aside(root, path, changed)
    if named[1]:      # a face the mates know by name is not on the new part: the one that stands where it was is taken, as a click would find it
        from mtstudio.studio.mates_both_ways import with_clicks
        clicked = sc.replace_module(root, with_clicks(root, path, source, ('fromPoint', 'toPoint'), name), {'name': name, 'class': wanted, 'line': params.get('line')})[0]
        placed = set_lost_aside(root, path, clicked)
        named = placed if len(placed[1]) < len(named[1]) else named
    changed, lost = named
    for row in turned_faces(root, path, changed, name):
        changed = sc.suppress_module(root, changed, {'name': row['mate'], 'bypass': True})[0]
        lost.append(row)
    picks = params.get('picks') or {}
    for row in list(lost):
        if row['mate'] in picks:
            changed = repick(root, changed, {'name': row['mate'], **picks[row['mate']], 'source_path': path})[0]
            lost.remove(row)
    words = base.rsplit('.', 1)[-1] + (f' · {configuration}' if configuration else '')
    note = f'{name} is now {words}' + ('' if configuration or split_class(now)[0] != base else ' as its file has it')
    if extra['dropped']:
        note += f'. Inputs it does not have were taken out: {", ".join(extra["dropped"])}'
    if lost:
        note += f'. {len(lost)} mate{"s" if len(lost) != 1 else ""} lost {"their" if len(lost) != 1 else "its"} face and {"are" if len(lost) != 1 else "is"} set aside: {", ".join(row["mate"] for row in lost)}. Click the new face for each'
    return changed, note, {'name': name, 'lost': lost, 'dropped': extra['dropped']}


def repick(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.part_snap import _numbers, pick
    name, side = str(params.get('name') or ''), 'to' if params.get('side') == 'to' else 'from'
    at, way = _numbers(params.get('at'), 'at'), _numbers(params.get('way'), 'way')
    if at is None:
        raise ValueError(f'Click the new face for {name}')
    if name in sc._suppressed(source):
        source = sc.unsuppress_module(root, source, {'name': name})[0]
    row = sc._row(source, name)
    if f'{side}Point' not in row['binding_spans']:
        raise ValueError(f'{name} is not a mate with a clicked face on that side: edit it in its panel')
    bindings = {f'{side}Point': pick(at, way)}
    if params.get('entity') in ('face', 'edge') and f'{side}Entity' in {port['name'] for port in sc._method(root, row['class']).get('parameters', [])}:
        bindings[f'{side}Entity'] = f'"{params["entity"]}"'
    own = {'from': ('fromFrame', '"part"'), 'to': ('toFrame', '"parent"')}[side]
    if own[0] in row['binding_spans']:      # the new click is where the part is now: it is taken into the part's own coordinates again
        source = sc.edit_module(root, source, {'name': name, 'bindings': {own[0]: None}})[0]
    changed = sc.edit_module(root, source, {'name': name, 'bindings': bindings, 'framePicks': str(params.get('source_path') or '')})[0]
    return changed, f'{name} is on the face clicked', {'name': name}


READ_COMMANDS = {'component.choices': ('The parts of the library that can go in an assembly, with their configurations; with name, the configuration that part has now', 'name?', choices)}
EDIT_COMMANDS = {
    'component.replace': ('Put another part, or another configuration of it, in the place of a component: name, place and mates stay; a mate whose face is gone is set aside and named (lost)',
                          'name; class?; configuration? ("" for the file as it is); picks?: {mate: {at: [x, y, z] (m), way?, entity?}}', replace),
    'component.repick': ('Give a mate a new face: one set aside by a replace, or one that stands', 'name: the mate; at: [x, y, z] (m); way?; entity?: face | edge; side?: from (the part) | to', repick)}
