"""Build instructions: a document that says how to build a part, step by step, read by an agent to write the part spec.

Reading a drawing and building from it are two jobs. The reading takes strong eyes (a person, or a large vision model); the building,
from a clear description, a small local model does well. Build instructions are where the two meet: an ordinary MT document
(`role Document`, `genre "build-instructions"`) in the project, read and edited like any other in the Documents workspace, which says

- in a section "Part": what the part is, the volume the drawing states, and the overall size as values (Overall length (x), ...);
- in a section "Axes and origin": which way x, y and z run and where 0 is;
- one `procedure` per step: what to make, where, its sizes as typed values, and "Volume after this step";
- and anything else (a check, open questions) as more sections.

`steps` reads such a document; `build` has a model write the spec one step at a time. After each step the harness builds what is there
and compares its volume with the step's own "Volume after this step", so a misread is caught in the step that made it, and the model is
asked again about that step only. The spec it ends with is saved as the project's spec, checked like any other, ready to accept and
make into a model.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import part_spec, spec_reader

GENRE = 'build-instructions'
STEP_TRIES = 3
VOLUME_TOLERANCE = 0.002   # a step's volume may differ from what the instructions say by this fraction


def _mm3(quantity: dict | None) -> float | None:
    if not quantity:
        return None
    unit = (quantity.get('unit') or '').replace('^', '').replace('³', '3')
    scale = {'mm3': 1.0, 'cm3': 1e3, 'm3': 1e9}.get(unit)
    return quantity['value'] * scale if scale else None


def _mm(quantity: dict | None) -> float | None:
    if not quantity:
        return None
    scale = {'mm': 1.0, 'cm': 10.0, 'm': 1000.0}.get(quantity.get('unit') or '')
    return quantity['value'] * scale if scale else None


def _lines(block: dict) -> list[str]:
    """A block's text as the model reads it: paragraphs as they are, values as `name: value`."""
    out = []
    for child in block.get('children') or []:
        if child['kind'] == 'parameter_value':
            out.append(f'- {child["text"]}')
        elif child.get('children'):
            out.extend(_lines(child))
        elif child.get('text'):
            out.append(child['text'])
    return out


def read(source: str) -> dict:
    """A build-instructions document as header text, stated volume, overall size and steps. Raises ValueError when it is not one."""
    from mtstudio.documents.parser import parse_document
    document = parse_document(source)
    if (document['descriptor'].get('genre') or '') != GENRE:
        raise ValueError(f'This document is not build instructions (its genre is {document["descriptor"].get("genre")!r}, not {GENRE!r}).')
    header, steps, stated, overall = [], [], None, {}
    for block in document['blocks']:
        if block['kind'] == 'procedure':
            values = [child for child in block.get('children') or [] if child['kind'] == 'parameter_value']
            after = next((_mm3(child.get('quantity')) for child in values if 'volume after' in (child.get('title') or '').lower()), None)
            steps.append({'number': len(steps) + 1, 'anchor': block['anchor'], 'title': block['title'], 'text': '\n'.join(_lines(block)), 'volume_after': after})
            continue
        for child in block.get('children') or []:
            title = (child.get('title') or '').lower()
            if child['kind'] == 'parameter_value' and 'volume' in title and stated is None:
                stated = _mm3(child.get('quantity'))
            match = re.search(r'\(([xyz])\)', title)
            if child['kind'] == 'parameter_value' and match and _mm(child.get('quantity')):
                overall[match.group(1)] = _mm(child['quantity'])
        header.append(f'{block["title"]}:\n' + '\n'.join(_lines(block)))
    if not steps:
        raise ValueError('The build instructions have no steps: write each one as a procedure.')
    return {'id': document['descriptor'].get('id', ''), 'title': document['descriptor'].get('title', ''), 'header': '\n\n'.join(header),
            'stated_mm3': stated, 'overall': overall if len(overall) == 3 else None, 'steps': steps}


