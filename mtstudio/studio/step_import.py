"""Import STEP: a STEP file (a part or a whole assembly, from CATIA, SolidWorks, NX ...) becomes a project of exact STEP bodies, and any part can
afterwards be converted to editable MT on request.

Import never rebuilds anything. It splits the file into its parts (each kept as its own STEP file, read back exactly), turns surface-only bodies
(the fasteners) into solids that share their geometry, and writes one MT class per part plus an assembly that places every instance. Convert
then rebuilds one chosen part as sketches and sheet-metal features (tools/step_to_mt_batch.py), next to the exact one, which stays.

The work runs in a separate Python process (a crash inside the geometry library must not take the Studio down) and is followed through a job.
"""
import json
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


def _axis_angle():
    sys.path.insert(0, str(ROOT / 'tools'))
    from step_assembly_mt import axis_angle
    return axis_angle


def part_text(class_name, slug, project, part_name):
    return f'''MT {class_name} {{
  descriptor {{ usage Template; }}
  naturalLanguage {{ summary "{_text(part_name)} read straight from its STEP file: exact, and loads in about a second. Use Convert to editable MT to rebuild it as sketches and features."; }}
  methodSignature {{
    output Solid solid source algorithm.body.solid;
  }}
  configuration {{ }}
  algorithm {{
    module Geometry.Import.ImportStep body;
    body.path = "User Library/{project}/reference/{slug}.step";
    body.unit = "mm";
  }}
}}
'''


def assembly_text(project, source_name, index, class_of, fasteners):
    axis_angle = _axis_angle()
    outputs, body, seen = [], [], {}
    used = {'Fasteners', *(f'part_{slug}' for slug in class_of)}
    for slug in sorted({row['part'] for row in index['instances']}):
        body.append(f'    module {project}.stepparts.{class_of[slug]} part_{slug};')
    if fasteners:
        body.append(f'    module {project}.stepparts.Fasteners_{project} part_Fasteners;')
        outputs.append('    output Solid Fasteners source algorithm.part_Fasteners.solid;')
    for instance in index['instances']:
        slug, m = instance['part'], instance['matrix']
        seen[slug] = seen.get(slug, 0) + 1
        label = mt_name(f'{slug}_{seen[slug]}', style='keep', prefix='Part', max_len=200)
        if index.get('name_source') == 'instance':
            label = mt_name(instance['ref'] if instance['ref'] not in ('', '?') else label,
                            style='title', prefix='Part', taken=used, max_len=180)
        used.update((label, *(f'{label}_{suffix}' for suffix in ('a', 'o', 'axis', 'turn'))))
        current = f'part_{slug}.solid'
        body.append(f'    // {_text(instance["ref"])}')
        turn = axis_angle([row[:3] for row in m])
        if turn:
            (ax, ay, az), degrees = turn
            body += [f'    module Geometry.Points.PointXYZ {label}_a; {label}_a.x = {ax * 100:.9f} mm; {label}_a.y = {ay * 100:.9f} mm; {label}_a.z = {az * 100:.9f} mm;',
                     f'    module Geometry.Points.PointXYZ {label}_o;',
                     f'    module Geometry.Curves.TwoPointLine {label}_axis; {label}_axis.startPoint = {label}_o.point; {label}_axis.endPoint = {label}_a.point;',
                     f'    module Geometry.Operations.RotateSolid {label}_turn; {label}_turn.solid = {current}; {label}_turn.axis = {label}_axis.line; {label}_turn.angle = {degrees:.9f} deg;']
            current = f'{label}_turn.solid'
        body += [f'    module Geometry.Operations.TranslateSolid {label};',
                 f'    {label}.solid = {current}; {label}.dx = {m[0][3]:.6f} mm; {label}.dy = {m[1][3]:.6f} mm; {label}.dz = {m[2][3]:.6f} mm;']
        outputs.append(f'    output Solid {label} source algorithm.{label}.solid;')
    summary = (f"{len(index['instances'])} parts{' and the fasteners' if fasteners else ''} of {_text(source_name)}, each exact from its STEP file and placed where the file places it. "
               'Right-click a part and choose Convert to editable MT to rebuild it as features.')
    if index.get('joints'):
        descriptions = []
        for joint in index['joints']:
            kinds = [kind.lower().replace('_', ' ') for pair in joint['pairs'] for kind in pair['types']]
            links = ' to '.join(joint['links'])
            descriptions.append(_text(f"{joint['name'] or joint['id']} ({', '.join(kinds) or 'joint'}, {links})"))
        summary += f" Imported joints: {', '.join(descriptions)}. Original frames, limits and motion data are in reference/kinematics/source.step."
    return '\n'.join([f'MT {project} {{', '  descriptor { usage Template; }', f'  naturalLanguage {{ summary "{summary}"; }}', '  methodSignature {'] +
                     outputs + ['  }', '  configuration { }', '  algorithm {'] + body + ['  }', '}', ''])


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
        _run(job, [ROOT / 'tools' / 'step_parts.py', stp, reference, name_source], 5, 45, 'Reading the parts', 1800)
        index = json.loads((reference / 'parts.json').read_text(encoding='utf-8'))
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
            out = _run(job, [ROOT / 'tools' / 'step_fasteners.py', stp, reference], 45, 80, 'Making solids of the surface bodies (fasteners)', 3600)
            fasteners = (reference / 'Fasteners.step').is_file()
            if fasteners:
                try:      # the CATIA names of the fasteners; without them the fasteners are named by size
                    _run(job, [ROOT / 'tools' / 'step_fastener_names.py', stp, reference / 'Fasteners.json'], 80, 83, 'Reading the fastener names', 1800)
                except RuntimeError:
                    pass
        job['message'], job['percent'] = 'Writing the model', 85
        class_of = {}
        for slug, part in index['parts'].items():
            class_of[slug] = f'{slug}_{project}'
            (stepparts / f'{class_of[slug]}.mt').write_text(part_text(class_of[slug], slug, project, part['name']), encoding='utf-8', newline='\n')
        (folder / f'{project}.mt').write_text(assembly_text(project, original_name, index, class_of, fasteners), encoding='utf-8', newline='\n')
        if fasteners:      # a class for each fastener shape and one body for every fastener, listed by designation
            _run(job, [ROOT / 'tools' / 'step_fastener_classes.py', folder, project, folder / f'{project}.mt'], 88, 94, 'Writing the fastener classes', 1800)
        try:      # the text of the file: part numbers, names, descriptions, who exported it
            _run(job, [ROOT / 'tools' / 'step_details.py', stp, folder, '--patch'], 94, 97, 'Keeping the text of the file', 600)
        except RuntimeError:
            pass
        job['message'] = 'Checking the model'
        check_folder(folder, library)      # a file that does not parse fails the import here, not when the model is opened
        job.update(state='done', percent=100, message='Done', result={'project': project, 'source_path': f'User Library/{project}/{project}.mt',
                                                                       'parts': len(index['parts']), 'part_names': [slug for slug in class_of], 'instances': len(index['instances']), 'fasteners': fasteners,
                                                                       'joints': index.get('joints', [])})
    except Exception as error:
        if folder is not None:      # a half-made project would show in the library and take the name from the next try
            shutil.rmtree(folder, ignore_errors=True)
        job.update(state='failed', error=str(error), message='Failed')


