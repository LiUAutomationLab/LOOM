"""How well a model is built: not whether it is the right part, but whether the next person can change it.

`review` reads the text and resizes the model on copies, and gives one card: a score out of 100 and the faults, worst first, each with the
steps it is in, why it matters and what to do. One reading, used in four places:

    model.quality                  the evaluator (draft_measure, /check, a requirement in the Brief)
    Review > Model check         the panel (studio_checks.quality)
    round_text                     what an agent is told once, when it says it is done (design_agent._quality_round)
    run['quality']                 kept with every finished build, which quality_report.py reads across runs to say which skill or tool to mend

The score is a rule of thumb for putting the worst first: 25 off for a fault that breaks the model, 10 for one that makes it hard to change,
3 for small things. Nothing here changes the model.
"""
from __future__ import annotations

import re
import time

from mtstudio.studio.project_places import is_part_class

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
    'mates': ('medium', 'A part is not held', 'Parts stay behind when the one they sit on moves.', 'Attach each one to the part it sits on (Assemble > Mate; an agent: assembly_attach), and fix one base part.'),
    'overlap': ('high', 'Parts run into each other', 'Two parts cannot be in the same place, so it cannot be put together.', 'Move one of them, make it shorter, or cut room for it in the other. If it is meant, as in a press fit, '
                'a person accepts it in Analysis > Check > Interference. An agent looks again with draft_measure(evaluator="geometry.interference").'),
    'bearing': ('high', 'A part that turns has nothing to turn on', 'It has a place in the model and would fall out of the real thing.', 'Give it a shaft in a hole, with a little play, and a second support where it needs one.'),
    'mesh': ('high', 'Gears that do not fit each other', 'They jam, or slip past each other.', 'Work out the centre distance from the teeth, the module and the profile shifts (Geometry.Hardware.GearPair does), and move one.'),
    'swing': ('high', 'A part that turns hits another', 'It cannot make a whole turn.', 'Move one of them, or make it shorter. If it never turns that far, say so.'),
    'uneven-grid': ('low', 'A grid whose cells are not the same size', 'Equal slots that cross make cells, and a person expects them equal.',
                    'Put the slots where the cells come out equal (for n cells across a span s with slots w wide: centres (s + w) / n apart), or say why they differ.'),
    'half-used-parameter': ('medium', 'A parameter that sets a size in some sections and not the others',
                            'Change it and only those sections follow: the shape comes out lumpy.',
                            'Write the size in the other sections from the parameter too (inputs.corner - 2 mm), or give them a parameter of their own.'),
    'summed-number': ('medium', 'A height typed as a sum of another height and a parameter',
                      'Change the parameter and this step stays where it was: a gap or an overlap.',
                      'Measure it from the other step instead (its plane, offset by inputs.<name>), so the two stay together.'),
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
    slots = []
    for sketch in model_lints.sketches_of(elements, bindings):
        state = model_lints.solve_sketch(sketch)
        slots += _slots(sketch, state)
        if state['known'] and not state['solved']:
            faults.append(fault('sketch-broken', [sketch['name']], str(state['message'] or '; '.join(state['failed']) or 'it does not solve')[:200]))
        elif state['known'] and not state['closed'] and sketch['needs_closed']:
            faults.append(fault('sketch-broken', [sketch['name']], 'the outline is open, and a later step needs it closed'))
    uneven = _uneven_grid(slots)
    if uneven:
        faults.append(fault('uneven-grid', [row[0] for row in uneven], '; '.join(row[1] for row in uneven[:2])))
    for where, detail in _half_used(inputs):
        faults.append(fault('half-used-parameter', where, detail))
    for where, detail in _summed(modules, inputs, parameters):
        faults.append(fault('summed-number', where, detail))
    # what nothing reads
    from mtstudio.harness import product_tools
    read = _read_names(code) | {row['name'] for row in (product_tools.load(root, source_path) or {}).get('places') or []}      # a planned product's places: the parts stand on their formulas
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
            for found in TYPED.finditer(_not_held(rhs) if port == 'entities' else rhs):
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
    numbered = [name for name, cls in steps.items() if _named_by_number(name, cls) and not is_part_class(cls)]      # wheel_1 and wheel_2 of one part file are its copies
    if len(numbered) >= 3 and len(numbered) * 2 >= len(steps):
        faults.append(fault('names', numbered, f'{len(numbered)} of {len(steps)} steps.'))
    return faults


