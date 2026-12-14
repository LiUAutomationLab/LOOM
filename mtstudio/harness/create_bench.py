"""The create benchmark: can an agent create a part from a description, starting from an empty model?

The tasks are the 20 Level 1 practice parts (`create_tasks.json`). Each is described in two forms written for this benchmark, not taken
from the source drawings:

  * `precise`: every dimension needed and where the origin is, the way an engineer would say it;
  * `loose`  : the main sizes and the features, plus a list of what the agent may assume (the origin and which way is up among them).

A third form, `coords`, is the older practice-bench text (`practice_tasks.json`), which also gives the worked-out corner and tangent points.
The held-out tasks have a fourth form, `spoken` (docs/harness/22): the precise form's sizes and frame, with every place said as a relation in
words ("flush with the left end", "15 in from the front face", "centred on the top") and no coordinates. Graded as the precise form.

The agent works through the design agent's draft tools on an empty model (only the origin). Its brief holds only what the description
says: the part builds, is one body, has the stated number of round holes and the stated overall sizes (each side within 0.5 mm; for a
loose description the sides in any order). `--volume-hint` adds the reference volume to the brief, as the older practice bench does.

The grade comes from the geometry kernel, never from the model, and each check is reported apart (`part_grade.py`):
builds and is valid, one body, volume within 0.5 % of the reference, bounding box within 0.5 mm, hole count. The reference is the gold
MT model of each part; where the gold model does not build or misses its stated volume, the hand-built one (`create_gold.json` says which).

    python -m mtstudio.harness.create_bench --model qwen3.6:27b qwen3.8:27b qwen3:32b llama3.1:8b --base-url http://host:11434 --json out.json
    python -m mtstudio.harness.create_bench --model llama3.1:8b --form loose --only 1.1 1.12 --seeds 3
    python -m mtstudio.harness.create_bench --references          # grade the reference models against themselves (all must pass)
    python -m mtstudio.harness.create_bench --refresh-references  # re-measure the reference models into create_gold.json
    python -m mtstudio.harness.create_bench --table a.json b.json # print the results, the failure kinds and the commonest tool refusals of saved runs

The drawing form (`--form drawing`) shows the builder the SOLIDWORKS practice-problem PDF itself (Testing/practice-problems: Dassault's
teaching material, kept in origin for the benches and left out of every published snapshot by .publishignore). Its pages are rendered to PNG beside each PDF the first time, with PyMuPDF (`pip install
pymupdf`, AGPL: an `# optional:` app feature in requirements.txt, which the Chat also uses for PDF drawings).

Models run one after another, never side by side: big models on one Ollama machine thrash when they share it.
"""
from __future__ import annotations

import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import design_agent, mt_tools, part_grade, runs, tools  # noqa: F401  (importing registers the tools)
from mtstudio.harness import validator as validator_module
from mtstudio.harness.design_bench import requirement
from mtstudio.harness.practice_bench import EMPTY

REPO = Path(__file__).resolve().parents[2]
TASKS_FILE = Path(__file__).with_name('create_tasks.json')
GOLD_FILE = Path(__file__).with_name('create_gold.json')
CODES_FILE = Path(__file__).with_name('practice_tasks.json')
EVERYDAY_FILE = Path(__file__).with_name('everyday_tasks.json')
FORMS = ('precise', 'loose', 'coords', 'spoken', 'drawing')
FREE_FRAME = ('loose', 'drawing')   # forms where the agent picks the origin and which way is up: graded in any frame
BOX = part_grade.BOX_TOLERANCE   # m


def load_tasks() -> list[dict]:
    tasks = json.loads(TASKS_FILE.read_text(encoding='utf-8'))
    coords = {row['id']: row['description'] for row in json.loads(CODES_FILE.read_text(encoding='utf-8'))}
    for task in tasks:
        task['coords'] = coords.get(task['id'], '')
    return tasks


def load_everyday() -> list[dict]:
    """The everyday tier: a spoon, a fork, a pen, a mug, a chair, a stool, a hammer and a bottle. An everyday object can be built many
    ways, so there is no gold model: each task carries `expect`, what any good build of it must have (its sides, sorted, each within a
    range; how full its box is; how many bodies), and grade_open checks that and nothing else."""
    return json.loads(EVERYDAY_FILE.read_text(encoding='utf-8'))


def open_reference(task: dict) -> dict:
    """The stand-in for a gold model on an everyday task: its expectations, and the fields the report reads."""
    return {'open': True, 'expect': task['expect'], 'volume_mm3': None, 'box_mm': None, 'holes': [], 'bodies': task['expect'].get('bodies', 1)}


def grade_open(measured: dict, expect: dict) -> dict:
    """Grade an everyday object without a gold: builds; no more bodies than expected; each side (longest first) within its range; the
    fill (volume over the box's volume) within its range, which tells a shaped spoon or a hollow mug from a block of the right size;
    and holes when the task asks for them. The keys are the gold grader's, so the report and the diagnosis read both alike."""
    out = {'builds': {'pass': bool(measured.get('builds')), 'got': measured.get('error', '') or 'builds', 'want': 'builds'}}
    if not measured.get('builds'):
        for check in part_grade.CHECKS[1:]:
            out[check] = {'pass': False, 'got': None, 'want': None}
        return out
    out['one_body'] = {'pass': measured['bodies'] <= expect.get('bodies', 1), 'got': measured['bodies'], 'want': expect.get('bodies', 1)}
    box = measured['box_mm']
    got = sorted((box[i + 3] - box[i] for i in range(3)), reverse=True)
    ranges = expect['sides']
    worst = max(max(low - side, side - high, 0) for side, (low, high) in zip(got, ranges))
    out['bbox'] = {'pass': worst == 0, 'got': [round(side, 2) for side in got], 'want': [(low + high) / 2 for low, high in ranges], 'ranges': ranges,
                   'worst_mm': round(worst, 3), 'placed': False}
    space = got[0] * got[1] * got[2]
    fill = measured['volume_mm3'] / space if space > 0 else 0.0
    low, high = expect['fill']
    out['volume'] = {'pass': low <= fill <= high, 'got': measured['volume_mm3'], 'fill': round(fill, 4), 'want': expect['fill']}
    holes = len(measured['holes'])
    hole_range = expect.get('holes', [0, None])
    out['holes'] = {'pass': holes >= hole_range[0] and (hole_range[1] is None or holes <= hole_range[1]), 'got': holes, 'want': hole_range}
    return out


