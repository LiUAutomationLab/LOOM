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
import tempfile

FORMATS = {'step': ('model/step', '.step'), 'iges': ('model/iges', '.igs'), 'glb': ('model/gltf-binary', '.glb'), 'geocheck': ('text/csv; charset=utf-8', '.csv'), 'holetable': ('text/csv; charset=utf-8', '.csv'), 'holecheck': ('text/csv; charset=utf-8', '.csv'), 'holegcode': ('text/plain; charset=utf-8', '.nc'), 'holeexcellon': ('application/zip', '.zip'), 'holetools': ('text/csv; charset=utf-8', '.csv'), 'drillchart': ('text/csv; charset=utf-8', '.csv'), 'kbl': ('application/xml', '.kbl'), 'shopcheck': ('text/csv; charset=utf-8', '.csv'), 'moldcheck': ('text/csv; charset=utf-8', '.csv'), 'weldcheck': ('text/csv; charset=utf-8', '.csv'), 'vec': ('application/xml', '.vec'), 'stl': ('model/stl', '.stl'), 'bom': ('text/csv; charset=utf-8', '.csv'),
           'svg': ('image/svg+xml', '.svg'), 'pdf': ('application/pdf', '.pdf'),'dxf': ('image/vnd.dxf', '.dxf'), 'bends': ('text/csv; charset=utf-8', '.csv'), 'sheetlist': ('text/csv; charset=utf-8', '.csv'), 'cutlist': ('text/csv; charset=utf-8', '.csv'), 'weldtable': ('text/csv; charset=utf-8', '.csv'), 'cutplan': ('text/csv; charset=utf-8', '.csv'), 'sheetcheck': ('text/csv; charset=utf-8', '.csv'), 'fabdrawing': ('image/svg+xml', '.svg'), 'cost': ('text/csv; charset=utf-8', '.csv'), 'tubebends': ('text/csv; charset=utf-8', '.csv'), 'nest': ('image/svg+xml', '.svg'), 'nestcsv': ('text/csv; charset=utf-8', '.csv'), 'threadtable': ('text/csv; charset=utf-8', '.csv'), 'fastenercheck': ('text/csv; charset=utf-8', '.csv'), 'decals': ('text/csv; charset=utf-8', '.csv'), 'routecheck': ('text/csv; charset=utf-8', '.csv'), 'linelist': ('text/csv; charset=utf-8', '.csv'), 'wirelist': ('text/csv; charset=utf-8', '.csv'), 'harnessbill': ('text/csv; charset=utf-8', '.csv'), 'nailboard': ('image/svg+xml', '.svg'), 'pcf': ('text/plain; charset=utf-8', '.pcf'), 'analysis': ('application/json', '.json'), 'sketchdxf': ('image/vnd.dxf', '.dxf'), 'stability': ('application/json', '.json')}


from mtstudio.kernel.geometry_make_exports import FORMATS as _P6_FORMATS   # 3MF, kerf DXF, milling G-code, radius and material checks, design library
FORMATS.update(_P6_FORMATS)
FORMATS.update({'vrml': ('model/vrml', '.wrl'), 'brep': ('application/octet-stream', '.brep'), 'xbf': ('application/octet-stream', '.xbf')})   # P2: VRML, BREP, native XCAF document
# P12: binary and fine STL (the plain STL stays ASCII at the normal detail), the bill of materials as JSON
FORMATS.update({'stlbinary': ('model/stl', '.stl'), 'stlfine': ('model/stl', '.stl'), 'bomjson': ('application/json', '.json')})
FORMATS.update({'stlbodies': ('application/zip', '_stl.zip')})      # P15: one STL per body, in a zip
P15_DXF = {'dxfnotes': ('image/vnd.dxf', '.dxf'), 'dxfsingle': ('image/vnd.dxf', '.dxf'), 'dxfarcs': ('image/vnd.dxf', '.dxf'), 'dxfparts': ('application/zip', '.zip')}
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
    """Write the author, organization and description into FILE_NAME and FILE_DESCRIPTION of a STEP writer that has transferred."""
    if not header:
        return
    from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
    from OCP.TCollection import TCollection_HAsciiString
    maker = APIHeaderSection_MakeHeader(step_writer.Model(False))
    text = lambda value: TCollection_HAsciiString(' '.join(str(value).split()))   # STEP strings are one line
    if header.get('name'):
        maker.SetName(text(header['name']))
    if header.get('author'):
        maker.SetAuthorValue(1, text(header['author']))
    if header.get('organization'):
        maker.SetOrganizationValue(1, text(header['organization']))
    if header.get('description'):
        maker.SetDescriptionValue(1, text(header['description']))