def _listed(rhs) -> list[str]:
    """The items of a written list: `["a b", "c"]` or `[x = inputs.a, 20 mm]`."""
    text = str(rhs or '').strip()
    if text.startswith('[') and '"' in text:
        return re.findall(r'"((?:[^"\\]|\\.)*)"', text)
    return [part.strip() for part in text.strip('[]').split(',') if part.strip()]


def _word_kind(word: str, named: dict, dimensions: list[str]):
    """('param', name) for a size that follows a parameter, ('typed', metres) for a written length, else None."""
    text = named.get(word) or (dimensions[int(word[1:])] if re.fullmatch(r'#\d+', word) and int(word[1:]) < len(dimensions) else None)
    if text is not None:
        found = re.search(r'\b(?:inputs|parameters)\.(\w+)', text)
        if found:
            return 'param', found[1]
        word = text
    typed = TYPED.fullmatch(str(word).strip())
    return ('typed', round(float(typed[1]) * UNIT_M[typed[2]], 7)) if typed else None


def _slot_name(words: list[str], at: int) -> str:
    if words[at - 1] == 'round':
        return f'the corner of {words[1]}'
    if words[0] == 'rectangle' and 'centre' in words[:3]:
        return f'the {"width" if at == words.index("centre") + 2 else "depth"} of {words[1]}'
    if words[0] == 'circle':
        return f'the size of circle {words[1]}'
    return f'size {at} of {words[1]}'


def _half_used(inputs: dict) -> list[tuple]:
    """Sections lofted together where one size follows a parameter in some and is typed in others: NewModel9's corner_r set 4 of 13
    sections and the other 9 had 18, 16, 14, 12 mm typed, so changing it made a lumpy body (NewModel9 review, 2026-12-22)."""
    found = []
    for loft, ports in inputs.items():
        listed = ports.get('profiles') or ports.get('sections') or ''
        sketches = [name for name in re.findall(r'(\w+)\.profile\b', str(listed)) if name in inputs]
        if len(sketches) < 3:
            continue
        seats: dict = {}
        for index, sketch in enumerate(sketches):
            ports_of = inputs[sketch]
            named = dict(row.split('=', 1) for row in _listed(ports_of.get('sizes')) if '=' in row)
            named = {key.strip(): value.strip() for key, value in named.items()}
            dimensions = _listed(ports_of.get('dimensions'))
            for text in _listed(ports_of.get('entities')):
                words = text.split()
                if len(words) < 3 or words[0] == 'point':
                    continue
                for at in range(2, len(words)):
                    kind = _word_kind(words[at], named, dimensions)
                    if kind:
                        seats.setdefault((words[0], words[1], at), {'name': _slot_name(words, at), 'rows': []})['rows'].append((index + 1, sketch, *kind))
        for seat in seats.values():
            params = sorted({row[3] for row in seat['rows'] if row[2] == 'param'})
            typed = [row for row in seat['rows'] if row[2] == 'typed']
            if params and typed and len(seat['rows']) >= 3:
                set_by = [row[0] for row in seat['rows'] if row[2] == 'param']
                found.append(([row[1] for row in typed], f'{seat["name"]} in {loft}: {", ".join(params)} sets it in section{"s" if len(set_by) > 1 else ""} '
                               f'{", ".join(map(str, set_by))}; sections {", ".join(str(row[0]) for row in typed)} have '
                               f'{", ".join(dict.fromkeys(_shown(row[3]) for row in typed))} typed'))
    return found[:4]


