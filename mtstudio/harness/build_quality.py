"""How well a model is built: not whether it is the right part, but whether the next person can change it.

`review` reads the text and resizes the model on copies, and gives one card: a score out of 100 and the faults, worst first, each with the
steps it is in, why it matters and what to do. One reading, used in four places:

    model.quality                  the evaluator (draft_measure, /check, a requirement in the Brief)
    Review > Build quality         the panel (studio_checks.quality)
    round_text                     what an agent is told once, when it says it is done (design_agent._quality_round)
    run['quality']                 kept with every finished build, which quality_report.py reads across runs to say which skill or tool to mend

The score is a rule of thumb for putting the worst first: 25 off for a fault that breaks the model, 10 for one that makes it hard to change,
3 for small things. Nothing here changes the model.
"""
from __future__ import annotations

import re
import time

OFF = {'high': 25, 'medium': 10, 'low': 3}
UNIT_M = {'mm': 1e-3, 'cm': 1e-2, 'm': 1.0, 'in': 0.0254}
TYPED = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)\s*(mm|cm|m|in)\b')
NEAR = 0.02              # the small change that tells a lost reference from a size that runs out of room
SMALL = 0.010            # a typed 10 mm or less is equal to another by chance too often to say anything
MAKES = ('Geometry.Planes.', 'Geometry.Points.', 'Geometry.Sketches.', 'Geometry.Curves.', 'Geometry.Lines.', 'Geometry.Vectors.', 'Geometry.Profiles.',
         'Geometry.Solids.', 'Geometry.Surfaces.', 'Geometry.Operations.', 'Geometry.Boolean.')   # classes made to be read by a later step or shown
PICKS = re.compile(r'^(at|at[A-Z]\w*|axisAt|edgesAt|facesAt|fromAt|toAt)$')
LINE_COMMENT = re.compile(r'//[^\n]*|/\*.*?\*/', re.S)

# kind -> (level, what it is called, why it matters, what to do)
KINDS = {
    'no-build': ('high', 'It does not build', 'Nothing else can be judged until it does.', 'Mend the first step that fails (skill repair-a-model).'),
    'sketch-broken': ('high', 'A sketch does not solve or close', 'A step made from it fails, now or at the next change.', 'Close the outline, or take out the rule that fights another (skill sketching).'),
    'breaks': ('high', 'It breaks when a size changes', 'The next person who changes this size gets an error.', 'Tie what stands on a typed number to the parameter, or to an edge or a centre that moves with it, then resize again.'),
    'reshapes': ('medium', 'Its shape changes when a size changes', 'A small change of one size adds or loses faces, holes or bodies.', 'Find the hole or edge that stays behind at a typed number and place it from the parameter. Leave it if the change is meant.'),
    'limit': ('low', 'A size that runs out of room', 'It holds for a small change and not for 10 %: something else is in the way there.', 'Say it in the parameter\'s range (domain), or tie the size that is in the way to this one.'),
    'redrawn': ('low', 'Its small faces change when a size changes', 'A fillet, hole or pick that counts on one of them may lose it.', 'Look at the model at that size. Leave it if it looks right.'),
    'stays-behind': ('medium', 'Something stays behind when a size changes', 'The part was even on both sides and no longer is: a hole or a rib stands at a typed place.', 'Place it from the parameter: half the length, or a set distance from the end.'),
    'warnings': ('medium', 'It builds with warnings', 'A warning is a step that did not do what it says.', 'Read each warning and mend its step.'),
    'primitives': ('medium', 'Solids joined or cut as blocks', 'The outline cannot be edited as one sketch.', 'Sketch the outline once and extrude it; make holes with a hole feature.'),
    'copies': ('medium', 'The same step made by hand several times', 'One change has to be made in every copy.', 'Make one and mirror or pattern it.'),
    'no-parameters': ('medium', 'No size can be changed by name', 'Every change means finding the right number in the steps.', 'Put the few sizes that matter in the parameters section, and use inputs.<name>.'),
    'unused-parameter': ('medium', 'A parameter that drives nothing', 'Someone changes it and nothing happens.', 'Use it where its number is typed, or take it out.'),
    'used-up-output': ('medium', 'A step shown as a result though a later step uses it', 'It is drawn and weighed twice.', 'Take it out of the outputs.'),
    'mates': ('medium', 'A part is not held', 'Parts stay behind when the one they sit on moves.', 'Fix one base part and mate the others (skill assembly-mating).'),
    'left-over': ('low', 'A step nothing uses', 'It looks as if it matters, and it does not.', 'Remove it, or use it.'),
    'typed-again': ('low', 'A parameter\'s number typed again in a step', 'The step stays as it was when the parameter changes.', 'Write inputs.<name> there, if the two are the same size.'),
    'same-number': ('low', 'One number typed in several steps', 'All of them have to be found to change it.', 'Make it a parameter, if it is one size.'),
    'names': ('low', 'Steps named by number', 'The tree does not say what each step is for.', 'Name them after what they make: base, rib, mounting_holes.'),
}


