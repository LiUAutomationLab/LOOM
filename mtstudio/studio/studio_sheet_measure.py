"""/api/library/sheet-measure: the thickness Convert to sheet metal measures on the solid it is given, shown live in its panel (design tools audit
SM-024, round 3, 2026-12-09). The thickness row said only "empty: measured from the solid", so the value was seen only after OK, in the cut list.

The model is built with the picked solid as an extra output (studio_input_ghost.built_with_outputs, as the faded inputs are), and the solid is read
the way the convert itself reads it (sheetConvertAny without a thickness), so the number shown is the number the build would take. A solid that is not
sheet metal in shape gives the reason instead."""
from __future__ import annotations

import re
from pathlib import Path

REFERENCE = re.compile(r'^[A-Za-z_]\w*\.[A-Za-z_]\w*$')


def sheet_measure(root: Path, payload: dict) -> dict:
    """{'thickness': metres} or {'why': text} for the solid `reference` (feature.output) of the model text `source`."""
    from mtstudio.kernel.geometry_kernel import KERNEL
    from mtstudio.studio.studio_input_ghost import built_with_outputs, output_name
    reference = str(payload.get('reference') or '').strip()
    if not REFERENCE.match(reference):
        raise ValueError('Give the solid as feature.output, for example plate.solid')
    workspace, aliases = built_with_outputs(root, payload['source_path'], payload['source'], [(reference, 'Solid')])
    row = next((mesh for mesh in (((workspace.get('geometry') or {}).get('wireframe') or {}).get('meshes') or []) if output_name(mesh) in aliases and mesh.get('build')), None)
    if row is None:
        return {'why': f'{reference} is not a solid that was built'}
    try:
        # the bend radius and K-factor do not change the thickness read; the class defaults are given so the read never fails on them
        record = KERNEL['sheetConvertAny'][3]({'solid': row, 'bendRadius': 0.002, 'kFactor': 0.44})['sheet']
    except ValueError as why:
        return {'why': str(why)}
    return {'thickness': record['thickness']}
