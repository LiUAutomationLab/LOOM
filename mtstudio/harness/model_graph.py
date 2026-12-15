"""The open model as a graph of its own, read like the app's pages (docs/harness/19: "the user's model, built while the agent works").

The library graph (help_graph) is the same for everyone: what LOOM and its classes can do. This one is about one model: what is in
front of the person or the agent. It is not stored; it is read from the model's source and one build, and kept by the source's hash, so it
is always the model as it is now, saved or not.

    pages(root, source_path, source=None)    {id: page}: the model, each step (module), each named face, each parameter
    search(words, graph)                     the pages the words name, best first ("top plate" finds the step that makes it)
    open_page(id, graph)                     one page with its links
    report(graph)                            the steps and faces in a few lines (for a prompt)

A step page has its class (linked to the class page the helper and the step agent read: `class:<qualified>`), the inputs it is given,
what it measured after it was built (volume and box, from the build's trace), the steps it feeds and is fed by, and the faces it made. A
face page has its name (base.top), kind, place and area, and the step that made it. A parameter page has its type, default and the steps
that use it. So "thicken the top plate" is: search "top plate", open the step, follow it to its class and its thickness input.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

MODULE = re.compile(r'^\s*module\s+([A-Za-z_][\w.]*)\s+([A-Za-z_]\w*)\s*;', re.M)
BINDING = re.compile(r'^\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*=\s*([^;]+);', re.M)
PARAMETER = re.compile(r'^\s*parameter\s+([\w<>, ]+?)\s+([A-Za-z_]\w*)\b([^;]*);', re.M)
WORD = re.compile(r'[a-z0-9]+')
_cache: dict = {}


def _words(text: str) -> list[str]:
    """Words as a person says them: camelCase, snake_case and a name's number apart (topPlate2: top, plate, 2; extrude12: extrude, 12)."""
    split = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', str(text or ''))
    split = re.sub(r'([A-Za-z])(\d)', r'\1 \2', split)
    return WORD.findall(split.lower().replace('_', ' '))


def pages(root, source_path: str, source: str | None = None, build: bool = True) -> dict:
    """{id: page} for one model. `source` is the text as it is now (the saved file when None). `build` False reads the text only."""
    root = Path(root)
    if source is None:
        source = (root / source_path).read_text(encoding='utf-8-sig')
    key = (str(root), source_path, hashlib.sha256(source.encode('utf-8')).hexdigest(), build)
    if key in _cache:
        return _cache[key]
    graph: dict = {}

    def page(pid, kind, title, text='', **extra):
        return graph.setdefault(pid, {'id': pid, 'kind': kind, 'title': title, 'text': text, 'links': [], **extra})

    def link(a, relation, b, back):
        if a in graph and b in graph and a != b and (relation, b) not in graph[a]['links']:
            graph[a]['links'].append((relation, b))
            graph[b]['links'].append((back, a))

    head = re.search(r'\bMT\s+([A-Za-z_]\w*)', source)
    model = page('model', 'model', head.group(1) if head else Path(source_path).stem, f'The model {source_path}.', source_path=source_path)
    modules = {name: kind for kind, name in MODULE.findall(source)}
    from mtstudio.harness import class_schema as cs
    for name, kind in modules.items():
        try:
            qualified = cs.contract(kind, root)['class']
        except Exception:      # noqa: BLE001  (a project's own class: its name as written)
            qualified = kind
        given = {port: value.strip() for module, port, value in BINDING.findall(source) if module == name}
        shown = '; '.join(f'{port} = {value[:60]}' for port, value in list(given.items())[:12])
        page(f'step:{name}', 'step', name, f'{name} is a {qualified.rsplit(".", 1)[-1]} ({qualified}). Given: {shown}.',
             qualified=qualified, inputs=given, words=' '.join(_words(name) + _words(qualified.rsplit('.', 1)[-1])))
        link('model', 'has step', f'step:{name}', 'in')
    found = re.search(r'\b(?:parameters|configuration)\s*\{(.*?)(?:\b(?:steps|algorithm)\s*\{|\Z)', source, re.S)     # the model's own parameters
    for kind, name, rest in PARAMETER.findall(found.group(1) if found else ''):
        default = re.search(r'\bdefault\s+(.+)$', rest.strip())
        page(f'parameter:{name}', 'parameter', name, f'The parameter {name}: {kind.strip()}' + (f', default {default.group(1).strip()}' if default else '') + '.',
             words=' '.join(_words(name)))
        link('model', 'has parameter', f'parameter:{name}', 'of')
    for module, port, value in BINDING.findall(source):
        for other, _ in re.findall(r'(?<![\w.])([A-Za-z_]\w*)\.([A-Za-z_]\w*)', value):
            if other in modules and other != module:
                link(f'step:{other}', 'feeds', f'step:{module}', 'is fed by')
        for used in re.findall(r'\binputs\.([A-Za-z_]\w*)', value):
            link(f'parameter:{used}', 'used by', f'step:{module}', 'uses')
    if build:
        _built(root, source_path, source, graph, page, link)
    model['text'] += f' {len(modules)} steps.'
    _cache[key] = graph
    if len(_cache) > 32:
        _cache.pop(next(iter(_cache)))
    return graph


