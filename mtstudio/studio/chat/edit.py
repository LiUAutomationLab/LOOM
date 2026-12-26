"""Text in, commands out: how the chat proposes a change to the open model.

A language model writes MT well (it is a text language, and every model in the library is an example), but it is poor at driving a
long list of tool shapes (docs/harness/14: one or two parts in twenty through the draft tools). So the chat's model writes the change
as text, and the harness does everything after that:

  1. read the change from the answer: SEARCH/REPLACE edit blocks against the open file, or a whole ```mt file;
  2. apply it to the source the user is looking at (the unsaved draft included);
  3. check it: the MT structure contract and the library (classes, inputs, units, required inputs, named exactly), then build it in
     the kernel and measure it before and after (volume, size, bodies, round holes);
  4. translate the text change into the Studio's own edit commands (parameter.add/edit, module.insert/edit/delete, output.remove), the
     same commands the ribbon runs, and replay them on the base: the result is a reviewable, replayable edit script;
  5. return a proposal. Nothing is written: the person applies it to the unsaved draft with a button, and saves it as usual.

When a check fails, the reasons are written for the model to act on (which input is missing, which unit, which SEARCH text was not
found, the lines that are there instead), and the chat agent asks it to fix the change (at most a few times).
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

from mtstudio.language.mt_words import every_parameter_is_an_input

EDIT_BLOCK = re.compile(r'<{5,9}\s*SEARCH[ \t]*\r?\n(.*?)\r?\n?={5,9}[ \t]*\r?\n(.*?)\r?\n?>{5,9}\s*REPLACE', re.S)
FENCE = re.compile(r'```[ \t]*([A-Za-z-]*)[ \t]*\r?\n(.*?)```', re.S)
CLASS_HEAD = re.compile(r'^\s*MT\s+[A-Za-z_]\w*\s*(<[^>]*>)?(\s+extends\s+[\w.]+)?\s*\{')
OUTPUT_LINE = re.compile(r'\boutput\s+([\w<>]+)\s+(\w+)\s+source\s+(?:steps|algorithm)\.(\w+)\.(\w+)\s*;')
LENGTH_TYPES = {'Length', 'Angle'}
BARE_NUMBER = re.compile(r'^\s*-?\d+(\.\d+)?\s*$')
MAX_SEARCH_MISS_LINES = 12

EDIT_PROMPT = """
Changing the model: you CAN change it. You do it by writing the change in your answer as edit blocks (no tool is needed for it); the Studio builds and checks it and {applied}. Never say you cannot change the file or that your tools are read-only.
Do it only when they ask for a change or for something to be made. Write one or two sentences saying what the change does, then the change
as edit blocks against the MT source in these instructions (copy SEARCH lines exactly from it, enough to be unique):
<<<<<<< SEARCH
exact existing lines
=======
the new lines
>>>>>>> REPLACE
To add lines, SEARCH for an existing line and REPLACE it with that line plus the new ones. For a new part (asked as a separate part, or
when this file is empty) give instead the whole file in one ```mt block, 'MT PartName {' named for the part; the person can use it for
this file or save it as a new part. When that source is an outline or a compact digest (not the file text), call read_source for the exact lines you change. MT rules: every length has a unit (20 mm, 0.5 m) and every angle one (30 deg); every
statement ends with ';'; declare a module by its full class name, for example 'module Geometry.Solids.Box base;', then bind 'base.sizeX = 100 mm;' using the input names exactly as the
class lists them (call find_class when you are unsure); refer to a parameter as inputs.width; a result the person should see needs an
output line in outputs naming the module that makes it, for example 'output Solid body source steps.drilled.solid;'. Add a feature the way an engineer would, on the
body before it: a hole with Geometry.Operations.HoleAtPoints (solid, at, diameter); a pocket or cut-out as a Geometry.Sketches.Sketch on
the face's plane (entities such as ["point c 20mm 10mm", "rectangle r centre c 30mm 12mm"]) cut with Geometry.Operations.ExtrudeCut or
ExtrudeCutThroughAll; a boss as a sketch extruded with Geometry.Solids.ExtrudeClosedProfile and joined with Geometry.Boolean.BooleanUnion
(target, tool). Use Geometry.Boolean.BooleanDifference with a Box or Cylinder only where the part is already built from such shapes. Prefer parameters for main sizes. Never say the change is made or saved:
the Studio checks it first. It builds and measures it; if it fails you will be told why and asked to fix it.
"""
# what happens to a change that passes (the panel's setting, sent with the message: chat/agent.py changes_mode)
EDIT_APPLIED = {'draft': 'puts it in the unsaved draft when it passes (the person can Undo it)',
                'ask': 'the person applies it with a button under your answer'}
EDIT_PROMPT_TEXT = EDIT_PROMPT
EDIT_PROMPT = EDIT_PROMPT_TEXT.replace('{applied}', EDIT_APPLIED['ask'])


def edit_prompt(mode: str = 'ask') -> str:
    """The edit format, worded for what happens to a change that passes: 'draft' (straight into the draft) or 'ask' (an Apply button)."""
    return EDIT_PROMPT_TEXT.replace('{applied}', EDIT_APPLIED.get(mode, EDIT_APPLIED['ask']))

# the feature classes first (sketch, extrude, cut, hole: what skills/part-modelling and model.tree_style ask for), then the primitives
# an existing part may already be built from (agents review 2026-12-09: the prompt taught primitive cuts, which tree_style flags)
COMMON_CLASSES = ('PointXYZ', 'TwoPointLine', 'Sketch', 'ExtrudeClosedProfile', 'ExtrudeCut', 'ExtrudeCutThroughAll', 'HoleAtPoints',
                  'BooleanUnion', 'BooleanDifference', 'FilletEdges', 'ChamferEdges', 'MirrorFeature', 'LinearFeaturePattern', 'CircularFeaturePattern',
                  'Box', 'Cylinder', 'CylinderAt', 'Sphere', 'Cone', 'Wedge', 'HoleSolid', 'MoveCopy', 'LinearPattern', 'CircularPattern', 'MirrorSolid',
                  'AssignMaterial')
# The cards a change turn is given (audit CS-019: all 26 were 6 k characters on every change call): the feature classes EDIT_PROMPT teaches,
# the classes the open file already uses, and the ones the request's words point at.
CORE_CARDS = ('Sketch', 'ExtrudeClosedProfile', 'ExtrudeCut', 'ExtrudeCutThroughAll', 'HoleAtPoints', 'BooleanUnion')
CARD_WORDS = (
    (r'\b(holes?|drill\w*|bores?|bored|tap(ped)?|counter\w*)\b', ('HoleAtPoints', 'HoleSolid')),
    (r'\b(fillet\w*|round\w*)\b', ('FilletEdges',)),
    (r'\b(chamfer\w*|bevel\w*)\b', ('ChamferEdges',)),
    (r'\b(mirror\w*|symmetr\w*|both sides|other side)\b', ('MirrorFeature', 'MirrorSolid')),
    (r'\b(pattern\w*|array|copies|rows?|repeat\w*|evenly|around|circle of|ring of)\b',
     ('LinearFeaturePattern', 'CircularFeaturePattern', 'LinearPattern', 'CircularPattern')),
    (r'\b(box|block|plate|cube|slab|bar)\b', ('Box',)),
    (r'\b(cylinders?|rods?|pins?|shafts?|tubes?|pegs?|posts?|bosses|boss|round bar)\b', ('Cylinder', 'CylinderAt')),
    (r'\b(spheres?|balls?|dome)\b', ('Sphere',)),
    (r'\b(cones?|tapers?)\b', ('Cone',)),
    (r'\b(wedges?|ramps?|slopes?)\b', ('Wedge',)),
    (r'\b(move|moved|copy|copies|shift|translate|rotate|turn)\b', ('MoveCopy',)),
    (r'\b(material|steel|alumin\w*|wood|plastic|abs|pla|brass|copper|titanium)\b', ('AssignMaterial',)),
    (r'\b(points?)\b', ('PointXYZ',)),
    (r'\b(lines?|edges?)\b', ('TwoPointLine',)),
    (r'\b(cut|subtract|remove|pocket|slot|notch)\b', ('BooleanDifference',)),
)


def card_names(request: str, source: str = '') -> tuple:
    """The COMMON_CLASSES a change turn gets cards for: the core, those the source uses, those the request names (in COMMON_CLASSES order)."""
    wanted = set(CORE_CARDS)
    used = set(re.findall(r'\bmodule\s+(?:[\w]+\.)*(\w+)', source or ''))
    wanted |= used & set(COMMON_CLASSES)
    for pattern, names in CARD_WORDS:
        if re.search(pattern, request or '', re.I):
            wanted |= set(names)
    wanted |= {name for name in COMMON_CLASSES if re.search(r'\b' + name + r'\b', request or '')}
    return tuple(name for name in COMMON_CLASSES if name in wanted)


# ------------------------------------------------------------------ reading the change out of an answer
def find_change(text: str) -> dict | None:
    """{'kind': 'blocks', 'blocks': [(search, replace)]} or {'kind': 'file', 'source': text} or None when the answer proposes nothing."""
    blocks = [(search, replace) for search, replace in EDIT_BLOCK.findall(text or '')]
    if blocks:
        return {'kind': 'blocks', 'blocks': blocks}
    for language, body in FENCE.findall(text or ''):
        if language.lower() in ('', 'mt') and CLASS_HEAD.match(body):
            return {'kind': 'file', 'source': body.strip() + '\n'}
    return None


LOOSE_MT = re.compile(r'^\s*(module\s+[A-Z][\w.]*\s+\w+\s*;|output\s+\w+\s+\w+\s+source\b|\w+\.\w+\s*=\s*[^;]+;)', re.M)


def loose_change(text: str) -> bool:
    """An answer that writes MT for a change (module lines, bindings, an output line) without putting it in an edit block or a whole
    file: nothing can apply or check it, so it must go back to the model (2026-12-07: a hole written as loose lines was never checked,
    and the reply pointed at an Apply button that did not exist)."""
    if find_change(text) is not None:
        return False
    return any(language.lower() in ('', 'mt') and LOOSE_MT.search(body) for language, body in FENCE.findall(text or ''))


LOOSE_FEEDBACK = ('Your change is written as loose MT lines, so it cannot be applied or checked, and no Apply button was made. Give it again '
                  'as edit blocks against the ORIGINAL source shown above:\n<<<<<<< SEARCH\n(existing lines, copied exactly)\n=======\n'
                  '(those lines with your change)\n>>>>>>> REPLACE\nor as the whole file in one ```mt block. One sentence first on what it does.')


