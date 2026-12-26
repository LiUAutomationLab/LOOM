"""Exchange helpers: shapes prepared for older CAD programs and meshers (faces split at seams and kinks, geometry restricted to plain
B-splines or turned back into revolutions), the native assembly document (OCAF / XCAF binary or XML, with names, colours, layers and
materials), VRML export and the AP242 extras of the STEP export (layers, materials, notes, user attributes and hole diameters as PMI)."""
from __future__ import annotations
from mtstudio.kernel.kernel_options import moved_shape
import math

DIVIDE_MODES = ('closed', 'continuity', 'both')
RESTRICT_MODES = ('bspline', 'revolution', 'degree', 'elementary')


# ---------------------------------------------------------------- divide faces (N14)
def divide_faces(shape, mode='closed', splits=1, criterion='C1'):
    """Faces split for programs that cannot take them whole: 'closed' splits every closed face (a full cylinder, a sphere) along its seam
    (ShapeUpgrade_ShapeDivideClosed), 'continuity' splits B-spline faces and edges where they are less smooth than C1 (ShapeDivideContinuity),
    'both' does the one then the other. The volume does not change."""
    from OCP.GeomAbs import GeomAbs_C1, GeomAbs_C2
    from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideClosed, ShapeUpgrade_ShapeDivideContinuity
    result = shape
    if mode in ('closed', 'both'):
        divider = ShapeUpgrade_ShapeDivideClosed(result)
        divider.SetNbSplitPoints(max(1, int(splits)))
        divider.Perform()
        result = divider.Result()
    if mode in ('continuity', 'both'):
        divider = ShapeUpgrade_ShapeDivideContinuity(result)
        order = GeomAbs_C2 if criterion == 'C2' else GeomAbs_C1
        divider.SetBoundaryCriterion(order)
        divider.SetPCurveCriterion(order)
        divider.SetSurfaceCriterion(order)
        divider.Perform()
        result = divider.Result()
    return result

MM = 1000.0      # the STEP file says millimetres, and the dimensions (PMI) are not converted by the writer: the metre model's sizes are written in them


def make_divide(s):
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    return _single_solid(divide_faces(build_shape(s['base']), s['mode'], s.get('splits', 1), s.get('criterion', 'C1')), 'Divide faces')


def op_divide_faces(raw):
    from mtstudio.kernel.geometry_kernel import native_solid, spec_of
    mode = str(raw.get('mode') or 'closed').strip().lower()
    if mode not in DIVIDE_MODES:
        raise ValueError(f"mode must be one of: {', '.join(DIVIDE_MODES)}")
    splits = int(raw.get('splits') or 1)
    if not 1 <= splits <= 8:
        raise ValueError('splits must be 1 to 8 (cuts across each closed face)')
    return native_solid({'op': 'p2_divide', 'base': spec_of(raw['solid']), 'mode': mode, 'splits': splits})


# ---------------------------------------------------------------- restrict geometry (N15)
def restrict(shape, mode='bspline', max_degree=8, max_segments=100, tolerance=1e-6):
    """The shape with its geometry limited for an exchange partner: 'bspline' converts every surface and curve to a B-spline (BRepBuilderAPI_NurbsConvert), 'degree' re-approximates B-splines to at most max_degree and max_segments spans (BSplineRestriction),
    'revolution' turns cylinders, cones, spheres and tori into surfaces of revolution (ConvertToRevolution), 'elementary' turns swept surfaces
    that are really planes, cylinders or cones back into those (SweptToElementary)."""
    from OCP.GeomAbs import GeomAbs_C1
    from OCP.ShapeCustom import ShapeCustom, ShapeCustom_RestrictionParameters
    if mode == 'bspline':         # every face and edge, cylinders and spheres too (ConvertToBSpline leaves those as they are)
        from OCP.BRepBuilderAPI import BRepBuilderAPI_NurbsConvert
        return BRepBuilderAPI_NurbsConvert(shape, True).Shape()
    if mode == 'revolution':
        return ShapeCustom.ConvertToRevolution_s(shape)
    if mode == 'elementary':
        return ShapeCustom.SweptToElementary_s(shape)
    return ShapeCustom.BSplineRestriction_s(shape, tolerance, tolerance, int(max_degree), int(max_segments), GeomAbs_C1, GeomAbs_C1, True, False,
                                            ShapeCustom_RestrictionParameters())


