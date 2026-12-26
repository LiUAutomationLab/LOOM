"""Update an imported STEP project from a newer STEP file (gap audit AS-159, 2026-12-13): the parts are read again and the assembly is kept.

Parts are matched by the name the import gave them. The exact body of each is replaced, so a mate or a hole someone added goes on working on the new
body. An assembly file nobody changed is written again, with the places of the new file. One that was changed (a mate, another place, a part more) is
kept as it is, and the person is told what the new file has at another place, more or less. Nothing is deleted. The files as they were before the
update are in reference/previous."""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path

from mtstudio.language.mt_written import check_folder
from mtstudio.studio import step_import as si
from mtstudio.language.path_scope import mt_files
from mtstudio.studio.project_places import folder_for

DESCRIPTOR = re.compile(r'(?m)^\s*(?:about|naturalLanguage|descriptor)\s*\{.*\}\s*$')


def projects(library) -> list[str]:
    """The projects of the User Library that came in from a STEP file."""
    return sorted(path.parent.parent.name for path in (Path(library) / 'User Library').glob('*/reference/parts.json')
                  if (path.parent.parent / f'{path.parent.parent.name}.mt').is_file())


def _body(text):
    """What an assembly file does, without its description and its comments: equal texts build the same."""
    return re.sub(r'\s+', ' ', re.sub(r'//[^\n]*', '', DESCRIPTOR.sub('', text))).strip()


def _index(folder):
    try:
        index = json.loads((folder / 'reference' / 'parts.json').read_text(encoding='utf-8'))
        return index if index.get('top') and isinstance(index.get('parts'), dict) else None
    except (OSError, ValueError):
        return None


def _written(folder, project, index, name, fasteners):
    """{place in the project: text} of the MT files an import of this parts.json writes."""
    with tempfile.TemporaryDirectory(prefix='mt_step_') as at:
        at = Path(at)
        (at / 'stepparts').mkdir()
        si.write_model(at, project, index, name, fasteners)
        return {path.relative_to(at).as_posix(): path.read_text(encoding='utf-8') for path in mt_files(at)}


def _data(path):
    """The geometry of a STEP file as text: its header holds the time it was written."""
    text = path.read_bytes()
    return text[text.find(b'DATA;'):]


def _named(rows):
    return ', '.join(rows[:5]) + (f' and {len(rows) - 5} more' if len(rows) > 5 else '')


def _differences(before, after):
    """What one level of the new file has that the old one had not, in words: copies more, copies less and copies at another place."""
    def rows(children):
        seen, out = {}, {}
        for child in children:
            name = si.real_ref(child['ref']) or child['key']
            seen[name] = seen.get(name, 0) + 1
            out[name if seen[name] == 1 else f'{name} ({seen[name]})'] = child
        return out
    old, new = rows(before), rows(after)
    moved = [name for name in old if name in new and old[name]['key'] == new[name]['key']
             and any(abs(a - b) > 1e-6 for x, y in zip(old[name]['matrix'], new[name]['matrix']) for a, b in zip(x, y))]
    said = []
    for names, words in (([name for name in new if name not in old], 'has more'), ([name for name in old if name not in new], 'no longer has'), (moved, 'has at another place')):
        if names:
            said.append(f'{words}: {_named(names)}')
    return '; '.join(said)


def check_project(library, project):
    """(folder, its parts.json) of a project an update works on; refused in plain words otherwise."""
    folder = Path(library) / 'User Library' / str(project or '')
    if not re.fullmatch(r'[A-Za-z_]\w*', str(project or '')) or not folder.is_dir():
        raise ValueError('Choose the project to update')
    index = _index(folder)
    if index is None:
        raise ValueError(f'{project} was not imported from a STEP file by this version of LOOM, so it cannot be updated. Import the file as a new project')
    return folder, index


