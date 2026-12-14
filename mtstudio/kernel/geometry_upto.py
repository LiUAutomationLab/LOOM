"""Extrude or cut a profile up to a face of a solid.

The profile is pushed along its plane normal as a long prism; the face chosen on the target (by a point on it, as Press pull names faces) splits that prism,
and the piece between the profile plane and the face is the result: kept as a solid (Extrude up to a face), or taken out of the target (Cut up to a face).
The face may be any shape, flat or curved, as long as it crosses the whole prism: where it does not, the prism is not cut off by it and an error says so."""
from __future__ import annotations
from mtstudio.kernel.kernel_options import moved_shape

import math


def _along(point, origin, direction):
    return sum((point[i] - origin[i]) * direction[i] for i in range(3))


def op_up_to_face(raw, mode):
    from mtstudio.kernel.geometry_extrude_options import _profile_for_sketch
    from mtstudio.kernel.geometry_kernel import _facing_of, _point, _unit, native_solid, spec_of
    near = [list(_point(point, 'at')) for point in raw.get('at') or []]
    if not near:
        raise ValueError('Name the face to go up to: pick a point on it (at)')
    profile, plane = _profile_for_sketch(raw['profile'], raw['plane'])
    spec = {'op': 'upto', 'mode': mode, 'solid': spec_of(raw['solid']), 'loops': profile['loops'], 'profileNormal': profile['normal'],
            'direction': list(_unit(plane['normal'], 'Extrusion')), 'origin': [float(c) for c in plane['origin']], 'near': near}
    facing = _facing_of(raw.get('at'))
    if facing:
        spec['facing'] = facing
    from mtstudio.kernel.geometry_kernel import _carry, _num
    offset = _num(raw.get('offset', 0.0) or 0.0, 'offset')
    if abs(offset) > 1e-12:   # past the face (negative: short of it), the face moved that far along the extrusion
        spec['offset'] = offset
    from mtstudio.kernel.geometry_part_feature_options import offset_options
    offset_options(raw, spec)      # Audit PF-041: a true offset of the face, and the offset flipped
    return _carry(native_solid(spec), raw['solid']) if mode == 'cut' else native_solid(spec)


def make_up_to_face(s):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Splitter
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Vec
    from mtstudio.kernel.geometry_kernel import _bodies, _select_faces, _single_solid, _sketch_face, build_shape
    from mtstudio.kernel.occ_compat import bbox_limits, list_of_shape, occ_solid
    target = build_shape(s['solid'])
    faces = _select_faces(target, '', s['near'], s.get('facing'))
    if len(faces) != 1:
        raise ValueError(f'The point names {len(faces)} faces; pick a point on one face to go up to')
    face = faces[0]
    direction, origin = list(s['direction']), s['origin']
    if s.get('offset'):   # the face translated along the extrusion: past it (positive) or short of it (negative), whichever side it is on
        from OCP.gp import gp_Trsf, gp_Vec
        from OCP.BRepGProp import BRepGProp as _gprop
        from OCP.GProp import GProp_GProps as _props
        where = _props()
        _gprop.SurfaceProperties_s(face, where)
        c = where.CentreOfMass()
        sign = 1.0 if _along((c.X(), c.Y(), c.Z()), origin, direction) >= 0 else -1.0
        if s.get('offsetMode') == 'offset':     # Audit PF-041: the face offset along its own normals, not slid along the extrusion
            from mtstudio.kernel.geometry_part_feature_options import offset_face_along
            face = offset_face_along(face, s['offset'], [sign * d for d in direction])
        else:
            shift = gp_Trsf()
            shift.SetTranslation(gp_Vec(*[sign * s['offset'] * d for d in direction]))
            face = moved_shape(face, shift)
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(target, box, False, False)
    limits = bbox_limits(box)
    centre = [(limits[i] + limits[i + 3]) / 2 for i in range(3)]
    reach = 2 * math.dist(limits[:3], limits[3:]) + abs(_along(centre, origin, direction)) + 1e-3
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    mass_centre = props.CentreOfMass()
    if _along((mass_centre.X(), mass_centre.Y(), mass_centre.Z()), origin, direction) < 0:
        direction = [-c for c in direction]   # the face lies behind the profile plane: go that way
    prism = BRepPrimAPI_MakePrism(_sketch_face(s['loops'], s['profileNormal']), gp_Vec(*[c * reach for c in direction]), True).Shape()
    splitter = BRepAlgoAPI_Splitter()
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(prism)
    tools.Append(face)
    splitter.SetArguments(arguments)
    splitter.SetTools(tools)
    splitter.Build()
    pieces = []
    explorer = TopExp_Explorer(splitter.Shape(), TopAbs_SOLID)
    while explorer.More():
        piece = occ_solid(explorer.Current())
        piece_props = GProp_GProps()
        from mtstudio.kernel.occ_compat import volume_properties
        volume_properties(piece, piece_props)
        c = piece_props.CentreOfMass()
        pieces.append((_along((c.X(), c.Y(), c.Z()), origin, direction), piece))
        explorer.Next()
    if len(pieces) < 2:
        raise ValueError('That face does not cut across the whole profile, so there is nothing for the extrusion to stop at: pick a face that covers the profile, '
                         'or use Extrude to plane')
    between = min(pieces, key=lambda item: item[0])[1]
    if s['mode'] == 'add':
        return _single_solid(between, 'Extrude up to face')
    cut = tuned_boolean(BRepAlgoAPI_Cut, target, between)
    cut.Build()
    if not cut.IsDone():
        raise ValueError('Cut up to face failed')
    return _bodies(cut.Shape(), 'Cut up to face')   # a cut that splits the part keeps every piece (a multi-body part)