_UNIT_LOCK = __import__('threading').RLock()


class step_units:
    """Open CASCADE converts between its internal length unit and the file's. The model is in metres, so while a STEP file is read or written the
    internal unit is metres (`xstep.cascade.unit`) and, on writing, the file says millimetres (`write.step.unit`): a file from MT Studio then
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


def export_step_assembly(shapes, title, header=None):
    """STEP with product structure (one assembly per output group), part names and material colours."""
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
    from OCP.STEPCAFControl import STEPCAFControl_Writer
    from OCP.STEPControl import STEPControl_AsIs
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDataStd import TDataStd_Name
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopLoc import TopLoc_Location
    from OCP.XCAFApp import XCAFApp_Application
    from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_DocumentTool
    from mtstudio.kernel import materials
    document = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
    XCAFApp_Application.GetApplication_s().InitDocument(document)
    shape_tool = XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    color_tool = XCAFDoc_DocumentTool.ColorTool_s(document.Main())

    def named(label, text):
        TDataStd_Name.Set_s(label, TCollection_ExtendedString(text))
    root = shape_tool.NewShape()
    named(root, title)
    groups = {}
    for mesh, shape in shapes:
        group = str(mesh.get('output_port', 'parts')).split('[')[0] or 'parts'
        if group not in groups:
            groups[group] = shape_tool.NewShape()
            named(groups[group], group)
            shape_tool.AddComponent(root, groups[group], TopLoc_Location())
        part = shape_tool.AddShape(shape, False)
        material = mesh.get('material')
        named(part, (mesh.get('label') or 'part') + (f' [{material}]' if material else ''))
        if mesh.get('color'):
            r, g, b = materials.rgb(mesh['color'])
            color_tool.SetColor(part, Quantity_Color(r, g, b, Quantity_TOC_RGB), XCAFDoc_ColorGen)
        if mesh.get('face_colours'):   # Manage > Materials > Appearance: a colour on some faces (ops/make.py)
            from OCP.Quantity import Quantity_TOC_sRGB
            from OCP.XCAFDoc import XCAFDoc_ColorSurf
            from mtstudio.kernel.ops.make import face_colour_map
            for face, colour in face_colour_map(shape, mesh['face_colours']):   # sRGB: the file then says the colour the user typed
                r, g, b = materials.rgb(colour)
                color_tool.SetColor(shape_tool.AddSubShape(part, face), Quantity_Color(r, g, b, Quantity_TOC_sRGB), XCAFDoc_ColorSurf)
        try:      # AP242: layer, material, user attributes, note, hole diameters as semantic PMI (geometry_exchange_tools)
            from mtstudio.kernel.geometry_exchange_tools import annotate_part
            annotate_part(document.Main(), shape_tool, part, mesh, shape, group)
        except Exception:
            pass
        shape_tool.AddComponent(groups[group], part, TopLoc_Location())
    shape_tool.UpdateAssemblies()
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
    other CAD programs read its numbers as millimetres; MT Studio's own model is in metres, so a 50 mm part used to arrive 0.05 mm long."""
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


