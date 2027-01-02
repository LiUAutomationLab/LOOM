"""Read-only tables and lists of a model, so an agent quotes real numbers from the model it is working on and does not guess them.

Asked for by the Fabricate and Drawing workspaces (docs/harness/needs/): the bills and lists the workspaces already export, and the drawing's feature list.

  table.read      one table of a model or of the open draft: bom, cutlist, cutplan, weldtable, linelist, spoollist, supportlist, wirelist, harnessbill, tubebends, bends,
                  sheetcheck, routecheck, fastenercheck, strengthcheck, cost, nestcsv. Rows as the workspace writes them.
  table.threads   the standard thread table (reference data: no model needed), for one size or all
  drawing.features  what a drawing of the model must size: each feature with the coordinates, holes, circles, arcs and notes it needs, and what could not be checked
  plane.side      where an offset plane lands against the solids of the model, so a sign error shows before anything is built on it

They read the draft when one is open for that path, else the file, and never write.
"""
from __future__ import annotations

import csv
import io
from pathlib import Path

from mtstudio.harness.tools import Param, Tool, ToolError, model_path, register, result, source

ROWS = 60
TABLES = {
    'bom': ('mtstudio.kernel.geometry_export', 'bill_of_materials'), 'cost': ('mtstudio.kernel.geometry_export', 'cost_estimate'),
    'cutlist': ('mtstudio.kernel.geometry_frame', 'cut_list'), 'cutplan': ('mtstudio.kernel.geometry_frame', 'cut_plan'), 'weldtable': ('mtstudio.kernel.geometry_frame', 'weld_table'),
    'linelist': ('mtstudio.kernel.geometry_pipefit', 'line_list'), 'spoollist': ('mtstudio.kernel.geometry_pipe_outputs', 'spool_list'), 'supportlist': ('mtstudio.kernel.geometry_pipe_outputs', 'support_list'), 'wirelist': ('mtstudio.kernel.geometry_harness', 'wire_list'), 'harnessbill': ('mtstudio.kernel.geometry_harness', 'harness_bill'),
    'tubebends': ('mtstudio.kernel.geometry_tube', 'tube_bends'), 'bends': ('mtstudio.kernel.geometry_sheet', 'bend_table'), 'sheetcheck': ('mtstudio.kernel.geometry_sheet', 'sheet_check'),
    'routecheck': ('mtstudio.kernel.geometry_routecheck', 'route_check'), 'fastenercheck': ('mtstudio.kernel.geometry_fasteners_check', 'fastener_check'), 'strengthcheck': ('mtstudio.kernel.geometry_strength', 'strength_check'), 'nestcsv': ('mtstudio.kernel.geometry_nest', 'nest_csv'),
    # Production audit PRD-039: the checks and lists of Make, the route and the material footprint
    'shopcheck': ('mtstudio.kernel.geometry_shopcheck', 'shop_check'), 'sheetlist': ('mtstudio.kernel.geometry_sheet_extras', 'sheet_list'),
    'moldcheck': ('mtstudio.kernel.geometry_moldcheck', 'mold_check'), 'weldcheck': ('mtstudio.kernel.geometry_frame', 'weld_check'),
    'holetable': ('mtstudio.kernel.geometry_holes', 'hole_table'), 'radiuscheck': ('mtstudio.kernel.geometry_make_exports', 'radius_check'),
    'decals': ('mtstudio.kernel.geometry_decal', 'decal_list'), 'build': ('mtstudio.kernel.geometry_build', 'build_csv'), 'buy': ('mtstudio.kernel.geometry_buy', 'buy_csv'), 'steps': ('mtstudio.kernel.geometry_steps', 'steps_csv'), 'route': ('mtstudio.kernel.geometry_route', 'route_csv'), 'workorders': ('mtstudio.kernel.geometry_route', 'work_orders_csv'), 'lca': ('mtstudio.kernel.geometry_lca', 'lca_csv')}

# make.file: the production files an agent may write for a person to take to the shop (PRD-039). Written into the model's project, under Production/.
MAKE_FILES = ('dxf', 'kerfdxf', 'camgcode', '3mf', 'stlbinary', 'nest', 'cost', 'cutplan', 'route', 'lca', 'decalsheet', 'fabdrawing')
# what File > Export writes, for another CAD program, a viewer or a printer: into the project folder Exports/ (audit EXC-016)
EXPORT_FILES = ('step', 'iges', 'stl', 'stlbinary', 'glb', 'vrml', 'brep', 'xbf', '3mf')


def _context(context, source_path: str):
    """An evaluator context for the open draft of that path, or for the file."""
    draft = context.state.get('draft')
    if draft is not None and draft.source_path == source_path and getattr(draft, 'kind', 'model') == 'model':
        return draft.context()
    file = model_path(context, source_path)
    if not file.is_file():
        raise ToolError('There is no model at that path.')
    from mtstudio.harness.evaluators import Context
    return Context(context.root, source_path)


