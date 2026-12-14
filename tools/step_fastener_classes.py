"""Fastener classes for an imported assembly: each distinct fastener of the product becomes a class of the project's `fasteners` folder (exact,
read from Fasteners.step), and one group class places every fastener of the product as its own body, listed by type.

    python tools/step_fastener_classes.py "<project folder>" <Project> [assembly.mt [ReferenceProject]]

Needs reference/Fasteners.step and Fasteners.json (from tools/step_fasteners.py). Writes fasteners/<Type>_<Project>.mt for each type and
fasteners/Fasteners_<Project>.mt (one output list per type, one PlaceByMatrix per fastener). With an assembly file, its single `Fasteners` body is
replaced by those lists, so each fastener can be picked on its own and each type is a group, as in a CAD assembly tree.
"""
import json
import math
import re
import sys
from pathlib import Path

import numpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from step_fasteners import frame, vertices
from mtstudio.language.mt_names import name_part


def read_types(step):
    reader = STEPControl_Reader()
    reader.ReadFile(str(step))
    reader.TransferRoots()
    solids, explorer = [], TopExp_Explorer(reader.OneShape(), TopAbs_SOLID)
    while explorer.More():
        props = GProp_GProps()
        from mtstudio.kernel.occ_compat import volume_properties
        volume_properties(explorer.Current(), props)
        if abs(props.Mass()) > 1.0:
            solids.append(explorer.Current())
        explorer.Next()
    return solids


def size_of(solid):
    """(length, diameter) in mm: the extent along the axis of symmetry and the widest extent across it."""
    centre, axes, moments, _ = frame(solid)
    points = (vertices(solid) - centre) @ axes
    extent = points.max(axis=0) - points.min(axis=0)
    pairs = [(abs(moments[0] - moments[1]) / moments[1], 2), (abs(moments[1] - moments[2]) / moments[2], 0)]
    axis = min(pairs)[1]
    across = [extent[i] for i in range(3) if i != axis]
    return float(extent[axis]), float(max(across))




def identifier(text):
    """The designation as the part of a name after a prefix (Fastener_, list_, proto_): ASCII letters and digits with underscores."""
    return name_part(text)


def _text(value):
    return ' '.join(str(value).replace('\\', '/').replace('"', "'").split())


CLASS = '''MT {cls} {{
  descriptor {{ usage Template; }}
  naturalLanguage {{ summary "Fastener {designation} (shape {k}): {diameter:.1f} mm across and {length:.1f} mm long, exact from the product's STEP file; {copies} of this shape in the assembly. Place copies with PlaceByMatrix."; }}
  methodSignature {{
    output Solid solid source algorithm.body.solid;
  }}
  configuration {{ }}
  algorithm {{
    module Geometry.Import.ImportStepCopies body;
    body.path = "User Library/{reference_project}/reference/Fasteners.step";
    body.type = {k};
  }}
}}
'''


