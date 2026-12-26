"""P6 exports (Make, Manage and Sheet ribbon buttons; `export_model` formats).

    radiuscheck     the smallest radius of every part (exact for cylinders, spheres, tori and cones, from the surface's principal curvatures
                    (GeomLProp_SLProps) elsewhere) and each sheet bend's inside radius against its thickness, also for a bent part read from STEP
    3mf             the model as a 3MF package for a slicer: millimetres, one object per part, its material colour, faces coloured by Appearance
    kerfdxf         flat patterns for a laser or plasma cutter with the kerf taken off: the outline offset out and the holes in by half the kerf
                    (BRepOffsetAPI_MakeOffset, which offsets a face's wires by BRepFill_OffsetWire)
    camgcode        2.5D milling G-code: each part's outline and through holes cut on the tool's outside (offset by its radius), every pocket floor
                    cleared by offsets inward and its centre finished along the medial axis (BRepMAT2d), in depth steps
    materialcheck   every material of the library checked for physical sense (density for its family, stiffness for its weight, yield under the
                    ultimate strength, Poisson's ratio, a missing value): a table needing no model
    designlibrary   the User Library (classes, spec packs, drawings) and the library's own materials.json as one zip to share or back up

Query options (all optional): kerf (mm, default 0.2), tool (mm diameter, 6), stepover (fraction of the tool, 0.4), stepdown (mm, 2), feed (mm/min, 800),
plunge (mm/min, 200), minradius (mm, 0.5: a radius under it is reported), spindle (rpm; 0 = from the material and the tool), maxrpm (18000),
tabs (holding tabs on the outline, 3), tabheight (mm, 1), through (mm below the bottom, 0.3), rapid (mm/min, 5000: for the cycle time),
post (generic, fanuc, haas, linuxcnc, grbl). camsim: the stock simulated along the program (SVG); camsetup: the setup sheet (CSV).
"""
from __future__ import annotations

import csv
import base64
import json
import io
import math
import zipfile

FORMATS = {'radiuscheck': ('text/csv; charset=utf-8', '.csv'), '3mf': ('model/3mf', '.3mf'), 'kerfdxf': ('image/vnd.dxf', '.dxf'),
           'camgcode': ('text/plain; charset=utf-8', '.nc'), 'camsim': ('image/svg+xml', '.svg'), 'camsetup': ('text/csv; charset=utf-8', '.csv'), 'materialcheck': ('text/csv; charset=utf-8', '.csv'), 'designlibrary': ('application/zip', '.zip')}
SUFFIX = {'radiuscheck': '_radiuscheck', '3mf': '', 'kerfdxf': '_kerf', 'camgcode': '_mill', 'camsim': '_millsim', 'camsetup': '_setup', 'materialcheck': 'materials_check', 'designlibrary': 'design_library'}
FORMATS['designlibraryjson'] = ('application/json', '.json')
NO_MODEL = ('materialcheck', 'designlibrary', 'designlibraryjson')
OPTION_KEYS = ('kerf', 'tool', 'stepover', 'stepdown', 'feed', 'plunge', 'minradius', 'spindle', 'maxrpm', 'tabs', 'tabheight', 'through', 'rapid')
# spindle 0: from the material's milling speed (machining pack mill_speed) and the tool diameter; tabs: holding tabs on the outline's last pass
DEFAULTS = {'kerf': 0.2, 'tool': 6.0, 'stepover': 0.4, 'stepdown': 2.0, 'feed': 800.0, 'plunge': 200.0, 'minradius': 0.5, 'spindle': 0.0, 'maxrpm': 18000.0,
            'tabs': 3.0, 'tabheight': 1.0, 'through': 0.3, 'rapid': 5000.0, 'post': 'generic'}


def options(query):
    found = dict(DEFAULTS)
    for key in OPTION_KEYS:
        if query and query.get(key) not in (None, ''):
            try:
                found[key] = float(query[key])
            except (TypeError, ValueError):
                raise ValueError(f'{key} must be a number')
            if found[key] < 0 or (key in ('tool', 'stepdown', 'feed', 'plunge') and found[key] <= 0) or (key == 'stepover' and not 0 < found[key] <= 1):
                raise ValueError(f'{key} is out of range')
    if query and query.get('post'):
        found['post'] = str(query['post']).strip().lower()
    return found


def _csv(rows, header):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')


def _label(mesh, index):
    return str(mesh.get('label') or mesh.get('output_port') or f'part {index + 1}')


