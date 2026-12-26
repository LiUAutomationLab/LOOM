"""Import STEP: a STEP file (a part or a whole assembly, from CATIA, SolidWorks, NX ...) becomes a project of exact STEP bodies, and any part can
afterwards be converted to editable MT on request.

Import never rebuilds anything. It splits the file into its parts (each kept as its own STEP file, read back exactly), turns surface-only bodies
(the fasteners) into solids that share their geometry, and writes one MT class per part plus an assembly that places every instance. Convert
then rebuilds one chosen part as sketches and sheet-metal features (tools/step_to_mt_batch.py), next to the exact one, which stays.

The work runs in a separate Python process (a crash inside the geometry library must not take the Studio down) and is followed through a job.
"""
import json
import math
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from mtstudio.child_python import isolated_command
from mtstudio.language.mt_names import mt_name
from mtstudio.language.mt_written import check_folder, check_written

ROOT = Path(__file__).resolve().parents[2]
JOBS = {}
MAX_BYTES = 600_000_000


def _job(kind):
    job = {'id': uuid.uuid4().hex[:12], 'kind': kind, 'state': 'running', 'message': 'Starting', 'percent': 0, 'result': None, 'error': None, 'started': time.time()}
    JOBS[job['id']] = job
    return job


def status(job_id):
    job = JOBS.get(job_id)
    if job is None:
        raise ValueError('Unknown import job')
    return {key: job[key] for key in ('id', 'kind', 'state', 'message', 'percent', 'result', 'error')} | {'seconds': round(time.time() - job['started'])}


def project_name(file_name):
    """A class-safe project name from a file name: letters and digits, starting with a letter ("6658K721.STEP" -> Step6658K721)."""
    return mt_name(Path(file_name).stem, style='title', prefix='Step', max_len=40)


def _text(value):
    """Outside text (a part or file name) as the inside of an MT string or a one-line comment: no quote, backslash or line break."""
    return ' '.join(str(value).replace('\\', '/').replace('"', "'").split())


def _free_name(library, base):
    from mtstudio.studio.studio_naming import free_project_name
    return free_project_name(library, base)      # not a project already, nor a standard class's name (box.stl must not make a second Box)