def fault(kind: str, where=(), detail: str = '', fix: str = '') -> dict:
    level, title, why, do = KINDS[kind]
    return {'kind': kind, 'level': level, 'title': title, 'where': list(dict.fromkeys(str(name) for name in where)), 'detail': detail, 'why': why, 'fix': fix or do}


def key_of(row: dict) -> tuple:
    return row['kind'], tuple(sorted(row['where']))


def score(faults: list[dict]) -> int:
    return max(0, 100 - sum(OFF[row['level']] for row in faults))


def _metres(value) -> float | None:
    found = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*(mm|cm|m|in)\s*', str(value or ''))
    return float(found[1]) * UNIT_M[found[2]] if found else None


def _shown(metres: float) -> str:
    return f'{float(f"{metres * 1000:.6g}"):g} mm'


def _configuration(code: str) -> str:
    start = re.search(r'\b(?:parameters|configuration)\s*\{', code)
    if not start:
        return ''
    depth, at = 1, start.end()
    while at < len(code) and depth:
        depth += {'{': 1, '}': -1}.get(code[at], 0)
        at += 1
    return code[start.end():at - 1]


def _read_names(code: str) -> set:
    """Every module name something reads: `name.port` that is not the target of an assignment."""
    return {found[1] for found in re.finditer(r'(?<![\w.])(\w+)\.\w+(?:\[[^\]]*\])?(?!\s*=[^=])(?![\w.\[])', re.sub(r'(?<![\w.])(?:steps|algorithm)\.', '', code))}


def _named_by_number(name: str, cls: str) -> bool:
    found = re.fullmatch(r'([A-Za-z_]+?)_?\d+', name)
    if not found:
        return False
    stem, last = found[1].replace('_', '').lower(), cls.rsplit('.', 1)[-1].lower()
    return len(stem) < 3 or stem in last or last in stem or stem in ('module', 'step', 'feature', 'body', 'part', 'solid')