def tier(task: dict) -> str:
    """basic (the 20 practice parts of page 14), complex (page 17's tier: sub-parts, sheet metal, a long plan), chess (page 21: a board and the six
    Staunton pieces, turned outlines and a carved knight) or heldout (page 19: six parts
    written once and never tuned on, to tell a real gain from one fitted to the 23)."""
    return task.get('tier', 'basic')


def load_references() -> dict:
    return json.loads(GOLD_FILE.read_text(encoding='utf-8')) if GOLD_FILE.exists() else {}


def refresh_references(root: Path | None = None) -> dict:
    """Measure every gold model and its hand-built twin; keep the gold one unless it fails to build or misses the hand-built volume by more than 0.1 %."""
    root = root or REPO / 'model_library'
    out = {}
    for task in load_tasks():
        gold = part_grade.measure(root, task['gold'])
        hand_path = task['gold'].replace('Level01_BasicSketch/PP1_', 'Level01_HandBuilt/Hand_PP1_')
        hand = part_grade.measure(root, hand_path)
        use, why = 'gold', 'gold model'
        if not gold['builds'] and hand['builds']:
            use, why = 'hand', f"the gold model does not build ({gold['error'][:160]})"
        elif gold['builds'] and hand['builds'] and abs(gold['volume_mm3'] - hand['volume_mm3']) / hand['volume_mm3'] > 0.001 and task.get('reference') == 'hand':
            use, why = 'hand', task.get('reference_why', 'the hand-built model matches the stated volume and the gold one does not')
        chosen = gold if use == 'gold' else hand
        out[task['id']] = {'source': task['gold'] if use == 'gold' else hand_path, 'why': why, 'volume_mm3': chosen['volume_mm3'], 'box_mm': chosen['box_mm'],
                           'bodies': chosen['bodies'], 'holes': chosen['holes'], 'gold_volume_mm3': gold.get('volume_mm3'), 'hand_volume_mm3': hand.get('volume_mm3')}
    GOLD_FILE.write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
    return out


def brief_for(task: dict, reference: dict, form: str, volume_hint: bool = False) -> list[dict]:
    """What the description itself says, as requirements: builds, one body, the holes, the overall sizes. Nothing the agent was not told.
    An everyday task (no gold) gets its sides as ranges, longest first, and no hole count."""
    if reference.get('open'):
        expect = reference['expect']
        rows = [requirement('R1', 'Builds a solid', 'solids', '>=', 1, 'count', 'model.builds'),
                requirement('R2', 'One body', 'bodies', '<=', expect.get('bodies', 1), 'count', 'part.shape')]
        for n, (quantity, title, (low, high)) in enumerate(zip(('size_long', 'size_mid', 'size_short'), ('Longest side', 'Middle side', 'Shortest side'), expect['sides']), start=3):
            rows.append({**requirement(f'R{n}', f'{title} {low:g} to {high:g} mm', quantity, 'between', low / 1000, 'm', 'part.shape'), 'limit_high': high / 1000})
        return rows
    rows = [requirement('R1', 'Builds a solid', 'solids', '>=', 1, 'count', 'model.builds'),
            requirement('R2', 'One body', 'bodies', '<=', 1, 'count', 'part.shape'),
            {**requirement('R3', f"{len(reference['holes'])} round holes", 'holes', 'between', len(reference['holes']), 'count', 'part.shape'), 'limit_high': len(reference['holes'])}]
    box = [value / 1000 for value in reference['box_mm']]
    if form in FREE_FRAME:   # the sides, in any order: the agent may choose which way is up
        sizes = sorted((box[i + 3] - box[i] for i in range(3)), reverse=True)
        named = [('size_long', 'Longest side', sizes[0], 'part.shape'), ('size_mid', 'Middle side', sizes[1], 'part.shape'), ('size_short', 'Shortest side', sizes[2], 'part.shape')]
    else:
        named = [(f'size_{axis}', f'Size along {axis}', box[i + 3] - box[i], 'geometry.mass') for i, axis in enumerate('xyz')]
    for n, (quantity, title, size, evaluator) in enumerate(named, start=4):
        rows.append({**requirement(f'R{n}', f'{title} {size * 1000:g} mm', quantity, 'between', round(size - BOX, 7), 'm', evaluator), 'limit_high': round(size + BOX, 7)})
    if volume_hint:
        volume = reference['volume_mm3'] * 1e-9
        rows.append({**requirement('R7', f"Volume {reference['volume_mm3']:g} mm3", 'volume', 'between', volume * (1 - part_grade.VOLUME_TOLERANCE), 'm3'),
                     'limit_high': volume * (1 + part_grade.VOLUME_TOLERANCE)})
    return rows


DRAWINGS = REPO / 'Testing' / 'practice-problems'   # the SOLIDWORKS practice-problem PDFs: in origin, left out of every published snapshot (.publishignore)
DRAWING_TEXT = ('Build the part shown in the attached drawing (each image is one page of it). Read every size from the drawing; they are in millimetres unless '
                'the drawing says otherwise. You choose where the origin is and which way is up.')


def drawing_pdf(task: dict, folder: Path | None = None) -> Path | None:
    """The practice-problem PDF of a basic-tier task (1.N is PracticeProblems_1_N_ENG.pdf in Level01_BasicSketch), when it is on this PC."""
    if tier(task) != 'basic':
        return None
    path = (folder or DRAWINGS) / 'Level01_BasicSketch' / f"PracticeProblems_{task['id'].replace('.', '_')}_ENG.pdf"
    return path if path.exists() else None


