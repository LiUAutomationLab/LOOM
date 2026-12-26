"""Generic Open CASCADE planar polygon and normal extrusion operations.

Callers supply all boundary coordinates, plane and distance. No wall/frame
dimensions, layout laws or member connectivity are constructed here.
"""
from mtstudio.kernel.occ_compat import occ_face, bbox_limits
from mtstudio.kernel.kernel_options import triangulate
from functools import lru_cache
from importlib.metadata import version
from functools import lru_cache as _lru_cache
version = _lru_cache(maxsize=None)(version)   # looking a package version up reads the installed metadata: do it once
import copy
import math
from mtstudio.kernel.geometry_backend import BackendUnavailable, missing_message
from mtstudio.kernel.solid_copy import copy_solid

TOLERANCE = 1e-7
PLANAR_FIT = 5e-5   # metres: coordinates rounded to a few decimals leave a polygon this far from flat; it is flattened, not rejected


def backend():
    try:
        import OCP
    except ImportError as exc:
        raise BackendUnavailable(missing_message('Building this solid')) from exc


def polygon_coordinates(points):
    if not isinstance(points, list) or not 3 <= len(points) <= 128:
        raise ValueError('Closed polygon requires 3..128 ordered vertices, without repeating the first')
    coordinates = tuple(tuple(p['coordinates']) for p in points)
    if any(len(p) != 3 or any(type(v) not in {int,float} or not math.isfinite(v) for v in p) for p in coordinates):
        raise ValueError('Closed polygon requires finite three-dimensional points')
    if any(math.dist(a,b) <= TOLERANCE for a,b in zip(coordinates,coordinates[1:]+coordinates[:1])):
        raise ValueError('Closed polygon has duplicate adjacent vertices or a repeated closing vertex')
    return coordinates


def fitted_plane(coordinates):
    """Centroid, unit normal (Newell's method) and the largest distance of any vertex from that plane."""
    n = len(coordinates)
    centre = tuple(sum(p[i] for p in coordinates) / n for i in range(3))
    nx = ny = nz = 0.0
    for a, b in zip(coordinates, coordinates[1:] + coordinates[:1]):
        nx += (a[1] - b[1]) * (a[2] + b[2]); ny += (a[2] - b[2]) * (a[0] + b[0]); nz += (a[0] - b[0]) * (a[1] + b[1])
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length <= TOLERANCE * TOLERANCE:
        return centre, None, 0.0
    normal = (nx / length, ny / length, nz / length)
    deviation = max(abs(sum((p[i] - centre[i]) * normal[i] for i in range(3))) for p in coordinates)
    return centre, normal, deviation


def flattened(coordinates):
    """The polygon itself when Open CASCADE accepts it as flat; otherwise its projection onto the best-fit plane when the
    vertices are within PLANAR_FIT of it. Raises with the measured deviation when they are not."""
    centre, normal, deviation = fitted_plane(coordinates)
    if normal is None:
        raise ValueError('Closed polygon is degenerate: its vertices enclose no area')
    if deviation <= TOLERANCE:
        return coordinates
    if deviation > PLANAR_FIT:
        raise ValueError(f'Closed polygon must be planar: its vertices are up to {deviation * 1000:.4g} mm from a common plane (limit {PLANAR_FIT * 1000:g} mm)')
    return tuple(tuple(p[i] - normal[i] * sum((p[j] - centre[j]) * normal[j] for j in range(3)) for i in range(3)) for p in coordinates)


@lru_cache(maxsize=4096)
def polygon_face(coordinates):
    backend()
    coordinates = flattened(coordinates)
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from OCP.gp import gp_Pnt
    polygon = BRepBuilderAPI_MakePolygon()
    for point in coordinates: polygon.Add(gp_Pnt(*point))
    polygon.Close()
    if not polygon.IsDone(): raise ValueError('Open CASCADE could not close the polygon')
    face_builder = BRepBuilderAPI_MakeFace(polygon.Wire(),True)
    if not face_builder.IsDone(): raise ValueError('Closed polygon could not be made into a face: it is not planar or is degenerate')
    face = face_builder.Face()
    properties = GProp_GProps(); BRepGProp.SurfaceProperties_s(face,properties)
    if not BRepCheck_Analyzer(face).IsValid() or properties.Mass() <= TOLERANCE*TOLERANCE:
        raise ValueError('Closed polygon is invalid, self-intersecting or degenerate')
    return face