def from_text(root, source_path: str, text: str, parameters: list[dict]) -> list[dict]:
    """The faults the text alone shows. No build, so it takes a moment."""
    from mtstudio.harness import model_lints
    from mtstudio.harness.evaluators import NotApplicable
    try:
        elements, bindings = model_lints._graph(root, source_path, text)
    except NotApplicable as error:
        return [fault('no-build', detail=str(error))]
    modules, inputs = model_lints._modules_and_inputs(elements, bindings)
    code, faults = LINE_COMMENT.sub('', text), []
    config = _configuration(code)
    # the tree
    tree = model_lints.tree_style(elements, bindings, text)
    for row in tree['built'] + tree['cut_with'] + tree['bends']:
        faults.append(fault('primitives', [row['item']], row['detail']))
    for row in tree['copies']:
        faults.append(fault('copies', row['item'].split(', '), row['detail']))
    if not parameters and tree['features'] >= 4:
        faults.append(fault('no-parameters', detail=f'{tree["features"]} steps and no parameter.'))
    used_up = model_lints.consumed_outputs(elements, bindings)
    if used_up:
        faults.append(fault('used-up-output', [row['module'] for row in used_up], '; '.join(f'{row["output"]} is used by {row["consumer"]}' for row in used_up[:4])))
    # the sketches
    for sketch in model_lints.sketches_of(elements, bindings):
        state = model_lints.solve_sketch(sketch)
        if state['known'] and not state['solved']:
            faults.append(fault('sketch-broken', [sketch['name']], str(state['message'] or '; '.join(state['failed']) or 'it does not solve')[:200]))
        elif state['known'] and not state['closed'] and sketch['needs_closed']:
            faults.append(fault('sketch-broken', [sketch['name']], 'the outline is open, and a later step needs it closed'))
    # what nothing reads
    read = _read_names(code)
    idle = [name for name, cls in modules.items() if cls.startswith(MAKES) and name not in read]
    if idle:
        faults.append(fault('left-over', idle, ', '.join(f'{name} ({modules[name].rsplit(".", 1)[-1]})' for name in idle[:6])))
    unread = [row['name'] for row in parameters if not re.search(rf'\b(?:inputs|parameters|configuration)\.{re.escape(row["name"])}\b', code)
              and len(re.findall(rf'(?<![\w.]){re.escape(row["name"])}\b', config)) < 2]
    if unread:
        faults.append(fault('unused-parameter', unread))
    # numbers
    sizes = {}
    for row in parameters:
        value = _metres(row.get('default'))
        if value and value > SMALL + 1e-9 and row['name'] not in unread:
            sizes.setdefault(round(value, 7), row['name'])
    places: dict = {}
    for name, ports in inputs.items():
        for port, rhs in ports.items():
            for found in TYPED.finditer(rhs):
                value = round(float(found[1]) * UNIT_M[found[2]], 7)
                if value > SMALL + 1e-9:
                    places.setdefault(value, {}).setdefault(name, port)
    again = {value: where for value, where in places.items() if value in sizes}
    if again:      # one row for all of them: equal numbers are often chance, so it asks rather than tells
        faults.append(fault('typed-again', [name for where in again.values() for name in where], '; '.join(f'{_shown(value)} in {", ".join(where)} is also {sizes[value]}' for value, where in list(again.items())[:4])))
    for value, where in places.items():
        if value not in again and len(where) >= 3:
            faults.append(fault('same-number', where, f'{_shown(value)} stands in {len(where)} steps.'))
    # names
    steps = {name: cls for name, cls in modules.items() if not cls.startswith(model_lints.HELPERS)}
    numbered = [name for name, cls in steps.items() if _named_by_number(name, cls)]
    if len(numbered) >= 3 and len(numbered) * 2 >= len(steps):
        faults.append(fault('names', numbered, f'{len(numbered)} of {len(steps)} steps.'))
    return faults


def typed_picks(root, source_path: str, text: str) -> list[str]:
    """Steps that pick a face or an edge at a point whose numbers are typed: the usual reason a resize loses them."""
    from mtstudio.harness import model_lints
    _, inputs = model_lints._modules_and_inputs(*model_lints._graph(root, source_path, text))
    return [name for name, ports in inputs.items() if any(PICKS.match(port) and re.search(r'\d', rhs) and 'inputs.' not in rhs for port, rhs in ports.items())]


def _resizable(parameters: list[dict]) -> list[dict]:
    from mtstudio.harness.flex import nearby
    return [row for row in parameters if row.get('type') not in ('String', 'Boolean') and nearby(row.get('default'), row.get('type', ''))]


def _uneven(base: dict, now: dict, resized: bool = True) -> list[str]:
    """The axes the model was even along and is not any more: those it grew or shrank along (`resized`), or those it did not."""
    was, then = base.get('lean'), now.get('lean')
    if not was or not then:
        return []
    return [axis for i, axis in enumerate('xyz') if abs(was[i]) < 2e-5 and abs(then[i]) > 2e-4 
            and (abs((now.get(f'size_{axis}') or 0) - (base.get(f'size_{axis}') or 0)) > 1e-3) == resized]


