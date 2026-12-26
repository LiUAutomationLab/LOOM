"""A sketch that reads another part, kept as it is while that part changes (gap audit SK-140).

  sketch.lock     {name}: the places of its linked edges and of its plane are written into the sketch (`held`), which then stands on those. The links stay in
                  the text, so nothing has to be picked again
  sketch.unlock   {name}: it follows the part again"""
from __future__ import annotations

from mtstudio.kernel.ops.sketch import HELD_ROWS, LISTED, REFERENCE_WORDS, reference_statements


def _numbers(values) -> str:
    return ' '.join(f'{round(float(value), 12) + 0.0:.12g}' for value in values)


def lock(root, source: str, params: dict) -> tuple[str, str, dict]:
    import json
    from mtstudio.kernel.sketch import framed, plane_basis
    from mtstudio.kernel.sketch_sizes import spread
    from mtstudio.studio.part_links import _values
    from mtstudio.studio.studio_commands import _row, edit_module
    name = str(params.get('name') or '')
    row = _row(source, name)
    if row['class'] != 'Geometry.Sketches.Sketch':
        raise ValueError(f'{name} is not a flat sketch, so it cannot be locked')
    if 'held' in row['binding_spans']:
        raise ValueError(f'{name} is locked already')
    inputs = {port: value for (step, port), value in _values(root, params['source_path'], source).items() if step == name}
    if not inputs.get('plane'):
        raise ValueError(f'{name} did not build, so there is nothing to keep')
    inputs, _ = spread(inputs)
    plane = framed(inputs['plane'], inputs.get('origin'), inputs.get('horizontal'), inputs.get('offset'))
    entities = [str(text) for text in inputs.get('entities') or []]
    held = ['plane ' + _numbers([*plane['origin'], *plane['normal'], *plane_basis(plane['normal'], plane.get('xDirection'))[0]])]
    for text in entities:
        words = text.split()
        if words[:1] and words[0] in REFERENCE_WORDS:
            if words[0] == 'include':
                raise ValueError(f'{name} gives out edges of a body (include), which cannot be kept as they are: use Project or Face edges for them')
            rows = reference_statements([text], list(inputs.get('references') or []), plane, notes=[], names=[], sketch=entities, others={key: inputs.get(key) for key in LISTED},
                                        sizes=tuple(list(inputs.get(key) or []) for key in ('dimensions', 'angles', 'counts')))
            held.append(f'{words[1]} = ' + HELD_ROWS.join(rows))
    changed = edit_module(root, source, {'name': name, 'bindings': {'held': '[' + ', '.join(json.dumps(text) for text in held) + ']'}})[0]
    return changed, f'{name} stays as it is now. Unlock it to let it follow again', {'name': name}


def unlock(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.studio_commands import _row, edit_module
    name = str(params.get('name') or '')
    if 'held' not in _row(source, name)['binding_spans']:
        raise ValueError(f'{name} is not locked')
    return edit_module(root, source, {'name': name, 'bindings': {'held': None}})[0], f'{name} follows again', {'name': name}


EDIT_COMMANDS = {'sketch.lock': ('Keep a sketch that reads another part as it is now, while that part changes', 'name', lock),
                 'sketch.unlock': ('Let a locked sketch follow the other part again', 'name', unlock)}
