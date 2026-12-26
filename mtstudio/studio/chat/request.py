"""Stages 1 and 2 of the pipeline (docs/harness/23) in the chat: the request record and the product tree, before any part is planned.

A "make me a ..." message first goes through `request_record.understand` (what is asked for: part, assembly, document, change or
question; the subject; the sizes, stated or guessed) and, when something is to be made, `product_tree.propose` (the nodes, new or from
the library only when the person named one). Ambiguity goes to the person as questions with choices before anything is built
(questions first, decided by the user 2026-12-05). The request card shows them; its answers come back as a chat message

    Answers to your questions:
    - [0] Is the base plate 6 mm? → 8
    - [1] Start from which? → new

and are put into the record and the tree by code (`answer`), never by the model: only the person's choice marks a size `answered`.

When nothing is left to ask, `next` says where the turn goes: `part` to the part spec and plan card (studio_chat_guided), `assembly`
and `document` to the tree card (their building is stages 3 to 6, not wired yet), `change` and `question` back to the normal chat.

    run(client, root, question, history, chat_context)   the card's result: {'record', 'tree', 'questions', 'next', 'request', ...}
    previous_request(history)                             the last card still waiting for answers, if any
    spec_request(result)                                  the words the part spec is written from: the request plus the settled sizes
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

ANSWER_LINE = re.compile(r'^\s*-\s*\[(\d+)\][^\n]*?→\s*(.+?)\s*$', re.M)
SKILL = 'understand_request'
# a message that asks something new rather than answering the open card ("how heavy is it?", "never mind, explain the legs"):
# it is read on its own, not added to the card's request ("how about 600 mm?" still answers it)
NEW_QUESTION = re.compile(r'^\s*(what|why|how(?!\s+about)|which|where|when|who|whose|is|are|does|do|did|can you (explain|tell|show)|explain|describe|'
                          r'never ?mind|forget (it|that)|cancel|stop)\b', re.I)


class TextClient:
    """`answer(messages, schema)` over a model that only returns text (a cloud model, a scripted test model): the schema goes in the
    prompt instead of the Ollama `format` field, and the checks read whatever JSON comes back."""
    model = 'chat'

    def __init__(self, ask):
        self.ask = ask

    def answer(self, messages, schema=None, variant=0):
        if schema:
            messages = [*messages[:-1], {**messages[-1], 'content': messages[-1]['content'] + '\n\nAnswer with one JSON object that matches this schema:\n'
                                         + json.dumps(schema, ensure_ascii=False)}]
        return {'content': self.ask(messages)}


def record_context(chat_context: dict) -> dict:
    """What the record checks read, from the chat's context: the open model, what is selected, the names that exist now."""
    path = str(chat_context.get('source_path') or '')
    selected = [str(name) for name in (chat_context.get('selected_symbols') or [])] or \
        ([str(chat_context['selected_symbol'])] if chat_context.get('selected_symbol') else [])
    return {'open_model': Path(path).stem if path.endswith('.mt') else '', 'selection': selected[:8], 'references': selected[:20], 'attachments': []}


def _previous_plan_title(history: list) -> str:
    from mtstudio.studio.chat import guided as studio_chat_guided
    plan = studio_chat_guided.previous_plan(history)
    return (plan or {}).get('title') or ''


def previous_request(history: list) -> dict | None:
    """The request card of the last turn, when it still has questions open."""
    for turn in reversed(history[-1:]):
        for item in reversed(turn.get('observations') or []):
            if item.get('skill') == SKILL and (item.get('result') or {}).get('questions'):
                return item['result']
    return None


def parse_answers(text: str) -> dict[int, str]:
    return {int(index): choice.strip() for index, choice in ANSWER_LINE.findall(text or '') if choice.strip()}


def _card_questions(record: dict, tree: dict | None) -> list[dict]:
    """The questions the card shows, record first, each with where its answer goes."""
    rows = [{**question, 'stage': 'record', 'at': at} for at, question in enumerate(record.get('questions') or [])]
    rows += [{**question, 'other': '', 'stage': 'tree', 'at': at} for at, question in enumerate((tree or {}).get('questions') or [])]
    return rows