def drawing_pages(task: dict, folder: Path | None = None, dpi: int = 150) -> list[Path]:
    """The drawing's pages as PNG images beside the PDF (<stem>_p1.png ...), rendered once. Needs PyMuPDF for the first render."""
    pdf = drawing_pdf(task, folder)
    if pdf is None:
        return []
    pages = sorted(pdf.parent.glob(f'{pdf.stem}_p*.png'))
    if pages:
        return pages
    try:
        import pymupdf as fitz   # only the drawing form needs it, and only to render a PDF the first time
    except ImportError as error:
        raise SystemExit(f'The drawing form renders {pdf.name} to images with PyMuPDF (pymupdf), which is not installed: pip install pymupdf') from error
    with fitz.open(pdf) as document:
        for number, page in enumerate(document, 1):
            page.get_pixmap(dpi=dpi).save(pdf.parent / f'{pdf.stem}_p{number}.png')
    return sorted(pdf.parent.glob(f'{pdf.stem}_p*.png'))


def request(task: dict, form: str) -> str:
    text = DRAWING_TEXT if form == 'drawing' else task[form]
    if form == 'loose' and task.get('assume'):
        text += ' You may assume: ' + '; '.join(task['assume']) + '.'
    return (f'Create this part in the empty model Part.mt (keep the origin point). {text} '
            'Sizes are in millimetres. Build it the way an engineer would in a CAD tool: sketches on planes, extrudes, cuts and unions, so that the '
            'finished model is one solid. The brief checks that it builds, is one body, has the right number of round holes and the right overall '
            'size; it does not check the shape, so check the part against the task as well before you stop.')


def prepare(task: dict, base: Path, rows: list[dict]) -> Path:
    root = Path(tempfile.mkdtemp(prefix='create-bench-'))
    library = root / 'model_library'
    shutil.copytree(base / 'Standard Library', library / 'Standard Library')
    folder = library / 'User Library' / 'Task'
    folder.mkdir(parents=True)
    (folder / 'Part.mt').write_text(EMPTY, encoding='utf-8', newline='\n')
    briefs.write(library, 'Task', {'title': f"create {task['id']}", 'requirements': rows})
    return library


_REFERENCE_SOLIDS: dict = {}


def reference_solids(reference: dict) -> list:
    """The reference part's solids, built once per run from the repository library."""
    key = reference['source']
    if key not in _REFERENCE_SOLIDS:
        _REFERENCE_SOLIDS[key] = part_grade.solids_of(REPO / 'model_library', key)
    return _REFERENCE_SOLIDS[key]


def grade_model(library: Path, reference: dict, form: str) -> dict:
    measured = part_grade.measure(library, 'User Library/Task/Part.mt')
    if reference.get('open'):
        return {'checks': grade_open(measured, reference['expect']), 'measured': {key: measured.get(key) for key in ('builds', 'error', 'bodies', 'volume_mm3', 'box_mm', 'holes', 'outputs')}}
    fit = None
    if measured.get('builds'):   # compare the material itself with the reference part: in the description's frame, or lined up when the agent chose it
        built = part_grade.solids_of(library, 'User Library/Task/Part.mt')
        fit = part_grade.aligned_misfit(built, reference_solids(reference)) or {} if form in FREE_FRAME else part_grade.misfit(built, reference_solids(reference))
    checks = part_grade.grade(measured, reference, placed=form not in FREE_FRAME, any_axis=form in FREE_FRAME, fit=fit)
    return {'checks': checks, 'measured': {key: measured.get(key) for key in ('builds', 'error', 'bodies', 'volume_mm3', 'box_mm', 'holes', 'outputs')}}


def tree_quality(library: Path, source: str) -> dict:
    """How the graded part was built, from model.tree_style on its text (no build): tree issues (outlines of primitives, primitive cuts,
    torus bends, copied features), feature steps, point modules and driving parameters. Reported beside the checks, never one of them:
    a part can pass every check with a tree nobody can read, and the bench should show it (skills/part-modelling)."""
    try:
        from mtstudio.harness import builtin, evaluators   # noqa: F401  (builtin registers the evaluators)
        rows = {row['quantity']: row for row in evaluators.run('model.tree_style', evaluators.Context(library, 'User Library/Task/Part.mt', source=source))}
        findings = rows['tree_issues'].get('findings') or []
        return {'issues': rows['tree_issues']['value'], 'features': rows['feature_steps']['value'], 'points': rows['point_modules']['value'],
                'parameters': rows['parameters']['value'], 'findings': [f"{row.get('item')}: {row.get('detail')}"[:200] for row in findings[:6]]}
    except Exception as error:   # noqa: BLE001  (a source the check cannot read is reported, not a crash of the bench)
        return {'error': f'{type(error).__name__}: {error}'[:200]}


def _build(library: Path, client, task_text: str, steps: int, seconds: int, mode: str = '', attachments: list | None = None) -> tuple[dict, tools.ToolContext]:
    """One builder run on the task's Part.mt; the draft it ends with is written back to Part.mt (the run never saves it)."""
    run = runs.create(library, 'Task', source_path='User Library/Task/Part.mt', task=task_text, model=getattr(client, 'model', 'model'), budget={'steps': steps, 'seconds': seconds},
                      mode=mode, attachments=attachments)
    context = tools.ToolContext(library, allow=('read', 'propose'))
    try:
        done = design_agent.DesignAgent(context, client, steps=steps, seconds=seconds).work(library, run)
    except Exception as error:   # noqa: BLE001  (one broken run must not end the benchmark)
        done = {'status': 'crashed', 'message': f'{type(error).__name__}: {error}', 'usage': {'edit_steps': 0, 'tool_calls': 0}, 'script': [], 'guards': [], 'after': None}
    draft = context.state.get('draft')
    if draft is not None and getattr(draft, 'source', None):
        (library / 'User Library' / 'Task' / 'Part.mt').write_text(draft.source, encoding='utf-8', newline='\n')
    return done, context