def find(root, project: str) -> list[dict]:
    """The build-instructions documents of a project: path, title and number of steps."""
    from mtstudio.documents.role import is_document_source
    folder = briefs.project_folder(Path(root), project)
    out = []
    for path in sorted(folder.glob('*.mt')):
        text = path.read_text(encoding='utf-8', errors='replace')
        if not is_document_source(text) or GENRE not in text[:2000]:
            continue
        try:
            found = read(text)
        except Exception:
            continue
        out.append({'path': path.relative_to(Path(root)).as_posix(), 'name': path.name, 'title': found['title'], 'steps': len(found['steps'])})
    return out


STEP_FORMAT = """You turn build instructions into a part spec, one step at a time. For the step you are given, answer with JSON only:
{"features": [ ...the features this step adds, in order... ]}
Use the feature forms below, with ids that are new (the features of earlier steps are kept and listed for you). Millimetres and degrees.
Make exactly what the step says, at the positions it gives: the harness builds the part after your step and compares its volume with the
step's own "Volume after this step"."""


def build(root, project: str, document_path: str, *, client, job=None, tries: int = STEP_TRIES) -> dict:
    """Have the model write the spec from the build instructions, one step at a time, each checked against its own volume. Saves the
    spec when every step is done (with whatever issues remain) and returns it with the history of each step."""
    root = Path(root)
    path = (root / document_path).resolve()
    folder = briefs.project_folder(root, project)
    if not path.is_relative_to(folder) or path.suffix != '.mt':
        raise ValueError('Choose a build-instructions document of this project.')
    guide = read(path.read_text(encoding='utf-8-sig'))
    system = STEP_FORMAT + '\n\n' + spec_reader.FORMAT + '\n\n' + spec_reader.catalogue_text(root)
    features, history, doubts = [], [], []

    def status(**fields):
        spec_reader._set_status(root, project, **fields)
    for step in guide['steps']:
        if job is not None:
            if job.cancelled:
                break
            job.update((step['number'] - 1) / len(guide['steps']), f'Step {step["number"]} of {len(guide["steps"])}: {step["title"]}')
        status(status='reading', message=f'Step {step["number"]} of {len(guide["steps"])}: {step["title"]}')
        ask = (f'Build instructions: {guide["title"]}\n\n{guide["header"]}\n\nThe features so far (steps 1 to {step["number"] - 1}):\n'
               f'{json.dumps(features, separators=(",", ":")) if features else "none yet"}\n\n'
               f'Step {step["number"]}: {step["title"]}\n{step["text"]}\n\nWrite the features of step {step["number"]} only.')
        messages = [{'role': 'system', 'content': system}, {'role': 'user', 'content': ask}]
        kept, record, previous = None, {'step': step['number'], 'title': step['title'], 'tries': []}, None
        for attempt in range(1, tries + 1):
            started = time.monotonic()
            reply = spec_reader._chat(client, messages).get('content') or ''
            messages.append({'role': 'assistant', 'content': reply})
            problems, volume, made = [], None, None
            try:
                made = spec_reader.parse(reply)
                made = made.get('features') if isinstance(made, dict) else None
                if not isinstance(made, list) or not made:
                    raise ValueError('The reply has no "features" list.')
                found = part_spec.check({'features': features + made}, root)
                problems = [text for text in found['issues']]
                if found['geometry']:
                    volume = found['geometry']['volume_mm3']
                    want = step['volume_after']
                    if want and abs(volume - want) > max(VOLUME_TOLERANCE * want, 1.0):
                        problems.append(f'After step {step["number"]} the part is {volume:g} mm3, but the instructions say {want:g} mm3 '
                                        f'({100 * (volume - want) / want:+.2f} %). Read the step again: a size, a position or a depth is not as it says.')
            except ValueError as error:
                problems = [str(error)]
            record['tries'].append({'try': attempt, 'seconds': round(time.monotonic() - started, 1), 'volume_mm3': volume, 'issues': problems})
            if not problems:
                kept = made
                break
            if made and made_ok(problems) and kept is None:
                kept = made
            if made and made_ok(problems) and previous is not None and abs(volume - previous) <= max(VOLUME_TOLERANCE * abs(volume), 1.0):
                # built the same twice, and only the volume is off: the step's own numbers do not come to the volume it states
                record['contradiction'] = (f'Step {step["number"]} ({step["title"]}) built as written comes to {volume:g} mm3, twice, but it says '
                                           f'{step["volume_after"]:g} mm3: the instructions contradict themselves here. Check the sizes and the volume of this step.')
                doubts.append(record['contradiction'])
                kept = made
                break
            previous = volume if made and made_ok(problems) else None
            messages.append({'role': 'user', 'content': 'The harness built the part after your step and found:\n- ' + '\n- '.join(problems) +
                             f'\nSend the features of step {step["number"]} again, corrected, as {{"features": [...]}}.'})
        history.append(record)
        if kept is None:
            reason = (f'Step {step["number"]} ({step["title"]}) could not be built after {tries} tries: ' + '; '.join(record['tries'][-1]['issues'][:3]) +
                      f' Check step {step["number"]} of the instructions: its sizes, positions or volume may be wrong.')
            status(status='failed', message=reason, history=history)
            raise ValueError(reason)
        features += kept
    spec = {'title': guide['title'].replace('Build instructions: ', ''), 'features': features, 'sources': [document_path],
            'origin': next((line for line in guide['header'].splitlines() if 'origin' in line.lower()), ''),
            **({'overall': guide['overall']} if guide['overall'] else {}), **({'stated': {'volume_mm3': guide['stated_mm3']}} if guide['stated_mm3'] else {}),
            'notes': [f'Built from {guide["id"] or document_path}, step by step.'], 'questions': doubts}
    stored = part_spec.write(root, project, spec)
    status(status='done', message=('Ready to check' if stored['check']['ok'] else f'{len(stored["check"]["issues"])} issue(s) to fix') + f' (from {Path(document_path).name})'
           + (f'; the instructions contradict themselves at step {", ".join(str(row["step"]) for row in history if row.get("contradiction"))}' if doubts else ''),
           history=history, model=getattr(client, 'model', ''), instructions=document_path)
    return {**stored, 'history': history}


