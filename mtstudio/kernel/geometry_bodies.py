"""Whole-body tools of Model > Create and Model > Modify > Bodies: a bounding solid (stock size), boundary fill (cells of a partition of
solids and planes), removing a body from a multi-body result, Open CASCADE half-space trims and wedges.

Each operation's solid is rebuilt from a pure build spec (see native_solid): the spec holds the operand specs, the planes and the picked
points, so a cached or restored model rebuilds the same body."""
import math

TOLERANCE = 1e-9


def _xyz(p):
    return [p.X(), p.Y(), p.Z()]


def _volume(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(shape, props)
    return props.Mass()


def solids_of(shape):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_solid
    found, explorer = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        found.append(occ_solid(explorer.Current()))
        explorer.Next()
    return found


def compound(shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    result, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(result)
    for shape in shapes:
        builder.Add(result, shape)
    return result


def _limits(shapes, optimal=True):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    for shape in shapes:
        BRepBndLib.AddOptimal_s(shape, box, False, False)
    return list(bbox_limits(box))


def _inside(solid, point):
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    from OCP.gp import gp_Pnt
    return BRepClass3d_SolidClassifier(solid, gp_Pnt(*point), 1e-7).State() in (TopAbs_IN, TopAbs_ON)


def _distance(shape, point):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    measure = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), shape)
    return measure.Value() if measure.IsDone() else math.inf


# ---------------------------------------------------------------- bounding solid
def op_bounding_solid(raw):
    """The smallest box round a solid: lined up with the model axes (kind "aligned") or turned to fit the part as tightly as Open CASCADE's
    oriented box can (kind "oriented", Bnd_OBB), grown by `margin` on every side. length, width and thickness are its sizes, largest first:
    the stock a part is cut from, as Make > Cost wants it."""
    from mtstudio.kernel.geometry_kernel import _num, native_solid, shape_of
    shape = shape_of(raw['solid'])
    kind = str(raw.get('kind') or 'aligned').strip().lower()
    margin = _num(raw.get('margin', 0.0), 'margin', nonnegative=True)
    if kind == 'aligned':
        limits = _limits([shape])
        axes = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
        sizes = [limits[3 + i] - limits[i] + 2 * margin for i in range(3)]
        corner = [limits[i] - margin for i in range(3)]
    elif kind == 'oriented':
        from OCP.Bnd import Bnd_OBB
        from OCP.BRepBndLib import BRepBndLib
        box = Bnd_OBB()
        BRepBndLib.AddOBB_s(shape, box, False, True, False)
        axes = [_xyz(box.XDirection()), _xyz(box.YDirection()), _xyz(box.ZDirection())]
        halves = [box.XHSize(), box.YHSize(), box.ZHSize()]
        centre = _xyz(box.Center())
        sizes = [2 * h + 2 * margin for h in halves]
        corner = [centre[i] - sum((halves[k] + margin) * axes[k][i] for k in range(3)) for i in range(3)]
        if _dot(_cross(axes[0], axes[1]), axes[2]) < 0:      # a right-handed frame for the box builder
            axes[2] = [-c for c in axes[2]]
            corner = [corner[i] - sizes[2] * axes[2][i] for i in range(3)]
    else:
        raise ValueError('kind must be "aligned" or "oriented"')
    if min(sizes) <= TOLERANCE:
        raise ValueError('The solid is flat in one direction: give a margin so the box has a thickness')
    solid = native_solid({'op': 'p1_frame_box', 'corner': [round(c, 12) for c in corner], 'x': [round(c, 12) for c in axes[0]],
                          'z': [round(c, 12) for c in axes[2]], 'sizes': [round(s, 12) for s in sizes]})
    ordered = sorted(sizes, reverse=True)
    solid['properties'] = {**(solid.get('properties') or {}), 'Stock size': ' x '.join(f'{s * 1000:.6g}' for s in ordered) + ' mm'}
    return {'solid': solid, 'length': ordered[0], 'width': ordered[1], 'thickness': ordered[2]}


def _dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def make_frame_box(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    return BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*s['corner']), gp_Dir(*s['z']), gp_Dir(*s['x'])), *s['sizes']).Shape()


# ---------------------------------------------------------------- boundary fill
def _plane_face(origin, normal, size):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt
    return BRepBuilderAPI_MakeFace(gp_Pln(gp_Ax3(gp_Pnt(*origin), gp_Dir(*normal))), -size, size, -size, size).Face()