def _stage(library: Path, reference: dict, form: str, source: str | None = None) -> dict:
    """The grade of the part at one stage of a run: {check: pass}, and whether all passed. `source` grades that text instead of Part.mt
    (which is put back after)."""
    path = library / 'User Library' / 'Task' / 'Part.mt'
    kept = path.read_text(encoding='utf-8-sig')
    if source is not None:
        path.write_text(source, encoding='utf-8', newline='\n')
    try:
        checks = grade_model(library, reference, form)['checks']
    finally:
        path.write_text(kept, encoding='utf-8', newline='\n')
    return {'pass': all(row['pass'] for row in checks.values()), 'checks': {key: row['pass'] for key, row in checks.items()},
            'shape_pct': (checks.get('shape') or {}).get('error_pct')}


def keep_better(library: Path, report: dict, before: str) -> dict:
    """After a fix round: measure the part again on the checker's own points (no model call, and not the reference), and put the part from
    before the round back when fewer checks hold now. qwen3.8's fixes deleted 1.1's wall and hole, split 1.8 in two and broke 1.16's volume
    (2026-12-07/08): a fix round must never leave the part worse than it found it."""
    if 'basis' not in report:
        return {}
    path = 'User Library/Task/Part.mt'
    after = validator_module.recheck(library, path, report['basis'])
    kept = after['held'] < report.get('held', -1)
    if kept:
        (library / path).write_text(before, encoding='utf-8', newline='\n')
    return {'held_before': report.get('held'), 'held_after': after['held'], 'kept': 'before' if kept else 'fix'}


def run_task(task: dict, reference: dict, client, base: Path, *, form: str = 'precise', steps: int = 30, seconds: int = 900, volume_hint: bool = False,
             validator: bool = False, checker=None) -> dict:
    """One task. With `validator`, a second agent (mtstudio/harness/validator.py; `checker` is its client, the builder's by default) checks the
    part against the task in a fresh context, and when it finds problems the builder gets one fix round with them. The row's `stages` grade the
    part when the brief first passed, after the builder's own check, and after the fix round, so each step's worth shows."""
    rows = brief_for(task, reference, form, volume_hint)
    library = prepare(task, base, rows)
    attachments = None
    if form == 'drawing':   # the drawing's pages go into the task folder: a run is shown images from its own project
        attachments = []
        for page in drawing_pages(task):
            shutil.copy2(page, library / 'User Library' / 'Task' / page.name)
            attachments.append(page.name)
    started = time.monotonic()
    done, context = _build(library, client, request(task, form), steps, seconds, attachments=attachments)
    stages, report, fix = {}, None, None
    passed_source = context.state.get('brief_passed_source')
    if passed_source:
        stages['brief_passed'] = _stage(library, reference, form, passed_source)
    if validator:
        stages['self_checked'] = _stage(library, reference, form)
        images = runs.attachment_images(library, {'project': 'Task', 'attachments': attachments}) if attachments else None
        report = validator_module.check(library, 'User Library/Task/Part.mt', request(task, form), checker or client, images=images,
                                        free_frame=form in FREE_FRAME)
        if report['verdict'] == 'fail':
            part = library / 'User Library' / 'Task' / 'Part.mt'
            before = part.read_text(encoding='utf-8-sig')
            fix_done, _ = _build(library, client, request(task, form) + '\n\n' + validator_module.feedback(report), steps, seconds, mode='create', attachments=attachments)   # the whole budget again: with half, 1.1 and 1.16 ran out mid-fix (2026-12-07)
            fix = {'status': fix_done['status'], 'edit_steps': fix_done['usage']['edit_steps'], 'tool_calls': fix_done['usage']['tool_calls'],
                   'script': [step['summary'] for step in fix_done['script']], 'summary': (fix_done.get('summary') or '')[:600], 'trace': fix_done.get('trace') or []}
            fix.update(keep_better(library, report, before))
            stages['fixed'] = _stage(library, reference, form)
    elapsed = round(time.monotonic() - started, 1)
    graded = grade_model(library, reference, form)
    source = (library / 'User Library' / 'Task' / 'Part.mt').read_text(encoding='utf-8-sig')
    tree = tree_quality(library, source)
    shutil.rmtree(library.parent, ignore_errors=True)
    checks = graded['checks']
    return {'task': task['id'], 'form': form, 'model': getattr(client, 'model', 'model'), 'seed': getattr(client, 'seed', 1),
            'pass': all(row['pass'] for row in checks.values()), 'checks': {key: row['pass'] for key, row in checks.items()}, 'detail': checks,
            'measured': graded['measured'], 'status': done['status'], 'edit_steps': done['usage']['edit_steps'], 'tool_calls': done['usage']['tool_calls'], 'seconds': elapsed,
            'brief_after': {row['id']: row.get('verdict') for row in ((done.get('after') or {}).get('verdicts') or [])},
            'script': [step['summary'] for step in done['script']], 'guards': [row['message'] for row in done['guards']], 'message': (done.get('message') or '')[:400], 'summary': (done.get('summary') or '')[:600],
            'trace': done.get('trace') or [], 'source': source, 'tree': tree, 'stages': stages,
            **({'validator': {key: report[key] for key in ('verdict', 'problems', 'checks', 'claims', 'seconds', 'trace')}, 'fix': fix} if validator else {})}


def spec_request(task: dict, form: str) -> str:
    """The description, for the spec arm: what the person said, and what the loose form allows to be assumed."""
    text = task[form]
    if form == 'loose' and task.get('assume'):
        text += ' You may assume: ' + '; '.join(task['assume']) + '.'
    return text + ' Sizes are in millimetres.'


