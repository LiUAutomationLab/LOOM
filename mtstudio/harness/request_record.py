"""Stage 1 of the pipeline (docs/harness/23 section 2): what a request asks for, written down before anything is built.

The model gives one answer, forced into a JSON schema made from `vocabulary` (what is asked, the subject, the sizes with stated or
guessed, a library thing the person named, and at most three questions, each with 2 to 4 options). Code then checks and corrects it,
with no model:

  * a size marked stated must have its number in the person's words (in mm, m, cm or inches); otherwise it is guessed;
  * documents only with `document`; `question` only alone; `change` only with an open model;
  * every question has 2 to 4 options the pipeline can use without the model: numbers for a size or a count, list values for a
    deliverable or a joint, names that exist now for a reference. A question whose options do not fit is dropped;
  * at most three questions, asked before anything is built (decided by the user, 2026-12-05).

    understand(client, text, context)      the checked record ({..., 'issues', 'telemetry'})
    check(record, text, context)           the same corrections on any record (no model); returns (record, issues)
    answer(record, answers)                the person's choices put into the record: sizes become `answered`
    schema()                               the JSON schema the model answers in

`client` is anything with `answer(messages, schema)` returning {'content': text} (`model_answerer.OllamaClient`, or a scripted one in
tests). `context`: {'open_model': name or '', 'selection': [names], 'references': [names that exist now], 'attachments': [kinds]}.
"""
from __future__ import annotations

import json
import re

from mtstudio.harness import vocabulary as vocab

MAX_QUESTIONS = 3
MODEL_SIZE_STATUS = ('stated', 'guessed')   # the model may only say these; `answered` and `from library` are set by code
NUMBER_TOPICS = ('size', 'count')
UNITS = {'mm': 1.0, 'cm': 10.0, 'm': 1000.0, 'in': 25.4, 'deg': 1.0}


def schema() -> dict:
    """The record the model must answer: every field required (page 22: an optional field is left out every time)."""
    question = {'type': 'object', 'required': ['topic', 'about', 'words', 'options'], 'additionalProperties': False, 'properties': {
        'topic': vocab.enum_schema('question topic'),
        'about': {'type': 'string', 'description': 'what the question is about: the size\'s name, the parts, the thing counted'},
        'words': {'type': 'string', 'description': 'the question as the person reads it, one short sentence'},
        'options': {'type': 'array', 'minItems': 2, 'maxItems': 4, 'items': {'type': 'string'},
                    'description': 'the answers to choose from; for a size, numbers in mm with your guess first'}}}
    size = {'type': 'object', 'required': ['name', 'value', 'unit', 'status'], 'additionalProperties': False, 'properties': {
        'name': {'type': 'string', 'description': 'what the size is: overall height, leg length, hole diameter'},
        'value': {'type': 'number'},
        'unit': {'type': 'string', 'enum': ['mm', 'deg']},
        'status': {'type': 'string', 'enum': list(MODEL_SIZE_STATUS),
                   'description': 'stated: the person wrote this number; guessed: you chose it'}}}
    return {'type': 'object', 'additionalProperties': False,
            'required': ['deliverables', 'documents', 'subject', 'like', 'sizes', 'questions'],
            'properties': {
                'deliverables': {'type': 'array', 'minItems': 1, 'maxItems': 3, 'items': vocab.enum_schema('deliverable')},
                'documents': {'type': 'array', 'maxItems': 4, 'items': vocab.enum_schema('document kind'),
                              'description': 'the document kinds asked for; empty unless a document is asked for'},
                'subject': {'type': 'string', 'description': 'what it is, in a few words, without sizes: "wall bracket for a shelf"'},
                'like': {'type': 'string', 'description': 'an existing part, product or library model the person says to start from or change ("like the table", "based on the CUP model"), else ""'},
                'sizes': {'type': 'array', 'maxItems': 12, 'items': size},
                'questions': {'type': 'array', 'maxItems': MAX_QUESTIONS, 'items': question}}}