def resize(draft, names: list[str], *, until: float, stop=None) -> tuple[list[dict], list[str], list[str]]:
    """(faults, resized, not tried): each parameter 10 % down and up on copies, until the clock runs out."""
    from mtstudio.harness import flex
    rows = {row['name']: row for row in draft.parameters}
    base, faults, done = flex.measure(draft.context()), [], []
    placed, behind, took = set(), [], 0.0
    for name in names:
        if (done and time.monotonic() + took > until) or (stop is not None and stop()):      # one is always tried; the next only when there is time for it
            break
        started = time.monotonic()
        found = flex.flex(draft, name, base=base)
        took = time.monotonic() - started
        done.append(name)
        tries = [item for item in found['tries'] if not item.get('limit')]      # a value its own range leaves out is a limit, not a fault
        broken = [item for item in tries if item.get('refused') or not item.get('builds')]
        whole = rows[name].get('type') == 'Integer'
        lost = [item for item in tries if item not in broken and not whole and (item.get('bodies') != base.get('bodies') or item.get('holes') != base.get('holes') or 'warnings' in item['note'])]
        other = [item for item in tries if item not in broken and item not in lost and not item['holds'] and not whole]      # a count is there to change the shape
        say = lambda items: '; '.join(f'at {item["value"]}: {str(item.get("refused") or item.get("note"))[:170]}' for item in items)
        if broken or lost:      # a lost reference fails at any change; two features that meet fail only further out
            near = [] if whole else [item for item in flex.flex(draft, name, step=NEAR, base=base)['tries'] if not item.get('limit')]
            if near and all(not item.get('refused') and item.get('builds') and item.get('bodies') == base.get('bodies') and item.get('holes') == base.get('holes') for item in near):
                faults.append(fault('limit', [name], say(broken + lost)))
            else:
                faults.append(fault('breaks' if broken else 'reshapes', [name], say(broken or lost)))
        elif other:
            faults.append(fault('redrawn', [name], say(other)))
        placed |= {axis for item in tries if item not in broken + lost for axis in _uneven(base, item, False)}      # a size of its own says where something is
        left = [(item, axis) for item in tries if item not in broken + lost for axis in _uneven(base, item)]
        if left:
            behind.append((name, left[0][0]['value'], {axis for _, axis in left}))
    for name, value, axes in behind:      # measured from one end by a named size is a choice, not a slip
        if axes - placed:
            faults.append(fault('stays-behind', [name], f'at {value} it is no longer even along {" and ".join(sorted(axes - placed))}'))
    return faults, done, [name for name in names if name not in done]


def review(root, source_path: str, source: str, *, seconds: float = 60.0, resized: bool = True, base: str | None = None, stop=None) -> dict:
    """The card of one model text: {'score', 'faults' (worst first), 'resized', 'not_tried', 'seconds', 'builds'}.
    With `base` (the text before the work) a fault that was there already is marked `old` and left out of the score."""
    from mtstudio.harness import evaluators, flex
    from mtstudio.harness.draft import Draft
    began = time.monotonic()
    draft = Draft(root, source_path, source)
    parameters = draft.parameters
    faults, done, left = from_text(root, source_path, source, parameters), [], []
    context = draft.context()
    state = flex.measure(context)
    until = time.monotonic() + max(float(seconds), 0.0)      # the first build is not counted: what is left is for trying sizes
    solids, said = _built(context)
    if not solids and not said:      # a document, a calculation, a plan of points: there is no body to judge
        faults = [row for row in faults if row['kind'] != 'no-parameters']
    elif not state['builds'] and not any(row['kind'] == 'no-build' for row in faults):
        faults.append(fault('no-build', detail=str(said or state.get('error') or 'No solid came out of it.')[:300]))
    if state['builds']:
        said = [str(text) for text in context.built()[1] if 'they are its paths' not in str(text)]      # that one only tells what a skeleton sketch is
        if said:
            faults.append(fault('warnings', detail='; '.join(said[:3])[:300]))
        try:
            for row in evaluators.run('assembly.mates', context):
                if row['quantity'] == 'mate_issues' and row['value']:
                    faults.append(fault('mates', [item['item'] for item in row.get('findings') or []], str(row.get('note') or '')[:240]))
        except Exception:   # noqa: BLE001  (a part has no mates to read)
            pass
        if resized:
            names = [row['name'] for row in _resizable(parameters) if not any(f['kind'] == 'unused-parameter' and row['name'] in f['where'] for f in faults)]
            found, done, left = resize(draft, names, until=until, stop=stop)
            picks = typed_picks(root, source_path, source) if found else []
            for row in found:
                if picks:
                    row['fix'] += ' These steps find their face at a typed point: ' + ', '.join(picks[:4]) + '.'
            faults += found
    if base is not None and base.strip() != source.strip():
        _mark_old(root, source_path, base, faults, until=until, stop=stop)
    faults.sort(key=lambda row: -OFF[row['level']])
    return {'score': score([row for row in faults if not row.get('old')]), 'builds': state['builds'], 'faults': faults, 'resized': done, 'not_tried': left,
            'seconds': round(time.monotonic() - began, 1)}


