"""Scale a solid (the same in every direction, or by a different factor along each axis) and offset it (grow or shrink every face by a distance)."""
from __future__ import annotations
from mtstudio.kernel.kernel_options import moved_shape

TOLERANCE = 1e-9
_APPEARANCE = ('material', 'color', 'density', 'opacity', 'properties')


def _appearance(result, source):
    for key in _APPEARANCE:   # sheet-metal records, ports and holes describe the old size, so only the look and the properties carry over
        if key in source:
            result[key] = source[key]
    return result


def op_scale(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, spec_of
    about = list(_point(raw['about'][0], 'about')) if raw.get('about') else None
    factors = [_num(raw[key], key, positive=True) for key in ('factor', 'factorX', 'factorY', 'factorZ')]
    uniform, fx, fy, fz = factors
    spec = {'op': 'scale', 'solid': spec_of(raw['solid']), 'about': about, 'factors': [uniform * fx, uniform * fy, uniform * fz]}
    return _appearance(native_solid(spec), raw['solid'])


def op_scale_solids(raw):
    from mtstudio.kernel.geometry_bodies import _limits
    from mtstudio.kernel.geometry_kernel import shape_of
    solids = raw['solids']
    if not solids:
        raise ValueError('Select at least one body to scale')
    about = raw.get('about')
    if not about:
        bounds = _limits(shape_of(solid) for solid in solids)
        about = [{'coordinates': [(lo + hi) / 2 for lo, hi in zip(bounds[:3], bounds[3:])]}]
    return {'solids': [op_scale({**raw, 'solid': solid, 'about': about}) for solid in solids]}


def make_scale(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_GTransform, BRepBuilderAPI_Transform
    from OCP.gp import gp_GTrsf, gp_Mat, gp_Pnt, gp_Trsf, gp_XYZ
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    base = build_shape(s['solid'])
    fx, fy, fz = s['factors']
    centre = s['about']
    if centre is None:
        from mtstudio.kernel.geometry_mesh import _tight_box
        from mtstudio.kernel.occ_compat import bbox_limits
        x0, y0, z0, x1, y1, z1 = bbox_limits(_tight_box(base))      # by what a cut left of it, not the whole skin
        centre = [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]
    if abs(fx - fy) < 1e-12 and abs(fy - fz) < 1e-12:
        trsf = gp_Trsf()
        trsf.SetScale(gp_Pnt(*centre), fx)
        return _single_solid(moved_shape(base, trsf), 'Scale')
    # a different factor along each axis turns spheres into ellipsoids: a general transformation, which rebuilds the faces as splines where it must
    matrix = gp_Mat(fx, 0, 0, 0, fy, 0, 0, 0, fz)
    gtrsf = gp_GTrsf(matrix, gp_XYZ(centre[0] * (1 - fx), centre[1] * (1 - fy), centre[2] * (1 - fz)))
    # a copy without its mesh: the mesh of a lofted body that had been cut went along, no longer fitted, and the check of the result stopped the whole program
    # (a mouse's base plate, 2026-12-17)
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    return _single_solid(BRepBuilderAPI_GTransform(BRepBuilderAPI_Copy(base, True, False).Shape(), gtrsf, True).Shape(), 'Scale')


def op_offset(raw):
    """Grow (positive) or shrink (negative) every face of a solid by a distance, keeping its faces' shape: a rounded corner stays round."""
    from mtstudio.kernel.geometry_kernel import _num, native_solid, spec_of
    distance = _num(raw['distance'], 'distance')
    if abs(distance) <= TOLERANCE:
        raise ValueError('An offset needs a distance that is not zero')
    mode = str(raw.get('corners', 'round')).strip().lower()
    if mode not in ('round', 'sharp'):
        raise ValueError('Corners must be one of: round, sharp')
    return _appearance(native_solid({'op': 'offset', 'solid': spec_of(raw['solid']), 'distance': distance, 'corners': mode}), raw['solid'])


def make_offset(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
    from OCP.BRepOffset import BRepOffset_Skin
    from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    base = build_shape(s['solid'])
    join = GeomAbs_Arc if s['corners'] == 'round' else GeomAbs_Intersection
    maker = BRepOffsetAPI_MakeOffsetShape()
    maker.PerformByJoin(base, s['distance'], 1e-6, BRepOffset_Skin, False, False, join)
    if not maker.IsDone():
        raise ValueError(f"Offset by {s['distance']:g} failed: Open CASCADE could not move every face that far (a shrink larger than a wall or a fillet radius makes a face vanish)")
    return _single_solid(maker.Shape(), 'Offset')
