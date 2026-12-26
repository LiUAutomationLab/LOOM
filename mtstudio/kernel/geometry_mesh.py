"""Native solid validation, measurements and preview tessellation."""
from mtstudio.kernel.occ_compat import occ_face, bbox_limits
from mtstudio.kernel.kernel_options import triangulate
from importlib.metadata import version
from functools import lru_cache as _lru_cache
version = _lru_cache(maxsize=None)(version)   # looking a package version up reads the installed metadata: do it once

_VALID = {}          # shapes already found valid (Open CASCADE shapes compare and hash by identity): a Boolean's result is checked by the Boolean,
VALID_KEPT = 512     # then by its keep-bodies test, then by the facts of its module; on a part of 45,000 faces each check was about 0.15 s


def is_valid(shape):
    """BRepCheck_Analyzer(shape).IsValid(), remembered for the shapes that passed: a shape is never changed after it is built."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    if shape in _VALID:
        return True
    if not BRepCheck_Analyzer(shape).IsValid():
        return False
    _remember(shape)
    return True


def _remember(shape):
    if len(_VALID) >= VALID_KEPT:
        _VALID.pop(next(iter(_VALID)))
    _VALID[shape] = True


def valid_as(part, whole):
    """Note that `part` (a solid taken out of `whole`, or the same solids gathered again) is valid when `whole` was found valid; returns `part`."""
    if whole in _VALID:
        _remember(part)
    return part


FREEFORM_FACES = 150    # more spline faces than this: the box comes from a fine triangulation, not from the surfaces themselves


def _past_its_edges(shape, box) -> bool:
    """Does the box reach a good way past every edge of the shape? A dome does, and so does a trimmed surface whose box was read too big."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    edges, walk = Bnd_Box(), TopExp_Explorer(shape, TopAbs_EDGE)
    while walk.More():
        BRepBndLib.AddOptimal_s(walk.Current(), edges, False, False)
        walk.Next()
    if edges.IsVoid() or box.IsVoid():
        return False
    low, high, inner_low, inner_high = box.CornerMin(), box.CornerMax(), edges.CornerMin(), edges.CornerMax()
    sides = [(getattr(high, axis)() - getattr(low, axis)(), getattr(inner_high, axis)() - getattr(inner_low, axis)()) for axis in 'XYZ']
    return any(whole - inner > 0.05 * max(whole, 1e-9) for whole, inner in sides)


