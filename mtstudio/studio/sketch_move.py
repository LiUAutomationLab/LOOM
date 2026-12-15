"""Move a sketch to a face clicked in the 3D view (gap audit SK-006): the plane of the face is written for the person, where it has to stand."""
from __future__ import annotations

import re
from pathlib import Path


def tangent_at(root: Path, payload: dict) -> dict:
    """{origin, normal} of the plane touching the face of `module`'s solid at the click `point` (metres), worked out on the exact face and not on the drawn
    triangles: the editor draws on the plane the file will have (gap audit SK-003)."""
    from mtstudio.kernel.geometry_construct import surface_point
    from mtstudio.kernel.geometry_kernel import _unique_faces, build_shape
    from mtstudio.kernel.geometry_mechanism import _nearest
    from mtstudio.studio.joint_frames import solid_build
    from mtstudio.studio.studio_commands import _face_plane
    params = payload.get('params') or {}
    made = _face_plane(root, payload['source'], {**params, 'curved': True})
    if not made['class'].endswith('TangentPlane'):
        raise ValueError('That face belongs to no feature of this file. Click a face of a body made here')
    built, _ = solid_build(root, payload['source_path'], payload['source'], made['bindings']['solid'])
    if built is None:
        raise ValueError(f"{made['bindings']['solid']} does not build, so there is no face to touch")
    shape, at = build_shape(built['build']), [float(value) for value in params['point']]
    origin, normal = surface_point(_nearest(shape, _unique_faces(shape), at)[0], at)
    return {'origin': origin, 'normal': normal}


def move_to_face(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """The sketch `name` on the plane of the face {point, normal, module}. The face may belong to a step made after the sketch: the sketch then goes
    after that step, unless something in between already uses it. A face of a solid made from the sketch itself is refused."""
    from mtstudio.studio.studio_commands import _face_plane
    name, face = str(params.get('name') or ''), params.get('face') or {}
    _own_sketch(source, name)
    if not face.get('point') or not face.get('normal'):
        raise ValueError('Click the face the sketch goes to')
    changed, plane = _read_from(root, source, name, str(face.get('module') or ''), 'face', lambda: _face_plane(root, source, face), 'plane', '{}.plane')
    return changed, f'Moved {name} to the face', {'name': name, 'plane': plane}


def _own_sketch(source, name):
    from mtstudio.studio.studio_commands import _rows
    rows = _rows(source)
    if name not in rows or not rows[name]['class'].startswith('Geometry.Sketches.'):
        raise ValueError(f"There is no sketch called '{name}'")
    return rows[name]


def set_frame(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """The sketch `name` with its origin on a corner or the middle of a round edge, or with its horizontal along a straight edge (gap audit SK-004).
    `origin` / `along`: {point, kind, module} of a click, {ref: 'module.port'} for a point or a line the model has, or null to take it off."""
    from mtstudio.studio.studio_commands import _delete_one, _method, _references, _rows, edit_module
    name, changed, said = str(params.get('name') or ''), source, []
    had = {port: _read_step(source, name, port) for port in ('origin', 'horizontal')}
    if _own_sketch(source, name)['class'].split('.')[-1] != 'Sketch':
        raise ValueError(f'{name} is a 3D sketch: it has no origin or horizontal of its own')
    for key, port, words in (('origin', 'origin', 'origin'), ('along', 'horizontal', 'horizontal')):
        if key not in params:
            continue
        click = params[key]
        if not click:
            changed = edit_module(root, changed, {'name': name, 'bindings': {port: None}})[0]
            said.append(f'{name} takes its {words} from its plane again')
            continue
        if click.get('ref'):
            changed = edit_module(root, changed, {'name': name, 'bindings': {port: f'[{click["ref"]}]'}})[0]
            said.append(f'The {words} of {name} is {"on" if key == "origin" else "along"} {click["ref"]}')
            continue
        kind, made = click.get('kind'), str(click.get('module') or '')
        if key == 'origin' and kind not in ('vertex', 'edge') or key == 'along' and kind != 'edge':
            raise ValueError('Click a corner or a round edge for the origin' if key == 'origin' else 'Click a straight edge for the horizontal')
        row = _rows(changed).get(made)
        solid = row and next((o['name'] for o in _method(root, row['class']).get('outputs', []) if o['type'] == 'Solid'), None)
        if not solid:
            raise ValueError('That body is not made by a feature of this file. Click a body made here')
        cls, out = ('Geometry.Curves.AxisThroughEdge', 'axis') if key == 'along' else ('Geometry.Points.PointAtVertex' if kind == 'vertex' else 'Geometry.Points.PointAtCentre', 'point')
        pick = f"Pick({', '.join(f'{float(value):.9g}' for value in click['point'])})"
        insert = {'class': cls, 'bindings': {'solid': f'{made}.{solid}', 'at': f'[{pick}]'}, **({'pickNames': params['pickNames']} if params.get('pickNames') else {})}
        changed, step = _read_from(root, changed, name, made, 'corner' if kind == 'vertex' else 'edge', lambda: insert, port, '[{}.' + out + ']')
        said.append(f'The {words} of {name} is {"on" if key == "origin" else "along"} the picked {"corner" if kind == "vertex" else "edge"} of {made} ({step})')
    if not said:
        raise ValueError('Say what to set: origin or along')
    for port, step in had.items():      # the step an earlier click made goes when nothing reads it any more
        rows = _rows(changed)
        if step in rows and step != _read_step(changed, name, port) and MADE.fullmatch(rows[step]['class'] + ' ' + step) and not _references(changed, step, rows):
            changed = _delete_one(root, changed, {'name': step})[0]
    return changed, '; '.join(said) + '. The drawing moves with it', {'name': name}


MADE = re.compile(r'Geometry\.(?:Points\.PointAtVertex point_at_vertex|Points\.PointAtCentre point_at_centre|Curves\.AxisThroughEdge axis_through_edge)_?\d*')


def _read_step(source, name, port):
    """The step the sketch's origin or horizontal is read from, or None."""
    from mtstudio.studio.studio_commands import _rows
    span = _rows(source)[name]['binding_spans'].get(port)
    found = span and re.fullmatch(r'\s*\[\s*(\w+)\.\w+\s*\]\s*', source[slice(*span)])
    return found[1] if found else None


def _read_from(root, source, name, made, what, insert, port, text):
    """(source, the new step): a step made from a click on the body of `made`, written where the sketch `name` can read it, and read by its input `port`."""
    from mtstudio.studio.output_names import _made_from
    from mtstudio.studio.studio_commands import _references, _rows, edit_module, insert_module, move_module
    rows = _rows(source)
    if made in rows and _made_from(source, made, name):
        raise ValueError(f"That {what} belongs to '{made}', which is made from this sketch. Click a {what} that is there without it")
    after = made if made in rows else None
    changed, _, extra = insert_module(root, source, {**insert(), **({'after': after} if after else {})})
    plane = extra['name']
    changed, _, _ = edit_module(root, changed, {'name': name, 'bindings': {port: text.format(plane)}})
    start = lambda key: _rows(changed)[key]['span'][0]
    if start(plane) > start(name):
        now = _rows(changed)
        first = next((key for key in sorted(_references(changed, name, now), key=start) if start(key) < start(plane)), None)
        if after and start(after) > start(name) and first:
            raise ValueError(f"The {what} belongs to '{made}', made after '{first}', which uses this sketch. Move '{first}' after '{made}' first, or click another {what}")
        changed, _, _ = move_module(root, changed, {'name': name, 'after': plane} if after and start(after) > start(name) else {'name': plane, 'before': name})
    return changed, plane