def make_restrict(s):
    from mtstudio.kernel.geometry_heal import heal_shape, is_valid
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    shape = restrict(build_shape(s['base']), s['mode'], s.get('maxDegree', 8), s.get('maxSegments', 100))
    if not is_valid(shape):
        shape = heal_shape(shape)[0]
    return _single_solid(shape, 'Restrict geometry')


def op_restrict_geometry(raw):
    from mtstudio.kernel.geometry_kernel import native_solid, spec_of
    mode = str(raw.get('mode') or 'bspline').strip().lower()
    if mode not in RESTRICT_MODES:
        raise ValueError(f"mode must be one of: {', '.join(RESTRICT_MODES)}")
    spec = {'op': 'p2_restrict', 'base': spec_of(raw['solid']), 'mode': mode}
    if mode == 'degree':
        degree, segments = int(raw.get('maxDegree') or 8), int(raw.get('maxSegments') or 100)
        if not 1 <= degree <= 25 or not 1 <= segments <= 10000:
            raise ValueError('maxDegree must be 1 to 25 and maxSegments 1 to 10000')
        spec.update(maxDegree=degree, maxSegments=segments)
    return native_solid(spec)


def surface_kinds(shape):
    """How many faces of each surface type a shape has: {'Plane': 6, 'BSplineSurface': 2, ...}."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from mtstudio.kernel.geometry_surface_recipes import faces
    counts = {}
    for face in faces(shape):
        name = str(BRepAdaptor_Surface(face).GetType()).split('.')[-1].replace('GeomAbs_', '')
        counts[name] = counts.get(name, 0) + 1
    return counts


# ---------------------------------------------------------------- native document (N16)
def _document(storage=None):
    """A new XCAF document; with storage ('BinXCAF' or 'XmlXCAF') one the application can save in that format."""
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDocStd import TDocStd_Document
    from OCP.XCAFApp import XCAFApp_Application
    application = XCAFApp_Application.GetApplication_s()
    if storage:
        _drivers(application, storage == 'BinXCAF')
        document = TDocStd_Document(TCollection_ExtendedString(storage))
        application.NewDocument(TCollection_ExtendedString(storage), document)
        return application, document
    document = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF'))
    application.InitDocument(document)
    return application, document


def label_sequence():
    try:
        from OCP.collections import Sequence_TDF_Label
        return Sequence_TDF_Label()
    except ImportError:
        from OCP.TDF import TDF_LabelSequence
        return TDF_LabelSequence()


def _drivers(application, binary):
    if binary:
        from OCP.BinXCAFDrivers import BinXCAFDrivers
        BinXCAFDrivers.DefineFormat_s(application)
    else:
        from OCP.XmlXCAFDrivers import XmlXCAFDrivers
        XmlXCAFDrivers.DefineFormat_s(application)


def words(text):
    """Text for an Open CASCADE document. The second argument says the bytes are UTF-8: without it a name with a letter such as \u00e4 was written as two
    wrong ones."""
    from OCP.TCollection import TCollection_ExtendedString
    return TCollection_ExtendedString(str(text), True)


def set_name(label, text):
    from OCP.TDataStd import TDataStd_Name
    TDataStd_Name.Set_s(label, words(text))


def build_document(shapes, title, storage=None, root=None):
    """An XCAF document of the model with its product structure (exchange_structure), each part named, coloured, on its layer and with its material."""
    from mtstudio.kernel.exchange_structure import product_tree, write_tree
    application, document = _document(storage)
    write_tree(document.Main(), product_tree(shapes, title, root), pmi=False, material_in_name=False)
    return application, document


def export_document(shapes, title, binary=True, root=None):
    """The parts as an OCAF document file (BinXCAF .xbf or XmlXCAF .xml): LOOM's native assembly file, read back with read_document."""
    import os
    import tempfile
    from OCP.PCDM import PCDM_StoreStatus
    from OCP.TCollection import TCollection_ExtendedString
    application, document = build_document(shapes, title, 'BinXCAF' if binary else 'XmlXCAF', root)
    handle, path = tempfile.mkstemp(suffix='.xbf' if binary else '.xml')
    os.close(handle)
    try:
        status = application.SaveAs(document, words(path))
        if status != PCDM_StoreStatus.PCDM_SS_OK:
            raise ValueError(f'The document could not be written ({status})')
        with open(path, 'rb') as stream:
            return stream.read()
    finally:
        try:
            application.Close(document)
        except Exception:
            pass
        os.unlink(path)


