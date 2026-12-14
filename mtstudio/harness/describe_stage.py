"""The describe stage (docs/harness/21): from what a person wants ("a tournament Staunton chess pawn") to a description an engineer can
build from, written with the class knowledge and proved by a build before anyone is handed it.

The build arms of the create benchmark start from a finished, precise description. Somebody has to write it, and a description
written without knowing what the app can build asks for things it cannot (a spline that bulges past the stated base, a round on
every edge of a sharp outline, a ball that only touches the part it should join). So the description is made here, by the model,
in three steps, and is only admitted once the kernel agrees with it:

1. **Features.** The model names the part's features in plain words, one per line.
2. **Classes from the knowledge graph.** Each feature is looked up with the class finder (class_finder.find, the same search the step
   agent and the Chat use); for every class found, the classes that make its required inputs (a ClosedProfile, a Line, a Point ...)
   are added, the most used in the library first. The model is given each class's contract (summary, inputs with their meanings,
   outputs) and one real use of it from the library's own models.
3. **Description with proof.** The model writes the description (axes, origin and every size), the overall size it claims, and the MT
   part that builds it from those classes. The gate checks it with no model: class_schema.check_mt (classes, inputs, ranges, rules),
   a kernel build, one body, and the measured box against the claimed size (each side within 0.5 mm). What fails goes back to the
   model, for up to `rounds` rounds. Only a description whose own build passes is admitted.

The admitted description is then a task for the build arms, which never see the MT written here.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter
from pathlib import Path

from mtstudio.harness import class_schema, part_grade
from mtstudio.harness.practice_bench import EMPTY

LIBRARY = Path(__file__).resolve().parents[2] / 'model_library'
SOURCE_PATH = 'User Library/DescribeStage/Part.mt'
SIZE_TOLERANCE = 0.5     # mm, each side of the box
_USE_COUNTS: Counter | None = None


def _module_uses(root: Path) -> Counter:
    """How often each class is used in the library's models (`module Class name;`): which producer of a type to offer first."""
    global _USE_COUNTS
    if _USE_COUNTS is None:
        counts = Counter()
        for path in (root / 'User Library').rglob('*.mt'):
            try:
                counts.update(re.findall(r'module\s+([A-Z][\w.]+)\s+\w+\s*;', path.read_text(encoding='utf-8', errors='replace')))
            except OSError:
                continue
        _USE_COUNTS = counts
    return _USE_COUNTS


def _producers(root: Path) -> dict:
    """MT type -> classes with an output of that type."""
    out: dict = {}
    for qualified in class_schema.class_files(root):
        try:
            contract_ = class_schema.contract(qualified, root)
        except Exception:      # noqa: BLE001  (a class the contract cannot read is not offered)
            continue
        if not contract_.get('expressible', True):
            continue
        for row in contract_.get('outputs', []):
            out.setdefault(row.get('type'), []).append(qualified)
    return out


def example_of(qualified: str, root: Path, lines: int = 8) -> str:
    """One real use of the class in the library's models: its module line and the lines that set its inputs."""
    short = qualified
    pattern = re.compile(rf'^\s*module\s+{re.escape(short)}\s+(\w+)\s*;', re.M)
    for path in sorted((root / 'User Library').rglob('*.mt')):
        try:
            text = path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        found = pattern.search(text)
        if not found:
            continue
        name = found.group(1)
        rows = [line.strip() for line in text[found.start():].splitlines() if re.match(rf'\s*(module\s+{re.escape(short)}\s+{name}\b|{name}\.)', line)]
        if rows:
            return '\n'.join(rows[:lines])[:900]
    return ''


# The basic kit every CAD user knows, always offered: the class search alone missed Sphere for "a ball on top", BooleanUnion for "all
# joined into one solid" and Box for "a cross made of two bars" even with aliases and meaning search (docs/harness/21, KG coverage).
from mtstudio.harness.class_finder import CORE_KIT  # noqa: E402

CORE = ('Geometry.Planes.StandardPlane', 'Geometry.Points.PointXYZ', 'Geometry.Curves.TwoPointLine') + CORE_KIT   # the kit, and what places it