def _title(sentence: str, limit: int = 160) -> str:
    """A card title from a sentence: whole when it fits, else cut at the last whole word with an ellipsis, never mid-word."""
    sentence = sentence.strip()
    if len(sentence) <= limit:
        return sentence
    return sentence[:limit - 1].rsplit(' ', 1)[0].rstrip(' ,;:(') + '…'


def strip_change(text: str) -> str:
    """The answer's prose without the edit blocks or the proposed file (the proposal card shows them)."""
    def fence(match):
        body = match.group(2)
        if EDIT_BLOCK.search(body) or (match.group(1).lower() in ('', 'mt') and CLASS_HEAD.match(body)):
            return CUT
        return match.group(0)
    text = FENCE.sub(fence, text or '')
    text = EDIT_BLOCK.sub(CUT, text)
    # the line that introduced a block ("Here's the proposed edit:", "And the output line so ...:") points at nothing once the block is
    # cut: it goes with it (a real answer read "Here's the proposed edit:" and then the next paragraph)
    text = re.sub(r'(?:^|\n)[^\n]{0,240}:[ \t]*\n*(?=' + CUT + ')', '\n', text)
    text = text.replace(CUT, '')
    return re.sub(r'\n{3,}', '\n\n', text).strip()


CUT = '\x00cut\x00'