# ---------------------------------------------------------------- minimum radius
def face_min_radius(face, samples=5):
    """(smallest radius in metres, where) of a curved face, or None for a flat one."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
    surface = BRepAdaptor_Surface(face)
    kind = surface.GetType()
    u0, u1, v0, v1 = surface.FirstUParameter(), surface.LastUParameter(), surface.FirstVParameter(), surface.LastVParameter()
    middle = surface.Value((u0 + u1) / 2, (v0 + v1) / 2)
    where = [middle.X(), middle.Y(), middle.Z()]
    if kind == GeomAbs_Plane:
        return None
    if kind == GeomAbs_Cylinder:
        return surface.Cylinder().Radius(), 'cylinder', where
    if kind == GeomAbs_Sphere:
        return surface.Sphere().Radius(), 'sphere', where
    if kind == GeomAbs_Torus:
        return surface.Torus().MinorRadius(), 'torus', where
    best = None
    if kind == GeomAbs_Cone:
        cone = surface.Cone()   # the smallest circle of the face is at the end nearest the apex
        for v in (v0, v1):
            radius = abs(cone.RefRadius() + v * math.sin(cone.SemiAngle()))
            p = surface.Value((u0 + u1) / 2, v)
            if radius > 1e-12 and (best is None or radius < best[0]):
                best = (radius / math.cos(cone.SemiAngle()), 'cone', [p.X(), p.Y(), p.Z()])
        return best
    props = BRepLProp_SLProps(surface, 2, 1e-9)
    for i in range(samples):
        for j in range(samples):
            u = u0 + (u1 - u0) * (i + 0.5) / samples
            v = v0 + (v1 - v0) * (j + 0.5) / samples
            props.SetParameters(u, v)
            if not props.IsCurvatureDefined():
                continue
            curvature = max(abs(props.MaxCurvature()), abs(props.MinCurvature()))
            if curvature > 1e-9:
                p = props.Value()
                radius = 1 / curvature
                if best is None or radius < best[0]:
                    best = (radius, 'curved face', [p.X(), p.Y(), p.Z()])
    return best


def _concave(face):
    """True when a cylinder's material lies outside it (a hole, a fillet in an inside corner), false for a boss or an outside round."""
    from OCP.TopAbs import TopAbs_REVERSED
    return face.Orientation() == TopAbs_REVERSED


def radius_check(meshes, opts=None):
    """CSV: part, check, status, detail. The smallest radius of each part against minradius, and each bend's inside radius against the sheet
    thickness (under 1 x thickness is a warning for steel and aluminium sheet; under half of it, or a sharp bend, cracks: fail)."""
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.kernel.geometry_kernel import _unique_faces
    opts = opts or DEFAULTS
    limit = opts['minradius'] / 1000
    pairs, _ = _shapes(meshes)
    rows = []
    for index, (mesh, shape) in enumerate(pairs):
        label = _label(mesh, index)
        smallest = None
        for face in _unique_faces(shape):
            found = face_min_radius(face)
            if found and (smallest is None or found[0] < smallest[0]):
                smallest = found
        if smallest is None:
            rows.append([label, 'radius', 'ok', 'no curved faces'])
        else:
            radius, kind, where = smallest
            at = ' '.join(f'{c * 1000:.1f}' for c in where)
            status = 'warn' if radius < limit - 1e-12 else 'ok'
            rows.append([label, 'radius', status, f'smallest radius {radius * 1000:.3f} mm ({kind} at {at}); the limit is {opts["minradius"]:g} mm'])
        sheet = mesh.get('sheet') if isinstance(mesh.get('sheet'), dict) else None
        source = 'sheet'
        if sheet is None:
            try:   # an imported bent part: read its bends from the faces, as Convert to sheet metal does
                from mtstudio.kernel.ops.sheet_convert import sheet_record
                sheet = sheet_record({'build': mesh['build'], 'volume': mesh.get('volume', 0.0)}, 0.001, 0.44) if mesh.get('build') else None
                source = 'read from the faces'
                if sheet is not None and not sheet['bends']:
                    sheet = None
            except (ValueError, KeyError):
                sheet = None
        if sheet:
            t = sheet['thickness']
            for number, bend in enumerate(sheet['bends'], 1):
                r = bend['radius']
                ratio = r / t
                status = 'fail' if ratio < 0.5 - 1e-9 else 'warn' if ratio < 1.0 - 1e-9 else 'ok'
                rows.append([label, f'bend {number}', status, f'inside radius {r * 1000:.3f} mm on {t * 1000:g} mm sheet ({ratio:.2f} x thickness, {source}); '
                             'at least 1 x thickness for steel and aluminium, under 0.5 x it cracks'])
    if not rows:
        raise ValueError('The model has no solids to check')
    return _csv(rows, ['part', 'check', 'status', 'detail'])


