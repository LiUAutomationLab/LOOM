"""Work package P13: SolidCraft's Manage > Materials and Assemble > Position options (tools/feature_gaps/options_gaps.py).

- AssignMaterial: a custom card from the command: density (kg/m3; 0 keeps the library's), colour ('' keeps the library's) and opacity (1 keeps it)
- FaceAppearance: finish (polished, brushed metal, sunray brushed, circular brushed; an empty colour then keeps the part's own), opacity, and the colour may name a material (its colour is used: a library entry put on faces)
- BodyAppearance (new): a colour and an opacity on a whole part or component, the material staying
- PlaceSolid: axis, a line to turn about instead of the vertical axis through the origin
"""
from __future__ import annotations


def _colour(text, root=None):
    """#rrggbb for a colour word, a #rrggbb, or the name of a material (its colour)."""
    from mtstudio.kernel.ops.make import colour_hex
    try:
        return colour_hex(text)
    except ValueError:
        from mtstudio.kernel import materials
        try:
            return materials.get(str(text).strip(), root)['color']
        except ValueError:
            raise ValueError(f'colour must be #rrggbb, a colour name or a material name (got {text!r})') from None


def _opacity(raw, key='opacity'):
    from mtstudio.kernel.geometry_kernel import _num
    value = raw.get(key)
    value = 1.0 if value is None else _num(value, key)
    if not 0.0 < value <= 1.0:
        raise ValueError('opacity is above 0 (see-through) and at most 1 (solid)')
    return value


def material_wrap(impl):
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        solid = impl(raw)
        density = _num(raw.get('density') or 0.0, 'density')
        colour, opacity = str(raw.get('colour') or '').strip(), _opacity(raw)
        if density < 0:
            raise ValueError('density is in kg/m3 and must not be negative (0 keeps the material\'s own)')
        if not density and not colour and opacity >= 1.0:
            return solid
        solid = dict(solid)
        if density:
            solid['density'] = density
        if colour:
            solid['color'] = _colour(colour)
        if opacity < 1.0:
            solid['opacity'] = max(opacity, 0.01)
        return solid
    return run


def _maps(raw):
    from mtstudio.kernel.geometry_decal import asset_file
    maps = {}
    for key in ('baseColorMap', 'roughnessMap', 'metalnessMap', 'normalMap'):
        path = str(raw.get(key) or '').strip().replace('\\', '/')
        if path:
            asset_file(path)
            maps[key] = path
    return maps


def _face_finish(raw):
    from mtstudio.kernel.ops.finish import FACE_FINISHES
    text = str(raw.get('finish') or '').strip().lower()
    if text and text not in FACE_FINISHES:
        raise ValueError(f"finish of a face must be one of: {', '.join(FACE_FINISHES)} (or empty)")
    return text


def face_appearance_wrap(impl):
    def run(raw):
        opacity, finish = _opacity(raw), _face_finish(raw)
        colour = raw.get('colour')
        if finish and not str(colour or '').strip():   # a finish alone: the face keeps the colour the part has now
            colour = raw['solid'].get('color') or '#c0c4c8'
        try:
            from mtstudio.kernel.ops.make import colour_hex
            colour_hex(colour)
        except ValueError:
            colour = _colour(colour)
        result = impl({**raw, 'colour': colour})
        maps = _maps(raw)
        if opacity < 1.0 or maps or finish:
            records = list(result.get('face_colours') or [])
            count = len(records) - len(raw['solid'].get('face_colours') or [])
            result = {**result, 'face_colours': [*records[:len(records) - count], *({**row, 'opacity': opacity, 'maps': maps, **({'finish': finish} if finish else {})} for row in records[len(records) - count:])]}
        return result
    return run


def body_appearance(raw):
    from mtstudio.kernel.geometry_kernel import copy_solid
    solid = {**copy_solid(raw['solid']), 'color': _colour(raw.get('colour') or '#d23c32')}
    opacity = _opacity(raw)
    solid.pop('opacity', None)
    solid.pop('appearance_maps', None)
    maps = _maps(raw)
    if maps:
        solid['appearance_maps'] = maps
    if opacity < 1.0:
        solid['opacity'] = max(opacity, 0.01)
    return solid


def place_wrap(impl):
    """axis: turn by angle about this line (right hand, along the line's direction) instead of the vertical axis through the origin, then move."""
    def run(raw):
        axis = raw.get('axis')
        solid = raw['solid']
        if raw.get('moveGrounded') is False and str((solid.get('properties') or {}).get('Grounded', '')).lower() in ('yes', 'true'):
            raise ValueError('This part is grounded. Enable Move grounded to reposition it.')
        if raw.get('space') == 'local':
            from mtstudio.kernel.geometry_kernel import _num
            from mtstudio.kernel.geometry_mechanism import _apply_point, _apply_vector, _axis_line, _rotation, _then, _translation, moved, moves_of
            pose, _ = moves_of(solid)
            origin, direction = _axis_line(raw) if axis else (_apply_point(pose, [0, 0, 0]), _apply_vector(pose, [0, 0, 1]))
            shift = _apply_vector(pose, [_num(raw[k], k) for k in ('dx', 'dy', 'dz')])
            return moved(solid, _then(_rotation(origin, direction, _num(raw['angle'], 'angle')), _translation(shift)))
        if not axis:
            return impl(raw)
        from mtstudio.kernel.geometry_kernel import _line, _num, _transformed
        start, end = _line(axis, 'axis')
        turned = _transformed(raw['solid'], kind='rotate', axis_start=list(start), axis_end=list(end), angle=_num(raw['angle'], 'angle'))
        placed = _transformed(turned, kind='translate', vector=[_num(raw[k], k) for k in ('dx', 'dy', 'dz')])
        # tool guide TG-109 (2026-12-09): where the hinge is, for the rotate handle of the 3D view (ui/src/arcHandle.js); not carried on by later steps
        placed['placeHinge'] = [list(start), list(end)]
        return placed
    return run


def property_wrap(impl):
    """SetProperty: when false sets nothing (the solid passes through), and skipEmpty leaves an empty value unset: a class can pass an optional
    property (a component's parent) without writing an empty one."""
    def run(raw):
        if raw.get('when') is False or (raw.get('skipEmpty') and not str(raw.get('value') or '').strip()):
            from mtstudio.kernel.geometry_kernel import copy_solid
            return copy_solid(raw['solid'])
        return impl(raw)
    return run