def _meshes(context, source_path: str):
    meshes, _ = _context(context, source_path).built()
    if not meshes:
        raise ToolError('The model produced no solids.')
    return meshes


def _table(context, source_path, table, limit):
    if table not in TABLES:
        raise ToolError(f'There is no table called {table!r}.', hint='Tables: ' + ', '.join(sorted(TABLES)) + '.', suggestions=sorted(TABLES))
    import importlib
    module, name = TABLES[table]
    function = getattr(importlib.import_module(module), name)
    try:
        data = function(_meshes(context, source_path), **({'root': context.root} if table in ('build', 'buy', 'steps', 'route', 'cost', 'workorders', 'lca') else {}))      # these read the materials and the project folders
    except ValueError as error:   # a model with nothing of that kind: the table says what it needs
        raise ToolError(str(error)) from error
    rows = list(csv.DictReader(io.StringIO(data.decode('utf-8'))))
    shown = rows[: max(1, min(int(limit or ROWS), 200))]
    return result({'table': table, 'columns': list(rows[0].keys()) if rows else [], 'rows': shown, 'total_rows': len(rows), 'truncated': len(shown) < len(rows),
                   'note': 'Quote these rows; do not estimate what a table prints. The last row of a bill or cost is usually the total.'}, [source('model', source_path, table)])


def _threads(context, size):
    from mtstudio.kernel.geometry_thread import thread_table
    rows = list(csv.DictReader(io.StringIO(thread_table().decode('utf-8'))))
    if size:
        found = [row for row in rows if str(row.get(next(iter(rows[0])), '')).strip().lower() == size.strip().lower()]
        if not found:
            raise ToolError(f'The thread table has no size {size!r}.', hint='Sizes start: ' + ', '.join(str(list(row.values())[0]) for row in rows[:12]) + '.')
        rows = found
    return result({'columns': list(rows[0].keys()) if rows else [], 'rows': rows[:ROWS], 'total_rows': len(rows)}, [source('standard', 'thread table', size or 'all')])


def _features(context, source_path):
    from mtstudio.kernel.drawing_features import extract
    found = extract(_meshes(context, source_path))
    rows = []
    for item in found['features']:
        rows.append({'kind': item['kind'], 'label': item['label'], 'coordinates': len(item.get('coords') or []), 'holes': len(item.get('holes') or []), 'circles': len(item.get('circles') or []),
                     'arcs': len(item.get('arcs') or []), 'diameters': len(item.get('diameters') or []), 'notes': item.get('notes') or [], 'unchecked': item.get('unchecked') or []})
    return result({'features': rows[:ROWS], 'total_features': len(rows), 'datum': found.get('datum'), 'extent': found.get('extent'),
                   'needs_attention': [row['label'] for row in rows if row['unchecked']][:12],
                   'note': 'Each feature must be sized and located on a sheet. "unchecked" lists what the redraw test cannot yet verify for it.'}, [source('model', source_path, 'drawing feature list')])


def _plane_side(context, source_path, axis, distance):
    axis = str(axis).lower()
    if axis not in {'x', 'y', 'z'}:
        raise ToolError('axis is x, y or z.')
    index = 'xyz'.index(axis)
    try:
        value = float(distance)
    except (TypeError, ValueError):
        raise ToolError('distance is a number in metres, with its sign.') from None
    meshes = _meshes(context, source_path)
    low = min(float(mesh['bounds'][index]) for mesh in meshes if mesh.get('bounds'))
    high = max(float(mesh['bounds'][index + 3]) for mesh in meshes if mesh.get('bounds'))
    crossing = [str(mesh.get('label') or mesh.get('id') or '?') for mesh in meshes if mesh.get('bounds') and mesh['bounds'][index] < value < mesh['bounds'][index + 3]]
    side = 'below the whole model' if value <= low else 'above the whole model' if value >= high else 'inside the model'
    return result({'axis': axis, 'distance_m': value, 'model_range_m': [low, high], 'side': side, 'solids_crossed': crossing[:12], 'crossed_count': len(crossing),
                   'note': f'A plane at {axis} = {value:g} m is {side} (the model spans {low:g} to {high:g} m along {axis}). Use it to check the sign of an offset before building on it.'},
                  [source('model', source_path, f'plane {axis} = {value:g}')])


