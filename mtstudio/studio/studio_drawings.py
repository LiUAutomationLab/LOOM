"""Drawing documents in the Studio (MT_DRAWINGS.md phase 2): list, render, create and save `kind Drawing` files.

A drawing's source names its subject model; rendering evaluates that model, projects it on an ISO sheet
(`drawing_sheet`) and writes SVG or PDF (`drawing_render`). Drawings live in `<project>/Drawings/` and never
enter the class catalog.
"""
import functools
import hashlib
from pathlib import Path

from mtstudio.language.mt_drawing import DrawingError, is_drawing, new_drawing_source, parse_drawing, resolve_subject

FIELD_MAP = {'id': 'drawing.id', 'title': 'drawing.title', 'subtitle': 'drawing.subtitle', 'revision': 'drawing.revision',
             'status': 'drawing.status', 'drawnBy': 'drawing.drawnBy', 'approvedBy': 'drawing.approvedBy', 'date': 'drawing.date',
             'owner': 'drawing.owner', 'documentType': 'drawing.documentType', 'reference': 'drawing.reference',
             'language': 'drawing.language'}


def _inside(root, relative):
    root = Path(root).resolve()
    if not relative or not isinstance(relative, str):    # no drawing named: a clear 400, not a TypeError from `root / None`
        raise ValueError('Choose a drawing (.mt file inside the library)')
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or path.suffix != '.mt':
        raise ValueError('A drawing must be an .mt file inside the library')
    return root, path


def _hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


@functools.lru_cache(maxsize=4096)
def _drawing_header(path, mtime_ns, size):
    source = Path(path).read_text(encoding='utf-8-sig')
    if not is_drawing(source):
        return None
    parsed = parse_drawing(source)
    return {'name': parsed['name'], 'subject': parsed['subject'], 'summary': parsed['summary'],
            **{key: parsed['descriptor'].get(key, '') for key in ('id', 'title', 'revision', 'status')}}


def drawing_header(path):
    """The descriptor summary of a drawing file, or None when the file is not a drawing (cached per file version)."""
    try:
        stat = Path(path).stat()
        return _drawing_header(str(path), stat.st_mtime_ns, stat.st_size)
    except (OSError, UnicodeError, ValueError):
        return None


def list_drawings(root):
    root = Path(root).resolve()
    rows = []
    for path in sorted(root.rglob('*.mt')):
        header = drawing_header(path)
        if header is None:
            continue
        relative = path.relative_to(root).as_posix()
        try:
            subject_path = resolve_subject(root, header['subject'], relative) if header['subject'] else None
        except DrawingError:
            subject_path = None
        rows.append({'source_path': relative, **header, 'subject_path': subject_path, **_freshness(root, path, subject_path)})
    return rows


def _freshness(root, drawing, subject_path):
    """Is the drawing out of date: has its model's file been saved since the drawing was? Only the model file itself is
    watched (not the modules it uses), and saving the drawing again, which a person does after looking, clears it."""
    try:
        subject = (root / subject_path) if subject_path else None
        drawn, changed = drawing.stat().st_mtime, subject.stat().st_mtime if subject is not None and subject.exists() else None
    except OSError:
        return {'out_of_date': False, 'model_changed_at': None}
    stale = changed is not None and changed > drawn + 1.0
    return {'out_of_date': stale, 'model_changed_at': changed}


def _hand(parsed):
    """What the drawing source places by hand, in metres (the source writes millimetres)."""
    mm = 0.001
    hand = parsed['hand']
    return {'breaks': parsed.get('breaks', 'auto') == 'auto', 'auxiliary': parsed.get('auxiliary', 'auto') == 'auto',
            'flat': parsed.get('flat', 'auto') == 'auto', 'bom': parsed.get('bom', True) if parsed.get('bom') == 'components' else bool(parsed.get('bom', True)),
            'welds': bool(parsed.get('welds', True)), 'geometry': parsed.get('geometry', 'auto'), 'sequence': bool(parsed.get('sequence', False)),
            'interfaces': bool(parsed.get('interfaces', True)),
            'sections': [{'letter': s['letter'], 'parent': s['parent'], 'axis': s['axis'], 'value': s['value'] * mm} for s in hand['sections']],
            'details': [{'letter': d['letter'], 'parent': d['parent'], 'centre': tuple(c * mm for c in d['centre']),
                         'radius': d['radius'] * mm, 'scale': d.get('scale')} for d in hand['details']],
            'aux': [{'letter': a['letter'], 'parent': a['parent'], 'normal': a['normal']} for a in hand['auxiliary']],
            'broken': [{'axis': b['axis'], 'lo': b['lo'] * mm, 'hi': b['hi'] * mm} for b in hand['broken']]}