def _lines_match(have: list[str], want: list[str]) -> bool:
    return [line.strip() for line in have] == [line.strip() for line in want]


def apply_change(source: str, change: dict) -> tuple[str | None, list[str]]:
    """The source with the change applied, or (None, problems the model can act on). Line endings follow the source."""
    crlf = '\r\n' in source
    text = source.replace('\r\n', '\n')
    if change['kind'] == 'file':
        new = change['source'].replace('\r\n', '\n')
        return (new.replace('\n', '\r\n') if crlf else new), []
    problems = []
    for search, replace in change['blocks']:
        search, replace = search.replace('\r\n', '\n'), replace.replace('\r\n', '\n')
        if not search.strip():
            problems.append('An edit block has an empty SEARCH part: copy at least one existing line to put the new lines after.')
            continue
        count = text.count(search)
        if count == 1:
            text = text.replace(search, replace, 1)
            continue
        lines, want = text.split('\n'), [line for line in search.split('\n')]
        while want and not want[-1].strip():
            want.pop()
        hits = [i for i in range(len(lines) - len(want) + 1) if _lines_match(lines[i:i + len(want)], want)]
        if len(hits) == 1:
            i = hits[0]
            lines[i:i + len(want)] = replace.split('\n')
            text = '\n'.join(lines)
            continue
        if len(hits) > 1 or count > 1:
            problems.append(f'This SEARCH text is in the file {max(count, len(hits))} times; add a neighbouring line so it is unique:\n{search[:300]}')
        else:
            problems.append(f'This SEARCH text is not in the file:\n{search[:300]}\n' + _nearest(lines, want))
    if problems:
        return None, problems
    return (text.replace('\n', '\r\n') if crlf else text), []


def _nearest(lines: list[str], want: list[str]) -> str:
    """The lines of the file most like the first SEARCH line, so the model can copy them exactly."""
    first = next((line.strip() for line in want if line.strip()), '')
    if not first:
        return ''
    def score(line):   # the whole line alike, or the SEARCH line found inside a longer line of several statements
        matcher = difflib.SequenceMatcher(None, first, line.strip())
        block = matcher.find_longest_match(0, len(first), 0, len(line.strip()))
        return max(matcher.ratio(), block.size / max(len(first), 1))
    scored = sorted(range(len(lines)), key=lambda i: -score(lines[i]))
    if not scored or score(lines[scored[0]]) < 0.45:
        return 'Copy the SEARCH lines exactly from the MT source.'
    i = scored[0]
    near = lines[max(0, i - 2): i + min(len(want), MAX_SEARCH_MISS_LINES) + 1]
    return 'The closest lines in the file are:\n' + '\n'.join(near)


SIGNATURE_OPEN = re.compile(r'(\b(?:outputs|methodSignature)\s*\{[ \t]*\r?\n?)')
PARAMETER_LINE = re.compile(r'^\s*parameter\s+\w', re.M)


def declare_values(source: str) -> str:
    """A model with parameters reads them as inputs. An `outputs { }` says so by itself; the older `methodSignature { }` needs the line `values configuration;`. parameter.add writes that line; a model that
    adds a parameter to a new, empty file forgets it, and every inputs.<name> is then unresolved (the chat's new-part runs, 2026-11-26)."""
    if every_parameter_is_an_input(source) or not PARAMETER_LINE.search(source):
        return source
    newline = '\r\n' if '\r\n' in source else '\n'
    return SIGNATURE_OPEN.sub(lambda m: m.group(1).rstrip('\r\n') + newline + '    values configuration;' + newline, source, count=1)


# ------------------------------------------------------------------ checking
def lint(root: Path, source: str) -> list[str]:
    """Problems a model can fix before anything is built: the structure contract, unknown classes and inputs, a length or angle with no
    unit, and required inputs left unbound (named, with the inputs the class has)."""
    from mtstudio.harness import mt_tools, tools  # noqa: F401  (registers mt.check)
    from mtstudio.harness.mtlib import library
    from mtstudio.studio.studio_commands import list_modules
    context = tools.ToolContext(root, allow=('read',))
    envelope = tools.call('mt.check', context, {'code': source, 'mode': 'file'})
    if not envelope.get('ok'):
        return [envelope.get('error') or 'The MT check failed.']
    problems = [row.get('message', str(row)) for row in (envelope.get('data') or {}).get('problems', []) if row.get('level') == 'error']
    if problems:
        return problems[:8]
    try:
        modules = list_modules(source)
    except ValueError as error:
        return [str(error)]
    lib = library(root)
    for module in modules:
        if module.get('suppressed') or not module.get('class'):
            continue
        item, _ = lib.resolve(module['class'])
        if item is None:
            continue
        inputs = {row['name']: row for row in item.inputs}
        for port, expression in module['bindings'].items():
            row = inputs.get(port)
            if row and row['type'] in LENGTH_TYPES and BARE_NUMBER.match(expression) and float(expression) != 0:
                unit = 'mm' if row['type'] == 'Length' else 'deg'
                problems.append(f"{module['name']}.{port} = {expression.strip()} has no unit: a {row['type']} needs one, for example {expression.strip()} {unit}.")
        missing = [name for name, row in inputs.items() if row['required'] and name not in module['bindings'] and row.get('unless') not in module['bindings']]
        if missing:
            listed = ', '.join(f"{name}: {inputs[name]['type']}" for name in missing)
            problems.append(f"{module['name']} ({item.name}) is missing the required input {listed}. It has the inputs: "
                            + ', '.join(f"{row['name']}{'' if row['required'] else '?'}" for row in item.inputs) + '.')
    return problems[:8]