def _make_file(context, source_path, format, options=None, *, into='Production', formats=MAKE_FILES, tool='make.file'):
    """Write one production file of the model into its project (User Library/<project>/Production/): a proposal the person can open and keep."""
    if format not in formats:
        raise ToolError(f'{tool} writes {", ".join(formats)}, not {format!r}.', suggestions=list(formats))
    model_path(context, source_path)
    from mtstudio.kernel.geometry_export import export_model
    query = {str(k): str(v) for k, v in (options or {}).items()} if isinstance(options, dict) else {}
    draft = next((row for key in ('draft', 'product_home') if (row := context.state.get(key)) is not None and row.source_path == source_path), None)      # the open file is written as it is now: an agent's unsaved assembly came out of its empty file as "no solids" (2027-01-02)
    text = draft.source if draft is not None else None
    try:
        data, filename, _, skipped, warnings = export_model(Path(context.root), source_path, format, sheet=query, source=text)
    except ValueError as error:
        raise ToolError(str(error)) from error
    parts = source_path.split('/')
    folder = Path(context.root) / '/'.join(parts[:2] if parts[0] == 'User Library' and len(parts) > 2 else parts[:-1]) / into
    folder.mkdir(parents=True, exist_ok=True)
    (folder / filename).write_bytes(data)
    written = (folder / filename).relative_to(Path(context.root)).as_posix()
    return result({'file': written, 'bytes': len(data), 'left_out': list(skipped or [])[:12], 'warnings': list(warnings or [])[:6],
                   'note': 'Tell the person where the file is and what it leaves out; do not send it anywhere.'}, [source('model', source_path, format)])


def register_tools():
    path = Param('source_path', 'string', 'The model, relative to the library, such as User Library/Project/Model.mt')
    register(Tool('table.read', 'Read a table of the model', 'One of the tables the workspaces export, computed from the model (or the open draft): ' + ', '.join(sorted(TABLES)) + '. Rows as the workspace writes them; quote them, never estimate.',
                  (path, Param('table', 'string', 'The table name, such as bom or cutlist', enum=tuple(sorted(TABLES))), Param('limit', 'integer', 'Most rows to return (default 60)', False, default=ROWS)),
                  _table, access='read', returns='{table, columns, rows, total_rows}', example='table_read(source_path="User Library/Project/Model.mt", table="bom")'))
    register(Tool('make.file', 'Write a production file', 'Write a production file of the model into its project folder Production/: ' + ', '.join(MAKE_FILES)
                  + '. options are the export query, such as {"quantity": "20", "shop": "default"} or {"tool": "6", "post": "grbl"} for G-code. The person takes it to the shop.',
                  (path, Param('format', 'string', 'The file to write', enum=MAKE_FILES), Param('options', 'object', 'Export options (strings)', False, default={})),
                  _make_file, access='propose', returns='{file, bytes, left_out, warnings}', example='make_file(source_path="User Library/Project/Model.mt", format="dxf")'))
    register(Tool('file.export', 'Export the model for another program', 'Write the model as File > Export does, into its project folder Exports/: '
                  + ', '.join(EXPORT_FILES) + '. STEP keeps the assembly, names and colours; STL takes {"unit": "mm"}; {"frame": "<coordinate system>"} '
                  'writes it relative to a Coordinate system of the model; {"only": "<body>,<body>"} is not taken here, the whole model is written. '
                  'Tell the person where the file is; do not send it anywhere.',
                  (path, Param('format', 'string', 'The format to write', enum=EXPORT_FILES), Param('options', 'object', 'Export options (strings)', False, default={})),
                  lambda context, source_path, format, options=None: _make_file(context, source_path, format, options, into='Exports', formats=EXPORT_FILES, tool='file.export'),
                  access='propose', returns='{file, bytes, left_out, warnings}', example='file_export(source_path="User Library/Project/Model.mt", format="step")'))
    register(Tool('table.threads', 'Read the thread table', 'The standard thread table (reference data), for one size such as M5 or for all sizes.', (Param('size', 'string', 'A size such as M5; empty for all', False, default=''),),
                  _threads, access='read', returns='{columns, rows}', example='table_threads(size="M5")'))
    register(Tool('drawing.features', 'List what a drawing must size', 'The features of the model a drawing has to size and locate: coordinates, holes, circles, arcs and notes for each, and what could not be checked. Use it before editing a drawing.',
                  (path,), _features, access='read', returns='{features, datum, extent, needs_attention}', example='drawing_features(source_path="User Library/Project/Model.mt")'))
    register(Tool('plane.side', 'Where does an offset plane land', 'Where a plane at a distance along x, y or z lands against the model: below, inside or above it, and which solids it crosses. Distance in metres with its sign.',
                  (path, Param('axis', 'string', 'x, y or z', enum=('x', 'y', 'z')), Param('distance', 'number', 'The plane position along the axis, metres')), _plane_side, access='read', returns='{side, model_range_m, solids_crossed}', example='plane_side(source_path="User Library/Project/Model.mt", axis="z", distance=0.02)'))


register_tools()
