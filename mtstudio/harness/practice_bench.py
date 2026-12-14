"""The practice bench: can an agent build a part from a written description, starting from an empty model?

Each task is a part from a CAD practice set, described in words (sizes in mm, which face is where). The agent starts from an empty
model (only the origin) and works through the same draft tools as the design agent. The score comes from the harness: the part must
build, and its volume must be within 0.1 % of the stated volume. The descriptions live in `practice_tasks.json` beside this file, so
new problems are added without code.

    python -m mtstudio.harness.practice_bench --model qwen3.6:27b --base-url http://host:11434 --only 1.1 1.2

With `--drawings DIR` the agent is shown the drawing instead of the description (for a model that can see images): the image
`DIR/PP<level>_<n>_p1.png` (as rendered from the practice PDFs) is attached to the run, and the request gives only the volume to reach.
"""
from __future__ import annotations

import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import design_agent, mt_tools, runs, tools  # noqa: F401  (importing registers the tools)
from mtstudio.harness.design_bench import requirement

REPO = Path(__file__).resolve().parents[2]
TASKS_FILE = Path(__file__).with_name('practice_tasks.json')
EMPTY = '''MT Part {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "An empty part: build it from the description."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
  }
}
'''
TOLERANCE = 0.001   # 0.1 % of the stated volume


def load_tasks() -> list[dict]:
    return json.loads(TASKS_FILE.read_text(encoding='utf-8'))


def brief_for(task: dict) -> list[dict]:
    volume, tolerance = task['volume_mm3'] * 1e-9, task.get('tolerance', TOLERANCE)   # a looser tolerance where the stated volume is rounded (inch parts)
    return [requirement('R1', 'Builds a solid', 'solids', '>=', 1, 'count', 'model.builds'),
            requirement('R2', 'Volume not too small', 'volume', '>=', volume * (1 - tolerance), 'm3'),
            requirement('R3', 'Volume not too large', 'volume', '<=', volume * (1 + tolerance), 'm3')]


def request(task: dict, drawing: bool = False) -> str:
    if drawing:
        return (f"Build the part shown in the attached engineering drawing in the empty model Part.mt (keep the origin). The drawing has "
                f"several views and a pictorial view; read every size from it (millimetres unless the drawing says inches). Put the part's origin "
                f"where the drawing marks it if it does. Use sketches on standard planes with extrude, extrude cut and union where you can, the way an "
                f"engineer would in a CAD tool. The finished part's volume is {task['volume_mm3']} mm3: the brief checks it. Stop when the brief passes.")
    return (f"Build this part in the empty model Part.mt (keep the origin). {task['description']} "
            f"Use sketches on standard planes with extrude, extrude cut and union where you can, the way an engineer would in a CAD tool. "
            f"The finished part's volume is {task['volume_mm3']} mm3: the brief checks it. Stop when the brief passes.")


def drawing_for(task: dict, drawings: Path) -> Path:
    level, number = task['id'].split('.')
    return drawings / f'PP{level}_{number}_p1.png'


def prepare(task: dict, base: Path, drawing: Path | None = None) -> Path:
    root = Path(tempfile.mkdtemp(prefix='practice-bench-'))
    library = root / 'model_library'
    shutil.copytree(base / 'Standard Library', library / 'Standard Library')
    folder = library / 'User Library' / 'Task'
    folder.mkdir(parents=True)
    (folder / 'Part.mt').write_text(EMPTY, encoding='utf-8', newline='\n')
    briefs.write(library, 'Task', {'title': f"practice {task['id']}", 'requirements': brief_for(task)})
    if drawing:
        shutil.copyfile(drawing, folder / 'drawing.png')
    return library


def run_task(task: dict, client, base: Path, *, steps: int = 30, seconds: int = 900, drawings: Path | None = None) -> dict:
    drawing = drawing_for(task, drawings) if drawings else None
    library = prepare(task, base, drawing)
    started = time.monotonic()
    run = runs.create(library, 'Task', source_path='User Library/Task/Part.mt', task=request(task, bool(drawing)), model=getattr(client, 'model', 'model'), budget={'steps': steps, 'seconds': seconds},
                      attachments=['drawing.png'] if drawing else None)
    context = tools.ToolContext(library, allow=('read', 'propose'))
    done = design_agent.DesignAgent(context, client, steps=steps, seconds=seconds).work(library, run)
    after = {row['id']: row for row in (done.get('after') or {}).get('verdicts', [])}
    passed = all((after.get(key) or {}).get('verdict') == 'pass' for key in ('R1', 'R2', 'R3'))
    volume = (after.get('R2') or {}).get('value')   # m3, as measured by geometry.mass
    return {'task': task['id'], 'pass': passed, 'status': done['status'], 'edit_steps': done['usage']['edit_steps'], 'tool_calls': done['usage']['tool_calls'],
            'seconds': round(time.monotonic() - started, 1), 'verdicts': {key: (row.get('verdict'), row.get('value')) for key, row in after.items()}, 'volume': volume,
            'script': [step['summary'] for step in done['script']], 'guards': [row['message'] for row in done['guards']], 'message': (done.get('message') or '')[:300],
            'source': (library / 'User Library' / 'Task' / 'Part.mt').read_text(encoding='utf-8-sig')}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--model', required=True)
    parser.add_argument('--base-url', default='http://127.0.0.1:11434')
    parser.add_argument('--only', nargs='*', default=None, help='task ids, such as 1.1')
    parser.add_argument('--steps', type=int, default=30)
    parser.add_argument('--seconds', type=int, default=900)
    parser.add_argument('--json', default='')
    parser.add_argument('--drawings', type=Path, default=None, help='show the drawing images in this folder instead of the descriptions')
    parser.add_argument('--think', action='store_true', help='let a thinking model think (slower)')
    parser.add_argument('--timeout', type=int, default=900, help='seconds to wait for one model reply (a thinking model reading an image is slow)')
    args = parser.parse_args(argv)
    from mtstudio.harness.model_answerer import OllamaClient
    client = OllamaClient(args.base_url, args.model, think=args.think, timeout=args.timeout)
    rows = []
    for task in load_tasks():
        if args.only and task['id'] not in args.only:
            continue
        row = run_task(task, client, REPO / 'model_library', steps=args.steps, seconds=args.seconds, drawings=args.drawings)
        row['mode'] = 'drawing' if args.drawings else 'text'
        rows.append(row)
        print(f"{'PASS' if row['pass'] else 'FAIL'} {row['task']:<5} [{row['status']}] {row['edit_steps']} edits, {row['tool_calls']} calls, {row['seconds']}s  verdicts {row['verdicts']}", flush=True)
        for step in row['script']:
            print(f'       - {step}', flush=True)
        if row['message'] and not row['pass']:
            print(f"       message: {row['message']}", flush=True)
    print(f"{args.model}: {sum(row['pass'] for row in rows)}/{len(rows)} parts built to volume")
    if args.json:
        Path(args.json).write_text(json.dumps({'model': args.model, 'rows': rows}, indent=2), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