def _sheet_inputs(parsed):
    sheet = parsed['sheet']
    from mtstudio.language.mt_drawing import STATUS_LABELS
    fields = {FIELD_MAP[key]: value for key, value in parsed['descriptor'].items() if key in FIELD_MAP}
    if 'drawing.status' in fields:
        fields['drawing.status'] = STATUS_LABELS.get(fields['drawing.status'], fields['drawing.status'])
    if 'generalTolerance' in sheet:
        fields['sheet.generalTolerance'] = sheet['generalTolerance']
    part = parsed['part']
    for key in ('material', 'mass'):
        if isinstance(part.get(key), str):
            fields[f'part.{key}'] = part[key]
    notes = list(parsed['notes'])
    if isinstance(part.get('finish'), str) and part['finish']:
        notes.insert(0, f'Surface finish: {part["finish"]}.')
    if isinstance(part.get('edges'), str) and part['edges']:
        notes.append(part['edges'])
    orientation = sheet.get('orientation')
    options = {'size': sheet.get('size', 'auto'), 'orientation': None if orientation in (None, 'auto') else orientation,
               'projection': sheet.get('projection', 'first'), 'scale': sheet.get('scale', 'auto'),
               'hidden': sheet.get('hidden', True), 'iso': sheet.get('iso', True), 'fields': fields, 'notes': notes,
               'spacing': sheet.get('spacing'),
               'dimensions': parsed.get('dimensions', 'auto'), 'sections': parsed.get('sections', 'auto') == 'auto',
               'details': parsed.get('details', 'auto') == 'auto',
               'hand': _hand(parsed), 'ordinate': bool(parsed.get('ordinates')),
               'references': [{'id': r['id'], 'a': r['a'], 'b': r['b']} for r in parsed.get('references', ())]}
    if parsed['views']:
        options['views'] = [{key: view[key] for key in ('id', 'direction', 'scale', 'at', 'hidden', 'label') if key in view}
                            for view in parsed['views']]
        for view in options['views']:          # an exploded view is the isometric view of the components moved apart
            if view['direction'] == 'exploded':
                view.update(direction='iso', exploded=True)
                view.setdefault('label', 'EXPLODED VIEW')
    return options


_RENDERED = {}


def render_drawing(root, source_path=None, source=None, fmt='json'):
    """Render a drawing from its file or from unsaved `source`. fmt 'json' returns {svg, sheet, problems, warnings,
    subject_path, content_hash}; 'svg' and 'pdf' return (bytes, filename, content type)."""
    root = Path(root).resolve()
    if source is None:
        if not source_path:
            raise ValueError('Give a drawing path or its source')
        _, path = _inside(root, source_path)
        source = path.read_text(encoding='utf-8-sig')
    elif source_path:
        _inside(root, source_path)
    parsed = parse_drawing(source)
    reply = {'name': parsed['name'], 'problems': list(parsed['problems']), 'warnings': list(parsed['warnings']), 'svg': None,
             'sheet': None, 'subject_path': None, 'content_hash': _hash(source), 'descriptor': parsed['descriptor']}
    if not parsed['problems']:
        try:
            subject_path = resolve_subject(root, parsed['subject'], source_path)
            reply['subject_path'] = subject_path
        except DrawingError as exc:
            reply['problems'].append(str(exc))
    if reply['problems']:
        if fmt == 'json':
            return reply
        raise ValueError('; '.join(reply['problems']))
    subject_file = root / reply['subject_path']
    key = (reply['content_hash'], reply['subject_path'], subject_file.stat().st_mtime_ns)
    sheet = _RENDERED.get(key)
    if sheet is None:
        from mtstudio.kernel.drawing_sheet import compose_sheet
        from mtstudio.kernel.geometry_export import _compound, _shapes, evaluated_meshes
        meshes, evaluation_warnings = evaluated_meshes(root, reply['subject_path'])
        if not meshes:
            reply['problems'].append('The subject model produced no solids to draw' + (f': {evaluation_warnings[0]}' if evaluation_warnings else ''))
            if fmt == 'json':
                return reply
            raise ValueError(reply['problems'][0])
        shapes, skipped = _shapes(meshes)
        if not shapes:
            reply['problems'].append('None of the subject model\'s solids has exact geometry to project')
            if fmt == 'json':
                return reply
            raise ValueError(reply['problems'][0])
        try:
            sheet = compose_sheet(_compound(shapes), parsed['descriptor'].get('title') or Path(reply['subject_path']).stem,
                                  meshes, **_sheet_inputs(parsed))
        except ValueError as exc:
            reply['problems'].append(str(exc))
            if fmt == 'json':
                return reply
            raise
        if skipped:
            sheet['warnings'] = [*sheet['warnings'], f'{len(skipped)} part(s) without exact geometry are not drawn: {", ".join(skipped[:5])}']
        if len(_RENDERED) > 16:
            _RENDERED.pop(next(iter(_RENDERED)))
        _RENDERED[key] = sheet
    from mtstudio.kernel.drawing_render import render_pdf, render_svg
    stem = (parsed['descriptor'].get('id') or parsed['name'] or 'drawing').replace('/', '-')
    if fmt == 'pdf':
        return render_pdf(sheet), f'{stem}.pdf', 'application/pdf'
    if fmt == 'svg':
        return render_svg(sheet), f'{stem}.svg', 'image/svg+xml'
    if fmt == 'dxf':
        from mtstudio.kernel.drawing_render import render_dxf
        return render_dxf(sheet), f'{stem}.dxf', 'application/dxf'
    reply['warnings'] += sheet['warnings']
    reply['svg'] = render_svg(sheet).decode('utf-8')
    reply['sheet'] = {key: sheet[key] for key in ('size', 'orientation', 'width', 'height', 'projection', 'scale_label', 'views',
                                                  'frame', 'title_block', 'notes')}
    reply['sheet']['iso_scale'] = str(sheet['iso_scale']) if sheet['iso_scale'] else None
    reply['redraw'] = sheet.get('redraw')
    reply['layout'] = sheet.get('layout')
    return reply


