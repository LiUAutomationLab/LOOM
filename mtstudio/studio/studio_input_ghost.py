"""A feature's inputs drawn faded while its panel is open (2026-11-24): Thicken takes the place of the surface it thickens (the surface is no
longer a model output, so it is not drawn inside the panel), and while the Thicken is edited the surface it reads is shown faded beneath it.
Second round the same day: curves and profiles too (a loft's sections, a sweep's path), which are not drawn at all unless they are outputs.
The model is built once with those inputs added as outputs under names of their own; only their meshes and curves are returned."""
from __future__ import annotations

import re
from pathlib import Path

REFERENCE = re.compile(r'^[A-Za-z_]\w*\.[A-Za-z_]\w*$')
MESH_TYPES = ('Surface', 'Solid')
CURVE_TYPES = ('Curve', 'ClosedProfile', 'OpenProfile', 'Profile', 'Line', 'Path', 'Polyline', 'Spline')
GHOST_TYPES = MESH_TYPES + CURVE_TYPES
LIMIT = 24


def _items(payload: dict) -> list[tuple[str, str]]:
    rows = payload.get('items')
    if rows is None:   # the first form: one reference and its type
        rows = [{'reference': payload.get('reference'), 'type': payload.get('type') or 'Surface'}]
    items = []
    for row in rows[:LIMIT]:
        reference, kind = str(row.get('reference') or '').strip(), str(row.get('type') or '')
        if not REFERENCE.match(reference) or kind not in GHOST_TYPES:
            raise ValueError('Give each input as feature.output (a Surface, a Solid, a curve or a profile)')
        if (reference, kind) not in items:
            items.append((reference, kind))
    if not items:
        raise ValueError('Give the inputs to show')
    return items


def built_with_outputs(root: Path, source_path: str, source: str, items: list[tuple[str, str]]) -> tuple[dict, dict]:
    """(the workspace, {alias: (reference, type)}): the model built with each (reference, type) added as an output under a name of its own, so its
    result comes back in the wireframe. Also used by Convert to sheet metal's measured thickness (studio_sheet_measure, audit SM-024)."""
    from mtstudio.language.mt_source_document import sections
    from mtstudio.studio.studio_source_editing import authored_workspace
    source = str(source)
    signature = next((s for s in sections(source) if s['name'] == 'methodSignature'), None)
    if signature is None:
        raise ValueError('This model has no methodSignature')
    base = 'inputGhost'
    while re.search(r'\b' + base + r'\d*\b', source):
        base += '_'
    aliases = {f'{base}{index}': item for index, item in enumerate(items)}
    lines = ''.join(f'\n    output {kind} {alias} source steps.{reference};' for alias, (reference, kind) in aliases.items())
    at = signature['end'] - 1
    source = source[:at] + lines + '\n' + source[at:]
    workspace = authored_workspace(root, source_path, source)
    if workspace.get('compilation_error'):
        raise ValueError(workspace['compilation_error'])
    return workspace, aliases


def output_name(row: dict):
    """The output a wireframe row came from."""
    return row.get('output_port') or row.get('label') or (row.get('provenance') or {}).get('output_port')


def input_ghost(root: Path, payload: dict) -> dict:
    workspace, aliases = built_with_outputs(root, payload['source_path'], payload['source'], _items(payload))
    wireframe = (workspace.get('geometry') or {}).get('wireframe') or {}      # nothing to draw: no ghost, which is no fault of the panel
    named = output_name
    meshes, curves = [], []
    keep = ('vertices', 'triangles', 'closed', 'kind')
    for row in wireframe.get('meshes', []):
        if named(row) in aliases and row.get('vertices'):
            reference = aliases[named(row)][0]
            meshes.append({**{key: row[key] for key in keep if key in row}, 'id': f'input-ghost:{reference}', 'reference': reference})
    for row in wireframe.get('curves', []):
        if named(row) in aliases and len(row.get('points') or []) > 1:
            reference = aliases[named(row)][0]
            curves.append({'points': row['points'], 'id': f'input-ghost:{reference}:{len(curves)}', 'reference': reference})
    return {'mesh': meshes[0] if meshes else None, 'meshes': meshes, 'curves': curves}
