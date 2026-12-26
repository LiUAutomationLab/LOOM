"""Files from other programs: meshes (STL, OBJ, glTF / GLB) shown as they are and converted to solids on request, and exact shapes from
IGES, BREP and STEP files as solids or as surfaces.

Every file must lie inside the model library (the same rule as Import STEP), and is read again when it changes (its hash is in the recipe).
A mesh is displayed from its own triangles; Convert Mesh makes it a B-rep (BRepBuilderAPI_MakeShapeOnMesh: one planar face per triangle,
sharing edges), closes it into a solid and merges triangles that lie in one plane (ShapeUpgrade_UnifySameDomain). Exact shapes are healed
on the way in (geometry_heal), and loose faces are sewn into a solid when they close one."""
from __future__ import annotations
from mtstudio.kernel import kernel_options
from mtstudio.kernel.kernel_options import moved_shape

import hashlib
import math
from functools import lru_cache

from mtstudio.kernel.geometry_surface_recipes import faces, kind, sewn, surface_value

MESH_SUFFIXES = ('.stl', '.obj', '.gltf', '.glb', '.ply', '.3mf')
from mtstudio.language.mt_lexicon import LENGTH_UNITS as UNITS  # MT's one unit table
UP_AXES = ('Z', 'Y')
PLACES = ('file', 'centre', 'base')
SHAPE_SUFFIXES = {'.igs': 'iges', '.iges': 'iges', '.brep': 'brep', '.brp': 'brep', '.step': 'step', '.stp': 'step', '.xbf': 'xbf'}
PREVIEW_LIMIT = 200_000      # triangles shown
BREP_LIMIT = 60_000          # triangles turned into faces by Convert Mesh


def library_file(relative, suffixes, what='file'):
    """A model-library-relative path to an existing file with one of the suffixes; absolute paths and paths that climb out of the library are refused."""
    from pathlib import Path
    from mtstudio.kernel import geometry_kernel as gk
    text = str(relative).strip().replace('\\', '/')
    if not text or text.startswith('/') or ':' in text or '..' in Path(text).parts:
        raise ValueError(f'The {what} path must be relative to the model library, for example "User Library/Scans/part{suffixes[0]}"')
    root = gk.STEP_ROOT.resolve()
    path = (root / text).resolve()
    if root not in path.parents:
        raise ValueError(f'The {what} path must stay inside the model library')
    if path.suffix.lower() not in suffixes:
        raise ValueError(f"Only {', '.join(suffixes)} files can be read here")
    if not path.is_file():
        raise ValueError(f'{what.capitalize()} not found in the model library: {text}')
    return path


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _unit(raw):
    unit = str(raw.get('unit') or 'm').strip().lower()
    if unit not in UNITS:
        raise ValueError('unit must be m (the file numbers are metres), mm (millimetres, as most other programs write), cm, in or ft')
    return unit


def _shape_unit(raw):
    """The unit of an IGES, BREP, STEP or surface file: file (the default) trusts the unit the file declares; the others say what its numbers are."""
    unit = str(raw.get('unit') or 'file').strip().lower()
    if unit == 'file':
        return unit
    if unit not in UNITS:
        raise ValueError('unit must be file (the file says its own unit), m, mm, cm, in or ft (what the numbers are, for a file that says it wrongly)')
    return unit


# ---------------------------------------------------------------- reading meshes
def _merged(vertices, triangles):
    """Vertices that sit at the same place (to a nanometre) made one, so neighbouring triangles share their edges."""
    index, out, remap = {}, [], []
    for v in vertices:
        key = tuple(round(c, 9) for c in v)
        if key not in index:
            index[key] = len(out)
            out.append(list(v))
        remap.append(index[key])
    tris = []
    for a, b, c in triangles:
        a, b, c = remap[a], remap[b], remap[c]
        if a != b and b != c and a != c:
            tris.append([a, b, c])
    return out, tris


def _from_triangulation(mesh, location=None):
    trsf = location.Transformation() if location is not None else None
    vertices = []
    for i in range(1, mesh.NbNodes() + 1):
        p = mesh.Node(i)
        if trsf is not None:
            p = p.Transformed(trsf)
        vertices.append([p.X(), p.Y(), p.Z()])
    triangles = [[v - 1 for v in mesh.Triangle(i).Get()] for i in range(1, mesh.NbTriangles() + 1)]
    return vertices, triangles


