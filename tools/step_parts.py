"""Split a STEP assembly into one STEP file per distinct solid part, plus an index of every placed instance.

    python tools/step_parts.py ASSEMBLY.stp OUT_DIR

Writes OUT_DIR/<Part>.step (each part in its own coordinates) and OUT_DIR/parts.json:
{"parts": {slug: {"name", "file", "volume_mm3", "size_mm"}}, "instances": [{"part", "ref", "matrix" (3x4, mm)}]}.
Bodies that are not solids (surface-only bodies such as simplified fasteners) are counted and skipped.
"""
import json
import re
import sys
from pathlib import Path

from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TDF import TDF_ChildIterator, TDF_Label
from OCP.TDataStd import TDataStd_Name
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.gp import gp_Trsf
from OCP.Interface import Interface_Static

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtstudio.kernel.occ_compat import bbox_limits  # noqa: E402
from mtstudio.language.mt_names import mt_name  # noqa: E402


def _name(label):
    attribute = TDataStd_Name()
    return attribute.Get().ToExtString() if label.FindAttribute(TDataStd_Name.GetID_s(), attribute) else '?'


def _children(label):
    it, out = TDF_ChildIterator(label, False), []
    while it.More():
        out.append(it.Value())
        it.Next()
    return out


def _solid_count(shape):
    explorer, count = TopExp_Explorer(shape, TopAbs_SOLID), 0
    while explorer.More():
        count += 1
        explorer.Next()
    return count


def _slug(name, ref):
    words = mt_name(name, style='title', prefix='Part', max_len=200)      # a part named by its number (6658K721, McMaster-Carr) becomes Part6658K721
    code = re.search(r'_(\d{4})\.\d+$', ref)
    prefix = 'M' if ref.startswith('1900993-581') else 'P'
    return f'{words}_{prefix}{code.group(1) if code else "x"}'


def _solid_name(transfer, shape):
    solids = TopExp_Explorer(shape, TopAbs_SOLID)
    names = []
    while solids.More():
        entity = transfer.EntityFromShapeResult(solids.Current(), 1)
        if entity and hasattr(entity, 'Name') and entity.Name():
            name = entity.Name().ToCString().strip()
            if name and name not in names:
                names.append(name)
        solids.Next()
    return ' + '.join(names)


def main(source, out_dir, name_source='product'):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    document = TDocStd_Document(TCollection_ExtendedString('doc'))
    reader = STEPCAFControl_Reader()
    reader.SetNameMode(True)
    reader.ReadFile(source)
    reader.Transfer(document)
    tool = XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    parts, instances, slugs, skipped = {}, [], {}, 0
    transfer = reader.Reader().WS().TransferReader()

    def walk(label, placement):
        nonlocal skipped
        for ref in _children(label):
            if not tool.IsComponent_s(ref):
                continue
            target = TDF_Label()
            tool.GetReferredShape_s(ref, target)
            total = placement.Multiplied(tool.GetLocation_s(ref).Transformation())
            if tool.IsAssembly_s(target):
                walk(target, total)
                continue
            add(target, ref, total)

    def add(target, ref, total):
            nonlocal skipped
            shape = tool.GetShape_s(target)
            if _solid_count(shape) == 0:
                skipped += 1
                return
            key = target.Tag()
            if key not in slugs:
                solid_name = _solid_name(transfer, shape) if name_source == 'solid' else ''
                definition = solid_name or _name(target)
                slug = mt_name(_slug(definition, _name(ref)), style='keep', prefix='Part', taken=parts, max_len=200, fold=True)
                slugs[key] = slug
                properties = GProp_GProps()
                from mtstudio.kernel.occ_compat import volume_properties
                volume_properties(shape, properties)
                box = Bnd_Box()
                BRepBndLib.Add_s(shape, box)
                x0, y0, z0, x1, y1, z1 = bbox_limits(box)
                writer = STEPControl_Writer()
                Interface_Static.SetCVal_s('write.step.unit', 'MM')
                writer.Transfer(shape, STEPControl_AsIs)
                writer.Write(str(out / f'{slug}.step'))
                parts[slug] = {'name': definition, 'product': _name(target), 'file': f'{slug}.step', 'volume_mm3': round(properties.Mass(), 3),
                               'size_mm': [round(x1 - x0, 3), round(y1 - y0, 3), round(z1 - z0, 3)]}
            matrix = [[total.Value(i, j) for j in (1, 2, 3, 4)] for i in (1, 2, 3)]
            instances.append({'part': slugs[key], 'ref': _name(ref) if hasattr(ref, 'FindAttribute') else str(ref), 'matrix': matrix})

    for label in _children(tool.BaseLabel()):
        if tool.IsFree_s(label):
            if tool.IsAssembly_s(label):
                walk(label, gp_Trsf())
            else:      # a file of a single part: the part itself, where it is
                add(label, label, gp_Trsf())
    (out / 'parts.json').write_text(json.dumps({'source': Path(source).name, 'name_source': name_source, 'parts': parts, 'instances': instances,
                                                'skipped_non_solid_instances': skipped}, indent=1), encoding='utf-8')
    print(f'{len(parts)} parts, {len(instances)} instances, {skipped} non-solid instances skipped')


if __name__ == '__main__':
    main(*sys.argv[1:])