def run_spec_task(task: dict, reference: dict, client, base: Path, *, form: str = 'precise', rounds: int = 3) -> dict:
    """The spec arm (docs/harness/16, phase 0): the model writes a part spec from the description, the spec checks send back what is wrong
    (spec_reader.read, up to `rounds` rounds, the best round kept), then spec_mt writes the MT with no model at all, and the part is graded
    from the kernel exactly as the tool arm's is. The model never writes MT and never calls a tool."""
    from mtstudio.harness import spec_mt, spec_reader
    library = prepare(task, base, brief_for(task, reference, form))
    started, status, message, history, spec = time.monotonic(), 'spec', '', [], None
    try:
        stored = spec_reader.read(library, 'Task', attachments=None, note=spec_request(task, form), client=client, rounds=rounds, describe=False)
        history = stored.get('history') or []
        spec = {key: value for key, value in stored.items() if key not in ('check', 'history', 'attempts', 'chosen')}   # the stored spec, with its check beside it
        source = spec_mt.to_mt(spec, 'Part', root=library)
        (library / 'User Library' / 'Task' / 'Part.mt').write_text(source, encoding='utf-8', newline='\n')
        status = 'built' if stored['check']['ok'] else 'built_with_issues'
        message = '; '.join(stored['check']['issues'][:4])
    except Exception as error:   # noqa: BLE001  (no spec, or one that does not build: graded as not built)
        status, message = 'failed', f'{type(error).__name__}: {error}'[:400]
    elapsed = round(time.monotonic() - started, 1)
    graded = grade_model(library, reference, form)
    source = (library / 'User Library' / 'Task' / 'Part.mt').read_text(encoding='utf-8-sig')
    tree = tree_quality(library, source)
    shutil.rmtree(library.parent, ignore_errors=True)
    checks = graded['checks']
    return {'task': task['id'], 'form': form, 'arm': 'spec', 'model': getattr(client, 'model', 'model'), 'seed': getattr(client, 'seed', 1),
            'pass': all(row['pass'] for row in checks.values()), 'checks': {key: row['pass'] for key, row in checks.items()}, 'detail': checks,
            'measured': graded['measured'], 'status': status, 'edit_steps': len(history), 'tool_calls': 0, 'seconds': elapsed,
            'rounds': [{'round': step.get('round'), 'seconds': step.get('seconds'), 'issues': step.get('issues', [])[:6]} for step in history],
            'features': [f"{row.get('id')}:{row.get('kind')}" for row in (spec or {}).get('features', [])],
            'questions': (spec or {}).get('questions', []), 'assumptions': (spec or {}).get('assumptions', []),
            'message': message, 'script': [], 'guards': [], 'summary': '', 'trace': [], 'source': source, 'spec': spec, 'tree': tree}


def run_agent_task(task: dict, reference: dict, client, base: Path, *, form: str = 'precise', embed=None, names: bool = True, core: bool = True,
                   small_client=None, best_of: int = 1, log_path=None, pictures: bool = False, relations: bool = False) -> dict:
    """The agent arm (docs/harness/17, experiment A): the model writes a plan, then one schema-checked class call per step; the harness
    writes the MT, builds and checks every step, and the part is graded from the kernel as the other arms' are."""
    from mtstudio.harness.step_agent import StepAgent
    library = prepare(task, base, brief_for(task, reference, form))
    agent = StepAgent(library, client, class_name='Part', source_path='User Library/Task/Part.mt', embed=embed, small_client=small_client,
                      best_of=best_of, log_path=log_path, features=True, pictures=pictures)
    agent.use_names = names   # experiment A: False (coordinates only); B: named faces and edges, placement in words
    agent.core = core         # the core kit with every step (docs/harness/21); --no-core: words alone, as before
    agent.relations = relations   # page 22 phases 2-4: pieces, holes and sketches placed by relation
    try:
        result = agent.run(request(task, form))
    except Exception as error:   # noqa: BLE001  (a crash is graded as not built, and its words kept)
        result = {'status': 'failed', 'message': f'{type(error).__name__}: {error}'[:400], 'seconds': 0, 'plan': None, 'steps': [], 'calls': [], 'telemetry': agent.telemetry}
    graded = grade_model(library, reference, form)
    source = (library / 'User Library' / 'Task' / 'Part.mt').read_text(encoding='utf-8-sig')
    tree = tree_quality(library, source)
    shutil.rmtree(library.parent, ignore_errors=True)
    checks = graded['checks']
    telemetry = result.get('telemetry') or []
    return {'task': task['id'], 'form': form, 'arm': 'agent' if names else 'agent-no-names', 'model': getattr(client, 'model', 'model'), 'seed': getattr(client, 'seed', 1),
            'pass': all(row['pass'] for row in checks.values()), 'checks': {key: row['pass'] for key, row in checks.items()}, 'detail': checks,
            'measured': graded['measured'], 'status': result['status'], 'edit_steps': len(result.get('calls') or []), 'tool_calls': len(telemetry),
            'seconds': result.get('seconds', 0), 'message': result.get('message', ''), 'plan': result.get('plan'), 'calls': result.get('calls'),
            'telemetry': telemetry, 'tokens_in': sum(row.get('tokens_in') or 0 for row in telemetry), 'tokens_out': sum(row.get('tokens_out') or 0 for row in telemetry),
            'retries': sum(1 for row in telemetry if row.get('try', 1) > 1), 'source': source, 'placements': result.get('placements') or [],
            'rounds': [], 'features': [], 'questions': [], 'assumptions': [], 'script': [], 'guards': [], 'summary': '', 'trace': [], 'tree': tree}


# -- the report ----------------------------------------------------------------------------------------------------------------
def mark(row: dict) -> str:
    """One cell: the checks that failed, by letter (b builds, o one body, v volume, x box, h holes, p the picture check of an everyday
    object), or a tick."""
    if row['pass']:
        return 'pass'
    if not row['checks']['builds']:
        return 'B'
    return ''.join(letter for letter, check in zip('ovxhsp', ('one_body', 'volume', 'bbox', 'holes', 'shape', 'picture')) if row['checks'].get(check, True) is False)