BUILD_LINE = re.compile(r'\.mt:(\d+)\b')


def quote_build_error(message: str, source: str) -> str:
    """A build error names its line as File.mt:64: add that line's text, so the fix is made where the error is."""
    found = BUILD_LINE.search(message or '')
    rows = (source or '').replace('\r\n', '\n').split('\n')
    if not found or not 1 <= int(found.group(1)) <= len(rows):
        return message
    return f"{message}\n  line {found.group(1)}: {rows[int(found.group(1)) - 1].strip()}"


def measure(root: Path, source_path: str, source: str) -> dict:
    from mtstudio.harness import part_grade
    measured = part_grade.measure(root, source_path, source)
    if measured.get('builds'):
        measured['holes'] = len(measured.get('holes') or [])
    return measured


_BEFORE: dict = {}


def _measure_cached(root: Path, source_path: str, source: str) -> dict:
    key = (str(root), source_path, hash(source))
    if key not in _BEFORE:
        if len(_BEFORE) > 32:
            _BEFORE.clear()
        _BEFORE[key] = measure(root, source_path, source)
    return _BEFORE[key]


# ------------------------------------------------------------------ text change -> edit commands
def _outputs(source: str) -> dict:
    return {match.group(2): (match.group(1), match.group(3), match.group(4)) for match in OUTPUT_LINE.finditer(source)}


def _norm(expression: str) -> str:
    return re.sub(r'\s+', ' ', str(expression or '')).strip()


def _shape(source: str) -> dict:
    from mtstudio.studio.studio_commands import list_modules, list_parameters
    modules = {row['name']: (row['class'], {port: _norm(text) for port, text in row['bindings'].items()})
               for row in list_modules(source) if not row.get('suppressed')}
    parameters = {row['name']: (row['type'], _norm(row['default'])) for row in list_parameters(source)}
    return {'modules': modules, 'parameters': parameters, 'outputs': _outputs(source)}


def to_commands(root: Path, source_path: str, before: str, after: str) -> dict:
    """The edit script that takes `before` to `after`, replayed on `before` to see whether it gives the same model.
    {'script': [{command, params, summary}], 'replayable': bool, 'notes': [...]}"""
    from mtstudio.harness.draft import Draft
    try:
        old, new = _shape(before), _shape(after)
    except ValueError as error:
        return {'script': [], 'replayable': False, 'notes': [f'Could not read the change as commands: {error}']}
    script, notes = [], []
    for name, (kind, default) in new['parameters'].items():
        if name not in old['parameters']:
            script.append({'command': 'parameter.add', 'params': {'name': name, 'type': kind, 'default': default}})
        elif old['parameters'][name][1] != default:
            script.append({'command': 'parameter.edit', 'params': {'name': name, 'default': default}})
    order = list(new['modules'])
    for index, name in enumerate(order):
        kind, bindings = new['modules'][name]
        if name in old['modules'] and old['modules'][name][0] == kind:
            was = old['modules'][name][1]
            changed = {port: text for port, text in bindings.items() if was.get(port) != text}
            changed.update({port: None for port in was if port not in bindings})
            if changed:
                script.append({'command': 'module.edit', 'params': {'name': name, 'bindings': changed}})
            continue
        if name in old['modules']:
            script.append({'command': 'module.delete', 'params': {'name': name}})
        previous = next((order[i] for i in range(index - 1, -1, -1) if order[i] in old['modules'] or any(
            step['command'] == 'module.insert' and step['params']['name'] == order[i] for step in script)), None)
        params = {'class': kind, 'name': name, 'bindings': dict(bindings), 'separate': True}
        if previous:
            params['after'] = previous
        script.append({'command': 'module.insert', 'params': params})
    for name in [name for name in new['outputs'] if name not in old['outputs']]:
        kind, module, port = new['outputs'][name]
        script.append({'command': 'module.edit', 'params': {'name': module, 'expose': True}})
    for name in [name for name in old['outputs'] if name not in new['outputs']]:
        script.append({'command': 'output.remove', 'params': {'name': name}})
    for name in reversed([name for name in old['modules'] if name not in new['modules']]):
        script.append({'command': 'module.delete', 'params': {'name': name}})
    for name in old['parameters']:
        if name not in new['parameters']:
            script.append({'command': 'parameter.delete', 'params': {'name': name}})
    if not script:
        return {'script': [], 'replayable': before == after, 'notes': [] if before == after else ['Only comments, text or layout changed.']}
    failed = []
    try:
        draft = Draft(root, source_path, before)
    except Exception as error:   # noqa: BLE001  (a command that cannot run is a finding about the translation, not a failure of the proposal)
        return {'script': script, 'replayable': False, 'notes': [f'The commands could not be replayed: {error}']}
    for step in script:
        try:
            step['summary'] = draft.apply(step['command'], step['params']).get('summary', '')
        except Exception as error:   # noqa: BLE001
            failed.append({'command': step['command'], 'error': str(error)[:200]})
    if failed:
        notes += [f"{row['command']}: {row['error']}" for row in failed[:3]]
    try:
        same = _shape(draft.source)
        replayable = not failed and same['modules'] == new['modules'] and same['parameters'] == new['parameters'] \
            and set(same['outputs']) >= set(new['outputs'])
    except ValueError:
        replayable = False
    if not replayable and not failed:
        notes.append('Replaying the commands does not give exactly the proposed text (for example a parameter range or an output name), so the text itself is applied.')
    return {'script': script, 'replayable': replayable, 'notes': notes}