def with_part_files(meshes, root, source_path):
    """The meshes, each that comes out of an inserted part's output marked with that part's file and configuration (part_file, part_config), so
    the bill of materials lists by part file first (audit AS-023). A model it cannot read is left as it is."""
    try:
        from pathlib import Path
        from mtstudio.studio.assembly_mates import part_files
        files = part_files((Path(root) / source_path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return meshes
    if not files:
        return meshes
    marked = []
    for mesh in meshes:
        found = files.get(str(mesh.get('output_port') or '').split('[')[0])
        marked.append({**mesh, 'part_file': found[0], 'part_config': found[1]} if found else mesh)
    return marked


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
        TDataStd_Name.Set_s(label, TCollection_ExtendedString(text))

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
        part = shape_tool.AddShape(shape, False)
        named(part, mesh.get('label') or 'part')
        look = _gltf_material(mesh)
        if look:
            name, rgb, metallic, roughness = look
            color_tool.SetColor(part, Quantity_Color(*rgb, Quantity_TOC_RGB), XCAFDoc_ColorGen)
            color_tool.SetColor(part, Quantity_Color(*rgb, Quantity_TOC_RGB), XCAFDoc_ColorSurf)
            material_tool.SetShapeMaterial(part, material_label(name, rgb, metallic, roughness))
        shape_tool.AddComponent(groups[group], part, TopLoc_Location())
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
    return number, description, '; '.join(f'{key}={value}' for key, value in sorted(properties.items()))


BOM_GROUPBY = ('part', 'material', 'none')
BOM_LEVELS = ('parts', 'top', 'indented')


def bom_groups(meshes, density=None, groupby='part'):
    """The bill of materials' lines in order: [(key, row)], where row has quantity, volume, size, density and `parts`, the indices of the meshes in the line.
    Identical parts (same kind, volume, extents, material and part properties) share a line; the drawing's balloons use the same numbering.
    groupby material puts every part of one material on one line (volume and mass summed, quantity counted); none gives every body its own line."""
    if groupby not in BOM_GROUPBY:
        raise ValueError('groupby must be one of: ' + ', '.join(BOM_GROUPBY))
    groups = {}
    for index, mesh in enumerate(meshes):
        if groupby != 'none' and 'Weld size' in (mesh.get('properties') or {}):
            continue                     # a weld bead is not a part: the weld table lists it (RoadBike build, drawings)
        bounds = mesh.get('bounds') or [0] * 6
        size = tuple(round(bounds[i + 3] - bounds[i], 6) for i in range(3))
        if groupby == 'material':
            key = ('', 'material', 0.0, (), mesh.get('material', ''), ('', '', ''))
        elif groupby == 'part' and mesh.get('part_file'):   # an inserted part: by its file and configuration, whatever output it came out of (AS-023)
            number, description, others = part_columns(mesh)
            short = str(mesh['part_file']).rsplit('.', 1)[-1]
            key = (short, mesh.get('representation', mesh.get('kind', '')), 0.0, (), mesh.get('material', ''), (number, description or short, others),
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
        for row in groups.values():
            row['count'], row['quantity'] = row['quantity'], 1
    return sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1], -kv[1]['volume']))


def _component(mesh):
    from mtstudio.studio.studio_analysis import component_of
    return component_of(mesh, 1)


