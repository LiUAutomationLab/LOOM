"""Face edits of Model > Modify > Faces, on Open CASCADE calls the Studio did not use before:

- Offset face: chosen faces moved along their own normals, the rest kept (BRepOffset_MakeOffset with an offset per face). Unlike Press pull
  it works on curved faces too: a bore made larger, a boss made fatter.
- Offset surface: one face copied as a surface a distance off it (BRepOffset_MakeSimpleOffset).
- Replace face: a face swapped for another surface, a plane or a face of another solid, the solid extended or cut back to it
  (BRepFeat_MakePrism up to that face, with the face as its own sketch, so nothing has to be measured).
- Reshape face: a face rebuilt as a smooth surface through its own edges and points it must pass through (BRepOffsetAPI_MakeFilling), put
  in the solid in place of the old one (BRepTools_ReShape) and sewn back into a closed solid.
- Split face: a face cut in two along the line a plane makes on it (BRepFeat_SplitShape): split lines for draft, decals and parting.

Faces are named by points near them (`at`, a Pick from the 3D view), as Press pull and Fillet name theirs; the points live in the build spec,
so the face is found again when the part is rebuilt."""
import math

TOLERANCE = 1e-9


def _volume(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(shape, props)
    return props.Mass()


def picked_spec(raw, key='at', solid_key='solid', count=None):
    """The build-spec fields that name faces of a solid: its spec, the points and the directions they carry."""
    from mtstudio.kernel.geometry_kernel import _facing_of, _point, spec_of
    values = raw.get(key) or []
    near = [list(_point(point, key)) for point in values]
    if not near:
        raise ValueError(f'Name the face with a point on it ({key}): pick it in the 3D view')
    if count is not None and len(near) != count:
        raise ValueError(f'Pick {count} point{"s" if count > 1 else ""} in {key}')
    spec = {'solid': spec_of(raw[solid_key]), 'near': near}
    facing = _facing_of(values)
    if facing:
        spec['facing'] = facing
    return spec


def faces_named(shape, s, near_key='near', facing_key='facing'):
    from mtstudio.kernel.geometry_kernel import _select_faces
    return _select_faces(shape, '', s[near_key], s.get(facing_key))


def as_solid(shape, what):
    """A solid from what an offset or a sewing gives back (a solid, or a closed shell)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_kernel import _bodies
    from mtstudio.kernel.occ_compat import _cast
    if TopExp_Explorer(shape, TopAbs_SOLID).More():
        return _bodies(shape, what)
    explorer = TopExp_Explorer(shape, TopAbs_SHELL)
    if not explorer.More():
        raise ValueError(f'{what} produced no closed skin')
    maker = BRepBuilderAPI_MakeSolid(_cast('Shell', explorer.Current()))
    fix = ShapeFix_Solid(maker.Solid())
    fix.Perform()
    solid = fix.Solid()
    if not BRepCheck_Analyzer(solid).IsValid() or _volume(solid) <= 0:
        raise ValueError(f'{what} did not close into a valid solid')
    return _bodies(solid, what)


# ---------------------------------------------------------------- offset face
def op_offset_faces(raw):
    """Offset face: the faces named by `at` moved by `distance` along their outward normals (positive adds material, negative takes it
    away); every other face stays where it is and the neighbours are extended or trimmed to meet. Works on flat and curved faces: a hole's
    wall offset by -1 mm makes the hole 2 mm wider."""
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid
    distance = _num(raw['distance'], 'distance')
    if abs(distance) <= TOLERANCE:
        raise ValueError('The offset distance must not be zero')
    return _carry(native_solid({'op': 'p1_offset_faces', **picked_spec(raw), 'distance': distance}), raw['solid'])


def make_offset_faces(s):
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepOffset import BRepOffset_MakeOffset, BRepOffset_Skin
    from OCP.GeomAbs import GeomAbs_Intersection
    from mtstudio.kernel.geometry_kernel import build_shape
    base = build_shape(s['solid'])
    maker = BRepOffset_MakeOffset()
    maker.Initialize(base, 0.0, 1e-7, BRepOffset_Skin, False, False, GeomAbs_Intersection, False, False)
    for face in faces_named(base, s):
        maker.SetOffsetOnFace(face, s['distance'])
    maker.MakeOffsetShape()
    if not maker.IsDone() or maker.Shape().IsNull():
        raise ValueError(f'Open CASCADE could not offset the face ({maker.Error()}): the distance may be larger than the neighbouring faces allow')
    result = as_solid(maker.Shape(), 'Offset face')
    if not BRepCheck_Analyzer(result).IsValid():
        raise ValueError('The offset face left an invalid solid: try a smaller distance')
    return result


# ---------------------------------------------------------------- offset surface (simple offset)
def op_offset_surface(raw):
    """Offset surface: a copy of one face of a solid, `distance` off it along its outward normal (Open CASCADE BRepOffset_MakeSimpleOffset:
    the surface is offset and its edges follow, with no trimming against the neighbours). A skin, a coating line, a clearance surface."""
    from mtstudio.kernel.geometry_kernel import _num, build_shape
    from mtstudio.kernel.geometry_surfaces_curves import face_mesh
    spec = picked_spec(raw, count=1)
    distance = _num(raw['distance'], 'distance')
    face = simple_offset_face(build_shape(spec['solid']), spec, distance)
    mesh = face_mesh(face)
    mesh.update({'representation': 'offset surface', 'surface_spec': {'kind': 'offset face', **spec, 'distance': distance}})
    return {'surface': mesh, 'area': mesh.get('area', _area(face))}


def _area(face):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return props.Mass()


def simple_offset_face(base, s, distance):
    from OCP.BRepOffset import BRepOffset_MakeSimpleOffset
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    faces = faces_named(base, s)
    if len(faces) != 1:
        raise ValueError(f'The point names {len(faces)} faces; pick a point inside one face')
    if abs(distance) <= TOLERANCE:
        return faces[0]
    maker = BRepOffset_MakeSimpleOffset(faces[0], distance)
    maker.Perform()
    if not maker.IsDone():
        raise ValueError(f'Open CASCADE could not offset the surface ({maker.GetError()})')
    explorer = TopExp_Explorer(maker.GetResultShape(), TopAbs_FACE)
    if not explorer.More():
        raise ValueError('The offset gave no surface')
    return occ_face(explorer.Current())


# ---------------------------------------------------------------- replace face
def op_replace_face(raw):
    """Replace face: the face named by `at` is swapped for another surface, either a plane or a face of another solid (target and targetAt).
    The solid is extended out to the new surface or cut back to it (Open CASCADE BRepFeat_MakePrism up to that face, the old face as its own
    sketch); the sides follow the old face's outline along its normal. A box top replaced by a curved face of another part takes its shape."""
    from mtstudio.kernel.geometry_kernel import _carry, _unit, native_solid, spec_of
    spec = {'op': 'p1_replace_face', **picked_spec(raw, count=1)}
    if isinstance(raw.get('target'), dict) and raw.get('targetAt'):
        named = picked_spec({'solid': raw['target'], 'at': raw['targetAt']}, count=1)
        spec.update({'target': named['solid'], 'target_near': named['near']})
        if named.get('facing'):
            spec['target_facing'] = named['facing']
    elif isinstance(raw.get('plane'), dict):
        spec['plane'] = [[float(c) for c in raw['plane']['origin']], _unit(raw['plane']['normal'], 'Replace face')]
    else:
        raise ValueError('Give the new surface: a plane, or a target solid with a point on its face (targetAt)')
    return _carry(native_solid(spec), raw['solid'])


def _big_plane_face(origin, normal, size):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt
    return BRepBuilderAPI_MakeFace(gp_Pln(gp_Ax3(gp_Pnt(*origin), gp_Dir(*normal))), -size, size, -size, size).Face()


def _face_centre_normal(face):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_construct import surface_point
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    centre = props.CentreOfMass()
    return surface_point(face, [centre.X(), centre.Y(), centre.Z()])


def make_replace_face(s):
    from OCP.BRep import BRep_Tool
    from OCP.BRepFeat import BRepFeat_MakePrism
    from OCP.Geom import Geom_Line
    from OCP.GeomAPI import GeomAPI_IntCS
    from OCP.gp import gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_bodies import _limits
    from mtstudio.kernel.geometry_kernel import _bodies, _select_faces, build_shape
    base = build_shape(s['solid'])
    faces = faces_named(base, s)
    if len(faces) != 1:
        raise ValueError(f'The point names {len(faces)} faces; pick a point inside one face')
    face = faces[0]
    if 'plane' in s:
        limits = _limits([base])
        until = _big_plane_face(*s['plane'], 4 * math.dist(limits[:3], limits[3:]) + 1.0)
    else:
        target = build_shape(s['target'])
        found = _select_faces(target, '', s['target_near'], s.get('target_facing'))
        if len(found) != 1:
            raise ValueError(f'The target point names {len(found)} faces; pick a point inside one face')
        until = found[0]
    centre, normal = _face_centre_normal(face)
    meet = GeomAPI_IntCS(Geom_Line(gp_Pnt(*centre), gp_Dir(*normal)), BRep_Tool.Surface_s(until))
    reach = [meet.Parameters(i)[2] for i in range(1, meet.NbPoints() + 1)] if meet.IsDone() else []
    if not reach:
        raise ValueError('The new surface does not lie across the face: nothing to extend or cut back to')
    nearest = min(reach, key=abs)
    if abs(nearest) <= 1e-9:
        raise ValueError('The new surface already passes through the face')
    outward = nearest > 0
    direction = normal if outward else [-c for c in normal]
    from mtstudio.kernel.geometry_features import facing_part
    until = facing_part(until, centre, direction)
    maker = BRepFeat_MakePrism(base, face, face, gp_Dir(*direction), 1 if outward else 0, True)
    maker.Perform(until)
    if not maker.IsDone() or maker.Shape().IsNull():
        raise ValueError('Open CASCADE could not carry the face to the new surface')
    return _bodies(maker.Shape(), 'Replace face')


# ---------------------------------------------------------------- reshape face
def op_reshape_face(raw):
    """Reshape face: the face named by `at` is rebuilt as a smooth surface through its own edges and the points in `through` (Open CASCADE
    BRepOffsetAPI_MakeFilling); BRepTools_ReShape puts it in the solid in place of the old face and the skin is sewn closed again. A flat lid
    domed through a point, a panel bulged."""
    from mtstudio.kernel.geometry_kernel import _carry, _point, native_solid
    through = [list(_point(p, 'through')) for p in raw.get('through') or []]
    if not through:
        raise ValueError('Give at least one point the new surface must pass through (through)')
    return _carry(native_solid({'op': 'p1_reshape_face', **picked_spec(raw, count=1), 'through': through}), raw['solid'])


def make_reshape_face(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeFilling
    from OCP.BRepTools import BRepTools_ReShape
    from OCP.GeomAbs import GeomAbs_C0
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.occ_compat import occ_edge
    base = build_shape(s['solid'])
    faces = faces_named(base, s)
    if len(faces) != 1:
        raise ValueError(f'The point names {len(faces)} faces; pick a point inside one face')
    face = faces[0]
    filling = BRepOffsetAPI_MakeFilling(3, 15, 4, False, 1e-6, 1e-6)     # degree, points on each edge, iterations, anisotropy, 2D and 3D tolerance
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        filling.Add(occ_edge(explorer.Current()), GeomAbs_C0)
        explorer.Next()
    for point in s['through']:
        filling.Add(gp_Pnt(*point))
    filling.Build()
    if not filling.IsDone():
        raise ValueError('Open CASCADE could not build a surface through the face edges and those points')
    reshape = BRepTools_ReShape()
    reshape.Replace(face, filling.Shape())
    replaced = reshape.Apply(base)
    from mtstudio.kernel.kernel_options import sewing as new_sewing
    sewing = new_sewing()
    explorer = TopExp_Explorer(replaced, TopAbs_FACE)
    while explorer.More():
        sewing.Add(explorer.Current())
        explorer.Next()
    sewing.Perform()
    return as_solid(sewing.SewedShape(), 'Reshape face')


# ---------------------------------------------------------------- split face
def op_split_face(raw):
    """Split face: the face named by `at` is cut in two along the line the plane makes on it (Open CASCADE BRepFeat_SplitShape); the solid
    is the same, with one more face. A split line for a draft that changes direction, a decal edge, a parting line."""
    from mtstudio.kernel.geometry_kernel import _carry, _unit, native_solid
    plane = raw['plane']
    return _carry(native_solid({'op': 'p1_split_face', **picked_spec(raw), 'origin': [float(c) for c in plane['origin']],
                                'normal': _unit(plane['normal'], 'Split face')}), raw['solid'])


def make_split_face(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    from OCP.BRepFeat import BRepFeat_SplitShape
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_bodies import _limits
    from mtstudio.kernel.geometry_kernel import _bodies, build_shape
    from mtstudio.kernel.occ_compat import occ_edge
    base = build_shape(s['solid'])
    limits = _limits([base])
    cutter = _big_plane_face(s['origin'], s['normal'], 4 * math.dist(limits[:3], limits[3:]) + 1.0)
    split = BRepFeat_SplitShape(base)
    added = 0
    for face in faces_named(base, s):
        section = BRepAlgoAPI_Section(face, cutter)
        section.Build()
        explorer = TopExp_Explorer(section.Shape(), TopAbs_EDGE)
        while explorer.More():
            split.Add(occ_edge(explorer.Current()), face)
            added += 1
            explorer.Next()
    if not added:
        raise ValueError('The plane does not cross the face')
    split.Build()
    if not split.IsDone():
        raise ValueError('Open CASCADE could not split the face')
    return _bodies(split.Shape(), 'Split face')