def _summed(modules: dict, inputs: dict, parameters: list[dict]) -> list[tuple]:
    """A height typed where it is the top of a feature: the sketch's height plus the parameter the feature is extruded by. NewModel9's
    well_plane at 134 mm was the top of the collar (collar_plane 104 mm + collar_h 30 mm), so changing collar_h left the pen well
    where it was (NewModel9 review, 2026-12-22). Only a feature's own top counts: two heights and a parameter add up by chance often."""
    def typed(text):
        found = TYPED.fullmatch(str(text or '').strip())
        return round(float(found[1]) * UNIT_M[found[2]], 7) if found else None

    def height(name, depth=0):
        """(base plane, metres) of a plane module or sketch whose height is typed; None otherwise."""
        cls, ports = modules.get(name, ''), inputs.get(name) or {}
        own = typed(ports.get('distance')) if cls.endswith('OffsetPlane') else (typed(ports.get('offset')) or 0.0) if cls.endswith('.Sketch') else None
        if own is None or depth > 4:
            return None
        under = str(ports.get('plane') or '').strip().split('.')[0]
        below = height(under, depth + 1) if under in modules and not modules[under].endswith('StandardPlane') else None
        return (below[0], below[1] + own) if below else (under, own)

    sizes = {row['name']: _metres(row.get('default')) for row in parameters}
    tops = []
    for name, ports in inputs.items():
        rise = re.fullmatch(r'(?:inputs|parameters)\.(\w+)', str(ports.get('distance') or '').strip())
        start = str(ports.get('plane') or '').strip().split('.')[0]
        if rise and sizes.get(rise[1]) and start in modules and not modules.get(name, '').endswith('OffsetPlane'):
            at = height(start)
            if at:
                tops.append((name, start, rise[1], at[0], at[1], at[1] + sizes[rise[1]]))
    found = []
    for name, ports in inputs.items():
        if not modules.get(name, '').endswith(('OffsetPlane', '.Sketch')):
            continue
        at = height(name)
        mine = typed(ports.get('distance') if modules[name].endswith('OffsetPlane') else ports.get('offset'))
        if not at or mine is None:
            continue
        top = next((row for row in tops if row[3] == at[0] and abs(row[5] - at[1]) < 1e-7 and row[1] != name), None)
        if top:
            found.append(([name], f'{name} at {_shown(at[1])} is the top of {top[0]}: {top[1]} ({_shown(top[4])}) + {top[2]} ({_shown(top[5] - top[4])})'))
    return found[:4]


def _slots(sketch: dict, state: dict) -> list[tuple]:
    """The long thin rectangles of a solved sketch: (sketch, across axis 0 or 1, centre across, width, start along, end along), in mm."""
    points, found = state.get('points') or {}, []
    for text in sketch.get('entities') or []:
        words = str(text).split()
        if words[:1] != ['rectangle'] or len(words) < 2:
            continue
        corners = [points.get(f'{words[1]}.p{n}') for n in range(1, 5)]
        if not all(corners):
            continue
        lo = [min(c[i] for c in corners) * 1000 for i in (0, 1)]
        hi = [max(c[i] for c in corners) * 1000 for i in (0, 1)]
        size = [hi[i] - lo[i] for i in (0, 1)]
        if min(size) <= 0 or max(size) < 4 * min(size):
            continue
        across = 0 if size[0] < size[1] else 1
        found.append((sketch['name'], across, (lo[across] + hi[across]) / 2, size[across], lo[1 - across], hi[1 - across]))
    return found


def _uneven_grid(slots: list[tuple]) -> list[tuple]:
    """Equal slots in both directions that cross over the same span make a grid: (where, what) for each direction whose cells differ. Only a
    real grid is judged: equal slots one way only are often meant to be uneven. The tic-tac-toe board's grooves at 25 mm left cells of 47, 44
    and 47 mm, and nothing said so (2026-12-22)."""
    out = []
    for across in (0, 1):
        rows = [row for row in slots if row[1] == across]
        crossing = [row for row in slots if row[1] != across]
        for width in {round(row[3], 3) for row in rows}:
            group = sorted((row for row in rows if round(row[3], 3) == width), key=lambda row: row[2])
            if len(group) < 2:
                continue
            start, end = group[0][4], group[0][5]
            if any(abs(row[4] - start) > 0.01 or abs(row[5] - end) > 0.01 for row in group):
                continue
            if not any(abs(row[4] - start) < 0.01 and abs(row[5] - end) < 0.01 for row in crossing):      # the cross slots run over the same span
                continue
            edges = [start] + [value for row in group for value in (row[2] - width / 2, row[2] + width / 2)] + [end]
            cells = [edges[i + 1] - edges[i] for i in range(0, len(edges), 2)]
            if max(cells) - min(cells) > max(0.5, 0.02 * max(cells)):
                axis = 'xy'[across]
                out.append((group[0][0], f'the cells across {axis} are {", ".join(f"{cell:.4g}" for cell in cells)} mm between {", ".join(dict.fromkeys(row[0] for row in group))}\'s slots'))
    return out


