"""Interchange and reporting for evaluated models: STEP, STL and a bill of materials.

Exports rebuild exact Open CASCADE shapes from each solid's build spec, so STEP
files carry real B-rep geometry, not preview triangles. Meshes that carry no
spec (for example lofted surfaces) are reported as skipped, never silently lost.
"""
from mtstudio.kernel.occ_compat import bbox_limits
from mtstudio.kernel.kernel_options import triangulate
import csv
import io
import math
import os
import re
import tempfile

FORMATS = {'step': ('model/step', '.step'), 'iges': ('model/iges', '.igs'), 'glb': ('model/gltf-binary', '.glb'), 'geocheck': ('text/csv; charset=utf-8', '.csv'), 'holetable': ('text/csv; charset=utf-8', '.csv'), 'holecheck': ('text/csv; charset=utf-8', '.csv'), 'holegcode': ('text/plain; charset=utf-8', '.nc'), 'holeexcellon': ('application/zip', '.zip'), 'holetools': ('text/csv; charset=utf-8', '.csv'), 'drillchart': ('text/csv; charset=utf-8', '.csv'), 'kbl': ('application/xml', '.kbl'), 'shopcheck': ('text/csv; charset=utf-8', '.csv'), 'moldcheck': ('text/csv; charset=utf-8', '.csv'), 'weldcheck': ('text/csv; charset=utf-8', '.csv'), 'vec': ('application/xml', '.vec'), 'stl': ('model/stl', '.stl'), 'bom': ('text/csv; charset=utf-8', '.csv'),
           'svg': ('image/svg+xml', '.svg'), 'pdf': ('application/pdf', '.pdf'),'dxf': ('image/vnd.dxf', '.dxf'), 'bends': ('text/csv; charset=utf-8', '.csv'), 'sheetlist': ('text/csv; charset=utf-8', '.csv'), 'cutlist': ('text/csv; charset=utf-8', '.csv'), 'cutlistparts': ('text/csv; charset=utf-8', '.csv'), 'weldpoints': ('text/csv; charset=utf-8', '.csv'), 'weldtable': ('text/csv; charset=utf-8', '.csv'), 'cutplan': ('text/csv; charset=utf-8', '.csv'), 'sheetcheck': ('text/csv; charset=utf-8', '.csv'), 'fabdrawing': ('image/svg+xml', '.svg'), 'cost': ('text/csv; charset=utf-8', '.csv'), 'tubebends': ('text/csv; charset=utf-8', '.csv'), 'nest': ('image/svg+xml', '.svg'), 'nestcsv': ('text/csv; charset=utf-8', '.csv'), 'threadtable': ('text/csv; charset=utf-8', '.csv'), 'fastenercheck': ('text/csv; charset=utf-8', '.csv'), 'strengthcheck': ('text/csv; charset=utf-8', '.csv'), 'decals': ('text/csv; charset=utf-8', '.csv'), 'routecheck': ('text/csv; charset=utf-8', '.csv'), 'linelist': ('text/csv; charset=utf-8', '.csv'), 'wirelist': ('text/csv; charset=utf-8', '.csv'), 'harnessbill': ('text/csv; charset=utf-8', '.csv'), 'nailboard': ('image/svg+xml', '.svg'), 'pcf': ('text/plain; charset=utf-8', '.pcf'), 'analysis': ('application/json', '.json'), 'sketchdxf': ('image/vnd.dxf', '.dxf'), 'stability': ('application/json', '.json')}


from mtstudio.kernel.geometry_make_exports import FORMATS as _P6_FORMATS   # 3MF, kerf DXF, milling G-code, radius and material checks, design library
FORMATS.update(_P6_FORMATS)
FORMATS.update({'vrml': ('model/vrml', '.wrl'), 'brep': ('application/octet-stream', '.brep'), 'xbf': ('application/octet-stream', '.xbf')})   # P2: VRML, BREP, native XCAF document
# P12: binary and fine STL (the plain STL stays ASCII at the normal detail), the bill of materials as JSON
FORMATS.update({'stlbinary': ('model/stl', '.stl'), 'stlfine': ('model/stl', '.stl'), 'bomjson': ('application/json', '.json'), 'bomitems': ('application/json', '.json')})
FORMATS.update({'plytable': ('text/csv', '.csv'), 'plyshear': ('text/csv', '.csv'), 'harnesssheet': ('image/svg+xml', '.svg'), 'harnesspdf': ('application/pdf', '.pdf')})      # the harness board as a drawing sheet (kernel/harness_sheet.py)
FORMATS.update({'spoollist': ('text/csv; charset=utf-8', '.csv'), 'supportlist': ('text/csv; charset=utf-8', '.csv'), 'linecompare': ('text/csv; charset=utf-8', '.csv'), 'isometric': ('image/svg+xml', '.svg')})      # piping (geometry_pipe_outputs, geometry_pipe_iso)
FORMATS.update({'stlbodies': ('application/zip', '_stl.zip')})      # P15: one STL per body, in a zip
FORMATS.update({'pack': ('application/zip', '_pack.zip')})      # every file the model reads, in one zip (studio/model_files.py)
P15_DXF = {'dxfnotes': ('image/vnd.dxf', '.dxf'), 'dxfsingle': ('image/vnd.dxf', '.dxf'), 'dxfarcs': ('image/vnd.dxf', '.dxf'), 'dxfparts': ('application/zip', '.zip')}
FORMATS.update({'checkmarks': ('application/json', '.json')})      # a check's faces and places for the 3D view (geometry_checkmarks)
FORMATS.update({'workorders': ('text/csv; charset=utf-8', '.csv'), 'traveller': ('text/html; charset=utf-8', '.html')})      # work orders and their traveller (geometry_route)
FORMATS.update({'build': ('text/csv; charset=utf-8', '.csv')})      # the product table of Production > Build (geometry_build)
FORMATS.update({'steps': ('text/csv; charset=utf-8', '.csv')})      # the work steps, with their tools (geometry_steps)
FORMATS.update({'buy': ('text/csv; charset=utf-8', '.csv'), 'nestbest': ('image/svg+xml', '.svg')})      # what to buy, and the nest on the sheets it names (geometry_buy)
FORMATS.update({'route': ('text/csv; charset=utf-8', '.csv'), 'lca': ('text/csv; charset=utf-8', '.csv'), 'packaging': ('application/json', '.json'),
                'decalsheet': ('image/svg+xml', '.svg')})      # Production audit 2026-12-18: route (PRD-043), material footprint (036), container figures (032), artwork at print size (038)
FORMATS.update(P15_DXF)      # P15: flat-pattern DXF options (bend notes, one layer, splines as arcs, one file per part)
STL_DETAIL = {'normal': (0.0005, 0.2), 'fine': (0.0001, 0.1)}      # (deflection m, angle rad) of the triangles


def evaluated_meshes(root, source_path, source=None):
    """The meshes of a model: its saved file, or with `source` the text on screen (the draft that is not saved yet)."""
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    result = evaluate_library_workspace(root, {'source_path': source_path, **({'source': source} if source is not None else {})})
    return result.get('wireframe', {}).get('meshes', []), result.get('warnings', [])


def _shapes(meshes):
    from mtstudio.kernel.geometry_kernel import shape_of
    shapes, skipped = [], []
    for mesh in meshes:
        try:
            if 'build' not in mesh and isinstance(mesh.get('surface_spec'), dict):     # a surface of the Surface tab: rebuilt from its recipe
                from mtstudio.kernel.geometry_surface_recipes import surface_shape
                shapes.append((mesh, surface_shape(mesh)))
                continue
            shapes.append((mesh, shape_of(mesh)))
        except (ValueError, KeyError):
            skipped.append(mesh.get('label') or mesh.get('id') or 'unnamed')
    return shapes, skipped