# ---------------------------------------------------------------- 3MF for a slicer
def _triangles(shape):
    """[(face, [points mm], [(i, j, k)])] of a shape meshed for export, each face's triangles wound outward."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel.kernel_options import EXPORT, triangulate
    triangulate(shape, *EXPORT)
    found = []
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        explorer.Next()
        location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, location)
        if mesh is None:
            continue
        trsf = location.Transformation()
        points = []
        for i in range(1, mesh.NbNodes() + 1):
            p = mesh.Node(i).Transformed(trsf)
            points.append((p.X() * 1000, p.Y() * 1000, p.Z() * 1000))
        flip = face.Orientation() == TopAbs_REVERSED
        triangles = []
        for i in range(1, mesh.NbTriangles() + 1):
            a, b, c = mesh.Triangle(i).Get()
            triangles.append((a - 1, c - 1, b - 1) if flip else (a - 1, b - 1, c - 1))
        found.append((face, points, triangles))
    return found


def export_3mf(meshes):
    """A 3MF package (3D Manufacturing Format, core spec): one mesh object per part in millimetres, a base material per colour, so a slicer
    (PrusaSlicer, Cura, Bambu Studio) opens the parts where they are, with their colours; faces coloured by Appearance keep their own colour."""
    from xml.sax.saxutils import escape
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.kernel.ops.make import face_colour_map
    from mtstudio.kernel.geometry_export import without_flats
    pairs, skipped = _shapes(without_flats(meshes))   # a flat pattern is the same part as the folded one: a slicer must not print it too
    if not pairs:
        raise ValueError('None of the model\'s solids can be exported as exact geometry')
    colours, objects, items = [], [], []

    def colour_index(hexcode):
        hexcode = (hexcode or '#a0a4a8').upper()
        if hexcode not in colours:
            colours.append(hexcode)
        return colours.index(hexcode)
    for number, (mesh, shape) in enumerate(pairs, 1):
        base = colour_index(mesh.get('color'))
        painted = face_colour_map(shape, mesh.get('face_colours'))
        vertices, triangles, seen = [], [], {}
        for face, points, faces in _triangles(shape):
            own = next((colour_index(c) for f, c in painted if f.IsSame(face)), base)
            index = []
            for p in points:
                key = tuple(round(c, 6) for c in p)
                if key not in seen:
                    seen[key] = len(vertices)
                    vertices.append(key)
                index.append(seen[key])
            for a, b, c in faces:
                if len({index[a], index[b], index[c]}) == 3:
                    triangles.append((index[a], index[b], index[c], own))
        name = escape(_label(mesh, number - 1), {'"': '&quot;'})
        lines = [f'  <object id="{number + 1}" type="model" name="{name}" pid="1" pindex="{base}"><mesh><vertices>']
        lines += [f'   <vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>' for x, y, z in vertices]
        lines += ['  </vertices><triangles>']
        lines += [f'   <triangle v1="{a}" v2="{b}" v3="{c}"' + (f' pid="1" p1="{k}"' if k != base else '') + '/>' for a, b, c, k in triangles]
        lines += ['  </triangles></mesh></object>']
        objects.append('\n'.join(lines))
        items.append(f'  <item objectid="{number + 1}"/>')
    materials = '\n'.join(f'   <base name="colour {i + 1}" displaycolor="{c}FF"/>' for i, c in enumerate(colours))
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
             ' <metadata name="Application">LOOM</metadata>\n <resources>\n  <basematerials id="1">\n' + materials + '\n  </basematerials>\n'
             + '\n'.join(objects) + '\n </resources>\n <build>\n' + '\n'.join(items) + '\n </build>\n</model>\n')
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as package:
        package.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                         '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        package.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                         '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        package.writestr('3D/3dmodel.model', model)
    return out.getvalue(), skipped


# ---------------------------------------------------------------- 2D offsets: kerf and milling
def offset_wires(face, distance):
    """The wires of a planar face offset in its plane (BRepOffsetAPI_MakeOffset on the face: positive grows the outline and shrinks the holes).
    [] when the offset leaves nothing."""
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
    from mtstudio.kernel.offset_safe import SafeOffset
    from OCP.GeomAbs import GeomAbs_Arc
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_wire
    if abs(distance) < 1e-12:
        return _face_wires(face)
    try:
        offset = SafeOffset(face, GeomAbs_Arc, False)
        offset.Perform(distance)
        if not offset.IsDone():
            return []
        shape = offset.Shape()
    except Exception:
        return []
    wires, explorer = [], TopExp_Explorer(shape, TopAbs_WIRE)
    while explorer.More():
        wires.append(occ_wire(explorer.Current()))
        explorer.Next()
    return wires


def _face_wires(face):
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_wire
    wires, explorer = [], TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        wires.append(occ_wire(explorer.Current()))
        explorer.Next()
    return wires


def wire_points(wire, deflection=1e-5):
    """Ordered points (metres) along a wire, closed loops without the repeated last point."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from OCP.TopAbs import TopAbs_REVERSED
    points = []
    walk = BRepTools_WireExplorer(wire)
    while walk.More():
        edge = walk.Current()
        curve = BRepAdaptor_Curve(edge)
        sampler = GCPnts_QuasiUniformDeflection(curve, deflection)
        params = [sampler.Parameter(i) for i in range(1, sampler.NbPoints() + 1)] if sampler.IsDone() else [curve.FirstParameter(), curve.LastParameter()]
        if edge.Orientation() == TopAbs_REVERSED:
            params.reverse()
        for value in params:
            p = curve.Value(value)
            q = (p.X(), p.Y(), p.Z())
            if not points or math.dist(points[-1], q) > 1e-9:
                points.append(q)
        walk.Next()
    if len(points) > 2 and math.dist(points[0], points[-1]) < 1e-9:
        points.pop()
    return points


def wire_length(wire):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(wire, props)
    return props.Mass()


