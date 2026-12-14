"""P19: an outline wrapped round a cylinder or cone face at its true lengths, with no limit on how far round (SolidCraft's wrap stops at a quarter
turn). The outline is laid in the developed surface (a cylinder unrolls to a rectangle, a cone to a sector), mapped back to (u, v) of the face,
cut out of the face as a face of its own, and thickened along the face normals (BRepOffset_MakeOffset in thickening mode): joined to the part for
emboss, cut out of it for engrave. Walls stand along the face normals, so on the face the footprint is exact at every height."""
import math

TOLERANCE = 1e-9
MODES = ('emboss', 'engrave')


def op_wrap_on_face(raw):
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_sweep_options import outline_loops
    mode = str(raw.get('mode') or 'emboss').strip().lower()
    if mode not in MODES:
        raise ValueError(f"mode must be one of: {', '.join(MODES)}")
    height = _num(raw.get('height', 0.001), 'height', positive=True)
    points = raw.get('at') or []
    if not points:
        raise ValueError('Pick a point on the curved face to wrap round (at)')
    near = list(_point(points[0], 'at'))
    solid = raw['solid']
    gc.picked_face(shape_of(solid), near)          # fails early when the pick names no single face
    loops, _ = outline_loops(raw['profile'])
    spec = {'op': 'p19_wrap_on_face', 'solid': spec_of(solid), 'loops': [[list(p) for p in loop] for loop in loops], 'near': near,
            'height': height, 'mode': mode}
    return _carry(native_solid(spec), solid)


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


def _geodesic_map(surface, start, displacement):
    """Exponential map of a tangent vector. Geodesic acceleration has no tangent component."""
    from OCP.gp import gp_Pnt, gp_Vec
    p = gp_Pnt()
    du, dv, duu, dvv, duv = (gp_Vec() for _ in range(5))

    def coordinates(vector):
        e, f, g = du.SquareMagnitude(), du.Dot(dv), dv.SquareMagnitude()
        det = e * g - f * f
        if det <= e * g * 1e-12 or det <= 0:
            raise ValueError('The wrap reaches a surface singularity. Choose a different centre or reduce the outline.')
        a, b = vector.Dot(du), vector.Dot(dv)
        return (g * a - f * b) / det, (e * b - f * a) / det

    def derivative(state):
        u, v, a, b = state
        surface.D2(u, v, p, du, dv, duu, dvv, duv)
        acceleration = duu.Multiplied(-a * a).Added(duv.Multiplied(-2 * a * b)).Added(dvv.Multiplied(-b * b))
        return a, b, *coordinates(acceleration)

    surface.D1(*start, p, du, dv)
    state = (*start, *coordinates(gp_Vec(*displacement)))
    def advance(y, slope, step):
        return tuple(value + step * delta for value, delta in zip(y, slope))
    def integrate(y, step):
        k1 = derivative(y)
        k2 = derivative(advance(y, k1, step / 2))
        k3 = derivative(advance(y, k2, step / 2))
        k4 = derivative(advance(y, k3, step))
        return advance(y, [(a + 2*b + 2*c + d)/6 for a,b,c,d in zip(k1,k2,k3,k4)], step)
    t, h = 0.0, 0.125
    while t < 1:
        h = min(h, 1 - t)
        coarse = integrate(state, h)
        fine = integrate(integrate(state, h / 2), h / 2)
        error = surface.Value(*coarse[:2]).Distance(surface.Value(*fine[:2]))
        if error > 1e-8:
            if h < 1e-5:
                raise ValueError('The outline crosses a region too sharply curved for this wrap.')
            h /= 2
            continue
        state = fine
        t += h
        if error < 1e-10:
            h *= 2
    return state[:2]