def _compound(shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for _, shape in shapes:
        builder.Add(compound, shape)
    return compound


def _through_file(suffix, write):
    handle, path = tempfile.mkstemp(suffix=suffix)
    os.close(handle)
    try:
        write(path)
        with open(path, 'rb') as stream:
            return stream.read()
    finally:
        os.unlink(path)


def _toleranced(root, source_path):
    """The sizes of the file that have a tolerance, each with the part built a little larger in it (audit DM-156), and what to say about them."""
    from pathlib import Path
    from mtstudio.studio.size_tolerances import for_drawing
    file = Path(root) / source_path
    return for_drawing(root, source_path, file.read_text(encoding='utf-8-sig')) if file.is_file() else ([], [])


def _rounds_held(root, source_path, meshes):
    """Put the tolerances of round faces on the meshes, for the STEP file (audit DM-095); returns what could not be carried: a STEP file of ours holds sizes of round faces only."""
    from mtstudio.kernel.drawing_features import extract
    from mtstudio.kernel.drawing_tolerances import mark, rounds
    sizes, said = _toleranced(root, source_path)
    if not sizes:
        return []
    try:
        found = extract(list(meshes))
        left = [row['name'] for row in sizes if not row['meshes'] or not mark(found, extract(list(row['meshes'])), row)]
    except (ValueError, KeyError, RuntimeError):
        return ['The tolerances of the model could not be read for the STEP file. They are not in it.']
    held = rounds(found)
    for mesh in meshes:
        mesh['toleranced_rounds'] = held
    left += [row['name'] for row in sizes if row['name'] not in left and len(sizes) > len(held) and not any(abs(row['size_m'] / times - item['radius']) < 1e-8 for item in held for times in (1, 2))]
    return [*said, *([f'The STEP file has no tolerance for {", ".join(left)}: it carries those of round faces only. They are on the drawing.'] if left else [])]


def step_header(root, source_path, name):
    """What the model's file says about itself, for the STEP header: author, organization and description (Design Properties)."""
    from pathlib import Path
    from mtstudio.studio.studio_document import document_properties
    try:
        properties = document_properties((Path(root) / source_path).read_text(encoding='utf-8-sig'))['properties']
    except (OSError, ValueError):
        properties = {}
    return {'name': name, **{key: properties[key] for key in ('author', 'organization', 'description') if properties.get(key)}}


def _stamp_header(step_writer, header):
    """Write the author, organization and description into FILE_NAME and FILE_DESCRIPTION of a STEP writer that has transferred. What the model
    does not say stays empty: Open CASCADE's own words there ('Author', 'Open CASCADE') read as if somebody had said them."""
    header = header or {}
    from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
    from OCP.TCollection import TCollection_HAsciiString
    maker = APIHeaderSection_MakeHeader(step_writer.Model(False))
    text = lambda value: TCollection_HAsciiString(' '.join(str(value).split()))   # STEP strings are one line
    if header.get('name'):
        maker.SetName(text(header['name']))
    maker.SetAuthorValue(1, text(header.get('author') or ''))
    maker.SetOrganizationValue(1, text(header.get('organization') or ''))
    maker.SetOriginatingSystem(text('LOOM'))
    if header.get('description'):
        maker.SetDescriptionValue(1, text(header['description']))


def _number_products(step_writer, ids):
    """Give each product of a STEP writer that has transferred its part number as id and its description: Open CASCADE writes the name as both."""
    from OCP.StepBasic import StepBasic_Product
    from OCP.TCollection import TCollection_HAsciiString
    model = step_writer.Model(False)
    for index in range(1, model.NbEntities() + 1) if ids else ():
        entity = model.Value(index)
        if isinstance(entity, StepBasic_Product):
            number, description = ids.get(entity.Name().ToCString(), ('', ''))
            if number:
                entity.SetId(TCollection_HAsciiString(number))
            if description:
                entity.SetDescription(TCollection_HAsciiString(description))


_UNIT_LOCK = __import__('threading').RLock()


class step_units:
    """Open CASCADE converts between its internal length unit and the file's. The model is in metres, so while a STEP file is read or written the
    internal unit is metres (`xstep.cascade.unit`) and, on writing, the file says millimetres (`write.step.unit`): a file from LOOM then
    reads true in any other CAD program (before, it carried metre numbers under a millimetre label, 1000 times too small elsewhere).
    Both settings are global, so they are held under a lock and put back to Open CASCADE's own millimetre default afterwards."""

    def __init__(self, write=None):
        self.write = write

    def __enter__(self):
        from OCP.Interface import Interface_Static
        _UNIT_LOCK.acquire()
        Interface_Static.SetCVal_s('xstep.cascade.unit', 'M')
        if self.write:
            Interface_Static.SetCVal_s('write.step.unit', self.write)
        return self

    def __exit__(self, *exc):
        from OCP.Interface import Interface_Static
        Interface_Static.SetCVal_s('xstep.cascade.unit', 'MM')
        Interface_Static.SetCVal_s('write.step.unit', 'MM')
        _UNIT_LOCK.release()


def export_step_assembly(shapes, title, header=None, root=None):
    """STEP with the product structure of the model (exchange_structure: its levels, parts named after their part files, a part used twice
    written once), material colours and notes. `root`: the library the model is in, which says what is a part and what is an assembly."""
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPCAFControl import STEPCAFControl_Writer
    from OCP.STEPControl import STEPControl_AsIs
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDocStd import TDocStd_Document
    from OCP.XCAFApp import XCAFApp_Application
    from mtstudio.kernel.exchange_structure import product_ids, product_tree, write_tree
    document = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
    XCAFApp_Application.GetApplication_s().InitDocument(document)
    tree = product_tree(shapes, title, root)
    write_tree(document.Main(), tree)
    writer = STEPCAFControl_Writer()
    from OCP.Interface import Interface_Static
    Interface_Static.SetCVal_s('write.step.schema', 'AP242DIS')     # registered once a writer exists; AP242 carries the semantic PMI
    writer.SetColorMode(True)
    writer.SetNameMode(True)
    for mode in ('SetLayerMode', 'SetMaterialMode', 'SetMetadataMode', 'SetDimTolMode', 'SetPropsMode'):
        if hasattr(writer, mode):
            getattr(writer, mode)(True)
    with step_units('MM'):
        if not writer.Transfer(document, STEPControl_AsIs):
            raise ValueError('STEP assembly translation failed')
        _number_products(writer.ChangeWriter(), product_ids(tree))
        _stamp_header(writer.ChangeWriter(), header)

        def write(path):
            if writer.Write(path) != IFSelect_RetDone:
                raise ValueError('STEP file could not be written')
        return _through_file('.step', write)


def export_step(shapes, header=None):
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
    writer = STEPControl_Writer()      # created first: Open CASCADE registers the unit settings with the first writer
    with step_units('MM'):
        if writer.Transfer(_compound(shapes), STEPControl_AsIs) != IFSelect_RetDone:
            raise ValueError('STEP translation failed')
        _stamp_header(writer, header)

        def write(path):
            if writer.Write(path) != IFSelect_RetDone:
                raise ValueError('STEP file could not be written')
        return _through_file('.step', write)


def lay_point(options):
    """The point (metres) of `lay` in the export options ("x,y,z"): the face nearest it is laid on the print bed. None: as modelled."""
    text = str((options or {}).get('lay') or '').strip()
    if not text:
        return None
    try:
        point = [float(c) for c in text.replace(';', ',').split(',')]
    except ValueError:
        raise ValueError('lay must be a point x,y,z in metres')
    if len(point) != 3:
        raise ValueError('lay must be a point x,y,z in metres')
    return point


def laid_on_face(shape, point):
    """`shape` turned so the face nearest `point` lies face down on the XY plane (its outward normal along -Z), its lowest point at Z = 0 and
    centred over the origin: a part ready for the print bed. A curved face is laid on the plane touching it at the point nearest `point`."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_construct import surface_point
    from mtstudio.kernel.kernel_options import moved_shape
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.geometry_surface_recipes import nearest
    face = nearest(faces(shape), point)
    _, normal = surface_point(face, list(point))
    n = gp_Vec(*normal).Normalized()
    down = gp_Vec(0, 0, -1)
    turn = gp_Trsf()
    if n.IsOpposite(down, 1e-9):
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), math.pi)
    elif not n.IsParallel(down, 1e-9):
        axis = n.Crossed(down)
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(axis)), n.Angle(down))
    turned = moved_shape(shape, turn)
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(turned, box, False, False)
    low = bbox_limits(box)
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(-(low[0] + low[3]) / 2, -(low[1] + low[4]) / 2, -low[2]))
    return moved_shape(turned, shift)


def stl_unit(options):
    """The unit an STL download is written in: millimetres unless asked (`unit` m, cm, in or ft). An STL has no unit field, and slicers and
    other CAD programs read its numbers as millimetres; LOOM's own model is in metres, so a 50 mm part used to arrive 0.05 mm long."""
    from mtstudio.language.mt_lexicon import LENGTH_UNITS
    unit = str((options or {}).get('unit') or 'mm').strip().lower()
    if unit not in LENGTH_UNITS:
        raise ValueError(f'unit must be one of {", ".join(LENGTH_UNITS)}')
    return unit


def export_stl(shapes, binary=False, detail='normal', lay=None, unit='m'):
    """STL of the solids: ASCII (the default, as before) or binary, at the normal or a fine triangle detail. `lay`: a point on the face to
    print on (see laid_on_face); the whole model is turned with it. `unit`: what the numbers in the file are (the model's own metres unless
    asked; export_model asks for stl_unit, millimetres by default)."""
    from OCP.StlAPI import StlAPI_Writer
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from mtstudio.language.mt_lexicon import LENGTH_UNITS
    compound = _compound(shapes)
    if lay is not None:
        compound = BRepBuilderAPI_Copy(laid_on_face(compound, lay), True, False).Shape()
    deflection, angle = STL_DETAIL[detail]
    scale = 1.0 / LENGTH_UNITS[unit]
    if scale != 1.0:      # scaled before meshing, so the triangles are as fine as at model size
        from OCP.gp import gp_Pnt, gp_Trsf
        from mtstudio.kernel.kernel_options import moved_shape
        move = gp_Trsf()
        move.SetScale(gp_Pnt(0, 0, 0), scale)
        compound = BRepBuilderAPI_Copy(moved_shape(compound, move), True, False).Shape()
        deflection *= scale
    triangulate(compound, deflection, angle)

    def write(path):
        writer = StlAPI_Writer()
        writer.ASCIIMode = not binary
        if not writer.Write(compound, path):
            raise ValueError('STL file could not be written')
    return _through_file('.stl', write)


def export_stl_bodies(parts, lay=None, unit='m'):
    """A zip of one binary STL per body (parts: [(mesh, shape)]), each named after its body, for a slicer that wants one object per file.
    `lay`: a point on the face of each body to print it on (the face of that body nearest the point)."""
    import re
    import zipfile
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    out, used = io.BytesIO(), {}
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
        for index, (mesh, shape) in enumerate(parts):
            base = re.sub(r'[^\w.-]+', '_', str(mesh.get('label') or mesh.get('id') or f'body{index + 1}')).strip('_') or f'body{index + 1}'
            used[base] = used.get(base, 0) + 1
            name = base if used[base] == 1 else f'{base}_{used[base]}'
            body = BRepBuilderAPI_Copy(laid_on_face(shape, lay) if lay is not None else shape, True, False).Shape()
            archive.writestr(f'{name}.stl', export_stl([(mesh, body)], binary=True, unit=unit))
    return out.getvalue()


def bom_options(options):
    """levels, groupby and columns of the bill of materials from the export options (see bill_of_materials). columns is a comma list."""
    options = options or {}
    columns = [name.strip() for name in str(options.get('columns') or '').split(',') if name.strip()]
    return {'levels': str(options.get('levels') or 'parts').lower(), 'groupby': str(options.get('groupby') or 'part').lower(), **({'columns': columns} if columns else {})}


def with_part_files(meshes, root):
    """The meshes, each that comes from a part file marked with that file (part_file) and which of the part's forms it is (part_config), so the bill
    of materials counts a part over the whole assembly: in every sub-assembly, whatever output it came out of (audit AS-023; gap audit AS-153).

    The file is read from the body's own call chain: the outermost part file inside the innermost assembly, so a part that uses a helper file is one
    part. Bodies of one file are the same form when volume and shape agree (the spread of their points, the same for a turned or moved copy) and they
    are not each other's mirror image: two legs of one file and two heights are two lines."""
    from mtstudio.kernel.mesh_origin import Roles, part_link
    roles, forms, marked = Roles(root), {}, []
    for mesh in meshes:
        part = str((part_link(mesh, roles) or {}).get('source_path') or '')
        if not part:
            marked.append(mesh)
            continue
        shape, known = _form_of(mesh), forms.setdefault(part, [])
        form = next((number for number, other in enumerate(known) if _same_form(shape, other)), None)
        if form is None:
            form = len(known)
            known.append(shape)
        marked.append({**mesh, 'part_file': part.removesuffix('.mt').replace('/', '.'), 'part_config': 'opposite hand' * shape[2] + str(form)})
    return marked


def _form_of(mesh):
    """(volume, area and number of faces, spread of its surface in its three main directions, smallest first, whether it is a mirror image) of a body.
    The spread is of the surface, not of the mesh's points: a round part is meshed finer once it is moved, so its points spread otherwise."""
    import numpy
    spread = ()
    points = numpy.asarray(mesh.get('vertices') if mesh.get('vertices') is not None else [], dtype=float).reshape(-1, 3)
    triangles = numpy.asarray(mesh.get('triangles') if mesh.get('triangles') is not None else [], dtype=int).reshape(-1, 3)
    if len(points) >= 4 and len(triangles):
        corners = points[triangles]
        area = numpy.linalg.norm(numpy.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / 2
        whole = area.sum() or 1.0
        corners = corners - (area[:, None] * corners.mean(axis=1)).sum(axis=0) / whole
        total = corners.sum(axis=1)
        second = (numpy.einsum('t,tci,tcj->ij', area, corners, corners) + numpy.einsum('t,ti,tj->ij', area, total, total)) / (12 * whole)
        spread = tuple(float(value) for value in numpy.sqrt(numpy.abs(numpy.linalg.eigvalsh(second))))
    spec, mirrored = mesh.get('build'), False
    while isinstance(spec, dict) and spec.get('op') == 'transform':
        mirrored ^= spec.get('kind') == 'mirror'
        spec = spec.get('base')
    return (float(mesh.get('volume') or 0.0), float(mesh.get('area') or 0.0), float(mesh.get('face_count') or 0)), spread, mirrored


def _same_form(a, b, tolerance=1e-5):
    near = lambda x, y, tolerance=tolerance: abs(x - y) <= tolerance * max(abs(x), abs(y), 1e-12)
    return a[2] == b[2] and all(near(x, y) for x, y in zip(a[0], b[0])) and len(a[1]) == len(b[1]) and all(near(x, y, 3e-3) or abs(x - y) < 1e-7 for x, y in zip(a[1], b[1]))


def bill_of_materials_json(meshes, density=None, levels='parts', groupby='part', columns=None):
    """The bill of materials as JSON: {'items': [one object per CSV row, numbers as numbers], 'total': {...}, 'notes': [...]}."""
    import json
    rows = list(csv.reader(io.StringIO(bill_of_materials(meshes, density, levels, groupby, columns).decode('utf-8'))))
    header, items, total, notes = rows[0], [], {}, []

    def value(text):
        try:
            return int(text) if text.isdigit() else float(text) if text not in ('', 'nan') else None
        except ValueError:
            return text
    for row in rows[1:]:
        if row and row[0].startswith('#'):
            notes.append(row[0].lstrip('# '))
        elif row and row[0] == 'TOTAL':
            total = {key: value(cell) for key, cell in zip(header, row) if cell and key != 'item'}
        elif row:
            items.append({key: (value(cell) if key not in ('group', 'kind', 'material', 'part_number', 'description', 'properties') else cell)
                          for key, cell in zip(header, row)})
    return json.dumps({'items': items, 'total': total, 'notes': notes}, indent=1).encode('utf-8')


def export_iges(shapes):
    """IGES, for the older systems that still exchange surfaces and solids that way."""
    from OCP.IGESControl import IGESControl_Controller, IGESControl_Writer
    IGESControl_Controller.Init_s()
    writer = IGESControl_Writer('MM', 0)       # the file says millimetres, so the metre model is written 1000 times larger (as the STEP file is)
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Pnt, gp_Trsf
    millimetres = gp_Trsf()
    millimetres.SetScale(gp_Pnt(0, 0, 0), 1000.0)
    if not writer.AddShape(BRepBuilderAPI_Transform(_compound(shapes), millimetres, True).Shape()):
        raise ValueError('IGES translation failed')
    writer.ComputeModel()

    def write(path):
        if not writer.Write(path):
            raise ValueError('IGES file could not be written')
    return _through_file('.igs', write)


def _string_map():
    try:
        from OCP.collections import IndexedDataMap_TCollection_AsciiString_TCollection_AsciiString   # 8.0
        return IndexedDataMap_TCollection_AsciiString_TCollection_AsciiString()
    except ImportError:
        from OCP.TColStd import TColStd_IndexedDataMapOfStringString
        return TColStd_IndexedDataMapOfStringString()


def _gltf_material(mesh):
    """(name, base colour rgb, metallic, roughness) of a part for glTF: the colour the 3D view shows, metal for a metal material."""
    from mtstudio.kernel import materials
    name = mesh.get('material') or ''
    row = {}
    if name:
        try:
            row = materials.get(name) or {}
        except Exception:      # an unknown material keeps the part's own colour
            row = {}
    colour = mesh.get('color') or row.get('color')
    if not colour:
        return None
    metal = row.get('category') == 'metal'
    return (name or str(colour)), materials.rgb(colour), (1.0 if metal else 0.0), (0.35 if metal else 0.6)


def gltf_document(shapes, title='model'):
    """An XDE document for glTF: one named part per solid with its colour and a PBR material (metallic for metals), grouped as STEP is."""
    from OCP.Quantity import Quantity_Color, Quantity_ColorRGBA, Quantity_TOC_RGB
    from OCP.TCollection import TCollection_AsciiString, TCollection_ExtendedString
    from OCP.TDataStd import TDataStd_Name
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopLoc import TopLoc_Location
    from OCP.XCAFApp import XCAFApp_Application
    from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_DocumentTool, XCAFDoc_VisMaterial, XCAFDoc_VisMaterialPBR
    document = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
    XCAFApp_Application.GetApplication_s().InitDocument(document)
    shape_tool = XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    color_tool = XCAFDoc_DocumentTool.ColorTool_s(document.Main())
    material_tool = XCAFDoc_DocumentTool.VisMaterialTool_s(document.Main())
    made = {}

    def named(label, text):
        TDataStd_Name.Set_s(label, TCollection_ExtendedString(text, True))

    def material_label(name, rgb, metallic, roughness):
        if name not in made:
            pbr = XCAFDoc_VisMaterialPBR()
            pbr.BaseColor = Quantity_ColorRGBA(Quantity_Color(*rgb, Quantity_TOC_RGB), 1.0)
            pbr.Metallic, pbr.Roughness, pbr.IsDefined = metallic, roughness, True
            material = XCAFDoc_VisMaterial()
            material.SetPbrMaterial(pbr)
            made[name] = material_tool.AddMaterial(material, TCollection_AsciiString(name))
        return made[name]
    root = shape_tool.NewShape()
    named(root, title)
    groups = {}
    for mesh, shape in shapes:
        group = str(mesh.get('output_port', 'parts')).split('[')[0] or 'parts'
        if group not in groups:
            groups[group] = shape_tool.NewShape()
            named(groups[group], group)
            shape_tool.AddComponent(root, groups[group], TopLoc_Location())
        part = shape_tool.AddShape(shape.Located(TopLoc_Location()), False)      # the part as drawn; where it stands goes on its component
        named(part, mesh.get('label') or 'part')
        look = _gltf_material(mesh)
        if look:
            name, rgb, metallic, roughness = look
            color_tool.SetColor(part, Quantity_Color(*rgb, Quantity_TOC_RGB), XCAFDoc_ColorGen)
            color_tool.SetColor(part, Quantity_Color(*rgb, Quantity_TOC_RGB), XCAFDoc_ColorSurf)
            material_tool.SetShapeMaterial(part, material_label(name, rgb, metallic, roughness))
        shape_tool.AddComponent(groups[group], part, shape.Location())      # a placed copy (a table's leg) kept its place only here (audit EXC-018)
    shape_tool.UpdateAssemblies()
    return document


def export_glb(shapes, title='model'):
    """glTF 2.0 in one binary file (.glb), the format the web and game tools read; the mesh is made as for STL. Each part keeps its name,
    its group and its colour as a PBR material (metallic for metals), so a viewer shows the model as the 3D view does."""
    from OCP.RWGltf import RWGltf_CafWriter
    from OCP.TCollection import TCollection_AsciiString, TCollection_ExtendedString
    from OCP.TDocStd import TDocStd_Document
    from OCP.XCAFApp import XCAFApp_Application
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    from OCP.Message import Message_ProgressRange
    for _, shape in shapes:
        triangulate(shape, 0.0005, 0.2)
    try:
        document = gltf_document(shapes, title)
    except Exception:          # an XDE failure must not block the export: geometry only, as before
        compound = _compound(shapes)
        document = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
        XCAFApp_Application.GetApplication_s().InitDocument(document)
        XCAFDoc_DocumentTool.ShapeTool_s(document.Main()).AddShape(compound, False)

    def write(path):
        from OCP.RWMesh import RWMesh_NameFormat_ProductOrInstance
        writer = RWGltf_CafWriter(TCollection_AsciiString(path), True)
        writer.SetNodeNameFormat(RWMesh_NameFormat_ProductOrInstance)    # nodes named after the parts, not after document labels
        writer.SetMeshNameFormat(RWMesh_NameFormat_ProductOrInstance)
        from OCP.RWMesh import RWMesh_CoordinateSystem
        convert = writer.ChangeCoordinateSystemConverter()      # glTF is Y-up by its own rules: written Z-up, every viewer laid the model on its back (EXC-019)
        convert.SetInputLengthUnit(1.0)
        convert.SetInputCoordinateSystem(RWMesh_CoordinateSystem.RWMesh_CoordinateSystem_Zup)
        convert.SetOutputLengthUnit(1.0)
        convert.SetOutputCoordinateSystem(RWMesh_CoordinateSystem.RWMesh_CoordinateSystem_glTF)
        if not writer.Perform(document, _string_map(), Message_ProgressRange()):
            raise ValueError('glTF file could not be written')
    return _through_file('.glb', write)


def sketch_dxf(root, source_path, module):
    """(bytes, filename, content type, skipped, warnings) of one sketch module's curves as an ASCII DXF in millimetres, in the sketch plane's
    own axes (the model's X and Y for a sketch on XY). Each curve is written as line segments through its drawn points."""
    import re
    from pathlib import Path
    from mtstudio.kernel.geometry_sheet import _Dxf
    from mtstudio.studio.studio_pick_words import probe_source
    from mtstudio.studio.studio_source_editing import authored_workspace
    if not module or not re.fullmatch(r'[A-Za-z_]\w*', str(module)):
        raise ValueError('Export DXF of a sketch needs the sketch module name')
    source = (Path(root) / source_path).read_text(encoding='utf-8-sig')
    probe = probe_source(source, f'{module}.path')     # the sketch's outline as a curve: the model's outputs swapped for it
    if probe is None:
        raise ValueError('The model has no output to read the sketch from')
    result = authored_workspace(Path(root), source_path, probe.replace('output Solid probe', 'output Curve probe', 1))
    problem = result.get('compilation_error') or result.get('evaluation_error')
    curves = (result.get('wireframe') or {}).get('curves', [])
    if problem or not curves:
        raise ValueError(f'{module} has no outline to export' + (f' ({str(problem)[:160]})' if problem else ' (is it a sketch?)'))
    if not curves:
        raise ValueError(f'{module} has no curves to export (is it a sketch?)')
    u, v, origin = _plane_axes([p for row in curves for p in row.get('points') or []])
    dxf = _Dxf()
    for row in curves:
        flat = [tuple(sum((p[k] - origin[k]) * axis[k] for k in range(3)) for axis in (u, v)) for p in row.get('points') or []]
        for a, b in zip(flat, flat[1:]):
            dxf.line('CUT', (a[0] * 1000, a[1] * 1000), (b[0] * 1000, b[1] * 1000))
    name = os.path.splitext(os.path.basename(source_path))[0]
    return dxf.bytes(), f'{name}_{module}.dxf', 'image/vnd.dxf', [], result.get('warnings', [])


def _plane_axes(points):
    """(u, v, origin): two unit axes of the plane the points lie in, or the model's X and Y (origin 0) for points on a plane parallel to XY
    or not planar at all, so a drawing of a sketch on XY lines up with the model."""
    import numpy
    data = numpy.array(points, dtype=float).reshape(-1, 3)
    if len(data) >= 3:
        origin = data.mean(axis=0)
        _, values, axes = numpy.linalg.svd(data - origin)
        normal = axes[2]
        if values[-1] <= 1e-6 * max(values[0], 1e-12) and abs(normal[2]) < 0.999:
            return tuple(axes[0]), tuple(axes[1]), tuple(origin)
    return (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 0.0)


def part_columns(mesh):
    """(part number, description, other properties as text) of a part, from the properties SetProperty and the weldment, sheet and hardware modules attach."""
    properties = dict(mesh.get('properties') or {})
    number = properties.pop('Part number', '') or properties.get('Stock', '')
    name = properties.pop('Name', '')
    description = properties.pop('Description', '') or name      # a part named with SetProperty Name (a weldment's "Seat tube") is listed by it
    properties.pop('Standard', None)
    if properties.get('End cuts'):      # the same bar whichever end comes first (audit TR-023): one line, not two
        from mtstudio.kernel.geometry_frame import plain_ends
        properties['End cuts'] = plain_ends(properties['End cuts'])
    return number, description, '; '.join(f'{key}={value}' for key, value in sorted(properties.items()))


BOM_GROUPBY = ('part', 'material', 'none')
BOM_LEVELS = ('parts', 'top', 'indented')


def without_flats(meshes):
    """The bodies that are parts: a flat pattern is the same part as the folded one, so it is no line of its own, here or on a drawing.
    A model of flat patterns alone keeps them."""
    parts = [mesh for mesh in meshes if not (isinstance(mesh.get('sheet'), dict) and mesh['sheet'].get('flat'))]
    return parts or list(meshes)


def bom_groups(meshes, density=None, groupby='part', listed=True):
    """The bill of materials' lines in order: [(key, row)], where row has quantity, volume, size, density and `parts`, the indices of the meshes in the line.
    Identical parts (same kind, volume, extents, material and part properties) share a line; the drawing's balloons use the same numbering.
    Components marked Reference only or Not in parts list are left out (listed False keeps them).
    groupby material puts every part of one material on one line (volume and mass summed, quantity counted); none gives every body its own line."""
    if groupby not in BOM_GROUPBY:
        raise ValueError('groupby must be one of: ' + ', '.join(BOM_GROUPBY))
    from mtstudio.kernel import geometry_harness_bom as harness_bom
    from mtstudio.kernel.one_line_items import one_line_groups
    left_out = lambda mesh: listed and (mesh.get('reference_only') or mesh.get('not_in_parts_list'))
    groups, whole = one_line_groups(meshes, density, left_out) if groupby == 'part' else ({}, ())      # a component marked One line in parts list (TR-146)
    for index, mesh in enumerate(meshes):
        if index in whole:
            continue
        if listed and (mesh.get('reference_only') or mesh.get('not_in_parts_list')):
            continue                     # shown only, or a tool: its component says so (studio/component_marks.py)
        if groupby != 'none' and 'Weld size' in (mesh.get('properties') or {}):
            continue                     # a weld bead is not a part: the weld table lists it (RoadBike build, drawings)
        if groupby != 'none' and harness_bom.harness_of(mesh):
            harness_bom.add_to_line(groups, meshes, index, density)      # the bundles of a harness are one line (TR-121)
            continue
        bounds = mesh.get('bounds') or [0] * 6
        size = tuple(round(bounds[i + 3] - bounds[i], 6) for i in range(3))
        if groupby == 'material':
            key = ('', 'material', 0.0, (), mesh.get('material', ''), ('', '', ''))
        elif groupby == 'part' and mesh.get('part_file'):   # an inserted part: by its file and configuration, whatever output it came out of (AS-023)
            number, description, others = part_columns(mesh)
            short = str(mesh['part_file']).rsplit('.', 1)[-1] + ' (opposite hand)' * str(mesh.get('part_config', '')).startswith('opposite hand')
            key = (short, 'part', 0.0, (), mesh.get('material', ''), (number, description or short, others),      # however the body was made: a moved copy is the same part
                   (mesh['part_file'], mesh.get('part_config', '')))
        else:
            named = bool((mesh.get('properties') or {}).get('Name'))      # named parts: how each was built (an extrude, a moved copy) does not split them
            key = (str(mesh.get('output_port', '')).split('[')[0], '' if named else mesh.get('representation', mesh.get('kind', '')),
                   round(mesh.get('volume', 0.0), 9 if named else 12), tuple(sorted(round(v, 4) for v in size) if named else sorted(size)),   # 0.1 mm: a moved copy's mesh extents differ in the last digits
                   mesh.get('material', ''), part_columns(mesh)) + ((index,) if groupby == 'none' else ())
        row = groups.setdefault(key, {'quantity': 0, 'volume': 0.0 if groupby == 'material' else mesh.get('volume', 0.0), 'size': size,
                                      'density': mesh.get('density') or density, 'parts': []})
        row['quantity'] += 1
        if groupby == 'material':     # one line per material: the summed volume is held as the unit volume of a quantity of 1
            row['volume'] += mesh.get('volume', 0.0)
        row['parts'].append(index)
    if groupby == 'material':
        for key, row in groups.items():
            row['count'], row['quantity'] = len(row['parts']) if key[1] == 'harness' else row['quantity'], 1
    return sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1], -kv[1]['volume']))


