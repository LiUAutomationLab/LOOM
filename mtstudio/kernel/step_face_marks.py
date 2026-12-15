"""Datums, geometric tolerances and surface finishes of a part in STEP AP242 (audit DM-151), and what a read file holds of them (DM-153)."""
from __future__ import annotations

MM = 1000.0
TYPES = {'straightness': 'Straightness', 'flatness': 'Flatness', 'roundness': 'CircularityOrRoundness', 'cylindricity': 'Cylindricity', 'line profile': 'ProfileOfLine',
         'surface profile': 'ProfileOfSurface', 'parallelism': 'Parallelism', 'perpendicularity': 'Perpendicularity', 'angularity': 'Angularity', 'position': 'Position',
         'concentricity': 'Concentricity', 'symmetry': 'Symmetry', 'runout': 'CircularRunout', 'total runout': 'TotalRunout'}


def write(main, shape_tool, part, mesh, shape, attributes):
    """The marks on the part label: a datum and a tolerance on their face, a finish as a user attribute (STEP has no finish record every reader takes). Returns how many."""
    from OCP import XCAFDimTolObjects as tol
    from OCP.TCollection import TCollection_ExtendedString, TCollection_HAsciiString
    from OCP.XCAFDoc import XCAFDoc_Datum, XCAFDoc_DocumentTool, XCAFDoc_GeomTolerance
    from mtstudio.kernel.geometry_construct import picked_face
    from mtstudio.kernel.geometry_exchange_tools import label_sequence, words
    from mtstudio.kernel.geometry_face_marks import lost
    marks = [mark for mark in mesh.get('face_marks') or [] if mark not in lost(shape, mesh['face_marks'])]
    tool, written = XCAFDoc_DocumentTool.DimTolTool_s(main), 0
    face = lambda mark: shape_tool.AddSubShape(part, picked_face(shape, mark['point'], mark.get('facing')))
    where = {mark['letter']: mark for mark in marks if mark['kind'] == 'datum'}
    used = set()

    def datum(letter, condition, position, tolerance):
        label = tool.AddDatum()
        item = tol.XCAFDimTolObjects_DatumObject()
        item.SetName(TCollection_HAsciiString(letter))
        item.SetPosition(position)
        if condition:
            single = tol.XCAFDimTolObjects_DatumSingleModif
            kind = 'MaximumMaterialRequirement' if condition == 'M' else 'LeastMaterialRequirement'
            modifiers = item.GetModifiers()
            modifiers.Append(getattr(single, 'XCAFDimTolObjects_DatumSingleModif_' + kind))
            item.SetModifiers(modifiers)
        XCAFDoc_Datum.Set_s(label).SetObject(item)
        shapes = label_sequence()
        shapes.Append(face(where[letter]))
        tool.SetDatum(shapes, label)
        if tolerance is not None:
            tool.SetDatumToGeomTol(label, tolerance)
        used.add(letter)
    for mark in marks:
        if mark['kind'] != 'gdt':
            continue
        label = tool.AddGeomTolerance()
        item = tol.XCAFDimTolObjects_GeomToleranceObject()
        item.SetType(getattr(tol.XCAFDimTolObjects_GeomToleranceType, 'XCAFDimTolObjects_GeomToleranceType_' + TYPES[mark['characteristic']]))
        item.SetValue(MM * mark['value'])
        if mark['zone'] == 'diameter':
            item.SetTypeOfValue(tol.XCAFDimTolObjects_GeomToleranceTypeValue.XCAFDimTolObjects_GeomToleranceTypeValue_Diameter)
        if mark['material']:
            item.SetMaterialRequirementModifier(getattr(tol.XCAFDimTolObjects_GeomToleranceMatReqModif, 'XCAFDimTolObjects_GeomToleranceMatReqModif_' + mark['material']))
        XCAFDoc_GeomTolerance.Set_s(label).SetObject(item)
        tool.SetGeomTolerance(face(mark), label)
        for position, text in enumerate(mark['datums'], 1):
            if text.split('(')[0] in where:
                datum(text.split('(')[0], text[-2] if '(' in text else '', position, label)
        written += 1
    for letter in where:
        if letter not in used:
            datum(letter, '', 1, None)
        written += 1
    for number, mark in enumerate((mark for mark in marks if mark['kind'] == 'finish'), 1):
        x, y, z = (f'{MM * c:.3f}'.rstrip('0').rstrip('.') for c in mark['point'])
        attributes.SetString(TCollection_ExtendedString(f'mt_pmi_finish_{number}'), words(f"Surface finish {mark['text']} {mark['process']}".strip() + f' on the face at {x}, {y}, {z} mm'))
        written += 1
    return written


