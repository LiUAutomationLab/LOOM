"""Bake the ToolBox film for the Start screen: the box, its tools packed in compartment by compartment, and the box closing and opening again.

    python ui/tools/bake_pack_film.py [--library model_library] [--model "User Library/ToolBox/ToolBox.mt"]

It reads everything from the model itself, so the film can never say something the model does not:
  * the compartments are the model's own `// ---- name: caption` comments;
  * a tool is a `module <Project>.Parts.<Folder>.<Class> name;` line; its comment is the `//` line above it, and its parts are the outputs whose
    placement module takes `name.<part>` (hammerHead.solid = hammer.head), so code, caption, library file and triangles always match;
  * the opening is real: the model is built again at several values of `openFraction` and `lidAngle`, and each part's move between them
    is stored as one rigid transform (found from its own vertices), so the film plays the true motion without repeating the triangles.
Positions are whole millimetres in 16-bit integers and indices 16-bit, base64 in the JSON (the model is built to 1 mm already).

Writes ui/public/showcase/<Model>-film.json and puts the entry in ui/public/showcase/index.json (other entries are kept).
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from pathlib import Path

import numpy as np

UI = Path(__file__).resolve().parents[1]
REPO = UI.parent
sys.path.insert(0, str(REPO))

POSES = [0.0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1.0]   # 0 closed, 0.5 lids open with trays in, 1 open (the model's own default)
LID_OPEN = 105.0


def pose_parameters(s: float) -> dict:
    """Lids open in the first half, trays swing out in the second: closing runs it backwards."""
    return {'lidAngle': round(LID_OPEN * min(1.0, 2 * s), 4), 'openFraction': round(max(0.0, 2 * s - 1), 4)}


def with_parameters(source: str, values: dict) -> str:
    out = re.sub(r'(parameter Real openFraction domain \[0,1\] default )[0-9.]+', lambda m: m.group(1) + repr(values['openFraction']), source)
    out = re.sub(r'(parameter Angle lidAngle domain \[0 deg,180 deg\] default )[0-9.]+( deg)', lambda m: m.group(1) + repr(values['lidAngle']) + m.group(2), out)
    if out.count(repr(values['openFraction'])) == 0:
        raise SystemExit('openFraction default not found in the model: the film needs it')
    return out


def build(root: Path, relative: str, source: str) -> dict:
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    meshes = evaluate_library_workspace(root, {'source_path': relative, 'source': source})['wireframe']['meshes']
    return {mesh['id']: mesh for mesh in meshes}


def rigid(base: np.ndarray, moved: np.ndarray) -> tuple[list, float]:
    """The rotation and translation taking base to moved (Kabsch), as 12 numbers (3x3 row major, then t), and the worst vertex error in metres."""
    a, b = base.mean(axis=0), moved.mean(axis=0)
    h = (base - a).T @ (moved - b)
    u, _, vt = np.linalg.svd(h)
    d = np.sign(np.linalg.det(vt.T @ u.T))
    r = vt.T @ np.diag([1.0, 1.0, d]) @ u.T
    t = b - r @ a
    error = float(np.abs((base @ r.T + t) - moved).max()) if len(base) else 0.0
    return [round(float(x), 6) for x in [*r.flatten(), *t]], error


def read_tools(source: str, outputs: dict) -> tuple[list, list, dict]:
    """The compartments, the tools in source order, and the box: what each is called, its code, and which outputs are its parts."""
    lines = source.splitlines()
    sections, tools, section = [], [], None
    placements = {}   # placement module -> the module it takes its solid(s) from
    for line in lines:
        found = re.match(r'\s*(\w+)\.(solid|solids|items)\s*=\s*(\w+)\.\w+', line)
        if found:
            placements.setdefault(found.group(1), found.group(3))
    box = None
    for number, line in enumerate(lines):
        heading = re.match(r'\s*// ----\s*([^:]+):\s*(.*)$', line)
        if heading:
            section = {'name': heading.group(1).strip(), 'caption': heading.group(2).strip()}
            sections.append(section)
            continue
        module = re.match(r'\s*module\s+(\w+)\.(?:library|Parts|Assemblies)\.(?:\w+\.)?(\w+)\s+(\w+)\s*;', line)
        if not module:
            continue
        project, cls, name = module.groups()
        above = lines[number - 1].strip() if number else ''
        comment = above[2:].strip() if above.startswith('//') and not above.startswith('// ----') else ''   # a compartment heading is not the tool's own comment
        if not comment:   # no comment of its own: its class name in words (SpiritLevel -> Spirit level); the compartment is shown beside it
            comment = re.sub(r'(?<!^)(?=[A-Z])', ' ', cls).lower().capitalize()
        code = [line.strip()]
        for follow in lines[number + 1: number + 12]:   # the first lines that place it: what the reader sees typed
            if re.match(r'\s*(//|$)', follow):
                break
            code.append(follow.strip())
            if len(code) >= 4:
                break
        entry = {'name': name, 'cls': cls, 'file': f'{cls}.mt', 'comment': comment, 'code': ([f'// {comment}'] if comment else []) + code,
                 'section': section['name'] if section else '', 'outputs': []}
        if section is None and box is None:
            box = entry
        else:
            tools.append(entry)
    by_name = {tool['name']: tool for tool in tools}
    for output, target in outputs.items():
        owner = target.split('.')[0]
        if box and owner == box['name']:
            box['outputs'].append(output)
            continue
        hop, seen = owner, set()
        while hop in placements and hop not in by_name and hop not in seen:
            seen.add(hop)
            hop = placements[hop]
        if hop in by_name:
            by_name[hop]['outputs'].append(output)
    return sections, [tool for tool in tools if tool['outputs']], box


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--library', default=str(REPO / 'model_library'))
    parser.add_argument('--model', default='User Library/ToolBox/ToolBox.mt')
    parser.add_argument('--title', default='Tool box')
    args = parser.parse_args()
    root, relative = Path(args.library), args.model
    source = (root / relative).read_text(encoding='utf-8')
    outputs = dict(re.findall(r'output\s+[\w<>]+\s+(\w+)\s+source\s+algorithm\.([\w.]+)\s*;', source))
    sections, tools, box = read_tools(source, outputs)

    poses = []
    for s in POSES:
        values = pose_parameters(s)
        poses.append(build(root, relative, with_parameters(source, values)))
        print(f'pose {s}: {values}, {len(poses[-1])} meshes')
    base = poses[-1]                                   # the open box is the shape stored; the other poses are transforms of it
    ids = list(base)
    output_of = lambda mesh: re.sub(r'\s+\d+$', '', mesh.get('label') or '')
    meshes, index_of = [], {}
    for at, mesh_id in enumerate(ids):
        mesh = base[mesh_id]
        points = np.round(np.asarray(mesh['vertices'], dtype=float) * 1000).astype(np.int16)
        faces = np.asarray(mesh['triangles'], dtype=np.uint16)
        meshes.append({'label': mesh.get('label'), 'output': output_of(mesh), 'color': mesh.get('color') or '#9aa4ad',
                       'positions': base64.b64encode(points.tobytes()).decode(), 'indices': base64.b64encode(faces.tobytes()).decode()})
        index_of[mesh_id] = at
    transforms, worst = [], 0.0
    for pose in poses:
        row = []
        for mesh_id in ids:
            moved = pose.get(mesh_id)
            if moved is None or len(moved['vertices']) != len(base[mesh_id]['vertices']):
                raise SystemExit(f'{base[mesh_id].get("label")}: its triangles change between poses, so the opening cannot be stored as a move')
            numbers, error = rigid(np.asarray(base[mesh_id]['vertices'], float), np.asarray(moved['vertices'], float))
            worst = max(worst, error)
            row.append(numbers)
        transforms.append(row)
    print(f'worst vertex off its rigid move: {worst * 1000:.2f} mm')
    if worst > 0.004:
        raise SystemExit('a part does not move rigidly between poses: check the model before baking')

    by_output = {}
    for mesh_id in ids:
        by_output.setdefault(output_of(base[mesh_id]), []).append(index_of[mesh_id])
    pieces = lambda entry: sorted(i for output in entry['outputs'] for i in by_output.get(output, []))
    film = {
        'title': args.title, 'kind': 'pack', 'model': relative,
        'header': [f'// {args.title}', *[line.strip() for line in source.splitlines() if re.match(r'\s*parameter\s', line)][:4]],
        'sections': sections,
        'box': {'name': box['name'], 'file': box['file'], 'code': box['code'], 'meshes': pieces(box)} if box else None,
        'tools': [{key: tool[key] for key in ('name', 'cls', 'file', 'comment', 'code', 'section')} | {'meshes': pieces(tool)} for tool in tools],
        'library': sorted({tool['file'] for tool in tools}),
        'meshes': meshes,
        'poses': {'s': POSES, 'parameters': [pose_parameters(s) for s in POSES], 'transforms': transforms},
    }
    missing = [meshes[i]['label'] for i in range(len(meshes)) if not any(i in t['meshes'] for t in film['tools']) and i not in (film['box'] or {}).get('meshes', [])]
    print(f"{len(tools)} tools in {len(sections)} compartments; box {len(film['box']['meshes'])} meshes; meshes not placed: {missing}")
    name = Path(relative).stem
    out = UI / 'public' / 'showcase' / f'{name}-film.json'
    out.write_text(json.dumps(film, separators=(',', ':')), encoding='utf-8')
    print(f'wrote {out} ({out.stat().st_size / 1e6:.2f} MB)')
    index_path = UI / 'public' / 'showcase' / 'index.json'
    index = json.loads(index_path.read_text(encoding='utf-8'))
    models = [row for row in index.get('models', []) if row.get('id') != name]
    chapters = ['Pack it', 'From the library', 'Open it']
    models.append({'id': name, 'title': args.title, 'path': relative, 'film': f'showcase/{name}-film.json', 'kind': 'pack', 'chapters': chapters,
                   'frames': [{'src': '', 'label': chapter} for chapter in chapters]})
    index['models'] = models
    index_path.write_text(json.dumps(index, indent=1), encoding='utf-8')
    print(f'index: {[row["id"] for row in models]}')


if __name__ == '__main__':
    main()