def _read_stl(path):
    from OCP.RWStl import RWStl
    mesh = RWStl.ReadFile_s(str(path))
    if mesh is None:
        raise ValueError(f'{path.name} is not a readable STL file')
    return _from_triangulation(mesh)


def _read_obj(path):
    """Wavefront OBJ: the 'v' and 'f' lines (faces of any number of corners are fanned into triangles; texture and normal indices ignored)."""
    vertices, triangles = [], []
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == 'v' and len(fields) >= 4:
            vertices.append([float(c) for c in fields[1:4]])
        elif fields[0] == 'f' and len(fields) >= 4:
            corners = []
            for item in fields[1:]:
                number = int(item.split('/')[0])
                corners.append(number - 1 if number > 0 else len(vertices) + number)
            for k in range(1, len(corners) - 1):
                triangles.append([corners[0], corners[k], corners[k + 1]])
    if not triangles or any(not 0 <= i < len(vertices) for t in triangles for i in t):
        raise ValueError(f'{path.name} is not a readable OBJ mesh')
    return vertices, triangles


def _read_gltf(path):
    from OCP.BRep import BRep_Tool
    from OCP.Message import Message_ProgressRange
    from OCP.RWGltf import RWGltf_CafReader
    from OCP.TCollection import TCollection_AsciiString, TCollection_ExtendedString
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopLoc import TopLoc_Location
    from OCP.XCAFApp import XCAFApp_Application
    document = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
    XCAFApp_Application.GetApplication_s().InitDocument(document)
    reader = RWGltf_CafReader()
    reader.SetDocument(document)
    reader.SetSystemLengthUnit(1.0)          # keep the numbers of the file: the unit is applied afterwards like the other formats
    reader.SetFileLengthUnit(1.0)
    if not reader.Perform(TCollection_AsciiString(str(path)), Message_ProgressRange()):
        raise ValueError(f'{path.name} is not a readable glTF file')
    vertices, triangles = [], []
    for face in faces(reader.SingleShape()):
        location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, location)
        if mesh is None:
            continue
        v, t = _from_triangulation(mesh, location)
        base = len(vertices)
        vertices.extend(v)
        triangles.extend([[a + base, b + base, c + base] for a, b, c in t])
    if not triangles:
        raise ValueError(f'{path.name} holds no triangles')
    return vertices, triangles


PLY_TYPES = {'char': 'b', 'int8': 'b', 'uchar': 'B', 'uint8': 'B', 'short': 'h', 'int16': 'h', 'ushort': 'H', 'uint16': 'H', 'int': 'i', 'int32': 'i',
             'uint': 'I', 'uint32': 'I', 'float': 'f', 'float32': 'f', 'double': 'd', 'float64': 'd'}