SYSTEM = """You read what a person designing something asks for, and write it down as a record before anything is built.
You do not design anything yet. Answer with the JSON record only.

deliverables, one or more of: {deliverables}
documents, only when a document is asked for: {documents}
A request for something with several pieces joined together (bolted, welded, hinged, placed on each other) is an assembly; a single
solid piece is a part. "Make a drawing of this" with a model open is a document only. "Make it 10 mm longer" with a model open is a change.
A question about how to do something, or what something is, is a question, and nothing else.

sizes: every size the person wrote, status "stated", converted to mm. Then the sizes the design needs that the person did not give,
each with your sensible value and status "guessed". Never mark a number "stated" unless the person wrote that number.

questions: at most {max_questions}, only where a wrong guess changes what is built, most important first. Ask, as a choice, what you
cannot decide sensibly. Topics: {topics}
Options: for a size, 2 to 4 numbers in mm, your guess first; for a count, 2 to 4 whole numbers; for a joint, from: {joints};
for a deliverable, from the deliverables or document kinds above. Ask nothing you can decide sensibly yourself: put it in sizes as guessed.

Example. "A wall shelf bracket, L-shaped, 200 mm arms, for a 20 kg shelf, with screw holes" (no model open):
{{"deliverables": ["part"], "documents": [], "subject": "L-shaped wall shelf bracket with screw holes", "like": "",
 "sizes": [{{"name": "arm length", "value": 200, "unit": "mm", "status": "stated"}},
           {{"name": "thickness", "value": 5, "unit": "mm", "status": "guessed"}},
           {{"name": "width", "value": 40, "unit": "mm", "status": "guessed"}},
           {{"name": "screw hole diameter", "value": 5, "unit": "mm", "status": "guessed"}}],
 "questions": [{{"topic": "count", "about": "screw holes in each arm", "words": "How many screw holes in each arm?", "options": ["2", "1", "3"]}},
               {{"topic": "size", "about": "thickness", "words": "How thick should the bracket be?", "options": ["5", "4", "6", "8"]}}]}}"""


def system_prompt() -> str:
    return SYSTEM.format(deliverables=vocab.card('deliverable'), documents=vocab.card('document kind'), max_questions=MAX_QUESTIONS,
                         topics=vocab.card('question topic'), joints=', '.join(vocab.JOINT_KINDS))


def context_text(context: dict | None) -> str:
    context = context or {}
    lines = [f"Open model: {context.get('open_model') or 'none'}"]
    if context.get('selection'):
        lines.append('Selected: ' + ', '.join(map(str, context['selection'][:8])))
    if context.get('attachments'):
        lines.append('Attached: ' + ', '.join(map(str, context['attachments'][:8])))
    return '\n'.join(lines)


def messages_for(text: str, context: dict | None = None) -> list[dict]:
    return [{'role': 'system', 'content': system_prompt()},
            {'role': 'user', 'content': context_text(context) + '\n\nThe person says: ' + text.strip()}]


def parse(content: str) -> dict:
    content = re.sub(r'```(?:json)?', '', content or '')
    start, end = content.find('{'), content.rfind('}')
    if start < 0 or end <= start:
        raise ValueError('The answer holds no JSON object.')
    return json.loads(content[start:end + 1])


# -- checks (no model) -----------------------------------------------------------------------------------------------------------

NUMBER = re.compile(r'(?<![\w.])(\d+(?:[.,]\d+)?)\s*(mm|cm|m|in|inch|inches|"|°|deg|degrees)?(?![\w])', re.I)


def stated_numbers(text: str) -> list[float]:
    """Every number the person wrote, in mm (and as written, for degrees and plain counts)."""
    found, text = [], text or ''
    for _ in range(3):   # "120x80x6", "120 × 80": numbers joined by x are read one by one
        text = re.sub(r'(\d)\s*[x×*]\s*(?=\d)', r'\1 x ', text, flags=re.I)
    for value, unit in NUMBER.findall(text):
        number = float(value.replace(',', '.'))
        unit = (unit or '').lower()
        unit = 'in' if unit in ('inch', 'inches', '"') else 'deg' if unit in ('°', 'degrees') else unit
        found.append(number * UNITS.get(unit, 1.0))
        if unit in ('', 'deg'):
            continue
        found.append(number)   # "1.2 m" also matches a value written as 1.2
    return found


