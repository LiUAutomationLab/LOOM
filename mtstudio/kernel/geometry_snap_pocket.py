"""The pocket a snap hook latches into (gap audit 2026-12-13, TR-134): where the catch of a hook stands inside the other part, that part gets a pocket with
room round the catch. It is read from the two parts as they stand, so it follows the hook when its size or place changes."""
from __future__ import annotations

MM = 1000.0


def _flats(shape):
    """(origin, normal, [directions of its straight edges]) of every flat face of a body."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Line, GeomAbs_Plane
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.occ_compat import occ_edge
    rows = []
    for face in faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane:
            ways, walk = [], TopExp_Explorer(face, TopAbs_EDGE)
            while walk.More():
                curve = BRepAdaptor_Curve(occ_edge(walk.Current()))
                if curve.GetType() == GeomAbs_Line:
                    ways.append(curve.Line().Direction())
                walk.Next()
            rows.append((surface.Plane().Location(), surface.Plane().Axis().Direction(), ways))
    return rows


def _closest_box(spot, wall):
    """(frame, box) that holds a body: along the flat faces of the wall where it can, and the smallest of those."""
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.Bnd import Bnd_Box
    from OCP.gp import gp_Ax3, gp_Trsf
    from mtstudio.kernel.occ_compat import bbox_limits
    best = None
    for origin, normal, ways in _flats(spot):
        for way in ways:
            frame, turn, box = gp_Ax3(origin, normal, way), gp_Trsf(), Bnd_Box()
            turn.SetTransformation(frame)
            BRepBndLib.AddOptimal_s(BRepBuilderAPI_Transform(spot, turn, True).Shape(), box, False, False)
            x0, y0, z0, x1, y1, z1 = limits = bbox_limits(box)
            square = sum(any(axis.IsParallel(flat[1], 1e-6) for flat in wall) for axis in (frame.Direction(), frame.XDirection(), frame.YDirection()))
            score = (-square, round((x1 - x0) * (y1 - y0) * (z1 - z0), 15))
            if best is None or score < best[0]:
                best = (score, frame, limits)
    return best and best[1:]


def make_room(s):
    """Build op room_box: a box in a frame."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _single_solid
    return _single_solid(BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*s['corner']), gp_Dir(*s['axis']), gp_Dir(*s['along'])), *s['size']).Shape(), 'Pocket')


def op_snap_pocket(raw):
    """`solid` with a pocket round every place where `hook` (the part with the hook or hooks) stands in it, `clearance` wider on all sides."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_kernel import KERNEL, _num, native_solid, shape_of
    solid, hook = raw['solid'], raw['hook']
    room = _num(raw.get('clearance') or 0.0, 'clearance', nonnegative=True)
    walk, spots = TopExp_Explorer(BRepAlgoAPI_Common(shape_of(solid), shape_of(hook)).Shape(), TopAbs_SOLID), []
    while walk.More():
        spots.append(walk.Current())
        walk.Next()
    if not spots:
        raise ValueError('Snap groove: the hook does not stand in this part. Put the two parts together as they are when latched, so the catch goes into the wall')
    made, wall = solid, _flats(shape_of(solid))
    for spot in spots:
        found = _closest_box(spot, wall)
        if not found:
            raise ValueError('Snap groove: the place where the hook stands in this part has no flat side')
        frame, (x0, y0, z0, x1, y1, z1) = found
        origin = frame.Location()
        place = lambda x, y, z: [getattr(origin, axis)() + x * getattr(frame.XDirection(), axis)() + y * getattr(frame.YDirection(), axis)() + z * getattr(frame.Direction(), axis)()
                                 for axis in 'XYZ']
        tool = native_solid({'op': 'room_box', 'corner': place(x0 - room, y0 - room, z0 - room), 'axis': [getattr(frame.Direction(), axis)() for axis in 'XYZ'],
                             'along': [getattr(frame.XDirection(), axis)() for axis in 'XYZ'], 'size': [x1 - x0 + 2 * room, y1 - y0 + 2 * room, z1 - z0 + 2 * room]})
        cut = KERNEL['booleanDifference'][3]({'target': made, 'tool': tool})
        made = cut.get('solid', cut)
    walk, pieces = TopExp_Explorer(shape_of(made), TopAbs_SOLID), 0
    while walk.More():
        pieces += 1
        walk.Next()
    if pieces != 1:
        raise ValueError('Snap groove: the pocket cuts the part in two. Is the hook in the wall by its catch only?')
    return {'solid': made, 'count': len(spots)}