def _not_held(entities: str) -> str:
    """The statements of a sketch without the points and circles a dimension holds: what is written there is only where they were first drawn, and every sketch
    the part tools made was told its numbers were typed again (a mouse, 2026-12-17)."""
    held = {name for pair in re.findall(r'"dim (?:dx|dy|distance) (\w+) (\w+) ', entities) for name in pair if name != 'O'} \
        | set(re.findall(r'"dim (?:radius|diameter) (\w+) ', entities))      # `dim dx p2 O #0` holds p2 as well: told it was typed again, the agent wrote 20 mm where the part has 25 (tic-tac-toe, 2026-12-22)
    return re.sub(r'"(?:point|circle) (\w+) [^"]*"', lambda found: '""' if found[1] in held else found[0], entities)


def typed_picks(root, source_path: str, text: str) -> list[str]:
    """Steps that pick a face or an edge at a point whose numbers are typed: the usual reason a resize loses them."""
    from mtstudio.harness import model_lints
    _, inputs = model_lints._modules_and_inputs(*model_lints._graph(root, source_path, text))
    return [name for name, ports in inputs.items() if any(PICKS.match(port) and re.search(r'\d', rhs) and not re.search(r'\b(?:inputs|parameters)\.', rhs) for port, rhs in ports.items())]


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


def resize_in_parts(root, source_path: str, names: list[str], *, until: float, stop=None) -> tuple[list[dict], list[str]]:
    """The sizes of a planned product there was no time to try on the whole assembly, each tried in the files of the parts that need it: a part builds in a
    second or two where its assembly takes twenty. -> (faults, the sizes tried in every part that needs them). A size no part needs is not tried here."""
    from mtstudio.harness import product_tools
    from mtstudio.harness.draft import Draft
    from mtstudio.harness.outside_agent import project_of
    plan, faults, tried = product_tools.load(root, source_path), [], []
    if not plan or not project_of(source_path):
        return [], []
    for name in names:
        users = [row['name'] for row in plan['parts'] if name in row.get('needs', ()) and row['name'] in (plan.get('built') or {})]
        whole = bool(users)
        for part in users:
            if time.monotonic() > until or (stop is not None and stop()):
                whole = False
                break
            try:
                draft = Draft(root, product_tools._path(root, project_of(source_path), part))
                if name not in {row['name'] for row in _resizable(draft.parameters)}:
                    continue
                found, done, _ = resize(draft, [name], until=until, stop=stop)
            except Exception:   # noqa: BLE001  (a part that cannot be read is not a fault of the size)
                whole = False
                continue
            for row in found:
                row['detail'] = f'In {part}: {row["detail"]}'[:400]
            faults += found
        if whole:
            tried.append(name)
    return faults, tried