def medial_axis(face):
    """The medial axis of a planar face (BRepMAT2d): [(start, end, radius at start, radius at end)] in metres, each arc of the bisecting locus
    as a straight piece between its nodes, with the radius of the largest circle that fits there."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepMAT2d import BRepMAT2d_BisectingLocus, BRepMAT2d_Explorer
    from OCP.GeomAbs import GeomAbs_Arc
    from OCP.MAT import MAT_Left
    explorer = BRepMAT2d_Explorer(face)
    locus = BRepMAT2d_BisectingLocus()
    locus.Compute(explorer, 1, MAT_Left, GeomAbs_Arc, False)
    if not locus.IsDone():
        return []
    surface = BRep_Tool.Surface_s(face)
    graph, pieces = locus.Graph(), []
    for i in range(1, graph.NumberOfArcs() + 1):
        arc = graph.Arc(i)
        curve = locus.GeomBis(arc, False).Value()
        a, b = curve.FirstParameter(), curve.LastParameter()
        if not (math.isfinite(a) and math.isfinite(b)) or max(abs(a), abs(b)) > 1e6:
            continue
        ends = []
        for value in (a, b):
            p = curve.Value(value)
            q = surface.Value(p.X(), p.Y())
            ends.append((q.X(), q.Y(), q.Z()))
        pieces.append((ends[0], ends[1], arc.FirstNode().Distance(), arc.SecondNode().Distance()))
    return pieces


def _flat_face(mesh):
    """The flat pattern's top face (the face along the base normal, at the top of the sheet) and the in-plane axes (u, v) and origin."""
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces
    from mtstudio.kernel.geometry_sheet import _flat_shape
    from mtstudio.kernel.ops.sheet_convert import _area_centre
    sheet = mesh['sheet']
    n = sheet['normal']
    shape = _flat_shape(mesh)
    best = None
    for face in _unique_faces(shape):
        normal = _face_normal(face)
        if normal is None or abs(sum(a * b for a, b in zip(normal, n))) < 1 - 1e-6:
            continue
        area, _ = _area_centre(face)
        if best is None or area > best[0]:
            best = (area, face)
    if best is None:
        raise ValueError('The flat pattern has no flat face')
    helper = [1.0, 0.0, 0.0] if abs(n[0]) < 0.9 else [0.0, 1.0, 0.0]
    u = [helper[i] - sum(h * c for h, c in zip(helper, n)) * n[i] for i in range(3)]
    length = math.sqrt(sum(c * c for c in u))
    u = [c / length for c in u]
    v = [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]]
    return best[1], u, v, sheet['origin']


def kerf_dxf(meshes, opts=None):
    """DXF (millimetres) of every flat pattern's cut path with the kerf taken off: the outline offset out and each hole in by kerf / 2, so the part
    is cut to size. CUT layer; the uncompensated outline on PART for checking; parts side by side 20 mm apart."""
    from mtstudio.kernel.geometry_sheet import _Dxf, _no_parts, _parts

    class KerfDxf(_Dxf):
        LAYERS = {**_Dxf.LAYERS, 'PART': 5}
    opts = opts or DEFAULTS
    half = opts['kerf'] / 2000
    parts = _parts(meshes)
    if not parts:
        raise _no_parts()
    dxf, cursor = KerfDxf(), 0.0
    for label, mesh in parts:
        face, u, v, origin = _flat_face(mesh)
        flat = lambda p: (sum((a - o) * b for a, o, b in zip(p, origin, u)) * 1000, sum((a - o) * b for a, o, b in zip(p, origin, v)) * 1000)
        cut = [[flat(p) for p in wire_points(w)] for w in offset_wires(face, half)]
        plain = [[flat(p) for p in wire_points(w)] for w in _face_wires(face)]
        if not cut:
            raise ValueError(f'{label}: the kerf leaves no cut path')
        xs = [p[0] for loop in cut for p in loop]
        ys = [p[1] for loop in cut for p in loop]
        move = lambda p: (p[0] - min(xs) + cursor, p[1] - min(ys))
        for layer, loops in (('CUT', cut), ('PART', plain)):
            for loop in loops:
                for a, b in zip(loop, loop[1:] + loop[:1]):
                    dxf.line(layer, move(a), move(b))
        dxf.text('LABEL', (cursor, -8.0), 4.0, f'{label} kerf {opts["kerf"]:g} mm')
        cursor += max(xs) - min(xs) + 20.0
    return dxf.bytes()