def describe(step: dict) -> str:
    """A step in the words of the app."""
    if step.get('summary'):
        return step['summary']
    command, params = step['command'], step['params']
    if command == 'parameter.add':
        return f"Add parameter {params['name']} = {params['default']}"
    if command == 'parameter.edit':
        return f"Set {params['name']} to {params['default']}"
    if command == 'parameter.delete':
        return f"Delete parameter {params['name']}"
    if command == 'module.insert':
        return f"Insert {params['class'].rsplit('.', 1)[-1]} as {params['name']}"
    if command == 'module.edit':
        if params.get('expose'):
            return f"Show {params['name']} as a model output"
        parts = [f"{port} = {value}" if value is not None else f"remove {port}" for port, value in (params.get('bindings') or {}).items()]
        return f"Change {params['name']}: " + '; '.join(parts)[:160]
    if command == 'module.delete':
        return f"Delete {params['name']}"
    if command == 'output.remove':
        return f"Remove output {params['name']}"
    return command


# ------------------------------------------------------------------ the proposal
def propose(root: Path, context: dict, answer: str, progress=None) -> dict | None:
    """The proposal an answer makes, checked; None when the answer proposes no change. progress(text), when given, hears each stage as it
    starts: building a whole part takes minutes, and the card showed one row, "Checking the change", the whole time (the human test, 2026-12-11)."""
    say = progress or (lambda text: None)
    change = find_change(answer)
    if change is None:
        return None
    root = Path(root)
    source_path, before = context['source_path'], context['source']
    first = strip_change(answer).split('\n')[0]
    summary = _title(re.split(r'(?<=[.!?])\s', first, maxsplit=1)[0] if first else '') or 'Proposed change'   # the card title: the first sentence
    after, problems = apply_change(before, change)
    result = {'ok': False, 'summary': summary, 'kind': change['kind'], 'source_path': source_path, 'base_hash': context.get('source_hash'),
              'problems': problems, 'stage': 'apply' if problems else ''}
    if after is None:
        return result
    if after == before:
        return {**result, 'problems': ['The change leaves the file as it is.'], 'stage': 'apply'}
    if change['kind'] == 'file':   # a whole file keeps the open file's class name: the file and its class are named alike
        own = re.match(r'\s*MT\s+([A-Za-z_]\w*)', after)   # the name the model chose: offered for "Save as new part"
        head = re.search(r'\bMT\s+([A-Za-z_]\w*)', before)
        result['suggested_name'] = own.group(1) if own and not (head and own.group(1) == head.group(1)) else ''   # not the open file's own name
        if head:
            after = re.sub(r'^(\s*MT\s+)[A-Za-z_]\w*', lambda m: m.group(1) + head.group(1), after, count=1)
    after = declare_values(after)
    say('Checking the MT and the class rules')
    problems = lint(root, after)
    if not problems:     # the class rules a step is checked by (docs/harness/19): only what the change brought in, not what was there
        from mtstudio.harness import class_schema
        had = set(class_schema.check_mt(before, root))
        problems = [problem for problem in class_schema.check_mt(after, root) if problem not in had]
    if problems:
        return {**result, 'problems': problems, 'stage': 'check', 'proposed_source': after}
    from mtstudio.harness import guards as rule_guards   # a person's rules for the project: the same check agent runs meet (harness/guards.py)
    say("Checking the project's rules")
    guarded = rule_guards.check_source(root, source_path, before, after)
    if rule_guards.failures(guarded):
        return {**result, 'problems': rule_guards.failures(guarded), 'stage': 'guard', 'proposed_source': after, 'guards': guarded}
    from mtstudio.harness import change_only
    from mtstudio.studio.chat import view_note
    only = view_note.allowed(context.get('marks'))   # "change only this": the same lock a build is held to
    if only:
        try:
            refused = change_only.Lock(root, source_path, before, only).refuse(after)
        except ValueError as error:
            refused = str(error)
        if refused:
            return {**result, 'problems': [f'{refused} {change_only.HINT}'], 'stage': 'guard', 'proposed_source': after}
    result['guards'] = guarded   # warnings only (rejected before): they travel with the proposal to the card
    say('Building and measuring the part')
    measured = measure(root, source_path, after)
    if not measured.get('builds'):
        return {**result, 'problems': ['It does not build: ' + quote_build_error(str(measured.get('error', ''))[:500], after)], 'stage': 'build',
                'proposed_source': after}
    if only:   # and every other body, before and after: what moved all the same is on the card
        say('Comparing the other parts')
        others = change_only.others_changed(root, source_path, before, after, only)
        if others:
            result['guards'] = [*guarded, change_only.guard(others, only)]
    say('Measuring the file as it was, and listing the steps')
    base = _measure_cached(root, source_path, before)
    commands = to_commands(root, source_path, before, after)
    diff = ''.join(difflib.unified_diff(before.replace('\r\n', '\n').splitlines(True), after.replace('\r\n', '\n').splitlines(True),
                                        'before', 'proposed', n=1))
    keep = ('volume_mm3', 'box_mm', 'bodies', 'holes')
    unasked = after_checks(context.get('request') or '', base if base.get('builds') else None, measured)
    if unasked and not context.get('_after_checked'):   # once: the model is told what the change did that the request did not ask for
        return {**result, 'problems': unasked, 'stage': 'after', 'proposed_source': after}
    return {**result, 'ok': True, 'stage': 'built', 'proposed_source': after, 'label': _title(summary, 80),
            'steps': [describe(step) for step in commands['script']], 'script': commands['script'], 'replayable': commands['replayable'],
            'notes': commands['notes'], 'diff': diff[:12_000],
            'before': {key: base.get(key) for key in keep} if base.get('builds') else None,
            'after': {key: measured.get(key) for key in keep},
            'warnings': unasked + [w for w in measured.get('warnings', []) if 'error' not in w.lower()][:3]}   # (unasked: said on the card when the fixes ran out)