def bill_of_materials(meshes, density=None, levels='parts', groupby='part', columns=None):
    """CSV bill of materials, one line per group of identical parts (see bom_groups). Mass uses each part's material density, falling back to the optional
    default density for parts without a material. part_number, description and properties come from the part's properties (Part number, Description; a
    frame member's Stock stands in for the part number), so fasteners, frame members and any part named with SetProperty are listed by name.

    levels: parts (the default: every part, flat), top (one line per component, the model's top-level modules, with its parts summed) or
    indented (each component's line followed by its parts, numbered 1.1, 1.2 ...; identical parts grouped within the component). groupby: see
    bom_groups. columns: the columns to keep, in the file's order (item always; the column chooser of Inspect > Bill of materials, AS-023)."""
    if levels not in BOM_LEVELS:
        raise ValueError('levels must be one of: ' + ', '.join(BOM_LEVELS))
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['item', 'group', 'kind', 'material', 'quantity', 'size_x_m', 'size_y_m', 'size_z_m',
                     'unit_volume_m3', 'total_volume_m3', 'unit_mass_kg', 'total_mass_kg', 'part_number', 'description', 'properties'])
    totals = {'volume': 0.0, 'mass': 0.0, 'unassigned': 0, 'quantity': 0}

    def write_line(number, key, row, count_totals=True):
        total = row['volume'] * row['quantity']
        line = [number, key[0], key[1], key[4], row.get('count', row['quantity']), *row['size'], f"{row['volume']:.9g}", f'{total:.9g}']
        if row['density']:
            unit_mass = row['volume'] * row['density']
            line += [f'{unit_mass:.6g}', f'{unit_mass * row["quantity"]:.6g}']
            if count_totals:
                totals['mass'] += total * row['density']
        else:
            line += ['', '']
            if count_totals:
                totals['unassigned'] += row.get('count', row['quantity'])
        if count_totals:
            totals['volume'] += total
            totals['quantity'] += row.get('count', row['quantity'])
        writer.writerow([*line, *key[5]])

    if levels == 'parts':
        for number, (key, row) in enumerate(bom_groups(meshes, density, groupby), 1):
            write_line(number, key, row)
    else:
        components = {}
        for mesh in meshes:
            components.setdefault(_component(mesh), []).append(mesh)
        for number, (name, members) in enumerate(components.items(), 1):
            volume = sum(m.get('volume', 0.0) for m in members)
            masses = [m.get('volume', 0.0) * (m.get('density') or density) for m in members if (m.get('density') or density)]
            weighed = len(masses) == len(members)
            bounds = [min(m['bounds'][i] for m in members) for i in range(3)] + [max(m['bounds'][i + 3] for m in members) for i in range(3)] \
                if all(m.get('bounds') for m in members) else [0] * 6
            writer.writerow([number, name, 'component', '', 1, *(round(bounds[i + 3] - bounds[i], 6) for i in range(3)), f'{volume:.9g}', f'{volume:.9g}',
                             f'{sum(masses):.6g}' if weighed else '', f'{sum(masses):.6g}' if weighed else '', '', f'{len(members)} bodies', ''])
            if levels == 'top':
                totals['volume'] += volume
                totals['mass'] += sum(masses)
                totals['unassigned'] += 0 if weighed else len(members) - len(masses)
                totals['quantity'] += 1
                continue
            for sub, (key, row) in enumerate(bom_groups(members, density, groupby), 1):
                write_line(f'{number}.{sub}', key, row)
    writer.writerow(['TOTAL', '', '', '', totals['quantity'], '', '', '', '',
                     f"{totals['volume']:.9g}", '', f"{totals['mass']:.6g}", '', '', ''])
    if totals['unassigned']:
        writer.writerow([f"# {totals['unassigned']} part(s) have no material and are excluded from total mass; assign one or pass density"])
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


# default shop rates for the cost estimate (currency units): material per kg, laser per metre of cut and per pierce, brake per bend, weld per metre
RATES = {'material_per_kg': 1.5, 'laser_per_m': 2.0, 'pierce': 0.05, 'bend': 0.4, 'weld_per_m': 6.0}


def _cut_length_mm(mesh):
    from mtstudio.kernel.geometry_sheet import _flat_drawing
    length, pierces = 0.0, 1
    for item in _flat_drawing(mesh):
        if item[0] == 'line':
            length += math.dist(item[1], item[2])
        elif item[0] == 'circle':
            length += 2 * math.pi * item[2]
            pierces += 1
        elif item[0] == 'arc':
            length += item[2] * math.radians((item[4] - item[3]) % 360)
    return length, pierces