def read(main):
    """[{'type', 'value' (metres), 'diameter', 'datums', 'text'}] of the geometric tolerances and [letters] of the datums in a read document."""
    from OCP.XCAFDoc import XCAFDoc_Datum, XCAFDoc_DocumentTool, XCAFDoc_GeomTolerance
    from mtstudio.kernel.geometry_exchange_tools import label_sequence
    from mtstudio.kernel.geometry_face_marks import frame_text
    tool = XCAFDoc_DocumentTool.DimTolTool_s(main)
    names = {value: key for key, value in TYPES.items()}
    labels, rows, letters = label_sequence(), [], []
    tool.GetGeomToleranceLabels(labels)

    def letter_of(label):
        name = XCAFDoc_Datum.Set_s(label).GetObject().GetName() if label.IsAttribute(XCAFDoc_Datum.GetID_s()) else None
        return name.ToCString() if name is not None else ''
    for i in range(1, labels.Length() + 1):
        label = labels.Value(i)
        if not label.IsAttribute(XCAFDoc_GeomTolerance.GetID_s()):
            continue
        item = XCAFDoc_GeomTolerance.Set_s(label).GetObject()
        kind = names.get(str(item.GetType()).rsplit('_', 1)[-1].rstrip('>').split(':')[0].strip(), 'tolerance')
        held = label_sequence()
        tool.GetDatumOfTolerLabels_s(label, held)
        datums = [letter_of(held.Value(k)) for k in range(1, held.Length() + 1)]
        round_zone = str(item.GetTypeOfValue()).find('_Diameter') >= 0
        material = next((word for word in ('M', 'L') if f'MatReqModif_{word}' in str(item.GetMaterialRequirementModifier())), '')
        rows.append({'type': kind, 'value': item.GetValue(), 'diameter': round_zone, 'datums': datums,
                     'text': frame_text(kind, item.GetValue(), 'diameter' if round_zone else 'width', material, [(d, '') for d in datums]) if kind != 'tolerance' else ''})
    labels = label_sequence()
    tool.GetDatumLabels(labels)
    for i in range(1, labels.Length() + 1):
        letter = letter_of(labels.Value(i))
        if letter and letter not in letters:
            letters.append(letter)
    return rows, letters


WORDS = ('GEOMETRIC_TOLERANCE', 'DATUM_FEATURE', 'DIMENSIONAL_SIZE', '_TOLERANCE(', 'DIMENSIONAL_LOCATION')