def _tight_box(shape):
    """The shape's tight bounding box. OCC's optimal box from the exact surfaces is fine for analytic faces but slow on many freeform
    ones (2.8 s a call on a SubD knight of 750 spline patches: 22 of its 47 s). Past FREEFORM_FACES non-analytic faces the box is taken
    from a triangulation whose deflection is 1/5000 of the part's size (0.012 mm on a 60 mm part), which agrees with the exact box to
    that deflection."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBndLib import BRepBndLib
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    analytic = (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere, GeomAbs_Torus)
    freeform, faces = 0, TopExp_Explorer(shape, TopAbs_FACE)
    while faces.More() and freeform <= FREEFORM_FACES:
        if BRepAdaptor_Surface(occ_face(faces.Current())).GetType() not in analytic:
            freeform += 1
        faces.Next()
    box = Bnd_Box()
    if freeform <= FREEFORM_FACES:
        BRepBndLib.AddOptimal_s(shape, box, False, False)
        if not freeform or not _past_its_edges(shape, box):
            return box
        # A cut lofted skin keeps the box of the whole skin: half a mouse cut off at 14 mm was measured 50 mm high (2026-12-17). The points of its mesh
        # are on what is left of it. Meshed on a copy: the shape itself is shared.
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
        shape, box = BRepBuilderAPI_Copy(shape, True, False).Shape(), Bnd_Box()
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    rough = Bnd_Box()
    BRepBndLib.Add_s(shape, rough)
    size = max(rough.CornerMax().X() - rough.CornerMin().X(), rough.CornerMax().Y() - rough.CornerMin().Y(), rough.CornerMax().Z() - rough.CornerMin().Z())
    BRepMesh_IncrementalMesh(shape, max(size / 5000, 1e-7), False, 0.2, True)
    # the box of the triangulation's own nodes (OCC's box from a triangulation pads it by the mesh deflection: 0.25 mm on a 60 mm part)
    from OCP.BRep import BRep_Tool
    from OCP.TopLoc import TopLoc_Location
    faces = TopExp_Explorer(shape, TopAbs_FACE)
    lo, hi = [float('inf')] * 3, [float('-inf')] * 3
    while faces.More():
        face = occ_face(faces.Current())
        location = TopLoc_Location()
        triangulation = BRep_Tool.Triangulation_s(face, location)
        if triangulation is None:
            BRepBndLib.AddOptimal_s(shape, box, False, False)     # a face the mesher left alone: the exact box after all
            return box
        transform = location.Transformation()
        for k in range(1, triangulation.NbNodes() + 1):
            p = triangulation.Node(k).Transformed(transform)
            for axis, value in enumerate((p.X(), p.Y(), p.Z())):
                lo[axis], hi[axis] = min(lo[axis], value), max(hi[axis], value)
        faces.Next()
    box.Update(*lo, *hi)
    return box


def _checked(shape):
    """The checks every native solid passes, and its exact box, area and volume: (box, area properties, volume in m3)."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_COMPOUND, TopAbs_SOLID, TopAbs_SHELL
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    if shape.IsNull() or body_count(shape)<1 or not is_valid(shape):     # a solid, or a compound of solids only (a split cut, an extrude of several outlines)
        raise ValueError('Native operation did not produce a valid solid')
    shells=TopExp_Explorer(shape,TopAbs_SHELL)
    if not shells.More():raise ValueError('Native solid has no shell')
    while shells.More():
        if not shells.Current().Closed():raise ValueError('Native solid has an open shell')
        shells.Next()
    box=_tight_box(shape)
    area=GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape,area)
    from mtstudio.kernel.occ_compat import shape_volume
    volume=shape_volume(shape)      # remembered: the Boolean that made the solid has usually measured it already
    if volume<=0:raise ValueError('Native solid has nonpositive volume')
    return box,area,volume


def body_count(shape):
    """How many solids a shape holds: 1 for a solid; for a multi-body part (a compound of solids only, as a cut that splits a part leaves it)
    the number of its solids; 0 for anything else."""
    from OCP.TopAbs import TopAbs_COMPOUND, TopAbs_SOLID
    from OCP.TopoDS import TopoDS_Iterator
    if shape.IsNull():
        return 0
    if shape.ShapeType()==TopAbs_SOLID:
        return 1
    if shape.ShapeType()!=TopAbs_COMPOUND:
        return 0
    count,children=0,TopoDS_Iterator(shape)
    while children.More():
        if children.Value().ShapeType()!=TopAbs_SOLID:return 0
        count+=1;children.Next()
    return count


def solid_facts(shape):
    """Everything solid_mesh says about a solid except its preview triangles (`vertices`, `triangles`, `face_ends`), with the same checks:
    a solid that is only an operand of the next operation (a body cut 57 times) is never shown, and meshing each step was most of an edit."""
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE
    box,area,volume=_checked(shape)
    explorer=TopExp_Explorer(shape,TopAbs_FACE);face_count=0
    while explorer.More():
        face_count+=1;explorer.Next()
    return {'backend':'Open CASCADE / cadquery-ocp '+version('cadquery-ocp'),
            'status':'valid','valid':True,'closed':True,'kind':'closed solid',
            'bounds':list(bbox_limits(box)),'area':area.Mass(),'volume':volume,'face_count':face_count,**_bodies_fact(shape)}


def _bodies_fact(shape):
    count=body_count(shape)
    return {'bodies':count} if count>1 else {}   # a multi-body part says how many bodies it has; a single solid's facts are as before


SLIVER_AREA = 1e-7   # square metres (0.1 mm2): a face this small that Open CASCADE leaves untriangulated is skipped


