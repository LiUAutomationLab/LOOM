"""Drawing documents in the Studio (MT_DRAWINGS.md phase 2): list, render, create and save `kind Drawing` files.

A drawing's source names its subject model; rendering evaluates that model, projects it on an ISO sheet
(`drawing_sheet`) and writes SVG or PDF (`drawing_render`). Drawings live in `<project>/Documents/Drawings/` (older projects: `<project>/Drawings/`) and never
enter the class catalog.
"""
import functools
import hashlib
import json
import re
from pathlib import Path

from mtstudio.language.mt_drawing import DrawingError, is_drawing, new_drawing_source, parse_drawing, resolve_subject
from mtstudio.language.path_scope import mt_files

FIELD_MAP = {'id': 'drawing.id', 'title': 'drawing.title', 'subtitle': 'drawing.subtitle', 'revision': 'drawing.revision',
             'status': 'drawing.status', 'drawnBy': 'drawing.drawnBy', 'approvedBy': 'drawing.approvedBy', 'date': 'drawing.date',
             'owner': 'drawing.owner', 'documentType': 'drawing.documentType', 'reference': 'drawing.reference',
             'language': 'drawing.language', 'cageCode': 'drawing.cageCode'}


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
    rows, files = [], None      # the library's files, read once for all the drawings
    for path in sorted(mt_files(root)):
        header = drawing_header(path)
        if header is None:
            continue
        relative = path.relative_to(root).as_posix()
        try:
            subject_path = resolve_subject(root, header['subject'], relative) if header['subject'] else None
        except DrawingError:
            subject_path = None
        if files is None and subject_path:
            from mtstudio.studio.workspace_cache import library_files
            files = library_files(root)
        rows.append({'source_path': relative, **header, 'subject_path': subject_path, **_freshness(root, path, subject_path, files)})
    return rows


def _freshness(root, drawing, subject_path, files=None):
    """Is the drawing out of date: has its model, or a part of your own that the model is built from, been saved since the drawing was (audit DM-160)? The parts are
    followed through each file (workspace_cache.dependencies); the Standard Library is left out, since an update of the app would mark every drawing. Saving the
    drawing again, which a person does after looking, clears it."""
    from mtstudio.studio import studio_drawing_release as releases
    kept = releases.record(root, drawing.relative_to(root).as_posix())
    if kept is not None:      # a released drawing is not saved again, so it is judged by what the model was, not by when
        changed = releases.changed_files(root, kept)
        return {'out_of_date': bool(changed), 'model_changed_at': None, 'released': True, 'changed_parts': [Path(path).stem for path in changed][:6]}
    from mtstudio.studio.workspace_cache import _terms, dependencies, library_files
    try:
        drawn = drawing.stat().st_mtime
        if not subject_path or not (root / subject_path).exists():
            return {'out_of_date': False, 'model_changed_at': None, 'changed_parts': []}
        files = library_files(root) if files is None else files
        times = {row[0]: row for row in files}
        own = times.get(subject_path)
        open_ended = own is None or _terms(str(root / subject_path), own[1], own[2])[2]      # a Method<...> parameter counts every file as used: watch the model alone
        used = [subject_path] if open_ended else [path for path in dependencies(root, subject_path, files) if path == subject_path or path.startswith('User Library/')]
        saved = {path: times[path][2] / 1e9 if path in times else (root / path).stat().st_mtime for path in used}
    except OSError:
        return {'out_of_date': False, 'model_changed_at': None, 'changed_parts': []}
    later = sorted((path for path, when in saved.items() if when > drawn + 1.0), key=lambda path: -saved[path])
    return {'out_of_date': bool(later), 'model_changed_at': max(saved.values()), 'changed_parts': [Path(path).stem for path in later][:6]}