def _answer_tree(tree: dict, answers: dict[int, str]) -> dict:
    """A source question answered: the node starts from that library part, or is new."""
    tree = json.loads(json.dumps(tree))
    left = []
    for at, question in enumerate(tree.get('questions') or []):
        choice = answers.get(at)
        if choice is None or choice not in question['options']:
            left.append(question)
            continue
        if question['topic'] == 'deliverable':   # one part or an assembly: "one part" keeps the top node alone, as a part
            if choice == 'one part':
                root = next(node for node in tree['nodes'] if node['id'] == question['about'])
                root['kind'] = 'part'
                tree['nodes'] = [node for node in tree['nodes'] if node is root or (node['kind'] == 'document' and node['parent'] == root['id'])]
            continue
        for node in tree['nodes']:
            if node['id'] == question['about']:
                node['source'], node['library'] = ('new', '') if choice == 'new' else ('library', choice)
    tree['questions'] = left
    return tree


def _next(record: dict, tree: dict | None) -> str:
    wants = record.get('deliverables') or []
    if 'assembly' in wants or (tree and any(node['kind'] == 'assembly' and not node['parent'] for node in tree['nodes'])):
        return 'assembly'
    if 'part' in wants:
        return 'part'
    if 'document' in wants:
        return 'document'
    return 'change' if 'change' in wants else 'question'


def run(client, root, question: str, history: list, chat_context: dict, emit=lambda event: None) -> dict:
    """One turn of stages 1 and 2: a new request understood, or the answers to the last card put in. Questions left → the card asks."""
    started, context = time.monotonic(), record_context(chat_context)
    made = previous_assembly(history)   # what the conversation just made counts as open: "make the plate thicker" is a change to it
    if made and not context['open_model']:
        context['open_model'] = made['assembly'].get('name') or 'the assembly'
    elif not context['open_model'] and _previous_plan_title(history):
        context['open_model'] = _previous_plan_title(history)
    from mtstudio.harness import product_tree, request_record
    previous = previous_request(history)
    answers = parse_answers(question) if previous else {}
    if previous and not answers and NEW_QUESTION.search(question or ''):
        previous = None   # the card was left: this message is its own request (audit 2026-12-07, finding 2)
    if previous and answers:
        request = previous['request']
        by_stage = {'record': {}, 'tree': {}, 'interfaces': {}, 'solve': {}, 'change': {}}
        for index, row in enumerate(previous['questions']):
            if index in answers:
                by_stage[row['stage']][row['at']] = answers[index]
        if by_stage['change'] and previous.get('change') and previous_assembly([{'observations': [{'skill': SKILL, 'result': previous}]}]):
            # the answers to a stage-7 question ("Which piece changes size?"): put into the change that asked, applied and solved again;
            # they used to fall through and re-place the old assembly with a reply that it was placed (audit CS-015)
            return {**answer_change(root, previous, by_stage['change'], chat_context), 'seconds': round(time.monotonic() - started, 1)}
        record = request_record.answer(previous['record'], by_stage['record'])
        tree = _answer_tree(previous['tree'], by_stage['tree']) if previous.get('tree') else None
        joins = previous.get('interfaces')
        if joins and (by_stage['interfaces'] or by_stage['solve']):
            from mtstudio.harness import interfaces
            if by_stage['interfaces']:
                joins = interfaces.answer(joins, by_stage['interfaces'])
            if by_stage['solve']:   # "what does it stand on?" after the solve: the same as an attach question
                asked = [{'kind': 'attach', 'about': row['about'], 'options': row['options']} for row in previous['questions'] if row['stage'] == 'solve']
                joins = interfaces.answer({**joins, 'questions': asked}, {at: choice for at, choice in by_stage['solve'].items()})
        if tree is None and not record['questions']:
            emit({'type': 'status', 'text': 'Splitting it into parts'})
            tree = product_tree.propose(client, root, record, context)
    else:   # a new request, or a typed reply to the card: read again with what the person added
        request = f"{previous['request']}\nThe person adds: {question}" if previous else question
        emit({'type': 'status', 'text': 'Reading the request'})
        record = request_record.understand(client, request, context)
        tree, joins = None, None
        if not record['questions']:
            emit({'type': 'status', 'text': 'Splitting it into parts'})
            tree = product_tree.propose(client, root, record, context)
    questions = _card_questions(record, tree)
    step = '' if questions else _next(record, tree)
    assembly = None
    if step == 'assembly':
        if joins is None:   # stage 3: how the pieces meet, asked before anything is placed
            from mtstudio.harness import interfaces
            emit({'type': 'status', 'text': 'Working out how the pieces meet'})
            joins = interfaces.propose(client, record, tree)
        questions = [{**question, 'stage': 'interfaces', 'at': at} for at, question in enumerate(joins['questions'])]
        if not questions:
            emit({'type': 'status', 'text': 'Placing the pieces'})
            assembly = assemble(root, record, tree, joins, chat_context)
            questions = [{'topic': 'reference', 'about': row['about'], 'words': row['words'], 'options': row['options'], 'other': '',
                          'stage': 'solve', 'at': at} for at, row in enumerate((assembly or {}).get('questions') or [])]
        step = '' if questions else step
    return {'request': request, 'record': record, 'tree': tree, 'interfaces': joins, 'assembly': assembly, 'questions': questions,
            'next': step, 'seconds': round(time.monotonic() - started, 1)}