def review(root, source_path: str, source: str, *, seconds: float = 60.0, resized: bool = True, base: str | None = None, stop=None) -> dict:
    """The card of one model text: {'score', 'faults' (worst first), 'resized', 'not_tried', 'seconds', 'builds'}.
    With `base` (the text before the work) a fault that was there already is marked `old` and left out of the score. `overlaps`: how far the search for
    parts that run into each other got (part_overlaps.of), or None with fewer than two parts near each other."""
    from mtstudio.harness import evaluators, file_kind, flex, part_overlaps
    from mtstudio.harness.draft import Draft
    began = time.monotonic()
    draft = Draft(root, source_path, source)
    parameters = draft.parameters
    faults, done, left, overlaps, in_parts, unturned, held = from_text(root, source_path, source, parameters), [], [], None, [], [], {}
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
            for row in evaluators.run('assembly.mates', context) if file_kind.role_of(source) != 'Part' else ():      # a part cut from a form holds that form: nothing in it is mated
                if row['quantity'] == 'mate_issues' and row['value']:
                    rows = row.get('findings') or []      # each in its own words: the note only counts them and points at them (the user, 2026-12-17)
                    said = list(dict.fromkeys(re.sub(rf"^{re.escape(item['item'])} is ", 'Each is ' if len(rows) > 1 else 'It is ', str(item.get('detail') or '').strip()) for item in rows if item.get('detail')))
                    more = f'; and {len(said) - 2} more like it' if len(said) > 2 else ''
                    faults.append(fault('mates', [item['item'] for item in rows], ('; '.join(said[:2]) + more)[:400] or str(row.get('note') or '')[:240]))
        except Exception:   # noqa: BLE001  (a part has no mates to read)
            pass
        overlaps = part_overlaps.of(context, seconds=min(part_overlaps.SECONDS, max(float(seconds), 0.0) / 2), used_up=_used_up(root, source_path, source))      # at most half the time: the sizes are tried in the rest
        if overlaps and overlaps['pairs']:
            faults.append(_overlap(overlaps['pairs']))
        joined, unturned = _joins(root, source_path, source, context, base)
        faults += joined
        held = _held(root, source_path, source, context, base)
        if resized:
            names = [row['name'] for row in _resizable(parameters) if not any(f['kind'] == 'unused-parameter' and row['name'] in f['where'] for f in faults)]
            found, done, left = resize(draft, names, until=until, stop=stop)
            picks = typed_picks(root, source_path, source) if found else []
            for row in found:
                if picks:
                    row['fix'] += ' These steps find their face at a typed point: ' + ', '.join(picks[:4]) + '.'
            faults += found
            if left:      # a product of many parts: one size on the whole assembly took the 40 s, and nine were never tried (the pen, 2026-12-17)
                more, in_parts = resize_in_parts(root, source_path, left, until=time.monotonic() + max(10.0, float(seconds) / 2), stop=stop)
                faults += more
                left = [name for name in left if name not in in_parts]
    if base is not None and base.strip() != source.strip():
        _mark_old(root, source_path, base, faults, until=until, stop=stop)
    faults.sort(key=lambda row: -OFF[row['level']])
    return {'score': score([row for row in faults if not row.get('old')]), 'builds': state['builds'], 'faults': faults, 'resized': done, 'not_tried': left, 'resized_in_parts': in_parts,
            **({'no_way_in': held} if held else {}),      # told, not a fault: a seal stretches, a spring bar is pressed in
            **({'unturned': unturned[:12]} if unturned else {}),      # what turns and was not taken all the way round past these, for want of time
            'overlaps': {key: value for key, value in overlaps.items() if key != 'pairs'} if overlaps else None,
            'seconds': round(time.monotonic() - began, 1)}


def _joins(root, source_path: str, source: str, context, base: str | None) -> tuple[list[dict], list[str]]:
    """What the plan of a product says of its joins and the shapes do not do (join_checks.py), one fault for each kind. Those that were in `base` are old."""
    from mtstudio.harness import evaluators, join_checks
    try:
        found = join_checks.for_draft(root, source_path, source, context)
        if not found['faults']:
            return [], found['unseen']
        was = set()
        if base and base.strip() != source.strip():
            was = {(row['kind'], tuple(row['where'])) for row in join_checks.for_draft(root, source_path, base, evaluators.Context(root, source_path, source=base))['faults']}
    except Exception:   # noqa: BLE001  (a check that fails must not cost the card)
        return [], []
    out = []
    for old in (False, True):
        for kind in ('bearing', 'mesh', 'swing'):
            rows = [row for row in found['faults'] if row['kind'] == kind and ((kind, tuple(row['where'])) in was) is old]
            if rows:
                more = f'. And {len(rows) - 8} more' if len(rows) > 8 else ''
                out.append({**fault(kind, [name for row in rows for name in row['where'][:1]], '. '.join(row['detail'] for row in rows[:8]) + more), **({'old': True} if old else {})})
    return out, found['unseen']


def _held(root, source_path: str, source: str, context, base: str | None) -> dict:
    """The parts of a planned product that no straight way puts in place, past those of `base`."""
    from mtstudio.harness import evaluators, join_checks
    try:
        found = join_checks.order_for(root, source_path, source, context)
        if found and base and base.strip() != source.strip():
            was = join_checks.order_for(root, source_path, base, evaluators.Context(root, source_path, source=base))
            found = {name: held for name, held in found.items() if name not in was}
        return found
    except Exception:   # noqa: BLE001  (a check that fails must not cost the card)
        return {}


def _used_up(root, source_path: str, source: str) -> list[tuple]:
    from mtstudio.harness import model_lints
    return [(row['module'], row['consumer']) for row in model_lints.consumed_outputs(*model_lints._graph(root, source_path, source))]