def drawing_folder(subject_path):
    """Where new drawings of a model go: the Drawings folder of its project (User Library/<project>/Drawings)."""
    parts = Path(subject_path).parts
    if len(parts) >= 3 and parts[0] == 'User Library':
        return Path(parts[0], parts[1], 'Drawings')
    return Path('User Library', 'Drawings')


def new_drawing(root, subject_path, name=None):
    """Create a drawing of `subject_path` with the standard views; returns {source_path, source, content_hash}."""
    root = Path(root).resolve()
    subject = resolve_subject(root, subject_path)
    folder = root / drawing_folder(subject)
    if name:
        from mtstudio.language.mt_names import check_name
        check_name(name, 'drawing name')
    from mtstudio.language.mt_names import check_path_case, free_name
    if name:
        check_path_case(root, (folder / f'{name}.mt').relative_to(root))
    folder.mkdir(parents=True, exist_ok=True)
    stem = name or f'{Path(subject).stem}Drawing'
    path = folder / f'{free_name(folder, stem, ".mt")}.mt'
    subject_text = (root / subject).read_text(encoding='utf-8-sig') if (root / subject).is_file() else ''
    assembly = 'role Assembly' in ' '.join(subject_text.split())      # an assembly gets a general assembly drawing
    source = new_drawing_source(subject, name=path.stem, assembly=assembly)
    path.write_text(source, encoding='utf-8', newline='\n')
    from mtstudio.language.mt_written import check_written
    try:
        check_written([path], root)
    except ValueError:
        path.unlink()
        raise
    return {'source_path': path.relative_to(root).as_posix(), 'source': source, 'content_hash': _hash(source)}


def save_drawing(root, source_path, source, expected_hash=None):
    """Write a drawing's source. Refuses when the file changed on disk since it was read (expected_hash), or when the
    source is not a drawing. Problems in the drawing do not stop the save; they come back with the reply."""
    root, path = _inside(root, source_path)
    if not is_drawing(source):
        raise ValueError('This source is not a drawing: its descriptor must say role Document; profile draw;')
    before = path.read_text(encoding='utf-8-sig') if path.exists() else None
    if expected_hash and before is not None and _hash(before) != expected_hash:
        raise ValueError('The drawing changed on disk since it was opened; reload it before saving')
    parsed = parse_drawing(source)
    was_released = before is not None and parse_drawing(before)['descriptor'].get('status') == 'released'
    if parsed['descriptor'].get('status') == 'released' and not was_released:
        # release is the promise that the part can be made from this drawing alone: the redraw test must pass
        reply = render_drawing(root, source_path, source=source)
        redraw = reply.get('redraw')
        if reply['problems'] or not redraw or not redraw['passed']:
            reason = reply['problems'][0] if reply['problems'] else (redraw['summary'] if redraw else 'the sheet has no dimensions to test')
            raise ValueError(f'Not released: {reason} A released drawing must let someone make the part from it alone.')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding='utf-8', newline='\n')
    reply = {'source_path': source_path, 'content_hash': _hash(source), 'problems': parsed['problems'], 'warnings': parsed['warnings']}
    try:
        from mtstudio.studio.studio_versions import checkpoint_after_save
        version = checkpoint_after_save(root, source_path)
        if version:
            reply['version'] = version
    except Exception:   # a project without a version history, or git missing: the save itself succeeded
        pass
    return reply


