"""Convert every part listed in a parts.json (from step_parts.py) with step_to_mt.py, build each MT file the way the Studio does
and compare it with its STEP solid: volume, bounding box, and the symmetric-difference volume the converter reports.

    python tools/step_to_mt_batch.py "model_library/User Library/ExampleBeam" [Part ...]
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mtstudio.child_python import isolated_command  # noqa: E402
from mtstudio.studio.project_places import folder_for  # noqa: E402
from mtstudio.studio.studio_library_workspace import evaluate_library_workspace  # noqa: E402
from mtstudio.kernel.occ_compat import bbox_limits  # noqa: E402
from OCP.Bnd import Bnd_Box  # noqa: E402
from OCP.BRepBndLib import BRepBndLib  # noqa: E402

sys.path.insert(0, str(ROOT / 'tools'))
from step_to_mt import read_solid, volume  # noqa: E402

project = Path(sys.argv[1]).resolve()
only = set(a for a in sys.argv[2:] if not a.startswith('--'))
library_root = project.parents[1]   # <library>/User Library/<project>: the Studio's library, wherever it is
index = json.loads((project / 'reference' / 'parts.json').read_text(encoding='utf-8'))
results = []
for slug, part in index['parts'].items():
    if only and slug not in only:
        continue
    step = project / 'reference' / part['file']
    out = project / folder_for(library_root, project.name) / f'{slug}.mt'
    command = isolated_command(ROOT / 'tools' / 'step_to_mt.py', step, out, '--name', slug,
                               '--seconds', '240', '--summary', f"{' '.join((part['name'] or slug).replace(chr(34), chr(39)).split())}, rebuilt from its STEP file.")
    # a bent sheet is first read as a sheet-metal part (BaseFlange and EdgeFlanges, editable and unfoldable): kept when it builds and matches; then, for a
    # sheet whose flanges follow curved edges, as a BaseFlange with SweptFlanges (step_curved_sheet.py); else slabs and lofts (step_to_mt.py)
    sheet, attempts = None, []      # what each converter said, for the report: the user sees why a part is slabs and not a sheet
    if '--no-sheet' not in sys.argv:
        for tool in ('step_sheet.py', 'step_curved_sheet.py', 'step_skin_plate.py'):
            tried = subprocess.run(isolated_command(ROOT / 'tools' / tool, step, out, '--name', slug), capture_output=True, text=True)
            said = [json.loads(line) for line in tried.stdout.splitlines() if line.startswith('{')]
            if tried.returncode != 0:
                attempts.append({'converter': tool, 'result': 'declined', 'why': (said[-1].get('why') if said else None) or (tried.stderr.strip().splitlines() or ['no reason given'])[-1]})
                continue
            try:
                made = evaluate_library_workspace(library_root, {'source_path': out.relative_to(library_root).as_posix(), 'source': out.read_text(encoding='utf-8')})
                built = sum((m.get('volume') or 0) for m in (made['wireframe'].get('meshes') or [])) * 1e9
                want = volume(read_solid(step))
                if made.get('warnings') or abs(built - want) > 1e-3 * want:
                    attempts.append({'converter': tool, 'result': 'rejected', 'why': (made.get('warnings') or [f'volume {100 * (built - want) / want:+.2f}% against the STEP (over 0.1%)'])[0][:200]})
                    continue
            except Exception as error:
                attempts.append({'converter': tool, 'result': 'rejected', 'why': str(error)[:200]})
                continue
            attempts.append({'converter': tool, 'result': 'used'})
            sheet = tried
            break
    try:
        run = sheet if sheet is not None else subprocess.run(command, capture_output=True, text=True, timeout=500)
    except subprocess.TimeoutExpired:
        # extrusion search stuck in a Boolean: slabs and lofts instead
        try:
            run = subprocess.run(command + ['--sliced'], capture_output=True, text=True, timeout=900)
        except subprocess.TimeoutExpired:
            results.append({'part': slug, 'error': 'timed out'})
            print(json.dumps(results[-1]), flush=True)
            continue
    lines = [line for line in run.stdout.splitlines() if line.startswith('{')]
    if not lines:
        results.append({'part': slug, 'error': (run.stderr or run.stdout).strip().splitlines()[-1:]})
        print(json.dumps(results[-1]), flush=True)
        continue
    report = json.loads(lines[-1])
    report['converters'] = attempts
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(read_solid(step), box, False, False)
    want = [round(v, 2) for v in bbox_limits(box)]
    relative = out.relative_to(library_root).as_posix()
    try:
        reply = evaluate_library_workspace(library_root, {'source_path': relative, 'source': out.read_text(encoding='utf-8')})
        meshes = reply['wireframe'].get('meshes') or []
        built = sum((m.get('volume') or 0) for m in meshes) * 1e9
        got = [round(v * 1000, 2) for v in (meshes[0].get('bounds') or [])] if meshes else []
        warnings = reply.get('warnings') or []
    except Exception as error:  # a model that does not build is reported, not fatal
        built, got, warnings = 0.0, [], [str(error)[:200]]
    box_error = max((abs(a - b) for a, b in zip(want, got)), default=None) if len(got) == 6 else None
    report.update({'mt_mm3': round(built, 2), 'mt_vs_step_pct': round(100 * (built - report['step_mm3']) / report['step_mm3'], 4),
                   'box_error_mm': box_error, 'warnings': warnings[:2]})
    results.append(report)
    print(json.dumps(report), flush=True)
# one file per part, so that batches run side by side do not overwrite each other; the report gathers them in parts order
rows = project / 'reference' / 'rebuild'
rows.mkdir(exist_ok=True)
for row in results:
    (rows / f"{row['part']}.json").write_text(json.dumps(row), encoding='utf-8')
gathered = [json.loads((rows / f'{slug}.json').read_text(encoding='utf-8')) for slug in index['parts'] if (rows / f'{slug}.json').exists()]
(project / 'reference' / 'rebuild_report.json').write_text(json.dumps(gathered, indent=1), encoding='utf-8')
