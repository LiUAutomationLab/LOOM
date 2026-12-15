"""Dragging a part that is inside a sub-assembly (gap audit 2026-12-13, AS-008; the user's choice 4C, 2026-12-14). part_drag.py asks here first.

A part that the mates of its own file leave free moves inside this one place the sub-assembly is used: the other places stay as they were. The linkage is the
one of the sub-assembly's file (linkage.py), read with the values this instance gives, so every part in there that has to follow does. Letting go writes the
numbers and starts as inputs of the file, as `component.pose` does (studio/inner_pose.py): `<mate>_start`, `<joint>_angle`, with the file's own value
as their default, and only this instance gives another.

A part that its own mates hold still takes the whole sub-assembly along (None here: part_drag moves it as one). A part held by a mate of the assembly round it
(`component.reach`, studio/mate_inside.py) says so."""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.motion import linkage as K
from mtstudio.motion import linkage_drag

START = re.compile(r'\s*(\w+)\.start\s*$')
NONE = {'List<Real>': '[]', 'Angle': '0 deg', 'Length': '0 mm'}


def _sc():
    from mtstudio.studio import studio_commands
    return studio_commands


def member_of(mesh: dict, modules: dict) -> tuple[str, str, int] | None:
    """(the component of this file, its output, the item of a list) that a shown body is, from its call chain."""
    for step in mesh.get('mt_call_chain') or []:
        parts = str(step.get('instance_path') or '').split('.')
        if len(parts) == 2 and parts[1] in modules and step.get('output_port') not in (None, '', 'solid', 'solids'):
            return parts[1], str(step['output_port']), int(mesh.get('generated_index') or 0)
    return None


def _long(text: str) -> str:
    """The file with its mates as steps, whose start can be an input; a ring of mates that only lines can hold stays as lines."""
    from mtstudio.studio.mates_both_ways import opened
    try:
        return opened(text)
    except ValueError:
        return text


def _plain(text: str, source: str) -> str | None:
    """A value as it reads without this file's parameters; None when it reads a step."""
    defaults = {row['name']: str(row.get('default') or '') for row in _sc()._config_rows(source)}
    for _ in range(12):
        found = re.search(r'\b(?:inputs|parameters|configuration)\.(\w+)', text)
        if not found:
            break
        if not defaults.get(found[1]):
            return None
        own = defaults[found[1]].strip()
        text = text[:found.start()] + (own if re.fullmatch(r'-?[\d.]+\s*\w*|"[^"]*"|\[[^\[\]]*\]|\w+', own) else f'({own})') + text[found.end():]
    return None if re.search(r'"[^"]*"|[A-Za-z_]\w*\.[A-Za-z_]', re.sub(r'"[^"]*"', '', text)) else text


class Inside:
    """One instance of a sub-assembly: its file's linkage with the values given here, and where it stands in this file."""

    def __init__(self, root, source_path, source, name):
        from mtstudio.motion.viewport import rigid_fit
        from mtstudio.studio.assembly_levels import is_subassembly
        from mtstudio.studio.part_levels import _read
        sc = _sc()
        self.root, self.path, self.source, self.name = Path(root), source_path, source, name
        self.ready, self.reaches = False, {}
        if '.Variant_' in sc._row(source, name)['class']:
            return
        method = is_subassembly(root, source, name)
        self.inner_path = method['source_path']
        self.raw, text = _read(self.root / self.inner_path)
        self.text = _long(text)
        text, known = self.text, {row['name'] for row in sc._config_rows(self.text)}
        for port, (a, b) in sc._row(source, name)['binding_spans'].items():
            if port not in known:
                continue
            given = source[a:b].strip()
            if step := START.match(given):
                self.reaches[port] = step[1]
                continue
            given = _plain(given, source)
            if given is None:
                return
            text = sc._declare(text, port, '', given)
        self.given = text
        self.outer = K.of_source(root, source_path, source)
        self.inner = K.of_source(root, self.inner_path, text)
        modules = {row['name']: row for row in sc.list_modules(source)}
        mine = {member_of(mesh, modules): mesh for mesh in self.outer.meshes}
        self.shown = {}      # mesh of the sub-assembly's file -> the mesh here
        for mesh in self.inner.meshes:
            found = re.match(r'geometry_mt_outputs\.(\w+?)(?:\[(\d+)\])?$', str(mesh['id']))
            here = mine.get((name, found[1], int(found[2] or 0))) if found else None
            if here:
                self.shown[str(mesh['id'])] = here
        held = {key[:-len('_start')] for key in self.reaches if key.endswith('_start')}
        self.place = None
        for body in self.inner.bodies:      # where the file's origin is here: told by a part that stands the same in both
            if any(relation['a'] == self.inner.index.get(body['key']) and relation['name'] in held for relation in self.inner.relations):
                continue
            for mesh in body['meshes']:
                if mesh in self.shown and self.place is None:
                    own = next(row for row in self.inner.meshes if str(row['id']) == mesh)
                    fit = rigid_fit(own.get('vertices') or [], self.shown[mesh].get('vertices') or [])
                    self.place = None if fit is None else linkage_drag._four(fit)
        self.ready = self.place is not None

    def mesh(self, shown) -> str | None:
        return next((own for own, mesh in self.shown.items() if str(mesh['id']) == str(shown)), None)

    def into(self, move):
        return linkage_drag._three(K._inverse(self.place) @ linkage_drag._four(move) @ self.place)

    def out(self, move):
        return linkage_drag._three(self.place @ linkage_drag._four(move) @ K._inverse(self.place))

    def poses(self, poses: dict) -> dict:
        return {str(self.shown[own]['id']): self.out(move) for own, move in poses.items() if own in self.shown}

    def params(self, params: dict) -> dict:
        turned = {key: {self.mesh(mesh): self.into(move) for mesh, move in params[key].items() if self.mesh(mesh)} for key in ('from', 'poses') if params.get(key)}
        return {**params, 'mesh': self.mesh(params.get('mesh')), **turned}