def make_wrap_on_face(s):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.BRepLib import BRepLib
    from OCP.BRepOffset import BRepOffset_MakeOffset, BRepOffset_Skin
    from OCP.Geom import Geom_ConicalSurface, Geom_CylindricalSurface
    from OCP.Geom2d import Geom2d_Line
    from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.gp import gp_Dir2d, gp_Pnt, gp_Pnt2d, gp_Vec
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_face_edit import as_solid
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    base = build_shape(s['solid'])
    face = gc.picked_face(base, s['near'])
    adaptor = BRepAdaptor_Surface(face)
    kind = adaptor.GetType()
    curved = kind not in (GeomAbs_Cylinder, GeomAbs_Cone)
    if kind == GeomAbs_Cylinder:
        surface = Geom_CylindricalSurface(adaptor.Cylinder())
        radius0, sin_half = adaptor.Cylinder().Radius(), 0.0
    elif kind == GeomAbs_Cone:
        cone = adaptor.Cone()
        surface = Geom_ConicalSurface(cone)
        radius0, sin_half = cone.RefRadius(), math.sin(cone.SemiAngle())
    elif kind == GeomAbs_Plane:
        raise ValueError('Pick a curved face such as a cylinder or a cone, or use Extrude on a flat face.')
    else:
        from OCP.BRep import BRep_Tool
        surface = BRep_Tool.Surface_s(face)
        radius0, sin_half = 0, 0
    # Sketch samples repeat the first vertex to close the loop. Counting it twice
    # shifts the tangent frame and distorts the dimensions of a wrapped sketch.
    loops = [loop[:-1] if math.dist(loop[0], loop[-1]) <= TOLERANCE else loop for loop in s['loops']]
    centre = [sum(p[i] for p in loops[0]) / len(loops[0]) for i in range(3)]
    foot = GeomAPI_ProjectPointOnSurf(gp_Pnt(*(s['near'] if curved else centre)), surface)
    u0, v0 = foot.LowerDistanceParameters()
    pnt, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
    surface.D1(u0, v0, pnt, du, dv)
    origin = [pnt.X(), pnt.Y(), pnt.Z()]
    t, g = _unit([du.X(), du.Y(), du.Z()]), _unit([dv.X(), dv.Y(), dv.Z()])
    r_here = radius0 + v0 * sin_half
    sgn = 1.0 if sin_half >= 0 else -1.0       # a cone whose radius shrinks along +v has its apex ahead of the foot, not behind it
    slant0 = r_here / abs(sin_half) if abs(sin_half) > 1e-9 else 0.0
    if curved:
        from OCP.BRepClass import BRepClass_FaceClassifier
        from OCP.TopAbs import TopAbs_OUT
        from OCP.gp import gp_Quaternion
        # Rotate the sketch rigidly into the tangent plane before tracing. A projection
        # here would shrink an oblique sketch, even in the neighbourhood of its centre.
        plane_normal = gp_Vec()
        for a, b in zip(loops[0], loops[0][1:] + loops[0][:1]):
            plane_normal.Add(gp_Vec(gp_Pnt(*centre), gp_Pnt(*a)).Crossed(gp_Vec(gp_Pnt(*centre), gp_Pnt(*b))))
        tangent_normal = du.Crossed(dv)
        if plane_normal.Dot(tangent_normal) < 0:
            tangent_normal.Reverse()
        rotation = gp_Quaternion(plane_normal, tangent_normal).GetMatrix()

    def to_uv(p):
        if curved:
            from OCP.gp import gp_XYZ
            delta = gp_XYZ(*(p[i] - centre[i] for i in range(3))).Multiplied(rotation)
            uv = _geodesic_map(surface, (u0, v0), delta.Coord())
            if BRepClass_FaceClassifier(face, gp_Pnt2d(*uv), 1e-7).State() == TopAbs_OUT:
                raise ValueError('The wrapped outline leaves the selected face. Move it inward or reduce its size.')
            return uv
        a = sum((p[i] - origin[i]) * t[i] for i in range(3))
        b = sum((p[i] - origin[i]) * g[i] for i in range(3))
        if abs(sin_half) <= 1e-9:
            return u0 + a / radius0, v0 + b
        y = sgn * b + slant0                       # distance from the apex, measured away from it
        if y <= 1e-9:
            raise ValueError('The outline reaches the apex of the cone: keep it clear of the tip')
        return u0 + math.atan2(a, y) / abs(sin_half), v0 + sgn * (math.hypot(a, y) - slant0)

    step = max(math.dist(p, centre) for p in loops[0]) / 12 if curved else 0.04 * r_here
    uv_loops = []
    for loop in loops:
        dense = []
        for a, b in zip(loop, loop[1:] + loop[:1]):
            n = max(1, int(math.ceil(math.dist(a, b) / step)))
            dense += [[a[i] + k / n * (b[i] - a[i]) for i in range(3)] for k in range(n)]
        uv = [to_uv(p) for p in dense]
        uv = [q for k, q in enumerate(uv) if k == 0 or math.dist(q, uv[k - 1]) > 1e-12]
        if len(uv) > 2 and math.dist(uv[0], uv[-1]) <= 1e-12:
            uv.pop()
        uv_loops.append(uv)
    span = max(q[0] for q in uv_loops[0]) - min(q[0] for q in uv_loops[0])
    if not curved and span >= 2 * math.pi - 1e-3:
        raise ValueError('The outline reaches all the way round the face: it must leave a gap')

    def wire(uv, want_ccw):
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(uv, uv[1:] + uv[:1]))
        pts = uv if (area > 0) == want_ccw else uv[::-1]
        maker = BRepBuilderAPI_MakeWire()
        for a, b in zip(pts, pts[1:] + pts[:1]):
            d = (b[0] - a[0], b[1] - a[1])
            length = math.hypot(*d)
            edge = BRepBuilderAPI_MakeEdge(Geom2d_Line(gp_Pnt2d(*a), gp_Dir2d(*d)), surface, 0.0, length).Edge()
            BRepLib.BuildCurves3d_s(edge)
            maker.Add(edge)
        return maker.Wire()

    outer = BRepBuilderAPI_MakeFace(surface, wire(uv_loops[0], True), True)
    for inner in uv_loops[1:]:
        outer.Add(wire(inner, False))
    patch = outer.Face()
    # which way is out of the part: the picked face's outward normal against the surface's own normal
    normal = gp_Vec()
    BRepGProp_Face(face).Normal(*_param_of(face, near=s['near'], surface=surface), gp_Pnt(), normal)
    own = du.Crossed(dv)
    outward = 1.0 if normal.Dot(own) >= 0 else -1.0
    distance = outward * s['height'] if s['mode'] == 'emboss' else -outward * s['height']
    maker = BRepOffset_MakeOffset()
    maker.Initialize(patch, distance, 1e-6, BRepOffset_Skin, False, False, GeomAbs_Arc, True, False)
    maker.MakeOffsetShape()
    if not maker.IsDone():
        raise ValueError('Open CASCADE could not thicken the wrapped outline: try a smaller height or a simpler outline')
    tool = as_solid(maker.Shape(), 'Wrap')
    shape = _boolean_shape('union' if s['mode'] == 'emboss' else 'difference', base, tool)
    return _single_solid(shape, 'Wrap')


def _param_of(face, near, surface):
    """(u, v) of the picked face's own parameters under the pick, for its normal."""
    from OCP.BRep import BRep_Tool
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.gp import gp_Pnt
    geom = BRep_Tool.Surface_s(face)
    projected = GeomAPI_ProjectPointOnSurf(gp_Pnt(*near), geom)
    return projected.LowerDistanceParameters()
