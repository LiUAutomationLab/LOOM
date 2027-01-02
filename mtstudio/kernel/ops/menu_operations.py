"""Platform operations used by the right-click menus.

layOnFace: turn a solid so a picked flat face lies on the build plate (the XY plane, the solid above it), the way a slicer lays a part on a
face for printing. It is the "Print Face" item of the face menu. The part keeps its X/Y position under the picked point.
"""
from mtstudio.kernel.geometry_kernel import _face_normal, _nearest_shapes, _transformed, _unique_faces, picked_point, shape_of


def op_lay_on_face(raw):
    solid = raw['solid']
    picks = raw.get('at') or []
    if not picks:
        raise ValueError('Lay on face needs a point on the flat face to lay down (at)')
    point = picked_point(picks[0])
    shape = shape_of(solid)
    found = _nearest_shapes(shape, _unique_faces(shape), [point], 'face', [point.facing] if point.facing else None)
    face = found[0] if isinstance(found, list) else found
    if isinstance(face, (list, tuple)):
        face = face[0]
    normal = _face_normal(face)
    if normal is None:
        raise ValueError('Lay on face needs a flat face: the picked face is curved')
    # the face's outward normal is turned to point straight down, and the picked point lands on the plate at its own X and Y
    return _transformed(solid, kind='mate', from_origin=tuple(point), from_axis=tuple(normal), to_origin=(point[0], point[1], 0.0),
                        to_axis=(0.0, 0.0, -1.0), angle=0.0, offset=0.0)


KERNEL_OPS = {
    'layOnFace': ({'solid': 'Solid', 'at': 'List<Point>'}, {'solid': 'Solid'}, {'solid': 'inputs.solid', 'at': 'inputs.at'}, op_lay_on_face,
                  'Turns a solid so the picked flat face lies on the XY plane with the solid above it (lay flat for printing)'),
}


def face_grain(face):
    """What the brushing of a face follows, in metres: its middle, the axis through it, the way straight brushing runs (`along`, None on a round
    face: there it runs round the axis) and the face's size. The middle of a round flat face is that of its outer circle, so holes do not shift it."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepTools import BRepTools
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_SurfaceOfRevolution, GeomAbs_Torus
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    xyz = lambda item: [item.X(), item.Y(), item.Z()]
    surface, props, box = BRepAdaptor_Surface(face), GProp_GProps(), Bnd_Box()
    BRepGProp.SurfaceProperties_s(face, props)
    BRepBndLib.AddOptimal_s(face, box, False, False)
    low, high = box.CornerMin(), box.CornerMax()
    size, kind, principal = low.Distance(high), surface.GetType(), props.PrincipalProperties()
    round_faces = {GeomAbs_Cylinder: 'Cylinder', GeomAbs_Cone: 'Cone', GeomAbs_Torus: 'Torus'}
    if kind in round_faces:
        axis = getattr(surface, round_faces[kind])().Axis()
        return {'centre': xyz(axis.Location()), 'axis': xyz(axis.Direction()), 'along': None, 'size': size}
    if kind == GeomAbs_SurfaceOfRevolution:
        axis = surface.AxeOfRevolution()
        return {'centre': xyz(axis.Location()), 'axis': xyz(axis.Direction()), 'along': None, 'size': size}
    if kind == GeomAbs_Sphere:
        position = surface.Sphere().Position()
        return {'centre': xyz(position.Location()), 'axis': xyz(position.Direction()), 'along': None, 'size': size}
    centre = xyz(props.CentreOfMass())
    # the least moment of a flat face is about its long direction, the largest about its normal
    moments = sorted(zip(principal.Moments(), (principal.FirstAxisOfInertia(), principal.SecondAxisOfInertia(), principal.ThirdAxisOfInertia())), key=lambda row: row[0])
    along, axis = xyz(moments[0][1]), xyz(moments[2][1])
    if kind == GeomAbs_Plane:
        axis = xyz(surface.Plane().Axis().Direction())
        explorer = TopExp_Explorer(BRepTools.OuterWire_s(face), TopAbs_EDGE)
        while explorer.More():
            curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
            if curve.GetType() == GeomAbs_Circle and abs(curve.LastParameter() - curve.FirstParameter()) > 3.0:
                centre = xyz(curve.Circle().Location())
                break
            explorer.Next()
    return {'centre': centre, 'axis': axis, 'along': along, 'size': size}


def face_tints(mesh):
    """[[face index in the preview mesh (face_ends order), '#rrggbb', texture maps, finish]] (the last two only when given) for a solid with face appearances (Manage > Appearance on a face),
    so the 3D view draws those faces in their own colour. The preview mesh lists faces in TopExp order, skipping faces with no triangles."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel.ops.make import face_colour_map
    from mtstudio.kernel.occ_compat import occ_face
    records = mesh.get('face_colours') if isinstance(mesh, dict) else None
    if not records or not mesh.get('face_ends'):
        return []
    shape = shape_of(mesh)
    painted = face_colour_map(shape, records, appearances=True)
    if not painted:
        return []
    from mtstudio.kernel.geometry_mesh import _sliver
    all_faces, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        all_faces.append(occ_face(explorer.Current()))
        explorer.Next()
    # Which faces the preview mesh has. The shape may carry no triangles at all (read back from the solid store, which keeps the B-rep only, or rebuilt
    # while the mesh came from disk), or only those of operands meshed earlier: then the mesh has every face but the slivers solid_mesh skips.
    if len(all_faces) == len(mesh['face_ends']):
        shown = all_faces
    else:
        meshed = [face for face in all_faces if BRep_Tool.Triangulation_s(face, TopLoc_Location()) is not None]
        shown = meshed if len(meshed) == len(mesh['face_ends']) else [face for face in all_faces if not _sliver(face)]
    tints = []
    for index, face in enumerate(shown):
        colour = next((c for f, c in painted if f.IsSame(face)), None)
        if colour:
            row = [index, colour['colour']]
            if colour.get('maps') or colour.get('finish'):
                row.append(colour.get('maps') or {})
            if colour.get('finish'):   # with the line or centre its brushing follows
                row.append({'finish': colour['finish'], **face_grain(face)})
            tints.append(row)
    return tints