def _built(context) -> tuple[int, str]:
    """(how many bodies, what the build complained of): a model that asks for none and complains of nothing is not broken."""
    try:
        meshes, warnings = context.built()
    except Exception as error:   # noqa: BLE001  (a model that does not build is a result, not a crash)
        return 0, f'{type(error).__name__}: {error}'
    return len(meshes), '; '.join(str(text) for text in warnings)


def _mark_old(root, source_path: str, base: str, faults: list[dict], *, until: float, stop=None) -> None:
    from mtstudio.harness.draft import Draft
    try:
        draft = Draft(root, source_path, base)
        before = {key_of(row) for row in from_text(root, source_path, base, draft.parameters)}
        had = {row['name'] for row in draft.parameters}
        again = [row['where'][0] for row in faults if row['kind'] in ('breaks', 'reshapes', 'stays-behind', 'limit', 'redrawn') and row['where'][0] in had]
        if again:
            before |= {key_of(row) for row in resize(draft, again, until=until + 15, stop=stop)[0]}
    except ValueError:      # the text before did not read: everything in this one is new
        return
    for row in faults:
        if key_of(row) in before:
            row['old'] = True


def new_faults(card: dict | None, levels=('high', 'medium', 'low')) -> list[dict]:
    return [row for row in (card or {}).get('faults') or [] if not row.get('old') and row['level'] in levels]


def line(row: dict) -> str:
    where = f' ({", ".join(row["where"][:6])}{" and more" if len(row["where"]) > 6 else ""})' if row['where'] else ''
    return f'{row["title"]}{where}.' + (f' {row["detail"].rstrip(".")}.' if row['detail'] else '') + f' {row["fix"]}'


SAY_AGAIN = ('Then reply with your summary again, of the part and its sizes as it is now. The person has not seen this list: leave out what you '
             'mended, and end with one line on what you left as it is and why.')
HAND_IN_AGAIN = 'Then hand it in again; a second hand-in goes through as it is.'


def round_text(card: dict, ending: str = SAY_AGAIN) -> str:
    """What the agent is told, once, when it says it is done; '' when there is nothing worth a round."""
    rows = new_faults(card, ('high', 'medium'))
    if not rows:
        return ''
    small = new_faults(card, ('low',))
    return ('Before you finish: LOOM looked at how the model is built, not at what it is. These would make it hard to change later, worst first:\n'
            + '\n'.join(f'{number}. {line(row)}' for number, row in enumerate(rows[:6], 1))
            + ('\nSmaller, while you are there:\n' + '\n'.join(f'- {line(row)}' for row in small[:4]) if small else '')
            + '\nMend what is wrong without changing the part: its size and volume stay as they are. Leave what is meant to be so. ' + ending)


SKIP_RESIZE = 3          # fewer edits than this on a model that was there: the steps are read, the sizes are not tried
ROUND_SECONDS = 45.0     # the longest one look may spend resizing