def judge_pictures(files: list, client, base: Path | None = None) -> list[dict]:
    """The picture check (picture_check) for every everyday row in these saved --json files: each part is built from its saved source,
    drawn from three sides and judged by `client`; the row gains a 'picture' check, its pass is redone, and the file is written back
    with the judge's name. Rows of the gold tiers are left alone. Returns the judged rows."""
    from mtstudio.harness import picture_check
    tasks = {task['id']: task for task in load_everyday()}
    library = prepare({'id': 'pictures'}, base or REPO / 'model_library', [])
    judged = []
    try:
        for name in files:
            data = json.loads(Path(name).read_text(encoding='utf-8'))
            for row in data['rows']:
                task = tasks.get(row['task'])
                if task is None:
                    continue
                png = picture_check.picture(library, 'User Library/Task/Part.mt', row['source']) if row['checks'].get('builds') and row.get('source') else None
                result = picture_check.judge(png, task, client)
                row['checks']['picture'] = result['pass']
                row['detail']['picture'] = picture_check.check(result)
                row['pass'] = all(row['checks'].values())
                judged.append(row)
                wrong = [answer['question'] for answer in result['answers'] if answer['got'] != answer['want']]
                print(f"{'PASS' if result['pass'] else 'FAIL'} picture {row['model']} s{row['seed']} {row['task']} ({task['object']}): seen as "
                      f"{result['object']!r}{'' if result['named'] else ' (not named)'}{'; wrong: ' + ' | '.join(wrong) if wrong else ''}  {result['seconds']}s", flush=True)
            data['picture_judge'] = getattr(client, 'model', 'model')
            Path(name).write_text(json.dumps(data, indent=1), encoding='utf-8')
    finally:
        shutil.rmtree(library.parent, ignore_errors=True)
    return judged


def tree_clean(items: list[dict]) -> str:
    """Of the built rows that carry a tree measure, how many have no tree issue: 'k/n', or '-' for rows from before it was measured."""
    measured = [row['tree'] for row in items if row['checks'].get('builds') and isinstance(row.get('tree'), dict) and 'issues' in row['tree']]
    return f"{sum(tree['issues'] == 0 for tree in measured)}/{len(measured)}" if measured else '-'


def shapes(items: list[dict]) -> str:
    """Of the rows graded with the shape check (placed descriptions, since 2026-12-07), how many pass it: 'k/n', or '-' for none."""
    graded = [row for row in items if 'shape' in row['checks']]
    return f"{sum(bool(row['checks']['shape']) for row in graded)}/{len(graded)}" if graded else '-'


def table(rows: list[dict]) -> str:
    """Markdown: per model and form, one line per task with each check, then the totals per check."""
    out = []
    groups: dict = {}
    for row in rows:
        groups.setdefault((row['model'], row['form']), []).append(row)
    tasks = sorted({row['task'] for row in rows}, key=lambda t: [(0, int(p)) if p.isdigit() else (1, p) for p in t.split('.')])   # 'C.1' (the chess tier) sorts too
    out.append('Cell: `pass`, or the checks that failed: B = does not build (nothing else measured), o = not one body, v = volume, x = bounding box, h = holes (the count; for a placed description also each diameter and axis line), s = shape (material off the reference part; placed descriptions only).\n')
    out.append('Tree clean: built parts whose tree model.tree_style finds no issue in (sketched outlines, features, mirrors and patterns, not '
               'unions and cuts of primitives); it is reported beside the checks and does not change a pass.\n')
    out.append('| model | form | ' + ' | '.join(tasks) + ' | parts passed | builds | one body | volume | box | holes | shape | tree clean |')
    out.append('|---|---|' + '---|' * len(tasks) + '---|---|---|---|---|---|---|---|')
    for (model, form), items in groups.items():
        by_task: dict = {}
        for row in items:
            by_task.setdefault(row['task'], []).append(row)
        cells = [' / '.join(mark(r) for r in by_task.get(task, [])) or '-' for task in tasks]
        count = lambda check: sum(r['checks'][check] for r in items)
        n = len(items)
        out.append(f'| {model} | {form} | ' + ' | '.join(cells) + f" | **{sum(r['pass'] for r in items)}/{n}** | {count('builds')}/{n} | {count('one_body')}/{n} | {count('volume')}/{n} | {count('bbox')}/{n} | {count('holes')}/{n} | {shapes(items)} | {tree_clean(items)} |")
    return '\n'.join(out)


KINDS = {
    'no_edit': 'never made a successful edit (tool calls of the wrong shape, or the same refused call again and again)',
    'budget': 'ran out of time or edit steps before the part was finished',
    'build_error': 'the final model does not build (a sketch that does not close or solve, a missing input, a failed boolean)',
    'no_output': 'the model builds but has no solid output (an output deleted, or the last feature not made the output)',
    'not_joined': 'more than one body: features not unioned, or touching only along an edge',
    'wrong_axis': 'the right sides on the wrong axes: a sketch on the wrong plane or an extrude the wrong way',
    'misplaced': 'the right sides in the wrong place: origin or extrude side',
    'size': 'a side of the box is wrong: a feature missing, too big or extruded the wrong distance',
    'holes': 'the box is right but a round hole is missing, extra, the wrong size or on the wrong axis line (a cut on the wrong plane, a hole left out)',
    'detail': 'box and holes right, volume off: an outline detail (tangent points, rounds, a step, a slot, a chamfer)',
    'shape': 'box, holes and volume right, the material in the wrong place (a feature on the wrong side, or two errors that cancel)',
}


EDIT_TOOLS = {'draft.set_input', 'draft.set_parameter', 'draft.insert', 'draft.apply',
              'part.sketch', 'part.extrude', 'part.cut', 'part.join', 'part.offset_plane'}


def edits(row: dict) -> int:
    """Successful edits, counted from the trace: the agent's own count missed the one-step part tools before bench-ab 5d5b1889."""
    traced = sum(1 for step in row.get('trace') or [] if step.get('ok') and step.get('tool') in EDIT_TOOLS)
    return max(traced, row.get('edit_steps') or 0)


def diagnose(row: dict) -> str:
    """The first thing that went wrong in a run, from its grade and its trace: one key of KINDS, or 'pass'."""
    if row['pass']:
        return 'pass'
    checks, detail = row['checks'], row['detail']
    if not edits(row):
        return 'no_edit'
    if not checks['builds']:
        if 'no solid among the model outputs' in str(detail['builds'].get('got')):
            return 'budget' if row['status'] == 'cancelled' and edits(row) < 4 else 'no_output'
        return 'build_error'
    if not checks['one_body']:
        return 'not_joined'
    box = detail['bbox']
    if not checks['bbox']:
        got, want = box['got'], box['want']
        if box.get('placed') and max(abs(a - b) for a, b in zip(sorted(got), sorted(want))) <= 0.5:
            return 'wrong_axis' if max(abs(a - b) for a, b in zip(got, want)) > 0.5 else 'misplaced'
        return 'size'
    if not checks['holes']:
        return 'holes'
    if checks.get('volume', True) and checks.get('shape') is False:
        return 'shape'
    return 'detail'