def op_boundary_fill(raw):
    """Boundary fill: the solids, planes and surfaces given cut space into cells (Open CASCADE BOPAlgo_MakerVolume); the cells holding the
    points in `at` are kept and joined. The planes are cut to twice the box round the solids, so a plane through a part splits it, and planes alone
    must close a cell with the solids. Use it to fill the space between parts, take the overlap of several bodies, or keep a slice."""
    from mtstudio.kernel.geometry_kernel import _point, native_solid, spec_of
    solids = [spec_of(solid) for solid in raw.get('solids') or []]
    planes = []
    for plane in raw.get('planes') or []:
        normal = [float(c) for c in plane['normal']]
        size = math.sqrt(sum(c * c for c in normal))
        if size <= TOLERANCE:
            raise ValueError('A plane has no normal')
        planes.append([[float(c) for c in plane['origin']], [c / size for c in normal]])
    near = [list(_point(point, 'at')) for point in raw.get('at') or []]
    if not solids:
        raise ValueError('Boundary fill needs at least one solid (the planes are cut to the box round the solids)')
    if not near:
        raise ValueError('Put a point in each cell to keep (at): click inside the region in the 3D view, or type its coordinates')
    spec = {'op': 'p1_boundary_fill', 'solids': solids, 'planes': planes, 'near': near}
    if raw.get('surfaces'):        # surfaces (a filled surface, a patch, a planar face) cut space as they are, not extended
        from mtstudio.kernel.geometry_thicken import surface_recipe
        spec['surfaces'] = [surface_recipe(surface) for surface in raw['surfaces']]
    return native_solid(spec)


def make_boundary_fill(s):
    from OCP.BOPAlgo import BOPAlgo_MakerVolume
    from mtstudio.kernel.geometry_kernel import _bodies, build_shape
    from mtstudio.kernel.occ_compat import list_of_shape
    shapes = [build_shape(spec) for spec in s['solids']]
    limits = _limits(shapes)
    size = 2 * max(math.dist(limits[:3], limits[3:]), 1e-3)
    arguments = list_of_shape()
    for shape in shapes:
        arguments.Append(shape)
    for origin, normal in s['planes']:
        arguments.Append(_plane_face(origin, normal, size))
    if s.get('surfaces'):
        from mtstudio.kernel.geometry_thicken import recipe_face
        for recipe in s['surfaces']:
            arguments.Append(recipe_face(recipe))
    maker = BOPAlgo_MakerVolume()
    maker.SetArguments(arguments)
    maker.SetRunParallel(False)
    maker.SetIntersect(True)
    maker.Perform()
    if maker.HasErrors():
        raise ValueError('Open CASCADE could not split space by those solids and planes')
    cells = solids_of(maker.Shape())
    if not cells:
        raise ValueError('The solids and planes close no cell')
    kept = []
    for point in s['near']:
        holding = [cell for cell in cells if _inside(cell, point)]
        if not holding:
            where = ', '.join(f'{c * 1000:g}' for c in point)
            raise ValueError(f'No closed cell holds the point ({where}) mm: it is outside every solid and region the planes close')
        smallest = min(holding, key=_volume)      # a point on a wall between two cells takes the smaller one
        if not any(smallest.IsSame(cell) for cell in kept):
            kept.append(smallest)
    return _bodies(_joined(kept), 'Boundary fill')


