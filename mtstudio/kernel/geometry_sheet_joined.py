"""What is joined to a sheet-metal part, and what the flat pattern makes of it (audit TR-047 and TR-056, 2026-12-13).

A flat pattern is one thickness high. Material joined in the plane of the sheet belongs to it: on the base it is in the flat as it stands, and on a flange it
is remembered (`tabs`: the panel it is on and its shape), so it is laid out with that flange. Material that stands off the sheet cannot be cut from the same
blank: a second sheet or a block welded on (`joined`). The flat pattern then says so instead of giving a blank with a wall standing on it. A weld bead is
not part of any blank and is left out (`beads`).
"""
from __future__ import annotations

import math


def panels(sheet):
    """[(index, a point on the panel's face, the way into the thickness)] of the flat parts: -1 is the base, then the flange of each bend."""
    from mtstudio.kernel.geometry_sheet import _add, _bend_points, _mul
    out = [(-1, sheet['origin'], sheet['normal'])]
    for index, bend in enumerate(sheet['bends']):
        _, _, inner, _ = _bend_points(bend)
        a = bend['angle']
        out.append((index, inner, _mul(-1, _add(_mul(-math.sin(a), bend['o']), _mul(math.cos(a), bend['n'])))))
    return out


def height(shape, origin, normal):
    """The lowest and highest coordinate of a shape along a direction from a point."""
    from mtstudio.kernel.geometry_construct import _extent_along
    return _extent_along(shape, origin, normal)


def panel_holding(sheet, shape):
    """The panel whose thickness holds the whole shape (it lies in that panel's plane), or None when it stands off every one."""
    t = sheet['thickness']
    for index, origin, inward in panels(sheet):
        low, high = height(shape, origin, inward)
        if low > -0.01 * t - 1e-7 and high < 1.01 * t + 1e-7:
            return index
    return None


def with_tab(sheet, panel, piece):
    """The sheet record with a piece standing out of a flange in its plane (the base's are in the flat pattern as they are)."""
    return sheet if panel < 0 else {**sheet, 'tabs': [*(sheet.get('tabs') or []), {'panel': panel, 'piece': piece}]}


def with_joined(sheet, solids):
    """The sheet record of a part after other solids were united with it."""
    from mtstudio.kernel.geometry_kernel import shape_of, spec_of
    if sheet.get('curved') or sheet.get('swept') or sheet.get('flat'):
        return sheet
    for solid in solids:
        if 'Weld size' in (solid.get('properties') or {}):
            sheet = {**sheet, 'beads': True}
            continue
        shape = shape_of(solid)
        panel = panel_holding(sheet, shape)
        if panel is None:
            low, high = height(shape, sheet['origin'], sheet['normal'])
            name = (solid.get('properties') or {}).get('Name') or ('a second sheet' if solid.get('sheet') else 'a body')
            sheet = {**sheet, 'joined': [*(sheet.get('joined') or []), {'name': name, 'height': max(high, sheet['thickness']) - min(low, 0.0)}]}
        else:
            sheet = with_tab(sheet, panel, spec_of(solid))
    return sheet


def check_one_sheet(sheet):
    """Refuse a flat pattern of a part that is more than one sheet."""
    for item in sheet.get('joined') or []:
        raise ValueError(f"This part is more than one sheet: {item['name']} is joined to it and stands off it. Make the flat pattern of each sheet before they are united")


def check_flat(sheet, shape):
    """The check of every flat pattern: it is one thickness high."""
    t = sheet['thickness']
    low, high = height(shape, sheet['origin'], sheet['normal'])
    if high - low > 1.02 * t + 1e-6:
        raise ValueError(f'The flat pattern would be {(high - low) * 1000:.4g} mm high and the sheet is {t * 1000:g} mm thick: something stands on the sheet. '
                         'Make the flat pattern before it is joined, or join it in an assembly')