def component_lines(meshes):
    """The components of an assembly as parts list lines: [(name, [placed copies], members)], equal ones on one line (AS-154): the same part or
    sub-assembly file holding the same parts. members: the bodies of the first copy."""
    from mtstudio.kernel.mesh_origin import top_instances

    def body(mesh):
        if mesh.get('part_file'):
            return (mesh['part_file'], str(mesh.get('part_config', '')), str(mesh.get('material') or ''), *part_columns(mesh))
        return ('', f"{mesh.get('volume', 0.0):.9f}{_form_of(mesh)[2]}", str(mesh.get('material') or ''), *part_columns(mesh))
    lines = {}
    for row in top_instances(meshes):
        members = [meshes[index] for index in row['members']]
        key = (row['file'], tuple(sorted(body(mesh) for mesh in members))) if row['file'] else (row['name'],)
        line = lines.setdefault(key, (row['file'].rsplit('/', 1)[-1] or row['name'], [], members))
        line[1].append(row['name'])
    return list(lines.values())


def bill_of_materials(meshes, density=None, levels='parts', groupby='part', columns=None):
    """CSV bill of materials, one line per group of identical parts (see bom_groups). Mass uses each part's material density, falling back to the optional
    default density for parts without a material. part_number, description and properties come from the part's properties (Part number, Description; a
    frame member's Stock stands in for the part number), so fasteners, frame members and any part named with SetProperty are listed by name.

    levels: parts (the default: every part, flat), top (one line per component put in the assembly, its parts summed and equal ones counted) or
    indented (each component's line followed by the parts one of it holds, numbered 1.1, 1.2 ...). groupby: see
    bom_groups. columns: the columns to keep, in the file's order (item always; the column chooser of Review > Make > Bill of materials, AS-023)."""
    from mtstudio.kernel.mesh_origin import listed
    if levels not in BOM_LEVELS:
        raise ValueError('levels must be one of: ' + ', '.join(BOM_LEVELS))
    flats = len(meshes) - len(without_flats(meshes))
    meshes = without_flats(meshes)      # the numbers are those of the drawing's balloons and of the Browser
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['item', 'group', 'kind', 'material', 'quantity', 'size_x_m', 'size_y_m', 'size_z_m',
                     'unit_volume_m3', 'total_volume_m3', 'unit_mass_kg', 'total_mass_kg', 'part_number', 'description', 'properties', 'size_mm'])
    totals = {'volume': 0.0, 'mass': 0.0, 'unassigned': 0, 'quantity': 0}
    in_mm = lambda size: ' x '.join(f'{round(v * 1000, 1):g}' for v in size)   # the size as people read it, beside the metre columns kept for tools (audit PRD-028)

    def write_line(number, key, row, times=1):
        total = row['volume'] * row['quantity']
        kind = key[1] if key[1] in ('harness', 'material', 'component') else 'part'      # not the last step it was made with ('transform', 'boolean difference')
        line = [number, key[0], kind, key[4], row.get('count', row['quantity']), *row['size'], f"{row['volume']:.9g}", f'{total:.9g}']
        if row['density']:
            unit_mass = row['volume'] * row['density']
            line += [f'{unit_mass:.6g}', f'{unit_mass * row["quantity"]:.6g}']
            totals['mass'] += total * row['density'] * times
        else:
            line += ['', '']
            totals['unassigned'] += row.get('count', row['quantity']) * times
        totals['volume'] += total * times
        totals['quantity'] += row.get('count', row['quantity']) * times
        writer.writerow([*line, *key[5], in_mm(row['size'])])

    if levels == 'parts':
        for number, (key, row) in enumerate(bom_groups(meshes, density, groupby), 1):
            write_line(number, key, row)
            if key[1] == 'harness' and groupby == 'part':
                from mtstudio.kernel.geometry_harness_bom import bill_rows
                writer.writerows(bill_rows(meshes, number, row))
    else:
        for number, (name, copies, members) in enumerate(component_lines(listed(meshes)), 1):
            volume, quantity = sum(m.get('volume', 0.0) for m in members), len(copies)
            masses = [m.get('volume', 0.0) * (m.get('density') or density) for m in members if (m.get('density') or density)]
            weighed = len(masses) == len(members)
            bounds = [min(m['bounds'][i] for m in members) for i in range(3)] + [max(m['bounds'][i + 3] for m in members) for i in range(3)] \
                if all(m.get('bounds') for m in members) else [0] * 6
            bodies = f"{len(members)} {'body' if len(members) == 1 else 'bodies'}{' each' if quantity > 1 else ''}"
            placed = '' if copies == [name] else ', '.join(dict.fromkeys(copies)) + ': '
            writer.writerow([number, name, 'component', '', quantity, *(round(bounds[i + 3] - bounds[i], 6) for i in range(3)), f'{volume:.9g}', f'{volume * quantity:.9g}',
                             f'{sum(masses):.6g}' if weighed else '', f'{sum(masses) * quantity:.6g}' if weighed else '', '', placed + bodies, '',
                             in_mm([bounds[i + 3] - bounds[i] for i in range(3)])])
            if levels == 'top' or members and all(m.get('one_line_in_parts_list') and m['one_line_in_parts_list']['path'].count('.') == 1 and not m['one_line_in_parts_list'].get('welded') for m in members):      # one line: not opened
                totals['volume'] += volume * quantity
                totals['mass'] += sum(masses) * quantity
                totals['unassigned'] += 0 if weighed else (len(members) - len(masses)) * quantity
                totals['quantity'] += quantity
                continue
            if members and all((m.get('one_line_in_parts_list') or {}).get('welded') and m['one_line_in_parts_list']['path'].count('.') == 1 for m in members):
                members = [{key: value for key, value in m.items() if key != 'one_line_in_parts_list'} for m in members]      # a welded assembly: the parts it is made of
            for sub, (key, row) in enumerate(bom_groups(members, density, groupby), 1):      # what one of them holds; the totals count every copy
                write_line(f'{number}.{sub}', key, row, quantity)
    writer.writerow(['TOTAL', '', '', '', totals['quantity'], '', '', '', '',
                     f"{totals['volume']:.9g}", '', f"{totals['mass']:.6g}", '', '', ''])
    if totals['unassigned']:
        writer.writerow([f"# {totals['unassigned']} part(s) have no material and are excluded from total mass; assign one or pass density"])
    reference, tools = sum(1 for m in meshes if m.get('reference_only')), sum(1 for m in meshes if m.get('not_in_parts_list') and not m.get('reference_only'))
    if reference or tools:
        writer.writerow(['# Left out: ' + ' and '.join(words for count, words in ((reference, f'{reference} for reference only'), (tools, f'{tools} marked Not in parts list')) if count)])
    if flats:
        writer.writerow([f'# {flats} flat pattern{"s" * (flats > 1)} not counted: the same part as the folded one'])
    text = out.getvalue()
    if columns:
        rows = list(csv.reader(io.StringIO(text)))
        keep = [at for at, name in enumerate(rows[0]) if name == 'item' or name in columns]
        out = io.StringIO()
        writer = csv.writer(out, lineterminator='\n')
        for row in rows:
            writer.writerow(row if row and row[0].startswith('#') else [row[at] for at in keep if at < len(row)])
        text = out.getvalue()
    return text.encode('utf-8')