def _inside(root, source_path, source, mesh_id) -> tuple[Inside | None, str | None]:
    """(the instance the body is in, the mesh in its own file), or (None, None) when it is no part of a sub-assembly that can be read."""
    from mtstudio.motion.part_drag import _mesh, _modules
    modules = _modules(source)
    if all(str(row.get('class')).startswith(('Geometry.', 'Collections.')) for row in modules.values()):
        return None, None
    mesh = _mesh(K.of_source(root, source_path, source).meshes, mesh_id) or {}
    found = member_of(mesh, modules)
    if not found:
        return None, None
    inside = Inside(root, source_path, source, found[0])
    own = inside.mesh(mesh_id) if inside.ready else None
    return (inside, own) if own else (None, None)


def drag(root, source_path, source, params, matrix) -> dict | None:
    """Where the parts inside the sub-assembly go for this drag, or None: the part takes the whole sub-assembly along, or is in none."""
    try:
        inside, own = _inside(root, source_path, source, params.get('mesh'))
    except (ValueError, KeyError, OSError):      # not a sub-assembly, or its file does not build alone
        return None
    if inside is None:
        return None
    body = linkage_drag.body_of(inside.inner, own)
    for key, step in inside.reaches.items():
        if any(f'{relation["name"]}_start' == key and relation['a'] == body for relation in inside.inner.relations):
            why = f'{inside.inner.bodies[body]["name"]} in {inside.name} is held by {step}, a mate of this assembly: move the part it goes onto, or take that mate away'
            return {'ok': True, 'module': step, 'poses': {}, 'matrix': K.IDENTITY, 'fraction': 0.0, 'stopped': True, 'contact': '', 'kind': 'joint', 'holders': [step], 'why': why}
    reply = linkage_drag.drag(root, inside.inner_path, inside.given, inside.params(params), inside.into(matrix), _Around(inside))
    if reply is None or reply['kind'] == 'joint':
        return None
    return {**reply, 'poses': inside.poses(reply['poses']), 'matrix': inside.out(reply['matrix']), 'inside': inside.name}


class _Around:
    """What the parts inside run into: the bodies of the whole assembly, as it shows them."""

    def __init__(self, inside):
        self.inside = inside
        self.label = {str(mesh['id']): str(mesh.get('label') or mesh['id']) for mesh in inside.outer.meshes}

    def hits(self, linkage):
        return linkage_drag._contact(self.inside.outer, lambda state: self.inside.poses(linkage_drag.carried(linkage, state)))


def _kind(text: str) -> str:
    return 'List<Real>' if text.startswith('[') else 'Angle' if text.endswith('deg') else 'Length'