def _is_stated(value, numbers: list[float]) -> bool:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return False
    return any(abs(value - number) <= max(0.01, 0.001 * abs(number)) for number in numbers)


def _number(text) -> float | None:
    match = re.fullmatch(r'\s*(-?\d+(?:[.,]\d+)?)\s*(mm|°|deg)?\s*', str(text))
    return float(match.group(1).replace(',', '.')) if match else None


def _options(question: dict, context: dict) -> list[str]:
    """The options that the pipeline can use, as strings; [] drops the question."""
    topic, raw = question.get('topic'), [str(option).strip() for option in question.get('options') or [] if str(option).strip()]
    if topic in NUMBER_TOPICS:
        values = [_number(option) for option in raw]
        if topic == 'count':
            values = [value for value in values if value is not None and value == int(value) and value > 0]
        else:
            values = [value for value in values if value is not None and value > 0]
        out = [f'{value:g}' for value in values]
    elif topic == 'joint':
        out = [option.lower() for option in raw if option.lower() in vocab.JOINT_KINDS]
    elif topic == 'deliverable':
        out = [option.lower() for option in raw if option.lower() in vocab.DELIVERABLES or option.lower() in vocab.DOCUMENT_KINDS]
    elif topic == 'reference':
        known = {str(name) for name in [*(context.get('references') or []), *(context.get('selection') or [])]}
        out = [option for option in raw if option in known]
    elif topic == 'source':
        out = []   # the product tree asks about sources, from the library's real candidates (product_tree.py)
    else:
        out = raw   # material: names, checked against the library's materials when stage 4 uses them
    return list(dict.fromkeys(out))[:4]


NAMED_START = (   # wording that names something existing to start from; code reads it when the model left `like` empty
    re.compile(r"\blibrary(?:'s)?\s+((?:[a-z][\w-]*)(?:\s+(?!with\b|and\b|but\b|for\b|in\b|on\b|to\b)[a-z][\w-]*)?)", re.I),   # "the library chess set"
    re.compile(r"\bthe\s+([\w-]+(?:\s+[\w-]+)?)\s+model\b", re.I),                                                            # "the CUP model"
    re.compile(r"\b(?:like|based on|similar to)\s+the\s+([\w-]+(?:\s+(?!but\b|with\b|and\b|in\b|only\b)[\w-]+)?)", re.I),   # "like the coke bottle"
)
NOT_A_NAME = {'one', 'ones', 'same', 'other', 'last', 'first', 'library', 'model', 'part', 'thing', 'but', 'with', 'and', 'for', 'in', 'on', 'to', 'or', 'so', 'is', 'that'}


def named_start(text: str) -> str:
    """The existing thing the words name to start from ("library chess set" gives "chess set"), or ''."""
    for pattern in NAMED_START:
        for found in pattern.finditer(text or ''):
            name = found.group(1).strip(' .,:;')
            if name and name.split()[0].lower() not in NOT_A_NAME:
                return name
    return ''