def _default_rates():
    from mtstudio.kernel.geometry_cost import shop_profile
    shop = shop_profile()
    return {'material_per_kg': shop['material_per_kg'], 'laser_per_m': shop['laser_per_m'], 'pierce': shop['pierce'], 'bend': shop['bend'], 'weld_per_m': shop['weld_per_m']}


class _Rates(dict):
    """The default shop's rates (Standard Library/Specs/shop.json), read when first asked: kept for code that read the old RATES table."""
    def __missing__(self, key):
        self.update(_default_rates())
        return dict.__getitem__(self, key)


RATES = _Rates()


def _stock_text(mesh):
    """The stock a part is cut from (length x width x thickness, mm, to 0.1 mm): geometry_cost.stock_text."""
    from mtstudio.kernel.geometry_cost import stock_text
    return stock_text(mesh)


def cost_estimate(meshes, density=None, rates=None, query=None, root=None):
    """CSV cost estimate per bill-of-materials line, by process, with a shop profile and a quantity: geometry_cost.cost_estimate."""
    from mtstudio.kernel.geometry_cost import cost_estimate as estimate
    return estimate(meshes, density, rates, query, root)


def sheet_options(query):
    """Drawing sheet options from export query parameters (all optional strings)."""
    flag = lambda key, default: str(query.get(key, default)).lower() not in ('0', 'false', 'off', 'no')
    options = {'size': query.get('size') or 'auto', 'orientation': query.get('orientation') or None,
               'projection': query.get('projection') or 'first', 'scale': query.get('scale') or 'auto',
               'hidden': flag('hidden', True), 'iso': flag('iso', True)}
    if options['size'] != 'auto':
        options['size'] = options['size'].upper()
    if flag('holetable', False):   # only when asked, so the options of a plain sheet stay as they were
        options['hole_table'] = True
    return options


