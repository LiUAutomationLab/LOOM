"""Every size typed in a file, the ones marked for its drawing (dimensioning audit DM-155), and the size behind a dimension of a drawing (DM-158).

A dimension on a sheet is measured on the finished part, so nothing on the sheet says what made it. The size behind it is found by trying: each typed size with the same value is
made a little larger, the sheet is drawn again, and the one that changes the dimension is it."""
from __future__ import annotations

import re

from mtstudio.kernel import tolerances
from mtstudio.language.mt_source_document import mask

KEY = 'drawingSizes'      # in the descriptor: ["width", "box.sizeY"]
PLAIN = re.compile(r'(\d+(?:\.\d+)?)\s*(mm|cm|m|in|ft)')
NUMBER = re.compile(r'\d+(?:\.\d+)?')
TRIES = 12


def model_sizes(source: str) -> list[dict]:
    """[{'name', 'size_m', 'parameter' | 'at'}] of the lengths typed in a file: parameters, inputs of steps, and the sizes of sketches."""
    from mtstudio.studio.size_tolerances import _list_items
    from mtstudio.studio.studio_commands import _config_rows, _rows
    out, literal = [], lambda text: (found := PLAIN.fullmatch(text.strip())) and float(found[1]) * tolerances.UNITS[found[2]]
    for row in _config_rows(source):
        value = literal(str(row.get('default') or ''))
        if row['type'] == 'Length' and value:
            out.append({'name': row['name'], 'size_m': value, 'parameter': row['name']})
    masked = mask(source)
    for module, row in _rows(source).items():
        for field, (start, end) in row.get('binding_spans', {}).items():
            text = source[start:end]
            value = literal(text)
            if value:
                lead = len(text) - len(text.lstrip())
                out.append({'name': f'{module}.{field}', 'size_m': value, 'at': (start + lead, start + len(text.rstrip()))})
        for start, end, text in [*_list_items(source, masked, module, 'sizes'), *_list_items(source, masked, module, 'dimensions')]:
            named = re.match(r'(\w+)\s*=\s*', text)
            body = text[named.end():] if named else text
            value = literal(body)
            if value:
                at = source.index(text, start) + (named.end() if named else 0)
                out.append({'name': f'{module}.{named[1]}' if named else f'{module} {body.strip()}', 'size_m': value, 'at': (at, at + len(body.rstrip()))})
    return out


# ------------------------------------------------------------------ marked for the drawing
def marked(source: str) -> list[str]:
    """The names of the sizes a person marked for the drawing."""
    from mtstudio.studio.studio_document import STRING, _read_block, _unquote
    try:
        return [_unquote(text) for text in STRING.findall(_read_block(source, 'descriptor').get(KEY) or '')]
    except ValueError:
        return []


def set_marked(root, source: str, params: dict) -> tuple[str, str, dict]:
    """size.on_drawing {name, on}: a length of the model placed first on its drawing, or not any more."""
    from mtstudio.studio.studio_document import _store
    name, on = str(params.get('name') or '').strip(), params.get('on') is not False
    if on and not any(row['name'] == name for row in model_sizes(source) if ' ' not in row['name']):
        raise ValueError(f'{name or "This"} is not a length typed in this file. Mark the size it is worked out from')
    names = [row for row in marked(source) if row != name] + ([name] if on else [])
    return _store(source, KEY, names), f'{name} is {"placed first" if on else "not placed first"} on the drawing', {}


def renamed(source: str, old: str, new: str) -> str:
    """A step or a parameter with another name keeps its marks."""
    names = marked(source)
    after = [new if name == old else new + name[len(old):] if name.startswith(old + '.') else name for name in names]
    if after == names:
        return source
    from mtstudio.studio.studio_document import _store
    return _store(source, KEY, after)


# ------------------------------------------------------------------ the size behind a dimension of a sheet
def _stem(role):
    """'dim:x' of 'view:V1:dim:x:90': what a dimension is of, without the view it is in and its value (both can differ on the sheet of a trial)."""
    return re.sub(r':-?\d+(\.\d+)?$', '', re.sub(r'^view:[^:]+:', '', str(role or '')))