def _section_face(shape, z):
    """The face where the plane z cuts the shape (its outline with holes), or None."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _unique_faces
    from mtstudio.kernel.ops.sheet_convert import _area_centre
    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1)), -10, 10, -10, 10).Face()
    common = tuned_boolean(BRepAlgoAPI_Common, plane, shape)
    common.Build()
    faces = _unique_faces(common.Shape())
    return max(faces, key=lambda f: _area_centre(f)[0]) if faces else None


POSTS = {
    # name: (program start lines, program end lines, tool change allowed, comment style)
    'generic': {'start': ['%', 'O0001 (LOOM)'], 'end': ['M30', '%'], 'toolchange': True, 'label': 'Generic ISO (Fanuc, Haas)'},
    'fanuc': {'start': ['%', 'O0001 (LOOM)'], 'end': ['M30', '%'], 'toolchange': True, 'label': 'Fanuc'},
    'haas': {'start': ['%', 'O00001 (LOOM)'], 'end': ['M30', '%'], 'toolchange': True, 'label': 'Haas'},
    'linuxcnc': {'start': ['%'], 'end': ['M2', '%'], 'toolchange': True, 'label': 'LinuxCNC'},
    'grbl': {'start': [], 'end': ['M2'], 'toolchange': False, 'label': 'GRBL (no tool changer)'},
}


def spindle_rpm(opts, material=''):
    """Spindle speed for the tool: the `spindle` option, else the material's milling speed (machining pack `mill_speed`, m/min) over the tool's
    circumference, kept under `maxrpm`."""
    if opts.get('spindle'):
        return opts['spindle']
    from mtstudio.kernel.geometry_holes import machining
    data = machining(material)
    speed = float(data.get('mill_speed') or data.get('cut_speed') or 100)
    return min(opts.get('maxrpm') or 18000.0, round(speed * 1000 / (math.pi * opts['tool']) / 10) * 10)


def _wire_moves(wire, deflection=1e-5):
    """The moves along a wire in metres: ('line', end) for sampled pieces and ('arc', end, centre, ccw) for circles and arcs in the XY plane, which G-code
    writes as G2/G3. The first item is ('start', point)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from OCP.GeomAbs import GeomAbs_Circle
    from OCP.TopAbs import TopAbs_REVERSED
    moves = []
    walk = BRepTools_WireExplorer(wire)
    while walk.More():
        edge = walk.Current()
        curve = BRepAdaptor_Curve(edge)
        reversed_ = edge.Orientation() == TopAbs_REVERSED
        a, b = curve.FirstParameter(), curve.LastParameter()
        start = curve.Value(b if reversed_ else a)
        start = (start.X(), start.Y(), start.Z())
        if not moves:
            moves.append(('start', start))
        if curve.GetType() == GeomAbs_Circle and abs(abs(curve.Circle().Axis().Direction().Z()) - 1) < 1e-9:
            circle = curve.Circle()
            end = curve.Value(a if reversed_ else b)
            centre = circle.Location()
            ccw = (circle.Axis().Direction().Z() > 0) != reversed_
            sweep = b - a
            if sweep > math.pi * 1.999:   # a whole circle: two halves, so every controller reads it
                mid = curve.Value((a + b) / 2)
                moves.append(('arc', (mid.X(), mid.Y(), mid.Z()), (centre.X(), centre.Y()), ccw))
            moves.append(('arc', (end.X(), end.Y(), end.Z()), (centre.X(), centre.Y()), ccw))
        else:
            sampler = GCPnts_QuasiUniformDeflection(curve, deflection)
            params = [sampler.Parameter(i) for i in range(1, sampler.NbPoints() + 1)] if sampler.IsDone() else [a, b]
            if reversed_:
                params.reverse()
            for value in params[1:]:
                p = curve.Value(value)
                moves.append(('line', (p.X(), p.Y(), p.Z())))
        walk.Next()
    return moves


def _move_length(previous, move):
    if move[0] == 'arc':
        cx, cy = move[2]
        r = math.hypot(previous[0] - cx, previous[1] - cy)
        a0, a1 = math.atan2(previous[1] - cy, previous[0] - cx), math.atan2(move[1][1] - cy, move[1][0] - cx)
        sweep = (a1 - a0) % (2 * math.pi) if move[3] else (a0 - a1) % (2 * math.pi)
        return r * (sweep or 2 * math.pi)
    return math.dist(previous[:2], move[1][:2])


def _split_line(previous, move, at):
    """Points along a straight move at the given distances from its start."""
    end = move[1]
    length = math.dist(previous[:2], end[:2]) or 1.0
    return [tuple(p + (q - p) * d / length for p, q in zip(previous, end)) for d in at]


