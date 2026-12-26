"""Bake the models of the web page (ui/page): real geometry from the kernel, at a few values of one number, small enough for a web page.

    .venv/Scripts/python ui/tools/bake_model_page.py [Table ToolBox ...]

Run it again when one of these models changes. Each model is built once per value of its slider, by the same code the Studio uses. A shape
that only moves between two values is stored once and placed by a matrix (the kernel's own `placement`), so the page can never show a
movement the model does not have. Triangles are coarser than in the Studio. Writes ui/page/data/<Model>.json and index.json.
"""
from __future__ import annotations

import base64
import json
import re
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
OUT = REPO / 'ui' / 'page' / 'data'
LIBRARY = REPO / 'model_library'

FILES = {'Table': 'TableAssembly'}   # a model whose file is not named after its project

# name, title, one line, what the slider is called, and its stops: the parameters each stop sets, written as in the file
MODELS = [
    ('GasTurbine', 'Gas turbine', 'Lift the upper casing off and turn the rotor. Every fourth blade is drawn, every eighth with the casing on.', 'Casing and rotor',
     [{'casing': '"closed"', 'rotorAngle': '0 deg'}, *({'casing': '"open"', 'rotorAngle': f'{a} deg'} for a in range(0, 61, 10))], 1),
    ('Table', 'Table', 'A longer top, and the legs move with it.', 'Table length', [{'tableLength': f'{v} m'} for v in ('1.2', '1.4', '1.6', '1.8', '2.0', '2.2', '2.4')], 2),
    ('ToolBox', 'Tool box', 'The lids turn and the trays swing out on their link arms. The tools ride along.', 'Open the box',
     [{'lidAngle': f'{a} deg', 'openFraction': f} for a, f in ((0, '0'), (35, '0'), (70, '0'), (105, '0'), (105, '0.25'), (105, '0.5'), (105, '0.75'), (105, '1'))], 7),
    ('FoldingScooter', 'Folding scooter', 'One angle folds the column down. The cables are drawn again to follow.', 'Fold angle', [{'foldAngle': f'{a} deg'} for a in range(0, 81, 10)], 0),
    ('RoadBike', 'Road bike', 'A longer stem moves the handlebar out. The tape, light, bell, hoses and cables follow.', 'Stem length', [{'stemReach': f'{v} m'} for v in ('0.08', '0.09', '0.10', '0.11', '0.12')], 2),
    ('PaperPlane', 'Paper plane', 'One sheet, folded. The wing span is one number.', 'Wing span', [{'span': f'{v} m'} for v in ('0.08', '0.10', '0.12', '0.14', '0.16', '0.18', '0.20')], 2),
]


def with_values(source: str, values: dict) -> str:
    for name, value in values.items():
        source, found = re.subn(rf'(parameter \w+ {name} domain \[[^\]]*\] default )[^;]+;', lambda m: f'{m.group(1)}{value};', source)
        if found != 1:
            raise SystemExit(f'{name}: {found} parameter lines found, expected one')
    return source


def triangles_of(shape, size: float):
    """The shape's triangles at a web page's detail: a fresh copy, so the Studio's own finer triangles are neither used nor changed."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    copy = BRepBuilderAPI_Copy(shape, True, False).Shape()
    BRepMesh_IncrementalMesh(copy, max(size * 0.004, 2e-5), False, 0.6, True)
    points, faces = [], []
    walk = TopExp_Explorer(copy, TopAbs_FACE)
    while walk.More():
        face, place = TopoDS.Face(walk.Current()), TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, place)
        if mesh is not None:
            start, move = len(points), place.Transformation()
            for i in range(1, mesh.NbNodes() + 1):
                p = mesh.Node(i).Transformed(move)
                points.append((p.X(), p.Y(), p.Z()))
            turned = face.Orientation() == TopAbs_REVERSED
            for i in range(1, mesh.NbTriangles() + 1):
                a, b, c = mesh.Triangle(i).Get()
                faces.append((start + a - 1, start + (c if turned else b) - 1, start + (b if turned else c) - 1))
        walk.Next()
    return np.array(points, float), np.array(faces, np.int64)


def text(array) -> str:
    return base64.b64encode(array.tobytes()).decode()


def bake(name, title, line, slider, stops, start):
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    relative = f'User Library/{name}/{FILES.get(name, name)}.mt'
    source = (LIBRARY / relative).read_text(encoding='utf-8')
    shapes, index, states, colours, count = [], {}, [], [], 0
    for values in stops:
        result = evaluate_library_workspace(LIBRARY, {'source_path': relative, 'source': with_values(source, values)})
        meshes = (result.get('wireframe') or {}).get('meshes')
        if not meshes or result.get('warnings'):
            raise SystemExit(f'{name} {values}: {result.get("warnings") or "nothing built"}')
        row = []
        for mesh in meshes:
            place = mesh.get('placement') or {}
            matrix = np.array(place['m'], float).reshape(-1, 4)[:3] if place.get('m') else np.eye(4)[:3]
            key = place.get('mesh') or json.dumps(mesh['vertices'][:40]) + str(len(mesh['vertices'])) + str(mesh.get('volume'))
            if key not in index:
                own = np.asarray(mesh['vertices'], float)
                points, faces = triangles_of(shape_of(mesh), float(np.ptp(own, axis=0).max())) if 'build' in mesh else (own, np.asarray(mesh['triangles'], np.int64))
                points = (points - matrix[:, 3]) @ np.linalg.inv(matrix[:, :3]).T
                low, span = points.min(axis=0), max(float(np.ptp(points, axis=0).max()), 1e-9)
                index[key] = len(shapes)
                shapes.append({'low': [round(float(x), 7) for x in low], 'span': round(span, 7), 'p': text(np.round((points - low) / span * 65535).astype('<u2')),
                               'i': text(faces.astype('<u2' if len(points) < 65536 else '<u4')), 'n': len(points)})
                count += len(faces)
            colour = mesh.get('color') or '#9aa4ad'
            if colour not in colours:
                colours.append(colour)
            row.append([index[key], colours.index(colour), *[round(float(x), 6) for x in matrix.flatten()]])
        states.append(row)
        print(f'  {values}: {len(row)} bodies, {len(shapes)} shapes so far', flush=True)
    data = {'name': name, 'title': title, 'line': line, 'slider': slider, 'start': start, 'stops': stops, 'path': relative, 'source': source, 'colours': colours, 'shapes': shapes, 'states': states}
    path = OUT / f'{name}.json'
    path.write_text(json.dumps(data, separators=(',', ':')), encoding='utf-8', newline='\n')
    print(f'{name}: {count} triangles, {path.stat().st_size / 1e6:.2f} MB')


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for row in MODELS:
        if len(sys.argv) < 2 or row[0] in sys.argv[1:]:
            bake(*row)
    (OUT / 'index.json').write_text(json.dumps([{'name': n, 'title': t} for n, t, *_ in MODELS], indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