def _run(job, command, low, high, label, timeout):
    job['message'], job['percent'] = label, low
    done = subprocess.run(isolated_command(*command), capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    if done.returncode != 0:
        text = (done.stderr or done.stdout).strip()
        raise RuntimeError(f'{label} failed' + (': ' + text.splitlines()[-1][:300] if text else ''))
    job['percent'] = high
    return done.stdout


# what a writer puts where the copy of a part has no name of its own: nothing, a number, NAUO12, =>[0:1:1:2] (Open CASCADE)
_NO_REF = re.compile(r'\??|\d+|NAUO\d+|=>\[.*', re.I)


def real_ref(ref):
    """The name the file gives this copy of a part ("left pin"), or '' when the writer only numbered it."""
    ref = str(ref or '').strip()
    return '' if _NO_REF.fullmatch(ref) else ref


def _said(name, class_name):
    """The name as the file writes it, for the text people read; nothing when the MT name already is that name."""
    name = _text(name)
    return name if name and name != class_name else ''


def part_text(class_name, slug, project, part):
    """The class of one part of the file. `part`: its row in parts.json (name, how many solids)."""
    name = _said(part['name'], class_name)
    several = '\n    body.bodies = "all";' if part.get('solids', 1) > 1 else ''
    return f'''MT {class_name} {{
  descriptor {{ role Part; usage Template; }}
  about {{ summary "{name or class_name}, read straight from its STEP file: exact, and loads in about a second. Use Convert to editable MT to rebuild it as sketches and features."; }}
  outputs {{
    output Solid solid source steps.body.solid;
  }}
  parameters {{ }}
  steps {{
    module Geometry.Import.ImportStep body;
    body.path = "User Library/{project}/reference/{slug}.step";
    body.unit = "mm";{several}
  }}
}}
'''


def _number(value, digits):
    text = f'{value:.{digits}f}'.rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def _place(label, port, matrix):
    """(the lines that put one part or sub-assembly at its place, the port to read it from). A shift and a turn about the vertical axis are the
    place inputs of the part itself (mtstudio/language/mt_place.py); a part the file tilts gets its whole place in one move after it."""
    r, t = [row[:3] for row in matrix], [row[3] for row in matrix]
    level = abs(r[2][2] - 1) < 1e-9 and all(abs(v) < 1e-9 for v in (r[0][2], r[1][2], r[2][0], r[2][1]))
    if level:
        angle = math.degrees(math.atan2(r[1][0], r[0][0]))
        values = [('placeDx', t[0], 6, 'mm'), ('placeDy', t[1], 6, 'mm'), ('placeDz', t[2], 6, 'mm'), ('placeAngle', angle, 9, 'deg')]
        return [f'    {label}.{key} = {_number(value, digits)} {unit};' for key, value, digits, unit in values if _number(value, digits) != '0'], f'{label}.{port}'
    numbers = ', '.join(_number(value, 12) for row, shift in zip(r, t) for value in (*row, shift / 1000))
    many = port == 'parts'
    cls, given, given_out = ('PlaceSolids', 'solids', 'placed') if many else ('MoveCopy', 'solid', 'solid')
    return [f'    module Geometry.Operations.{cls} {label}_move;', f'    {label}_move.{given} = {label}.{port};',
            f'    {label}_move.matrix = [{numbers}];'], f'{label}_move.{given_out}'


def _labels(children, class_of):
    """A name in the assembly for each copy: the one the file gives the copy, else the part's own (pin, or pin_1, pin_2 for several)."""
    count, seen, used, out = {}, {}, {'part_Fasteners', 'Fasteners'}, []
    for child in children:
        count[child['key']] = count.get(child['key'], 0) + 1

    def small(name):
        return name[:1].lower() + name[1:] if name[1:2].islower() or len(name) == 1 else name
    for child in children:
        key = child['key']
        seen[key] = seen.get(key, 0) + 1
        own = small(class_of[key].rsplit('.', 1)[-1])
        ref = real_ref(child['ref'])
        name = small(mt_name(ref, style='keep', prefix='Part', max_len=80)) if ref else own if count[key] == 1 else f'{own}_{seen[key]}'
        name = mt_name(name, style='keep', prefix='part', taken=used, max_len=100)
        used.update((name, f'{name}_move'))
        out.append(name)
    return out


def assembly_text(class_name, children, class_of, summary, *, project='', fasteners=False):
    """One level of the file as an assembly: each part and sub-assembly is inserted once, at the place the file gives it in this level.
    `children`: rows of parts.json ({kind, key, ref, matrix}); `class_of`: {key: its qualified class}."""
    outputs, body = [], []
    if fasteners:
        body.append(f'    module {project}.stepparts.Fasteners_{project} part_Fasteners;')
        outputs.append('    output Solid Fasteners source steps.part_Fasteners.solid;')
    for child, label in zip(children, _labels(children, class_of)):
        whole = child['kind'] == 'assembly'
        lines, port = _place(label, 'parts' if whole else 'solid', child['matrix'])
        ref = _said(real_ref(child['ref']), label)
        if ref:
            body.append(f'    // {ref}')
        body += [f'    module {class_of[child["key"]]} {label};', *lines]
        outputs.append(f'    output {"List<Solid>" if whole else "Solid"} {label} source steps.{port};')
    return '\n'.join([f'MT {class_name} {{', '  descriptor { role Assembly; usage Template; }', f'  about {{ summary "{summary}"; }}', '  outputs {'] +
                     outputs + ['  }', '  parameters { }', '  steps {'] + body + ['  }', '}', ''])


def _joints_text(joints):
    descriptions = []
    for joint in joints:
        kinds = [kind.lower().replace('_', ' ') for pair in joint['pairs'] for kind in pair['types']]
        links = ' to '.join(joint['links'])
        descriptions.append(_text(f"{joint['name'] or joint['id']} ({', '.join(kinds) or 'joint'}, {links})"))
    return f" Imported joints: {', '.join(descriptions)}. Original frames, limits and motion data are in reference/kinematics/source.step."


def _count(number, word, many=None):
    return f'{number} {word if number == 1 else many or word + "s"}'


def top_summary(index, source_name, fasteners, *, tail=''):
    levels = len(index['assemblies'])
    return (f"{_count(len(index['instances']), 'part')}{' in ' + _count(levels, 'sub-assembly', 'sub-assemblies') if levels else ''}"
            f"{' and the fasteners' if fasteners else ''} of {_text(source_name)}, each exact from its STEP file and placed where the file places it. "
            f'Right-click a part and choose Convert to editable MT to rebuild it as features.{tail}')


def write_model(folder, project, index, original_name, fasteners):
    """The MT files of an imported file, from its parts.json: a part file for each different part (stepparts/), an assembly file for each level of
    the file (assemblies/) and the top one, <project>.mt. A file of one part is one part file, the project's own. Returns {key: library path}."""
    tail = _joints_text(index['joints']) if index.get('joints') else ''
    children, files = index['top']['children'], {}
    write = lambda path, text: path.write_text(text, encoding='utf-8', newline='\n')
    if single_part(index) and not fasteners:
        [(slug, part)] = index['parts'].items()
        text = part_text(project, slug, project, {**part, 'name': part['name'] or original_name})
        write(folder / f'{project}.mt', text.replace('features."', f'features.{tail}"', 1) if tail else text)
        return {slug: f'User Library/{project}/{project}.mt'}
    class_of = {slug: f'{project}.stepparts.{slug}' for slug in index['parts']} | {key: f'{project}.assemblies.{key}' for key in index['assemblies']}
    for slug, part in index['parts'].items():
        write(folder / 'stepparts' / f'{slug}.mt', part_text(slug, slug, project, part))
        files[slug] = f'User Library/{project}/stepparts/{slug}.mt'
    if index['assemblies']:
        (folder / 'assemblies').mkdir(exist_ok=True)
    for key, row in index['assemblies'].items():
        summary = f"{_said(row['name'], key) or key}, a sub-assembly of {_text(original_name)}: {_count(len(row['children']), 'part')} placed where the file places {'it' if len(row['children']) == 1 else 'them'}."
        write(folder / 'assemblies' / f'{key}.mt', assembly_text(key, row['children'], class_of, summary))
        files[key] = f'User Library/{project}/assemblies/{key}.mt'
    name = _said(index['top']['name'], project)
    summary = (f'{name}: ' if name else '') + top_summary(index, original_name, fasteners, tail=tail)
    write(folder / f'{project}.mt', assembly_text(project, children, class_of, summary, project=project, fasteners=fasteners))
    return files


def single_part(index):
    """True for a file of one part that stands where it is drawn: it stays one part file, with no assembly around it."""
    children = index['top']['children']
    return len(children) == 1 and children[0]['kind'] == 'part' and len(index['parts']) == 1 and all(
        abs(value - (1.0 if i == j else 0.0)) < 1e-9 for i, row in enumerate(children[0]['matrix']) for j, value in enumerate(row))


def import_notes(index, fasteners, left_out=0):
    """What a person should know about the import, in plain sentences: what is not as the file has it, and where it went."""
    parts, notes = index['parts'], []
    named = lambda rows: ', '.join(rows[:4]) + (f' and {len(rows) - 4} more' if len(rows) > 4 else '')
    turned = [slug for slug, part in parts.items() if part.get('mirrored')]
    if turned:
        notes.append(f'The file places a mirror image of {_count(len(turned), "part")}. Each opposite hand is a part file of its own: {named(turned)}.')
    sized = [slug for slug, part in parts.items() if part.get('scale', 1.0) != 1.0]
    if sized:
        notes.append(f'The file places {_count(len(sized), "part")} at another size. Each size is a part file of its own: {named(sized)}.')
    nameless = [slug for slug, part in parts.items() if not part['name']] + [key for key, row in index['assemblies'].items() if not row['name']]
    if nameless:
        notes.append(f'The file gives no name to {_count(len(nameless), "part or sub-assembly", "parts or sub-assemblies")}, so LOOM named {"it" if len(nameless) == 1 else "them"}: {named(nameless)}.')
    loose = [slug for slug, part in parts.items() if part.get('surfaces')]
    if loose:
        notes.append(f'{named(loose)} also {"has" if len(loose) == 1 else "have"} surfaces that are not part of a solid. Only the solids are in the model.')
    number = index.get('skipped_non_solid_instances', 0)
    if fasteners:
        notes.append(f'{_count(number, "body that is a surface", "bodies that are surfaces")} in the file {"was" if number == 1 else "were"} made into {"a solid" if number == 1 else "solids"}'
                     f'{", in the top assembly and not in the sub-assemblies" if index["assemblies"] else ""}.'
                     + (f' {_count(left_out, "shape")} could not be made into a solid and {"is" if left_out == 1 else "are"} not in the model.' if left_out else ''))
    elif number:
        notes.append(f'{_count(number, "body that is a surface", "bodies that are surfaces")} could not be made into {"a solid" if number == 1 else "solids"} and {"is" if number == 1 else "are"} not in the model.')
    return notes


def read_parts(job, stp, reference, project, taken, name_source, endings=()):
    """Split the STEP file into its parts and its product structure (tools/step_parts.py): the parts.json it wrote. `endings`: part names
    that keep the material after them."""
    options = reference / 'import_options.json'
    options.write_text(json.dumps({'project': project, 'taken': sorted(taken), 'endings': sorted(endings)}), encoding='utf-8')
    try:
        _run(job, [ROOT / 'tools' / 'step_parts.py', stp, reference, name_source, options], 5, 45, 'Reading the parts', 1800)
    finally:
        options.unlink(missing_ok=True)
    return json.loads((reference / 'parts.json').read_text(encoding='utf-8'))


def class_names_taken(library, project):
    """The class names an import may not give a part: the standard classes' own, and the ones the importer uses itself."""
    from mtstudio.studio.studio_naming import standard_names
    return {*standard_names(library), project, 'Fasteners', f'Fasteners_{project}'}


def import_file(job, library, stp, original_name, create_project, name_source='product', keep_joints=True):
    library = Path(library)
    folder = None       # set once this call has made the project folder: only then is there something of ours to take away
    try:      # naming and making the project too: a failure there left the job 'running' for good
        project = _free_name(library, project_name(original_name))
        create_project(library, project)
        folder = library / 'User Library' / project
        reference, stepparts = folder / 'reference', folder / 'stepparts'
        reference.mkdir(exist_ok=True)
        stepparts.mkdir(exist_ok=True)
        index = read_parts(job, stp, reference, project, class_names_taken(library, project), name_source)
        index['named_by'] = name_source      # an update names the parts the same way (step_update)
        (reference / 'parts.json').write_text(json.dumps(index, indent=1), encoding='utf-8')
        if keep_joints:
            from .step_kinematics import read_joints
            joints = read_joints(stp)
            if joints:
                archive = reference / 'kinematics'
                archive.mkdir()
                shutil.copyfile(stp, archive / 'source.step')
                index['joints'] = joints
                (reference / 'parts.json').write_text(json.dumps(index, indent=1), encoding='utf-8')
        fasteners = False
        if index.get('skipped_non_solid_instances'):
            _run(job, [ROOT / 'tools' / 'step_fasteners.py', stp, reference], 45, 80, 'Making solids of the surface bodies (fasteners)', 3600)
            fasteners = (reference / 'Fasteners.step').is_file()
            if fasteners:
                try:      # the CATIA names of the fasteners; without them the fasteners are named by size
                    _run(job, [ROOT / 'tools' / 'step_fastener_names.py', stp, reference / 'Fasteners.json'], 80, 83, 'Reading the fastener names', 1800)
                except RuntimeError:
                    pass
        if not index['instances'] and not fasteners:
            raise ValueError('There is no solid body in this file, so there is no part to import. To bring in its surfaces, use Import surfaces on the Insert tab')
        job['message'], job['percent'] = 'Writing the model', 85
        files, left_out = write_model(folder, project, index, original_name, fasteners), 0
        if fasteners:      # a class for each fastener shape and one body for every fastener, listed by designation
            said = _run(job, [ROOT / 'tools' / 'step_fastener_classes.py', folder, project, folder / f'{project}.mt'], 88, 94, 'Writing the fastener classes', 1800)
            found = re.search(r'(\d+) shapes left out', said)
            left_out = int(found.group(1)) if found else 0
        try:      # the text of the file: part numbers, names, descriptions, who exported it
            _run(job, [ROOT / 'tools' / 'step_details.py', stp, folder, '--patch'], 94, 97, 'Keeping the text of the file', 600)
        except RuntimeError:
            pass
        if not any(stepparts.iterdir()):      # a file of one part is the project's own file
            stepparts.rmdir()
        job['message'] = 'Checking the model'
        check_folder(folder, library)      # a file that does not parse fails the import here, not when the model is opened
        job.update(state='done', percent=100, message='Done', result={
            'project': project, 'source_path': f'User Library/{project}/{project}.mt', 'parts': len(index['parts']), 'part_names': list(index['parts']),
            'part_files': [{'name': slug, 'original': part['name'], 'source_path': files[slug]} for slug, part in index['parts'].items()],
            'assemblies': len(index['assemblies']), 'instances': len(index['instances']), 'fasteners': fasteners, 'joints': index.get('joints', []),
            'notes': import_notes(index, fasteners, left_out)})
    except Exception as error:
        if folder is not None:      # a half-made project would show in the library and take the name from the next try
            shutil.rmtree(folder, ignore_errors=True)
        job.update(state='failed', error=str(error), message='Failed')


def start_import(library, stream, length, original_name, create_project, name_source='product', keep_joints=True, update=''):
    """Save an uploaded STEP file and import it in the background. `stream` is read for `length` bytes; `create_project` is the server's own
    (this module must not import the server module again: it may be running as __main__)."""
    if length <= 0 or length > MAX_BYTES:
        raise ValueError('The STEP file is empty or larger than 600 MB')
    if name_source not in ('instance', 'product', 'solid'):
        raise ValueError('Choose product, solid or instance names')
    if Path(original_name).suffix.lower() not in ('.stp', '.step'):
        raise ValueError('Choose a .stp or .step file')
    if update:      # an imported project read again from a newer file (step_update)
        from mtstudio.studio.step_update import check_project, update_project
        check_project(library, update)
    upload = Path(library) / '.imports'
    upload.mkdir(exist_ok=True)
    job = _job('import')
    stp = upload / f'{job["id"]}.stp'
    try:
        with open(stp, 'wb') as out:
            left = length
            while left:
                chunk = stream.read(min(1 << 20, left))
                if not chunk:
                    raise ValueError('The upload ended early')
                out.write(chunk)
                left -= len(chunk)
    except Exception as error:      # no part file left in .imports, and the job says why instead of waiting for good
        stp.unlink(missing_ok=True)
        job.update(state='failed', error=str(error), message='Failed')
        raise

    def work():
        try:
            if update:
                update_project(job, library, stp, original_name, update, keep_joints)
            else:
                import_file(job, library, stp, original_name, create_project, name_source, keep_joints)
        finally:
            stp.unlink(missing_ok=True)
    threading.Thread(target=work, daemon=True).start()
    return {'job': job['id']}


CONVERTER_NAMES = {'step_sheet.py': 'a sheet with straight flanges', 'step_curved_sheet.py': 'a sheet with curved flanges', 'step_skin_plate.py': 'a thin plate on a curved skin'}


def _how_converted(report):
    """One line for the user: how the part was rebuilt, and when it was slabs, why each sheet converter did not take it."""
    attempts = (report or {}).get('converters') or []
    used = next((a for a in attempts if a.get('result') == 'used'), None)
    if used:
        return f"Done: rebuilt as {CONVERTER_NAMES.get(used['converter'], used['converter'])}"
    if not attempts:
        return 'Done'
    why = '; '.join(f"{CONVERTER_NAMES.get(a['converter'], a['converter'])}: {a.get('why')}" for a in attempts)
    return f'Done as sketches and slabs ({why})'[:600]


def exact_part(library, source_path, what='Convert'):
    """(project, the name of its STEP file in reference/) of an imported part: its file in stepparts/, or the project's own file when the STEP file
    was one part. Anything else is refused: `what` names the command."""
    library = Path(library).resolve()
    path, parts = (library / source_path).resolve(), Path(source_path).parts
    place = len(parts) == 4 and parts[2] == 'stepparts' or len(parts) == 3 and Path(parts[2]).stem == parts[1]
    if not path.is_file() or not place or parts[0] != 'User Library' or not path.is_relative_to(library):
        raise ValueError(f'{what} works on a part that came in from a STEP file')
    match = re.search(r'body\.path = "User Library/[^/]+/reference/([^"/]+)\.step"', path.read_text(encoding='utf-8-sig'))
    if not match or not (library / 'User Library' / parts[1] / 'reference' / 'parts.json').is_file():
        raise ValueError(f'{what} works on a part that came in from a STEP file')
    if match.group(1).startswith('Fasteners'):
        raise ValueError('This body cannot be converted (fasteners stay as they are)')
    return parts[1], match.group(1)


def start_convert(library, source_path):
    """Rebuild one part of an imported project as editable MT, next to the exact one. `source_path` is the part's class file."""
    from mtstudio.studio.project_places import folder_for
    library = Path(library).resolve()
    project, slug = exact_part(library, source_path)
    place = f'{folder_for(library, project)}/{slug}.mt'
    if (library / 'User Library' / project / place).is_file():
        raise ValueError(f'{slug} is already converted: open {place} in the project (the exact import is unchanged)')
    job = _job('convert')

    def work():
        try:
            folder = library / 'User Library' / project
            job['message'], job['percent'] = f'Rebuilding {slug} as sketches and features', 10
            out = subprocess.run(isolated_command(ROOT / 'tools' / 'step_to_mt_batch.py', folder, slug), capture_output=True, text=True, timeout=1500, cwd=ROOT)
            lines = [json.loads(line) for line in out.stdout.splitlines() if line.startswith('{')]
            made = folder / place
            if out.returncode != 0 or not made.is_file() or (lines and lines[-1].get('error')):
                raise RuntimeError((lines[-1].get('error') if lines else '') or (out.stderr.strip().splitlines() or ['the converter produced no model'])[-1])
            check_written([made], library)
            report = lines[-1] if lines else None
            job.update(state='done', percent=100, message=_how_converted(report), result={'source_path': f'User Library/{project}/{place}', 'report': report})
        except Exception as error:
            job.update(state='failed', error=str(error)[:400], message='Failed')
    threading.Thread(target=work, daemon=True).start()
    return {'job': job['id']}