def _sliver(face):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    properties = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, properties)
    return abs(properties.Mass()) < SLIVER_AREA


PREVIEW_VERTICES = 200000   # per solid (a body of 50 or more pieces, a weldment, may have 1 500 000)


class _TooMany(ValueError):
    pass


COARSEN_STEPS = 6      # each step doubles the deflection and widens the angle


def solid_mesh(shape, *, deflection=0.015, angular=0.15, interior=None, surface_check=True):
    """The preview mesh of a solid. A body too detailed for the preview limit (a sculpted figure, a fine lattice) is meshed again coarser,
    the deflection doubled each time, instead of failing; `preview_coarsened` then says by how much. The exact solid is not changed: only its
    picture is lighter (APP_GAPS_FROM_BIKE_WORK_2026-11-29.md, "What the app needs", 15)."""
    from OCP.BRepTools import BRepTools
    factor = 1
    for step in range(COARSEN_STEPS + 1):
        try:
            result = _solid_mesh_once(shape, deflection=deflection * factor, angular=min(angular * (1 + step * 0.5), 1.0), interior=interior and min(interior * (1 + step * 0.5), 1.5), surface_check=surface_check)
        except _TooMany:
            if step == COARSEN_STEPS:
                raise ValueError('Native tessellation exceeds the preview limit even meshed coarsely') from None
            BRepTools.Clean_s(shape)
            factor *= 2
            continue
        if factor > 1:
            result['preview_coarsened'] = factor
        return result


def _solid_mesh_once(shape, *, deflection=0.015, angular=0.15, interior=None, surface_check=True):
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location
    from OCP.BRep import BRep_Tool
    box,area,volume=_checked(shape)
    triangulate(shape, deflection, angular, interior=interior, surface_check=surface_check)
    explorer=TopExp_Explorer(shape,TopAbs_FACE);vertices,triangles,face_count=[],[],0;face_ends=[]
    while explorer.More():
        face=occ_face(explorer.Current());location=TopLoc_Location()
        mesh=BRep_Tool.Triangulation_s(face,location)
        if mesh is None:
            if _sliver(face):   # a sliver face (left where Booleans meet lofted skins) has nothing to show: skip it, not the solid
                explorer.Next();continue
            raise ValueError('Native solid has no triangulation')
        offset=len(vertices);node=mesh.Node
        if location.IsIdentity():
            # Open CASCADE leaves a point alone under an identity transformation: read it in one call instead of transforming and
            # reading three coordinates (every call across the Python boundary costs about as much as the work it does).
            for i in range(1,mesh.NbNodes()+1):
                x,y,z=node(i).Coord();vertices.append([x,y,z])
        else:
            transform=location.Transformation()
            for i in range(1,mesh.NbNodes()+1):
                p=node(i).Transformed(transform);vertices.append([p.X(),p.Y(),p.Z()])
        reverse=face.Orientation()==TopAbs_REVERSED;triangle=mesh.Triangle;base=offset-1
        for i in range(1,mesh.NbTriangles()+1):
            a,b,c=triangle(i).Get()
            if reverse:b,c=c,b
            triangles.append([base+a,base+b,base+c])
        face_count+=1;face_ends.append(len(triangles));explorer.Next()   # the triangles of face k end at face_ends[k]: the viewer highlights a whole face
    if not triangles:raise ValueError('Native tessellation is empty or exceeds preview limit')
    if len(vertices)>(PREVIEW_VERTICES if body_count(shape)<50 else 1500000):raise _TooMany('Native tessellation exceeds preview limit')
    return {'backend':'Open CASCADE / cadquery-ocp '+version('cadquery-ocp'),
            'status':'valid','valid':True,'closed':True,'kind':'closed solid',
            'bounds':list(bbox_limits(box)),'area':area.Mass(),'volume':volume,
            'face_count':face_count,'face_ends':face_ends,'vertices':vertices,'triangles':triangles,**_bodies_fact(shape)}