def _said(sheet, role, loose=False):
    return [item['text'] for item in sheet['items'] if item['kind'] == 'text' and (_stem(item.get('role')) == _stem(role) if loose else item.get('role') == role)]


def behind(root, payload: dict) -> dict:
    """payload {source_path?, source, role, text}: the typed sizes of the model that make the dimension `text` with that role on the sheet.
    {'model', 'sizes': [{'name', 'value', 'shown'}]}; ValueError in words when there is none."""
    from pathlib import Path
    from mtstudio.studio.size_tolerances import moved
    from mtstudio.studio.studio_drawings import _sheet_of, compose_subject
    role, text = str(payload.get('role') or ''), str(payload.get('text') or '')
    reply, sheet = _sheet_of(root, payload.get('source_path') or None, payload['source'])
    if text not in _said(sheet, role):
        raise ValueError('Double-click a size on the sheet')
    path = reply['subject_path']
    model = (Path(root) / path).read_text(encoding='utf-8-sig')
    values = [float(number) / 1000 for number in NUMBER.findall(text)]
    near = lambda size, value: abs(size - value) <= 6e-7
    tried, found = 0, []
    for row in model_sizes(model):
        if not any(near(row['size_m'], value * times) for value in values for times in (1, 2, 0.5)) or tried >= TRIES:
            continue
        tried += 1
        delta = max(row['size_m'] * 0.004, 2e-5)
        try:
            other = compose_subject(root, payload['source'], payload.get('source_path') or None, moved(model, row, delta))
        except (ValueError, KeyError):
            continue
        now = _said(other, role, loose=True)
        grown = [value + delta * times for value in values for times in (1, 2, 0.5)]
        if text not in now and any(abs(float(number) / 1000 - size) <= 6e-7 for words in now for number in NUMBER.findall(words) for size in grown):
            found.append({'name': row['name'], 'value': f'{row["size_m"] * 1000:.6g} mm', 'shown': text})
    if not found:
        raise ValueError('No typed size makes this one: it is worked out from others. Change it in the model')
    return {'model': path, 'sizes': found}


def change(root, payload: dict) -> dict:
    """payload {model, name, from, to}: the size `name` of the saved model `from` -> `to` (text with a unit, mm when it has none), saved."""
    from mtstudio.studio.size_tolerances import moved
    from mtstudio.studio.studio_source_editing import content_hash, read_source, save_source, source_path
    typed = re.fullmatch(r'(\d+(?:[.,]\d+)?)\s*(mm|cm|m|in|ft)?', str(payload.get('to') or '').strip())
    if not typed or not float(typed[1].replace(',', '.')):
        raise ValueError('Type a length above 0, such as 25 or 25 mm')
    path = str(payload['model'])
    model = read_source(source_path(root, path))
    row = next((row for row in model_sizes(model) if row['name'] == payload.get('name')), None)
    if row is None or f'{row["size_m"] * 1000:.6g} mm' != payload.get('from'):
        raise ValueError('The model changed since this sheet was drawn. Draw it again first')
    size = float(typed[1].replace(',', '.')) * tolerances.UNITS[typed[2] or 'mm']
    made = moved(model, row, size - row['size_m'])
    if 'parameter' in row:      # a trial takes the tolerance out (its limits are not the point there); a change keeps it
        from mtstudio.studio.studio_commands import _declare, _in_unit_of
        made = _declare(model, row['parameter'], '', _in_unit_of(model, row['parameter'], f'{size * 1000:.9g} mm'))
    from mtstudio.kernel.geometry_export import evaluated_meshes
    meshes, said = evaluated_meshes(root, path, made)
    if not meshes:
        raise ValueError(f'The model does not build with that size, so nothing changed{": " + said[0] if said else ""}')
    return {'saved': save_source(root, path, made, content_hash(model)), 'model': path, 'warnings': said}