def set_block_field(source, block, key, value):
    """The source with `key value;` set inside `block { ... }`: replaced when the key is there, added at the end when not."""
    import re
    from mtstudio.language.mt_source_document import sections
    for row in sections(source):
        if row['name'] != block:
            continue
        body = row['body']
        pattern = re.compile(r'(\b' + re.escape(key) + r'\s+)[^;]+(;)')
        if pattern.search(body):
            body = pattern.sub(lambda m: f'{m.group(1)}{value}{m.group(2)}', body, count=1)
        else:
            body = body.rstrip() + f' {key} {value}; '
        return source[:row['open'] + 1] + body + source[row['end'] - 1:]
    raise ValueError(f'The drawing has no {block} block')


_VIEW_STATEMENTS = ('section', 'detail', 'auxiliary', 'broken', 'sections', 'details', 'breaks', 'flat')


def _mm_text(metres):
    text = f'{metres * 1000:.4f}'.rstrip('0').rstrip('.')
    return 0 if text in ('-0', '') else text


def bake_statements(bake, ids=None):
    """The `views` statements that say what the automatic choices came to: one per section, detail, auxiliary view and
    break, then the four options set to none so the sheet stays as it is. `ids` renames the default view ids."""
    ids = ids or {}
    first = next((ids.get(v['id'], v['id']) for v in bake['views'] if v['direction'] != 'iso'), 'front')
    parent = lambda name: ids.get(name, name) if name else first
    lines = []
    for s in bake['sections']:
        lines.append(f'section {s["letter"]} of {parent(s["parent"])} at {s["axis"]} {_mm_text(s["value"])} mm;')
    for d in bake['details']:
        x, y, z = (_mm_text(c) for c in d['centre'])
        lines.append(f'detail {d["letter"]} of {parent(d["parent"])} at ({x} mm, {y} mm, {z} mm) radius {_mm_text(d["radius"])} mm '
                     f'scale {d["ratio"]:g}:1;')
    for a in bake['auxiliary']:
        lines.append(f'auxiliary {a["letter"]} of {parent(a["parent"])} normal ({", ".join(f"{c:g}" for c in a["normal"])});')
    for b in bake['broken']:
        lines.append(f'broken {b["axis"]} from {_mm_text(b["lo"])} mm to {_mm_text(b["hi"])} mm;')
    # details stays auto when none were needed: with `details none` a small size is drawn in place at once instead of being
    # held back for a detail view first, which can lay the dimension rows out differently
    lines += ['sections none;', *(['details none;'] if bake['details'] else []), 'breaks none;', 'auxiliary none;']
    return lines


def bake_drawing(root, source_path=None, source=None):
    """Turn what the drawing chose by itself into statements of its source (Bake): the sheet size and scale, the room between
    views, every section, detail, auxiliary view and break, each written where it is and with its letter, and the automatic
    options set to none. Drawn again, the baked source gives the same sheet; from then on it changes only when it is edited.
    Returns {'source': text, 'statements': [...], 'changed': bool}."""
    import re
    from mtstudio.language.mt_source_document import sections as blocks
    root = Path(root).resolve()
    if source is None:
        _, path = _inside(root, source_path)
        source = path.read_text(encoding='utf-8-sig')
    reply, sheet = _sheet_of(root, source_path, source)
    bake = sheet.get('bake')
    if not bake:
        raise ValueError('This drawing has no automatic choices to bake (dimensions are off)')
    out = set_block_field(source, 'sheet', 'size', bake['size'])
    out = set_block_field(out, 'sheet', 'scale', bake['scale'])
    if abs(bake['spacing'] - 1.0) > 1e-9:
        out = set_block_field(out, 'sheet', 'spacing', f'{bake["spacing"]:g}')
    row = next((r for r in blocks(out) if r['name'] == 'views'), None)
    declared = []
    if row:                                                  # keep the views as written, drop earlier choices
        for statement in row['body'].split(';'):
            words = statement.split()
            if words and words[0] not in _VIEW_STATEMENTS and words[0] != 'standard' and words[0] != 'auto':
                declared.append(' '.join(words) + ';')
    ids = {}
    if not any(d.startswith('view ') for d in declared):     # automatic views get names so the statements can point at them
        declared = []
        for number, view in enumerate(bake['views'], 1):
            name = f'V{number}'
            ids[view['id']] = name
            declared.append(f'view {name} {view["direction"]}' + (f' scale {view["scale"]}' if view.get('scale') else '') + ';')
    statements = [*declared, *bake_statements(bake, ids)]
    body = '\n    ' + '\n    '.join(statements) + '\n  '
    if row:
        out = out[:row['open'] + 1] + body + out[row['end'] - 1:]
    else:
        sheet_row = next(r for r in blocks(out) if r['name'] == 'sheet')
        out = out[:sheet_row['end']] + '\n  views {' + body + '}' + out[sheet_row['end']:]
    return {'source': out, 'statements': statements, 'changed': out != source}