def read_document(path):
    """What an OCAF document file holds: [{'name', 'shape', 'color', 'layers', 'material', 'attributes'}] for each part (not the assemblies).

    The file is read with the format's retrieval driver into a document made here (TDocStd_Application.Open hands its document back through an
    argument Python cannot see)."""
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDocStd import TDocStd_Document
    from OCP.XCAFApp import XCAFApp_Application
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    application = XCAFApp_Application.GetApplication_s()
    binary = str(path).lower().endswith('.xbf')
    _drivers(application, binary)
    if binary:
        from OCP.BinXCAFDrivers import BinXCAFDrivers_DocumentRetrievalDriver as Driver
    else:
        from OCP.XmlXCAFDrivers import XmlXCAFDrivers_DocumentRetrievalDriver as Driver
    document = TDocStd_Document(TCollection_ExtendedString('BinXCAF' if binary else 'XmlXCAF'))
    driver = Driver()
    driver.Read(words(path), document, application)
    if str(driver.GetStatus()).split('.')[-1] != 'PCDM_RS_OK':
        raise ValueError(f'The document could not be read ({driver.GetStatus()})')
    return _parts(document.Main(), XCAFDoc_DocumentTool.ShapeTool_s(document.Main()))


def _placed(shape_tool, label, location, seen=()):
    """(part label, where it stands) for every part under a label: an assembly's components with their places composed, so the four legs of a
    table that share one part come back four times, each where it stands (read without them, every copy sat at the part's own origin:
    audit EXC-017)."""
    from OCP.TDF import TDF_Label
    if shape_tool.IsReference_s(label):
        referred = TDF_Label()
        shape_tool.GetReferredShape_s(label, referred)
        yield from _placed(shape_tool, referred, location * shape_tool.GetLocation_s(label), seen)
    elif shape_tool.IsAssembly_s(label):
        if label.Tag() in seen:
            return
        children = label_sequence()
        shape_tool.GetComponents_s(label, children, False)
        for i in range(1, children.Length() + 1):
            yield from _placed(shape_tool, children.Value(i), location, (*seen, label.Tag()))
    elif shape_tool.IsSimpleShape_s(label):
        yield label, location


def _parts(main, shape_tool):
    from OCP.Quantity import Quantity_Color
    from OCP.TDataStd import TDataStd_Name, TDataStd_NamedData
    from OCP.TopLoc import TopLoc_Location
    from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_DocumentTool
    color_tool, layer_tool = XCAFDoc_DocumentTool.ColorTool_s(main), XCAFDoc_DocumentTool.LayerTool_s(main)
    free = label_sequence()
    shape_tool.GetFreeShapes(free)
    found = [pair for i in range(1, free.Length() + 1) for pair in _placed(shape_tool, free.Value(i), TopLoc_Location())]
    if not found:      # a document with no free shape: every simple shape as stored, as before
        labels = label_sequence()
        shape_tool.GetShapes(labels)
        found = [(labels.Value(i), TopLoc_Location()) for i in range(1, labels.Length() + 1)
                 if not shape_tool.IsAssembly_s(labels.Value(i)) and shape_tool.IsSimpleShape_s(labels.Value(i))]
    parts = []
    for label, location in found:
        name = TDataStd_Name()
        known = label.IsAttribute(TDataStd_Name.GetID_s()) and label.FindAttribute(TDataStd_Name.GetID_s(), name)
        row = {'name': name.Get().ToExtString() if known else '', 'shape': shape_tool.GetShape_s(label).Moved(location)}
        color = Quantity_Color()
        if color_tool.GetColor_s(label, XCAFDoc_ColorGen, color):
            row['color'] = [round(color.Red(), 4), round(color.Green(), 4), round(color.Blue(), 4)]
        layers = layer_tool.GetLayers(label)
        row['layers'] = [layers.Value(k).ToExtString() for k in range(1, layers.Length() + 1)] if layers is not None else []
        if label.IsAttribute(TDataStd_NamedData.GetID_s()):
            row['attributes'] = _named_data(TDataStd_NamedData.Set_s(label))
        material = _material_of(main, label)
        if material:
            row['material'] = material
        parts.append(row)
    return parts