def _hand(parsed):
    """What the drawing source places by hand, in metres (the source writes millimetres)."""
    mm = 0.001
    hand = parsed['hand']
    return {'breaks': parsed.get('breaks', 'auto') == 'auto', 'auxiliary': parsed.get('auxiliary', 'auto') == 'auto',
            'flat': parsed.get('flat', 'auto') == 'auto', 'bom': parsed.get('bom', True) if parsed.get('bom') == 'components' else bool(parsed.get('bom', True)),
            'welds': bool(parsed.get('welds', True)), 'geometry': parsed.get('geometry', 'auto'), 'sequence': bool(parsed.get('sequence', False)), 'inspection': bool(parsed.get('inspection', False)), 'placed': parsed.get('placed', ()),
            'interfaces': bool(parsed.get('interfaces', True)),
            'sections': [{'letter': s['letter'], 'parent': s['parent'], 'axis': s['axis'], 'value': s['value'] * mm} for s in hand['sections']],
            'details': [{'letter': d['letter'], 'parent': d['parent'], 'centre': tuple(c * mm for c in d['centre']),
                         'radius': d['radius'] * mm, 'scale': d.get('scale')} for d in hand['details']],
            'aux': [{'letter': a['letter'], 'parent': a['parent'], 'normal': a['normal']} for a in hand['auxiliary']],
            'broken': [{'axis': b['axis'], 'lo': b['lo'] * mm, 'hi': b['hi'] * mm} for b in hand['broken']]}


def _sheet_inputs(parsed, lines=()):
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
    notes += [row['text'] for row in lines]      # the lines of its document block, after the general notes
    if sheet.get('standard') == 'ASME' and not any('Y14.5' in note for note in notes):      # names the rules the sizes and frames are read by (DM-148)
        notes.insert(0, 'Dimensioning and tolerancing per ASME Y14.5-2018.')
    from mtstudio.kernel.drawing_standards import title_block
    orientation = sheet.get('orientation')
    options = {'size': sheet.get('size', 'auto'), 'orientation': None if orientation in (None, 'auto') else orientation,
               'projection': sheet.get('projection', 'first'), 'scale': sheet.get('scale', 'auto'),
               'hidden': sheet.get('hidden', True), 'iso': sheet.get('iso', True), 'fields': fields, 'notes': notes,
               'spacing': sheet.get('spacing'), 'template': title_block(sheet.get('standard', 'ISO'), sheet.get('template')),
               'dimensions': parsed.get('dimensions', 'auto'), 'sections': parsed.get('sections', 'auto') == 'auto',
               'details': parsed.get('details', 'auto') == 'auto',
               'hand': {**(_hand(parsed) or {}), 'standard': sheet.get('standard', 'ISO')}, 'ordinate': bool(parsed.get('ordinates')),
               'references': [{'id': r['id'], 'a': r['a'], 'b': r['b']} for r in parsed.get('references', ())]}
    if parsed['views']:
        options['views'] = [{key: view[key] for key in ('id', 'direction', 'scale', 'at', 'hidden', 'label') if key in view}
                            for view in parsed['views']]
        for view in options['views']:          # an exploded view is the isometric view of the components moved apart
            if view['direction'] == 'exploded':
                view.update(direction='iso', exploded=True)
                view.setdefault('label', 'EXPLODED VIEW')
    return options


def _asme_remarks(parsed, meshes):
    """What on an ASME sheet is not as Y14.5-2018 has it."""
    gone = sorted({row['characteristic'] for mesh in meshes for row in mesh.get('face_marks') or [] if row.get('characteristic') in ('concentricity', 'symmetry')})
    return [f'ASME Y14.5-2018 has no {name} tolerance. Use position, runout or a profile instead' for name in gone]


_RENDERED = {}