# ---------------------------------------------------------------- up to next
def op_up_to_body(raw):
    """Extrude up to a body (Up To Body): the profile runs along its plane normal (or the other way with reverse) and ends on the first face
    of the body it meets, so the end follows the body's skin, flat or curved. The result is the extrusion alone (a separate solid); operation
    join, cut or intersect with targets, applied by the wrapper in ops/up_to_body_fillets.py, fuses it into a part. Every part of the profile must
    have the body ahead of it, or an error says so."""
    from mtstudio.kernel.geometry_extrude_options import _profile_for_sketch
    from mtstudio.kernel.geometry_kernel import _unit, native_solid, spec_of
    profile, plane = _profile_for_sketch(raw['profile'], raw['plane'])
    direction = list(_unit(plane['normal'], 'Extrusion'))
    if flag(raw.get('reverse')):
        direction = [-c for c in direction]
    spec = {'op': 'upto_next', 'mode': 'body', 'solid': spec_of(raw['solid']), 'loops': profile['loops'], 'profileNormal': profile['normal'],
            'direction': direction, 'origin': [float(c) for c in plane['origin']]}
    from mtstudio.kernel.geometry_kernel import _num
    offset = _num(raw.get('offset', 0.0) or 0.0, 'offset')
    if abs(offset) > 1e-12:   # Audit PF-020: past the faces it meets (positive) or short of them (negative); only then, so old builds keep their key
        spec['offset'] = offset
    return native_solid(spec)


def op_up_to_next(raw, mode):
    """Extrude (mode "add") or cut (mode "cut") a profile along its plane normal, or the other way with reverse, until the extrusion meets the
    next face of the solid: no distance and no face to pick. See make_up_to_next."""
    from mtstudio.kernel.geometry_extrude_options import _profile_for_sketch
    from mtstudio.kernel.geometry_kernel import _carry, _unit, native_solid, spec_of
    profile, plane = _profile_for_sketch(raw['profile'], raw['plane'])
    direction = list(_unit(plane['normal'], 'Extrusion'))
    if flag(raw.get('reverse')):
        direction = [-c for c in direction]
    spec = {'op': 'upto_next', 'mode': mode, 'solid': spec_of(raw['solid']), 'loops': profile['loops'], 'profileNormal': profile['normal'],
            'direction': direction, 'origin': [float(c) for c in plane['origin']]}
    return _carry(native_solid(spec), raw['solid'])


def flag(value):
    """A Boolean input as Python's bool (a missing one is false)."""
    if isinstance(value, str):
        return value.strip().lower() in ('true', 'yes', '1')
    return bool(value)