def _opened(text: str, before: str, after: str) -> tuple[str, dict]:
    """(the sub-assembly's text with an input for each value the drag changed, {input: the new value}). `before` and `after`: the text the drag was worked out on."""
    from mtstudio.studio.assembly_levels import set_bindings
    sc, gives = _sc(), {}
    was, now = ({row['name']: str(row.get('default') or '').strip() for row in sc._config_rows(one)} for one in (before, after))
    gives.update({name: value for name, value in now.items() if was.get(name) != value})
    old, new = sc._rows(before), sc._rows(after)
    for step, row in new.items():
        for port in {*row['binding_spans'], *old[step]['binding_spans']}:
            read = [source[slice(*rows[step]['binding_spans'][port])].strip() if port in rows[step]['binding_spans'] else '' for source, rows in ((before, old), (after, new))]
            if read[0] == read[1]:
                continue
            if named := re.fullmatch(r'inputs\.(\w+)', read[0]):
                gives[named[1]] = read[1] or NONE[_kind(now.get(named[1]) or '[')]
                continue
            kind = _kind(read[1] or read[0])
            if read[0] and not re.fullmatch(r'\[[-+.\deE,\s]*\]|-?[\d.]+\s*(?:deg|mm)', read[0]):
                raise ValueError(f'{step}.{port} reads {read[0]}: move {step} in its own file')
            key = f'{step}_{port}'
            text = set_bindings(sc._declare(text, key, kind, read[0] or NONE[kind]), step, {port: f'inputs.{key}'})
            gives[key] = read[1] or NONE[kind]
    return text, gives


def write(root, source_path, source, params, matrix) -> tuple[str, str, dict] | None:
    """(this file with the instance's own values, what was done, {name}), or None when the part is moved another way. The sub-assembly's file gets
    the inputs it lacks; it is put back as it was when another place that uses it would change."""
    from mtstudio.studio.assembly_levels import boxes, set_bindings
    from mtstudio.studio.mates_both_ways import closed
    from mtstudio.studio.part_levels import _write
    found = drag(root, source_path, source, {**params, 'contact': False, 'from': params.get('poses')}, matrix)
    if found is None:
        return None
    if found['kind'] == 'joint':
        raise ValueError(found['why'])
    inside, own = _inside(root, source_path, source, params['mesh'])
    done = linkage_drag.write(root, inside.inner_path, inside.given, inside.params(params), inside.into(matrix))
    if done is None:
        raise ValueError(f'The mates inside {inside.name} cannot be given another position from here: move the part in its own file')
    opened, gives = _opened(inside.text, inside.given, done[0])
    changed = set_bindings(source, inside.name, gives)
    target = inside.root / inside.inner_path
    if opened != inside.text:
        standing = boxes(root, source_path, source)
        try:
            _write(target, closed(root, inside.inner_path, inside.raw.decode('utf-8-sig').replace('\r\n', '\n'), opened), inside.raw)
            if boxes(root, source_path, source) != standing:
                raise ValueError(f'{inside.name} would change where it is used, so nothing was changed: move the part in its own file')
            _stands(root, source_path, changed, inside, params, found)
        except Exception:
            target.write_bytes(inside.raw)
            raise
    else:
        _stands(root, source_path, changed, inside, params, found)
    body = inside.inner.bodies[linkage_drag.body_of(inside.inner, own)]['name']
    return changed, f'Dragged {body} in {inside.name}. Only this {inside.name} changes', {'name': inside.name}


def _stands(root, source_path, changed, inside, params, found) -> None:
    """Refused when the built parts do not stand where they were shown."""
    from mtstudio.motion import assembly_study as study
    from mtstudio.motion.part_drag import _mesh, _travel
    from mtstudio.motion.viewport import rigid_fit
    built = study._build(root, source_path, changed)
    if not built['meshes']:
        raise ValueError(built['error'] or 'The model does not build with that position')
    for mesh in inside.shown.values():
        want = linkage_drag._four((params.get('poses') or found['poses']).get(str(mesh['id'])) or K.IDENTITY)
        after = _mesh(built['meshes'], mesh['id'])
        fit = rigid_fit(mesh.get('vertices') or [], after.get('vertices') or []) if after else None
        size = max(mesh['bounds'][i + 3] - mesh['bounds'][i] for i in range(3))
        if fit is None or _travel(linkage_drag._three(linkage_drag._four(fit) @ K._inverse(want)), after) > 1e-4 + 1e-3 * size:
            raise ValueError(f'The mates inside {inside.name} put {mesh.get("label") or mesh["id"]} elsewhere, so nothing was changed')
