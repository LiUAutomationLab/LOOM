"""Write the process a person picks for a part into its MT code (Production > Build): the part's Process property, a Geometry.Operations.SetProperty step
in the part's own file, or in the model when the part is drawn there. Only a pick calls this; the table and its suggestions write nothing."""
from __future__ import annotations

import re

SET = 'Geometry.Operations.SetProperty'


def with_process(root, source: str, step: str, process: str) -> str:
    """The text with `process` as the Process property of what `step` makes. A Process property set at that step, or further back, is changed."""
    from mtstudio.studio.studio_commands import _method, _row, _rows, _unique, edit_module, insert_module
    rows = _rows(source)
    value = '"' + process + '"'
    bound = lambda row, port: source[slice(*row['binding_spans'][port])].strip() if port in row['binding_spans'] else ''
    at = step
    for _ in range(20):      # back through the steps that only pass the solid on
        row = rows.get(at)
        if not row or row['class'] != SET:
            break
        if bound(row, 'name') == '"Process"':
            return edit_module(root, source, {'name': at, 'bindings': {'value': value}})[0]
        found = re.fullmatch(r'(\w+)\.\w+', bound(row, 'solid'))
        if not found:
            break
        at = found[1]
    _row(source, step)      # raises when the name stands for several steps, one in each branch
    if step not in rows:
        raise ValueError(f'The step {step} is not in the MT code.')
    outputs = [port for port in _method(root, rows[step]['class']).get('outputs', []) if port['type'] in ('Solid', 'List<Solid>')]
    if len(outputs) != 1 or outputs[0]['type'] != 'Solid':
        raise ValueError(f'{step} makes more than one solid. Add a Property step named Process to the part you mean (Design > Property).')
    port = outputs[0]['name']
    name = _unique(source, None, 'Geometry.Operations.SetProcess')
    changed = insert_module(root, source, {'class': SET, 'name': name, 'after': step, 'keepOutputs': True,
                                           'bindings': {'solid': f'{step}.{port}', 'name': '"Process"', 'value': value}})[0]
    start, end = _rows(changed)[name]['binding_spans']['solid']
    reads = re.compile(rf'(?<![\w.])((?:steps|algorithm)\.)?{re.escape(step)}\.{re.escape(port)}\b(?!\s*=(?!=))')      # what reads it, not the line that gives a step its own input
    moved = lambda text: ''.join(piece if index % 2 else reads.sub(lambda m: f'{m[1] or ""}{name}.solid', piece)
                                 for index, piece in enumerate(re.split(r'("(?:[^"\\\n]|\\.)*"|//[^\n]*|/\*.*?\*/)', text, flags=re.S)))
    return moved(changed[:start]) + changed[start:end] + moved(changed[end:])


def choose(root, payload: dict) -> dict:
    """{source_path, item, part, process, query}: the process written for the row `item` of the product table. {written: [{path, before, hash}], process}."""
    from mtstudio.kernel.geometry_build import build_rows
    from mtstudio.kernel.geometry_export import evaluated_meshes
    from mtstudio.kernel.process_choices import places_of
    process = str(payload.get('process') or '')
    meshes, _ = evaluated_meshes(root, payload['source_path'])
    rows, _, _ = build_rows(meshes, query=payload.get('query') or {}, root=root)
    row = next((row for row in rows if row['item'] == str(payload.get('item')) and row['part'] == str(payload.get('part'))), None)
    if row is None:
        raise ValueError('The model has changed since this table was made. Open the product table again.')
    if process not in [word for word, _ in row['offers']]:
        raise ValueError(f'{process or "Nothing"} is not one of the choices for {row["part"]}.')
    steps: dict[str, list[str]] = {}
    for path, step in places_of(row['bodies'], range(len(row['bodies'])), payload['source_path'], root):
        steps.setdefault(path, []).append(step)
    texts = {}
    for path, names in steps.items():
        if not path.startswith('User Library/'):
            raise ValueError(f'{path} is in a locked part of the library, so the process is not written. Copy the project to change it.')
        texts[path] = before = _read(root, path)
        for step in names:
            before = with_process(root, before, step, process)
        steps[path] = before
    return {'process': process, 'part': row['part'], 'written': _write(root, [(path, texts[path], steps[path]) for path in steps])}


def undo(root, payload: dict) -> dict:
    """{written: as `choose` gave it}: each file back as it was, only while it is still as the pick left it."""
    from mtstudio.studio.studio_source_editing import content_hash
    changes = []
    for row in payload['written']:
        now = _read(root, row['path'])
        if content_hash(now) != row['hash']:
            raise ValueError(f"{row['path']} has changed since, so it is left as it is.")
        changes.append((row['path'], now, row['before']))
    return {'written': _write(root, changes)}


def _read(root, path: str) -> str:
    from mtstudio.studio.studio_source_editing import read_source, source_path
    return read_source(source_path(root, path))


def _write(root, changes) -> list[dict]:
    """Save each (path, before, after); when one is refused, those already saved go back."""
    from mtstudio.studio.studio_source_editing import content_hash, save_source
    from mtstudio.studio.studio_versions import checkpoint_after_save
    done = []
    try:
        for path, before, after in changes:
            save_source(root, path, after, content_hash(before))
            done.append((path, before, after))
    except (ValueError, OSError):
        for path, before, after in reversed(done):
            save_source(root, path, before, content_hash(after))
        raise
    for path, _, _ in done:
        checkpoint_after_save(root, path)
    return [{'path': path, 'before': before, 'hash': content_hash(_read(root, path))} for path, before, _ in done]