def read_ply(path, faces_needed=True, colours=None):
    """(vertices, triangles) of a PLY file, ASCII or binary (either byte order): the x, y, z of each vertex and the faces as index lists
    (fanned into triangles). A point cloud (no faces) comes back with no triangles when faces_needed is False."""
    import struct
    data = path.read_bytes()
    end = data.find(b'end_header')
    if not data.startswith(b'ply') or end < 0:
        raise ValueError(f'{path.name} is not a PLY file')
    header = data[:end].decode('ascii', errors='replace').splitlines()
    body = data[data.index(b'\n', end) + 1:]
    fmt, elements = 'ascii', []
    for line in header:
        words = line.split()
        if not words:
            continue
        if words[0] == 'format':
            fmt = words[1]
        elif words[0] == 'element':
            elements.append({'name': words[1], 'count': int(words[2]), 'props': []})
        elif words[0] == 'property' and elements:
            if words[1] == 'list':
                elements[-1]['props'].append((words[4], 'list', PLY_TYPES[words[2]], PLY_TYPES[words[3]]))
            else:
                elements[-1]['props'].append((words[2], PLY_TYPES[words[1]]))
    vertices, triangles = [], []
    if fmt == 'ascii':
        rows = iter(body.decode('ascii', errors='replace').split())
        for element in elements:
            for _ in range(element['count']):
                record = {}
                for prop in element['props']:
                    if prop[1] == 'list':
                        record[prop[0]] = [float(next(rows)) for _ in range(int(next(rows)))]
                    else:
                        record[prop[0]] = float(next(rows))
                if element['name'] == 'vertex':
                    vertices.append([record['x'], record['y'], record['z']])
                    if colours is not None:
                        colours.append([record[k] for k in ('red', 'green', 'blue')] if 'red' in record and 'green' in record and 'blue' in record else None)
                elif element['name'] == 'face':
                    corners = [int(i) for i in record.get('vertex_indices', record.get('vertex_index', []))]
                    triangles += [[corners[0], corners[k], corners[k + 1]] for k in range(1, len(corners) - 1)]
    else:
        order = '<' if fmt == 'binary_little_endian' else '>'
        at = 0
        for element in elements:
            for _ in range(element['count']):
                record = {}
                for prop in element['props']:
                    if prop[1] == 'list':
                        (count,) = struct.unpack_from(order + prop[2], body, at)
                        at += struct.calcsize(prop[2])
                        record[prop[0]] = list(struct.unpack_from(order + prop[3] * count, body, at))
                        at += struct.calcsize(prop[3]) * count
                    else:
                        (record[prop[0]],) = struct.unpack_from(order + prop[1], body, at)
                        at += struct.calcsize(prop[1])
                if element['name'] == 'vertex':
                    vertices.append([float(record['x']), float(record['y']), float(record['z'])])
                    if colours is not None:
                        colours.append([record[k] for k in ('red', 'green', 'blue')] if 'red' in record and 'green' in record and 'blue' in record else None)
                elif element['name'] == 'face':
                    corners = [int(i) for i in record.get('vertex_indices', record.get('vertex_index', []))]
                    triangles += [[corners[0], corners[k], corners[k + 1]] for k in range(1, len(corners) - 1)]
    if not vertices or (faces_needed and not triangles):
        raise ValueError(f'{path.name} holds no ' + ('triangles' if faces_needed else 'points'))
    return vertices, triangles


def _read_ply(path):
    return read_ply(path)


def _read_3mf(path):
    """3MF (a zip of XML models): every object's vertices and triangles, each item's transform applied."""
    import xml.etree.ElementTree as ET
    import zipfile
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise ValueError(f'{path.name} is not a 3MF file') from None
    vertices, triangles = [], []
    for name in archive.namelist():
        if not name.lower().endswith('.model'):
            continue
        root = ET.fromstring(archive.read(name))
        ns = root.tag[:root.tag.index('}') + 1] if root.tag.startswith('{') else ''
        meshes = {}
        for obj in root.iter(f'{ns}object'):
            mesh = obj.find(f'{ns}mesh')
            if mesh is None:
                continue
            v = [[float(p.get('x')), float(p.get('y')), float(p.get('z'))] for p in mesh.iter(f'{ns}vertex')]
            t = [[int(p.get('v1')), int(p.get('v2')), int(p.get('v3'))] for p in mesh.iter(f'{ns}triangle')]
            meshes[obj.get('id')] = (v, t)
        items = [(item.get('objectid'), item.get('transform')) for item in root.iter(f'{ns}item')] or [(key, None) for key in meshes]
        for key, transform in items:
            if key not in meshes:
                continue
            v, t = meshes[key]
            if transform:
                m = [float(x) for x in transform.split()]
                v = [[p[0] * m[0] + p[1] * m[3] + p[2] * m[6] + m[9], p[0] * m[1] + p[1] * m[4] + p[2] * m[7] + m[10],
                      p[0] * m[2] + p[1] * m[5] + p[2] * m[8] + m[11]] for p in v]
            base = len(vertices)
            vertices += v
            triangles += [[a + base, b + base, c + base] for a, b, c in t]
    if not triangles:
        raise ValueError(f'{path.name} holds no triangles')
    return vertices, triangles