def rounded_polygon(coordinates, radius, pieces=8):
    """(segments, samples, normal) of a planar polygon with every corner rounded by a true arc of `radius`: the exact outline as a sketch gives
    it (kernel.sketch), counter-clockwise seen from the normal. The samples take `pieces` straight pieces for each arc. A corner on a
    straight run stays as it is."""
    _, normal, _ = fitted_plane(coordinates)      # the polygon runs counter-clockwise seen from it
    corners, count = [], len(coordinates)
    for i, p in enumerate(coordinates):
        before, after = ([q[k] - p[k] for k in range(3)] for q in (coordinates[i - 1], coordinates[(i + 1) % count]))
        a, b = math.hypot(*before), math.hypot(*after)
        before, after = [c / a for c in before], [c / b for c in after]
        turn = math.pi - 2 * math.atan2(math.dist(before, after), math.hypot(*(x + y for x, y in zip(before, after))))
        if turn < 1e-6:
            corners.append((0.0, [p], p, None))
            continue
        cut, middle = radius * math.tan(turn / 2), [x + y for x, y in zip(before, after)]
        size = math.hypot(*middle)
        centre = [p[k] + middle[k] / size * radius / math.cos(turn / 2) for k in range(3)]
        start, end = ([p[k] + way[k] * cut for k in range(3)] for way in (before, after))
        first = [(start[k] - centre[k]) / radius for k in range(3)]
        along = [-before[k] for k in range(3)]       # the way the outline runs where the arc starts
        def at(angle, centre=centre, first=first, along=along):
            return [centre[k] + radius * (first[k] * math.cos(angle) + along[k] * math.sin(angle)) for k in range(3)]
        corners.append((cut, [start, *(at(turn * n / pieces) for n in range(1, pieces)), end], p, at(turn / 2)))
    segments, samples = [], []
    for i, (cut, arc, p, middle) in enumerate(corners):
        next_cut, next_arc, q, _ = corners[(i + 1) % count]
        side = math.dist(p, q)
        if cut + next_cut > side + TOLERANCE:
            raise ValueError(f'Corner radius {radius * 1000:.4g} mm is too large: the side between points {i + 1} and {(i + 1) % count + 1} is {side * 1000:.4g} mm '
                             f'and its two rounded corners need {(cut + next_cut) * 1000:.4g} mm')
        if middle:
            segments.append({'kind': 'arc', 'a': list(arc[0]), 'm': middle, 'b': list(arc[-1])})
        if side - cut - next_cut > TOLERANCE:
            segments.append({'kind': 'line', 'a': list(arc[-1]), 'b': list(next_arc[0])})
        samples += [list(c) for c in arc if not samples or math.dist(samples[-1], c) > TOLERANCE]
    if math.dist(samples[0], samples[-1]) <= TOLERANCE:
        samples.pop()
    return segments, samples, list(normal)


def closed_polygon(points, corner_radius=0.0, pieces=8):
    backend()
    coordinates = polygon_coordinates(points)
    polygon_face(coordinates)
    if corner_radius > TOLERANCE:
        segments, samples, normal = rounded_polygon(flattened(coordinates), corner_radius, int(pieces))
        from mtstudio.kernel.geometry_kernel import _sketch_face
        _sketch_face([segments], normal)       # refused here, in its own words, when the rounded outline is not a face
        return {'points': [{'coordinates': p} for p in samples], 'closed': True, 'representation': 'rounded polygon', 'loops': [segments], 'normal': normal,
                'samples': [samples + samples[:1]]}
    return {'points': copy.deepcopy(points), 'closed': True, 'representation': 'planar polygon'}


def _mm(values):
    return '(' + ', '.join(f'{v * 1000:.4g}' for v in values) + ') mm'


def off_plane_message(coordinates, origin, normal, off):
    """Why a profile is not on the plane it is extruded from, in numbers, and the usual fix (docs/harness/20: the step agent's commonest
    outline miss). The profile's own plane comes from three of its points that are not in a line."""
    worst = max(range(len(off)), key=lambda n: abs(off[n]))
    words = [f'Extrusion profile must lie on the supplied plane: the plane goes through {_mm(origin)} facing {tuple(round(v, 3) for v in normal)}, '
             f'but profile point {worst + 1} {_mm(coordinates[worst])} is {off[worst] * 1000:.4g} mm off it']
    facing = _profile_normal(coordinates)
    if facing is not None:
        along = abs(sum(a * b for a, b in zip(facing, normal)))
        if along < 0.999:
            words.append(f"the profile faces {tuple(round(v, 3) for v in facing)}, not the plane's way: draw it on the plane "
                         '(a RoundedRectangleProfile lies in its u, v directions, X and Z by default: give vy = 1, vz = 0 for the XY plane)')
        else:
            words.append("the profile is parallel to the plane but beside it: move it onto the plane (its points' coordinate along the "
                         f"plane's normal must be {sum(o * n for o, n in zip(origin, normal)) * 1000:.4g} mm), or extrude from a plane through it")
    return '; '.join(words)


def _profile_normal(coordinates):
    first = coordinates[0]
    for second in coordinates[1:]:
        u = [second[i] - first[i] for i in range(3)]
        for third in coordinates[2:]:
            v = [third[i] - first[i] for i in range(3)]
            n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            length = math.sqrt(sum(x * x for x in n))
            if length > 1e-9:
                return tuple(x / length for x in n)
    return None