def _stock_text(mesh):
    """The stock a part is cut from (length x width x thickness, mm): its Stock size property (StockSize), a sheet part's flat blank, or the
    smallest box round it (Bnd_OBB)."""
    given = (mesh.get('properties') or {}).get('Stock size')
    if given:
        return str(given).replace(' mm', '')
    try:
        from mtstudio.kernel.geometry_kernel import shape_of
        from mtstudio.kernel.ops.make import stock_mm
        if isinstance(mesh.get('sheet'), dict):
            from mtstudio.kernel.geometry_sheet import _flat_shape
            shape = _flat_shape(mesh)
        else:
            shape = shape_of(mesh)
        return ' x '.join(f'{v:g}' for v in stock_mm(shape))
    except (ValueError, KeyError):
        return ''


def cost_estimate(meshes, density=None, rates=None):
    """CSV cost estimate, one row per bill-of-materials line: material mass x price, laser cut length and pierces from a sheet part's flat pattern, bends,
    and weld length from Weld length properties. Rates are RATES defaults; the total is the last row."""
    import csv
    rate = dict(RATES, **(rates or {}))
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['item', 'part', 'quantity', 'mass_kg', 'material_cost', 'cut_length_m', 'pierces', 'bends', 'laser_cost', 'bend_cost', 'weld_length_m', 'weld_cost', 'line_total', 'stock_mm'])
    total = 0.0
    for number, (key, row) in enumerate(bom_groups(meshes, density), 1):
        mesh = meshes[row['parts'][0]]
        quantity = row['quantity']
        mass = row['volume'] * (row['density'] or 0.0)
        cut = pierces = bends = 0
        if isinstance(mesh.get('sheet'), dict) and not mesh['sheet'].get('flat'):
            cut_mm, pierces = _cut_length_mm(mesh)
            cut, bends = cut_mm / 1000, len(mesh['sheet'].get('bends') or [])
        weld = 0.0
        for index in row['parts'][:1]:
            text = str((meshes[index].get('properties') or {}).get('Weld length', '')).split()
            try:
                weld = float(text[0]) / (1000 if len(text) > 1 and text[1] == 'mm' else 1)
            except (IndexError, ValueError):
                weld = 0.0
        material, laser, bend, welding = mass * rate['material_per_kg'], cut * rate['laser_per_m'] + pierces * rate['pierce'], bends * rate['bend'], weld * rate['weld_per_m']
        line = (material + laser + bend + welding) * quantity
        total += line
        part = key[5][0] or key[1] or key[0] or 'part'
        writer.writerow([number, part, quantity, f'{mass * quantity:.4g}', f'{material * quantity:.4g}', f'{cut:.4g}', pierces, bends, f'{laser * quantity:.4g}', f'{bend * quantity:.4g}',
                         f'{weld:.4g}', f'{welding * quantity:.4g}', f'{line:.4g}', _stock_text(mesh)])
    writer.writerow(['', 'TOTAL', '', '', '', '', '', '', '', '', '', '', f'{total:.4g}', ''])
    return out.getvalue().encode('utf-8')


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