# ---- checks after the change (docs/harness/19, from the helper's harness: 81 % to 95 % came from checks after the answer) ----------------
# What a request asks for, by its words, and what the built change did, by measure. The same for every request and every class.
ASKED = {'holes': re.compile(r'\b(holes?|drill|bore|tap(ped)?|countersink|counterbore)\b', re.I),
         'box': re.compile(r'\b(longer|shorter|wider|narrower|taller|thicker|thinner|bigger|smaller|size|length|width|height|thick(ness)?|depth|deeper|mm|cm|inch)\b', re.I),
         'bodies': re.compile(r'\b(bod(y|ies)|split|separate|piece|part|join|merge|union|combine|weld)\b', re.I),
         'volume': re.compile(r'\b(fillet|round|chamfer|bevel|cut|pocket|slot|shell|hollow|add|remove|rib|boss|extrude|thicken|material)\b', re.I)}


ADDS = re.compile(r'\b(add|another|second|third|more|extra|new)\b', re.I)
# a size asked for: the words, and factors or stated sizes ("twice as long", "x2", "by 20 mm", "50 %"); audit CS-010 found "twice as long"
# and "as wide" sent back as unasked size changes
SIZE = re.compile(r'\b(longer|shorter|wider|narrower|taller|higher|lower|deeper|shallower|thicker|thinner|bigger|smaller|larger|size|resize|'
                  r'long|short|wide|narrow|tall|high|deep|thick(ness)?|thin|length|width|height|depth|diameter|radius|'
                  r'scale|extend|lengthen|shorten|widen|stretch|trim|remove|delete|split|twice|double|triple|half|halve|times)\b'
                  r'|\b\d+(\.\d+)?\s*(x|×|times)\b|\b(x|×)\s*\d|%|\bby\s+\d+(\.\d+)?\s*(mm|cm|m|in|inch(es)?)\b', re.I)
BIG = re.compile(r'\b(shell|hollow|remove|delete|replace|split|scale|half|halve|double|twice|triple|times|resize|rebuild|redesign|pocket|'
                 r'thinner|lighter)\b|\b\d+(\.\d+)?\s*(x|×|times)\b|\b(x|×)\s*\d|%', re.I)


def _box(measured: dict) -> str:
    box = measured.get('box_mm') or []
    return ' x '.join(f'{value:g}' for value in box) if box else '?'


def _box_explains(request: str, before: dict, after: dict, v0: float, v1: float) -> bool:
    """A size change that was asked for, and the volume moved about as much as the bounding box did: what a size change does."""
    if not SIZE.search(request):
        return False
    a, b = before.get('box_mm') or [], after.get('box_mm') or []
    if len(a) != len(b) or not a:
        return False
    import math
    box0, box1 = math.prod(abs(v) for v in a), math.prod(abs(v) for v in b)
    if not box0 or not box1:
        return False
    ratio = (v1 / v0) / (box1 / box0)
    return 0.5 <= ratio <= 2.0


def after_checks(request: str, before: dict | None, after: dict) -> list[str]:
    """What the built change did against what the request asks: an asked-for thing that did not change, and a body count that changed
    unasked. Empty when it fits, or when there is no request or no before to compare with."""
    if not request or not before:
        return []
    asked = {key for key, words in ASKED.items() if words.search(request)}
    changed = {'holes': before.get('holes') != after.get('holes'),
               'box': [round(v, 3) for v in before.get('box_mm') or []] != [round(v, 3) for v in after.get('box_mm') or []],
               'bodies': before.get('bodies') != after.get('bodies'),
               'volume': abs((after.get('volume_mm3') or 0) - (before.get('volume_mm3') or 0)) > 1e-6 * max(1.0, before.get('volume_mm3') or 0)}
    out = []
    if 'holes' in asked and not changed['holes'] and not changed['volume']:
        out.append(f'The request is about holes, and the part still has {after.get("holes")} round holes and the same volume: the change did not make or change a hole.')
    if 'box' in asked and not changed['box'] and not changed['volume'] and not changed['holes']:
        out.append('The request asks for a size change, and the part is the same size and volume as before.')
    adds = bool(ADDS.search(request))
    if 'holes' in asked and adds and (after.get('holes') or 0) < (before.get('holes') or 0):
        out.append(f'The request adds a hole, and the part has fewer round holes than before ({before.get("holes")} -> {after.get("holes")}): '
                   f'a cut that works on the part as it was before an earlier cut loses that cut.')
    if changed['box'] and not SIZE.search(request):
        out.append(f'The size of the part changed ({_box(before)} -> {_box(after)} mm) and the request did not ask for a size change: is the output '
                   f'still the whole part?')
    v0, v1 = before.get('volume_mm3') or 0, after.get('volume_mm3') or 0
    if v0 and abs(v1 - v0) > 0.3 * v0 and not BIG.search(request) and not _box_explains(request, before, after, v0, v1):
        out.append(f'The volume went from {v0:.0f} to {v1:.0f} mm3 ({100 * (v1 - v0) / v0:+.0f} %): far more than the request asks for. '
                   f'Check which solid is the output and what each cut takes away.')
    if changed['bodies'] and 'bodies' not in asked:
        out.append(f'The part was {before.get("bodies")} bodies and is now {after.get("bodies")}: the request did not ask for that (a cut that splits '
                   f'the part, or a piece that does not touch it?).')
    if asked and not any(changed.values()):
        out.append('The change builds, but nothing measurable changed: volume, size, holes and bodies are all as before.')
    return out