def extrusion_key(profile, plane, distance):
    coordinates = polygon_coordinates(profile['points'])
    origin, normal = plane['origin'], plane['normal']
    if len(origin)!=3 or len(normal)!=3 or any(type(x) not in {int,float} or not math.isfinite(x) for x in [*origin,*normal,distance]):
        raise ValueError('Extrusion requires a finite plane and distance')
    length = math.sqrt(sum(x*x for x in normal))
    if length <= TOLERANCE or abs(distance) <= TOLERANCE:
        raise ValueError('Extrusion requires nonzero normal and distance')
    normal = tuple(x/length for x in normal)
    off = [sum((p[i]-origin[i])*normal[i] for i in range(3)) for p in coordinates]
    if any(abs(d) > TOLERANCE for d in off):
        raise ValueError(off_plane_message(coordinates, origin, normal, off))
    return coordinates, tuple(x*distance for x in normal)


def extrusion_shape(profile, plane, distance):
    coordinates, vector = extrusion_key(profile,plane,distance)
    backend()
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_SOLID, TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Vec
    # Copy the cached face: meshing downstream must not mutate cached topology.
    profile = polygon_face(coordinates)
    builder = BRepPrimAPI_MakePrism(profile,gp_Vec(*vector),True)
    builder.Build()
    if not builder.IsDone() or builder.Shape().IsNull(): raise ValueError('Open CASCADE extrusion failed')
    from mtstudio.kernel import history_naming
    history_naming.record_prism('extrude', builder, profile)   # Round 3 PF-036: start, end and a side per polygon edge
    shape = builder.Shape()
    shells = TopExp_Explorer(shape,TopAbs_SHELL)
    if shape.ShapeType()!=TopAbs_SOLID or not shells.More() or not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError('Open CASCADE extrusion did not produce a valid solid')
    while shells.More():
        if not shells.Current().Closed(): raise ValueError('Open CASCADE extrusion has an open shell')
        shells.Next()
    return shape


@lru_cache(maxsize=4096)   # a large model has hundreds of extruded profiles: a small cache was emptied by every build of a bicycle
def _extrusion_cached(coordinates, vector):
    from mtstudio.kernel.solid_store import remembered
    return remembered('extrusion', (coordinates, vector), lambda: _extrusion_made(coordinates, vector))   # kept on disk too: see solid_store


def _extrusion_made(coordinates, vector):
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
    distance = math.sqrt(sum(x*x for x in vector))
    shape = extrusion_shape({'points':[{'coordinates':list(p)} for p in coordinates]},
                            {'origin':list(coordinates[0]),'normal':list(vector)},distance)
    box = Bnd_Box(); BRepBndLib.AddOptimal_s(shape,box,False,False)
    from mtstudio.kernel.occ_compat import volume_properties
    area, volume = GProp_GProps(), GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape,area); volume_properties(shape,volume)
    if volume.Mass() <= 0: raise ValueError('Open CASCADE extrusion has nonpositive volume')
    triangulate(shape, 0.015, 0.15)
    explorer = TopExp_Explorer(shape,TopAbs_FACE)
    vertices,triangles,face_count,face_ends = [],[],0,[]
    while explorer.More():
        face = occ_face(explorer.Current());location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face,location)
        if mesh is None: raise ValueError('Open CASCADE extrusion has no triangulation')
        offset=len(vertices);transform=location.Transformation()
        for i in range(1,mesh.NbNodes()+1):
            p=mesh.Node(i).Transformed(transform);vertices.append([p.X(),p.Y(),p.Z()])
        for i in range(1,mesh.NbTriangles()+1):
            a,b,c=mesh.Triangle(i).Get()
            if face.Orientation()==TopAbs_REVERSED:b,c=c,b
            triangles.append([offset+a-1,offset+b-1,offset+c-1])
        face_count+=1;face_ends.append(len(triangles));explorer.Next()   # the triangles of face k end at face_ends[k] (face picking, right-click menus)
    if not triangles or len(vertices)>200000: raise ValueError('Extrusion tessellation is empty or exceeds preview limit')
    return {'backend':'Open CASCADE / cadquery-ocp '+version('cadquery-ocp'),
            'status':'valid','valid':True,'closed':True,'kind':'closed solid',
            'bounds':list(bbox_limits(box)),'area':area.Mass(),'volume':volume.Mass(),
            'face_count':face_count,'face_ends':face_ends,'vertices':vertices,'triangles':triangles}


def extrude_polygon(profile,plane,distance):
    backend()
    coordinates, vector = extrusion_key(profile,plane,distance)
    result = copy_solid(_extrusion_cached(coordinates, vector))   # shares the cached mesh arrays (never changed)
    result['build'] = {'op': 'extrude', 'coordinates': [list(p) for p in coordinates], 'vector': list(vector)}
    return result