def _built(root, source_path, source, graph, page, link) -> None:
    """What one build says: each step's volume and box (the trace) and the part's named faces (part_names)."""
    from mtstudio.harness import part_grade, part_names
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    try:
        result = evaluate_library_workspace(Path(root), {'source_path': source_path, 'source': source})
        measured = part_grade._measure_shapes(part_grade._output_shapes(result), result)
    except Exception as error:   # noqa: BLE001  (a model that does not build still has its steps)
        graph['model']['text'] += f' It does not build: {str(error)[:200]}'
        return
    if measured.get('builds'):
        box = measured.get('box_mm') or []
        graph['model']['text'] += (f" Built: {measured.get('bodies')} bodies, {measured.get('volume_mm3', 0):.0f} mm3, {measured.get('holes') and len(measured['holes']) or 0} "
                                   f"round holes" + (f", x {box[0]:g} to {box[3]:g}, y {box[1]:g} to {box[4]:g}, z {box[2]:g} to {box[5]:g} mm." if len(box) == 6 else '.'))
        graph['model']['measured'] = {key: measured.get(key) for key in ('bodies', 'volume_mm3', 'box_mm')}
    wire = result.get('wireframe') or {}
    for row in wire.get('program_trace') or []:
        name = str(row.get('instance_path') or '').split('.')[-1]
        step = graph.get(f'step:{name}')
        solid = next((value for value in (row.get('outputs') or {}).values() if isinstance(value, dict) and value.get('volume') is not None
                      and value.get('bounds')), None)
        if step and solid and 'size' not in step:
            b = [value * 1000 for value in solid['bounds']]
            step['size'] = [round(b[3] - b[0], 3), round(b[4] - b[1], 3), round(b[5] - b[2], 3)]
            step['text'] += (f' Its result: {solid["volume"] * 1e9:.0f} mm3, x {b[0]:g} to {b[3]:g}, y {b[1]:g} to {b[4]:g}, z {b[2]:g} to {b[5]:g} mm '
                             f'({_where(b)}).')
    meshes = [row for row in wire.get('meshes') or [] if isinstance(row, dict)]
    if not (measured.get('builds') and meshes):
        return
    try:
        faces = part_names.name_faces(meshes[0], steps=part_names.steps_of(result))
    except Exception:   # noqa: BLE001
        return
    for row in faces:
        where = ', '.join(f'{axis} {low:g}' if abs(high - low) < 1e-3 else f'{axis} {low:g} to {high:g}'
                          for axis, low, high in zip('xyz', row.get('low') or row['middle'], row.get('high') or row['middle']))
        fid = f"face:{row['name']}"
        page(fid, 'face', row['name'], f"{row['name']}: the {row['role']} {row['kind']} face of {row['owner']}, {where}, {row['area_mm2']:g} mm2.",
             words=' '.join(_words(row['owner']) + [row['role'], row['kind']]))
        link(f"step:{row['owner']}", 'made face', fid, 'made by')


def _where(box: list) -> str:
    """'flat, low' and the like: what a body's box looks like, in the words a person uses for it (a plate, a post, the top)."""
    size = sorted([box[3] - box[0], box[4] - box[1], box[5] - box[2]])
    shape = 'a plate' if size[0] < 0.25 * size[1] else 'a rod or post' if size[1] < 0.35 * size[2] else 'a block'
    return shape


def search(words: str, graph: dict, limit: int = 8) -> list[dict]:
    """The model's pages the words name, best first: a step's name or class, a face's owner and role, a parameter's name."""
    asked = set(_words(words))
    if not asked:
        return []
    shapes = {'plate': 'a plate', 'post': 'a rod or post', 'rod': 'a rod or post', 'block': 'a block'}
    scored = []
    for p in graph.values():
        own = set(_words(p['title'])) | set((p.get('words') or '').split())
        body = set(_words(p['text']))
        score = 3 * len(asked & own) + len(asked & body)
        score += sum(2 for word in asked if word in shapes and shapes[word] in p['text'])
        if score:
            scored.append((-score, len(p['text']), p['id']))
    return [{'id': pid, 'kind': graph[pid]['kind'], 'title': graph[pid]['title']} for _, _, pid in sorted(scored)[:limit]]


def open_page(pid: str, graph: dict) -> dict | None:
    """One page of the model with its links (the class page id is the library graph's, so the walk goes on into the library)."""
    p = graph.get(pid)
    if p is None:
        return None
    out = {'id': p['id'], 'kind': p['kind'], 'title': p['title'], 'text': p['text'][:1500]}
    links: dict = {}
    for relation, target in p['links']:
        links.setdefault(relation, []).append(f"{graph[target]['title']} [{target}]")
    if p.get('qualified'):
        links['class'] = [f"{p['qualified']} [class:{p['qualified']}]"]
    out['links'] = links
    return out


def report(graph: dict, limit: int = 30) -> str:
    """The model in a few lines: its steps with what each makes, then its faces."""
    lines = [graph['model']['text']] if 'model' in graph else []
    for p in [p for p in graph.values() if p['kind'] == 'step'][:limit]:
        lines.append(f"- {p['text'][:240]}")
    faces = [p for p in graph.values() if p['kind'] == 'face']
    if faces:
        lines.append('Faces: ' + '; '.join(p['text'][:120] for p in faces[:limit]))
    return '\n'.join(lines)