def placed_points(vertices, unit='m', up='Z', place='file'):
    """Points of a file in metres, turned so its up axis is Z (a Y-up file: y becomes z), and moved so the middle of their box (centre) or
    the middle of its bottom (base) is at the origin."""
    scale = UNITS[unit]
    out = [[c * scale for c in v] for v in vertices] if scale != 1.0 else [list(v) for v in vertices]
    if up == 'Y':
        out = [[x, -z, y] for x, y, z in out]
    if place != 'file' and out:
        low = [min(p[i] for p in out) for i in range(3)]
        high = [max(p[i] for p in out) for i in range(3)]
        shift = [(low[i] + high[i]) / 2 for i in range(3)]
        if place == 'base':
            shift[2] = low[2]
        out = [[p[i] - shift[i] for i in range(3)] for p in out]
    return out


@lru_cache(maxsize=32)
def read_mesh(path_text, sha, unit, up='Z', place='file'):
    """(vertices, triangles) of a mesh file in metres, with coincident vertices merged."""
    from pathlib import Path
    path = Path(path_text)
    reader = {'.stl': _read_stl, '.obj': _read_obj, '.gltf': _read_gltf, '.glb': _read_gltf, '.ply': _read_ply, '.3mf': _read_3mf}[path.suffix.lower()]
    vertices, triangles = reader(path)
    vertices = placed_points(vertices, unit, up, place)
    vertices, triangles = _merged(vertices, triangles)
    if not triangles:
        raise ValueError(f'{path.name} has no triangles with three distinct corners')
    return vertices, triangles


def _mesh_of(recipe):
    return read_mesh(str(library_file(recipe['path'], MESH_SUFFIXES, 'mesh file')), recipe['sha'], recipe.get('unit', 'm'), recipe.get('up', 'Z'),
                     recipe.get('place', 'file'))