def class_path(root, qualified: str) -> Path | None:
    """The file of a User Library class ("Pen.Parts.Made.Cap" is User Library/Pen/Parts/Made/Cap.mt)."""
    path = Path(root) / 'User Library' / Path(*qualified.split('.')).with_suffix('.mt')
    return path if path.is_file() else None


LENGTH_INPUT = re.compile(r'parameter\s+Length\s+(\w+)[^;]*?default\s+(-?[\d.]+)\s*(mm|cm|m)\b')
SIZE_WORDS = {'sizex': 0, 'sizey': 1, 'sizez': 2, 'width': 0, 'depth': 1, 'height': 2, 'thickness': 2, 'thick': 2}


def _class_box(root, qualified: str) -> tuple[list | None, str, str, dict]:
    """A library class built alone: its box in mm, its first Solid output, why not when it cannot be used, and the inputs that set
    its size along x, y or z (a Length input named like the size whose default is the built size there)."""
    from mtstudio.harness.part_grade import _box, _output_shapes
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    path = class_path(root, qualified)
    if path is None:
        return None, '', 'no such class in the User Library', {}
    text = path.read_text(encoding='utf-8-sig')
    output = next(iter(re.findall(r'output\s+Solid\s+(\w+)', text)), '')
    if not output:
        return None, '', 'it has no single Solid output to place', {}
    result = evaluate_library_workspace(root, {'source_path': path.resolve().relative_to(Path(root).resolve()).as_posix(), 'source': text})
    shapes = _output_shapes(result)
    if not shapes:
        return None, output, 'it did not build', {}
    box = [round(value * 1000, 4) for value in _box(shapes)]
    params = {}
    for name, value, unit in LENGTH_INPUT.findall(text):
        axis = SIZE_WORDS.get(name.lower())
        mm = float(value) * {'mm': 1, 'cm': 10, 'm': 1000}[unit]
        if axis is not None and 'xyz'[axis] not in params and abs((box[axis + 3] - box[axis]) - mm) < 1e-3:
            params['xyz'[axis]] = name
    return box, output, '', params