def render_drawing(root, source_path=None, source=None, fmt='json', use_kept=True):
    """Render a drawing from its file or from unsaved `source`. fmt 'json' returns {svg, sheet, problems, warnings,
    subject_path, content_hash}; 'svg' and 'pdf' return (bytes, filename, content type). A released drawing is answered from the
    sheet kept at its release (studio_drawing_release.py), unless `use_kept` is off."""
    from mtstudio.studio import studio_drawing_release as releases
    root = Path(root).resolve()
    if source is None:
        if not source_path:
            raise ValueError('Give a drawing path or its source')
        _, path = _inside(root, source_path)
        source = path.read_text(encoding='utf-8-sig')
    elif source_path:
        _inside(root, source_path)
    kept = releases.kept_sheet(root, source_path, source, fmt) if use_kept else None
    if kept is not None:
        return kept
    parsed = parse_drawing(source)
    parsed['warnings'] = [said for said in parsed['warnings'] if "block 'document' is not part of a drawing" not in said]      # its lines are printed below
    lines = releases.stated_lines(source)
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
    revisions = releases.history(root, source_path, source, parsed['descriptor'])
    key = (reply['content_hash'], reply['subject_path'], subject_file.stat().st_mtime_ns, json.dumps(revisions))
    sheet = _RENDERED.get(key)
    if sheet is None:
        from mtstudio.kernel.drawing_sheet import compose_sheet
        from mtstudio.kernel.geometry_export import _compound, _shapes
        from mtstudio.studio.drawing_stage import subject_meshes
        try:
            meshes, evaluation_warnings = subject_meshes(root, reply['subject_path'], parsed)
        except ValueError as exc:      # the step the drawing is drawn after is gone (TR-043)
            reply['problems'].append(str(exc))
            if fmt == 'json':
                return reply
            raise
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
            inputs, said, table = _sheet_inputs(parsed, lines), [], releases.revision_table(revisions)
            if inputs['dimensions'] not in ('overall', 'none', False) or any(row['kind'] in ('hole', 'diameter') for row in inputs['hand'].get('placed') or ()):
                from mtstudio.studio.size_tolerances import for_drawing
                inputs['toleranced'], said = for_drawing(root, reply['subject_path'], subject_file.read_text(encoding='utf-8-sig'))
            its = {'standard': inputs['hand']['standard'], 'projection': inputs['projection'], 'template': inputs['template']}      # the paper, the title block and the way its sizes read
            if parsed.get('harness'):
                from mtstudio.kernel.harness_sheet import compose_harness_sheet
                sheet = compose_harness_sheet(meshes, parsed['descriptor'].get('title') or Path(reply['subject_path']).stem, size=inputs['size'],
                                              orientation=inputs['orientation'], scale=inputs['scale'], fields=inputs['fields'], notes=inputs['notes'], **its)
            elif parsed.get('piping') is not None:
                from mtstudio.kernel.geometry_pipe_iso import compose_piping_sheet
                sheet = compose_piping_sheet(meshes, parsed['descriptor'].get('title') or Path(reply['subject_path']).stem, parsed['piping'] or None, size=inputs['size'],
                                             orientation=inputs['orientation'], scale=inputs['scale'], fields=inputs['fields'], notes=inputs['notes'], **its)
                if sheet['other_lines'] and not parsed['piping']:
                    sheet['warnings'] = [*sheet['warnings'], f"The model has more lines: {', '.join(sheet['other_lines'])}. Write piping \"{sheet['other_lines'][0]}\"; in another drawing"]
            else:
                compound, title = _compound(shapes), parsed['descriptor'].get('title') or Path(reply['subject_path']).stem
                try:
                    sheet = compose_sheet(compound, title, meshes, **inputs, tables=[table] if table else ())
                except ValueError:
                    if not table:
                        raise
                    sheet = compose_sheet(compound, title, meshes, **inputs)
                    said.append('The revision table did not fit this sheet and was left out: choose a larger sheet to see it')
            if table and (parsed.get('harness') or parsed.get('piping') is not None):
                said.append('This kind of sheet has no revision table')
            if parsed['sheet'].get('standard') == 'ASME':
                said += _asme_remarks(parsed, meshes)
            sheet['warnings'] = [*sheet['warnings'], *said]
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
    if fmt == 'inspection':
        from mtstudio.kernel.drawing_inspection import named_table
        return named_table((sheet.get('redraw') or {}).get('inspection'), stem)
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
    notes = _sheet_inputs(parsed, lines)['notes']      # what the program says itself (the rules of ASME, the surface finish), then the general notes, then the document block's lines
    above, printed = notes.index(parsed['notes'][0]) if parsed['notes'] else 0, len(notes) - len(lines)
    reply['lines'] = {**{f'note-{n}': f'note:{above + n}' for n in range(1, len(parsed['notes']) + 1)},
                      **{row['anchor']: f'note:{printed + n}' for n, row in enumerate(lines, 1)}}      # which printed note is which line of the document
    reply['revisions'] = revisions
    reply['changes'] = releases.since_last_revision(root, source_path, source, parsed['descriptor'], reply)
    return reply


