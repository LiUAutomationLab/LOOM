"""Fill surface (a smooth patch across a closed boundary, pulled through optional points) and Section (the face a plane cuts out of a solid)."""
from __future__ import annotations

import math


def op_fill_surface(raw):
    from mtstudio.kernel.geometry_kernel import _point
    boundary = [list(_point(p, 'boundary')) for p in raw['boundary']]
    if len(boundary) > 1 and math.dist(boundary[0], boundary[-1]) < 1e-9:
        boundary.pop()   # a closing point that repeats the first
    if len(boundary) < 3:
        raise ValueError('A fill surface needs a boundary of at least three points')
    if any(math.dist(a, b) < 1e-9 for a, b in zip(boundary, boundary[1:] + boundary[:1])):
        raise ValueError('Two neighbouring boundary points are the same point')
    through = [list(_point(p, 'through')) for p in raw.get('through') or []]
    return {'surface': make_fill(boundary, through)}


def fill_face(boundary, through):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepFill import BRepFill_Filling
    from OCP.GeomAbs import GeomAbs_C0
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import occ_face
    filling = BRepFill_Filling()
    for a, b in zip(boundary, boundary[1:] + boundary[:1]):
        filling.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge(), GeomAbs_C0)
    for point in through:
        filling.Add(gp_Pnt(*point))
    filling.Build()
    if not filling.IsDone():
        raise ValueError('The fill surface could not be built across that boundary: the points may lie on a line, or fold back on themselves')
    return occ_face(filling.Face())


def make_fill(boundary, through):
    from mtstudio.kernel.geometry_surfaces_curves import face_mesh
    mesh = face_mesh(fill_face(boundary, through))
    mesh.update({'representation': 'filled surface', 'surface_spec': {'kind': 'fill', 'boundary': boundary, 'through': through}})
    return mesh


def op_section(raw):
    """The face a plane cuts out of a solid; when it cuts several separate faces, the largest."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _unit, shape_of
    from mtstudio.kernel.geometry_surfaces_curves import face_mesh
    from mtstudio.kernel.occ_compat import bbox_limits, occ_face
    solid = shape_of(raw['solid'])
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(solid, box, False, False)
    limits = bbox_limits(box)
    half = 2 * math.dist(limits[:3], limits[3:]) + 1e-3
    origin = [float(c) for c in raw['plane']['origin']]
    normal = _unit(raw['plane']['normal'], 'Section')
    sheet = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*origin), gp_Dir(*normal)), -half, half, -half, half).Face()
    common = tuned_boolean(BRepAlgoAPI_Common, sheet, solid)
    common.Build()
    best, best_area = None, 0.0
    explorer = TopExp_Explorer(common.Shape(), TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        if props.Mass() > best_area:
            best, best_area = face, props.Mass()
        explorer.Next()
    if best is None or best_area < 1e-14:
        raise ValueError('The plane does not cut the solid: there is no section there')
    mesh = face_mesh(best)
    mesh['representation'] = 'section of a solid'
    return {'surface': mesh}