def assemble(root, record: dict, tree: dict, joins: dict, chat_context: dict) -> dict:
    """Stage 5 when every piece can be placed now: library pieces are built alone to know their size, then the interfaces are solved,
    the holes, bolts and welds made, and the assembly's MT written and built. A new piece is not built here (stage 4: the step agent,
    one part at a time); the card says which."""
    from mtstudio.harness import assembly_stage
    found = joins['pieces']
    if not found:   # nothing to place (a one-part plan asked as "the assembly"): writing it gave an assembly with no output, a parse error (pen, 2026-12-09)
        return {'built': False, 'waiting': [], 'problems': ['no pieces to place yet: say which parts the assembly has, or build the part'], 'questions': []}
    named = {node['id']: node['name'] for node in tree.get('nodes') or []}
    waiting = [named.get(piece['node'], piece['name']) for piece in found if piece['source'] not in ('library', 'variant') or not piece['library']]
    if waiting:
        return {'built': False, 'waiting': sorted(set(waiting)), 'questions': []}
    parts, problems = {}, []
    for piece in found:
        if piece['node'] in parts:
            continue
        box, output, why, params = _class_box(root, piece['library'])
        if box is None:
            problems.append(f"{piece['library']}: {why}")
            continue
        parts[piece['node']] = {'class': piece['library'], 'output': output, 'box': box, 'params': params}
    if problems:
        return {'built': False, 'waiting': [], 'problems': problems, 'questions': []}
    solved = assembly_stage.solve(found, joins['interfaces'], parts)
    if solved['questions']:
        return {'built': False, 'waiting': [], 'questions': solved['questions'], 'plan': None}
    return _finish(root, {'pieces': found, 'interfaces': joins['interfaces'], 'parts': parts, 'solved': solved}, record.get('subject') or 'assembly', chat_context)


def _finish(root, plan: dict, subject: str, chat_context: dict) -> dict:
    """Write the plan's MT, build it in a scratch file and check it; the source goes to the card, nothing is saved."""
    import uuid
    from mtstudio.harness import assembly_stage
    made = assembly_stage.features(plan['solved'], plan['interfaces'])
    name = ''.join(word.capitalize() for word in re.findall(r'[A-Za-z]+', subject)[:4]) or 'Assembly'
    source = assembly_stage.write(name, plan['pieces'], plan['parts'], plan['solved'], made, summary=f'{subject}: placed by its interfaces')
    scratch = f'User Library/_StepBuild/{name}_{uuid.uuid4().hex[:8]}.mt'
    target = Path(root) / scratch
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.write_text(source, encoding='utf-8', newline='\n')
        checked = assembly_stage.check(root, scratch, source, plan['solved'])
    finally:
        target.unlink(missing_ok=True)
        from mtstudio.studio.studio_library import clear_scratch
        clear_scratch(target.parent)
    return {'built': True, 'name': name, 'source': source, 'check': checked, 'plan': plan, 'questions': [],
            'holes': len(made['holes']), 'bolts': [f"{row['size']} x {row['length']:g}" for row in made['bolts']], 'welds': len(made['welds']),
            'issues': plan['solved']['issues']}


# ------------------------------------------------------------------ stage 4 from the chat: the new parts of an assembly
FIT_CLEARANCE_MM = 0.2   # a slide joint: the bore is this much larger than what slides in it


def new_parts(result: dict) -> list[dict]:
    """The tree's new part nodes an assembly waits for, in the order they can be built: the node of the first piece first (it stays
    where it is), then each in the order its first piece appears. [{'node', 'name', 'pieces': [piece ids]}]"""
    joins, nodes = result.get('interfaces') or {}, {node['id']: node for node in (result.get('tree') or {}).get('nodes') or []}
    out = {}
    for piece in joins.get('pieces') or []:
        node = nodes.get(piece['node']) or {}
        if piece['source'] in ('library', 'variant') and piece.get('library') or node.get('kind', 'part') != 'part':
            continue
        out.setdefault(piece['node'], {'node': piece['node'], 'name': node.get('name') or piece['name'], 'pieces': []})['pieces'].append(piece['id'])
    return list(out.values())


def _meets(row: dict, names: dict) -> str:
    """One interface in words, from the side of the part being planned."""
    a, b = names.get(row['a'], row['a']), names.get(row['b'], row['b'])
    where = f"{a} {row['a_face']} {row['relation']} {b} {row['b_face']}".replace('  ', ' ').strip() if row['b_face'] \
        else f"{a} {row['relation']} on {b} along {row['a_face']}"
    return where + (f" by {row['mm']:g} mm" if row.get('mm') else '') + f" ({row['joint']}{' ' + row['size'] if row.get('size') else ''})"


