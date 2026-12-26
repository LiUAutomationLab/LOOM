"""Open CASCADE 7.9 and 8.0 differences, in one place.

8.0 removed the `TopoDS.Face_s(...)` style casts (they are now `TopoDS.Face(...)`) and `Bnd_Box.Get()` now
returns a struct instead of a six-tuple. OCP is imported lazily, so this module is safe to import without it.
"""


def _cast(kind, shape):
    from OCP.TopoDS import TopoDS
    fn = getattr(TopoDS, kind + '_s', None) or getattr(TopoDS, kind)
    return fn(shape)


def occ_face(shape):
    return _cast('Face', shape)


def occ_edge(shape):
    return _cast('Edge', shape)


def occ_solid(shape):
    return _cast('Solid', shape)


def occ_shell(shape):
    return _cast('Shell', shape)


def occ_wire(shape):
    return _cast('Wire', shape)


def occ_vertex(shape):
    return _cast('Vertex', shape)


def bbox_limits(box):
    """(xmin, ymin, zmin, xmax, ymax, zmax) of a Bnd_Box, gap included, as `Get()` gave in 7.9."""
    low, high = box.CornerMin(), box.CornerMax()
    return (low.X(), low.Y(), low.Z(), high.X(), high.Y(), high.Z())


def _collections():
    try:
        import OCP.collections as collections  # 8.0
        return collections
    except ImportError:
        return None


def indexed_map_of_shape():
    c = _collections()
    if c is not None:
        return c.IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher()
    from OCP.TopTools import TopTools_IndexedMapOfShape
    return TopTools_IndexedMapOfShape()


def shape_ancestor_map():
    """The map TopExp.MapShapesAndAncestors fills (each sub-shape to the list of shapes that hold it), in either OCP naming."""
    c = _collections()
    if c is not None:
        return c.IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher()
    from OCP.TopTools import TopTools_IndexedDataMapOfShapeListOfShape
    return TopTools_IndexedDataMapOfShapeListOfShape()


def list_of_shape():
    c = _collections()
    if c is not None:
        return c.List_TopoDS_Shape()
    from OCP.TopTools import TopTools_ListOfShape
    return TopTools_ListOfShape()


def hsequence_of_shape():
    """A handle sequence of shapes (ShapeAnalysis_FreeBounds.ConnectEdgesToWires), in either OCP naming."""
    c = _collections()
    if c is not None:
        return c.HSequence_TopoDS_Shape()
    from OCP.TopTools import TopTools_HSequenceOfShape
    return TopTools_HSequenceOfShape()


def harray1_pnt(first, last):
    c = _collections()
    if c is not None:
        return c.HArray1_gp_Pnt(first, last)
    from OCP.TColgp import TColgp_HArray1OfPnt
    return TColgp_HArray1OfPnt(first, last)


def harray1_real(first, last):
    c = _collections()
    if c is not None:
        return c.HArray1_double(first, last)
    from OCP.TColStd import TColStd_HArray1OfReal
    return TColStd_HArray1OfReal(first, last)


def array2_pnt(row_low, row_high, col_low, col_high):
    c = _collections()
    if c is not None:
        return c.Array2_gp_Pnt(row_low, row_high, col_low, col_high)
    from OCP.TColgp import TColgp_Array2OfPnt
    return TColgp_Array2OfPnt(row_low, row_high, col_low, col_high)


QUICK_AGREES = 1e-6      # how near (share of the volume) the default integration must be to the Gauss-Kronrod volume to be used


def volume_properties(shape, props, volume_only=False):
    """Volume (and centre of mass, inertia) of `shape` into `props`. OCC's default integration is exact for planes, cylinders, cones, spheres and tori
    but can be several percent out on any other face (a helical thread, or a spline turned into a surface of revolution and then trimmed by a cut:
    a screwdriver handle read 40,612 mm3 for a 57,650 mm3 solid), so a shape with any such face is integrated again, by Gauss-Kronrod over the
    surfaces' own spans. Not the adaptive Gauss rule with a tight tolerance: that one read 6,276 mm3 for a 5,964 mm3 plate (a trimmed B-spline
    skin pushed 1 mm along z: the wall swept from its spline edge integrated 313 mm3 out), where Gauss-Kronrod by spans gives 5,963.5.
    The volume alone is quick that way; with the centre of mass and the inertia a lofted fuselage took 12 to 37 s in one call, which holds the
    GIL: the Studio answered nothing, Stop included (the user's jet, 2026-12-17). So the default integration is used when its volume is the
    Gauss-Kronrod volume, and the slow one only when they differ."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    exact = (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere, GeomAbs_Torus)
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        if BRepAdaptor_Surface(occ_face(explorer.Current())).GetType() not in exact:
            # span by span; the centre of mass and inertia too, unless only the volume is asked for (several times quicker)
            if volume_only:
                BRepGProp.VolumePropertiesGK_s(shape, props, 1e-6, False, True, False, False)
                return props
            sure, quick = GProp_GProps(), GProp_GProps()
            BRepGProp.VolumePropertiesGK_s(shape, sure, 1e-6, False, True, False, False)
            BRepGProp.VolumeProperties_s(shape, quick)
            if abs(quick.Mass() - sure.Mass()) <= QUICK_AGREES * abs(sure.Mass()):
                props.Add(quick)
            else:
                BRepGProp.VolumePropertiesGK_s(shape, props, 1e-6, False, True, True, True)
            return props
        explorer.Next()
    BRepGProp.VolumeProperties_s(shape, props)
    return props


_VOLUMES = {}         # hash of the shape -> [(shape, volume)]
_VOLUMES_MAX = 512


def shape_volume(shape, fast=False):
    """The volume of `shape` (volume_properties), remembered per shape: the same TShape, location and orientation, since an OCC shape does
    not change once built. One solid is measured by several checks (a Boolean measures its target, its tool and its result, and the next
    Boolean's target is that result; the solid's facts measure it again), and once a face is not analytic each measure is a Gauss-Kronrod
    integration: about half a second for a welded frame with shaped tubes. A compound of one solid is taken as that solid, since a Boolean
    returns a compound and the next one is given the solid inside it.

    fast: OCC's default integration instead (exact on analytic faces, a few percent out on others, and far quicker), for a check that only
    compares the volumes of shapes made from the same faces, such as whether a Boolean changed its target at all."""
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_COMPOUND
    from OCP.TopoDS import TopoDS_Iterator
    if shape.ShapeType() == TopAbs_COMPOUND:
        inside = TopoDS_Iterator(shape)
        if inside.More():
            only = inside.Value()
            inside.Next()
            if not inside.More():
                shape = only
    key = (hash(shape), fast)
    for known, volume in _VOLUMES.get(key, ()):
        if known.IsEqual(shape):
            return volume
    properties = GProp_GProps()
    if fast:
        from OCP.BRepGProp import BRepGProp
        BRepGProp.VolumeProperties_s(shape, properties)
    else:
        volume_properties(shape, properties, volume_only=True)
    volume = properties.Mass()
    if len(_VOLUMES) >= _VOLUMES_MAX:
        _VOLUMES.pop(next(iter(_VOLUMES)))     # the oldest: a dict keeps insertion order
    _VOLUMES.setdefault(key, []).append((shape, volume))   # the shape is held, so its TShape cannot be freed and its address reused
    return volume