def made_ok(problems: list[str]) -> bool:
    """A try worth keeping when the next ones fail: it builds and only its volume is off."""
    return all(text.startswith('After step') for text in problems)


def start(root, project: str, document_path: str, *, client, manager=None) -> dict:
    """Build the spec from the instructions in the background; poll `spec_reader.status` and `part_spec.read`."""
    from mtstudio.harness.jobs import MANAGER
    briefs.project_folder(Path(root), project)
    read((Path(root) / document_path).read_text(encoding='utf-8-sig'))   # refused now, not in the background
    job = (manager or MANAGER).submit('spec-build', f'Build the spec of {project} from {Path(document_path).name}',
                                      lambda job: build(root, project, document_path, client=client, job=job), exclusive_key=f'spec:{project}'.lower())
    return spec_reader._set_status(root, project, status='reading', message='Waiting to start', job=job.id, instructions=document_path, history=[])


# ---- drafting the instructions from a drawing ------------------------------------------------------------------------------------

DRAFT_FORMAT = """Read the drawing and write build instructions for the part: how a person would build it in CAD, step by step, so that someone
who never sees the drawing can build it exactly. Answer with JSON only, millimetres and degrees:
{
  "title": "short name of the part",
  "summary": "what the part is, in a sentence",
  "stated_volume_mm3": v,                       // only if the drawing states a volume
  "overall": {"x": length, "y": width, "z": height},
  "axes": "which way x, y and z run on the part, and where the origin (0, 0, 0) is",
  "steps": [
    {"title": "Base plate",
     "text": "what to make and exactly where, with every size and position as coordinates: a block x 0 to 80, y 0 to 40, z 0 to 10",
     "values": [{"name": "Plate thickness", "value": 10, "unit": "mm"}],
     "volume_after_mm3": v}                      // the part's volume after this step, worked out from your own numbers
  ],
  "check": "the volume worked out step by step",
  "questions": ["what you could not read or decide"]
}
One step per feature, in building order (a block, a step, a pocket, a hole, a fillet, a rib, a pattern of them). Give positions as
coordinates in the axes you chose, not as "in the middle". Work out each step's volume after it; when the drawing states a volume, the
last step must come to it: if it does not, look at the drawing again before you answer, and say in questions what you are unsure of."""