def check(record: dict, text: str, context: dict | None = None) -> tuple[dict, list[str]]:
    """The record corrected by rules, and what was corrected (each a short sentence for telemetry and the card)."""
    context, issues = context or {}, []
    clean = {'deliverables': [], 'documents': [], 'subject': str(record.get('subject') or '').strip()[:200],
             'like': str(record.get('like') or '').strip()[:120], 'sizes': [], 'questions': [], 'joints': [], 'answers': {}}
    for value in record.get('deliverables') or []:
        if value in vocab.DELIVERABLES and value not in clean['deliverables']:
            clean['deliverables'].append(value)
        elif value not in vocab.DELIVERABLES:
            issues.append(vocab.check('deliverable', value))
    if not clean['like'] and ({'part', 'assembly'} & set(record.get('deliverables') or [])):
        clean['like'] = named_start(text)[:120]
        if clean['like']:
            issues.append(f'the words name "{clean["like"]}" to start from: taken as like')
    clean['documents'] = [value for value in dict.fromkeys(record.get('documents') or []) if value in vocab.DOCUMENT_KINDS]
    if clean['documents'] and 'document' not in clean['deliverables']:
        clean['deliverables'].append('document')
        issues.append('documents were named without "document": added')
    if 'question' in clean['deliverables'] and len(clean['deliverables']) > 1:
        clean['deliverables'].remove('question')
        clean['also_asks'] = True   # the chat answers it (a document alone) or says it was set aside (audit finding 3)
        issues.append('"question" goes alone: dropped beside what is to be made')
    asks = []   # questions the checks raise: a correction that changes what the person meant is asked, not done silently
    if 'change' in clean['deliverables'] and not context.get('open_model'):
        clean['deliverables'].remove('change')
        if not ({'part', 'assembly'} & set(clean['deliverables'])):
            clean['deliverables'].append('part')
        issues.append('"change" needs an open model and none is open: asked whether to make it new')
        asks.append({'topic': 'deliverable', 'about': 'what to make', 'words': 'No model is open to change. Make it as a new part, or as an assembly?',
                     'options': ['part', 'assembly']})
    if {'part', 'assembly'} <= set(clean['deliverables']):
        clean['deliverables'].remove('part')
        issues.append('part and assembly together: the assembly holds the parts')
    if not clean['deliverables']:
        clean['deliverables'] = ['question']
        issues.append('no deliverable: taken as a question')

    numbers = stated_numbers(text)
    # a size is asked about only when something is to be made: for a question ("is the table half a metre tall?") or a change
    # ("double the thickness of the top") the value is the model's reading, marked guessed, and the turn goes on (audit finding 3)
    makes = bool({'part', 'assembly'} & set(clean['deliverables']))
    for row in record.get('sizes') or []:
        if not isinstance(row, dict) or not str(row.get('name') or '').strip():
            continue
        try:
            value = float(row.get('value'))
        except (TypeError, ValueError):
            continue
        status = row.get('status') if row.get('status') in MODEL_SIZE_STATUS else 'guessed'
        if status == 'stated' and not _is_stated(value, numbers) and not makes:
            status = 'guessed'
            issues.append(f'{row["name"]} {value:g} is not in the person\'s words: marked guessed')
        elif status == 'stated' and not _is_stated(value, numbers):
            status = 'guessed'
            issues.append(f'{row["name"]} {value:g} is not in the person\'s words: marked guessed and asked')
            asks.append({'topic': 'size', 'about': str(row['name']).strip()[:80], 'options': [f'{value:g}'],
                         'words': f'Is the {str(row["name"]).strip()} {value:g} mm? Pick it or type the size.'})
        clean['sizes'].append({'name': str(row['name']).strip()[:80], 'value': value, 'unit': row.get('unit') if row.get('unit') in ('mm', 'deg') else 'mm',
                               'status': status})

    stated = [row for row in clean['sizes'] if row['status'] == 'stated']
    model_asks_size = any(isinstance(q, dict) and q.get('topic') == 'size' for q in record.get('questions') or [])
    guessed = [row for row in clean['sizes'] if row['status'] == 'guessed' and row['unit'] == 'mm']
    if makes and not stated and not model_asks_size and guessed and not any(ask['topic'] == 'size' for ask in asks):
        biggest = max(guessed, key=lambda row: row['value'])   # no size given at all: the overall size is the one that matters most
        asks.append({'topic': 'size', 'about': biggest['name'], 'options': [f'{biggest["value"]:g}'],
                     'words': f'No size was given. Is the {biggest["name"]} about {biggest["value"]:g} mm? Pick it or type the size.'})
        issues.append('no size given: asked about the largest guessed one')
    for ask in asks:
        ask['other'] = 'number' if ask['topic'] in NUMBER_TOPICS else ''
    clean['questions'] = asks[:MAX_QUESTIONS]

    asks_more = bool({'part', 'assembly', 'document', 'change'} & set(clean['deliverables']))
    for question in record.get('questions') or []:
        if not isinstance(question, dict) or question.get('topic') not in vocab.QUESTION_TOPICS or not asks_more:
            continue
        options = _options(question, context)
        if len(options) < (1 if question.get('topic') in NUMBER_TOPICS else 2):   # one number and a box to type another is usable
            issues.append(f'question about {question.get("about") or question.get("topic")} dropped: its options are not usable values')
            continue
        if len(clean['questions']) >= MAX_QUESTIONS:
            issues.append('more than three questions: the rest dropped')
            break
        about = str(question.get('about') or '').strip()[:80]
        if any(q['topic'] == question['topic'] and q['about'].lower() == about.lower() for q in clean['questions']):
            continue   # the checks already ask this one
        clean['questions'].append({'topic': question['topic'], 'about': about, 'words': str(question.get('words') or '').strip()[:200],
                                   'options': options, 'other': 'number' if question['topic'] in NUMBER_TOPICS else ''})
    if 'document' in clean['deliverables'] and not clean['documents'] and len(clean['questions']) < MAX_QUESTIONS:
        clean['questions'].append({'topic': 'deliverable', 'about': 'document kind', 'words': 'Which document do you want?',
                                   'options': ['drawing', 'parts list', 'build instructions', 'specification']})
    return clean, [issue for issue in issues if issue]


