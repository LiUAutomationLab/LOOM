"""The line list of a P&ID beside a model (audit TR-115, 2026-12-14): read from a spreadsheet, kept as `<model>.lines.csv`, and compared with the pipes.

Reading the P&ID drawing itself is not done: export its line list as a spreadsheet."""
from __future__ import annotations

import base64
import binascii
import os
import tempfile
from pathlib import Path

from mtstudio.kernel.geometry_pipe_outputs import COMPARED, COUNTED, _csv, compare_rows, line_rows, text_rows

LIMIT = 8 * 1024 * 1024
KEPT = ('line', 'size', 'from', 'to', 'tags', *COUNTED)


def list_path(root, source_path) -> Path:
    root = Path(root).resolve()
    path = (root / (os.path.splitext(str(source_path))[0] + '.lines.csv')).resolve()
    if not path.is_relative_to(root):
        raise ValueError('The model is outside the library')
    return path


def read(name, data):
    """The lines of a chosen file (.csv, .txt, .tsv, .xlsx, .xls)."""
    suffix = Path(str(name)).suffix.lower()
    if len(data) > LIMIT:
        raise ValueError('The file is over 8 MB')
    if suffix in ('.xlsx', '.xls'):
        from mtstudio.kernel.geometry_sheet_cells import sheet_rows
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f'lines{suffix}'
            path.write_bytes(data)
            rows = sheet_rows(path)
    elif suffix in ('.csv', '.txt', '.tsv'):
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = data.decode('cp1252', 'replace')      # what Excel on Windows writes
        rows = text_rows(text)
    else:
        raise ValueError('Choose a line list as a table: .csv, .xlsx or .xls. A P&ID drawing is not read')
    return line_rows(rows, Path(str(name)).name)


def posted(root, payload):
    """POST /api/p6/pipes/lines: {source_path, source?, name?, data?}. With a file it is checked against the model and then kept; without one the kept list is used."""
    source_path, problem = payload['source_path'], ''
    kept, lines = list_path(root, source_path), None
    if payload.get('data'):
        data = str(payload['data'])
        try:
            lines = read(payload.get('name') or '', base64.b64decode(data.split(',', 1)[1] if data.startswith('data:') else data, validate=True))
        except binascii.Error:
            raise ValueError('The file did not arrive whole: choose it again') from None
        if not lines:
            raise ValueError(f"{payload.get('name')} has no lines under its headings")
        if Path(str(source_path)).parts[:1] != ('User Library',):
            raise ValueError('Save the model in the User Library first: the list is kept beside it')
    elif kept.is_file():
        lines = line_rows(text_rows(kept.read_text(encoding='utf-8-sig')), kept.name)
    if lines is None:
        return {'kept': None, 'lines': 0, 'columns': COMPARED, 'rows': []}
    from mtstudio.kernel.geometry_export import evaluated_meshes
    meshes, _ = evaluated_meshes(root, source_path, payload.get('source') or None)
    rows = []
    try:
        rows = compare_rows(meshes, lines, payload.get('name') or kept.name)
    except ValueError as exc:
        if payload.get('data') and 'no pipe runs' not in str(exc):      # a list that cannot be read is not kept
            raise
        problem = str(exc)
    if payload.get('data'):
        heads = [head for head in KEPT if any(head in line for line in lines)]
        temporary = kept.with_name(kept.name + '.new')
        temporary.write_bytes(_csv(heads, [[line.get(head, '') for head in heads] for line in lines]))
        os.replace(temporary, kept)
    return {'kept': kept.name, 'lines': len(lines), 'columns': COMPARED, 'rows': rows, 'problem': problem}