def of_draft(draft, *, edits: int, created: bool, seconds: float = ROUND_SECONDS, stop=None) -> dict | None:
    """The card of an agent's draft against the text it started from, or None where it says nothing (a drawing, a document, nothing
    changed). A check that fails itself must never cost the agent its work."""
    if getattr(draft, 'kind', 'model') != 'model' or not draft.script:
        return None
    try:
        return review(draft.root, draft.source_path, draft.source, seconds=seconds, resized=created or edits >= SKIP_RESIZE, base=draft.base, stop=stop)
    except Exception:   # noqa: BLE001
        return None


def finished(card: dict | None, told: list[dict] | None) -> dict | None:
    """What the run keeps: the card at the end, and of the faults the agent was told about, which are gone and which stayed."""
    if card is None:
        return None
    left = {key_of(row) for row in card['faults']}
    return {**brief_card(card), 'told': [{'kind': row['kind'], 'where': row['where'][:8], 'mended': key_of(row) not in left} for row in told or []]}


def brief_card(card: dict) -> dict:
    """What a run keeps of a card: the faults without their long words (quality_report.py has those by kind)."""
    return {'score': card['score'], 'seconds': card['seconds'], 'resized': card['resized'], 'not_tried': card['not_tried'],
            'faults': [{'kind': row['kind'], 'level': row['level'], 'title': row['title'], 'where': row['where'][:8], 'detail': row['detail'][:240], 'fix': row['fix'][:300], **({'old': True} if row.get('old') else {})}
                       for row in card['faults'][:20]]}


def _evaluate(context, seconds, resize):
    from pathlib import Path
    from mtstudio.harness.evaluators import finding, measurement, symbol_at
    text = context.source if context.source is not None else (Path(context.root) / context.source_path).read_text(encoding='utf-8-sig')
    card = review(context.root, context.source_path, text, seconds=float(seconds), resized=bool(resize))
    rows = card['faults']
    note = f'Resized: {", ".join(card["resized"]) or "nothing"}.' + (f' Out of time before: {", ".join(card["not_tried"])}.' if card['not_tried'] else '')
    return [measurement('score', card['score'], 'count', note='Out of 100: 25 off for a fault that breaks the model, 10 for one that makes it hard to change, 3 for small things.'),
            measurement('faults', len(rows), 'count', note=note, findings=[finding(', '.join(row['where'][:4]) or row['title'], line(row), *[symbol_at(f'geometry.{name}') for name in row['where'][:3]]) for row in rows]),
            measurement('serious_faults', sum(1 for row in rows if row['level'] == 'high'), 'count'),
            measurement('sizes_that_break_it', sum(1 for row in rows if row['kind'] == 'breaks'), 'count'),
            measurement('sizes_not_tried', len(card['not_tried']), 'count')]


def register_evaluator() -> None:
    from mtstudio.harness.evaluators import Evaluator, Output, register
    register(Evaluator('model.quality', 'Build quality', 'How well the model is built: every driving size moved 10 % either way on a copy, and the steps read for typed numbers, '
                       'left-overs, hand-made copies, blocks joined or cut, unheld parts and names that say nothing. A score out of 100 and the faults, worst first.',
                       (Output('score', 'count', 'number', 'Build quality out of 100'), Output('faults', 'count', 'number', 'Faults in how it is built'),
                        Output('serious_faults', 'count', 'number', 'Faults that break the model'), Output('sizes_that_break_it', 'count', 'number', 'Sizes that stop it building when they change'),
                        Output('sizes_not_tried', 'count', 'number', 'Sizes there was no time to try')),
                       _evaluate, args={'seconds': {'type': 'number', 'default': 60, 'description': 'The longest it may spend resizing'}, 'resize': {'type': 'bool', 'default': True, 'description': 'Also resize the model'}},
                       requires=('model', 'solids'), fidelity=1, cost={'seconds': 30.0, 'money': 0.0}))


register_evaluator()