def _overlap(pairs: list[dict], note: str = '') -> dict:
    """One fault for all pairs: one part in the wrong place runs into several. `pairs` tells the old ones from the new."""
    from mtstudio.harness import part_overlaps
    return {**fault('overlap', [step for row in pairs for step in row['steps']], part_overlaps.told(pairs) + note), 'pairs': pairs}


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
        _split_overlaps(root, source_path, base, faults, seconds=max(until - time.monotonic(), 5.0))
    except ValueError:      # the text before did not read: everything in this one is new
        return
    for row in faults:
        if key_of(row) in before:
            row['old'] = True


def _split_overlaps(root, source_path: str, base: str, faults: list[dict], *, seconds: float) -> None:
    """The pairs that ran into each other before the work get a row of their own, marked old."""
    from mtstudio.harness import part_overlaps
    row = next((row for row in faults if row['kind'] == 'overlap'), None)
    if row is None:
        return
    old, seen = part_overlaps.before(root, source_path, base, row['pairs'], seconds=min(seconds, part_overlaps.SECONDS))
    new = [pair for pair in row['pairs'] if pair not in old]
    faults.remove(row)
    if new:
        faults.append(_overlap(new, '' if seen else '. There was no time to see whether that was so before'))
    if old:
        faults.append({**_overlap(old), 'old': True})


def _still(row: dict, card: dict) -> bool:
    """Whether a fault told before is still there: of parts that run into each other, any of the pairs, and all of them when the last look did not get to the end."""
    faults = card['faults']
    if row.get('pairs'):
        if not card['builds'] or overlaps_said(card):
            return True
        left = {tuple(pair['key']) for other in faults if other['kind'] == 'overlap' for pair in other.get('pairs') or []}
        return any(tuple(pair['key']) in left for pair in row['pairs'])
    return key_of(row) in {key_of(other) for other in faults}


def overlaps_said(card: dict | None) -> str:
    """What the card could not say about parts that run into each other, or '' when it looked at every pair."""
    found = (card or {}).get('overlaps') or {}
    if found.get('state') == 'unchecked':
        return f'Whether parts run into each other was not checked: {found["why"]}.'
    if found.get('state') == 'partly':
        return f'Only {found["checked"]} of {found["of"]} pairs of parts were checked for running into each other: {found["why"]}.'
    return ''


def new_faults(card: dict | None, levels=('high', 'medium', 'low')) -> list[dict]:
    return [row for row in (card or {}).get('faults') or [] if not row.get('old') and row['level'] in levels]


def line(row: dict) -> str:
    where = f' ({", ".join(row["where"][:6])}{" and more" if len(row["where"]) > 6 else ""})' if row['where'] else ''
    return f'{row["title"]}{where}.' + (f' {row["detail"].rstrip(".")}.' if row['detail'] else '') + f' {row["fix"]}'


SAY_AGAIN = ('Then reply with your summary again, of the part and its sizes as it is now. The person has not seen this list: leave out what you '
             'mended. If you did not mend one of these, end with one line naming it and why; if you mended them all, add nothing. "Left as it is: '
             'the sizes are unchanged, only how they are referenced" told a person who asked for a board about references (2026-12-22).')
HAND_IN_AGAIN = 'Then hand it in again; a second hand-in goes through as it is.'


def round_text(card: dict, ending: str = SAY_AGAIN) -> str:
    """What the agent is told, once, when it says it is done; '' when there is nothing worth a round."""
    rows = new_faults(card, ('high', 'medium'))
    small, unseen = new_faults(card, ('low',)), overlaps_said(card)
    if card.get('unturned'):
        unseen = ' '.join([text for text in (unseen, f'Not turned all the way round, for want of time: {", ".join(card["unturned"][:4])}.') if text])
    way = ''
    if card.get('no_way_in'):
        from mtstudio.harness import assembly_order
        way = 'Can it be put together? ' + assembly_order.held_text({'stuck': card['no_way_in']}) + ' draft_measure(evaluator="assembly.order") gives the whole order.'
    if not rows and way and not unseen:
        return f'Before you finish: {way} ' + ending
    if not rows and unseen:   # nothing else wrong, but interference was not (fully) checked: say so, never a silent clean card (HB-014)
        return (f'Before you finish: {unseen} Look with draft_measure(evaluator="geometry.interference"), and mend parts that run into each other '
                'without changing their sizes. ' + ending)
    if not rows:
        return ''
    clash = any(row['kind'] == 'overlap' for row in rows)
    return (f'{way}\n' if way else '') + ('Before you finish: LOOM looked at how the model is built, not at what it is. These would make it hard to change later, worst first:\n'
            + '\n'.join(f'{number}. {line(row)}' for number, row in enumerate(rows[:6], 1))
            + ('\nSmaller, while you are there:\n' + '\n'.join(f'- {line(row)}' for row in small[:4]) if small else '')
            + (f'\n{unseen} Look with draft_measure(evaluator="geometry.interference").' if unseen else '')
            + '\nMend what is wrong without changing the part: its size and volume stay as they are'
            + (', except where parts run into each other: there one has to move or make room' if clash else '') + '. Leave what is meant to be so. '
            # a finished mouse was worked on for 9 minutes more, 25 % of its build, so that one screw post follows its width to the last tenth (2026-12-17)
            'Two tries for each is enough: if it still does not hold, leave it as it was, go on, and name it in your summary. ' + ending)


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
    return {**brief_card(card), 'told': [{'kind': row['kind'], 'where': row['where'][:8], 'mended': not _still(row, card)} for row in told or []]}