def start_import(library, stream, length, original_name, create_project, name_source='product', keep_joints=True):
    """Save an uploaded STEP file and import it in the background. `stream` is read for `length` bytes; `create_project` is the server's own
    (this module must not import the server module again: it may be running as __main__)."""
    if length <= 0 or length > MAX_BYTES:
        raise ValueError('The STEP file is empty or larger than 600 MB')
    if name_source not in ('instance', 'product', 'solid'):
        raise ValueError('Choose product, solid or instance names')
    if Path(original_name).suffix.lower() not in ('.stp', '.step'):
        raise ValueError('Choose a .stp or .step file')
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


def start_convert(library, source_path):
    """Rebuild one part of an imported project as editable MT, next to the exact one. `source_path` is the part's class file in stepparts/."""
    library = Path(library).resolve()
    path = (library / source_path).resolve()
    parts = Path(source_path).parts
    if not path.is_file() or len(parts) != 4 or parts[0] != 'User Library' or parts[2] != 'stepparts' or not path.is_relative_to(library):
        raise ValueError('Convert works on a part in a project\'s stepparts folder')
    match = re.search(r'body\.path = "User Library/[^/]+/reference/([^"/]+)\.step"', path.read_text(encoding='utf-8-sig'))
    if not match or match.group(1).startswith('Fasteners'):
        raise ValueError('This body cannot be converted (fasteners stay as they are)')
    slug, project = match.group(1), parts[1]
    if (library / 'User Library' / project / 'library' / f'{slug}.mt').is_file():
        raise ValueError(f'{slug} is already converted: open library/{slug}.mt in the project (the exact import is unchanged)')
    job = _job('convert')

    def work():
        try:
            folder = library / 'User Library' / project
            job['message'], job['percent'] = f'Rebuilding {slug} as sketches and features', 10
            out = subprocess.run(isolated_command(ROOT / 'tools' / 'step_to_mt_batch.py', folder, slug), capture_output=True, text=True, timeout=1500, cwd=ROOT)
            lines = [json.loads(line) for line in out.stdout.splitlines() if line.startswith('{')]
            made = folder / 'library' / f'{slug}.mt'
            if out.returncode != 0 or not made.is_file() or (lines and lines[-1].get('error')):
                raise RuntimeError((lines[-1].get('error') if lines else '') or (out.stderr.strip().splitlines() or ['the converter produced no model'])[-1])
            check_written([made], library)
            report = lines[-1] if lines else None
            job.update(state='done', percent=100, message=_how_converted(report), result={'source_path': f'User Library/{project}/library/{slug}.mt', 'report': report})
        except Exception as error:
            job.update(state='failed', error=str(error)[:400], message='Failed')
    threading.Thread(target=work, daemon=True).start()
    return {'job': job['id']}
