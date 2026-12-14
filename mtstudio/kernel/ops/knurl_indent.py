"""Knurl and indent (docs/feature-gaps/CAD_TOOL_SWEEP.md, checked by hand):

    knurl     V grooves cut into the cylindrical face picked by `at`: straight (along the axis) or diamond (two helical sets of opposite hand,
              `angle` to the axis), `pitch` apart round the circumference and `depth` deep, over the face's length
    indent    the shape of a tool body pressed into a target: cut leaves a pocket of the tool grown by `clearance`; form also adds a wall
              `thickness` thick round that pocket where the tool pushed in, so a thin part gets a raised dent instead of a hole
"""
from __future__ import annotations

import math


# ---------------------------------------------------------------- knurl
def op_knurl(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, spec_of
    picks = raw.get('at') or []
    if not picks:
        raise ValueError('Knurl needs a point on the round face to knurl (at)')
    style = str(raw.get('style') or 'diamond').strip().lower()
    if style not in ('straight', 'diamond'):
        raise ValueError('style is straight or diamond')
    spec = {'op': 'p34_knurl', 'solid': spec_of(raw['solid']), 'at': list(_point(picks[0], 'at')), 'style': style,
            'pitch': _num(raw.get('pitch') or 0.001, 'pitch', positive=True), 'depth': _num(raw.get('depth') or 0.0004, 'depth', positive=True),
            'angle': _num(raw.get('angle') or math.radians(30), 'angle', positive=True)}
    return _carry(native_solid(spec), raw['solid'])


def _cylinder_face(shape, pick):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import occ_face
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*pick)).Vertex()
    best, gap = None, math.inf
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        if BRepAdaptor_Surface(face).GetType() == GeomAbs_Cylinder:
            distance = BRepExtrema_DistShapeShape(vertex, face)
            if distance.IsDone() and distance.Value() < gap:
                best, gap = face, distance.Value()
        explorer.Next()
    if best is None:
        raise ValueError('Knurl: the solid has no round (cylindrical) face to knurl')
    return best


def make_knurl(s):
    import numpy as np
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.kernel_options import tune
    from mtstudio.kernel.occ_compat import list_of_shape
    shape = build_shape(s['solid'])
    face = _cylinder_face(shape, s['at'])
    cylinder = BRepAdaptor_Surface(face).Cylinder()
    radius = cylinder.Radius()
    axis = cylinder.Axis()
    o = np.array([axis.Location().X(), axis.Location().Y(), axis.Location().Z()])
    z = np.array([axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()])
    _, _, v1, v2 = BRepTools.UVBounds_s(face)
    v1, v2 = v1 - s['pitch'], v2 + s['pitch']                     # run the grooves off both ends of the face
    xref = cylinder.XAxis().Direction()
    x = np.array([xref.X(), xref.Y(), xref.Z()])
    y = np.cross(z, x)
    count = max(6, int(round(2 * math.pi * radius / s['pitch'])))
    half = math.pi * radius / count * 0.9                           # half the groove width at the surface
    depth, out = s['depth'], s['pitch']
    if depth >= radius * 0.5:
        raise ValueError('Knurl: the depth is too large for this diameter')

    def groove_section(at_v, along):
        """The V groove's triangle (apex `depth` in, mouth a little outside the face) square to `along`, at height at_v, on the +x side."""
        base = o + z * at_v
        apex = base + x * (radius - depth)
        side = np.cross(along, x)
        side /= np.linalg.norm(side)
        mouth = base + x * (radius + out)
        widen = half * (radius + out) / radius
        pts = [apex, mouth + side * widen, mouth - side * widen]
        poly = BRepBuilderAPI_MakePolygon(*(gp_Pnt(*p) for p in pts), True)
        return BRepBuilderAPI_MakeFace(poly.Wire()).Face()

    if s['style'] == 'straight':
        seed = BRepPrimAPI_MakePrism(groove_section(v1, z), gp_Vec(*(z * (v2 - v1)))).Shape()
        hands = [(seed, 0.0)]
    else:
        lead = 2 * math.pi * radius / math.tan(s['angle'])         # the helix rise in one turn: angle to the axis at the surface
        hands = [(_helical_groove(groove_section, o, x, y, z, v1, v2, radius, lead, hand), 0.0) for hand in (1, -1)]
    for seed, _ in hands:          # one cut per hand: grooves of one hand never cross each other, so each cut stays simple
        arguments, cutters = list_of_shape(), list_of_shape()
        arguments.Append(shape)
        for k in range(count):
            turn = gp_Trsf()
            turn.SetRotation(gp_Ax1(gp_Pnt(*o), gp_Dir(*z)), 2 * math.pi * k / count)
            cutters.Append(BRepBuilderAPI_Transform(seed, turn, True).Shape())
        cut = tune(BRepAlgoAPI_Cut())
        cut.SetArguments(arguments)
        cut.SetTools(cutters)
        cut.Build()
        if not cut.IsDone() or cut.Shape().IsNull():
            raise ValueError('Knurl: the grooves could not be cut; try a larger pitch')
        shape = cut.Shape()
    return _single_solid(shape, 'Knurl')