def tool_errors(rows: list[dict], top: int = 8) -> list[tuple[str, int]]:
    """The commonest refusals the tools gave, with numbers and names blanked so alike errors count together."""
    import re
    counts: dict = {}
    for row in rows:
        for step in row.get('trace') or []:
            if not step.get('ok'):
                key = re.sub(r"'[^']*'|\"[^\"]*\"|\d+(\.\d+)?", '_', str(step.get('result', '')))[:110]
                counts[f"{step['tool']}: {key}"] = counts.get(f"{step['tool']}: {key}", 0) + 1
    return sorted(counts.items(), key=lambda item: -item[1])[:top]


def spread(rows: list[dict]) -> str:
    """Per model and form: the parts passed by each seed, and their spread (docs/harness/20). A change is a gain only when it is larger than
    the spread of both runs: with one seed there is no spread to compare, and the line says so."""
    groups: dict = {}
    for row in rows:
        groups.setdefault((row['model'], row['form']), {}).setdefault(row.get('seed', 1), []).append(row)
    out = ['| model | form | passed by each seed | spread |', '|---|---|---|---|']
    for (model, form), seeds in groups.items():
        passed = [sum(r['pass'] for r in seeds[seed]) for seed in sorted(seeds)]
        of = max(len(items) for items in seeds.values())
        cells = ', '.join(f'{count}/{of}' for count in passed)
        out.append(f"| {model} | {form} | {cells} | {max(passed) - min(passed) if len(passed) > 1 else 'one seed: none measured'} |")
    return chr(10).join(out)


def diagnosis_table(rows: list[dict]) -> str:
    groups: dict = {}
    for row in rows:
        groups.setdefault((row['model'], row['form']), []).append(row)
    kinds = ['pass', *KINDS]
    out = ['| model | form | ' + ' | '.join(kinds) + ' |', '|---|---|' + '---|' * len(kinds)]
    for (model, form), items in groups.items():
        found = [diagnose(row) for row in items]
        out.append(f'| {model} | {form} | ' + ' | '.join(str(found.count(kind) or '') for kind in kinds) + ' |')
    return '\n'.join(out)