def subject_faces(root, source_path=None, source=None):
    """The named faces of the drawing's model, for writing `dimension D1 between Part.bottom and Part.top;`:
    [{'name', 'kind', 'point' (mm), 'area' (mm2), 'axis'?, 'radius'?}] (MT_DRAWINGS.md 5.3)."""
    from mtstudio.kernel import face_names as fn
    from mtstudio.kernel.geometry_export import evaluated_meshes
    from mtstudio.kernel.geometry_kernel import build_shape
    root = Path(root).resolve()
    if source is None:
        _, path = _inside(root, source_path)
        source = path.read_text(encoding='utf-8-sig')
    parsed = parse_drawing(source)
    if not parsed['subject']:
        raise ValueError('The drawing names no model')
    subject_path = resolve_subject(root, parsed['subject'], source_path)
    meshes, _ = evaluated_meshes(root, subject_path)
    rows = []
    for mesh in meshes:
        if not mesh.get('build'):
            continue
        for info in fn.name_faces(build_shape(mesh['build']), mesh.get('label') or 'part'):
            row = {'name': info['name'], 'kind': info['kind'], 'point': [round(c * 1000, 3) for c in info['point']],
                   'area': round(info['area'] * 1e6, 3)}
            if info.get('radius'):
                row['radius'] = round(info['radius'] * 1000, 4)
            rows.append(row)
    return rows


def _sheet_of(root, source_path, source):
    """Draw the drawing and return (reply, composed sheet): the sheet comes from the render cache."""
    reply = render_drawing(root, source_path, source=source)
    if reply['problems'] or reply['svg'] is None:
        raise ValueError('; '.join(reply['problems']) or 'The drawing has no sheet to look at')
    for (digest, subject, _), sheet in reversed(list(_RENDERED.items())):
        if digest == reply['content_hash'] and subject == reply['subject_path']:
            return reply, sheet
    raise ValueError('The sheet is no longer cached; draw it again')


def critique_drawing(root, source_path=None, source=None, model=None, url=None):
    """Ask the local vision model about the sheet's layout and test each fix it suggests.

    The model only chooses from a closed list of fixes (drawing_critic.FIXES). Each becomes an edit of the drawing source,
    drawn on a copy and measured by the layout checker; `better` is true only when the copy scores lower (cleaner).
    Returns {'available': False, 'reason': ...} when no local model server answers."""
    from mtstudio.kernel import drawing_critic as critic
    root = Path(root).resolve()
    if source is None:
        _, path = _inside(root, source_path)
        source = path.read_text(encoding='utf-8-sig')
    reply, sheet = _sheet_of(root, source_path, source)
    layout = sheet.get('layout') or {'findings': [], 'score': 0, 'summary': 'No layout check for this sheet.'}
    try:
        critique = critic.ask(sheet, layout['findings'], model=model or critic.DEFAULT_MODEL, url=url or critic.DEFAULT_URL)
    except RuntimeError as error:
        return {'available': False, 'reason': str(error), 'layout': layout}
    edits = []
    for edit in critic.edits_for(critique, sheet):
        trial = dict(edit)
        try:
            candidate_source = set_block_field(source, edit['block'], edit['key'], edit['value'])
            _, candidate = _sheet_of(root, source_path, candidate_source)
            after = (candidate.get('layout') or {}).get('score', layout['score'])
            trial.update({'before': layout['score'], 'after': after, 'better': after < layout['score'], 'source': candidate_source,
                          'redraw_passes': bool((candidate.get('redraw') or {}).get('passed'))})
        except ValueError as error:
            trial.update({'before': layout['score'], 'after': None, 'better': False, 'error': str(error)})
        edits.append(trial)
    return {'available': True, 'critique': critique, 'edits': edits, 'layout': layout}