def part_request(result: dict, part: dict, planned: dict) -> str:
    """The words one part's spec is written from: which part of what, the sizes agreed, how it meets the others, and the planned size
    of a part it slides on (`planned`: node -> its plan), so a cap's bore fits the pen it goes over."""
    record, joins = result['record'], result.get('interfaces') or {}
    pieces = {piece['id']: piece for piece in joins.get('pieces') or []}
    names = {pid: piece['name'] for pid, piece in pieces.items()}
    mine = set(part['pieces'])
    others = sorted({names[pid] for pid in pieces if pid not in mine})
    lines = [f"{part['name']}: one part of the {record.get('subject') or 'assembly'}. Model only this part, in its own frame"
             + (f"; the {', '.join(others)} {'is another part' if len(others) == 1 else 'are other parts'}, not part of it." if others else '.')]
    settled = [row for row in record.get('sizes') or [] if row['status'] in ('stated', 'answered', 'guessed')]
    if settled:
        lines.append('Sizes for the whole request (use those that belong to this part): ' +
                     '; '.join(f"{row['name']} {row['value']:g} {row['unit']}" for row in settled) + '.')
    if record.get('answers'):
        lines.append('The person also chose: ' + '; '.join(f'{key}: {value}' for key, value in record['answers'].items()) + '.')
    rows = [row for row in joins.get('interfaces') or [] if row['a'] in mine or row['b'] in mine]
    if rows:
        lines.append('How it meets the other parts: ' + '; '.join(dict.fromkeys(_meets(row, names) for row in rows)) + '.')
    fitted = set()
    for row in rows:   # the fit is sized by the part planned second, against the first one's plan: the first is left alone
        if row['joint'] not in ('slide', 'press'):
            continue
        other = row['b'] if row['a'] in mine else row['a']
        other_node = pieces.get(other, {}).get('node')
        if other in fitted or other_node not in planned:   # one fit per pair (a slide is two rows: inside and coaxial)
            continue
        fitted.add(other)
        fit = f'{FIT_CLEARANCE_MM:g} mm larger' if row['joint'] == 'slide' else 'the same size (a press fit)'
        size = (planned.get(other_node) or {}).get('size_mm')
        if size and row['joint'] == 'slide':   # round in plan: the smaller side across is the diameter it slides on
            across = sorted(size)[:2]
            if abs(across[0] - across[1]) < 0.01:
                lines.append(f"It is round where it fits: the bore is {across[0] + FIT_CLEARANCE_MM:g} mm in diameter, for the "
                             f"{names.get(other, other)}'s {across[0]:g} mm.")
        lines.append(f"It fits {'over or into' if row['joint'] == 'slide' else 'onto'} the {names.get(other, other)}: the bore or shaft where they meet is {fit} "
                     f"than the {names.get(other, other)}'s matching diameter" + (f" (the {names.get(other, other)} is planned at about "
                                                                                    f"{' x '.join(f'{v:g}' for v in size)} mm)" if size else '') + '.')
    return '\n'.join(lines)


def draft_parts(ask, root, result: dict, emit=lambda event: None, notes=None) -> list[dict]:
    """A part spec for each new part, in build order (studio_chat_guided.draft: model, then the harness checks), for one card the
    person approves before anything is built. [{'node', 'name', 'pieces', 'request', 'plan'}]"""
    from mtstudio.studio.chat import guided as studio_chat_guided
    parts, planned = new_parts(result), {}
    out = []
    for number, part in enumerate(parts, 1):
        emit({'type': 'status', 'text': f"Planning {part['name']} ({number} of {len(parts)})"})
        words = part_request(result, part, planned)
        plan = studio_chat_guided.draft(ask, root, words, None, lambda event: None, notes=notes(words) if notes else '')   # notes(words): sight.build_notes
        planned[part['node']] = plan
        out.append({**part, 'request': words, 'plan': plan})
    return out


