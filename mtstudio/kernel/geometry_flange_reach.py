"""An edge flange that runs up to a face of another part (audit TR-049, 2026-12-13)."""
from __future__ import annotations


def face_reach(raw):
    """What `upToFace` (a click on a flat face of upToSolid) asks for: a function of a flange (its direction and the corners where its flat part begins) that
    gives the length at which the flange first touches the face; None when there is no such click. A slanting face stops it at its nearest corner."""
    if not raw.get('upToFace'):
        return None
    if not raw.get('upToSolid'):
        raise ValueError('Click the face the flange runs up to on its body: upToSolid is empty')
    from mtstudio.kernel.geometry_frame import _clicked_flat_face
    _, normal, place, _ = _clicked_flat_face(raw['upToSolid'], raw['upToFace'], 'upToFace', 'a flange runs up to a flat face')

    def reach(way, corners, number):
        facing = sum(a * b for a, b in zip(way, normal))
        if facing > -0.05:
            raise ValueError(f'The face does not lie across the flange of edge {number}: click a face the flange runs into')
        length = min(sum((p - c) * n for p, c, n in zip(place, corner, normal)) / facing for corner in corners)
        if length <= 1e-7:
            raise ValueError(f'The face is not beyond the bend of edge {number}: the flange would have no length')
        return length
    return reach


def with_material(impl):
    """Base flange with a material of its own (audit TR-062): a sheet without one has no mass and is nested apart."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import op_assign_material
        solid, material = impl(raw), str(raw.get('material') or '').strip()
        return op_assign_material({'solid': solid, 'material': material}) if material else solid
    return run


def merge_wrap(impl):
    """Edge flange with `merge`: the flange runs up to the edge of another flat sheet that lies in its plane, and the two become one sheet (audit TR-049)."""
    def run(raw):
        made = impl(raw)
        return _merged(raw, made) if raw.get('merge') is True else made
    return run


def _merged(raw, made):
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_sheet_joined import height, panels, with_tab
    other = raw.get('upToSolid')
    if not raw.get('upToFace') or not other:
        raise ValueError('merge joins the flange to the sheet it reaches: click the edge face of that sheet (upToFace)')
    if len(raw.get('at') or []) != 1:
        raise ValueError('merge joins one flange to one sheet: flange one edge here and the others in a step of their own')
    mine, its = made['sheet'], other.get('sheet')
    if not isinstance(its, dict):
        raise ValueError('merge joins two sheet-metal parts, and the other part is not one: use Convert to sheet metal on it first')
    if its.get('bends') or its.get('swept') or its.get('curved') or its.get('flat'):
        raise ValueError('The other sheet has bends of its own. Merge the two while it is flat, and bend it after that')
    if abs(its['thickness'] - mine['thickness']) > 1e-6:
        raise ValueError(f"The other sheet is {its['thickness'] * 1000:g} mm thick and this one {mine['thickness'] * 1000:g} mm: one sheet has one thickness")
    if (raw['sheet'].get('material') or '') != (other.get('material') or '') and raw['sheet'].get('material') and other.get('material'):
        raise ValueError(f"The other sheet is {other['material']} and this one {raw['sheet']['material']}: one sheet has one material")
    index, t = len(mine['bends']) - 1, mine['thickness']
    _, origin, inward = next(row for row in panels(mine) if row[0] == index)
    low, high = height(shape_of(other), origin, inward)
    if abs(low) > 0.01 * t + 1e-7 or abs(high - t) > 0.01 * t + 1e-7:
        if high - low > 1.02 * t:
            raise ValueError('The other sheet does not lie along the flange: the two must be in one plane to become one sheet')
        raise ValueError(f'The other sheet lies {abs(low) * 1000:.3g} mm out of the plane of the flange: line the two up to merge them')
    result = _carry(native_solid({'op': 'boolean', 'kind': 'union', 'a': spec_of(made), 'b': spec_of(other)}), made)
    result['sheet'] = with_tab(mine, index, spec_of(other))
    return result