def classes_for(features: list[str], root: Path, per_feature: int = 4, producers_per_type: int = 2, core: bool = True) -> dict:
    """The classes offered for these features: the core kit (unless core is False), then the knowledge graph's finds by words, then the
    makers of their required inputs."""
    from mtstudio.harness import class_finder
    found: dict = {name: 'core kit' for name in CORE} if core else {}
    for feature in features:
        for qualified in class_finder.find(feature, root, limit=per_feature):
            found.setdefault(qualified, feature)
    makers = _producers(root)
    uses = _module_uses(root)
    for qualified in list(found):
        try:
            contract_ = class_schema.contract(qualified, root)
        except Exception:      # noqa: BLE001
            continue
        for row in contract_['inputs']:
            if not row.get('required') or row.get('kind') != 'reference':
                continue
            for maker in sorted(makers.get(row['item'], []), key=lambda name: -uses.get(name, 0))[:producers_per_type]:
                found.setdefault(maker, f"makes the {row['item']} that {qualified.rsplit('.', 1)[-1]}.{row['name']} needs")
    return {name: why for name, why in found.items() if class_finder.runs(name, root)}   # never offer a class the kernel cannot run


def class_card(qualified: str, root: Path) -> str:
    contract_ = class_schema.contract(qualified, root)
    inputs = '; '.join(f"{row['name']} ({row['type']}{', required' if row.get('required') else ''}){': ' + row['about'] if row.get('about') else ''}"
                       for row in contract_['inputs'][:12])
    outputs = ', '.join(f"{row['name']} ({row['type']})" for row in contract_.get('outputs', []))
    example = example_of(qualified, root)
    return (f"### {qualified}\n{contract_.get('summary', '')}\nInputs: {inputs}\nOutputs: {outputs}"
            + (f"\nA use in the library:\n{example}" if example else ''))


FEATURES_PROMPT = """You are designing a part for a CAD program that builds parts from MT model files.
What the person wants: {intent}

List the features this part needs, one per line, each as a short plain phrase saying what it is and how it is made (for example
"a turned body with a smooth outline", "a ball on top", "a slot cut through the head"). No numbers yet, at most 8 lines, nothing else."""

DESCRIBE_PROMPT = """You are designing a part for a CAD program that builds parts from MT model files.
What the person wants: {intent}

Write three things:
1. A precise description an engineer could build the part from, with no model file: the axes, where the origin is, and every size
   in millimetres.
2. The overall size you claim: the part's extent along x, y and z in mm.
3. The MT model that builds exactly what your description says, using only the classes below.

The MT file has this form (replace the algorithm; keep `output Solid solid source algorithm.<your last module>.solid;`):
MT Part {{
  descriptor {{ version "0.1"; usage Template; }}
  naturalLanguage {{ summary "..."; }}
  methodSignature {{
    output Solid solid source algorithm.NAME.solid;
  }}
  algorithm {{
    module Geometry.Points.PointXYZ origin; origin.x = 0 mm; origin.y = 0 mm; origin.z = 0 mm;
    ...
  }}
}}
Lengths carry their unit (12 mm), angles too (90 deg). Every module is `module Class name;` then `name.input = value;` lines; a module's
output is `name.solid`, `name.point`, `name.line`, `name.profile` and so on (see each class's outputs).

The classes (from the class knowledge, with a real use of each from the library):
{cards}

Answer in exactly this form:
<description>...</description>
<size>X Y Z</size>
<mt>
...
</mt>"""

REPAIR_PROMPT = """The gate checked your answer and found this:
{problems}
Fix the description, the size and the MT together so they agree, and answer again in the same form."""


def _parse(text: str) -> dict:
    def tag(name):
        found = re.search(rf'<{name}>\s*(.*?)\s*</{name}>', text or '', re.S)
        return found.group(1).strip() if found else ''
    source = tag('mt')
    source = re.sub(r'^```\w*\s*|\s*```$', '', source).strip()
    numbers = [float(n) for n in re.findall(r'-?\d+(?:\.\d+)?', tag('size'))][:3]
    return {'description': tag('description'), 'size': numbers if len(numbers) == 3 else None, 'source': source}


def gate(answer: dict, root: Path, offered=None) -> tuple[list[str], dict]:
    """What is wrong with an answer, checked with no model, and what was measured. With `offered`, a class that was not offered is a
    problem too, so the stage measures what the class knowledge supplies rather than what a model happens to know."""
    problems, measured = [], {}
    if offered is not None:
        unknown = sorted({name for name in re.findall(r'module\s+([A-Z][\w.]+)\s+\w+', answer['source']) if name not in offered})
        if unknown:
            problems.append(f"These classes were not offered: {', '.join(unknown)}. Use only the classes given.")
    if not answer['description']:
        problems.append('There is no <description>.')
    if not answer['size']:
        problems.append('There is no <size> with three numbers (x y z in mm).')
    if not answer['source'].startswith('MT '):
        problems.append('There is no MT model in <mt> (it must start with "MT Part {").')
        return problems, measured
    problems += [f'Schema: {p}' for p in class_schema.check_mt(answer['source'], root)[:8]]
    measured = part_grade.measure(root, SOURCE_PATH, answer['source'])
    if not measured.get('builds'):
        problems.append(f"Build: {(measured.get('error') or 'the model does not build')[:500]}")
        return problems, measured
    if measured.get('bodies') != 1:
        problems.append(f"The part is {measured.get('bodies')} separate bodies; it must be one (parts that should join must overlap, not only touch).")
    box = measured.get('box_mm') or []
    if answer['size'] and len(box) == 6:
        sides = [round(box[i + 3] - box[i], 3) for i in range(3)]
        off = [f"{axis} is {side} mm, you claim {claim:g}" for axis, side, claim in zip('xyz', sides, answer['size']) if abs(side - claim) > SIZE_TOLERANCE]
        if off:
            problems.append('The built part is not the size you claim: ' + '; '.join(off) + '. Change the MT or the description so they agree.')
    return problems, measured