def build_parts(root, project: str, result: dict, chat_context: dict | None = None) -> dict:
    """The person approved the plans: write each new part as a class in the project's folder for parts (no model), then place, build and
    check the assembly with them as library parts (`assemble`). Nothing else is saved: the assembly goes to the card, as before."""
    from mtstudio.harness import spec_mt
    from mtstudio.language.mt_names import mt_name
    from mtstudio.studio.project_places import class_of, folder_for
    folder = Path(root) / 'User Library' / project
    if not project or not folder.is_dir():
        raise ValueError('Open a model in a User Library project: the new parts are saved in its folder for parts')
    place = folder_for(root, project)
    from mtstudio.harness import part_spec
    record, joins = result['record'], json.loads(json.dumps(result.get('interfaces') or {}))
    saved, problems = [], []
    for part in result.get('parts') or []:   # every plan checked first: one that does not make one clean solid stops them all
        spec = (part.get('plan') or {}).get('spec')
        found = part_spec.check(spec, root) if spec else {'ok': False, 'issues': ['no plan to build']}
        if not found['ok']:
            problems.append(f"{part['name']}: " + '; '.join(found['issues'][:2]))
    if problems:
        return {'parts': [], 'assembly': {'built': False, 'waiting': [], 'problems': problems, 'questions': []}}
    for part in result.get('parts') or []:
        spec = part['plan']['spec']
        name = mt_name(''.join(word.capitalize() for word in re.findall(r'[A-Za-z0-9]+', part['name'])) or 'Part', style='keep', prefix='Part', max_len=60)
        try:
            text = spec_mt.to_mt(spec, name, f"Part of {record.get('subject') or 'an assembly'}, planned and built in the Chat.", root=root)
        except Exception as error:   # noqa: BLE001  (a spec that does not build: say which part, build none)
            problems.append(f"{part['name']}: {error}"[:300])
            continue
        target, n = folder / place / f'{name}.mt', 1
        while target.exists() and target.read_text(encoding='utf-8-sig') != text:   # never overwrite a different part of the same name
            n += 1
            target = folder / place / f'{name}{n}.mt'
        final = target.stem
        if final != name:
            text = re.sub(r'^(\s*MT\s+)' + re.escape(name) + r'\b', lambda found: found.group(1) + final, text, count=1)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8', newline='\n')
        path = f'User Library/{project}/{place}/{final}.mt'
        qualified = class_of(path)
        for piece in joins.get('pieces') or []:
            if piece['node'] == part['node']:
                piece['source'], piece['library'] = 'library', qualified
        saved.append({'node': part['node'], 'name': part['name'], 'class': qualified, 'path': path})
    if problems:
        return {'parts': saved, 'assembly': {'built': False, 'waiting': [], 'problems': problems, 'questions': []}}
    built = assemble(root, record, result.get('tree') or {}, joins, chat_context or {})
    return {'parts': saved, 'assembly': built, 'interfaces': joins}


CHANGE_WORDS = re.compile(r'\b(make|set|change|move|raise|lower|thicker|thinner|wider|narrower|longer|shorter|taller|gap|weld|bolt|pin|glue|bond|instead)\b', re.I)


def wants_change(question: str, history: list) -> bool:
    """A follow-up that changes the assembly the last turns built (not a question about it, not answers to a card)."""
    if not previous_assembly(history) or previous_request(history) or not CHANGE_WORDS.search(question or ''):
        return False
    return not re.match(r'\s*(what|why|how|which|is|are|does|do|can)\b', question or '', re.I)


def previous_assembly(history: list) -> dict | None:
    """The assembly the last turns built, to change."""
    for turn in reversed(history[-3:]):
        for item in reversed(turn.get('observations') or []):
            built = ((item.get('result') or {}).get('assembly') or {}) if item.get('skill') == SKILL else {}
            if built.get('built') and built.get('plan'):
                return item['result']
    return None


def change(client, root, question: str, history: list, chat_context: dict) -> dict:
    """Stage 7: a change to the last assembly, applied to its piece or interface and solved again."""
    from mtstudio.harness import tree_change
    previous = previous_assembly(history)
    plan = previous['assembly']['plan']
    asked = tree_change.read(client, plan, question)
    done = tree_change.apply(plan, asked)
    result = {**previous, 'questions': _change_questions(done),
              'change': {'read': asked, 'changed': done['changed'], 'moved': done['moved'], 'stayed': done['stayed'], 'issues': done['issues']}}
    if not done['questions']:
        result['assembly'] = _finish(root, done['plan'], previous['record'].get('subject') or 'assembly', chat_context)
    return result


