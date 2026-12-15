"""Which end of its hole a fastener's head is on, written beside the click (audit TR-068, 2026-12-13).

In a hole (FastenerInHole) is placed by one click on the hole's wall, just inside the end the head goes in. The click says which end by lying nearer to it:
true on the day, but not after the plate gets thicker, and then the screw turned round with its head in the part below. So the window's click gets the way
out of the hole at that end as its direction, Pick(x, y, z, nx, ny, nz), and Axis through round keeps to it whatever the length of the hole becomes.

The window asks for it with `framePicks: <its file path>` on module.insert and module.edit, as the mates' picks are named (pick_names.py)."""
from __future__ import annotations

from pathlib import Path

from mtstudio.studio.joint_frames import PICK_METRES, READS, _number, solid_build


def head_side(root: Path, path: str, source: str, class_name: str, current: dict, bindings: dict) -> dict:
    """`bindings` with the opening, when it is a fresh click on the wall of the hole, turned to point out of the hole; anything else as given."""
    opening = bindings.get('opening')
    if not str(class_name).endswith('Geometry.Hardware.FastenerInHole') or not isinstance(opening, str):
        return bindings
    pick = PICK_METRES.match(opening)
    solid = str(bindings.get('solid', current.get('solid')) or '').strip()
    values = [_number(group) for group in pick.groups()[:6]] if pick else [None]
    if None in values or not READS.match(solid):
        return bindings
    from mtstudio.kernel.geometry_construct import op_axis_through_round
    point = {'coordinates': values[:3], 'direction': values[3:]}
    try:
        built, _ = solid_build(root, path, source, solid)
        line = op_axis_through_round({'solid': built, 'at': [point], 'startNear': point})['axis']
        start, end = (line[key]['coordinates'] for key in ('startPoint', 'endPoint'))
    except Exception:       # noqa: BLE001 - the side is a help: the click stands without it
        return bindings
    length = sum((a - b) ** 2 for a, b in zip(start, end)) ** 0.5
    out = [(a - b) / length for a, b in zip(start, end)]
    if sum(a * b for a, b in zip(out, values[3:])) > 0.7:
        return bindings      # a click on the face round the hole points out of it already
    return {**bindings, 'opening': 'Pick(' + ', '.join(f'{value:.9g}' for value in (*values[:3], *(c + 0.0 if abs(c) > 1e-9 else 0.0 for c in out))) + ')'}