def drawing_folder(root, subject_path):
    """Where new drawings of a model go: with the project's other documents, in User Library/<project>/Documents/Drawings. A project that already keeps
    its drawings in a Drawings folder of its own (where they went until 2026-12-23) goes on using that one, so they stay together."""
    parts = Path(subject_path).parts
    if len(parts) >= 3 and parts[0] == 'User Library':
        project = Path(parts[0], parts[1])
        own = Path(root) / project / 'Drawings'
        return project / 'Drawings' if own.is_dir() and any(own.glob('*.mt')) else project / 'Documents' / 'Drawings'
    return Path('User Library', 'Drawings')


def new_piping_drawings(root, subject_path):
    """A piping isometric of every pipe line of `subject_path` that has none yet; returns the first one as new_drawing does, with `made`: all of them."""
    from mtstudio.kernel.geometry_export import evaluated_meshes
    from mtstudio.kernel.geometry_pipe_iso import lines_of
    from mtstudio.language.mt_drawing import piping_drawing_source
    from mtstudio.language.mt_names import free_name
    from mtstudio.language.mt_written import check_written
    root = Path(root).resolve()
    subject = resolve_subject(root, subject_path)
    lines, folder = list(lines_of(evaluated_meshes(root, subject)[0])), root / drawing_folder(root, subject)
    have = set()
    for row in list_drawings(root):
        if row['subject_path'] == subject:
            line = parse_drawing((root / row['source_path']).read_text(encoding='utf-8-sig')).get('piping')
            if line is not None:
                have.add(line or lines[0])
    missing = [line for line in lines if line not in have]
    if not missing:
        raise ValueError('Every pipe line of this model has its isometric already')
    from mtstudio.studio.studio_document import document_properties
    settings = document_properties((root / subject).read_text(encoding='utf-8-sig'))
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for line in missing:
        stem = f"{Path(subject).stem}Iso{re.sub(r'[^A-Za-z0-9]+', '', line)}"
        path = folder / f"{free_name(folder, stem, '.mt')}.mt"
        source = piping_drawing_source(subject, line, path.stem, projection=settings.get('projection'), standard=settings.get('drawing_standard'))
        path.write_text(source, encoding='utf-8', newline='\n')
        try:
            check_written([path], root)
        except ValueError:
            path.unlink()
            raise
        made.append({'source_path': path.relative_to(root).as_posix(), 'source': source, 'content_hash': _hash(source)})
    return {**made[0], 'made': [row['source_path'] for row in made]}


def new_drawing(root, subject_path, name=None, after=None, kind=None):
    """Create a drawing of `subject_path` with the standard views; returns {source_path, source, content_hash}. `after`: a step; the model is drawn as it stood after it."""
    root = Path(root).resolve()
    subject = resolve_subject(root, subject_path)
    folder = root / drawing_folder(root, subject)
    if name:
        from mtstudio.language.mt_names import check_name
        check_name(name, 'drawing name')
    from mtstudio.language.mt_names import check_path_case, free_name
    if name:
        check_path_case(root, (folder / f'{name}.mt').relative_to(root))
    folder.mkdir(parents=True, exist_ok=True)
    from mtstudio.studio.drawing_stage import stage_source, staged_drawing
    if after:
        stage_source(root, subject, after)      # refused before a file is made
    stem = name or f'{Path(subject).stem}' + ('Fabrication' if kind == 'fabrication' else 'Drawing') + (f'_{after}' if after else '')      # kind fabrication: the Fabrication sheet as a drawing (PRD-042)
    path = folder / f'{free_name(folder, stem, ".mt")}.mt'
    subject_text = (root / subject).read_text(encoding='utf-8-sig') if (root / subject).is_file() else ''
    assembly = 'role Assembly' in ' '.join(subject_text.split())      # an assembly gets a general assembly drawing
    from mtstudio.studio.studio_document import document_properties
    settings = document_properties(subject_text) if subject_text else {}      # the file's own choices: the general tolerance (DM-099) and the projection
    from mtstudio.language.mt_drawing import fabrication_drawing_source
    make = fabrication_drawing_source if kind == 'fabrication' else new_drawing_source
    source = make(subject, name=path.stem, assembly=assembly, general=settings.get('general_tolerance'), projection=settings.get('projection'),
                                standard=settings.get('drawing_standard'))
    if after:
        source = staged_drawing(source, Path(subject).stem, after)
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
    from mtstudio.documents.library import named_lock
    with named_lock(str(path)):   # read, check, write: a second save of the same drawing waits (the same lock document saves take)
        return _save_drawing(root, path, source_path, source, expected_hash)