def _triangle_area(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    w = [c[i] - a[i] for i in range(3)]
    x = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
    return 0.5 * math.sqrt(sum(k * k for k in x))


def mesh_pieces(triangles):
    """The triangles split into the pieces that share no vertex (a table written as one STL: its top and four legs), largest first."""
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b, c in triangles:
        ra, rb, rc = find(a), find(b), find(c)
        parent[rb] = ra
        parent[find(rc)] = ra
    pieces = {}
    for triangle in triangles:
        pieces.setdefault(find(triangle[0]), []).append(triangle)
    return sorted(pieces.values(), key=len, reverse=True)


def open_edges(triangles):
    """How many triangle edges have no neighbour: 0 for a closed (watertight) mesh."""
    count = {}
    for a, b, c in triangles:
        for p, q in ((a, b), (b, c), (c, a)):
            key = (min(p, q), max(p, q))
            count[key] = count.get(key, 0) + 1
    return sum(1 for n in count.values() if n == 1)


def mesh_volume(vertices, triangles):
    """The volume a closed mesh encloses (the divergence theorem), positive when its triangles turn outwards."""
    total = 0.0
    for a, b, c in triangles:
        p, q, r = vertices[a], vertices[b], vertices[c]
        total += (p[0] * (q[1] * r[2] - q[2] * r[1]) - p[1] * (q[0] * r[2] - q[2] * r[0]) + p[2] * (q[0] * r[1] - q[1] * r[0])) / 6.0
    return total


def triangulation(vertices, triangles):
    from OCP.Poly import Poly_Triangle, Poly_Triangulation
    from OCP.gp import gp_Pnt
    mesh = Poly_Triangulation(len(vertices), len(triangles), False)
    for i, v in enumerate(vertices, start=1):
        mesh.SetNode(i, gp_Pnt(*v))
    for i, (a, b, c) in enumerate(triangles, start=1):
        mesh.SetTriangle(i, Poly_Triangle(a + 1, b + 1, c + 1))
    return mesh


def mesh_shell(vertices, triangles):
    """The B-rep of a mesh: one planar face per triangle, neighbours sharing their edges (BRepBuilderAPI_MakeShapeOnMesh)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeShapeOnMesh
    if len(triangles) > BREP_LIMIT:
        raise ValueError(f'The mesh has {len(triangles)} triangles: at most {BREP_LIMIT} can be turned into faces (decimate it first)')
    maker = BRepBuilderAPI_MakeShapeOnMesh(triangulation(vertices, triangles))
    maker.Build()
    if not maker.IsDone():
        raise ValueError('The mesh could not be turned into faces')
    return maker.Shape()


@kind('mesh_file')
def _mesh_file(r):
    return mesh_shell(*_mesh_of(r))


def preview_reduced(vertices, triangles, limit):
    """A lighter copy of a large mesh to show: vertices clustered on a grid (each cell's points merged at their mean) with the cell made
    coarser until at most `limit` triangles remain. Only the picture uses it."""
    import numpy as np
    points, tris = np.asarray(vertices, float), np.asarray(triangles, int)
    span = float(np.max(points.max(axis=0) - points.min(axis=0))) or 1.0
    cells = int(max(8, (limit ** 0.5) * 2))
    while True:
        size = span / cells
        keys = np.floor((points - points.min(axis=0)) / size).astype(np.int64)
        _, inverse = np.unique(keys, axis=0, return_inverse=True)
        inverse = inverse.reshape(-1)
        merged = np.zeros((inverse.max() + 1, 3))
        np.add.at(merged, inverse, points)
        merged /= np.bincount(inverse)[:, None]
        mapped = inverse[tris]
        keep = (mapped[:, 0] != mapped[:, 1]) & (mapped[:, 1] != mapped[:, 2]) & (mapped[:, 0] != mapped[:, 2])
        mapped = np.unique(np.sort(mapped[keep], axis=1), axis=0, return_index=True)[1]
        out = inverse[tris][keep][np.sort(mapped)]
        if len(out) <= limit or cells <= 8:
            return merged.tolist(), out.tolist()
        cells = int(cells * 0.8)


def mesh_value(vertices, triangles, recipe):
    """A Surface value straight from a mesh's triangles (no B-rep is made to show it)."""
    from mtstudio.kernel.geometry_surfaces_curves import face_mesh  # noqa: F401  (same backend label as the other surfaces)
    from importlib.metadata import version
    full = len(triangles)
    shown_vertices, shown_triangles = (vertices, triangles) if full <= PREVIEW_LIMIT else preview_reduced(vertices, triangles, PREVIEW_LIMIT)
    low = [min(v[i] for v in vertices) for i in range(3)]
    high = [max(v[i] for v in vertices) for i in range(3)]
    gaps = open_edges(triangles)
    value = {'backend': 'Open CASCADE / cadquery-ocp ' + version('cadquery-ocp'), 'status': 'valid', 'valid': True, 'kind': 'mesh', 'closed': False,
             'watertight': gaps == 0, 'open_edges': gaps, 'face_count': len(triangles), 'triangle_count': len(triangles),
             'area': sum(_triangle_area(vertices[a], vertices[b], vertices[c]) for a, b, c in triangles), 'bounds': [*low, *high],
             'vertices': shown_vertices, 'triangles': shown_triangles, 'representation': 'imported mesh', 'surface_spec': recipe}
    if len(shown_triangles) < full:     # the picture is lighter; the recipe, the counts and the measures are the whole mesh's
        value['preview_triangles'] = len(shown_triangles)
    if gaps == 0:
        value['enclosed_volume'] = abs(mesh_volume(vertices, triangles))
    return value


def op_insert_mesh(raw):
    path = str(raw['path'])
    file = library_file(path, MESH_SUFFIXES, 'mesh file')
    recipe = {'kind': 'mesh_file', 'path': path, 'sha': _digest(file), 'unit': _unit(raw)}
    up = str(raw.get('upAxis') or 'Z').strip().upper()
    place = str(raw.get('origin') or 'file').strip().lower().replace('center', 'centre')
    if up not in UP_AXES:
        raise ValueError('upAxis is Z (the file stands as it is) or Y (a Y-up file, as glTF and many scanners write: turned so Y becomes Z)')
    if place not in PLACES:
        raise ValueError('origin is file (where the file puts it), centre (the middle of its box at the origin) or base (the middle of its bottom)')
    if up != 'Z':
        recipe['up'] = up
    if place != 'file':
        recipe['place'] = place
    return {'surface': mesh_value(*_mesh_of(recipe), recipe)}


# ---------------------------------------------------------------- mesh to solid
def make_mesh_solid(s):
    """A closed mesh as a solid: its faces sewn into a closed shell, made a solid facing outwards, and the triangles that lie in one plane merged
    into one face (so an STL cube comes back with six faces, not twelve)."""
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from mtstudio.kernel.geometry_kernel import _single_solid
    from mtstudio.kernel.geometry_surface_edit import stitched_solid
    from mtstudio.kernel.geometry_mesh_tools import mesh_of
    vertices, triangles = mesh_of(s['mesh'])      # a mesh file, or a mesh tool's result (geometry_mesh_tools)
    gaps = open_edges(triangles)
    if gaps:
        raise ValueError(f'The mesh is not closed ({gaps} triangle edges have no neighbour): only a watertight mesh can become a solid')

    def solid_of(piece):
        solid = stitched_solid([mesh_shell(vertices, piece)], s.get('tolerance', kernel_options.SEWING))
        if s.get('merge', True):
            unify = ShapeUpgrade_UnifySameDomain(solid, True, True, False)
            unify.SetLinearTolerance(s.get('tolerance', kernel_options.SEWING))
            unify.SetAngularTolerance(s.get('angle', 1e-6))
            unify.Build()
            solid = unify.Shape()
        return solid
    if s.get('bodies') == 'all':      # an assembly written as one mesh file: every closed piece a body of its own (audit EXC-005)
        from OCP.BRep import BRep_Builder
        from OCP.TopoDS import TopoDS_Compound
        from mtstudio.kernel.geometry_kernel import _bodies
        builder, compound = BRep_Builder(), TopoDS_Compound()
        builder.MakeCompound(compound)
        for piece in mesh_pieces(triangles):
            builder.Add(compound, _single_solid(solid_of(piece), 'Convert mesh'))
        return _bodies(compound, 'Convert mesh')
    return _single_solid(solid_of(triangles), 'Convert mesh')


def op_convert_mesh(raw):
    from mtstudio.kernel.geometry_kernel import _num, native_solid
    from mtstudio.kernel.geometry_surface_recipes import recipe_of
    recipe = recipe_of(raw['mesh'], 'Convert mesh')
    if recipe.get('kind') not in ('mesh_file', 'mesh_solid', 'mesh_op'):
        raise ValueError('Convert mesh works on a mesh: from Insert mesh, Mesh from solid or another mesh tool')
    merge = raw.get('merge', True)
    spec = {'op': 'p2_mesh_solid', 'mesh': recipe, 'merge': bool(merge) if isinstance(merge, bool) else True}
    bodies = str(raw.get('bodies') or 'one').strip().lower()
    if bodies not in ('one', 'all'):
        raise ValueError('bodies must be one (the mesh is one closed piece) or all (every closed piece a body of its own)')
    if bodies == 'all':
        spec['bodies'] = 'all'
    angle = raw.get('angle')
    if angle:
        spec['angle'] = _num(angle, 'angle', positive=True)
    tolerance = raw.get('tolerance')
    if tolerance:      # how far a triangle may lie off the plane of its neighbours and still merge with them (and the sewing gap)
        spec['tolerance'] = _num(tolerance, 'tolerance', positive=True)
    return native_solid(spec)


# ---------------------------------------------------------------- exact shapes from IGES, BREP and STEP
def read_shape(path, unit='m'):
    """The exact shape of an IGES, BREP, STEP or native document (.xbf) file, healed, in metres. unit file: the unit the file declares."""
    if unit == 'file' and SHAPE_SUFFIXES[path.suffix.lower()] in ('iges', 'step'):
        from mtstudio.kernel.geometry_export import step_units
        with step_units():
            return _read_shape(path, unit)
    return _read_shape(path, unit)


def _read_shape(path, unit):
    from mtstudio.kernel.geometry_heal import heal_shape, is_valid
    fmt = SHAPE_SUFFIXES[path.suffix.lower()]
    if fmt == 'iges':
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.IGESControl import IGESControl_Reader
        reader = IGESControl_Reader()
        if reader.ReadFile(str(path)) != IFSelect_RetDone:
            raise ValueError(f'{path.name} is not a readable IGES file')
        reader.TransferRoots()
        shape_ = reader.OneShape()
    elif fmt == 'xbf':          # LOOM's native document: every part of it, as one compound
        from OCP.BRep import BRep_Builder
        from OCP.TopoDS import TopoDS_Compound
        from mtstudio.kernel.geometry_exchange_tools import read_document
        builder, shape_ = BRep_Builder(), TopoDS_Compound()
        builder.MakeCompound(shape_)
        for part in read_document(path):
            builder.Add(shape_, part['shape'])
    elif fmt == 'brep':
        from OCP.BRep import BRep_Builder
        from OCP.BRepTools import BRepTools
        from OCP.TopoDS import TopoDS_Shape
        shape_ = TopoDS_Shape()
        if not BRepTools.Read_s(shape_, str(path), BRep_Builder()):
            raise ValueError(f'{path.name} is not a readable BREP file')
    else:
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.STEPControl import STEPControl_Reader
        reader = STEPControl_Reader()
        if reader.ReadFile(str(path)) != IFSelect_RetDone:
            raise ValueError(f'{path.name} is not a readable STEP file')
        reader.TransferRoots()
        shape_ = reader.OneShape()
    if shape_ is None or shape_.IsNull():
        raise ValueError(f'{path.name} holds no geometry')
    if not is_valid(shape_):
        shape_ = heal_shape(shape_)[0]
    if UNITS.get(unit, 1.0) != 1.0:
        from OCP.gp import gp_Pnt, gp_Trsf
        move = gp_Trsf()
        move.SetScale(gp_Pnt(0, 0, 0), UNITS[unit])
        shape_ = moved_shape(shape_, move)
    return shape_


def _solids(shape_):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    found, explorer = [], TopExp_Explorer(shape_, TopAbs_SOLID)
    while explorer.More():
        found.append(explorer.Current())
        explorer.Next()
    return found


def make_import(s):
    """A solid from an IGES, BREP or STEP file: the solid it holds, or (a surface model, as IGES files often are) its faces sewn into one."""
    from mtstudio.kernel.geometry_kernel import _bodies, _single_solid, _sound_solids
    from mtstudio.kernel.geometry_surface_edit import stitched_solid
    shape_ = read_shape(library_file(s['path'], tuple(SHAPE_SUFFIXES), 'file'), s.get('unit', 'm'))
    if not _solids(shape_):
        if s.get('bodies') == 'all':      # an assembly written as faces (IGES often is): every closed piece a body of its own (audit EXC-006)
            from OCP.BRep import BRep_Builder
            from OCP.TopoDS import TopoDS_Compound
            from mtstudio.kernel.geometry_surface_edit import stitched_solids
            builder, compound = BRep_Builder(), TopoDS_Compound()
            builder.MakeCompound(compound)
            for solid in stitched_solids([shape_], s.get('tolerance', kernel_options.SEWING)):
                builder.Add(compound, solid)
            return _bodies(compound, 'Import')
        return stitched_solid([shape_], s.get('tolerance', kernel_options.SEWING))
    if s.get('bodies') == 'all':
        return _bodies(_sound_solids(shape_), 'Import')
    return _single_solid(shape_, 'Import')


def op_import_shape(raw, formats):
    from mtstudio.kernel.geometry_kernel import native_solid
    path = str(raw['path'])
    suffixes = tuple(k for k, v in SHAPE_SUFFIXES.items() if v in formats)
    file = library_file(path, suffixes, 'file')
    bodies = str(raw.get('bodies') or 'one').strip().lower()
    if bodies not in ('one', 'all'):
        raise ValueError('bodies must be one (the file holds one solid) or all (keep every solid, as a multi-body part)')
    spec = {'op': 'p2_import', 'path': path, 'sha': _digest(file), 'unit': _shape_unit(raw)}
    if bodies == 'all':
        spec['bodies'] = 'all'
    return native_solid(spec)


@kind('file_surface')
def _file_surface(r):
    shape_ = read_shape(library_file(r['path'], tuple(SHAPE_SUFFIXES), 'file'), r.get('unit', 'm'))
    found = faces(shape_)
    if not found:
        raise ValueError('The file holds no faces')
    return found[0] if len(found) == 1 else sewn(found)


def op_import_surface(raw):
    from mtstudio.kernel.geometry_surface_recipes import shape
    path = str(raw['path'])
    file = library_file(path, tuple(SHAPE_SUFFIXES), 'file')
    recipe = {'kind': 'file_surface', 'path': path, 'sha': _digest(file), 'unit': _shape_unit(raw)}
    return {'surface': surface_value(shape(recipe), recipe, 'imported surface')}