def _joined(cells):
    """Cells fused into as few solids as possible, the walls between neighbours removed."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from mtstudio.kernel.occ_compat import list_of_shape
    if len(cells) == 1:
        return cells[0]
    fuse = BRepAlgoAPI_Fuse()
    first, rest = list_of_shape(), list_of_shape()
    first.Append(cells[0])
    for cell in cells[1:]:
        rest.Append(cell)
    fuse.SetArguments(first)
    fuse.SetTools(rest)
    fuse.SetRunParallel(False)
    fuse.Build()
    if not fuse.IsDone():
        raise ValueError('The kept cells could not be joined')
    merge = ShapeUpgrade_UnifySameDomain(fuse.Shape(), True, True, True)
    merge.Build()
    return merge.Shape()


# ---------------------------------------------------------------- remove a body
def op_remove_bodies(raw):
    """A multi-body result without some of its bodies: each point in `at` names the body it lies in (or the nearest). The bodies are only
    left out of this result; the features that made them are still there, so taking the operation away brings them back. mode "keep"
    (Audit PF-052, 2026-12-08: SolidWorks' Delete/Keep Body) turns it round: only the bodies the points name are kept."""
    from mtstudio.kernel.geometry_kernel import _carry, _point, native_solid, spec_of
    near = [list(_point(point, 'at')) for point in raw.get('at') or []]
    mode = str(raw.get('mode') or 'remove').strip().strip('"').lower()
    if mode not in ('remove', 'keep'):
        raise ValueError('mode must be remove or keep')
    if not near:
        raise ValueError(f'Name the body to {mode} with a point on it (at): click it in the 3D view')
    spec = {'op': 'p1_remove_bodies', 'solid': spec_of(raw['solid']), 'near': near}
    if mode == 'keep':     # only then, so a Remove body saved before keeps its build (and cache) key
        spec['keep'] = True
    return _carry(native_solid(spec), raw['solid'])


def picked_bodies(bodies, near, what='body'):
    """The indexes of the bodies the points name: the body each point lies in, else the nearest one (refused when none is near)."""
    picked = set()
    for point in near:
        inside = [i for i, body in enumerate(bodies) if _inside(body, point)]
        if inside:
            picked.update(inside)
            continue
        gaps = [(_distance(body, point), i) for i, body in enumerate(bodies)]
        gap, index = min(gaps)
        if gap > 0.05 * max(math.dist(_limits(bodies)[:3], _limits(bodies)[3:]), 1e-6):
            raise ValueError(f'No {what} near the point ({", ".join(f"{c * 1000:g}" for c in point)}) mm')
        picked.add(index)
    return picked


def make_remove_bodies(s):
    from mtstudio.kernel.geometry_kernel import _bodies, build_shape
    bodies = solids_of(build_shape(s['solid']))
    named = picked_bodies(bodies, s['near'])
    kept = [body for i, body in enumerate(bodies) if (i in named) == bool(s.get('keep'))]
    if not kept:
        raise ValueError('Every body would be removed: nothing is left')
    return _bodies(compound(kept) if len(kept) > 1 else kept[0], 'Keep body' if s.get('keep') else 'Remove body')


# ---------------------------------------------------------------- half-space and wedge
def op_half_space_trim(raw):
    """The part of a solid on one side of a plane, the side that holds `keep` (Open CASCADE BRepPrimAPI_MakeHalfSpace and a common): a
    half-model, a section, a part cut to length, with the side named by a point instead of by the plane's normal."""
    from mtstudio.kernel.geometry_kernel import _carry, _point, _unit, native_solid, spec_of
    plane = raw['plane']
    origin, normal = [float(c) for c in plane['origin']], _unit(plane['normal'], 'Half-space trim')
    keep = list(_point(raw['keep'], 'keep'))
    if abs(sum((keep[i] - origin[i]) * normal[i] for i in range(3))) <= 1e-9:
        raise ValueError('The keep point lies on the plane: put it on the side to keep')
    return _carry(native_solid({'op': 'p1_half_space', 'solid': spec_of(raw['solid']), 'origin': origin, 'normal': normal, 'keep': keep}), raw['solid'])


def make_half_space(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeHalfSpace
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _bodies, build_shape
    base = build_shape(s['solid'])
    limits = _limits([base])
    size = 4 * math.dist(limits[:3], limits[3:]) + 1.0
    half = BRepPrimAPI_MakeHalfSpace(_plane_face(s['origin'], s['normal'], size), gp_Pnt(*s['keep'])).Solid()
    common = tuned_boolean(BRepAlgoAPI_Common, base, half)
    common.Build()
    if not common.IsDone():
        raise ValueError('The half-space could not trim the solid')
    try:
        return _bodies(common.Shape(), 'Half-space trim')
    except ValueError as error:
        if 'empty' in str(error):
            raise ValueError('Nothing of the solid is on the side of the plane that holds the keep point') from error
        raise


def op_wedge(raw):
    """Open CASCADE wedge (BRepPrimAPI_MakeWedge): a box sizeX by sizeY on the floor at the corner, sizeZ high, whose top is narrowed in X to
    topLength starting topOffset from the corner (topLength 0 is a ramp with a sharp ridge). The volume is sizeY sizeZ (sizeX + topLength) / 2."""
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid
    corner = list(_point(raw['corner'], 'corner'))
    dx, dy, dz = (_num(raw[k], k, positive=True) for k in ('sizeX', 'sizeY', 'sizeZ'))
    top = _num(raw.get('topLength', 0.0), 'topLength', nonnegative=True)
    offset = _num(raw.get('topOffset', 0.0), 'topOffset')
    return native_solid({'op': 'p1_wedge', 'corner': corner, 'sizes': [dx, dy, dz], 'top': [offset, offset + top]})


def make_wedge(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeWedge
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    dx, dy, dz = s['sizes']
    x, y, z = s['corner']
    # the wedge's own height axis (its local Y) is the model's Z: local X = +X, local Z = -Y, so the frame starts at the far side in Y
    frame = gp_Ax2(gp_Pnt(x, y + dy, z), gp_Dir(0, -1, 0), gp_Dir(1, 0, 0))
    low, high = s['top']
    return BRepPrimAPI_MakeWedge(frame, dx, dz, dy, low, 0.0, high, dy).Solid()