def _change_questions(done: dict) -> list[dict]:
    """A stage-7 change's questions as card rows. Each keeps what kind of answer it takes (audit CS-015): a question the solve asked
    ("what does it stand on?") is answered by a piece, a joint's size question by a size; answer_change reads them back by it."""
    return [{'topic': 'reference', 'about': row['about'], 'words': row['words'], 'options': row['options'], 'other': '', 'stage': 'change', 'at': at,
             **({'solve': True} if row.get('solve') else {}), **({'kind': row['kind']} if row.get('kind') else {})}
            for at, row in enumerate(done['questions'])]


def answer_change(root, previous: dict, answers: dict, chat_context: dict) -> dict:
    """The person's answers to the questions of a stage-7 change, put into the change it read, which is applied again (tree_change.apply):
    the piece, the kind, the joint, a size or a gap. A question still open is asked again."""
    from mtstudio.harness import tree_change
    from mtstudio.harness import vocabulary as vocab
    plan = previous['assembly']['plan']
    asked = dict((previous.get('change') or {}).get('read') or {})
    ids = [piece['id'] for piece in plan['pieces']]
    rows = {row['at']: row for row in previous['questions'] if row.get('stage') == 'change'}
    from mtstudio.harness import interfaces as joints
    for at, choice in answers.items():
        row, choice = rows.get(at) or {}, str(choice).strip()
        about = str(row.get('about') or '')
        try:
            number = float(re.sub(r'\s*mm$', '', choice))
        except ValueError:
            number = None
        if row.get('solve') and choice in ids:   # the solve asked where a piece stands: it stands on the chosen piece (audit CS-015)
            asked['attach'] = {**(asked.get('attach') or {}), about: choice}
        elif (row.get('kind') == 'size' or '|' in about) and choice in joints.SIZES:   # a bolt or pin with no size yet
            asked['size'] = choice
        elif about == 'kind' and choice in tree_change.KINDS:
            asked['kind'] = choice
        elif about == 'piece' and choice in ids:
            asked['piece'] = choice
        elif about == 'interface':
            if choice in vocab.JOINT_KINDS:
                asked['joint'] = choice
            else:
                index = next((i for i, joint in enumerate(plan['interfaces']) if f"{joint['a']}-{joint['b']}" == choice), None)
                if index is not None:
                    asked['interface'] = index
        elif about in ids and number is not None:
            asked['piece'], asked['value'] = about, number
        elif about.isdigit() and number is not None:
            asked['interface'], asked['value'] = int(about), number
    done = tree_change.apply(plan, asked)
    result = {**previous, 'questions': _change_questions(done),
              'change': {'read': asked, 'changed': done['changed'], 'moved': done['moved'], 'stayed': done['stayed'], 'issues': done['issues']}}
    if not done['questions']:
        result['assembly'] = _finish(root, done['plan'], previous['record'].get('subject') or 'assembly', chat_context)
    return result


def spec_request(result: dict) -> str:
    """The words the part spec is written from: the person's request, then every size the record settled and how."""
    record = result['record']
    lines = [result['request']]
    settled = [row for row in record.get('sizes') or [] if row['status'] in ('stated', 'answered')]
    if settled:
        lines.append('Sizes agreed with the person: ' + '; '.join(f"{row['name']} {row['value']:g} {row['unit']}" for row in settled) + '.')
    if record.get('answers'):
        lines.append('The person also chose: ' + '; '.join(f'{key}: {value}' for key, value in record['answers'].items()) + '.')
    node = next((node for node in (result.get('tree') or {}).get('nodes', []) if not node['parent']), None)
    if node and node['source'] in ('library', 'variant'):
        lines.append(f"Start from the library part {node['library']}.")
    return '\n'.join(lines)


