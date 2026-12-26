"""Thicken a surface into a solid: the surface is moved along its normal (or both ways) by the thickness and the gap between is the
solid. The skin of a formed sheet, a mould wall, a coating. Works on the surfaces MT makes: a filled surface, a bilinear patch and a
planar polygon face."""
from mtstudio.kernel.kernel_options import moved_shape

SIDES = ('normal', 'reverse', 'both')


def surface_recipe(surface):
    """The rebuildable description of a Surface value, or an error saying which kinds can be thickened."""
    from mtstudio.kernel.geometry_extrusion import polygon_coordinates
    spec = surface.get('surface_spec') if isinstance(surface, dict) else None
    if spec and spec.get('kind') == 'fill':
        return {'kind': 'fill', 'boundary': [list(p) for p in spec['boundary']], 'through': [list(p) for p in spec.get('through') or []]}
    if spec and spec.get('kind') == 'extrude':
        return {'kind': 'extrude', 'points': [list(p) for p in spec['points']], 'direction': list(spec['direction']), 'length': spec['length']}
    if spec and spec.get('kind') == 'bilinear':
        return {'kind': 'bilinear', 'corners': [list(p) for p in spec['corners']]}
    if isinstance(surface, dict) and surface.get('representation') == 'planar polygon face' and surface.get('points'):
        return {'kind': 'polygon', 'points': [list(p) for p in polygon_coordinates(surface['points'])]}
    from mtstudio.kernel.geometry_surface_recipes import kinds, recipe_of
    if spec and spec.get('kind') in kinds():        # the Surface tab's other kinds (revolve, sweep, trim, ...): rebuilt by their own recipe
        return recipe_of(surface, 'Thicken')
    raise ValueError('Thicken works on the surfaces of the Surface tab (and a planar face); this surface has no description to rebuild it from')


def recipe_face(recipe):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from mtstudio.kernel.geometry_surface_recipes import LEGACY, shape
    if recipe.get('kind') not in LEGACY:
        return shape(recipe)
    if recipe['kind'] == 'fill':
        from mtstudio.kernel.geometry_fill_section import fill_face
        return fill_face([list(p) for p in recipe['boundary']], [list(p) for p in recipe['through']])
    if recipe['kind'] == 'extrude':
        from mtstudio.kernel.geometry_extrude_surface import extrude_face
        return extrude_face([list(p) for p in recipe['points']], list(recipe['direction']), recipe['length'])
    if recipe['kind'] == 'bilinear':
        from mtstudio.kernel.geometry_surfaces_curves import patch_geometry
        return BRepBuilderAPI_MakeFace(patch_geometry(tuple(tuple(p) for p in recipe['corners'])), 1e-7).Face()
    from mtstudio.kernel.geometry_extrusion import polygon_face
    return polygon_face(tuple(tuple(p) for p in recipe['points']))


def op_thicken_surface(raw):
    from mtstudio.kernel.geometry_kernel import _num, native_solid
    thickness = _num(raw['thickness'], 'thickness', positive=True)
    side = str(raw.get('side') or 'normal').strip().lower()
    if side not in SIDES:
        raise ValueError(f"side must be one of: {', '.join(SIDES)}")
    spec = {'op': 'thicken', 'surface': surface_recipe(raw['surface']), 'thickness': thickness, 'side': side}
    along = [_num(raw.get(name) or 0, name) for name in ('dx', 'dy', 'dz')]
    if any(along):      # a fixed direction instead of the normal: the surface is moved straight that way (a skin thickened downwards, not along its slope)
        from mtstudio.kernel.geometry_extrude_surface import unit
        spec['along'] = unit(along)
    if raw.get('at') or raw.get('thicknesses'):
        from mtstudio.kernel.geometry_kernel import _point
        places, values = raw.get('at') or [], raw.get('thicknesses') or []
        if len(places) != len(values):
            raise ValueError(f'A thickness that changes needs one value for each place: {len(places)} in at, {len(values)} in thicknesses')
        if spec.get('along'):
            raise ValueError('A thickness that changes is measured square to the skin: leave dx, dy and dz at 0')
        spec['at'], spec['values'] = [list(_point(p, 'at')) for p in places], [_num(v, 'thicknesses', positive=True) for v in values]
    for other in raw.get('more') or []:      # more surfaces thickened alike and joined into one solid
        spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': {**spec_of_thicken(spec), 'surface': surface_recipe(other)}}
    return native_solid(spec)


def spec_of_thicken(spec):
    """The thicken spec at the start of a chain of unions (the options every surface of a ThickenSurface shares)."""
    while spec.get('op') == 'boolean':
        spec = spec['a']
    return spec


def _prism(face, direction, t, side):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Trsf, gp_Vec
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    start = {'normal': 0.0, 'reverse': -t, 'both': -t / 2}[side]
    if start:
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(direction[0] * start, direction[1] * start, direction[2] * start))
        face = moved_shape(face, move)
    sweep = BRepPrimAPI_MakePrism(face, gp_Vec(direction[0] * t, direction[1] * t, direction[2] * t))
    sweep.Build()
    return sweep.Shape()


def make_thicken(s):
    from OCP.BRepOffset import BRepOffset_MakeOffset, BRepOffset_Skin
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
    from OCP.GeomAbs import GeomAbs_Arc
    from OCP.TopAbs import TopAbs_SOLID
    from mtstudio.kernel.geometry_kernel import _single_solid
    face = recipe_face(s['surface'])
    t, side = s['thickness'], s['side']
    if s.get('at'):
        from mtstudio.kernel.geometry_thick_varying import thick_varying
        try:
            return _single_solid(thick_varying(face, s['at'], s['values'], side), 'Thicken')
        except ValueError as error:
            raise ValueError(f'The surface could not be thickened: {error}') from None
    if s.get('along'):
        return _single_solid(_prism(face, s['along'], t, side), 'Thicken')
    if s['surface']['kind'] == 'extrude':      # thickened in its own section: exact however tightly the skin bends (an offset of the whole surface can fold)
        from mtstudio.kernel.geometry_extrude_surface import thick_extrusion
        r = s['surface']
        return _single_solid(thick_extrusion([list(p) for p in r['points']], r['direction'], r['length'], t, side), 'Thicken')
    from mtstudio.kernel.geometry_wall import has_sharp_edge, offset_skin, thick_skin
    if has_sharp_edge(face):      # Open CASCADE thickens a smooth skin only, and may stop the whole program on one with a corner
        try:
            skin = offset_skin(face, -t / 2) if side == 'both' else face
            return _single_solid(thick_skin(skin, -t if side == 'reverse' else t), 'Thicken')
        except ValueError as error:
            raise ValueError(f'The surface could not be thickened: {error}') from None
    if side == 'both':       # half the thickness each way: move the surface back by half, then thicken the other way by all of it
        back = BRepOffsetAPI_MakeOffsetShape()
        back.PerformByJoin(face, -t / 2, 1e-7, BRepOffset_Skin, False, False, GeomAbs_Arc)
        if not back.IsDone():
            raise ValueError('The surface could not be moved to start a two-sided thickening')
        face, distance = back.Shape(), t
    else:
        distance = t if side == 'normal' else -t
    maker = BRepOffset_MakeOffset()
    maker.Initialize(face, distance, 1e-7, BRepOffset_Skin, True, False, GeomAbs_Arc, True)
    maker.MakeOffsetShape()
    if not maker.IsDone() or maker.Shape().ShapeType() != TopAbs_SOLID:
        raise ValueError('The surface could not be thickened: it may fold back on itself or bend tighter than the thickness')
    return _single_solid(maker.Shape(), 'Thicken')