def feedback(result: dict) -> str:
    """What the model is told when its change failed, so it can fix it."""
    stage = {'apply': 'could not be applied', 'check': 'does not pass the MT check', 'build': 'does not build',
             'after': 'builds, but does not do what was asked',
             'guard': 'changes something a person has protected in this project (the value is theirs to change, not yours: leave it as it is and '
                      'make the change another way, or say that it cannot be done without changing it)'}.get(result.get('stage'), 'failed')
    return ('Your proposed change ' + stage + ':\n- ' + '\n- '.join(result.get('problems') or ['unknown problem'])
            + '\nFix it and give the corrected change again (edit blocks against the ORIGINAL source shown above, or the whole file), with one sentence on what it does.')


def class_cards(root: Path, names=COMMON_CLASSES) -> str:
    """Short declarations of the classes a model most often needs to make or change a part."""
    from mtstudio.harness.mtlib import library
    lib, rows = library(root), []
    for name in names:
        item, _ = lib.resolve(name)
        if item is None:
            continue
        inputs = ', '.join(f"{row['name']}: {row['type']}" + (f" = {row['default']}" if row['default'] else '') + ('' if row['required'] else '?')
                           for row in item.inputs)
        rows.append(f"- {item.qualified_name}({inputs}) -> {', '.join(row['name'] + ': ' + row['type'] for row in item.outputs)}")
    return 'Common classes (inputs marked ? are optional):\n' + '\n'.join(rows)


READ_NOTE = 'Copy SEARCH text from these lines without the "N: " numbers.'
LOCATE_LINE = re.compile(r'^\s*(MT\s+\w|[A-Za-z]+(\s+[A-Za-z_]\w*)?\s*\{|parameter\s|output\s|value\s|module\s)')


def read_source(source: str, module: str = '', lines: str = '', limit: int = 120, *, users_of: str = '', inputs_of: str = '',
                component: str = '', root=None, source_path: str = '') -> dict:
    """Exact lines of the open source, numbered, so edit blocks can copy the real text of a file too long for the prompt:
      module: around a module (its declaration, every line that names it, and two lines either side);
      lines: a range "40-90";
      users_of: what uses a parameter, module or value (the statements that reference it, and its own declaration);
      inputs_of: what a module or value uses (its own statements and the declaration of every name they reference);
      component: read another file instead, read-only: a component of this assembly (its module name, its class, or a library path).
        With nothing else asked, a component gives its declarations (an index of the file) or, when short, its whole text.
      nothing: the open source from its first line, as far as the limit.
    """
    from mtstudio.language import mt_reference_index
    shown_path = ''
    if component:
        shown_path, source = component_source(root, source, source_path, component)
    rows = source.replace('\r\n', '\n').split('\n')
    extra = {}
    if users_of or inputs_of:
        asked = users_of or inputs_of
        try:
            index = mt_reference_index.ReferenceIndex(source)
        except ValueError as error:
            raise ValueError(f'The source cannot be indexed ({error}); read it by lines instead.') from None
        name = mt_reference_index.resolve_name(asked)
        if not index.kind_of(name):
            close = difflib.get_close_matches(name, sorted(index.defined), n=5, cutoff=0.6)
            raise ValueError(f"No parameter, module or value '{asked}' in {'that file' if component else 'the open source'}."
                             + (f" Close names: {', '.join(close)}." if close else ''))
        declared = index.declaration(name)
        if users_of:
            units, names = index.users_of(name)
            wanted = {declared - 1} if declared else set()
            extra = {'kind': index.kind_of(name), 'users': names}
        else:
            units, names = index.inputs_of(name)
            wanted = {index.declaration(used) - 1 for used in names if index.declaration(used)}
            extra = {'kind': index.kind_of(name), 'inputs': names}
        for unit in units:
            wanted.update(range(unit['first'] - 1, unit['last']))
        wanted = sorted(i for i in wanted if 0 <= i < len(rows))
    elif module:
        name = re.escape(module.strip().split('.')[-1])
        hits = [i for i, row in enumerate(rows) if re.search(rf'(\bmodule\s+[\w.<>]+\s+{name}\s*;)|(\b{name}\.\w+\s*=)|(\b{name}\.\w+\b)', row)]
        if not hits:
            raise ValueError(f"No module '{module}' in {'that file' if component else 'the open source'}. Module names are the second word of 'module <Class> <name>;'.")
        wanted = sorted({j for i in hits for j in range(max(0, i - 2), min(len(rows), i + 3))})
    elif lines:
        match = re.fullmatch(r'\s*(\d+)\s*-\s*(\d+)\s*', lines or '')
        if not match:
            raise ValueError('Give lines as "start-end" (1-based).')
        start, end = max(1, int(match.group(1))), min(len(rows), int(match.group(2)))
        wanted = list(range(start - 1, end))
    elif component:
        if len(rows) <= limit:
            wanted = list(range(len(rows)))
        else:   # an index of the part: its header, sections, parameters, outputs and module declarations, numbered
            wanted = [i for i, row in enumerate(rows) if LOCATE_LINE.match(row)]
            extra = {'index': True, 'note_index': 'Only the declarations are shown: read the lines you need with lines, module, users_of or inputs_of and the same component.'}
    else:   # nothing named: the file from its first line (it used to be refused, and the next call always asked for exactly this)
        wanted = list(range(len(rows)))
        if len(rows) > limit:
            extra = {'note_index': f'The first {limit} lines of {len(rows)}: read on with lines "{limit + 1}-{min(len(rows), 2 * limit)}", or name a module.'}
    shown, previous = [], None
    for i in wanted[:limit]:
        if previous is not None and i != previous + 1:
            shown.append('...')
        shown.append(f'{i + 1}: {rows[i]}')
        previous = i
    note = READ_NOTE
    if component:
        note = (f'{shown_path} is a component file, read-only here: a change to it is made in that file, not in the open one. '
                + extra.pop('note_index', ''))
    elif extra.get('note_index'):
        note = f"{note} {extra.pop('note_index')}"
    return {'lines': '\n'.join(shown), 'total_lines': len(rows), 'cut': len(wanted) > limit, 'note': note.strip(),
            **({'file': shown_path} if shown_path else {}), **extra}


