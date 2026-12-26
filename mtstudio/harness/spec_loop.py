"""Spec, build and validation as one loop: the part spec read from a drawing is a reading, not ground truth (the user, 2026-12-11).

Three things let a design agent go back to the drawing while it builds, instead of trusting the first reading to the end:

- `view.drawing`: the run's drawing again, a whole page or a box of it enlarged, as a picture. A sketch is planned and checked against the
  view it comes from, as a person looks back at the sheet while dimensioning.
- `sketch_check`: after each sketch, the sizes in it that are neither a dimension of the drawing nor a number of the spec. Such a size was
  made up or worked out; the agent is asked where it comes from before it extrudes.
- `spec.reread`: when the part and the spec disagree (draft_validate), or a size will not fit, the agent first decides whether the part or the
  spec is wrong. If the spec may be misread, the drawing reader looks at that place again (spec_reader.reread) and either corrects the spec
  (a new version, with what changed and why), confirms it (the part is wrong), or finds the drawing does not settle it: then the question
  goes to the person (the spec's questions, shown in the Spec panel, and the run's record) and the agent builds on with the spec's value.
  At most spec_reader.MAX_REREADS a run, so it never loops.
"""
from __future__ import annotations

import re

from mtstudio.harness import part_spec, runs, spec_reader
from mtstudio.harness.tools import Param, Tool, ToolError, register, result, source

SIZE_TOKEN = re.compile(r'^(-?\d+(?:\.\d+)?)(?:mm)?$', re.I)
MATCH = 0.05   # mm: a sketch size within this of a drawing size traces to it


def _spec(context) -> dict | None:
    """The part spec this run builds from, or None (a run that does not build from the project's spec must not see an earlier drawing's)."""
    project = context.state.get('project')
    if not project or not context.state.get('use_project_spec', True):
        return None
    return part_spec.read(context.root, project)


def _pages(context) -> list[str]:
    """The run's drawing pages as base64: the run's attachments, else the pictures the spec was read from."""
    project = context.state.get('project')
    if not project:
        return []
    attachments = list(context.state.get('attachments') or [])
    if not attachments:
        stored = _spec(context) or {}
        attachments = list(stored.get('sources') or [])
    try:
        return runs.attachment_images(context.root, {'project': project, 'attachments': attachments}) if attachments else []
    except OSError:
        return []


# ---- the drawing again, as a picture ---------------------------------------------------------------------------------------------

def _page_picture(text: str, long_side: int = 1600) -> str:
    """A whole page, scaled so its long side is at most `long_side` px."""
    import base64
    import io
    from PIL import Image
    page = Image.open(io.BytesIO(base64.b64decode(text)))
    scale = long_side / max(page.size)
    if scale < 1:
        page = page.resize((int(page.width * scale), int(page.height * scale)), Image.LANCZOS)
    buffer = io.BytesIO()
    page.convert('RGB').save(buffer, format='PNG', optimize=True)
    return base64.b64encode(buffer.getvalue()).decode()


