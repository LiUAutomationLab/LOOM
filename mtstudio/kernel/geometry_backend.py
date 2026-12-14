"""Open CASCADE circular-section lofts. No fabricated fallback surface."""
from mtstudio.kernel.occ_compat import occ_face, bbox_limits
from mtstudio.kernel.kernel_options import triangulate
from functools import lru_cache
import math
from importlib.metadata import version
from functools import lru_cache as _lru_cache
from mtstudio.kernel.kept_solids import kept_on_disk
version = _lru_cache(maxsize=None)(version)   # looking a package version up reads the installed metadata: do it once


class BackendUnavailable(ValueError):
    pass


def missing_message(feature):
    """Why a solid operation cannot run when Open CASCADE (the OCP package) cannot be imported."""
    import sys
    return (f'{feature} needs Open CASCADE (the OCP package), which this Studio server cannot load. It was probably started with '
            f'the wrong Python ({sys.executable}). Stop it and start it with the project environment: '
            f'.venv\\Scripts\\python -m mtstudio.studio.studio_server. Or install it with: pip install -r requirements.txt')


def occ_available():
    try:
        import OCP  # noqa: F401
    except ImportError:
        return False
    return True


def _sections(profiles):
    if not 2 <= len(profiles) <= 64:
        raise ValueError('LoftSurface requires 2..64 ordered circular profiles')
    sections = []
    previous = None
    for profile in profiles:
        center, normal, radius = profile['center'], profile['normal'], profile['radius']
        if (len(center) != 3 or len(normal) != 3 or any(not math.isfinite(x) for x in [*center, *normal, radius])
                or radius <= 1e-7 or sum(x*x for x in normal) < 1e-20):
            raise ValueError('LoftSurface needs finite circles, positive radii and nonzero normals')
        if previous is not None and sum((a-b)**2 for a, b in zip(center, previous)) <= 1e-14:
            raise ValueError('LoftSurface needs distinct consecutive section centers')
        previous = center
        scale = math.sqrt(sum(x*x for x in normal))
        sections.append((*center, *(x/scale for x in normal), radius))
    return tuple(sections)


def loft_shape(profiles, *, ruled=True, solid=False):
    try:
        from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
        from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir, gp_Circ
    except ImportError as exc:
        raise BackendUnavailable(missing_message('Lofting')) from exc
    sections = _sections(profiles)
    builder = BRepOffsetAPI_ThruSections(solid, ruled, 1e-7)
    builder.CheckCompatibility(True)
    for section in sections:
        circle = gp_Circ(gp_Ax2(gp_Pnt(*section[:3]), gp_Dir(*section[3:6])), section[6])
        builder.AddWire(BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire())
    builder.Build()
    if not builder.IsDone() or builder.Shape().IsNull():
        raise ValueError('Open CASCADE loft construction failed')
    from OCP.BRepCheck import BRepCheck_Analyzer
    shape = builder.Shape()
    if not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError('Open CASCADE produced an invalid loft shell')
    return shape


@lru_cache(maxsize=256)
@kept_on_disk('loft')
def _loft_cached(sections, ruled=True, solid=False):
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopoDS import TopoDS
    from OCP.TopLoc import TopLoc_Location
    from OCP.BRep import BRep_Tool
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    shape = loft_shape([{'center': list(row[:3]), 'normal': list(row[3:6]), 'radius': row[6]} for row in sections], ruled=ruled, solid=solid)
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    properties = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, properties)
    triangulate(shape, 0.015, 0.15)
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    vertices, triangles, face_count = [], [], 0
    while explorer.More():
        face = occ_face(explorer.Current())
        location = TopLoc_Location()
        triangulation = BRep_Tool.Triangulation_s(face, location)
        if triangulation is None:
            raise ValueError('Open CASCADE loft has no triangulation')
        offset = len(vertices)
        transform = location.Transformation()
        for index in range(1, triangulation.NbNodes() + 1):
            point = triangulation.Node(index).Transformed(transform)
            vertices.append([point.X(), point.Y(), point.Z()])
        for index in range(1, triangulation.NbTriangles() + 1):
            a, b, c = triangulation.Triangle(index).Get()
            if face.Orientation() == TopAbs_REVERSED:
                b, c = c, b
            triangles.append([offset + a - 1, offset + b - 1, offset + c - 1])
        face_count += 1
        explorer.Next()
    if not vertices or not triangles or len(vertices) > 200000:
        raise ValueError('Open CASCADE tessellation is empty or exceeds the preview limit')
    return {'backend': 'Open CASCADE / cadquery-ocp ' + version('cadquery-ocp'),
            'status': 'valid', 'kind': ('closed solid' if solid else 'open shell') if not ruled else ('ruled solid' if solid else 'open ruled shell'), 'valid': True,
            'bounds': list(bbox_limits(box)), 'area': properties.Mass(), 'face_count': face_count,
            'vertices': vertices, 'triangles': triangles}


def loft_circles(profiles, *, ruled=True, solid=False):
    # Validation precedes the cache: never normalize away unsupported orientations/positions.
    try:
        import OCP
    except ImportError as exc:
        raise BackendUnavailable(missing_message('Lofting')) from exc
    import copy
    from mtstudio.kernel.solid_copy import copy_solid
    return copy_solid(_loft_cached(_sections(profiles), ruled, solid))   # shares the cached mesh arrays (never changed)