def export_model(root, source_path, fmt, density=None, ignore_same_group=True, clearance=0.0, sheet=None, only=None, module=None):
    """Return (bytes, filename, content type, skipped labels, evaluation warnings)."""
    if fmt not in FORMATS:
        raise ValueError('Export format must be one of: ' + ', '.join(sorted(FORMATS)))
    from mtstudio.kernel import geometry_make_exports as p6
    if fmt in p6.NO_MODEL:   # the materials library check and the design library: no model needed
        data, filename, content_type, skipped = p6.export(fmt, root, None, '', sheet or {})
        return data, filename, content_type, skipped, []
    if fmt == 'threadtable':   # reference data: needs no model
        from mtstudio.kernel.geometry_thread import thread_table
        return thread_table(), 'iso_metric_threads' + FORMATS[fmt][1], FORMATS[fmt][0], [], []
    if fmt == 'sketchdxf':   # one sketch (or curve) module as DXF: the right-click Export DXF of a sketch
        return sketch_dxf(root, source_path, module)
    meshes, warnings = evaluated_meshes(root, source_path)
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
        data, filename, content_type, skipped = p6.export(fmt, root, meshes, name, sheet or {})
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
        from mtstudio.kernel.geometry_sheet import flat_dxf
        return flat_dxf(meshes), name + '_flat' + suffix, content_type, [], warnings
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
    if fmt == 'routecheck':
        from mtstudio.kernel.geometry_routecheck import route_check
        return route_check(meshes), name + '_routecheck' + suffix, content_type, [], warnings
    if fmt == 'decals':
        from mtstudio.kernel.geometry_decal import decal_list
        return decal_list(meshes), name + '_decals' + suffix, content_type, [], warnings
    if fmt == 'fastenercheck':
        from mtstudio.kernel.geometry_fasteners_check import fastener_check
        return fastener_check(meshes), name + '_fastenercheck' + suffix, content_type, [], warnings
    if fmt == 'nest':
        from mtstudio.kernel.geometry_nest import nest_svg
        return nest_svg(meshes), name + '_nest' + suffix, content_type, [], warnings
    if fmt == 'nestcsv':
        from mtstudio.kernel.geometry_nest import nest_csv
        return nest_csv(meshes), name + '_nest' + suffix, content_type, [], warnings
    if fmt == 'tubebends':
        from mtstudio.kernel.geometry_tube import tube_bends
        return tube_bends(meshes), name + '_tubebends' + suffix, content_type, [], warnings
    if fmt == 'cost':
        return cost_estimate(meshes, density), name + '_cost' + suffix, content_type, [], warnings
    if fmt == 'cutplan':
        from mtstudio.kernel.geometry_frame import cut_plan
        return cut_plan(meshes), name + '_cutplan' + suffix, content_type, [], warnings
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
    if fmt == 'weldtable':
        from mtstudio.kernel.geometry_frame import weld_table
        return weld_table(meshes), name + '_welds' + suffix, content_type, [], warnings
    if fmt == 'cutlist':
        from mtstudio.kernel.geometry_frame import cut_list
        return cut_list(meshes), name + '_cutlist' + suffix, content_type, [], warnings
    if fmt in ('bom', 'bomjson'):
        meshes = with_part_files(meshes, root, source_path)
    if fmt == 'bom':
        return bill_of_materials(meshes, density, **bom_options(sheet)), name + '_bom' + suffix, content_type, [], warnings
    if fmt == 'bomjson':
        return bill_of_materials_json(meshes, density, **bom_options(sheet)), name + '_bom' + suffix, content_type, [], warnings
    shapes, skipped = _shapes(meshes)
    if not shapes:
        raise ValueError('None of the model\'s solids can be exported as exact geometry')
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
        sheet = compose_sheet(_compound(shapes), name, meshes, **sheet_options(sheet or {}))
        warnings = [*warnings, *sheet['warnings']]
        data = render_svg(sheet) if fmt == 'svg' else render_pdf(sheet)
        return data, f"{name}_{sheet['size']}{suffix}", content_type, skipped, warnings
    if fmt == 'step':
        header = step_header(root, source_path, name)
        try:
            data = export_step_assembly(shapes, name, header)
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
        data = export_document(shapes, name)
    elif fmt == 'glb':
        data = export_glb(shapes, name)
    elif fmt == 'stlbodies':      # one STL per body, in a zip
        data = export_stl_bodies([(mesh, shape) for mesh, shape in shapes], lay=lay_point(sheet), unit=stl_unit(sheet))
    else:
        data = export_stl(shapes, binary=fmt == 'stlbinary', detail='fine' if fmt == 'stlfine' else 'normal', lay=lay_point(sheet), unit=stl_unit(sheet))
    return data, name + suffix, content_type, skipped, warnings