def _on_face(face):
    """(a point inside a face, the outward direction there), or None."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from mtstudio.kernel.geometry_construct import surface_point
    from mtstudio.kernel.geometry_measure import _gap, _vertex
    surface = BRepAdaptor_Surface(face)
    u0, u1, v0, v1 = surface.FirstUParameter(), surface.LastUParameter(), surface.FirstVParameter(), surface.LastVParameter()
    if not all(abs(c) < 1e6 for c in (u0, u1, v0, v1)):
        return None
    for a, b in ((0.5, 0.5), (0.25, 0.25), (0.75, 0.75), (0.25, 0.75), (0.75, 0.25), (0.1, 0.1), (0.9, 0.9), (0.02, 0.5), (0.98, 0.5)):
        p = surface.Value(u0 + a * (u1 - u0), v0 + b * (v1 - v0))
        point = [p.X(), p.Y(), p.Z()]
        if _gap(_vertex(point), face) <= 2e-6:
            return surface_point(face, point)
    return None


def marks_of_file(path):
    """The datums, tolerances and toleranced sizes of a STEP file as marks on the faces they belong to (geometry_face_marks.py), in metres; [] when it has none."""
    text = open(path, 'rb').read()
    if not any(word.encode() in text for word in WORDS):
        return []
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.XCAFDoc import XCAFDoc_Datum, XCAFDoc_Dimension, XCAFDoc_DocumentTool, XCAFDoc_GeomTolerance, XCAFDoc_ShapeTool
    from mtstudio.kernel.geometry_exchange_tools import _document, label_sequence
    from mtstudio.kernel.geometry_export import step_units
    from mtstudio.kernel.geometry_surface_recipes import faces
    _, document = _document()
    reader = STEPCAFControl_Reader()
    reader.SetGDTMode(True)
    with step_units():
        if reader.ReadFile(str(path)) != IFSelect_RetDone or not reader.Transfer(document):
            return []
    main, out = document.Main(), []
    tool = XCAFDoc_DocumentTool.DimTolTool_s(main)

    def place(label):
        first, second = label_sequence(), label_sequence()
        XCAFDoc_DimTolTool_refs(label, first, second)
        for i in range(1, first.Length() + 1):
            for face in faces(XCAFDoc_ShapeTool.GetShape_s(first.Value(i))):
                found = _on_face(face)
                if found:
                    return {'point': list(found[0]), 'facing': list(found[1])}
        return None

    def labels(method):
        found = label_sequence()
        getattr(tool, method)(found)
        return [found.Value(i) for i in range(1, found.Length() + 1)]
    from OCP.XCAFDoc import XCAFDoc_DimTolTool
    XCAFDoc_DimTolTool_refs = XCAFDoc_DimTolTool.GetRefShapeLabel_s
    rows, _ = read(main)
    tolerances = [label for label in labels('GetGeomToleranceLabels') if label.IsAttribute(XCAFDoc_GeomTolerance.GetID_s())]
    letters = set()
    for label in labels('GetDatumLabels'):
        name = XCAFDoc_Datum.Set_s(label).GetObject().GetName() if label.IsAttribute(XCAFDoc_Datum.GetID_s()) else None
        where = place(label) if name is not None else None
        if where and name.ToCString() not in letters:
            letters.add(name.ToCString())
            out.append({'kind': 'datum', 'letter': name.ToCString(), 'text': name.ToCString(), 'round': False, 'axis': None, 'from_file': True, **where})
    for label, row in zip(tolerances, rows):
        where = place(label)
        if where and row['text']:
            out.append({'kind': 'gdt', 'characteristic': row['type'], 'value': row['value'], 'zone': 'diameter' if row['diameter'] else 'width', 'material': '(M)' in row['text'] and 'M' or '(L)' in row['text'] and 'L' or '',
                        'datums': [letter for letter in row['datums'] if letter], 'text': row['text'], 'round': False, 'axis': None, 'from_file': True, **where})
    for label in labels('GetDimensionLabels'):
        if not label.IsAttribute(XCAFDoc_Dimension.GetID_s()):
            continue
        item = XCAFDoc_Dimension.Set_s(label).GetObject()
        said = item.GetPresentationName()
        where = place(label)
        if where is None or not (item.IsDimWithPlusMinusTolerance() or said is not None and said.ToCString().strip()):
            continue      # a plain size says nothing the shape does not
        size = ('\u00d8' if 'Diameter' in str(item.GetType()) else 'R' if 'Radius' in str(item.GetType()) else '') + f'{item.GetValue() * MM:.4f}'.rstrip('0').rstrip('.')
        if item.IsDimWithPlusMinusTolerance():
            size += f' {item.GetUpperTolValue() * MM:+.4g} {-item.GetLowerTolValue() * MM:+.4g}'
        out.append({'kind': 'size', 'text': said.ToCString().strip() if said is not None and said.ToCString().strip() else size, 'round': False, 'axis': None, 'from_file': True, **where})
    return out


_HELD: dict = {}


def onto(solid, path, digest):
    """An imported solid with what its file says about its faces (DM-153). Only what lies on the solid: in a file of several parts the rest belongs to the others."""
    from mtstudio.kernel.geometry_face_marks import lost
    from mtstudio.kernel.geometry_kernel import shape_of
    if digest not in _HELD:
        try:
            _HELD[digest] = marks_of_file(path)
        except Exception:      # a file whose notes cannot be read still gives its shape
            _HELD[digest] = []
        while len(_HELD) > 64:
            _HELD.pop(next(iter(_HELD)))
    marks = _HELD[digest]
    if not marks:
        return solid
    off = lost(shape_of(solid), marks)
    kept = [mark for mark in marks if mark not in off]
    return {**solid, 'face_marks': [*(solid.get('face_marks') or []), *kept]} if kept else solid
