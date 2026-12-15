"""What the 3D sketch editor asks while it is open (POST /api/sketch/solve with `sketch3d`, audit SK-108 to SK-111).

{sketch3d: true, entities, dimensions, angles, drag?, source_path, source, references: ["base.solid"], picks: ["Pick(...)"]} gives what
kernel.sketch3d.editor_state says: the solved points, the edges as polylines, the freedom left and what conflicts. With
`planes`, `axes` and `marks` name outputs of the model in the same way (work planes, axes and points). With
`click: {solid: "base.solid", kind: "corner" | "edge" | "face", at: [x, y, z], way?}` it gives the picks that click stands for instead.
The parts come from a build of the text on screen; the last few are kept, so a drag asks for no build."""
from __future__ import annotations

import hashlib
import re
import threading
from pathlib import Path

_lock = threading.Lock()
_building = threading.Lock()      # one build at a time: the clicks that come while it runs wait for it and take their part from it
_kept: dict = {}      # (file, text) -> ({solid: the mesh as built}, {other output: its value}), oldest first
KEEP = 4
_PICK = re.compile(r'^\s*Pick\(\s*(.*?)\s*\)\s*$', re.S)
_FACE = re.compile(r'^\s*Face\(\s*"([^"]*)"\s*(?:,(.*))?\)\s*$', re.S)
DATUMS = ('planes', 'axes', 'marks')


def _solids(root: Path, payload: dict, names: list[str], others: tuple[str, ...] = ()) -> tuple[list[dict], list]:
    """The built solids `module.output` of the model on screen, in order, and the values of `others`: outputs that are a plane, an axis or a point."""
    if not names and not others:
        return [], []
    for name in names:
        if not re.fullmatch(r'[A-Za-z_]\w*\.[A-Za-z_]\w*', name):
            raise ValueError(f'{name} is not an output of a feature in this model, so the 3D sketch editor cannot show what is held to it')
    path, source = str(payload.get('source_path') or ''), str(payload.get('source') or '')
    key = (path, hashlib.sha256(source.encode('utf-8')).hexdigest())

    def known():
        with _lock:
            meshes, values = _kept.get(key, ({}, {}))
            if set(names) <= meshes.keys() and set(others) <= values.keys():
                return [meshes[name] for name in names], [values[name] for name in others]
            return None
    found = known()
    if found is None:
        with _building:
            found = known()
            if found is None:
                with _lock:
                    meshes, values = _kept.get(key, ({}, {}))
                made = _built(root, path, source, list(dict.fromkeys([*meshes, *names])), list(dict.fromkeys([*values, *others])))
                with _lock:
                    _kept[key] = made
                    while len(_kept) > KEEP:
                        _kept.pop(next(iter(_kept)))
                found = known() or ([made[0][name] for name in names], [made[1][name] for name in others])
    return found


def _built(root: Path, path: str, source: str, names: list[str], others: list[str]) -> tuple[dict, dict]:
    """One build of the text: {solid: mesh}, {other output: value}."""
    from mtstudio.language.mt_source_document import sections
    from mtstudio.studio.studio_face_makers import _registered
    from mtstudio.studio.studio_source_editing import authored_workspace
    from mtstudio.studio.sketch_memory import linked_value
    signature = next((section for section in sections(source) if section['name'] == 'methodSignature'), None)
    if signature is None:
        raise ValueError('This model has no outputs section to show the part from')
    labels, rows = {}, ''
    for number, name in enumerate(dict.fromkeys(names)):      # an output of its own for each, so its solid is in the build under a known name
        label = f'sketch3dPart{number}'
        while re.search(rf'\b{label}\b', source):
            label += '_'
        labels[name], rows = label, rows + f'\n    output Solid {label} source steps.{name};'
    at = signature['end'] - 1
    workspace = authored_workspace(root, path, source[:at] + rows + '\n' + source[at:])
    if workspace.get('compilation_error'):
        raise ValueError(workspace['compilation_error'])
    wireframe = (workspace.get('geometry') or {}).get('wireframe') or {}
    _registered(wireframe.get('program_trace'))      # which step made each face: what a pick names it by
    found = {}
    for name in names:
        mesh = next((row for row in wireframe.get('meshes') or [] if labels[name] in (row.get('output_port'), row.get('label'))), None)
        if mesh is None:
            raise ValueError(f'{name} did not give a part for the sketch')
        found[name] = mesh
    return found, {name: linked_value(workspace, name) for name in others}


def read_picks(texts: list[str]) -> list[dict]:
    """The entries of a picks list as the kernel takes them, from the words of the MT: Pick(10 mm, 0 mm, 5 mm, 1, 0, 0, "base")."""
    from mtstudio.kernel.sketch import LENGTH_UNITS
    out = []

    def place(words):
        row = []
        for word in words:
            number, unit = re.fullmatch(r'([-+\d.eE]+)\s*([A-Za-z]*)', word).groups()
            row.append(float(number) * (LENGTH_UNITS[unit] if unit else 1.0))
        return row
    for text in texts:
        named = _FACE.match(str(text))      # a face by its name, with a point near it or without
        found = _PICK.match(str(text))
        words = [word.strip() for word in found[1].split(',')] if found else []
        try:
            if named:
                near = [word.strip() for word in (named[2] or '').split(',') if word.strip()]
                if len(near) not in (0, 3):
                    raise ValueError
                out.append({'coordinates': [0.0, 0.0, 0.0], 'named': named[1], **({'near': place(near)} if near else {})})
                continue
            if len(words) not in (3, 4, 6, 7):
                raise ValueError
            row = {'coordinates': place(words[:3])}
            if len(words) > 4:
                row['direction'] = [float(word) for word in words[3:6]]
            if len(words) in (4, 7):
                row['face'] = words[-1].strip('"')
        except (ValueError, AttributeError, KeyError):
            raise ValueError(f'The 3D sketch editor cannot read the pick {text}. Write it as Pick(x mm, y mm, z mm, ...)') from None
        out.append(row)
    return out


def solve_sketch3d(root: Path, payload: dict) -> dict:
    from mtstudio.kernel import sketch3d, sketch3d_links
    click = payload.get('click')
    if click:
        from mtstudio.kernel.geometry_kernel import shape_of
        if click.get('kind') not in sketch3d.PARTS:
            raise ValueError('kind is corner, edge or face')
        solid = _solids(root, payload, [str(click.get('solid') or '')])[0][0]
        return sketch3d_links.picked(shape_of(solid), click['kind'], [float(c) for c in click['at']], click.get('way'))
    entities = [str(row) for row in payload.get('entities') or []]
    links = None
    if any(row.split()[:1] and row.split()[0] in sketch3d.LINKS for row in entities):
        listed = [[str(name) for name in payload.get(key) or []] for key in DATUMS]
        solids, values = _solids(root, payload, [str(name) for name in payload.get('references') or []], tuple(name for names in listed for name in names))
        values = iter(values)
        links = sketch3d_links.finder(solids, read_picks(payload.get('picks') or []), *([next(values) for _ in names] for names in listed))
    return sketch3d.editor_state(entities, payload.get('dimensions') or [], payload.get('angles') or [], links, drag=payload.get('drag'))