def brief_card(card: dict) -> dict:
    """What a run keeps of a card: the faults without their long words (quality_report.py has those by kind)."""
    return {'score': card['score'], 'seconds': card['seconds'], 'resized': card['resized'], 'not_tried': card['not_tried'], 'resized_in_parts': card.get('resized_in_parts') or [], 'overlaps': card.get('overlaps'),
            'faults': [{'kind': row['kind'], 'level': row['level'], 'title': row['title'], 'where': row['where'][:8], 'detail': row['detail'][:240], 'fix': row['fix'][:300], **({'old': True} if row.get('old') else {})}
                       for row in card['faults'][:20]]}


def _evaluate(context, seconds, resize):
    from pathlib import Path
    from mtstudio.harness.evaluators import finding, measurement, symbol_at
    text = context.source if context.source is not None else (Path(context.root) / context.source_path).read_text(encoding='utf-8-sig')
    card = review(context.root, context.source_path, text, seconds=float(seconds), resized=bool(resize))
    rows = card['faults']
    note = (f'Resized: {", ".join(card["resized"]) or "nothing"}.' + (f' Tried in the part files only: {", ".join(card["resized_in_parts"])}.' if card.get('resized_in_parts') else '')
            + (f' Out of time before: {", ".join(card["not_tried"])}.' if card['not_tried'] else '')) + (f' {overlaps_said(card)}' if overlaps_said(card) else '')
    return [measurement('score', card['score'], 'count', note='Out of 100: 25 off for a fault that breaks the model, 10 for one that makes it hard to change, 3 for small things.'),
            measurement('faults', len(rows), 'count', note=note, findings=[finding(', '.join(row['where'][:4]) or row['title'], line(row), *[symbol_at(f'geometry.{name}') for name in row['where'][:3]]) for row in rows]),
            measurement('serious_faults', sum(1 for row in rows if row['level'] == 'high'), 'count'),
            measurement('sizes_that_break_it', sum(1 for row in rows if row['kind'] == 'breaks'), 'count'),
            measurement('sizes_not_tried', len(card['not_tried']), 'count')]


def register_evaluator() -> None:
    from mtstudio.harness.evaluators import Evaluator, Output, register
    register(Evaluator('model.quality', 'Build quality', 'How well the model is built: every driving size moved 10 % either way on a copy, and the steps read for typed numbers, '
                       'left-overs, hand-made copies, blocks joined or cut, unheld parts, parts that run into each other and names that say nothing. A score out of 100 and the faults, worst first.',
                       (Output('score', 'count', 'number', 'Build quality out of 100'), Output('faults', 'count', 'number', 'Faults in how it is built'),
                        Output('serious_faults', 'count', 'number', 'Faults that break the model'), Output('sizes_that_break_it', 'count', 'number', 'Sizes that stop it building when they change'),
                        Output('sizes_not_tried', 'count', 'number', 'Sizes there was no time to try')),
                       _evaluate, args={'seconds': {'type': 'number', 'default': 60, 'description': 'The longest it may spend resizing'}, 'resize': {'type': 'bool', 'default': True, 'description': 'Also resize the model'}},
                       requires=('model', 'solids'), fidelity=1, cost={'seconds': 30.0, 'money': 0.0}))


register_evaluator()