ATTRIBUTE_KEYS = ('mt_note', 'mt_label', 'mt_output_port', 'mt_material', 'mt_representation', 'mt_volume', 'mt_area', 'mt_mass_kg')


def _named_data(data, keys=ATTRIBUTE_KEYS):
    """The user attributes of a label: the MT ones by name, and every string value (OCP 8 maps iterate their values, not their keys)."""
    from OCP.TCollection import TCollection_ExtendedString
    out = {}
    if data.HasStrings():
        for key in keys:
            if data.HasString(TCollection_ExtendedString(key)):
                out[key] = data.GetString(TCollection_ExtendedString(key)).ToExtString()
        out['values'] = sorted(value.ToExtString() for value in data.GetStringsContainer())
    return out


def material_name(label):
    """The name of the material linked to a part label ('' when the material has none), or None without a material. Every attribute is looked for
    with IsAttribute first: OCP's FindAttribute cannot be trusted to leave its argument empty when the attribute is missing."""
    from OCP.TDataStd import TDataStd_Name, TDataStd_TreeNode
    from OCP.XCAFDoc import XCAFDoc
    reference = XCAFDoc.MaterialRefGUID_s()
    if not label.IsAttribute(reference):
        return None
    node = TDataStd_TreeNode.Set_s(label, reference)          # hands back the node already there
    if not node.HasFather():
        return None
    material = node.Father().Label()
    name = ''
    if material.IsAttribute(TDataStd_Name.GetID_s()):
        attribute = TDataStd_Name()
        material.FindAttribute(TDataStd_Name.GetID_s(), attribute)
        name = attribute.Get().ToExtString()
    return name


def written_material(label):
    """The material a STEP file gives a part: the attribute LOOM's own export writes, else the file's material property. None without one."""
    from OCP.TDataStd import TDataStd_NamedData
    own = _named_data(TDataStd_NamedData.Set_s(label)).get('mt_material') if label.IsAttribute(TDataStd_NamedData.GetID_s()) else None
    return own or material_name(label) or None


def _material_of(main, label):
    """{'name', 'density'} of the material linked to a part label, or None."""
    from OCP.XCAFDoc import XCAFDoc_MaterialTool
    name = material_name(label)
    return None if name is None else {'name': name, 'density': round(XCAFDoc_MaterialTool.GetDensityForShape_s(label) * 1000.0, 9)}     # it answers in g/cm3


# ---------------------------------------------------------------- AP242 extras of the STEP export (E2)
PMI_LIMIT = 24        # hole diameters written per part