def main(project_folder, project, assembly=None, reference_project=None):
    folder = Path(project_folder)
    reference_project = reference_project or project      # a copy can read the STEP files of the project it was made from
    reference = folder.parent / reference_project / 'reference'
    index = json.loads((reference / 'Fasteners.json').read_text(encoding='utf-8'))
    solids = read_types(reference / 'Fasteners.step')
    if len(solids) != len(index['types']):
        raise SystemExit(f'Fasteners.step holds {len(solids)} solids but Fasteners.json lists {len(index["types"])}')
    out = folder / 'fasteners'
    out.mkdir(exist_ok=True)
    for old in out.glob('*.mt'):
        old.unlink()
    usable = [BRepCheck_Analyzer(solid).IsValid() for solid in solids]
    sizes = [size_of(solid) for solid in solids]
    designation_of = []      # the CATIA designation of each shape (tools/step_fastener_names.py puts them in Fasteners.json); else its size
    for k in range(len(solids)):
        found = [row['designation'] for row in index['instances'] if row['type'] == k and row.get('designation')]
        designation_of.append(max(set(found), key=found.count) if found else f'D{round(sizes[k][1] * 10)}_L{round(sizes[k][0] * 10)}')
    bases = [identifier(d) for d in designation_of]
    seen, names = {}, []
    folded = [base.casefold() for base in bases]      # M6X10 and m6x10 are one file on Windows: they count as one designation
    for base, key in zip(bases, folded):      # one designation can have several shapes (its grip lengths): they get letters
        seen[key] = seen.get(key, 0) + 1
        names.append(f'{base}_{chr(96 + seen[key])}' if folded.count(key) > 1 else base)
    for k, name in enumerate(names):
        length, diameter = sizes[k]
        (out / f'Fastener_{name}_{project}.mt').write_text(CLASS.format(cls=f'Fastener_{name}_{project}', designation=_text(designation_of[k]), k=k, diameter=diameter, length=length,
                                                                        copies=index['types'][k]['copies'], reference_project=reference_project), encoding='utf-8', newline='\n')
    group = f'Fasteners_{project}'
    lists, lines_mod, lines_body = [], [], []      # one list per designation: the fasteners of one catalogue part, as a CAD tree groups them
    for k, name in enumerate(names):
        if usable[k]:
            lines_mod.append(f'    module {project}.fasteners.Fastener_{name}_{project} proto_{name};')
            if identifier(designation_of[k]) not in lists:
                lists.append(identifier(designation_of[k]))
    for d in lists:
        lines_body.append(f'    let List<Solid> list_{d} = [];')
    count = {}
    for number, row in enumerate(index['instances'], start=1):
        k = row['type']
        if not usable[k]:
            continue
        d = identifier(row.get('designation') or designation_of[k])
        count[d] = count.get(d, 0) + 1
        m = row['matrix']
        label = f'f{number}'
        if row.get('name'):
            lines_body.append(f'    // {_text(row["name"])}')
        lines_body.append(f'    module Geometry.Operations.PlaceByMatrix {label}; {label}.solid = proto_{names[k]}.solid; '
                          f'{label}.m11 = {m[0][0]:.9f}; {label}.m12 = {m[0][1]:.9f}; {label}.m13 = {m[0][2]:.9f}; {label}.m21 = {m[1][0]:.9f}; {label}.m22 = {m[1][1]:.9f}; {label}.m23 = {m[1][2]:.9f}; '
                          f'{label}.m31 = {m[2][0]:.9f}; {label}.m32 = {m[2][1]:.9f}; {label}.m33 = {m[2][2]:.9f}; {label}.dx = {m[0][3]:.6f} mm; {label}.dy = {m[1][3]:.6f} mm; {label}.dz = {m[2][3]:.6f} mm;')
        lines_body.append(f'    append {label}.solid to list_{d};')
    lines_out = [f'    output List<Solid> Fastener_{d} source algorithm.list_{d};' for d in lists]
    skipped = sum(1 for k in range(len(solids)) if not usable[k])
    text = '\n'.join([f'MT {group} {{', '  descriptor { usage Template; }',
                      f'  naturalLanguage {{ summary "Every fastener of the product as its own body, listed by catalogue designation ({sum(count.values())} fasteners, {len(count)} designations)."; }}',
                      '  methodSignature {'] + lines_out + ['  }', '  configuration { }', '  algorithm {'] + lines_mod + lines_body + ['  }', '}', ''])
    (out / f'{group}.mt').write_text(text, encoding='utf-8', newline='\n')
    if assembly:
        path = Path(assembly)
        source = path.read_text(encoding='utf-8')
        source = re.sub(r'    output (?:Solid Fasteners|List<Solid> Fastener_\w+) source algorithm\.part_Fasteners\.\w+;\n', '', source)
        source = source.replace('  }\n  configuration { }', ''.join(f'    output List<Solid> Fastener_{d} source algorithm.part_Fasteners.Fastener_{d};\n' for d in lists) + '  }\n  configuration { }', 1)
        source = re.sub(r'    module [\w.]+ part_Fasteners;\n', f'    module {project}.fasteners.{group} part_Fasteners;\n', source)
        path.write_text(source, encoding='utf-8', newline='\n')
    print(f'{sum(count.values())} fasteners in {len(count)} lists; {skipped} shapes left out (not valid)')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None, sys.argv[4] if len(sys.argv) > 4 else None)