def _pieces(shape):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_solid
    found, explorer = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        found.append(occ_solid(explorer.Current()))
        explorer.Next()
    return found


def _gap(a, b):
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    distance = BRepExtrema_DistShapeShape(a, b)
    return distance.Value() if distance.IsDone() else math.inf


def _run(builder_class, a, b, what):
    builder = builder_class(a, b)
    builder.Build()
    if not builder.IsDone():
        raise ValueError(f'{what} failed in Open CASCADE')
    return builder.Shape()


def make_up_to_next(s):
    """The profile is pushed along the direction as a prism longer than the solid. Extrude ("add"): the room between the profile and the solid
    is the prism minus the solid; the piece of it that starts at the profile runs up to the first face of the solid it meets, and is joined to
    the solid. Every part of the profile must meet the solid on the way, or an error says so. Cut: the prism in common with the solid gives the
    runs of material along the way; the run nearest the profile (the next one it meets) is taken out, so a cut from the top of a part stops
    where the first wall ends, not at the far side of the part."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_kernel import _bodies, _sketch_face, build_shape
    from mtstudio.kernel.occ_compat import bbox_limits
    target = build_shape(s['solid'])
    direction, origin = list(s['direction']), s['origin']
    if s.get('offset'):     # Up To Body with an offset (Audit PF-020): the body moved along the extrusion, so the end lies that far past its faces
        moved = gp_Trsf()
        moved.SetTranslation(gp_Vec(*[s['offset'] * c for c in direction]))
        target = moved_shape(target, moved)
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(target, box, False, False)
    limits = bbox_limits(box)
    centre = [(limits[i] + limits[i + 3]) / 2 for i in range(3)]
    size = math.dist(limits[:3], limits[3:])
    reach = 2 * size + abs(_along(centre, origin, direction)) + 1e-3
    tolerance = max(1e-7, size * 1e-7)
    start = _sketch_face(s['loops'], s['profileNormal'])
    prism = BRepPrimAPI_MakePrism(start, gp_Vec(*[c * reach for c in direction]), True).Shape()
    if s['mode'] in ('add', 'body'):
        room = _pieces(_run(BRepAlgoAPI_Cut, prism, target, 'Extrude up to next'))
        touching = [piece for piece in room if _gap(piece, start) <= tolerance]
        if not touching:
            raise ValueError('The profile starts inside the solid, so there is no room to extrude into up to the next face: move the profile out of the '
                             'solid, reverse the direction, or use Extrude')
        shift = gp_Trsf()
        shift.SetTranslation(gp_Vec(*[c * reach for c in direction]))
        end = moved_shape(start, shift)
        if any(_gap(piece, end) <= tolerance for piece in touching):
            raise ValueError('Some of the profile meets no face of the solid in the extrusion direction, so there is nothing to stop at: put the '
                             'profile where the solid lies ahead of all of it, reverse the direction, or use Extrude to face or Extrude to plane')
        if s['mode'] == 'body':   # Up To Body: the run of room itself, ending on the body (a separate solid; the caller joins it where asked)
            made = touching[0]
            for piece in touching[1:]:
                made = _run(BRepAlgoAPI_Fuse, made, piece, 'Extrude up to body')
            return _bodies(made, 'Extrude up to body')
        joined = target
        for piece in touching:
            joined = _run(BRepAlgoAPI_Fuse, joined, piece, 'Extrude up to next')
        unify = ShapeUpgrade_UnifySameDomain(joined, True, True, True)
        unify.Build()
        return _bodies(unify.Shape(), 'Extrude up to next')
    runs = _pieces(_run(BRepAlgoAPI_Common, prism, target, 'Cut up to next'))
    if not runs:
        raise ValueError('The profile meets no material of the solid in the cut direction: reverse the direction, or move the profile over the solid')
    gaps = [_gap(piece, start) for piece in runs]
    nearest = min(gaps)
    result = target
    for piece, gap in zip(runs, gaps):
        if gap <= nearest + tolerance:
            result = _run(BRepAlgoAPI_Cut, result, piece, 'Cut up to next')
    return _bodies(result, 'Cut up to next')   # a cut that splits the part keeps every piece (a multi-body part)