def annotate_part(main, shape_tool, part, mesh, shape, group, pmi=True):
    """Layer, material, user attributes and a note on a part label; with pmi, the diameter of each cylindrical face as a semantic dimension."""
    from OCP.TCollection import TCollection_ExtendedString, TCollection_HAsciiString
    from OCP.TDataStd import TDataStd_NamedData
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    layer = str(mesh.get('layer') or group)
    XCAFDoc_DocumentTool.LayerTool_s(main).SetLayer(part, words(layer), False)
    material = mesh.get('material')
    density = None
    if material:
        try:
            from mtstudio.kernel import materials
            density = float(materials.get(material).get('density') or 0) or None
        except (ValueError, TypeError):
            density = None
        XCAFDoc_DocumentTool.MaterialTool_s(main).SetMaterial(part, TCollection_HAsciiString(str(material)), TCollection_HAsciiString(str(material)),
                                                               density or 0.0, TCollection_HAsciiString('density'),
                                                               TCollection_HAsciiString('POSITIVE_RATIO_MEASURE'))
    attributes = TDataStd_NamedData.Set_s(part)
    for key in ('label', 'output_port', 'material', 'representation'):
        if mesh.get(key):
            attributes.SetString(TCollection_ExtendedString('mt_' + key), words(mesh[key]))
    for key in ('volume', 'area'):
        if isinstance(mesh.get(key), (int, float)):
            attributes.SetString(TCollection_ExtendedString('mt_' + key), TCollection_ExtendedString(f'{mesh[key]:.9g}'))
    if density and isinstance(mesh.get('volume'), (int, float)):
        attributes.SetString(TCollection_ExtendedString('mt_mass_kg'), TCollection_ExtendedString(f"{mesh['volume'] * density:.6g}"))
    for key, value in {**(mesh.get('properties') or {}), **(mesh.get('attributes') or {})}.items():      # part number, description, finish ...: what the parts list says
        attributes.SetString(words(key), words(value))
    note = mesh.get('note') or mesh.get('summary')
    if note:              # an XCAF note (kept by the native document) and the same text as an attribute (STEP carries attributes, not XCAF notes)
        attributes.SetString(TCollection_ExtendedString('mt_note'), words(note))
        import datetime
        tool = XCAFDoc_DocumentTool.NotesTool_s(main)
        made = tool.CreateComment(TCollection_ExtendedString('LOOM'), TCollection_ExtendedString(datetime.datetime.now().isoformat(timespec='seconds')),
                                  words(note))
        tool.AddNote(made.Label(), part)
    if pmi:      # each kind of PMI on its own: one that cannot be written leaves the others
        done = []
        try:
            done = hole_callouts(main, shape_tool, part, mesh, shape)
        except Exception:
            pass
        try:
            model_notes(main, part, mesh, attributes)
        except Exception:
            pass
        if mesh.get('face_marks'):      # datums, geometric tolerances and finishes on its faces
            from mtstudio.kernel import step_face_marks
            step_face_marks.write(main, shape_tool, part, mesh, shape, attributes)
        hole_dimensions(main, shape_tool, part, shape, skip=done, held=mesh.get('toleranced_rounds') or ())


def _hole_callout_text(record):
    """The callout of a hole record (geometry_holes.add_record) as a drawing would say it: M6x1 tapped, Ø6 H7, counterbore, depth."""
    def mm(metres):
        return f'{metres * 1000:.4g}'
    if record.get('thread'):
        text = f"{record['thread']} tapped"
    elif (record.get('tolerance') or {}).get('class'):
        text = f"Ø{mm(record.get('nominal') or record['diameter'])} {record['tolerance']['class']}"
    else:
        text = f"Ø{mm(record['diameter'])}"
    if record.get('cbore'):
        text += f", counterbore Ø{mm(record['cbore'][0])} depth {mm(record['cbore'][1])}"
    if record.get('csink'):
        text += f", countersink Ø{mm(record['csink'])} x 90°"
    if record.get('slot'):
        text += f", slot {mm(record['slot']['length'])} long"
    text += f", {mm(record['depth'])} deep" if record.get('depth') else ' through'
    return text


