"""The sizes of a file that have a tolerance: its parameters, and the dimensions of its sketches (dimensioning audit DM-095, DM-156). The drawing, the stack-up and the STEP
file read them here, so a tolerance is typed once."""
from __future__ import annotations

import json
import re

from mtstudio.kernel import tolerances
from mtstudio.language.mt_source_document import mask

MOST = 24      # sizes a drawing looks up: each one is a build of the part
LIST = r'\b([A-Za-z_]\w*)\.{port}\s*=\s*\['


def _string(text: str) -> str:
    """What a quoted text says: a saved file writes \\u00b1 for the plus-minus sign."""
    try:
        return str(json.loads(text))
    except ValueError:
        return text.strip('"')


def _list_items(source: str, masked: str, module: str, port: str) -> list[tuple[int, int, str]]:
    """(start, end, text) of each entry of `module.port = [...]`."""
    found = re.search(rf'\b{re.escape(module)}\.{port}\s*=\s*\[', masked)
    if not found:
        return []
    out, depth, start = [], 0, found.end()
    for at in range(found.end(), len(masked)):
        char = masked[at]
        if char in '([{':
            depth += 1
        elif char in ')]}' and depth:
            depth -= 1
        elif char == ',' and not depth or char == ']':
            if source[start:at].strip():
                out.append((start, at, source[start:at].strip()))
            start = at + 1
            if char == ']':
                break
    return out


def toleranced_sizes(source: str, chosen: bool = False) -> list[dict]:
    """[{'name', 'size_m', 'tolerance', 'parameter' | 'at'}] of the lengths that have a tolerance. `at` is where a value typed in a sketch stands in the text.
    With `chosen` also the sketch sizes marked for the drawing (`dwg:yes`, audit DM-155), with an empty tolerance when they have none."""
    from mtstudio.kernel.sketch import SketchError, dimension_note
    from mtstudio.studio.parameter_tools import _rows, worked
    try:
        rows = _rows(source)
    except ValueError:
        return []
    values, out, named = worked(source), [], set()
    for row in rows:
        if row.get('tolerance') and row['type'] == 'Length' and row['name'] in values:
            out.append({'name': row['name'], 'size_m': values[row['name']]['si'], 'tolerance': row['tolerance'], 'parameter': row['name']})
            named.add(row['name'])
    masked = mask(source)
    for module in dict.fromkeys(re.findall(r'\b([A-Za-z_]\w*)\.entities\s*=\s*\[', masked)):
        sizes = _list_items(source, masked, module, 'dimensions')
        named_sizes = {}      # width = 80 mm: the entry of each named size, its value alone
        for start, end, text in _list_items(source, masked, module, 'sizes'):
            found = re.match(r'(\w+)\s*=\s*', text)
            if found:
                at = source.index(text, start) + found.end()
                named_sizes[found[1]] = (at, end, text[found.end():])
        for _, _, text in _list_items(source, masked, module, 'entities'):
            tokens = _string(text).split()
            if not tokens or tokens[0] != 'dim' or not ('tol:' in text or chosen and 'dwg:yes' in text):
                continue
            try:
                plain, note = dimension_note(tokens)
            except SketchError:
                continue
            plain = [re.sub(r'\*0?\.5$', '', token) for token in plain]      # a whole width across a centre line is written as half of it (DM-013)
            value = next((token for token in plain if re.fullmatch(r'#\d+', token)), None)
            size_name = next((token for token in plain[2:] if token in named_sizes), None) if value is None else None
            if not (note.get('tol') or chosen and note.get('dwg')) or (size_name is None if value is None else int(value[1:]) >= len(sizes)):
                continue
            start, end, size = named_sizes[size_name] if size_name else sizes[int(value[1:])]
            parameter = re.fullmatch(r'inputs\.(\w+)', size)
            literal = re.fullmatch(r'(\d+(?:\.\d+)?)\s*(mm|cm|m|in|ft)', size)
            if parameter and parameter[1] in named and 'dwg' in note:
                next(row for row in out if row.get('parameter') == parameter[1])['chosen'] = True
            if parameter and parameter[1] in values and parameter[1] not in named:
                named.add(parameter[1])
                out.append({'name': parameter[1], 'size_m': values[parameter[1]]['si'], 'tolerance': note.get('tol', ''), 'parameter': parameter[1], 'chosen': 'dwg' in note})
            elif literal:
                out.append({'name': f'{module} {size_name or size}', 'size_m': float(literal[1]) * tolerances.UNITS[literal[2]], 'tolerance': note.get('tol', ''), 'at': (start, end), 'chosen': 'dwg' in note})
    if chosen:      # the other sizes a person marked for the drawing (DM-155)
        from mtstudio.studio.model_sizes import marked, model_sizes
        names = marked(source)
        for row in model_sizes(source) if names else ():
            if row['name'] not in names:
                continue
            held = next((other for other in out if other['name'] == row['name'] and other.get('parameter') == row.get('parameter') or 'at' in row and other.get('at', (None,))[0] == row['at'][0]), None)
            if held:
                held['chosen'] = True
            else:
                out.append({**row, 'tolerance': '', 'chosen': True})
    return out


def moved(source: str, row: dict, delta_m: float) -> str:
    """The file with one of these sizes `delta_m` longer."""
    size = f'{(row["size_m"] + delta_m) * 1000:.9g} mm'
    if 'parameter' in row:
        from mtstudio.studio.studio_commands import _declare
        source = re.sub(r'(\bparameter\s+\w+\s+' + re.escape(row['parameter']) + r'\b[^;"]*?)tolerance\s+"[^"]*"\s*', r'\1', source, count=1)
        return _declare(source, row['parameter'], '', size)
    start, end = row['at']
    return source[:start] + size + source[end:]


def for_drawing(root, path: str, source: str) -> tuple[list[dict], list[str]]:
    """(the toleranced sizes with the part built a little larger in each, warnings)."""
    from mtstudio.kernel.geometry_export import evaluated_meshes
    from mtstudio.studio.model_sizes import marked
    rows, said = toleranced_sizes(source, chosen=True), []
    known = {row['name'] for row in rows}
    said += [f'{name} is marked for the drawing but is no longer a length typed in the model. Mark it again, or take the mark off' for name in marked(source) if name not in known]
    if len(rows) > MOST:
        said.append(f'{len(rows)} sizes have a tolerance or are marked for the drawing. The drawing shows the first {MOST}.')
        rows = rows[:MOST]
    for row in rows:
        row['delta_m'] = max(row['size_m'] * 0.004, 2e-6)
        try:
            row['meshes'] = evaluated_meshes(root, path, moved(source, row, row['delta_m']))[0]
        except (ValueError, KeyError):
            row['meshes'] = []
    return rows, said
