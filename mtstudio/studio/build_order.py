"""The order of the work steps a person sets (Production > Build > Work steps), kept in the descriptor of the assembly it belongs to:
`build_order ["frame", "top"];`. Only a move writes it; the parts, their places and the parts list do not change."""
from __future__ import annotations

from mtstudio.kernel.geometry_steps import ORDER, build_steps, order_of


def with_order(source: str, names: list[str]) -> str:
    """The text with this order; an empty list takes it out, and the order is worked out again."""
    from mtstudio.studio.studio_document import _store
    return _store(source, ORDER, names)


def move(root, payload: dict) -> dict:
    """{source_path, step, do, way: 'up' or 'down', query}: the step before or after its neighbour in the same assembly. With way 'reset' the order of every
    assembly of the product is worked out again. {written: [{path, before, hash}]}, as studio/process_choice.py undo takes it."""
    from mtstudio.kernel.geometry_export import evaluated_meshes
    from mtstudio.studio.process_choice import _read, _write
    way = payload.get('way')
    if way not in ('up', 'down', 'reset'):
        raise ValueError("way is 'up', 'down' or 'reset'")
    meshes, _ = evaluated_meshes(root, payload['source_path'])
    rows, _, moves = build_steps(meshes, query=payload.get('query') or {}, root=root)
    if way == 'reset':
        files = dict.fromkeys(moved['file'] for moved in moves if moved)
        texts = [(path, _read(root, path)) for path in files]
        return {'written': _write(root, [(path, text, with_order(text, [])) for path, text in texts if order_of(text)])}
    at = next((k for k, row in enumerate(rows) if str(row['step']) == str(payload.get('step')) and row['do'] == payload.get('do')), None)
    if at is None:
        raise ValueError('The model has changed since these steps were made. Open the work steps again.')
    if way not in rows[at]['move'].split():
        raise ValueError(f'This step cannot go {way}.')
    moved = moves[at]
    beside = moved['before' if way == 'up' else 'after']
    left = [name for name in moved['order'] if name not in moved['names']]
    place = left.index(beside[0]) if way == 'up' else left.index(beside[-1]) + 1
    text = _read(root, moved['file'])
    return {'written': _write(root, [(moved['file'], text, with_order(text, [*left[:place], *moved['names'], *left[place:]]))])}