def understand(client, text: str, context: dict | None = None) -> dict:
    """One schema-forced answer, then the checks. A reply that does not parse gets one retry with the parse error."""
    import time
    if not str(text or '').strip():
        raise ValueError('Say what you want to make.')
    context = context or {}
    messages, started, raw, error = messages_for(text, context), time.monotonic(), None, ''
    for _ in range(2):
        reply = client.answer(messages, schema())
        try:
            raw = parse(reply.get('content') or '')
            break
        except ValueError as problem:
            error = str(problem)
            messages = messages + [{'role': 'assistant', 'content': reply.get('content') or ''},
                                   {'role': 'user', 'content': f'{error} Send the whole record as one JSON object.'}]
    if raw is None:
        raise ValueError(f'The model gave no record: {error}')
    record, issues = check(raw, text, context)
    record['input_kinds'] = ['text'] + [kind for kind in context.get('attachments') or [] if kind in vocab.INPUT_KINDS and kind != 'text'] \
        + (['selection'] if context.get('selection') else [])
    record['issues'] = issues
    record['telemetry'] = {'model': getattr(client, 'model', ''), 'seconds': round(time.monotonic() - started, 1), 'raw': raw,
                           'deliverables': record['deliverables'], 'questions': [q['topic'] for q in record['questions']]}
    return record


def answer(record: dict, answers: dict) -> dict:
    """The person's choices, by question index ({0: "6", 1: "bolt"}), put into the record. The questions answered are removed."""
    out = json.loads(json.dumps(record))
    left = []
    for index, question in enumerate(out.get('questions') or []):
        choice = answers.get(index, answers.get(str(index)))
        typed = question.get('other') == 'number' and choice is not None and _number(choice) is not None and _number(choice) > 0
        if choice is None or (str(choice) not in question['options'] and not typed):
            left.append(question)
            continue
        choice = f'{_number(choice):g}' if typed else str(choice)
        topic, about = question['topic'], question['about']
        if topic == 'size':
            value = float(choice)
            for row in out['sizes']:
                if row['name'].lower() == about.lower():
                    row.update(value=value, status='answered')
                    break
            else:
                out['sizes'].append({'name': about, 'value': value, 'unit': 'mm', 'status': 'answered'})
        elif topic == 'deliverable':
            if choice in vocab.DOCUMENT_KINDS:
                out['documents'] = list(dict.fromkeys([*out['documents'], choice]))
                if 'document' not in out['deliverables']:
                    out['deliverables'].append('document')
            else:
                out['deliverables'] = [choice] if choice == 'question' else list(dict.fromkeys([*out['deliverables'], choice]))
        elif topic == 'joint':
            out['joints'].append({'about': about, 'kind': choice})
        else:
            out['answers'][about or topic] = choice
    out['questions'] = left
    return out
