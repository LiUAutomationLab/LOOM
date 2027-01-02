"""Bring a STEP file from this computer into the library for agents: the File > Import STEP of the Studio, by path (feedback 20261221-632f0817:
an agent asked to rebuild a CATProduct had no way to read it, nor the STEP export beside the course files).

- file.import_step: a .stp/.step file anywhere on this computer becomes a project of exact STEP parts and an assembly that places every
  instance (studio/step_import.py: the same import a person runs, split into parts, fasteners made solid, part numbers kept). The answer
  lists the parts with their size and volume and every instance with where it stands, so each part can then be rebuilt as MT.
- file.import_status: a large assembly takes minutes, so the import runs as a job; this follows it and gives the same answer when it ends.

The Studio reads STEP, not a CAD program's own files. Given a CATPart or CATProduct (or a SolidWorks, NX, Creo or Inventor file) the tool
says so, names the STEP files in the same folder and the one above, and how to write one from CATIA.

What it writes is a new project, as the person's own import does; nothing already in the library is changed. An agent held to one project
(a Chat build, a pinned MCP connection) may read the project it imported (outside_agent.imported), so it can rebuild the parts where it works. The file it reads is not
copied: the parts are written as STEP files of their own inside the project.
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source

STEP_ENDINGS = ('.stp', '.step')
NATIVE = {'.catpart': 'CATIA', '.catproduct': 'CATIA', '.cgr': 'CATIA', '.3dxml': '3DEXPERIENCE', '.sldprt': 'SolidWorks', '.sldasm': 'SolidWorks',
          '.prt': 'NX or Creo', '.asm': 'Creo', '.ipt': 'Inventor', '.iam': 'Inventor', '.x_t': 'Parasolid', '.x_b': 'Parasolid', '.jt': 'JT'}
WAIT = 90           # seconds a call waits for the job before it answers with its progress
NEARBY = 40         # STEP files named at most, when the file given is not one
INSTANCES = 300     # instances listed at most (the count is always given)
CATIA_EXPORT = ('In CATIA V5: open the CATProduct, File > Save As, Save as type "stp", with Tools > Options > General > Compatibility > STEP '
                'set to AP214, millimetres and solids. For one file per part, the macro in docs/kernel/CATIA_STEP_EXPORT.md. Then call '
                'file_import_step with the .stp file.')


def _create_project():
    """The running Studio's own create_project (registers the project with the knowledge index). The server may run as __main__: importing it
    again would load a second copy of it, so the loaded one is used when there is one."""
    for name in ('mtstudio.studio.studio_server', '__main__'):
        module = sys.modules.get(name)
        if module is not None and callable(getattr(module, 'create_project', None)):
            return module.create_project
    from mtstudio.studio.studio_server import create_project
    return create_project


def _steps_near(path: Path) -> list[str]:
    """STEP files in the folder of `path` and the folder above it (two levels down from there), those named like it first."""
    found, seen = [], set()
    for base, depth in ((path.parent, 1), (path.parent.parent, 3)):
        if not base.is_dir():
            continue
        for found_path in _walk(base, depth):
            key = str(found_path).casefold()
            if key not in seen:
                seen.add(key)
                found.append(found_path)
            if len(found) >= 400:
                break
    stem = path.stem.split(' ')[0].casefold()
    found.sort(key=lambda item: (stem not in item.name.casefold(), str(item).casefold()))
    return [str(item) for item in found[:NEARBY]]


def _walk(base: Path, depth: int):
    try:
        entries = sorted(base.iterdir(), key=lambda item: item.name.casefold())
    except OSError:
        return
    for entry in entries:
        if entry.is_file() and entry.suffix.lower() in STEP_ENDINGS:
            yield entry
        elif entry.is_dir() and depth > 1 and not entry.name.startswith('.'):
            yield from _walk(entry, depth - 1)


def _file(path) -> Path:
    text = str(path or '').strip().strip('"').strip("'")
    if not text:
        raise ToolError('Give the full path of the STEP file on this computer.', hint='Such as C:\\Users\\you\\Desktop\\cad\\bracket.stp.')
    given = Path(text).expanduser()
    if not given.is_absolute():
        raise ToolError(f'{text} is not a full path.', hint='Give the whole path from the drive, such as C:\\Users\\you\\Desktop\\cad\\part.stp. '
                        'A file already in the library is opened with file_switch instead.')
    if given.is_dir():
        near = [str(item) for item in _walk(given, 3)][:NEARBY]
        raise ToolError(f'{given} is a folder; name the STEP file in it.', hint=('STEP files in it: ' + '; '.join(near)) if near else
                        'It has no .stp or .step file. ' + CATIA_EXPORT)
    if not given.is_file():
        raise ToolError(f'There is no file at {given}.', hint='Check the path; a path copied from Explorer keeps its spaces, which is fine here.')
    ending = given.suffix.lower()
    if ending in NATIVE:
        near = _steps_near(given)
        said = (f'{given.name} is a {NATIVE[ending]} file. The Studio reads STEP files, not {NATIVE[ending]}\'s own format, so it cannot be '
                'imported as it is.')
        if near:
            raise ToolError(said + ' These STEP files are near it: ' + '; '.join(near),
                            hint='Import the one that is the same product (its name says so) with file_import_step. If none is, ' + CATIA_EXPORT)
        raise ToolError(said + ' There is no STEP file in its folder or the folder above.',
                        hint=('Ask the person for a STEP export of it. ' + CATIA_EXPORT) if NATIVE[ending] == 'CATIA' else
                        f'Ask the person for a STEP export of it (in {NATIVE[ending]}: Save As or Export, type STEP AP242).')
    if ending not in STEP_ENDINGS:
        raise ToolError(f'{given.name} is not a STEP file (.stp or .step).', hint='Pictures and drawings go in the Chat as attachments; a mesh (.stl, .obj) is opened with File > Open.')
    from mtstudio.studio.step_import import MAX_BYTES
    size = given.stat().st_size
    if not 0 < size <= MAX_BYTES:
        raise ToolError(f'{given.name} is {"empty" if not size else "larger than 600 MB"}.', hint='Nothing was imported.')
    with open(given, 'rb') as stream:      # a CATIA macro's SaveAs writes its own format under a .stp name (docs/kernel/CATIA_STEP_EXPORT.md)
        head = stream.read(256).lstrip(b'\xef\xbb\xbf \r\n\t')
    if not head.startswith(b'ISO-10303-21'):
        raise ToolError(f'{given.name} is named .stp but is not a STEP file: a STEP file starts with ISO-10303-21.',
                        hint='It may be a CATIA file saved under a STEP name. ' + CATIA_EXPORT)
    return given


def _answer(context: ToolContext, job: dict) -> dict:
    """What an agent needs from a job: its progress while it runs, the parts and their places when it is done, why when it failed."""
    state = {'job': job['id'], 'state': job['state'], 'message': job['message'], 'percent': job['percent'], 'seconds': round(time.time() - job['started'])}
    if job['state'] == 'running':
        return result({**state, 'next': f'file_import_status(job="{job["id"]}") waits for it and gives the parts when it is done.'})
    if job['state'] == 'failed':
        raise ToolError(f'The import failed: {job["error"]}', hint='Nothing was kept: a half-made project is taken away.')
    out = job['result']
    import json
    folder = Path(context.root) / 'User Library' / out['project']
    try:
        index = json.loads((folder / 'reference' / 'parts.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        index = {'parts': {}, 'instances': []}
    files = {row['name']: row['source_path'] for row in out['part_files']}
    parts = [{'part': slug, 'name': row.get('name') or slug, 'source_path': files.get(slug, ''), 'size_mm': row.get('size_mm'), 'volume_mm3': row.get('volume_mm3'),
              'solids': row.get('solids'), 'material': row.get('material') or None} for slug, row in index['parts'].items()]
    places = [{'part': row['part'], 'instance': row.get('ref') or '', 'at_mm': [round(line[3], 3) for line in row['matrix']],
               'turn': [[round(value, 6) for value in line[:3]] for line in row['matrix']]} for row in index['instances'][:INSTANCES]]
    context.forget('library')      # the new project is in the library listing from now on
    held = context.state.setdefault('imported_projects', [])      # a pinned agent may read what it imported (outside_agent.imported)
    if out['project'] not in held:
        held.append(out['project'])
    return result({**state, 'project': out['project'], 'source_path': out['source_path'], 'parts': parts, 'instances': len(index['instances']),
                   'placements': places, 'placements_left_out': max(0, len(index['instances']) - INSTANCES), 'assemblies': out['assemblies'],
                   'fasteners': out['fasteners'], 'joints': out.get('joints') or [], 'notes': out.get('notes') or [],
                   'next': (f'Each part is an exact STEP body in its own class, in the new project {out["project"]} (you may read it even when you work in '
                            'one project only). Rebuild them as MT where you work: match each size_mm and volume_mm3, and place each part at its at_mm '
                            'and turn. file_switch or studio_read_mt opens the imported assembly. A person can delete the imported project from the Library.')},
                  [source('model', out['source_path'], out['project'])])


def _wait(job: dict, seconds: float):
    end = time.time() + max(0.0, min(float(seconds), 600.0))
    while job['state'] == 'running' and time.time() < end:
        time.sleep(0.5)


def _import(context: ToolContext, path, names='product', wait=WAIT):
    stp = _file(path)
    if names not in ('product', 'instance', 'solid'):
        raise ToolError('names is product, instance or solid.', hint='product: the part numbers of the CAD file (the usual choice).')
    from mtstudio.studio import step_import
    job = step_import._job('import')
    job['source'] = str(stp)
    root = Path(context.root)
    threading.Thread(target=step_import.import_file, args=(job, root, stp, stp.name, _create_project(), names, True), daemon=True).start()
    _wait(job, wait)
    return _answer(context, job)


def _status(context: ToolContext, job, wait=WAIT):
    from mtstudio.studio import step_import
    found = step_import.JOBS.get(str(job or '').strip())
    if found is None or found.get('kind') != 'import':
        raise ToolError(f'There is no import job {job}.', hint='The job id is the one file_import_step answered with; jobs end with a Studio restart.')
    _wait(found, wait)
    return _answer(context, found)


register(Tool('file.import_step', 'Import a STEP file from this computer',
              'Bring a STEP file (.stp, .step: a part or a whole assembly, from CATIA, SolidWorks, NX ...) into the library by its full path on this '
              'computer, as File > Import STEP does: a new project with every part as an exact STEP body and an assembly that places each instance. '
              'Answers with the parts (size_mm, volume_mm3, their files) and where each instance stands (at_mm, turn), to rebuild them as MT. A large '
              'assembly takes minutes: when the answer says running, call file_import_status. A CATPart or CATProduct is not read: the answer names '
              'the STEP files near it and how to export one.',
              (Param('path', 'string', 'The full path of the .stp or .step file, such as C:\\Users\\you\\Desktop\\cad\\bracket.stp'),
               Param('names', 'string', 'Name the parts by product (part numbers, the default), instance or solid', False, default='product'),
               Param('wait', 'number', 'Seconds to wait for it to finish before answering (default 90, at most 600)', False, default=WAIT)),
              _import, access='propose', returns='{job, state, percent, project, source_path, parts: [{part, name, source_path, size_mm, volume_mm3}], instances, placements: [{part, at_mm, turn}], notes}',
              example='file_import_step(path="C:\\\\Users\\\\you\\\\Videos\\\\bracket.stp")'))
register(Tool('file.import_status', 'Follow a STEP import', 'Wait for an import that file_import_step started and answer as it does: its progress while it '
              'runs, the parts and where each instance stands when it is done.',
              (Param('job', 'string', 'The job id file_import_step answered with'),
               Param('wait', 'number', 'Seconds to wait (default 90, at most 600)', False, default=WAIT)),
              _status, access='propose', returns='as file_import_step', example='file_import_status(job="<job from file_import_step>")'))