def scratch_library(root: Path) -> Path:
    """A scratch library holding the Standard Library and an empty part to build answers in (the gate never writes the real one)."""
    import shutil
    import tempfile
    library = Path(tempfile.mkdtemp(prefix='describe-stage-')) / 'model_library'
    shutil.copytree(root / 'Standard Library', library / 'Standard Library')
    (library / SOURCE_PATH).parent.mkdir(parents=True)
    (library / SOURCE_PATH).write_text(EMPTY, encoding='utf-8', newline='\n')
    return library


def describe(intent: str, client, root=None, rounds: int = 4, log=None) -> dict:
    """The whole stage for one intent; never raises. `admitted` is True only when the last answer passed the gate."""
    import shutil
    root = Path(root or LIBRARY)
    library = scratch_library(root)
    started = time.monotonic()
    record = {'intent': intent, 'model': getattr(client, 'model', 'model'), 'rounds': [], 'admitted': False}
    try:
        reply = client.answer([{'role': 'user', 'content': FEATURES_PROMPT.format(intent=intent)}])['content']
        features = [line.strip(' -*0123456789.\t') for line in reply.splitlines() if line.strip(' -*0123456789.\t')][:8]
        record['features'] = features
        offered = classes_for(features, root)
        record['classes'] = offered
        cards = '\n\n'.join(class_card(name, root) for name in offered)
        messages = [{'role': 'user', 'content': DESCRIBE_PROMPT.format(intent=intent, cards=cards)}]
        for number in range(1, rounds + 1):
            text = client.answer(messages)['content']
            answer = _parse(text)
            problems, measured = gate(answer, library, offered)
            record['rounds'].append({'round': number, 'problems': problems, 'box_mm': measured.get('box_mm'), 'volume_mm3': measured.get('volume_mm3'),
                                     'bodies': measured.get('bodies')})
            record.update(description=answer['description'], size=answer['size'], source=answer['source'], measured={k: measured.get(k) for k in ('builds', 'bodies', 'volume_mm3', 'box_mm', 'error')})
            if log:
                log(number, problems)
            if not problems:
                record['admitted'] = True
                break
            messages += [{'role': 'assistant', 'content': text}, {'role': 'user', 'content': REPAIR_PROMPT.format(problems='\n'.join(f'- {p}' for p in problems))}]
    except Exception as error:      # noqa: BLE001  (a model or server failure is a result, not a crash)
        record['error'] = f'{type(error).__name__}: {error}'[:400]
    shutil.rmtree(library.parent, ignore_errors=True)
    record['seconds'] = round(time.monotonic() - started, 1)
    return record


def main(argv=None) -> int:
    import argparse
    from mtstudio.harness.model_answerer import OllamaClient
    parser = argparse.ArgumentParser(description='The describe stage: intents in, gated descriptions out (docs/harness/21).')
    parser.add_argument('--model', required=True)
    parser.add_argument('--base-url', default='http://127.0.0.1:11434')
    parser.add_argument('--intents', required=True, help='a JSON file: [{"id": ..., "intent": ...}]')
    parser.add_argument('--rounds', type=int, default=4)
    parser.add_argument('--timeout', type=int, default=900)
    parser.add_argument('--context', type=int, default=32768)
    parser.add_argument('--json', required=True)
    args = parser.parse_args(argv)
    client = OllamaClient(args.base_url, args.model, timeout=args.timeout, context=args.context)
    rows = []
    for item in json.loads(Path(args.intents).read_text(encoding='utf-8')):
        record = describe(item['intent'], client, rounds=args.rounds, log=lambda n, p: print(f"  round {n}: {'passed' if not p else p[0][:160]}", flush=True))
        record['id'] = item['id']
        rows.append(record)
        print(f"{'ADMITTED' if record['admitted'] else 'REFUSED '} {item['id']} {len(record['rounds'])} rounds {record['seconds']}s {record.get('error', '')}", flush=True)
        Path(args.json).write_text(json.dumps(rows, indent=1), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