def _q(text) -> str:
    return '"' + str(text or '').replace('\\', '/').replace('"', "'").replace('\n', ' ').strip() + '"'


def _number(value) -> str:
    return f'{float(value):.6g}'


def to_document(data: dict, name: str, source: str = '') -> str:
    """A draft from a reader (the JSON above) as an MT build-instructions document, status draft, every value marked review extracted."""
    if not isinstance(data, dict) or not isinstance(data.get('steps'), list) or not data['steps']:
        raise ValueError('The draft has no steps.')
    from mtstudio.language.mt_names import mt_name
    name = mt_name(name, style='keep', prefix='Part', max_len=200)
    title = str(data.get('title') or name)[:120]
    part = [f'paragraph {_q(data.get("summary") or title)};']
    try:
        if data.get('stated_volume_mm3'):
            part.append(f'value P-VOL cited "Stated volume" {_number(data["stated_volume_mm3"])} mm3 from {_q(source or "drawing")} review extracted;')
        for axis, label in (('x', 'length'), ('y', 'width'), ('z', 'height')):
            if isinstance(data.get('overall'), dict) and data['overall'].get(axis) is not None:
                part.append(f'value P-{axis.upper()} nominal "Overall {label} ({axis})" {_number(data["overall"][axis])} mm review extracted;')
    except (TypeError, ValueError):
        raise ValueError("The draft's volume or overall size is not a number.") from None
    blocks = ['section "Part" {\n      ' + '\n      '.join(part) + '\n    }',
              f'section "Axes and origin" {{ paragraph {_q(data.get("axes") or "Not given.")}; }}']
    for number, step in enumerate(data['steps'], 1):
        if not isinstance(step, dict):
            raise ValueError(f'Step {number} is not an object.')
        rows = [f'paragraph {_q(step.get("text") or step.get("title"))};']
        for index, row in enumerate(step.get('values') or [], 1):
            if not isinstance(row, dict):
                continue
            try:
                unit = re.sub(r'[^A-Za-z0-9]', '', str(row.get('unit') or 'mm')) or 'mm'
                rows.append(f'value S{number}-{index} nominal {_q(row.get("name") or f"Value {index}")} {_number(row["value"])} {unit} review extracted;')
            except (KeyError, TypeError, ValueError):
                continue
        if step.get('volume_after_mm3') is not None:
            try:
                rows.append(f'value S{number}-V computed "Volume after this step" {_number(step["volume_after_mm3"])} mm3 review extracted;')
            except (TypeError, ValueError):
                pass
        blocks.append(f'procedure {number} {_q(step.get("title") or f"Step {number}")} {{\n      ' + '\n      '.join(rows) + '\n    }')
    if data.get('check'):
        blocks.append(f'section "Check" {{ paragraph {_q(data["check"])}; }}')
    questions = [str(text) for text in (data.get('questions') or []) if str(text).strip()]
    listed = ('list { ' + ' '.join(f'item {_q(text)};' for text in questions) + ' }') if questions else 'paragraph "None open.";'
    blocks.append('section "Questions" { ' + listed + ' }')
    summary = f'How to build {title}, step by step. A draft read from {source or "a drawing"}: check every step against the drawing before building from it.'
    ident = _q(name.upper().replace('_', '-'))
    text = (f'MT {name} {{\n  descriptor {{ role Document; id {ident}; title {_q("Build instructions: " + title)}; revision A; status draft; '
            f'profile proc; genre "{GENRE}"; origin internal; }}\n  naturalLanguage {{ summary {_q(summary)}; }}\n  document {{\n    '
            + '\n    '.join(blocks) + '\n  }\n}\n')
    read(text)   # it must read back as build instructions
    return text