def cam_gcode(meshes, opts=None, report=None, layout=None, facts=None):
    """2.5D milling G-code (G21, millimetres). The parts are laid out side by side along X, 10 mm apart, with one work zero: X Y 0 at the corner of the
    first part, Z 0 at the top of each part. Per part: every pocket (an upward flat face below the top) is cleared by offsets of its floor inward, a stepover
    apart, then finished along its medial axis where the tool fits; then the through holes and the outline are cut on the outside of the part (offset by
    the tool radius), in depth steps, `through` mm below the bottom. Entries ramp down along the path instead of plunging; the last pass of the outline
    leaves `tabs` holding tabs `tabheight` mm high. Circles and arcs are G2/G3. Sheet-metal parts and flat patterns are left out (they go to the laser:
    Flat pattern DXF). `report` (a list) gets a line for each thing left out; `layout` (a list) gets each part's place and shape for the simulation
    (geometry_camsim), `facts` (a dict) the spindle speed and material. The header gives the cycle time."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces
    from mtstudio.kernel.occ_compat import bbox_limits
    from mtstudio.kernel.ops.sheet_convert import _area_centre
    opts = {**DEFAULTS, **(opts or {})}
    report = report if report is not None else []
    post = POSTS.get(str(opts.get('post') or 'generic').lower())
    if post is None:
        raise ValueError('post must be one of: ' + ', '.join(POSTS))
    r = opts['tool'] / 2000
    step = opts['tool'] * opts['stepover'] / 1000
    sheets = [mesh for mesh in meshes if isinstance(mesh.get('sheet'), dict)]
    for mesh in sheets:
        report.append(f'{mesh.get("label") or mesh.get("output_port") or "a sheet part"}: sheet metal, left out (use Flat pattern DXF)')
    pairs, _ = _shapes([mesh for mesh in meshes if not isinstance(mesh.get('sheet'), dict)])
    if not pairs:
        raise ValueError('The model has no solids to mill' + (': its parts are sheet metal, cut from the flat pattern (Make > Flat pattern DXF)' if sheets else ''))
    material = next((mesh.get('material') for mesh, _ in pairs if mesh.get('material')), '')
    rpm = spindle_rpm(opts, material)
    if rpm <= 0:
        raise ValueError('The spindle speed must be above 0')
    out = [*post['start'], '(LOOM 2.5D milling, post ' + post['label'] + ')',
           f'(tool 1: {opts["tool"]:g} mm flat end mill; stepover {opts["stepover"]:g}, stepdown {opts["stepdown"]:g} mm, feed {opts["feed"]:g}, plunge {opts["plunge"]:g} mm/min)',
           f'(spindle {rpm:g} rpm{" for " + material if material and not opts.get("spindle") else ""}; tabs {int(opts["tabs"])} x {opts["tabheight"]:g} mm; through {opts["through"]:g} mm)',
           '(work zero: X Y at the corner of the first part, Z at the top of each part)',
           'G21 G90 G17 G40 G49 G80']
    if post['toolchange']:
        out.append('T1 M6')
    out += [f'S{rpm:g} M3', 'G0 Z5.000']
    safe = 5.0
    shift = 0.0
    fmt = lambda v: f'{v:.3f}'
    for index, (mesh, shape) in enumerate(pairs):
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape, box, False, False)
        x0, y0, z0, x1, y1, z1 = bbox_limits(box)
        if layout is not None:
            layout.append({'label': _label(mesh, index), 'shape': shape, 'shift': shift, 'x0': x0 * 1000, 'y0': y0 * 1000, 'z0': z0 * 1000,
                           'x1': x1 * 1000, 'y1': y1 * 1000, 'z1': z1 * 1000})
        X = lambda p, s=shift, x0=x0: (p[0] - x0) * 1000 + s
        Y = lambda p, y0=y0: (p[1] - y0) * 1000
        label = _label(mesh, index)
        out.append(f'(part {index + 1}: {label}, {(z1 - z0) * 1000:.3f} mm thick, X from {shift:.1f})')

        def depths(bottom, extra=0.0):
            total = (z1 - bottom) * 1000 + extra
            count = max(1, math.ceil(total / opts['stepdown'] - 1e-9))
            return [-total * (k + 1) / count for k in range(count)]

        def emit(previous, move, z=None, feed=None):
            zz = f' Z{fmt(z)}' if z is not None else ''
            ff = f' F{feed:g}' if feed else ''
            if move[0] == 'arc':
                cx, cy = move[2]
                i, j = (cx - previous[0]) * 1000, (cy - previous[1]) * 1000
                out.append(f'{"G3" if move[3] else "G2"} X{fmt(X(move[1]))} Y{fmt(Y(move[1]))}{zz} I{fmt(i)} J{fmt(j)}{ff}')
            else:
                out.append(f'G1 X{fmt(X(move[1]))} Y{fmt(Y(move[1]))}{zz}{ff}')

        def trace(wire, z_values, tabs=0):
            moves = _wire_moves(wire)
            if len(moves) < 2:
                return
            start = moves[0][1]
            out.append(f'G0 X{fmt(X(start))} Y{fmt(Y(start))}')
            out.append(f'G1 Z0.000 F{opts["plunge"]:g}')
            ends = [start] + [move[1] for move in moves[1:]]   # where each move starts: ends[i] for moves[i + 1]
            tabbed = {}
            if tabs:   # holding tabs on the last pass: in the middle of the longest straight moves
                width = opts['tool'] / 1000 + 0.003
                lines = sorted(((math.dist(ends[i][:2], move[1][:2]), i) for i, move in enumerate(moves[1:]) if move[0] == 'line' and i), reverse=True)   # not the entry ramp
                tabbed = {i: length for length, i in lines[:tabs] if length > width + 0.001}
                if len(tabbed) < tabs:
                    out.append(f'(only {len(tabbed)} of {tabs} tabs: too few straight edges longer than the tab)')
                    report.append(f'{label}: only {len(tabbed)} of {tabs} holding tabs fit on the outline')
            for depth_index, z in enumerate(z_values):
                last = depth_index == len(z_values) - 1
                tab_z = z + opts['through'] + opts['tabheight']
                for i, move in enumerate(moves[1:]):
                    previous = ends[i]
                    if i == 0:   # the entry: ramp down along the first move instead of plunging
                        emit(previous, move, z, opts['plunge'])
                    elif last and i in tabbed:
                        length, width = tabbed[i], opts['tool'] / 1000 + 0.003
                        a, b = _split_line(previous, move, [(length - width) / 2, (length + width) / 2])
                        emit(previous, ('line', a), None, opts['feed'])
                        emit(a, ('line', a), tab_z)
                        emit(a, ('line', b), None)
                        emit(b, ('line', b), z)
                        emit(b, move, None)
                    else:
                        emit(previous, move, None, opts['feed'] if i == 1 else None)
            emit(ends[0], moves[1], None, opts['feed'])   # the first move again at the full depth: the ramp left it sloping
            out.append(f'G0 Z{safe:.3f}')

        def segment(a, b, z_values):
            out.append(f'G0 X{fmt(X(a))} Y{fmt(Y(a))}')
            out.append(f'G1 Z0.000 F{opts["plunge"]:g}')
            for z in z_values:
                out.append(f'G1 X{fmt(X(b))} Y{fmt(Y(b))} Z{fmt(z)} F{opts["plunge"]:g}')   # ramp along the axis
                out.append(f'G1 X{fmt(X(a))} Y{fmt(Y(a))} F{opts["feed"]:g}')
                out.append(f'G1 X{fmt(X(b))} Y{fmt(Y(b))}')
            out.append(f'G0 Z{safe:.3f}')
        pockets = 0
        for face in _unique_faces(shape):   # pocket floors: flat faces looking up, below the top and above the bottom
            normal = _face_normal(face)
            _, centre = _area_centre(face)
            if normal is None or normal[2] < 1 - 1e-6 or centre[2] > z1 - 1e-7 or centre[2] < z0 + 1e-7:
                continue
            pockets += 1
            levels = depths(centre[2])
            out.append(f'(pocket {pockets}: floor at {levels[-1]:.3f})')
            distance, rings = r, 0
            while rings < 400:
                wires = offset_wires(face, -distance)
                if not wires:
                    break
                for wire in wires:
                    trace(wire, levels)
                rings += 1
                distance += step
            if not rings:
                out.append('(the tool does not fit this pocket: its narrowest place is under the tool diameter)')
                report.append(f'{label}: pocket {pockets} is narrower than the {opts["tool"]:g} mm tool, not cut')
                continue
            for a, b, ra, rb in medial_axis(face):   # the centre of the pocket, where the rings leave a cusp: the medial axis wherever the tool fits
                if min(ra, rb) >= r - 1e-9 and math.dist(a, b) > 1e-6:
                    segment(a, b, levels[-1:])
        section = _section_face(shape, z0 + 1e-6)
        if section is not None:
            wires = offset_wires(section, r)
            outer = max(wires, key=wire_length) if wires else None
            holes = _face_wires(section)[1:]
            cut_holes = [w for w in wires if w is not outer]
            for hole in holes:   # a hole the tool does not fit in leaves no offset wire inside it: say so, it is not cut
                points = wire_points(hole)
                hx, hy = sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points)
                spread = max(math.dist((hx, hy), p[:2]) for p in points)
                if not any(math.dist((hx, hy), q[:2]) <= spread for w in cut_holes for q in wire_points(w)[:1]):
                    out.append(f'(hole at X{fmt(X((hx, hy)))} Y{fmt(Y((hx, hy)))}: narrower than the tool, not cut)')
                    report.append(f'{label}: a hole at {fmt(X((hx, hy)))}, {fmt(Y((hx, hy)))} mm is narrower than the {opts["tool"]:g} mm tool, not cut')
            for wire in sorted(wires, key=lambda w: w is outer):   # the holes first, the outline last, so the part stays held while its holes are cut
                out.append('(outline)' if wire is outer else '(through hole)')
                trace(wire, depths(z0, opts['through']), int(opts['tabs']) if wire is outer else 0)
        shift += (x1 - x0) * 1000 + 2 * opts['tool'] + 10.0
    out += ['G0 Z5.000', 'M5', 'M9', *post['end'], '']
    from mtstudio.kernel.geometry_camsim import cycle_time
    rapid = float(opts.get('rapid') or 5000.0)
    time = cycle_time('\n'.join(out), rapid)
    at = next(i for i, line in enumerate(out) if line.startswith('G21'))
    out.insert(at, f'(cycle time about {time["total_s"] / 60:.1f} min: {time["cutting_s"] / 60:.1f} cutting, {time["rapid_s"] / 60:.1f} rapid at {rapid:g} mm/min)')
    if facts is not None:
        facts.update({'rpm': rpm, 'material': material, 'cycle_s': time['total_s']})
    return '\n'.join(out).encode('utf-8')


# ---------------------------------------------------------------- material data
FAMILY_DENSITY = {'metal': (1500, 22600), 'polymer': (800, 2300), 'plastic': (800, 2300), 'elastomer': (850, 2000), 'ceramic': (1500, 6500), 'glass': (2000, 6000),
                  'wood': (100, 1400), 'composite': (100, 2600), 'foam': (5, 800), 'natural': (100, 2000)}
SPECIFIC_STIFFNESS = {'metal': (8, 170), 'ceramic': (10, 200), 'glass': (20, 40), 'wood': (2, 40), 'composite': (1, 200)}   # E / density, MJ/kg (GPa per t/m3)


def material_check(library_root=None, material=None):
    """CSV: material, family, check, status, detail. Each material's values are checked against physics and its family, so a typing slip
    (kg/m3 in g/cm3, MPa in GPa) shows before it is used for a mass or a strength."""
    from mtstudio.kernel import materials
    rows = []
    catalog = materials.catalog(library_root)
    if material:
        if material not in catalog:
            raise ValueError(f'Unknown material: {material}')
        catalog = {material: catalog[material]}
    for name, row in sorted(catalog.items()):
        family = str(row.get('category') or 'custom').lower()
        density, youngs, yielding, ultimate, poisson = row.get('density'), row.get('youngs_gpa'), row.get('yield_mpa'), row.get('ultimate_mpa'), row.get('poisson')

        def add(check, status, detail):
            rows.append([name, family, check, status, detail])
        low, high = FAMILY_DENSITY.get(family, (1, 30000))
        add('density', 'ok' if low <= density <= high else 'warn', f'{density:g} kg/m3; a {family} is usually {low:g} to {high:g} kg/m3')
        if youngs is None or yielding is None:
            add('complete', 'warn', 'no ' + ' and no '.join(k for k, v in (("Young's modulus", youngs), ('yield strength', yielding)) if v is None) + ': deflection and strength checks cannot use it')
        else:
            add('complete', 'ok', "Young's modulus and yield strength are given")
        if youngs is not None:
            specific = youngs / (density / 1000)
            low_s, high_s = SPECIFIC_STIFFNESS.get(family, (0.0001, 1000))
            add('stiffness', 'ok' if youngs > 0 and low_s <= specific <= high_s else 'warn' if youngs > 0 else 'fail',
                f"E {youngs:g} GPa, {specific:.1f} MJ/kg for its weight; a {family} is usually {low_s:g} to {high_s:g}")
        if yielding is not None and ultimate is not None:
            add('strength', 'ok' if 0 < yielding <= ultimate * 1.001 else 'fail', f'yield {yielding:g} MPa, ultimate {ultimate:g} MPa: yield must not pass the ultimate strength')
        if yielding is not None and youngs:
            strain = yielding / (youngs * 1000)
            limit = 0.08 if family in ('metal', 'ceramic', 'glass', 'composite', 'wood') else 1.5
            add('yield strain', 'ok' if strain < limit else 'warn', f'yield / E = {strain * 100:.2f} % (more than {limit * 100:g} % for a {family} is unlikely: check MPa against GPa)')
        if poisson is not None:
            add('poisson', 'ok' if 0 < poisson < 0.5 else 'warn', f"Poisson's ratio {poisson:g} (0 to 0.5)")
    if not rows:
        raise ValueError('The materials library is empty')
    return _csv(rows, ['material', 'family', 'check', 'status', 'detail'])


# ---------------------------------------------------------------- design library
LIBRARY_LIMIT = 200 * 1024 * 1024
SKIP_PARTS = {'.git', '__pycache__', 'node_modules', 'output'}


def design_library(root, as_json=False):
    """A zip of the User Library as it is on disk (every project's classes, spec packs, documents and drawings; no Git history) and the library's
    materials.json of custom materials. Privately imported EduPack data (materials_imported.json) is left out: it may not be shared."""
    from pathlib import Path
    root = Path(root)
    user = root / 'User Library'
    if not user.is_dir():
        raise ValueError('There is no User Library to export yet')
    files, total = [], 0
    for path in sorted(user.rglob('*')) + [root / 'materials.json']:
        relative = path.relative_to(root)
        if not path.is_file() or SKIP_PARTS.intersection(relative.parts) or path.name == 'materials_imported.json':
            continue
        total += path.stat().st_size
        if total > LIBRARY_LIMIT:
            raise ValueError('The User Library is over 200 MB: export a project from Versions instead')
        files.append((relative.as_posix(), path))
    if as_json:
        entries = []
        for name, path in files:
            data = path.read_bytes()
            try:
                content, encoding = data.decode('utf-8'), 'utf-8'
            except UnicodeDecodeError:
                content, encoding = base64.b64encode(data).decode('ascii'), 'base64'
            entries.append({'path': name, 'encoding': encoding, 'content': content})
        return json.dumps({'version': 1, 'files': entries}, ensure_ascii=False).encode('utf-8')
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as package:
        for name, path in files:
            package.write(path, name)
        package.writestr('README.txt', 'LOOM design library: unzip into model_library (User Library and materials.json) of another LOOM.\n')
    return out.getvalue()


# ---------------------------------------------------------------- export_model's entry
def export(fmt, root, meshes, name, query):
    """(bytes, filename, content type, skipped) of a P6 format; meshes is None for the formats that need no model."""
    content_type, suffix = FORMATS[fmt]
    opts = options(query)
    if fmt == 'materialcheck':
        return material_check(root, (query or {}).get('material')), SUFFIX[fmt] + suffix, content_type, []
    if fmt in ('designlibrary', 'designlibraryjson'):
        return design_library(root, as_json=fmt == 'designlibraryjson'), 'design_library' + suffix, content_type, []
    if fmt == '3mf':
        data, skipped = export_3mf(meshes)
        return data, name + suffix, content_type, skipped
    if fmt in ('camgcode', 'camsim', 'camsetup'):
        report, layout, facts = [], [], {}
        data = cam_gcode(meshes, opts, report, layout, facts)
        if fmt == 'camsim':      # the stock cut along the program, checked against the parts (Production audit PRD-018)
            from mtstudio.kernel.geometry_camsim import camsim_svg
            data, _ = camsim_svg(data.decode('utf-8'), opts['tool'], layout, opts['rapid'])
        elif fmt == 'camsetup':
            from mtstudio.kernel.geometry_camsim import camsetup_csv
            data = camsetup_csv(data.decode('utf-8'), opts, layout, facts['rpm'], facts['material'], opts['rapid'])
        return data, name + SUFFIX[fmt] + suffix, content_type, report
    data = {'radiuscheck': radius_check, 'kerfdxf': kerf_dxf}[fmt](meshes, opts)
    return data, name + SUFFIX[fmt] + suffix, content_type, []