def _on_axis(face, start, direction, tolerance):
    """The radius of a cylindrical face whose axis is the line through `start` along `direction`, else None."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Cylinder:
        return None
    cylinder = surface.Cylinder()
    axis = cylinder.Axis()
    d, o = axis.Direction(), axis.Location()
    if abs(abs(d.X() * direction[0] + d.Y() * direction[1] + d.Z() * direction[2]) - 1.0) > 1e-6:
        return None
    gap = (start[0] - o.X(), start[1] - o.Y(), start[2] - o.Z())
    along = gap[0] * d.X() + gap[1] * d.Y() + gap[2] * d.Z()
    off = math.sqrt(max(sum(g * g for g in gap) - along * along, 0.0))
    return cylinder.Radius() if off <= tolerance else None


def hole_callouts(main, shape_tool, part, mesh, shape):
    """Each hole the model made (mesh['holes'], from Hole Wizard and Tapped Hole) as an AP242 diameter dimension on its bore face: the value
    (the nominal size with the fit's tolerance band for a reamed hole) and the callout text as its graphical presentation (a leader from the
    rim), which a reader shows next to the hole. A counterbore gets its own diameter. Returns the faces written."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.TCollection import TCollection_HAsciiString
    from OCP.XCAFDimTolObjects import XCAFDimTolObjects_DimensionObject, XCAFDimTolObjects_DimensionType
    from OCP.XCAFDoc import XCAFDoc_Dimension, XCAFDoc_DocumentTool
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_surface_recipes import faces
    records = [r for r in (mesh.get('holes') or []) if isinstance(r, dict) and r.get('position') and r.get('direction') and r.get('diameter')]
    if not records:
        return []
    dimtol = XCAFDoc_DocumentTool.DimTolTool_s(main)
    every, done = faces(shape), []
    for record in records[:PMI_LIMIT]:
        start = record['position']
        size = math.sqrt(sum(c * c for c in record['direction'])) or 1.0
        direction = [c / size for c in record['direction']]
        found = []
        for face in every:
            radius = _on_axis(face, start, direction, 1e-6 + 1e-3 * record['diameter'])
            if radius is not None and not any(face.IsSame(f) for f in done):
                found.append((radius, face))
        if not found:
            continue
        found.sort(key=lambda row: row[0])
        bore = found[0][0]
        rows = [(face, radius) for radius, face in found if abs(radius - bore) <= 1e-7]
        cbore = [(face, radius) for radius, face in found if record.get('cbore') and abs(2 * radius - record['cbore'][0]) <= 1e-6]
        text = _hole_callout_text(record)
        # a leader from the rim of the hole, out at 45 degrees from the axis, where a reader puts the callout text
        side = gp_Dir(*direction).Crossed(gp_Dir(0, 0, 1) if abs(direction[2]) < 0.9 else gp_Dir(1, 0, 0))
        side = (side.X(), side.Y(), side.Z())
        rim = [s + c * bore for s, c in zip(start, side)]
        reach = max(4 * bore, 0.005)
        tip = [r + reach * (s - d) / math.sqrt(2) for r, s, d in zip(rim, side, direction)]
        for index, (face, radius) in enumerate(rows[:1] + cbore[:1]):
            sub = shape_tool.AddSubShape(part, face)
            if sub.IsNull():
                continue
            dimension = XCAFDimTolObjects_DimensionObject()
            dimension.SetType(XCAFDimTolObjects_DimensionType.XCAFDimTolObjects_DimensionType_Size_Diameter)
            tolerance = record.get('tolerance') or {}
            if index == 0 and 'um' in tolerance:     # a reamed hole: its nominal size and the two deviations of its fit (H7: 0 to +IT, P7: both below)
                dimension.SetValue(MM * (record.get('nominal') or 2 * radius))
                dimension.SetUpperTolValue(MM * tolerance['um'] * 1e-6)
                dimension.SetLowerTolValue(-MM * tolerance.get('lower_um', 0.0) * 1e-6)      # kept as how far BELOW the size: the writer turns the sign for STEP
            else:
                dimension.SetValue(MM * 2 * radius)
            if index == 0:
                dimension.SetPlane(gp_Ax2(gp_Pnt(*[MM * c for c in rim]), gp_Dir(*direction)))
                dimension.SetPointTextAttach(gp_Pnt(*[MM * c for c in tip]))
                dimension.SetPresentation(BRepBuilderAPI_MakeEdge(gp_Pnt(*[MM * c for c in rim]), gp_Pnt(*[MM * c for c in tip])).Edge(), TCollection_HAsciiString(text))
            label = dimtol.AddDimension()
            XCAFDoc_Dimension.Set_s(label).SetObject(dimension)
            dimtol.SetDimension(sub, label)
        done += [face for face, _ in rows] + [face for face, _ in cbore]
    return done