def component_source(root, source: str, source_path: str, component: str) -> tuple[str, str]:
    """(library-relative path, text) of a component file an assembly uses, read-only. The component is named by its module (instance) name in
    the open source, its class (RoadBike.Parts.Made.Frame, or Frame when the open file's project has one), or its path in the library. Only a
    .mt file inside the library is read: an absolute path, `..` or a link that leaves it is refused."""
    from mtstudio.language.mt_source_document import read_source as read_file
    from mtstudio.studio.project_places import part_file
    if root is None:
        raise ValueError('Reading a component needs the library; it is not available here.')
    library_root = Path(root).resolve()
    text = (component or '').strip().strip('"\'')
    if not text:
        raise ValueError('Name the component: its module name in this assembly, its class, or its library path.')
    if '/' in text or '\\' in text or text.lower().endswith('.mt'):
        candidates = [text if text.lower().endswith('.mt') else text + '.mt']
    else:
        class_name = text
        found = re.search(rf'\bmodule\s+([\w.]+)(?:\s*<[^>]*>)?\s+{re.escape(text)}\s*;', source or '')
        if found:   # a module name of the open file: its class
            class_name = found.group(1)
        parts = class_name.split('.')
        here = Path(source_path or '').parent
        candidates = ['User Library/' + '/'.join(parts) + '.mt']
        if source_path:
            candidates += [*([part_file(library_root, Path(source_path).parts[1], parts[-1])] if source_path.startswith('User Library/') and len(Path(source_path).parts) > 2 else []), (here / (parts[-1] + '.mt')).as_posix()] if len(parts) == 1 else []
        candidates.append(class_name)   # the library's own resolver: Standard Library order prefixes, short names
    for candidate in candidates:
        relative = candidate
        if not candidate.lower().endswith('.mt'):
            from mtstudio.harness.mtlib import library
            item, choices = library(library_root).resolve(candidate)
            if item is None:
                if choices:
                    raise ValueError(f"'{component}' names several classes: {', '.join(row.qualified_name for row in choices[:5])}. Give the full name.")
                continue
            relative = item.source_path
        if Path(relative).is_absolute() or re.match(r'^[A-Za-z]:', relative):
            raise ValueError('Give a path inside the library (such as User Library/Project/Part.mt), not an absolute path.')
        try:
            file = (library_root / relative).resolve()
        except (OSError, ValueError):
            continue
        if library_root not in file.parents or file.suffix.lower() != '.mt':
            raise ValueError(f"'{component}' is outside the library: only .mt files of the project and the library can be read.")
        if file.is_file():
            return file.relative_to(library_root).as_posix(), read_file(file)
    raise ValueError(f"No component '{component}' found: give its module name in this assembly (the second word of 'module <Class> <name>;'), "
                     f'its class, or its path in the library.')


def find_class(root: Path, query: str, limit: int = 4) -> dict:
    """Classes for what the model wants to make, each with its inputs and one real use from the library."""
    from mtstudio.harness.mtlib import library
    lib = library(root)
    item, _ = lib.resolve(query) if re.match(r'^[A-Za-z_][\w.]*$', (query or '').strip()) else (None, [])
    if item:
        found = [item]
    else:   # the classes the step agent and the helper would pick for these words (one finder, docs/harness/19), then the library's own search
        from mtstudio.harness import class_finder
        named = class_finder.find(query or '', root, limit=limit) if class_finder.ready(root) else []
        found = [hit for hit in (lib.resolve(name)[0] for name in named) if hit]
        found += [row for row, _ in lib.search(query or '', limit=limit, scope='standard') if row.qualified_name not in {hit.qualified_name for hit in found}]
        if not class_finder.ready(root):
            class_finder.warm(root)
    if not found:
        raise ValueError(f"No class matches '{query}'. Try other words (box, hole, fillet, pattern, extrude, union).")
    rows = []
    for row in found[:limit]:
        usage = lib.usages(row.qualified_name, limit=1)
        rows.append({'class': row.qualified_name, 'summary': row.summary[:300],
                     'inputs': [f"{r['name']}: {r['type']}" + (f" = {r['default']}" if r['default'] else '') + ('' if r['required'] else ' (optional)') for r in row.inputs],
                     'outputs': [f"{r['name']}: {r['type']}" for r in row.outputs], 'example': usage[0]['snippet'] if usage else ''})
    return {'classes': rows}
