"""Put the CATIA names of the fasteners into Fasteners.json.

    python tools/step_fastener_names.py "<assembly>.stp" "<Fasteners.json>"

In the STEP file each fastener is an open shell named by its catalogue designation and instance number (ZCV4-04.1743). The names are read from the
file text and matched to the fasteners in the order tools/step_fasteners.py found them; the match is checked by comparing every shell's face
count with the shell it names, and nothing is written when the two do not agree. Each instance gets `name` ("ZCV4-04.1743") and `designation`
("ZCV4-04"), and the file lists the designations.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import step_parts as sp
from OCP.gp import gp_Trsf
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE, TopAbs_SHELL
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.XCAFDoc import XCAFDoc_DocumentTool


def shell_faces(source):
    """Face counts of the surface-only shells, in the order step_fasteners.py walks them."""
    document = TDocStd_Document(TCollection_ExtendedString('doc'))
    reader = STEPCAFControl_Reader()
    reader.SetNameMode(True)
    reader.ReadFile(source)
    reader.Transfer(document)
    tool = XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    counts = []

    def walk(label):
        for ref in sp._children(label):
            if not tool.IsComponent_s(ref):
                continue
            target = TDF_Label()
            tool.GetReferredShape_s(ref, target)
            if tool.IsAssembly_s(target):
                walk(target)
                continue
            shape = tool.GetShape_s(target)
            if sp._solid_count(shape) == 0:
                shells = TopExp_Explorer(shape, TopAbs_SHELL)
                while shells.More():
                    faces, n = TopExp_Explorer(shells.Current(), TopAbs_FACE), 0
                    while faces.More():
                        n += 1
                        faces.Next()
                    counts.append(n)
                    shells.Next()

    for label in sp._children(tool.BaseLabel()):
        if tool.IsFree_s(label):
            walk(label)
    return counts


def named_shells(path):
    """[(name, face count)] of the surface models in the STEP text, grouped by the representation that lists them, in the file's order."""
    data = Path(path).read_bytes()
    shells = {}
    for m in re.finditer(rb"#(\d+)\s*=\s*OPEN_SHELL\('([^']*)',\s*\(([^)]*)\)\)\s*;", data):
        shells[int(m.group(1))] = (m.group(2).decode('latin-1'), m.group(3).count(b'#'))
    models = {}
    for m in re.finditer(rb"#(\d+)\s*=\s*SHELL_BASED_SURFACE_MODEL\('[^']*',\s*\(#(\d+)\)\)\s*;", data):
        models[int(m.group(1))] = int(m.group(2))
    groups = []
    for m in re.finditer(rb"#\d+\s*=\s*\w*REPRESENTATION\('[^']*',\s*\(([^)]*)\)", data):
        items = [int(x) for x in re.findall(rb'#(\d+)', m.group(1))]
        found = [shells[models[i]] for i in items if i in models and models[i] in shells]
        if found:
            groups.append(found)
    return groups


def main(step, index_path):
    counts = shell_faces(step)
    groups = named_shells(step)
    flat = [row for group in groups for row in group]
    order = None
    for candidate in (groups, groups[::-1]):
        rows = [row for group in candidate for row in group]
        if [faces for _, faces in rows] == counts:
            order = rows
            break
    if order is None:
        raise SystemExit(f'the shell names ({len(flat)}) do not line up with the fasteners ({len(counts)}): nothing written')
    index = json.loads(Path(index_path).read_text(encoding='utf-8'))
    if len(index['instances']) != len(order):
        raise SystemExit(f"{len(index['instances'])} fasteners in the index but {len(order)} names: nothing written")
    for row, (name, _) in zip(index['instances'], order):
        row['name'] = name
        row['designation'] = re.sub(r'\.\d+$', '', name)
    index['designations'] = {}
    for row in index['instances']:
        index['designations'][row['designation']] = index['designations'].get(row['designation'], 0) + 1
    Path(index_path).write_text(json.dumps(index, indent=0), encoding='utf-8')
    print(f"{len(order)} names, {len(index['designations'])} designations")


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
