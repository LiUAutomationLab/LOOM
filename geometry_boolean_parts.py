"""Generic native Boolean translations that preserve every disconnected solid."""
from geometry_mesh import read_native_solid, solid_mesh


def boolean_parts(target, tool, *, difference=False, preview=True):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    name = 'BooleanDifferenceParts' if difference else 'BooleanIntersectionParts'
    builder = BRepAlgoAPI_Cut if difference else BRepAlgoAPI_Common
    operation = builder(read_native_solid(target, name), read_native_solid(tool, name))
    operation.Build()
    if not operation.IsDone():
        raise ValueError(name + ' native Boolean failed')
    shape = operation.Shape()
    if not shape.IsNull() and not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError(name + ' produced invalid native topology')
    parts = []
    explorer = TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        if len(parts) >= 256:
            raise ValueError(name + ' exceeds 256 solid pieces')
        parts.append(solid_mesh(TopoDS.Solid_s(explorer.Current()), preview=preview))
        explorer.Next()
    # Topology enumeration is not a stable instance order. Bounds provide a
    # deterministic order without a model-specific layout policy.
    return sorted(parts, key=lambda part: tuple(part['bounds']))


def solid_bounds(solid):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(read_native_solid(solid, 'SolidBounds'), box, False, False)
    values = box.Get()
    return {'minimum': {'coordinates': list(values[:3])},
            'maximum': {'coordinates': list(values[3:])}}