def _save_drawing(root, path, source_path, source, expected_hash):
    from mtstudio.documents.library import replace_text
    before = path.read_text(encoding='utf-8-sig') if path.exists() else None
    if before is not None and not is_drawing(before):     # a part, an assembly or a document is never replaced by a drawing save
        raise ValueError(f'{source_path} is not a drawing, so a drawing is not saved over it.')
    if expected_hash and before is not None and _hash(before) != expected_hash:
        raise ValueError('The drawing changed on disk since it was opened; reload it before saving')
    from mtstudio.studio import studio_drawing_release as releases
    parsed = parse_drawing(source)
    releases.refuse_change(root, source_path, source, parsed['descriptor'].get('status'))
    was_released = before is not None and parse_drawing(before)['descriptor'].get('status') == 'released'
    if parsed['descriptor'].get('status') == 'released' and not was_released:
        # release is the promise that the part can be made from this drawing alone: the redraw test must pass
        reply = render_drawing(root, source_path, source=source)
        redraw = reply.get('redraw')
        if reply['problems'] or not redraw or not redraw['passed']:
            reason = reply['problems'][0] if reply['problems'] else (redraw['summary'] if redraw else 'the sheet has no dimensions to test')
            raise ValueError(f'Not released: {reason} A released drawing must let someone make the part from it alone.')
        releases.keep(root, source_path, source, reply, {ending: render_drawing(root, source_path, source=source, fmt=ending)[0] for ending in releases.KEPT})
    replace_text(path, source)
    reply = {'source_path': source_path, 'content_hash': _hash(source), 'problems': parsed['problems'], 'warnings': parsed['warnings']}
    if parsed['descriptor'].get('status') == 'released' and not was_released:
        reply['superseded'] = releases.supersede(root, source_path, parsed['descriptor'])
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
    from mtstudio.studio.drawing_stage import subject_meshes
    from mtstudio.kernel.geometry_kernel import build_shape
    root = Path(root).resolve()
    if source is None:
        _, path = _inside(root, source_path)
        source = path.read_text(encoding='utf-8-sig')
    parsed = parse_drawing(source)
    if not parsed['subject']:
        raise ValueError('The drawing names no model')
    subject_path = resolve_subject(root, parsed['subject'], source_path)
    meshes, _ = subject_meshes(root, subject_path, parsed)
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
    reply = render_drawing(root, source_path, source=source, use_kept=False)      # the sheet of the model as it is now, also for a released drawing
    if reply['problems'] or reply['svg'] is None:
        raise ValueError('; '.join(reply['problems']) or 'The drawing has no sheet to look at')
    for (digest, subject, *_), sheet in reversed(list(_RENDERED.items())):
        if digest == reply['content_hash'] and subject == reply['subject_path']:
            return reply, sheet
    raise ValueError('The sheet is no longer cached; draw it again')


def compose_subject(root, source, source_path, model):
    """The sheet a drawing would have if its model were the text `model` (model_sizes.behind tries a size with it). Nothing is kept."""
    from mtstudio.kernel.drawing_sheet import compose_sheet
    from mtstudio.kernel.geometry_export import _compound, _shapes, evaluated_meshes
    parsed = parse_drawing(source)
    if parsed.get('harness') or parsed.get('piping') is not None:
        raise ValueError('The sizes of this sheet are changed in the model')
    subject = resolve_subject(root, parsed['subject'], source_path)
    meshes = evaluated_meshes(root, subject, model)[0]
    shapes, _ = _shapes(meshes)
    if not shapes:
        raise ValueError('The model does not build with that size')
    inputs = _sheet_inputs(parsed)
    if inputs['dimensions'] not in ('overall', 'none', False):      # the marked and toleranced sizes have dimensions of their own
        from mtstudio.studio.size_tolerances import for_drawing
        inputs['toleranced'], _ = for_drawing(root, subject, model)
    return compose_sheet(_compound(shapes), parsed['descriptor'].get('title') or Path(subject).stem, meshes, **inputs)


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
