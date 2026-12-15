"""Agents for drawings (MT_DRAWINGS.md section 9): planner, dimensioner and notes writer, and the round-trip check.

The rule of MT_DOCUMENTS.md section 10 holds: an agent writes structure, the kernel writes values. Each agent is a local
model (Ollama) that answers in a fixed JSON shape with choices from closed lists or names taken from the model's own
face list; it never types a measurement. Every answer becomes an edit of the drawing source, applied to a copy, drawn,
and judged by the deterministic checks (the redraw test and the layout checker): an edit is offered only if it does not
make either worse and improves what it was for. Nothing is saved: a person applies a proposal and saves the drawing.

`chat` is the model call, `chat(system, user) -> text`; it is injectable so tests and other back ends can stand in.

The round trip (section 5.0, item 4) asks a reader to rebuild the part from the sheet's dimension texts alone, as a person
would read the sheet, and compares the rebuilt solid with the subject: the same bounding box and the same volume."""
import json
import math
import re
import urllib.error
import urllib.request
from pathlib import Path

SIZES = ('A4', 'A3', 'A2', 'A1', 'A0')
SCALES = ('1:1', '1:2', '1:5', '1:10', '1:20', '1:50', '2:1', '5:1', '10:1')
OPTIONS = {'ordinates': ('on', 'off'), 'sections': ('auto', 'none'), 'details': ('auto', 'none'), 'breaks': ('auto', 'none'),
           'iso': ('on', 'off')}
MAX_NOTES, MAX_DIMENSIONS = 5, 6