def _consistency(data: dict) -> list[str]:
    """What the harness can see in a draft without building it: the last step's volume against the stated one, steps with no volume."""
    out = []
    stated = data.get('stated_volume_mm3')
    volumes = [step.get('volume_after_mm3') for step in data.get('steps') or [] if isinstance(step, dict)]
    last = volumes[-1] if volumes else None
    try:
        if stated and last and abs(float(last) - float(stated)) > max(VOLUME_TOLERANCE * float(stated), 1.0):
            out.append(f'The last step comes to {float(last):g} mm3 but the drawing states {float(stated):g} mm3: a step is misread.')
    except (TypeError, ValueError):
        pass
    if any(value is None for value in volumes):
        out.append('Some steps give no volume after them, so they cannot be checked one by one.')
    return out


def draft(root, project: str, *, attachments: list | None, note: str, client, job=None) -> dict:
    """Have the reader model write build instructions from the drawing, as a draft document in the project for a person to check."""
    from mtstudio.harness import runs
    root = Path(root)
    folder = briefs.project_folder(root, project)
    shown = runs._attachments(folder, attachments)
    if not shown:
        raise ValueError('Attach the drawing to write instructions from.')
    images, quarters = spec_reader.with_quarters(runs.attachment_images(root, {'project': project, 'attachments': shown}))
    ask = 'Read the attached drawing and write the build instructions. '
    if quarters:
        ask += 'Each page comes first whole, then as its four quarters at full size: read small numbers in the quarters. '
    if (note or '').strip():
        ask += f'The person adds: {note.strip()[:2000]} '
    messages = [{'role': 'system', 'content': 'You read engineering drawings of single parts and write down exactly what they say. ' + DRAFT_FORMAT},
                {'role': 'user', 'content': ask + 'Answer with the JSON only.', 'images': images}]
    spec_reader._set_status(root, project, status='reading', message='Writing build instructions from the drawing')
    if job is not None:
        job.update(0.1, 'Writing build instructions from the drawing')
    started, data, problem = time.monotonic(), None, ''
    for _ in range(2):
        reply = spec_reader._chat(client, messages).get('content') or ''
        messages.append({'role': 'assistant', 'content': reply})
        try:
            data = spec_reader.parse(reply)
            to_document(data, 'Check')
            break
        except ValueError as error:
            data, problem = None, str(error)
            messages.append({'role': 'user', 'content': f'{problem} Send the whole JSON again.'})
    if data is None:
        spec_reader._set_status(root, project, status='failed', message=f'The model wrote no instructions that could be read: {problem}')
        raise ValueError(f'The model wrote no instructions that could be read: {problem}')
    found = _consistency(data)
    if found:
        data['questions'] = list(data.get('questions') or []) + found
    from mtstudio.language.mt_names import mt_name
    stem = mt_name(str(data.get('title') or 'Part'), style='keep', prefix='Part', max_len=50)      # a title "3D bracket" is Part3D_bracket
    target, number = folder / f'{stem}_BuildInstructions.mt', 1
    while target.exists():   # never over a document a person may have edited
        number += 1
        target = folder / f'{stem}_BuildInstructions_{number}.mt'
    target.write_text(to_document(data, target.stem, ', '.join(shown)), encoding='utf-8')
    from mtstudio.language.mt_written import check_written
    try:
        check_written([target], root)
    except ValueError:
        target.unlink()
        raise
    relative = target.relative_to(root).as_posix()
    spec_reader._set_status(root, project, status='done', model=getattr(client, 'model', ''), instructions=relative,
                            message=f'Wrote {target.name} ({len(data["steps"])} steps, {round(time.monotonic() - started)} s). Check it in Documents, then build from it.')
    return {'path': relative, 'name': target.name, 'steps': len(data['steps']), 'issues': found}


def start_draft(root, project: str, *, attachments: list | None, note: str, client, manager=None) -> dict:
    from mtstudio.harness import runs
    from mtstudio.harness.jobs import MANAGER
    runs._attachments(briefs.project_folder(Path(root), project), attachments)   # refused now, not in the background
    job = (manager or MANAGER).submit('instructions-draft', f'Write build instructions for {project}',
                                      lambda job: draft(root, project, attachments=attachments, note=note, client=client, job=job), exclusive_key=f'spec:{project}'.lower())
    return spec_reader._set_status(root, project, status='reading', message='Waiting to start', job=job.id, attachments=list(attachments or []), history=[])