def _helical_groove(section, o, x, y, z, v1, v2, radius, lead, hand):
    """One V groove swept along a helix on the cylinder (radius) from height v1 to v2, turning `hand` (+1 right, -1 left)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.BRepLib import BRepLib
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from OCP.Geom2d import Geom2d_Line
    from OCP.Geom import Geom_CylindricalSurface
    from OCP.gp import gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d
    import numpy as np
    surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(*(o + z * v1)), gp_Dir(*z), gp_Dir(*x)), radius)
    height = v2 - v1
    turns = height / lead
    line = Geom2d_Line(gp_Pnt2d(0, 0), gp_Dir2d(hand * 2 * math.pi, lead))
    length = math.hypot(2 * math.pi * turns, height)
    edge = BRepBuilderAPI_MakeEdge(line, surface, 0.0, length).Edge()
    BRepLib.BuildCurves3d_s(edge)
    spine = BRepBuilderAPI_MakeWire(edge).Wire()
    along = z * lead + y * hand * 2 * math.pi * radius
    along = along / np.linalg.norm(along)
    pipe = BRepOffsetAPI_MakePipeShell(spine)
    pipe.SetMode(gp_Dir(*z))                     # the section keeps facing the axis while it winds (as a thread does)
    from OCP.BRepTools import BRepTools
    pipe.Add(BRepTools.OuterWire_s(section(v1, along)), False, False)
    pipe.Build()
    if not pipe.IsDone() or not pipe.MakeSolid():
        raise ValueError('Knurl: a diamond groove could not be swept; try another angle or pitch')
    return pipe.Shape()


# ---------------------------------------------------------------- indent
def op_indent(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, spec_of
    mode = str(raw.get('mode') or 'form').strip().lower()
    if mode not in ('cut', 'form'):
        raise ValueError('mode is cut (a pocket) or form (a raised dent with a wall)')
    thickness = _num(raw.get('thickness') or 0.0, 'thickness', nonnegative=True)
    if mode == 'form' and thickness <= 0:
        raise ValueError('Indent form needs a wall thickness above 0')
    spec = {'op': 'p34_indent', 'target': spec_of(raw['target']), 'tool': spec_of(raw['tool']), 'mode': mode, 'thickness': thickness,
            'clearance': _num(raw.get('clearance') or 0.0, 'clearance', nonnegative=True)}
    return _carry(native_solid(spec), raw['target'])


def _grown(shape, by):
    if by <= 0:
        return shape
    from OCP.BRepOffset import BRepOffset_Skin
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
    from OCP.GeomAbs import GeomAbs_Arc
    maker = BRepOffsetAPI_MakeOffsetShape()
    maker.PerformByJoin(shape, by, 1e-5, BRepOffset_Skin, False, False, GeomAbs_Arc)
    if not maker.IsDone():
        raise ValueError('Indent: the tool could not be grown by the clearance and thickness')
    return _as_solid(maker.Shape())


def _as_solid(shape):
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    if shape.ShapeType() == TopAbs_SOLID:
        return shape
    shells = TopExp_Explorer(shape, TopAbs_SHELL)
    return ShapeFix_Solid().SolidFromShell(TopoDS.Shell(shells.Current())) if shells.More() else shape


def make_indent(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.kernel_options import tune
    target, tool = build_shape(s['target']), build_shape(s['tool'])
    inner = _grown(tool, s['clearance'])

    def run(op):
        op = tune(op)
        op.Build()
        if not op.IsDone() or op.Shape().IsNull():
            raise ValueError('Indent: the tool and the target could not be combined')
        return op.Shape()
    pocket = run(BRepAlgoAPI_Cut(target, inner))
    if s['mode'] == 'cut':
        return _single_solid(pocket, 'Indent')
    outer = _grown(tool, s['clearance'] + s['thickness'])
    wall = run(BRepAlgoAPI_Cut(outer, inner))
    near = _grown(target, s['thickness'])                          # only where the tool pushed into the part: within the part, grown by the wall
    wall = run(BRepAlgoAPI_Common(wall, near))
    return _single_solid(run(BRepAlgoAPI_Fuse(pocket, wall)), 'Indent')


KERNEL_OPS = {
    'knurl': ({'solid': 'Solid', 'at': 'List<Point>', 'style': 'String', 'pitch': 'Length', 'depth': 'Length', 'angle': 'Angle'}, {'solid': 'Solid'},
              {k: 'inputs.' + k for k in ('solid', 'at', 'style', 'pitch', 'depth', 'angle')}, op_knurl,
              'Straight or diamond knurling: V grooves cut into a round face at a pitch and depth'),
    'indent': ({'target': 'Solid', 'tool': 'Solid', 'mode': 'String', 'thickness': 'Length', 'clearance': 'Length'}, {'solid': 'Solid'},
               {k: 'inputs.' + k for k in ('target', 'tool', 'mode', 'thickness', 'clearance')}, op_indent,
               'The shape of a tool pressed into a target: a pocket (cut) or a raised dent with a wall (form)'),
}

BUILDERS = {'p34_knurl': make_knurl, 'p34_indent': make_indent}