# ---------------------------------------------------------------- the model call
def ollama_chat(system, user, model=None, url=None, timeout=240):
    """One JSON answer from the local Ollama server. Raises RuntimeError that says what to do when it is not there."""
    import os
    model = model or os.environ.get('MT_AGENT_MODEL', os.environ.get('MT_VISION_MODEL', 'qwen3-vl:8b-instruct'))
    url = url or os.environ.get('MT_OLLAMA_URL', 'http://127.0.0.1:11434')
    body = {'model': model, 'stream': False, 'format': 'json', 'options': {'temperature': 0.1, 'num_ctx': 8192},
            'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]}
    request = urllib.request.Request(url.rstrip('/') + '/api/chat', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode('utf-8')).get('message', {}).get('content', '')
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise RuntimeError(f'The model {model} is not installed on {url}. Install it with: ollama pull {model}') from error
        raise RuntimeError(f'The model server answered {error.code}') from error
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        raise RuntimeError(f'No local model server at {url} ({getattr(error, "reason", error)}). Start Ollama and try again.') from error


def parse_json(text):
    """The first JSON object in a model's answer, or {} (a model that talks nonsense changes nothing)."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        start, end = (text or '').find('{'), (text or '').rfind('}')
        try:
            data = json.loads(text[start:end + 1]) if 0 <= start < end else {}
        except ValueError:
            data = {}
    return data if isinstance(data, dict) else {}


# ---------------------------------------------------------------- judging an edit
def judge(root, source_path, source):
    """What the deterministic checks say about a drawing source: {'ok', 'passed', 'summary', 'shown', 'bad', 'score', 'errors', 'problems'}."""
    from mtstudio.studio import studio_drawings as sd
    try:
        reply, sheet = sd._sheet_of(Path(root).resolve(), source_path, source)
    except ValueError as error:
        return {'ok': False, 'problems': [str(error)], 'passed': False, 'summary': str(error), 'shown': 0, 'bad': 999, 'score': 10 ** 6, 'errors': 99}
    redraw = sheet.get('redraw') or {'counts': {}, 'passed': True, 'summary': 'No redraw test for this sheet.'}
    counts = redraw['counts']
    layout = sheet.get('layout') or {'score': 0, 'errors': 0}
    bad = sum(counts.get(key, 0) for key in ('missing', 'unchecked', 'hidden'))
    return {'ok': True, 'problems': [], 'passed': bool(redraw['passed']), 'summary': redraw['summary'], 'shown': counts.get('shown', 0),
            'bad': bad, 'score': layout['score'], 'errors': layout['errors'], 'size': sheet['size'], 'scale': sheet['scale_label']}


def is_better(before, after, purpose):
    """An edit is offered only when nothing got worse and the thing it was for got better.
    purpose: 'layout' (a lower layout score), 'dimensions' (more quantities shown), 'notes' (no worse)."""
    if not after['ok'] or after['errors'] > before['errors'] or after['bad'] > before['bad'] or (before['passed'] and not after['passed']):
        return False
    if purpose == 'layout':
        return after['score'] < before['score']
    if purpose == 'dimensions':
        return after['shown'] > before['shown'] and after['score'] <= before['score'] + 3
    return after['score'] <= before['score']


# ---------------------------------------------------------------- editing the source
def set_option(source, key, value):
    """The source with a `views` option or a sheet field set: `sections none;` is a views statement, `size A3` a sheet field."""
    from mtstudio.studio import studio_drawings as sd
    if key in ('size', 'scale', 'spacing', 'iso'):
        return sd.set_block_field(source, 'sheet', key, value)
    if key == 'ordinates':
        return _set_in_block(source, 'annotations', key, value)
    return _set_in_block(source, 'views', key, value)


def _set_in_block(source, block, key, value):
    from mtstudio.language.mt_source_document import sections
    for row in sections(source):
        if row['name'] != block:
            continue
        body = re.sub(r'\b' + key + r'\s+[^;]+;', '', row['body']).rstrip()
        return source[:row['open'] + 1] + body + f' {key} {value}; ' + source[row['end'] - 1:]
    anchor = next((r for r in sections(source) if r['name'] == 'notes'), None)
    text = f'  {block} {{ {key} {value}; }}\n  '
    if anchor:
        return source[:anchor['start']] + text + source[anchor['start']:]
    raise ValueError(f'The drawing has no {block} block and no place to add one')


def add_annotation(source, statement):
    return _add_statement(source, 'annotations', statement)


def _add_statement(source, block, statement):
    from mtstudio.language.mt_source_document import sections
    rows = sections(source)
    row = next((r for r in rows if r['name'] == block), None)
    if row:
        return source[:row['end'] - 1] + f' {statement} ' + source[row['end'] - 1:]
    anchor = next((r for r in rows if r['name'] == 'notes'), None)
    text = f'  {block} {{ {statement} }}\n  '
    return source[:anchor['start']] + text + source[anchor['start']:] if anchor else source


def add_notes(source, notes):
    from mtstudio.language.mt_source_document import sections
    rows = sections(source)
    row = next((r for r in rows if r['name'] == 'notes'), None)
    lines = ''.join(f' note "{n.replace(chr(34), chr(39))}";' for n in notes)
    if row:
        return source[:row['end'] - 1] + lines + ' ' + source[row['end'] - 1:]
    last = rows[-1]
    return source[:last['end']] + f'\n  notes {{{lines} }}' + source[last['end']:]


# ---------------------------------------------------------------- the agents
PLANNER_SYSTEM = ('You plan the layout of an engineering drawing sheet. Answer only JSON: '
                  '{"size": one of A4 A3 A2 A1 A0 or omit, "scale": one of ' + ' '.join(SCALES) + ' or omit, "spacing": a number 0.8 to 2.5 or omit, '
                  '"ordinates": on or off or omit, "sections": auto or none or omit, "details": auto or none or omit, "breaks": auto or none or omit, '
                  '"iso": on or off or omit, "reason": a short sentence}. Choose only what would make the sheet less crowded or clearer. '
                  'Never invent measurements.')


def planner_choices(answer):
    """The planner's JSON reduced to the closed lists: unknown keys and values are dropped."""
    choices = {}
    if answer.get('size') in SIZES:
        choices['size'] = answer['size']
    if answer.get('scale') in SCALES:
        choices['scale'] = answer['scale']
    try:
        spacing = float(answer.get('spacing'))
        if 0.8 <= spacing <= 2.5:
            choices['spacing'] = f'{spacing:g}'
    except (TypeError, ValueError):
        pass
    for key, allowed in OPTIONS.items():
        if answer.get(key) in allowed:
            choices[key] = answer[key]
    return choices, str(answer.get('reason', ''))[:200]


def plan(root, source_path, source, state, chat):
    """Planner: one proposal that sets the sheet's size, scale, room and automatic options. Returns [proposal]."""
    from mtstudio.studio import studio_drawings as sd
    reply, sheet = sd._sheet_of(Path(root).resolve(), source_path, source)
    findings = [f['message'] for f in (sheet.get('layout') or {}).get('findings', [])][:10]
    facts = {'sheet': f'{sheet["size"]} at {sheet["scale_label"]}', 'views': list(sheet['views']), 'redraw': (sheet.get('redraw') or {}).get('summary', ''),
             'layout': (sheet.get('layout') or {}).get('summary', ''), 'findings': findings, 'warnings': sheet['warnings'][:5]}
    choices, reason = planner_choices(parse_json(chat(PLANNER_SYSTEM, json.dumps(facts))))
    proposals = []
    edited = source
    for key, value in choices.items():
        try:
            edited = set_option(edited, key, value)
        except ValueError:
            continue
    if edited != source:
        after = judge(root, source_path, edited)
        proposals.append({'agent': 'planner', 'label': 'Sheet plan: ' + ', '.join(f'{k} {v}' for k, v in choices.items()),
                          'reason': reason, 'source': edited, 'before': state, 'after': after, 'better': is_better(state, after, 'layout')})
    return proposals


DIMENSIONER_SYSTEM = ('You choose extra dimensions between faces of a part for an engineering drawing. You are given the part\'s named faces. '
                      'Answer only JSON: {"dimensions": [{"a": face name, "b": face name, "reason": short}]}. Use only names from the list, '
                      'two parallel planes that face the same axis (for example part.top and part.top.2). Never write a number.')


def dimensioner_pairs(answer, faces):
    """The dimensioner's pairs checked against the face list: both names exist, both are planes facing the same axis, and they differ."""
    planes = {f['name']: f for f in faces if f['kind'] == 'plane'}
    out, seen = [], set()
    for row in answer.get('dimensions') or []:
        if not isinstance(row, dict) or row.get('a') not in planes or row.get('b') not in planes or row['a'] == row['b']:
            continue
        a, b = planes[row['a']], planes[row['b']]
        axis = lambda f: max(range(3), key=lambda k: abs(f.get('normal', (0, 0, 0))[k])) if f.get('normal') else None
        if axis(a) is not None and axis(a) != axis(b):
            continue
        key = frozenset((row['a'], row['b']))
        if key in seen:
            continue
        seen.add(key)
        out.append((row['a'], row['b'], str(row.get('reason', ''))[:120]))
    return out[:MAX_DIMENSIONS]


def dimension(root, source_path, source, state, chat):
    """Dimensioner: statements `dimension Dn between A and B;` from the model's own face names, each judged by the redraw test."""
    from mtstudio.kernel import face_names as fn
    from mtstudio.language.mt_drawing import parse_drawing
    from mtstudio.studio import studio_drawings as sd
    root = Path(root).resolve()
    rows = sd.subject_faces(root, source_path, source)
    faces = _faces_with_normals(root, source_path, source)
    if not faces:
        return []
    listing = [{'name': f['name'], 'kind': f['kind'], 'point_mm': [round(c * 1000, 1) for c in f['point']]} for f in faces][:60]
    pairs = dimensioner_pairs(parse_json(chat(DIMENSIONER_SYSTEM, json.dumps({'faces': listing}))), faces)
    used = {r['id'] for r in parse_drawing(source)['references']}
    proposals, working = [], source
    number = 1
    for a, b, reason in pairs:
        while f'D{number}' in used:
            number += 1
        used.add(f'D{number}')
        edited = add_annotation(working, f'dimension D{number} between {a} and {b};')
        after = judge(root, source_path, edited)
        proposals.append({'agent': 'dimensioner', 'label': f'Dimension between {a} and {b}', 'reason': reason, 'source': edited,
                          'before': judge(root, source_path, working) if working is not source else state, 'after': after,
                          'better': is_better(judge(root, source_path, working) if working is not source else state, after, 'dimensions')})
        if proposals[-1]['better']:
            working = edited
    return proposals


def _faces_with_normals(root, source_path, source):
    from mtstudio.kernel import face_names as fn
    from mtstudio.studio.drawing_stage import subject_meshes
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.language.mt_drawing import parse_drawing, resolve_subject
    parsed = parse_drawing(source)
    meshes, _ = subject_meshes(root, resolve_subject(root, parsed['subject'], source_path), parsed)
    faces = []
    for mesh in meshes:
        if mesh.get('build'):
            faces += fn.name_faces(build_shape(mesh['build']), mesh.get('label') or 'part')
    return faces


NOTES_SYSTEM = ('You write general notes for an engineering drawing from the part\'s material and finish. Answer only JSON: '
                '{"notes": ["short imperative sentence", ...]} with at most 5 notes, such as "Break all sharp edges." Use only words, '
                'never numbers or measurements.')


def valid_notes(answer, existing):
    """Notes: short sentences without digits (a number would be a measurement nobody checked), not already on the sheet."""
    out = []
    for note in answer.get('notes') or []:
        text = str(note).strip().rstrip('.') + '.'
        if not 4 <= len(text) <= 120 or re.search(r'\d', text) or '"' in text or text in existing or text in out:
            continue
        out.append(text)
    return out[:MAX_NOTES]


def write_notes(root, source_path, source, state, chat):
    from mtstudio.language.mt_drawing import parse_drawing
    parsed = parse_drawing(source)
    facts = {'material': parsed['part'].get('material') if isinstance(parsed['part'].get('material'), str) else '',
             'finish': parsed['part'].get('finish') if isinstance(parsed['part'].get('finish'), str) else '', 'existing': parsed['notes']}
    notes = valid_notes(parse_json(chat(NOTES_SYSTEM, json.dumps(facts))), parsed['notes'])
    if not notes:
        return []
    edited = add_notes(source, notes)
    after = judge(root, source_path, edited)
    return [{'agent': 'notes', 'label': f'{len(notes)} general note(s)', 'reason': '; '.join(notes), 'source': edited, 'before': state,
             'after': after, 'better': is_better(state, after, 'notes')}]


AGENTS = {'planner': plan, 'dimensioner': dimension, 'notes': write_notes}


def propose_drawing(root, source_path=None, source=None, agents=('planner', 'dimensioner', 'notes'), chat=None, model=None, url=None, rounds=1):
    """Run the agents in turn; each works on the source the earlier ones improved. Returns
    {'available', 'proposals': [...], 'source': the final source with every offered (better) edit applied, 'before', 'after'}.
    Nothing is saved. Without a model server: {'available': False, 'reason': ...}."""
    root = Path(root).resolve()
    if source is None:
        from mtstudio.studio.studio_drawings import _inside
        _, path = _inside(root, source_path)
        source = path.read_text(encoding='utf-8-sig')
    chat = chat or (lambda system, user: ollama_chat(system, user, model, url))
    start = judge(root, source_path, source)
    if not start['ok']:
        raise ValueError(start['problems'][0])
    working, state, proposals = source, start, []
    try:
        for _ in range(max(1, rounds)):
            progressed = False
            for name in agents:
                if name not in AGENTS:
                    continue
                for proposal in AGENTS[name](root, source_path, working, state, chat):
                    proposals.append(proposal)
                    if proposal['better']:
                        working, state, progressed = proposal['source'], proposal['after'], True
            if not progressed:
                break
    except RuntimeError as error:
        return {'available': False, 'reason': str(error), 'proposals': proposals}
    return {'available': True, 'proposals': proposals, 'source': working, 'before': start, 'after': state, 'changed': working != source}


# ---------------------------------------------------------------- the round trip
READER_SYSTEM = ('You read an engineering drawing as a person would and rebuild the part from its dimensions alone. You are given every '
                 'dimension text on the sheet with the view it is in. Answer only JSON: {"parts": [shape, ...], "cuts": [shape, ...]}. '
                 'A shape is {"type": "box", "corner_mm": [x, y, z], "size_mm": [x, y, z]} or {"type": "cylinder", "axis": "x" or "y" or "z", '
                 '"centre_mm": [x, y, z], "diameter_mm": d, "length_mm": l} (the centre is the middle of the cylinder, length along its axis) or '
                 '{"type": "hole", "axis": "x" or "y" or "z", "position_mm": [x, y, z], "diameter_mm": d, "through": true or false, "depth_mm": d} '
                 '(a hole is a cut; its position is where it enters). The parts are fused; each cut is then taken away. Boxes and cylinders in "cuts" are '
                 'pockets, slots and bores. The first corner of the part is at the origin. Use only what the sheet states. '
                 'Lines marked flat pattern describe the unfolded blank of a sheet-metal part, not its finished shape; a bend is two boxes (a leg and a flange). '
                 '(The older form {"body": {"size_mm": [...]}, "holes": [...]} is also read.)')


def sheet_reading(sheet):
    """What a reader sees: the dimension and callout texts with where they are, nothing from the model. Texts in a table or in the
    flat pattern's view are marked as such, so the unfolded blank's size is not taken for the part's."""
    lines, flat, bend_cells = [], False, []
    for item in sheet['items']:
        if item['kind'] != 'text' or item['layer'] not in ('dimension', 'text', 'cutting', 'detail') or str(item.get('role', '')).startswith('titleblock'):
            continue
        role = item.get('role', '')
        text = item['text']
        if role.startswith('balloon'):
            continue
        if role.startswith('flat:') or (role.startswith('view:F') and role[6:7].isdigit()):
            flat = True                      # the blank's own numbers are left out: a reader that models them builds the flat blank, not the part
            if role.endswith(':bends'):      # but the bend table says how it folds
                bend_cells.append(text)
            continue
        elif role.startswith('table:') or role in ('bom', 'cutlist', 'welds', 'interfaces') or role.startswith('note:'):
            where = 'table or note'
        else:
            parts = role.split(':')
            where = parts[1] if role.startswith('view:') else 'sheet'
            if role.startswith('view:') and len(parts) > 3 and parts[2] == 'dim' and parts[3] in ('x', 'y', 'z'):
                where += f' (a length along the {parts[3]} axis of the part)'       # which way a dimension measures is on the sheet, so the reader is told
        if re.search(r'\d', text) and len(text) < 40:
            lines.append(f'{where}: {text}')
    header = ['BEND', 'DIR', 'ANGLE', 'RADIUS', 'AT']
    start = next((i for i in range(len(bend_cells)) if bend_cells[i:i + 5] == header), None)
    cells = bend_cells[start + 5:] if start is not None else []
    bends = [' '.join(cells[i:i + 5]) for i in range(0, len(cells) - 4, 5)]
    if bends:
        lines.append('sheet: how the blank folds (bend number, direction, angle in degrees, inside radius, where on the blank): ' + '; '.join(bends))
    if flat:
        lines.append('sheet: the sheet also has a flat pattern (the unfolded blank); its numbers are left out here. The part is the FOLDED '
                     'sheet-metal part whose finished size is in the views above: a leg and a flange of the stated sheet thickness, with the holes the views give')
    return lines[:160]


def _box(corner, size):
    return {'op': 'box', 'corner': [float(v) / 1000 for v in corner], 'dx': float(size[0]) / 1000, 'dy': float(size[1]) / 1000, 'dz': float(size[2]) / 1000}


def _cylinder(axis, centre, diameter, length):
    k = 'xyz'.index(axis)
    start, end = [float(v) / 1000 for v in centre], [float(v) / 1000 for v in centre]
    start[k] -= float(length) / 2000
    end[k] += float(length) / 2000
    return {'op': 'cylinder', 'start': start, 'end': end, 'radius': float(diameter) / 2000}


def _hole(hole, top):
    """A hole as a cutting cylinder: through, or blind from the face its position lies nearer to (`top` is the part's extent per axis, mm)."""
    k = 'xyz'.index(hole['axis'])
    position = [float(v) / 1000 for v in hole['position_mm']]
    radius = float(hole['diameter_mm']) / 2000
    depth = float(hole['depth_mm']) / 1000 if not hole.get('through') and hole.get('depth_mm') else None
    far = top[k] / 1000
    start, end = list(position), list(position)
    if depth is None:
        start[k], end[k] = -0.01, far + 0.01
    else:
        near_far = abs(position[k] - far) < abs(position[k])
        start[k] = (far + 0.01) if near_far else -0.01
        end[k] = (far - depth) if near_far else depth
    return {'op': 'cylinder', 'start': start, 'end': end, 'radius': radius}


def rebuild(answer):
    """The solid the reader described, as a build spec: the `parts` fused, then every `cut` taken away (boxes, cylinders, holes).
    The older {"body", "holes"} answer is read as one box with holes. None when the answer is not usable."""
    try:
        if 'body' in answer and 'parts' not in answer:
            answer = {'parts': [{'type': 'box', 'corner_mm': [0, 0, 0], 'size_mm': answer['body']['size_mm']}],
                      'cuts': [{**h, 'type': 'hole'} for h in answer.get('holes') or []]}
        shapes = []
        for part in answer['parts']:
            if part['type'] == 'box':
                if min(float(v) for v in part['size_mm']) <= 0:
                    return None
                shapes.append(_box(part['corner_mm'], part['size_mm']))
            elif part['type'] == 'cylinder':
                if float(part['diameter_mm']) <= 0 or float(part['length_mm']) <= 0:
                    return None
                shapes.append(_cylinder(part['axis'], part['centre_mm'], part['diameter_mm'], part['length_mm']))
            else:
                return None
        if not shapes:
            return None
        spec = shapes[0]
        for shape in shapes[1:]:
            spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': shape}
        top = _extent_of(shapes)
        for cut in answer.get('cuts') or []:
            if cut['type'] == 'hole':
                tool = _hole(cut, top)
            elif cut['type'] == 'box':
                tool = _box(cut['corner_mm'], cut['size_mm'])
            elif cut['type'] == 'cylinder':
                tool = _cylinder(cut['axis'], cut['centre_mm'], cut['diameter_mm'], cut['length_mm'])
            else:
                return None
            spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': tool}
        return spec
    except (KeyError, TypeError, ValueError, IndexError):
        return None


def _extent_of(shapes):
    """The far corner of the fused parts in mm, per axis (where a blind hole's 'nearer face' is looked up)."""
    far = [0.0, 0.0, 0.0]
    for shape in shapes:
        if shape['op'] == 'box':
            for k, (c, d) in enumerate(zip(shape['corner'], (shape['dx'], shape['dy'], shape['dz']))):
                far[k] = max(far[k], (c + d) * 1000)
        else:
            for k in range(3):
                far[k] = max(far[k], (max(shape['start'][k], shape['end'][k]) + shape['radius']) * 1000)
    return far


def _measure(spec):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.occ_compat import bbox_limits
    from mtstudio.kernel.occ_compat import volume_properties
    shape = build_shape(spec)
    props = GProp_GProps()
    volume_properties(shape, props)
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    lo_hi = bbox_limits(box)
    return props.Mass(), tuple(round((lo_hi[3 + i] - lo_hi[i]) * 1000, 3) for i in range(3)), shape


def _common_volume(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(tuned_boolean(BRepAlgoAPI_Common, a, b).Shape(), props)
    return props.Mass()


def roundtrip_drawing(root, source_path=None, source=None, chat=None, model=None, url=None, tolerance=0.01):
    """Rebuild the part from the sheet's dimension texts alone (the reader is the model behind `chat`) and compare it with the
    subject: the same bounding box (0.05 mm) and the same shape: the volume that is in one solid and not the other (a hole
    in the wrong place counts twice) within `tolerance` of the model's volume. A drawing that round-trips is
    reproducible by construction. Returns {'available', 'passed', 'reading', 'answer', 'subject', 'rebuilt', 'differences'}."""
    from mtstudio.studio.drawing_stage import subject_meshes
    from mtstudio.language.mt_drawing import parse_drawing, resolve_subject
    from mtstudio.studio import studio_drawings as sd
    root = Path(root).resolve()
    if source is None:
        _, path = sd._inside(root, source_path)
        source = path.read_text(encoding='utf-8-sig')
    reply, sheet = sd._sheet_of(root, source_path, source)
    reading = sheet_reading(sheet)
    chat = chat or (lambda system, user: ollama_chat(system, user, model, url))
    try:
        answer = parse_json(chat(READER_SYSTEM, '\n'.join(reading)))
    except RuntimeError as error:
        return {'available': False, 'reason': str(error)}
    parsed = parse_drawing(source)
    meshes, _ = subject_meshes(root, resolve_subject(root, parsed['subject'], source_path), parsed)
    builds = [m['build'] for m in meshes if m.get('build')]
    whole = builds[0] if len(builds) == 1 else None            # several solids are the one solid they make together
    for extra in builds[1:]:
        whole = {'op': 'boolean', 'kind': 'union', 'a': whole, 'b': extra}
    subject = _measure(whole) if whole is not None else None
    spec = rebuild(answer)
    result = {'available': True, 'reading': reading, 'answer': answer, 'subject': None, 'rebuilt': None, 'differences': [], 'passed': False}
    if subject is None:
        result['differences'].append('the round trip needs a model with exact geometry')
        return result
    result['subject'] = {'volume_mm3': round(subject[0] * 1e9, 1), 'box_mm': subject[1]}
    if spec is None:
        result['differences'].append('the reader gave no usable body and holes')
        return result
    try:
        rebuilt = _measure(spec)
    except Exception as error:
        result['differences'].append(f'the rebuilt solid could not be made ({error})')
        return result
    result['rebuilt'] = {'volume_mm3': round(rebuilt[0] * 1e9, 1), 'box_mm': rebuilt[1]}
    for a, b, name in zip(subject[1], rebuilt[1], 'xyz'):
        if abs(a - b) > 0.05:
            result['differences'].append(f'the {name} extent reads {b} mm on the sheet and is {a} mm in the model')
    common = _common_volume(subject[2], rebuilt[2])
    drift = (subject[0] + rebuilt[0] - 2 * common) / subject[0] if subject[0] else 1.0
    result['rebuilt']['difference_mm3'] = round(drift * subject[0] * 1e9, 1)
    if drift > tolerance:
        result['differences'].append(f'the rebuilt solid differs from the model by {drift * 100:.1f} % of its volume (more than {tolerance * 100:g} %)')
    result['passed'] = not result['differences']
    return result