def _file_pages(context, path: str) -> list[str]:
    """The pages of one picture or PDF of a project, as base64 PNG (TL-025): any file project_files lists, inside the agent's scope."""
    import base64
    import io
    from mtstudio.harness.outside_agent import in_scope
    relative = str(path or '').replace('\\', '/').strip()
    try:
        in_scope(context, relative)
    except ValueError as error:
        raise ToolError(str(error), hint='project_files lists the pictures and drawings you may open.') from error
    if not relative.startswith('User Library/') or '..' in relative.split('/'):
        raise ToolError('Open a picture or PDF of a User Library project.', hint='project_files lists them.')
    file = Path(context.root) / relative
    if not file.is_file():
        raise ToolError(f'There is no file {relative}.', hint='project_files lists them.')
    suffix = file.suffix.lower()
    if suffix == '.pdf':
        try:
            import fitz   # PyMuPDF, the optional drawing extra
        except ImportError as error:
            raise ToolError('Reading a PDF needs PyMuPDF, which this Studio does not have.', hint='Use a picture of the page instead.') from error
        with fitz.open(file) as document:
            return [base64.b64encode(page.get_pixmap(dpi=110).tobytes('png')).decode('ascii') for page in list(document)[:20]]
    if suffix not in {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp'}:
        raise ToolError(f'{file.name} is not a picture or a PDF.', hint='project_files(kind="picture") or kind="drawing" lists the ones you can read.')
    from PIL import Image
    buffer = io.BytesIO()
    Image.open(file).convert('RGB').save(buffer, format='PNG')
    return [base64.b64encode(buffer.getvalue()).decode('ascii')]


def _view_drawing(context, page=1, box=None, why='', path=''):
    pages = _file_pages(context, path) if path else _pages(context)
    if not pages:
        raise ToolError('This run has no drawing to look at.', hint='Name one with path (project_files lists a project\'s pictures and drawings), or work from the task and the part spec (spec_read).')
    number = int(page or 1)
    if not 1 <= number <= len(pages):
        raise ToolError(f'The drawing has {len(pages)} page(s); there is no page {number}.', hint='page=1')
    if box:
        if not isinstance(box, (list, tuple)) or len(box) != 4:
            raise ToolError('box is four fractions of the page: left, top, right, bottom, each from 0 to 1.', hint='box=[0.05, 0.5, 0.5, 0.95]')
        images, names = spec_reader.close_ups(pages, [{'page': number, 'box': list(box), 'why': why or 'close-up'}])
        if not images:
            raise ToolError('No close-up could be cut from that box (it is empty or outside the page).', hint='Give left < right and top < bottom, from 0 to 1.')
        picture, shown = images[0], f'page {number}, box {list(box)} enlarged'
    else:
        picture, shown = _page_picture(pages[number - 1]), f'page {number}, whole'
    return result({'shown': shown, 'why': str(why or '')[:120], 'pages': len(pages),
                   'next': 'Read the dimensions in it: which two edges or centres each one measures between.' + ('' if box else
                           ' This is the whole page, not enlarged. To see one view closer send box with four numbers, such as [0.05, 0.5, 0.5, 0.95]; '
                           'asking for the whole page again shows the same picture.'),
                   'image': {'mime': 'image/png', 'base64': picture}}, [source('model', 'the run\'s drawing')])


# ---- a sketch's sizes against the drawing ----------------------------------------------------------------------------------------

def _numbers(value) -> list[float]:
    """Every plain number in the spec, at any depth (outline corners, depths, diameters, positions)."""
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [abs(float(value))]
    if isinstance(value, dict):
        return [number for item in value.values() for number in _numbers(item)]
    if isinstance(value, (list, tuple)):
        return [number for item in value for number in _numbers(item)]
    return []


def drawing_sizes(spec: dict) -> tuple[set, set]:
    """(the drawing's dimensions, every size a sketch may trace to): a dimension, a number the spec uses, the sum or difference of two
    dimensions (a chain, a step between two levels) and half a dimension (a centred feature)."""
    dims = {abs(float(row['value'])) for row in spec.get('dimensions') or [] if isinstance(row, dict)
            and isinstance(row.get('value'), (int, float)) and not isinstance(row.get('value'), bool)}
    allowed = set(dims) | set(_numbers(spec.get('features'))) | set(_numbers(spec.get('overall'))) | {0.0}
    listed = sorted(dims)
    for i, a in enumerate(listed):
        allowed.add(a / 2)
        for b in listed[i + 1:]:
            allowed.update({a + b, abs(b - a)})
    return dims, allowed


def sketch_sizes(arguments: dict) -> list[float]:
    """The sizes written in a part_sketch call: numbers in its statements and its dimension values (an angle is left out)."""
    rows = arguments.get('entities') or arguments.get('statements') or []
    rows = rows.splitlines() if isinstance(rows, str) else rows
    found = []
    for row in [*rows, *(arguments.get('dimensions') or [])]:
        text = re.sub(r'(\d)\s+mm\b', r'\1mm', str(row))
        for token in re.split(r'[\s,()\[\]]+', text):
            hit = SIZE_TOKEN.match(token)
            if hit:
                found.append(abs(float(hit.group(1))))
    return found


def sketch_check(arguments: dict, spec: dict | None) -> dict | None:
    """After a sketch in a run that builds from a drawing: the sizes in it that trace to nothing on the drawing. None with no spec."""
    if not spec or not spec.get('dimensions'):
        return None
    dims, allowed = drawing_sizes(spec)
    sizes = sketch_sizes(arguments)
    loose = sorted({size for size in sizes if not any(abs(size - known) <= MATCH for known in allowed)})
    traced = sorted({size for size in sizes if any(abs(size - known) <= MATCH for known in dims)})
    if not loose:
        return {'ok': True, 'traced': traced[:12], 'note': 'Every size in this sketch is a size of the drawing or the spec.'}
    shown = ', '.join(f'{size:g}' for size in loose[:8])
    return {'ok': False, 'traced': traced[:12], 'loose': loose[:8],
            'note': f'Sizes in this sketch that are neither a dimension of the drawing nor a number of the spec: {shown}. Before you extrude it, '
                    'look at the view this sketch comes from (view_drawing, a box round that view) and say where each comes from. If the drawing '
                    'gives another size, fix the sketch; if the spec reads the drawing wrong there, spec_reread.'}


# ---- the spec read again ---------------------------------------------------------------------------------------------------------

ADVICE = {
    'changed': 'The spec was misread and is corrected (version {version}). Change the feature(s) these sizes belong to, then draft_validate again.',
    'stands': 'The drawing confirms the spec: the part is wrong, not the spec. Fix the feature that makes {about}, then draft_validate again.',
    'ambiguous': 'The drawing does not settle it, so it is the person\'s question now (it is listed with the spec\'s questions). Build on with the '
                 'spec\'s value, say so in your summary, and do not re-read this again.',
    'unread': 'The re-read settled nothing; the spec stays as it is. Build on with the spec\'s value and say in your summary what is unsure.',
}

ANSWERED = 'The drawing does not settle it, so the person was asked and said: "{answer}". That is the size to build: change the feature(s) it belongs to, then draft_validate again.'


def take_answer(context, question: dict, answer: str) -> dict:
    """The person's answer to a question the drawing left open, put into the spec (spec_reader.told, a new version), so the part is
    measured against what they said. -> {answer, advice, and the corrected spec's text when it could be put in}."""
    project, text = context.state['project'], str(question.get('text') or '')
    done = context.state.get('rereads') or []
    if done:
        done[-1]['answer'] = answer   # the same question asked again gets this answer, not another look
    stored = part_spec.read(context.root, project)
    left = [row for row in stored.get('questions') or [] if not str(row).startswith(text)]
    if len(left) != len(stored.get('questions') or []):   # it is answered: no longer on the Spec panel's list
        part_spec.write(context.root, project, {**{key: value for key, value in stored.items() if key != 'check'}, 'questions': left})
    out = {'answer': answer, 'advice': ANSWERED.format(answer=answer)}
    was = len(part_spec.versions(context.root, project))
    try:
        stored = spec_reader.told(context.root, project, f'{text} {answer}', client=_client(context))
    except Exception as error:   # noqa: BLE001  (the spec stays; the agent still has the person's words)
        return {**out, 'spec_note': f'The answer could not be put into the spec ({type(error).__name__}), so draft_validate still measures the old size: go by the answer.'}
    log = part_spec.versions(context.root, project)
    if len(log) == was:
        return {**out, 'spec_note': 'The spec with this answer does not build, so it stays as it was and draft_validate still measures the old size: go by the answer.'}
    context.state['validated'] = False
    return {**out, 'version': log[-1]['version'], 'changes': log[-1]['changes'],
            'spec': part_spec.as_text(stored, (stored.get('check') or {}).get('geometry'))[:6000]}


def _client(context):
    """The model that reads the drawing again: the reader set for the run, else the Preferences' drawing reader, else the run's own model."""
    chosen = context.state.get('reader_client')
    if chosen is not None:
        return chosen
    try:
        from pathlib import Path
        from mtstudio.harness import model_answerer
        from mtstudio.studio import studio_harness
        status = studio_harness.reader_status(Path(context.root))
        if status['ready']:
            chosen = model_answerer.OllamaClient(status['endpoint'], status['model'], timeout=900, context=model_answerer.reading_context(status['endpoint'], status['model']))
    except Exception:   # noqa: BLE001  (no reader set up: the run's own model, which was shown the drawing)
        chosen = None
    chosen = chosen or context.state.get('agent_client')
    if chosen is None:
        raise ToolError('No model is set up to read the drawing again.', hint='Build on with the spec\'s value and say in your summary what is unsure.')
    context.state['reader_client'] = chosen
    return chosen


def _reread(context, about='', question=''):
    spec = _spec(context)
    if not spec:
        raise ToolError('This run does not build from a part spec read from a drawing, so there is no reading to correct.',
                        hint='Look at the drawing yourself with view_drawing.')
    if not str(question or '').strip():
        raise ToolError('Say what came up: the mismatch or the size that will not fit, and why the spec may be misread.',
                        hint='spec_reread(about="step height D4", question="draft_validate: the right step is 12 mm high, the spec says 16; the '
                             'sizes beside it, 30 and 42, add up only with 12")')
    done = list(context.state.get('rereads') or [])
    if len(done) >= spec_reader.MAX_REREADS:
        raise ToolError(f'The drawing was read again {len(done)} times in this run already.',
                        hint='What is still unclear is the person\'s question: build on with the spec\'s value and ask it in your summary.')
    asked = ' '.join(str(about or '').split()).lower()
    before = next((row for row in done if row['about'].lower() == asked and row['verdict'] in ('stands', 'ambiguous')), None)
    if before is not None:   # the hint is that answer's own: an unclear drawing said "the part is wrong" here until 2026-12-13
        raise ToolError(f'{about} was read again already in this run, and the answer stays.',
                        hint=ANSWERED.format(answer=before['answer']) if before.get('answer') else ADVICE[before['verdict']].format(about=about))
    project = context.state['project']
    progress = context.state.get('progress') or (lambda text: None)
    try:
        found = spec_reader.reread(context.root, project, about=about, question=question, client=_client(context), pages=_pages(context) or None,
                                   by=f'design agent run {context.state.get("run_id") or ""}'.strip(), progress=progress)
    except ValueError as error:
        raise ToolError(str(error), hint='Build on with the spec\'s value and say in your summary what is unsure.') from None
    record = {key: found.get(key) for key in ('about', 'verdict', 'why', 'changes', 'version', 'question', 'looks')}
    context.state['rereads'] = [*done, record]
    if found['verdict'] == 'changed':
        context.state['validated'] = False   # the part is measured against the corrected spec from now on
    advice = ADVICE[found['verdict']].format(version=found.get('version'), about=found['about'])
    left = spec_reader.MAX_REREADS - len(context.state['rereads'])
    data = {**record, 'issues': found.get('issues') or [], 'advice': advice, 'rereads_left': left}
    if found['verdict'] == 'changed':
        data['spec'] = found.get('spec_text', '')
    return result(data, [source('model', '/'.join(part_spec.SPEC_PATH), 'the part spec')])


def register_tools():
    register(Tool('view.drawing', 'Look at the drawing again', 'The drawing this part is built from, as a picture: a whole page, or a box of it enlarged. '
                  'Use it while sketching: before you extrude a sketch, look at the view it comes from and check every size in the sketch against the '
                  'dimensions there (which two edges each one measures between). Use it too when draft_validate names a mismatch, to see whether the '
                  'part or the spec is wrong. Changes nothing.',
                  (Param('page', 'integer', 'The page, from 1 (optional)', False, default=1),
                   Param('box', 'array', 'Part of the page to enlarge, as fractions: [left, top, right, bottom] from 0 to 1, such as [0.05, 0.5, 0.5, 0.95] for the lower left (leave out for the whole page)', False, default=[], items='number'),
                   Param('why', 'string', 'What you look for, such as "the top view\'s step depth" (optional)', False, default=''),
                   Param('path', 'string', 'Another picture or PDF of the project, from project_files (optional: the run\'s drawing when left out)', False, default='')),
                  _view_drawing, returns='{shown, why, pages, next, image}', aliases=(('region', 'box'), ('crop', 'box')),
                  example='view_drawing(box=[0.05, 0.5, 0.5, 0.95], why="the front view\'s step heights")'))
    register(Tool('spec.reread', 'Read the drawing again', 'When the part and the part spec disagree (a draft_validate mismatch) or a size of the spec will not '
                  'fit, and you think the spec itself may be misread: the drawing reader looks at that place of the drawing again, close up, and answers '
                  'with one of: the spec was misread (a corrected spec, saved as a new version, with what changed), the spec stands (the part is wrong), '
                  'or the drawing does not settle it (a question for the person). First decide: if the part does not follow the spec, fix the part '
                  f'instead. At most {spec_reader.MAX_REREADS} a run.',
                  (Param('about', 'string', 'The dimension or feature, such as "D4 right step height" or "the slot\'s depth"'),
                   Param('question', 'string', 'What came up and why the spec may be wrong: the mismatch, the sizes beside it, what does not add up')),
                  _reread, access='propose', returns='{about, verdict: changed|stands|ambiguous|unread, why, changes, version, question, advice, spec, rereads_left}',
                  aliases=(('dimension', 'about'), ('feature', 'about'), ('what', 'about'), ('why', 'question'), ('problem', 'question')),
                  example='spec_reread(about="D4 right step height", question="draft_validate: the step is 12 mm high, the spec says 16; 30 + 12 = 42 '
                          'matches the overall height, 30 + 16 does not")'))


register_tools()