def export_model(root, source_path, fmt, density=None, ignore_same_group=None, clearance=0.0, sheet=None, only=None, module=None, source=None):
    """Return (bytes, filename, content type, skipped labels, evaluation warnings)."""
    if fmt not in FORMATS:
        raise ValueError('Export format must be one of: ' + ', '.join(sorted(FORMATS)))
    from mtstudio.kernel import geometry_make_exports as p6
    if fmt in p6.NO_MODEL:   # the materials library check and the design library: no model needed
        data, filename, content_type, skipped = p6.export(fmt, root, None, '', sheet or {})
        return data, filename, content_type, skipped, []
    if fmt == 'pack':   # the files themselves: nothing is built
        from mtstudio.studio.model_files import pack
        on = lambda key: str((sheet or {}).get(key, '')).lower() in ('1', 'true', 'yes')
        data, filename, found = pack(root, source_path, standard=on('appclasses'), drawings=on('drawings'))
        warnings = [f"Not in the zip, the file is missing: {row['name']}" for row in found['missing']]
        warnings += [f'Not in the zip, the material is private: {name}' for name in found['private_materials']]
        return data, filename, FORMATS[fmt][0], [row['name'] for row in found['missing']], warnings
    if fmt == 'threadtable':   # reference data: needs no model
        from mtstudio.kernel.geometry_thread import thread_table
        return thread_table(), 'iso_metric_threads' + FORMATS[fmt][1], FORMATS[fmt][0], [], []
    if fmt == 'sketchdxf':   # one sketch (or curve) module as DXF: the right-click Export DXF of a sketch
        return sketch_dxf(root, source_path, module)
    meshes, warnings = evaluated_meshes(root, source_path, source)      # source: a draft that is not saved yet
    if only:   # some bodies only (a body's right-click Export / Save As Mesh): by mesh id, label or output port
        wanted = {str(item) for item in only}
        meshes = [mesh for mesh in meshes if {str(mesh.get('id')), str(mesh.get('label')), str(mesh.get('output_port'))} & wanted]
        if not meshes:
            raise ValueError('None of the chosen bodies is in the model: ' + ', '.join(sorted(wanted)))
    if not meshes:
        raise ValueError('Nothing to export: the model produced no solids' + (f' ({warnings[0]})' if warnings else ''))
    name = os.path.splitext(os.path.basename(source_path))[0]
    content_type, suffix = FORMATS[fmt]
    if fmt in p6.FORMATS:
        if fmt in ('kerfdxf', 'camgcode', 'camsim', 'camsetup'):      # the shop's kerf, spindle limit and rapid speed, unless the query gives them (audit PRD-047)
            from mtstudio.kernel.geometry_cost import shop_profile
            shop = shop_profile(sheet or {})
            sheet = {**({'kerf': shop.get('kerf_mm')} if shop.get('kerf_mm') is not None else {}),
                     **({'maxrpm': shop.get('max_rpm')} if shop.get('max_rpm') else {}),
                     **({'rapid': shop.get('rapid_mm_min')} if shop.get('rapid_mm_min') else {}), **(sheet or {})}
        data, filename, content_type, skipped = p6.export(fmt, root, meshes, name, sheet or {})
        if fmt == 'kerfdxf':      # the shop's own layer names (audit PRD-031)
            from mtstudio.kernel.geometry_cost import shop_dxf, shop_profile
            data = shop_dxf(data, shop_profile(sheet or {}))
        return data, filename, content_type, skipped, warnings
    if fmt == 'analysis':
        import json
        from mtstudio.kernel.geometry_analysis import analyze_model
        options = sheet or {}
        exclude = json.loads(options['exclude']) if options.get('exclude') else None
        budget = float(options['budget']) if options.get('budget') else 30.0
        report = analyze_model(root, source_path, ignore_same_group=ignore_same_group, clearance=clearance, meshes=meshes if only else None,
                               exclude=exclude, time_budget=max(1.0, min(budget, 600.0)))
        return (json.dumps(report, indent=2).encode('utf-8'), name + '_analysis' + suffix, content_type,
                report['skipped'], warnings)
    if fmt == 'stability':
        import json
        from mtstudio.kernel.geometry_statics import stability_report
        report = stability_report(meshes)
        return (json.dumps(report, indent=2).encode('utf-8'), name + '_stability' + suffix, content_type, report['skipped'], warnings)
    if fmt == 'dxf' and not any(key.startswith('dxf') for key in (sheet or {})):
        from mtstudio.kernel.geometry_cost import shop_dxf, shop_profile
        from mtstudio.kernel.geometry_sheet import flat_dxf
        return shop_dxf(flat_dxf(meshes), shop_profile(sheet or {})), name + '_flat' + suffix, content_type, [], warnings
    if fmt == 'dxf' or fmt in P15_DXF:   # P15: flat-pattern DXF with bend notes, one layer, splines as arcs or one file per part (geometry_sheet_options)
        from mtstudio.kernel.geometry_sheet_options import flat_dxf_export
        data, filename, content_type = flat_dxf_export(meshes, name, fmt, sheet or {})
        return data, filename, content_type, [], warnings
    if fmt == 'sheetlist':
        from mtstudio.kernel.geometry_sheet_extras import sheet_list
        return sheet_list(meshes), name + '_sheets' + suffix, content_type, [], warnings
    if fmt == 'bends':
        from mtstudio.kernel.geometry_sheet import bend_table
        return bend_table(meshes), name + '_bends' + suffix, content_type, [], warnings
    if fmt == 'sheetcheck':
        from mtstudio.kernel.geometry_sheet import sheet_check
        return sheet_check(meshes), name + '_sheetcheck' + suffix, content_type, [], warnings
    if fmt == 'plytable':      # audit TR-144
        from mtstudio.kernel.geometry_plies import ply_table
        return ply_table(meshes), name + '_plies' + suffix, content_type, [], warnings
    if fmt == 'plyshear':
        from mtstudio.kernel.geometry_ply_drape import shear_table
        return shear_table(meshes), name + '_ply_shear' + suffix, content_type, [], warnings
    if fmt in ('harnesssheet', 'harnesspdf'):
        from mtstudio.kernel.drawing_render import render_pdf, render_svg
        from mtstudio.kernel.harness_sheet import compose_harness_sheet
        board = compose_harness_sheet(meshes, name)
        return (render_pdf if fmt == 'harnesspdf' else render_svg)(board), name + '_harness' + suffix, content_type, [], [*warnings, *board['warnings']]
    if fmt in ('wirelist', 'harnessbill', 'nailboard', 'kbl', 'vec'):
        from mtstudio.kernel import geometry_harness as harness
        data = {'wirelist': harness.wire_list, 'harnessbill': harness.harness_bill, 'nailboard': harness.nailboard_svg, 'kbl': harness.kbl, 'vec': harness.vec}[fmt](meshes)
        return data, name + {'wirelist': '_wires', 'harnessbill': '_harness', 'nailboard': '_nailboard', 'kbl': '', 'vec': ''}[fmt] + suffix, content_type, [], warnings
    if fmt in ('holetable', 'holecheck', 'holegcode', 'holeexcellon', 'holetools'):
        from mtstudio.kernel import geometry_holes as holes
        data = {'holetable': holes.hole_table, 'holecheck': holes.hole_check, 'holegcode': holes.hole_gcode, 'holeexcellon': holes.hole_excellon, 'holetools': holes.hole_tools}[fmt](meshes)
        return data, name + {'holetable': '_holes', 'holecheck': '_holecheck', 'holegcode': '_drilling', 'holeexcellon': '_drill', 'holetools': '_tools'}[fmt] + suffix, content_type, [], warnings
    if fmt == 'drillchart':
        from mtstudio.kernel.geometry_holes import drill_chart
        return drill_chart(), name + '_drills' + suffix, content_type, [], warnings
    if fmt == 'linelist':
        from mtstudio.kernel.geometry_pipefit import line_list
        return line_list(meshes), name + '_lines' + suffix, content_type, [], warnings
    if fmt == 'pcf':
        from mtstudio.kernel.geometry_pipefit import pcf
        return pcf(meshes), name + suffix, content_type, [], warnings
    if fmt in ('spoollist', 'supportlist'):
        from mtstudio.kernel import geometry_pipe_outputs
        return (geometry_pipe_outputs.spool_list if fmt == 'spoollist' else geometry_pipe_outputs.support_list)(meshes), name + ('_spools' if fmt == 'spoollist' else '_supports') + suffix, content_type, [], warnings
    if fmt == 'isometric':
        from mtstudio.kernel.geometry_pipe_iso import isometric
        return isometric(meshes, name), name + '_isometric' + suffix, content_type, [], warnings
    if fmt == 'linecompare':      # the line list of a P&ID, kept beside the model
        from pathlib import Path
        from mtstudio.kernel.geometry_pipe_outputs import HEADINGS, compare_lines
        listed = Path(root) / (os.path.splitext(source_path)[0] + '.lines.csv')
        if not listed.is_file():
            raise ValueError(f'Put the line list beside the model, as {listed.name}: a CSV file with the headings {HEADINGS}. Only line is needed')
        return compare_lines(meshes, listed.read_text(encoding='utf-8-sig'), listed.name), name + '_linecompare' + suffix, content_type, [], warnings
    if fmt == 'routecheck':
        from mtstudio.kernel.geometry_routecheck import route_check
        return route_check(meshes), name + '_routecheck' + suffix, content_type, [], warnings
    if fmt == 'decals':
        from mtstudio.kernel.geometry_decal import decal_list
        return decal_list(meshes), name + '_decals' + suffix, content_type, [], warnings
    if fmt == 'fastenercheck':
        from mtstudio.kernel.geometry_fasteners_check import fastener_check
        return fastener_check(meshes), name + '_fastenercheck' + suffix, content_type, [], warnings
    if fmt == 'strengthcheck':
        from mtstudio.kernel.geometry_strength import strength_check
        return strength_check(meshes), name + '_strengthcheck' + suffix, content_type, [], warnings
    if fmt in ('nest', 'nestcsv'):      # the batch the shop profile makes, on its sheets (audit PRD-029, 030)
        from mtstudio.kernel.geometry_cost import shop_profile
        from mtstudio.kernel.geometry_nest import nest_csv, nest_svg
        shop = shop_profile(sheet or {})
        size = tuple(float(v) for v in (shop.get('sheet_mm') or (1250, 2500))[:2])
        mode = str((sheet or {}).get('mode') or 'free')
        data = (nest_svg if fmt == 'nest' else nest_csv)(meshes, mode, shop['quantity'], size)
        return data, name + '_nest' + suffix, content_type, [], warnings
    if fmt == 'tubebends':
        from mtstudio.kernel.geometry_tube import tube_bends
        return tube_bends(meshes), name + '_tubebends' + suffix, content_type, [], warnings
    if fmt == 'cost':
        return cost_estimate(meshes, density, query=sheet or {}, root=root), name + '_cost' + suffix, content_type, [], warnings
    if fmt == 'build':
        from mtstudio.kernel.geometry_build import build_csv
        return build_csv(meshes, density, sheet or {}, root), name + '_build' + suffix, content_type, [], warnings
    if fmt == 'steps':
        from mtstudio.kernel.geometry_steps import steps_csv
        return steps_csv(meshes, density, sheet or {}, root), name + '_work_steps' + suffix, content_type, [], warnings
    if fmt in ('buy', 'nestbest'):
        from mtstudio.kernel.geometry_buy import best_nest_svg, buy_csv
        return (buy_csv if fmt == 'buy' else best_nest_svg)(meshes, density, sheet or {}, root), name + ('_shopping_list' if fmt == 'buy' else '_nest_best') + suffix, content_type, [], warnings
    if fmt == 'route':
        from mtstudio.kernel.geometry_route import route_csv
        return route_csv(meshes, density, sheet or {}, root), name + '_route' + suffix, content_type, [], warnings
    if fmt == 'checkmarks':
        import json
        from mtstudio.kernel.geometry_checkmarks import check_overlay
        marked = check_overlay(meshes, str((sheet or {}).get('check') or 'shopcheck'), sheet or {})
        return json.dumps(marked).encode('utf-8'), name + '_checkmarks' + suffix, content_type, [], warnings
    if fmt == 'workorders':
        from mtstudio.kernel.geometry_route import work_orders_csv
        return work_orders_csv(meshes, density, sheet or {}, root), name + '_workorders' + suffix, content_type, [], warnings
    if fmt == 'traveller':
        from mtstudio.kernel.geometry_route import traveller_html
        return traveller_html(meshes, density, sheet or {}, root, name), name + '_traveller' + suffix, content_type, [], warnings
    if fmt == 'lca':
        from mtstudio.kernel.geometry_lca import lca_csv
        return lca_csv(meshes, density, root, sheet or {}), name + '_lca' + suffix, content_type, [], warnings
    if fmt == 'packaging':
        import json
        from mtstudio.kernel.geometry_packaging import packaging_report
        return json.dumps(packaging_report(meshes, sheet or {})).encode('utf-8'), name + '_packaging' + suffix, content_type, [], warnings
    if fmt == 'decalsheet':
        from mtstudio.kernel.geometry_decal import decal_sheet
        return decal_sheet(meshes), name + '_decals' + suffix, content_type, [], warnings
    if fmt == 'cutplan':
        from mtstudio.kernel.geometry_cost import shop_profile
        from mtstudio.kernel.geometry_frame import cut_plan
        return cut_plan(meshes, shop_profile(sheet or {})['quantity']), name + '_cutplan' + suffix, content_type, [], warnings
    if fmt == 'geocheck':
        from mtstudio.kernel.geometry_geocheck import geometry_check
        shapes, skipped = _shapes(meshes)     # the exact shapes are made further down for the other formats; this check needs them here
        named = [(str(mesh.get('label') or mesh.get('output_port') or f'solid {i + 1}'), shape) for i, (mesh, shape) in enumerate(shapes)]
        return geometry_check(named), name + '_geometrycheck' + suffix, content_type, skipped, warnings
    if fmt == 'shopcheck':
        from mtstudio.kernel.geometry_shopcheck import shop_check
        return shop_check(meshes), name + '_shopcheck' + suffix, content_type, [], warnings
    if fmt == 'moldcheck':
        from mtstudio.kernel.geometry_moldcheck import mold_check
        return mold_check(meshes), name + '_moldcheck' + suffix, content_type, [], warnings
    if fmt == 'weldcheck':
        from mtstudio.kernel.geometry_frame import weld_check
        return weld_check(meshes), name + '_weldcheck' + suffix, content_type, [], warnings
    if fmt == 'weldpoints':      # the places of the spot welds and clinch points (audit TR-038)
        from mtstudio.kernel.geometry_spot_welds import weld_points
        return weld_points(meshes), name + '_weldpoints' + suffix, content_type, [], warnings
    if fmt == 'weldtable':
        from mtstudio.kernel.geometry_frame import weld_table
        return weld_table(meshes), name + '_welds' + suffix, content_type, [], warnings
    if fmt in ('cutlist', 'cutlistparts'):      # cutlistparts: a list for each component (audit TR-028)
        from mtstudio.kernel.geometry_frame import cut_list
        return cut_list(with_part_files(meshes, root), fmt == 'cutlistparts'), name + ('_cutlist' if fmt == 'cutlist' else '_cutlist_by_component') + suffix, content_type, [], warnings
    if fmt == 'bomitems':      # the item number of each step, for the Browser (TR-025)
        from mtstudio.kernel.one_line_items import items_json
        return items_json(with_part_files(meshes, root)), name + '_items' + suffix, content_type, [], warnings
    if fmt in ('bom', 'bomjson'):
        meshes = with_part_files(meshes, root)
    if fmt == 'bom':
        return bill_of_materials(meshes, density, **bom_options(sheet)), name + '_bom' + suffix, content_type, [], warnings
    if fmt == 'bomjson':
        return bill_of_materials_json(meshes, density, **bom_options(sheet)), name + '_bom' + suffix, content_type, [], warnings
    if fmt.startswith('stl'):      # a print file: the flat pattern is the same part as the folded one, so it is not printed too (audit PRD-021)
        meshes = without_flats(meshes)
    shapes, skipped = _shapes(meshes)
    if not shapes:
        raise ValueError('None of the model\'s solids can be exported as exact geometry')
    if fmt in ('fabdrawing', 'svg', 'pdf'):
        meshes = with_part_files(meshes, root)      # its balloons carry the numbers of the parts list
    if (sheet or {}).get('frame'):      # audit PF-038: written as seen from a named coordinate system of the model
        from mtstudio.kernel.frames import frame_named, shapes_in
        shapes = shapes_in(shapes, frame_named(meshes, str(sheet['frame']).strip()))
    if fmt == 'fabdrawing':
        import math
        from OCP.Bnd import Bnd_Box
        from OCP.BRepBndLib import BRepBndLib
        from mtstudio.kernel.geometry_drawing import fabrication_svg
        compound = _compound(shapes)
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(compound, box, False, False)
        corners = bbox_limits(box)
        return (fabrication_svg(meshes, compound, name, math.dist(corners[:3], corners[3:])), name + '_fabrication' + suffix, content_type, skipped, warnings)
    if fmt in ('svg', 'pdf'):
        from mtstudio.kernel.drawing_render import render_pdf, render_svg
        from mtstudio.kernel.drawing_sheet import compose_sheet
        options = sheet_options(sheet or {})
        toleranced, said = _toleranced(root, source_path) if options.get('dimensions') not in ('overall', 'none', False) else ((), [])
        sheet = compose_sheet(_compound(shapes), name, meshes, **options, toleranced=toleranced)
        warnings = [*warnings, *sheet['warnings'], *said]
        data = render_svg(sheet) if fmt == 'svg' else render_pdf(sheet)
        return data, f"{name}_{sheet['size']}{suffix}", content_type, skipped, warnings
    if fmt == 'step':
        header = step_header(root, source_path, name)
        warnings = [*warnings, *_rounds_held(root, source_path, meshes)]
        try:
            data = export_step_assembly(shapes, name, header, root)
        except Exception as exc:  # an XDE failure must not block a plain geometry export
            warnings = [*warnings, f'STEP assembly structure unavailable ({exc}); exported geometry only']
            data = export_step(shapes, header)
    elif fmt == 'iges':
        data = export_iges(shapes)
    elif fmt in ('vrml', 'brep'):
        from mtstudio.kernel import geometry_exchange_tools as exchange
        data = (exchange.export_vrml if fmt == 'vrml' else exchange.export_brep)(_compound(shapes))
    elif fmt == 'xbf':
        from mtstudio.kernel.geometry_exchange_tools import export_document
        data = export_document(shapes, name, root=root)
    elif fmt == 'glb':
        data = export_glb(shapes, name)
    elif fmt == 'stlbodies':      # one STL per body, in a zip
        data = export_stl_bodies([(mesh, shape) for mesh, shape in shapes], lay=lay_point(sheet), unit=stl_unit(sheet))
    else:
        data = export_stl(shapes, binary=fmt == 'stlbinary', detail='fine' if fmt == 'stlfine' else 'normal', lay=lay_point(sheet), unit=stl_unit(sheet))
    return data, name + suffix, content_type, skipped, warnings