def update_project(job, library, stp, original_name, project, keep_joints=True):
    library = Path(library)
    undo = []       # (file, what it held, or None for a file that was not there)

    def put(path, data):
        undo.append((path, path.read_bytes() if path.exists() else None))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    work = Path(tempfile.mkdtemp(prefix='mt_step_update_'))
    try:
        folder, old = check_project(library, project)
        reference = folder / 'reference'
        fasteners = (reference / 'Fasteners.step').is_file()
        new = si.read_parts(job, stp, work, project, si.class_names_taken(library, project), old.get('named_by', 'product'),
                            [part['product'] for part in old['parts'].values() if part.get('product', '').endswith(']')])      # Pin_Steel of an older import stays Pin_Steel
        if not new['instances']:
            raise ValueError('There is no solid body in this file, so there is nothing to update from')
        one = si.single_part(old) and not fasteners
        if one != (si.single_part(new) and not fasteners):
            held = lambda single: 'one part' if single else 'an assembly'
            raise ValueError(f'{project} was imported as {held(one)}, and this file is {held(not one)}. Import it as a new project')
        if one:      # the part keeps the name the project's own file reads
            [was], [now] = old['parts'], new['parts']
            if was != now:
                (work / f'{now}.step').replace(work / f'{was}.step')
                new['parts'] = {was: new['parts'][now]}
                new['top']['children'][0]['key'] = was
        job['message'], job['percent'] = 'Writing the new parts', 60
        before, after = _written(folder, project, old, original_name, fasteners), _written(folder, project, new, original_name, fasteners)
        notes, changed, added = [], [], [slug for slug in new['parts'] if slug not in old['parts']]
        removed = [slug for slug in old['parts'] if slug not in new['parts']]
        files = {}       # place in the project: its new bytes
        for slug in new['parts']:
            body, there = work / f'{slug}.step', reference / f'{slug}.step'
            if not there.is_file() or _data(there) != _data(body):
                files[f'reference/{slug}.step'] = body.read_bytes()
                if slug not in added:
                    changed.append(slug)
        kept = []
        for place, text in after.items():
            path = folder / place
            if not path.is_file():
                files[place] = text.encode('utf-8')
            elif place.startswith('stepparts/') or one:
                continue      # it reads the new body; what someone wrote in it stays
            elif place in before and _body(path.read_text(encoding='utf-8-sig')) == _body(before[place]):
                if _body(text) != _body(before[place]):
                    files[place] = text.encode('utf-8')
            else:
                kept.append(place)
        levels = lambda index: {f'assemblies/{key}.mt': row['children'] for key, row in index['assemblies'].items()} | {f'{project}.mt': index['top']['children']}
        for place in kept:
            said = _differences(levels(old).get(place, []), levels(new)[place])
            notes.append(f'{Path(place).stem} was changed since the import, so it is kept as it is.' + (f' The new file {said}.' if said else ''))
        if changed:
            notes.insert(0, f'{si._count(len(changed), "part has", "parts have")} a new shape: {_named(changed)}.')
        if added:
            notes.append(f'New in the file: {_named(added)}.' + (' Add it from stepparts where you want it.' if kept and len(added) == 1 else ' Add them from stepparts where you want them.' if kept else ''))
        if removed:
            notes.append(f'No longer in the file: {_named(removed)}. {"Its file is" if len(removed) == 1 else "Their files are"} still in the project.')
        converted = folder_for(folder.parents[1], folder.name)
        rebuilt = [slug for slug in changed if (folder / converted / f'{slug}.mt').is_file()]
        if rebuilt:
            notes.append(f'{_named(rebuilt)} {"was" if len(rebuilt) == 1 else "were"} converted to editable MT from the old file. The editable version is not changed.')
        if fasteners or new.get('skipped_non_solid_instances'):
            notes.append('The surface bodies (fasteners) are not read again. Import the file as a new project to get them.')
        if keep_joints:
            from .step_kinematics import read_joints
            new['joints'] = read_joints(stp)
            if new['joints']:
                files['reference/kinematics/source.step'] = Path(stp).read_bytes()
        if not any(not place.endswith('parts.json') for place in files) and not kept:
            notes.append('The file holds the same parts at the same places, so nothing is changed.')
        new['named_by'] = old.get('named_by', 'product')
        new['removed'] = removed
        files['reference/parts.json'] = json.dumps(new, indent=1).encode('utf-8')
        previous = reference / 'previous'
        shutil.rmtree(previous, ignore_errors=True)
        for place in files:      # an MT file gets another ending there, so it is not a class of the library
            if (folder / place).is_file():
                copy = previous / (place + '.txt' if place.endswith('.mt') else place)
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(folder / place, copy)
        for place, data in files.items():
            put(folder / place, data)
        job['message'], job['percent'] = 'Building the model with the new parts', 85
        check_folder(folder, library)
        source = f'User Library/{project}/{project}.mt'
        notes += _problems(library, source)
        at = lambda slug: source if one else f'User Library/{project}/stepparts/{slug}.mt'
        job.update(state='done', percent=100, message='Done', result={
            'project': project, 'source_path': source, 'updated': True, 'parts': len(new['parts']), 'part_names': list(new['parts']),
            'part_files': [{'name': slug, 'original': part['name'], 'source_path': at(slug)} for slug, part in new['parts'].items()],
            'assemblies': len(new['assemblies']), 'instances': len(new['instances']), 'fasteners': fasteners, 'joints': new.get('joints', []),
            'changed': changed, 'added': added, 'removed': removed, 'kept': kept, 'notes': notes})
    except Exception as error:
        for path, data in reversed(undo):
            path.unlink(missing_ok=True) if data is None else path.write_bytes(data)
        job.update(state='failed', error=str(error), message='Failed')
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _problems(library, source):
    """What the build of the updated model says: a mate whose face is gone, a hole that no longer meets its part."""
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    try:
        built = evaluate_library_workspace(library, {'source_path': source})
    except Exception as error:      # the files are right and parsed: the person sees the same message when the model is opened
        return [f'The model does not build with the new parts: {error}']
    failed = built.get('compilation_error') or built.get('evaluation_error')
    wire, rows = built.get('wireframe') or {}, []
    if failed:
        rows.append(f'The model does not build with the new parts: {failed}')
    for where in (built, wire):
        for key in ('warnings', 'mate_warnings', 'output_warnings'):
            rows += [str(row.get('message') or row) if isinstance(row, dict) else str(row) for row in where.get(key) or []]
    return list(dict.fromkeys(rows))[:8]