def model_notes(main, part, mesh, attributes):
    """The notes a drawing of the part would carry (sheet thickness and bend radius, wall thickness, fillet and chamfer sizes, standard
    parts: drawing_features) as numbered user attributes mt_pmi_note_1.. (STEP carries those) and as XCAF notes (the native document keeps
    those; the STEP writer does not write XCAF notes, and a note written as a Location_None dimension is not read back). Returns the notes."""
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    try:
        from mtstudio.kernel.drawing_features import extract
        found = extract([mesh]) if mesh.get('build') else {'features': []}
    except Exception:
        return []
    notes = []
    for feature in found['features']:
        for note in feature.get('notes') or ():
            if note not in notes:
                notes.append(note)
    if not notes:
        return []
    import datetime
    tool = XCAFDoc_DocumentTool.NotesTool_s(main)
    stamp = TCollection_ExtendedString(datetime.datetime.now().isoformat(timespec='seconds'))
    for number, note in enumerate(notes, 1):
        attributes.SetString(TCollection_ExtendedString(f'mt_pmi_note_{number}'), words(note))
        tool.AddNote(tool.CreateComment(TCollection_ExtendedString('LOOM'), stamp, words(note)).Label(), part)
    return notes


def hole_dimensions(main, shape_tool, part, shape, skip=(), held=()):
    """The diameter of each cylindrical face (a hole or a pin) as an AP242 semantic dimension on that face: how many were written. Faces in
    `skip` (already written with their callout by hole_callouts) are left out."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.gp import gp_Lin, gp_Pnt
    from OCP.XCAFDimTolObjects import XCAFDimTolObjects_DimensionObject, XCAFDimTolObjects_DimensionType
    from OCP.XCAFDoc import XCAFDoc_Dimension, XCAFDoc_DocumentTool
    from mtstudio.kernel.geometry_surface_recipes import faces
    dimtol = XCAFDoc_DocumentTool.DimTolTool_s(main)
    written, seen = 0, list(skip)
    for face in faces(shape):
        if written >= PMI_LIMIT:
            break
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cylinder or any(face.IsSame(f) for f in seen):
            continue
        if surface.LastUParameter() - surface.FirstUParameter() < math.pi:   # a fillet's quarter round is a radius, not a hole or pin diameter
            continue
        seen.append(face)
        sub = shape_tool.AddSubShape(part, face)
        if sub.IsNull():
            continue
        label = dimtol.AddDimension()
        dimension = XCAFDimTolObjects_DimensionObject()
        dimension.SetType(XCAFDimTolObjects_DimensionType.XCAFDimTolObjects_DimensionType_Size_Diameter)
        dimension.SetValue(MM * 2 * surface.Cylinder().Radius())
        line = surface.Cylinder().Axis()
        for row in held:      # the tolerance the model gives this size (drawing_tolerances.rounds, audit DM-095)
            if abs(row['radius'] - surface.Cylinder().Radius()) < 1e-8 and gp_Lin(line).Distance(gp_Pnt(*row['centre'])) < 1e-6:
                dimension.SetUpperTolValue(MM * row['upper_m'])
                dimension.SetLowerTolValue(-MM * row['lower_m'])
                break
        XCAFDoc_Dimension.Set_s(label).SetObject(dimension)
        dimtol.SetDimension(sub, label)
        written += 1
    return written


def step_contents(path):
    """What a STEP file says about its parts beyond the geometry (for checks and round trips): layers, materials, user attributes, notes and
    dimensions, read with the AP242 modes of STEPCAFControl_Reader on."""
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    application, document = _document()
    reader = STEPCAFControl_Reader()
    for mode in ('SetColorMode', 'SetNameMode', 'SetLayerMode', 'SetMatMode', 'SetGDTMode', 'SetPropsMode', 'SetMetaMode', 'SetSHUOMode'):
        if hasattr(reader, mode):
            getattr(reader, mode)(True)
    from mtstudio.kernel.geometry_export import step_units
    with step_units():      # the file's own unit, read in metres (the hole diameters of the PMI included)
        if reader.ReadFile(str(path)) != IFSelect_RetDone or not reader.Transfer(document):
            raise ValueError('The STEP file could not be read')
    main = document.Main()
    shape_tool = XCAFDoc_DocumentTool.ShapeTool_s(main)
    parts = _parts(main, shape_tool)
    layers = label_sequence()
    XCAFDoc_DocumentTool.LayerTool_s(main).GetLayerLabels(layers)
    dimensions = label_sequence()
    XCAFDoc_DocumentTool.DimTolTool_s(main).GetDimensionLabels(dimensions)
    notes = XCAFDoc_DocumentTool.NotesTool_s(main).NbNotes()
    values, pmi = [], []
    for i in range(1, dimensions.Length() + 1):
        from OCP.XCAFDoc import XCAFDoc_Dimension
        label = dimensions.Value(i)
        if label.IsAttribute(XCAFDoc_Dimension.GetID_s()):
            item = XCAFDoc_Dimension.Set_s(label).GetObject()      # Set_s hands back the attribute already there
            values.append(item.GetValue())
            text = item.GetPresentationName()
            row = {'type': str(item.GetType()).rsplit('_', 1)[-1], 'value': item.GetValue(), 'text': text.ToCString() if text is not None else ''}
            if item.IsDimWithPlusMinusTolerance():
                row['upper'], row['lower'] = item.GetUpperTolValue(), -item.GetLowerTolValue() or 0.0      # both as deviations: below the size is negative
            pmi.append(row)
    from mtstudio.kernel.step_face_marks import read
    tolerances, datums = read(main)
    return {'tolerances': tolerances, 'datums': datums, 'parts': [{k: v for k, v in p.items() if k != 'shape'} for p in parts], 'layer_count': layers.Length(), 'dimensions': values, 'pmi': pmi,
            'notes': notes}


# ---------------------------------------------------------------- VRML (E4)
def export_vrml(compound, deflection=0.0005):
    """VRML 2.0 (.wrl) of the shapes, triangulated finely enough for viewing (VrmlAPI_Writer)."""
    import os
    import tempfile
    from OCP.VrmlAPI import VrmlAPI_Writer
    from mtstudio.kernel.kernel_options import triangulate
    triangulate(compound, deflection, 0.2)
    handle, path = tempfile.mkstemp(suffix='.wrl')
    os.close(handle)
    try:
        writer = VrmlAPI_Writer()
        if not writer.Write(compound, path, 2):
            raise ValueError('The VRML file could not be written')
        with open(path, 'rb') as stream:
            return stream.read()
    finally:
        os.unlink(path)


def export_brep(compound):
    """Open CASCADE's own BREP text format: exact, every curve and surface as OCC holds it (read back with Import BREP)."""
    import os
    import tempfile
    from OCP.BRepTools import BRepTools
    handle, path = tempfile.mkstemp(suffix='.brep')
    os.close(handle)
    try:
        if not BRepTools.Write_s(compound, path):
            raise ValueError('The BREP file could not be written')
        with open(path, 'rb') as stream:
            return stream.read()
    finally:
        os.unlink(path)


def vrml_triangles(data):
    """How many triangles a VRML 2.0 file holds (its coordIndex lists), for checks."""
    import re
    text = data.decode('utf-8', errors='replace')
    count = 0
    for block in re.findall(r'coordIndex\s*\[([^\]]*)\]', text):
        numbers = [int(n) for n in re.findall(r'-?\d+', block)]
        polygon = 0
        for n in numbers:
            if n == -1:
                count += max(0, polygon - 2)
                polygon = 0
            else:
                polygon += 1
    return count


def unit_scale(shape, factor):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Pnt, gp_Trsf
    move = gp_Trsf()
    move.SetScale(gp_Pnt(0, 0, 0), factor)
    return moved_shape(shape, move)