def references_self_check(base: Path | None = None) -> list[dict]:
    """Grade each reference model against its own measurements, both forms: the grader must pass them all."""
    base = base or REPO / 'model_library'
    references, rows = load_references(), []
    for task in load_tasks():
        reference = references[task['id']]
        for form in ('precise', 'loose'):
            measured = part_grade.measure(base, reference['source'])
            built = part_grade.solids_of(base, reference['source'])
            fit = (part_grade.aligned_misfit(built, reference_solids(reference)) or {}) if form == 'loose' else part_grade.misfit(built, reference_solids(reference))
            checks = part_grade.grade(measured, reference, placed=form != 'loose', any_axis=form == 'loose', fit=fit)
            rows.append({'task': task['id'], 'form': form, 'model': 'reference', 'pass': all(r['pass'] for r in checks.values()), 'checks': {k: r['pass'] for k, r in checks.items()}})
    return rows


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--model', nargs='*', default=[], help='one or more Ollama models, run one after another')
    parser.add_argument('--base-url', default='http://127.0.0.1:11434')
    parser.add_argument('--form', nargs='*', default=['precise', 'loose'], choices=FORMS)
    parser.add_argument('--only', nargs='*', default=None, help='task ids, such as 1.1')
    parser.add_argument('--tier', default='basic', choices=('basic', 'complex', 'all', 'heldout', 'chess', 'everyday'),
                        help='basic: the 20 practice parts; complex: the ribbed bracket, sheet channel and stringer (docs/harness/17), reported on their own')
    parser.add_argument('--seeds', type=int, default=1, help='runs per task; seeds after the first use --temperature')
    parser.add_argument('--first-seed', type=int, default=1, help='the first seed: --first-seed 2 --seeds 1 runs seed 2 alone, so two seeds can '
                        'run as two processes side by side (with OLLAMA_NUM_PARALLEL=2)')
    parser.add_argument('--temperature', type=float, default=0.6, help='sampling temperature for seeds 2 and up (seed 1 runs at 0)')
    parser.add_argument('--sampled', action='store_true', help='every seed, the first too, at --temperature: the seeds then differ by chance alone, and their spread is the noise (docs/harness/20)')
    parser.add_argument('--steps', type=int, default=30)
    parser.add_argument('--seconds', type=int, default=600)
    parser.add_argument('--timeout', type=int, default=600, help='seconds to wait for one model reply')
    parser.add_argument('--think', action='store_true', help='let a thinking model think (slower)')
    parser.add_argument('--volume-hint', action='store_true', help='also put the reference volume in the brief')
    parser.add_argument('--validator', action='store_true', help='tools arm: a second agent checks each part against the task in a fresh context; its problems go back to the builder for one fix round')
    parser.add_argument('--checker-model', default='', help="the validator's Ollama model (default: the builder's)")
    parser.add_argument('--arm', default='tools', choices=('tools', 'spec', 'agent'),
                        help='tools: the design agent edits a draft with tool calls; spec: the model writes a part spec, spec_mt writes the MT (docs/harness/16); '
                             'agent: a plan, then one schema-checked class call per step (docs/harness/17)')
    parser.add_argument('--small', default='', help='agent arm: a small Ollama model for the simple steps (experiment D), the big one for the rest')
    parser.add_argument('--best-of', type=int, default=1, help='agent arm: answers asked for each try; the first that passes its tests is kept')
    parser.add_argument('--log', default='', help='agent arm: add every step that passes to this JSON lines file (verified examples)')
    parser.add_argument('--no-names', action='store_true', help='agent arm: no face and edge names (experiment A of docs/harness/17)')
    parser.add_argument('--pictures', action='store_true', help='agent arm: show the model the part as a picture each step and the failed try on a retry (docs/harness/24; the model must read images)')
    parser.add_argument('--relations', action='store_true', help='agent arm: pieces, holes and sketches placed by relation, not coordinates (docs/harness/22, phases 2-4)')
    parser.add_argument('--no-core', action='store_true', help='agent arm: offer only the classes the search finds, not the core kit too (docs/harness/21)')
    parser.add_argument('--embed', default='', help='agent arm: an Ollama embedding model for meaning search (for example nomic-embed-text); words alone without it')
    parser.add_argument('--rounds', type=int, default=3, help='spec arm: check-and-fix rounds')
    parser.add_argument('--context', type=int, default=32768, help='spec arm: num_ctx for the model (the reader prompt is long)')
    parser.add_argument('--json', default='', help='write every row here (rewritten after each task, so a long run can be stopped and read)')
    parser.add_argument('--references', action='store_true', help='grade the reference models against themselves')
    parser.add_argument('--refresh-references', action='store_true', help='re-measure the reference models into create_gold.json')
    parser.add_argument('--judge-pictures', nargs='*', default=None, help='the picture check for the everyday rows of saved --json files '
                        '(picture_check): written back into the files; give the judge with --judge')
    parser.add_argument('--judge', default='qwen4:35b-a3b', help='--judge-pictures: the Ollama model that reads the pictures (one fixed judge for every row)')
    parser.add_argument('--table', nargs='*', default=None, help='print the results and diagnosis tables of saved --json files and stop')
    args = parser.parse_args(argv)
    if args.table:
        rows = [row for name in args.table for row in json.loads(Path(name).read_text(encoding='utf-8'))['rows']]
        print(table(rows), '', spread(rows), '', diagnosis_table(rows), '', *(f'{count:4d}  {error}' for error, count in tool_errors(rows, 15)), sep=chr(10))
        return 0
    if args.judge_pictures:
        from mtstudio.harness.model_answerer import OllamaClient
        judged = judge_pictures(args.judge_pictures, OllamaClient(args.base_url, args.judge, timeout=args.timeout))
        print(f"{sum(row['checks']['picture'] for row in judged)}/{len(judged)} look like their object; {sum(row['pass'] for row in judged)}/{len(judged)} pass every check")
        return 0
    if args.refresh_references:
        for key, row in refresh_references().items():
            print(key, row['why'], row['volume_mm3'], len(row['holes']), 'holes')
        return 0
    if args.references:
        rows = references_self_check()
        print(table(rows))
        return 0 if all(row['pass'] for row in rows) else 1
    if not args.model:
        parser.error('give --model (or --references / --refresh-references / --table)')
    from mtstudio.harness.model_answerer import OllamaClient
    references = load_references()
    # 'all' is the 23 tuned on; the held-out six (docs/harness/19) run only when asked for, so a gain on them is not a gain tuned for
    tasks = [task for task in load_tasks() if (args.only and task['id'] in args.only) or (not args.only and (args.tier == tier(task) or (args.tier == 'all' and tier(task) not in ('heldout', 'chess'))))]
    everyday = [task for task in load_everyday() if (args.only and task['id'] in args.only) or (not args.only and args.tier == 'everyday')]
    tasks += everyday   # no gold: graded by grade_open against the task's own expectations
    references.update({task['id']: open_reference(task) for task in everyday})
    rows: list[dict] = []
    for model in args.model:   # one model at a time
        for seed in range(args.first_seed, args.first_seed + args.seeds):
            client = OllamaClient(args.base_url, model, think=args.think, timeout=args.timeout, seed=seed, temperature=0.0 if seed == 1 and not args.sampled else args.temperature,
                                  context=args.context if args.arm in ('spec', 'agent') else 0)
            checker = OllamaClient(args.base_url, args.checker_model or model, think=args.think, timeout=min(args.timeout, 300), seed=seed, temperature=0.0,
                                   max_tokens=1500) if args.validator else None   # the checker's one structured call is about 400 tokens: a cap keeps a looping reply short
            for form in args.form:
                for task in tasks:
                    if form == 'drawing' and drawing_pdf(task) is None:   # the drawing form needs the task's PDF on this PC
                        print(f"{task['id']}: no drawing in {DRAWINGS}", flush=True)
                        continue
                    if form != 'drawing' and form not in task:      # the spoken form is written for the held-out tasks only
                        continue
                    if args.arm == 'agent':
                        from mtstudio.harness.step_agent import ollama_embedder
                        row = run_agent_task(task, references[task['id']], client, REPO / 'model_library', form=form,
                                             embed=ollama_embedder(args.base_url, args.embed) if args.embed else None, names=not args.no_names, core=not args.no_core,
                                             small_client=OllamaClient(args.base_url, args.small, timeout=args.timeout, seed=seed, context=args.context) if args.small else None,
                                             best_of=args.best_of, log_path=args.log or None, pictures=args.pictures, relations=args.relations)
                    elif args.arm == 'spec':
                        row = run_spec_task(task, references[task['id']], client, REPO / 'model_library', form=form, rounds=args.rounds)
                    else:
                        row = run_task(task, references[task['id']], client, REPO / 'model_library', form=form, steps=args.steps, seconds=args.seconds, volume_hint=args.volume_hint,
                                       validator=args.validator, checker=checker)
                    rows.append(row)
                    failed = [key for key, ok in row['checks'].items() if not ok]
                    print(f"{'PASS' if row['pass'] else 'FAIL'} {model} s{seed} {form:<7} {row['task']:<5} [{row['status']}] {row['edit_steps']} edits, {row['tool_calls']} calls, {row['seconds']}s"
                          f"{'  failed: ' + ', '.join(failed) if failed else ''}  vol {row['measured'].get('volume_mm3')} / {references[task['id']]['volume_mm3']}", flush=True)
                    if args.json:
                        Path(args.json).write_text(json.dumps({'args': vars(args), 'rows': rows}, indent=1), encoding='utf-8')
    print(table(rows), '', spread(rows), sep=chr(10))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