def tree_lines(tree: dict) -> list[str]:
    """The tree as indented lines, for the reply text."""
    nodes = tree.get('nodes') or []
    out = []

    def walk(parent, depth):
        for node in nodes:
            if node['parent'] == parent:
                source = f" (from {node['library']})" if node['source'] in ('library', 'variant') else ''
                out.append('  ' * depth + f"- {node['name']}{' × ' + str(node['count']) if node['count'] > 1 else ''}: {node['kind']}{source}")
                walk(node['id'], depth + 1)
    walk('', 0)
    return out


def reply_text(result: dict) -> str:
    record, step = result['record'], result['next']
    what = ' and '.join(record.get('deliverables') or []) or 'a question'
    head = f"I read this as **{what}**" + (f": {record['subject']}" if record.get('subject') else '') + '.'
    if record.get('also_asks'):
        head += ' You also asked a question: ask it again once this is settled and I will answer it.'
    if result['questions']:
        count = len(result['questions'])
        return head + f" Before I build anything, {'one question' if count == 1 else f'{count} questions'}: pick an answer below."
    if step == 'assembly':
        built = result.get('assembly') or {}
        if built.get('built'):
            moved = result.get('change')
            words = (f"Changed {', '.join(moved['changed']) or 'the joint'}; moved: {', '.join(moved['moved']) or 'nothing'}; stayed: {', '.join(moved['stayed']) or 'nothing'}. "
                     if moved else '')
            checked = built['check']
            return head + f" {words}The assembly **{built['name']}** is placed by its interfaces" + \
                (f", with {len(built['bolts'])} bolt{'s' if len(built['bolts']) != 1 else ''} ({', '.join(built['bolts'])})" if built['bolts'] else '') + \
                (f" and {built['welds']} weld{'s' if built['welds'] != 1 else ''} (recorded; the parts stay apart)" if built['welds'] else '') + '. ' + \
                ('It builds, every piece is where the interfaces put it and nothing overlaps.' if checked['ok'] else
                 'The check found problems: ' + '; '.join([*checked['issues'], *[f'{a} and {b} overlap' for a, b, _ in checked['clashes']],
                                                           *[f'{p} is {d} mm off' for p, d in checked['moved']]][:4]) + '.') + \
                ' Save it as a new assembly from the card.'
        tree = '\n'.join(tree_lines(result['tree'] or {}))
        if result.get('parts'):
            ready = [part['name'] for part in result['parts'] if (part.get('plan') or {}).get('spec') and (part.get('plan') or {}).get('ok')]
            failed = [part['name'] for part in result['parts'] if part['name'] not in ready]
            count = f"{len(result['parts'])} new part{'s' if len(result['parts']) != 1 else ''}"
            if failed:
                return head + ' The product tree:\n' + tree + f"\n\nHow they meet is worked out, and I planned the {count} (below). " \
                    f"The plan of {', '.join(failed)} does not pass its checks, so nothing is built yet: ask for " \
                    f"{'it' if len(failed) == 1 else 'them'} again with more detail."
            return head + ' The product tree:\n' + tree + f"\n\nHow they meet is worked out, and I planned the {count} (below). Check the " \
                "plans, then **Build all and place**: the parts are saved in this project and the assembly is placed and checked."
        if result.get('parts_error'):   # planning the new parts failed (a timeout, an answer that was not JSON): said so (audit CS-014)
            return head + ' The product tree:\n' + tree + '\n\nHow they meet is worked out (below), but I could not plan the new parts ' \
                f"({', '.join(built.get('waiting') or []) or 'the new pieces'}): {result['parts_error']}. Nothing was built: ask again, " \
                'or ask for each part on its own.'
        if built.get('waiting'):
            return head + ' The product tree:\n' + tree + '\n\nHow they meet is worked out (below). These pieces are new and are built one at a time ' \
                f"before they can be placed: {', '.join(built['waiting'])}. Building them from here is not wired yet: ask for each part on its own."
        return head + ' The product tree:\n' + tree + ('\n\n' + '; '.join(built['problems']) if built.get('problems') else '')
    if step == 'document':
        kinds = ', '.join(record.get('documents') or []) or 'a document'
        return head + f' Making {kinds} from the chat is not wired yet: open the Documents page to make it.'
    return head
