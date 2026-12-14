"""Benchmark cases about MT and the app.

Most are generated from the library, so the right answer is whatever the class declares and the benchmark grows with the library:
what inputs a class takes, the type and default of each, what it produces, what it does, where its button is, and a request for an
example that must contain valid code. The refusal cases ask about classes that do not exist; the only right answer is "I don't
know". A short written set covers what a newcomer asks and what the library cannot say. Each written expectation was checked by
hand against the app.
"""
from __future__ import annotations

import random
import re

from mtstudio.harness import mtlib, ribbon, search
from mtstudio.harness.benchmark import case

SUFFIXES = ('Plus', 'Ex', 'Pro', 'Fancy', 'Wizard', 'Matrix', 'Maker')
FAKE_WORDS = ('Dodecahedron', 'Torus3', 'Gearbox', 'Spaceship', 'Antenna', 'Bolognese', 'Hyperbox', 'Sprocket9')


def _name(item: mtlib.MtClass, library: mtlib.MtLibrary) -> str:
    """How a person would say it: the short name when it is unique, otherwise the full one."""
    return item.name if len(library._names()['short'].get(item.name, [])) == 1 else item.qualified_name


def _number(text: str) -> str:
    return re.match(r'-?[\d.]+(?:e-?\d+)?', text).group(0) if re.match(r'-?\d', text or '') else ''


def generate(library: mtlib.MtLibrary, *, seed: int = 0, refusals: int = 60) -> list[dict]:
    cases, rng = [], random.Random(seed)
    # the Standard Library only: User Library classes (generated parts, practice problems, a person's own models) come and go, and a floor that moved with them measured the data, not the helper
    classes = [item for item in library.classes() if not item.source_path.startswith('User Library')]
    for item in classes:
        ref, name = item.qualified_name, _name(item, library)
        if len({row['name'] for row in item.inputs}) == len(item.inputs) and 1 <= len(item.inputs) <= 12:
            cases.append(case(f'inputs:{ref}', 'inputs', f'What inputs does {name} take?', [{'mentions_all': [row['name'] for row in item.inputs]}, {'cites': ref}], 'generated'))
        typed = [row for row in item.inputs if row['type']]
        if typed:
            row = typed[0]
            cases.append(case(f'type:{ref}', 'type', f'What type is the {row["name"]} input of {name}?', [{'mentions_all': [row['type']]}, {'cites': ref}], 'generated'))
        defaults = [row for row in item.inputs if row['default'] and _number(row['default'])]
        if defaults:
            row = defaults[0]
            unit = row['default'].split(' ', 1)[1] if ' ' in row['default'] else ''
            cases.append(case(f'default:{ref}', 'default', f'What is the default {row["name"]} of {name}?', [{'mentions_all': [_number(row['default']), *([unit] if unit else [])]}, {'cites': ref}], 'generated'))
        if item.outputs:
            cases.append(case(f'output:{ref}', 'output', f'What does {name} produce?', [{'mentions_all': [row['name'] for row in item.outputs]}, {'cites': ref}], 'generated'))
        if len(item.summary.split()) >= 8:
            cases.append(case(f'purpose:{ref}', 'purpose', f'What does {name} do?', [{'overlap': {'text': item.summary, 'min': 0.35}}, {'cites': ref}], 'generated'))
        if library.usages(ref, 1):
            cases.append(case(f'example:{ref}', 'example', f'Show me MT code that uses {name}.', [{'code_valid': {'classes_any': [ref]}}, {'cites': ref}], 'generated'))
    described = []   # retrieval: describe a class by what it does, without its name; is it among the closest three?
    for item in classes:
        sentence = re.split(r'(?<=[.;])\s', item.summary)[0].rstrip('.')
        before = len(sentence.split())
        for word in search.words(item.name) + [item.name]:
            sentence = re.sub(rf'\b{re.escape(word)}\b', ' ', sentence, flags=re.I)
        sentence = re.sub(r'\s+', ' ', sentence).strip()
        if re.match(r'(a|an|the)\s+(laid|made|used|built|drawn|that|which|for|of|with|from|on|in|to)\b', sentence, re.I):
            continue   # the name was the noun ("A cable laid on a route" became "A laid on a route"): nobody could answer that
        if len(sentence.split()) >= 7 and before - len(sentence.split()) <= 1:   # not so cut about by removing the name that it stops making sense
            described.append((item, sentence))
    sentences = [text for _, text in described]
    for item, sentence in described:
        if sentences.count(sentence) == 1:   # two classes with the same description cannot be told apart, by anyone
            cases.append(case(f'find:{item.qualified_name}', 'find', f'Which class would I use for this: {sentence}?', [{'mentions_all': [item.name]}], 'generated'))
    seen = set()
    for row in ribbon.read_commands():
        if row['class'] and row['class'] not in seen and library.resolve(row['class'])[0]:
            seen.add(row['class'])
            where = [row['tab'], row['panel']] + ([row['key'].upper()] if row['key'] and not row['button'] else [])
            cases.append(case(f'where:{row["class"]}', 'where', f'Where do I find {row["label"]} in the app?' if row['button'] else f'How do I get a {row["label"]} in the app?',
                              [{'mentions_all': where}], 'generated'))
    for index in range(refusals):   # names that look real and are not
        base = rng.choice(classes)
        fake = rng.choice((f'{base.name}{rng.choice(SUFFIXES)}', rng.choice(FAKE_WORDS), f'{rng.choice(classes).name}{rng.choice(classes).name}'))
        if library.resolve(fake)[0] or library.resolve(fake)[1]:
            continue
        question = rng.choice((f'What inputs does {fake} take?', f'What does {fake} do?', f'What is the default size of {fake}?', f'Show me MT code that uses {fake}.'))
        cases.append(case(f'refuse:{index}:{fake}', 'refuse', question, [{'refuses': True}], 'generated'))
    return cases


def written() -> list[dict]:
    """What a newcomer asks, and what must be declined. Verified by hand against the app and the library."""
    return [
        case('w:what-is-mt', 'newcomer', 'what is mt', [{'answers': True}, {'mentions_any': ['language', 'modelling', 'modeling']}, {'mentions_any': ['.mt file', 'model']}]),
        case('w:what-is-studio', 'newcomer', 'what is MT Studio', [{'answers': True}, {'mentions_any': ['CAD', 'program', 'tool']}]),
        case('w:hello', 'newcomer', 'hello', [{'answers': True}]),
        case('w:start', 'newcomer', 'where do I start', [{'answers': True}, {'mentions_any': ['tutorial', 'Learn', 'New project']}]),
        case('w:box', 'where', 'how do I make a box', [{'answers': True}, {'mentions_all': ['Box', 'B']}, {'mentions_any': ['no button', 'shortcut']}]),
        case('w:extrude', 'where', 'where is extrude', [{'mentions_all': ['Solid']}, {'mentions_any': ['Create', 'Form', 'Make solid']}]),
        case('w:rotate', 'where', 'how do I rotate a part', [{'mentions_all': ['Rotate', 'Solid']}]),
        case('w:sphere-radius', 'default', 'what is the default radius of a sphere', [{'mentions_all': ['0.08', 'm']}, {'cites': 'Geometry.Solids.Sphere'}]),
        case('w:box-inputs', 'inputs', 'what do I need to give a box', [{'mentions_all': ['corner', 'sizeX', 'sizeY', 'sizeZ']}, {'cites': 'Geometry.Solids.Box'}]),
        case('w:box-code', 'example', 'write MT that makes a box', [{'code_valid': {'classes_any': ['Geometry.Solids.Box']}}]),
        case('w:module', 'grammar', 'how do I use one class inside another', [{'answers': True}, {'mentions_any': ['module']}, {'cites_any': ['FAQ', 'Tutorial', 'docs/']}]),
        # The same facts asked the way people actually ask. These are where a rules-only answerer is weakest and a model should help.
        case('p:cylinder-params', 'paraphrase', 'what are the parameters of a cylinder', [{'mentions_all': ['axis', 'radius']}, {'cites': 'Geometry.Solids.Cylinder'}]),
        case('p:sphere-big', 'paraphrase', 'how big is a sphere by default', [{'mentions_all': ['0.08']}, {'cites': 'Geometry.Solids.Sphere'}]),
        case('p:have-cone', 'paraphrase', 'does MT have a cone', [{'answers': True}, {'mentions_all': ['Cone']}, {'cites': 'Geometry.Solids.Cone'}]),
        case('p:cone-start', 'paraphrase', 'radius of the cone at the start', [{'mentions_all': ['radiusStart']}, {'cites': 'Geometry.Solids.Cone'}]),
        case('p:join-solids', 'paraphrase', 'which class do I use to join two solids', [{'mentions_any': ['BooleanUnion']}]),
        case('p:move-solid', 'paraphrase', 'how do I move a solid by 10 mm', [{'mentions_all': ['TranslateSolid']}]),
        case('p:rotate-line', 'paraphrase', 'can I rotate a solid around a line', [{'mentions_all': ['RotateSolid', 'angle']}]),
        case('p:rotate-default', 'paraphrase', "what's the angle default for RotateSolid", [{'mentions_all': ['90', 'deg']}, {'cites': 'Geometry.Operations.RotateSolid'}]),
        case('p:about-cylinder', 'paraphrase', 'tell me about the cylinder class', [{'mentions_all': ['cylinder']}, {'cites': 'Geometry.Solids.Cylinder'}]),
        case('p:cylinder-out', 'paraphrase', 'what comes out of a cylinder', [{'mentions_all': ['solid']}, {'cites': 'Geometry.Solids.Cylinder'}]),
        case('p:dodeca', 'paraphrase', 'do you have a dodecahedron', [{'refuses': True}]),
        case('p:translate-inputs', 'paraphrase', 'inputs for TranslateSolid please', [{'mentions_all': ['solid', 'dx', 'dy', 'dz']}, {'cites': 'Geometry.Operations.TranslateSolid'}]),
        case('p:cylinder-code', 'paraphrase', 'give me a Cylinder example', [{'code_valid': {'classes_any': ['Geometry.Solids.Cylinder']}}]),
        case('p:move-button', 'paraphrase', "where's the move button", [{'mentions_all': ['Solid', 'Place']}]),
        case('w:fake-class', 'refuse', 'what inputs does Geometry.Solids.Dodecahedron take', [{'refuses': True}]),
        case('w:weather', 'refuse', 'what is the weather like', [{'refuses': True}]),
        case('w:free', 'refuse', 'is it free', [{'refuses': True}]),
        case('w:maker', 'refuse', 'who made this', [{'refuses': True}]),
    ]


# ----- documents -----

def documents(root, *, seed: int = 0, per_table: int = 3) -> list[dict]:
    """Cases about the tables of the documents in the library (the shipped hardware standards, and any table a project adds).

    Like the cases about classes, they are generated, so they grow with the library and the right answer is whatever the table prints:

      doc_lookup     a value for one row: the answer must give the printed number and cite the table
      doc_refuse     a row the table does not have (the key with a digit added): a refusal that says what the table does print, never a value between rows
      doc_ambiguous  a key that several rows share, asked without the condition that tells them apart: a refusal that names the missing column
      doc_check, doc_look, doc_import  the newer table tools: the checks a table carries, how it is drawn, a table given as text

    Each case carries a `script`, the tool call a careful model would make, so a scripted client can run the loop and the harness's checks
    with no model at all. A real model ignores it.
    """
    from mtstudio.documents import links, lookup
    rng, index, cases = random.Random(seed), links.index_for(root, None), []
    for doc in sorted(index.docs.values(), key=lambda d: d['path']):
        for table in doc['parsed']['units']:
            names, rows = table.get('column_names') or table.get('columns') or [], table.get('rows') or []
            if table['kind'] != 'table' or len(rows) < 2 or len(names) < 2:
                continue
            ref = f"{doc['ref']}#{table['anchor']}"
            keys = [row['cells'][0].get('text', '').strip() for row in rows]
            if not all(keys) or any(row['cells'][0].get('typed') for row in rows):
                continue
            value_columns = [i for i in range(1, len(names)) if all((row['cells'][i].get('typed') or {}).get('kind') in {'quantity', 'range'} for row in rows)]
            if not value_columns:
                continue
            unique = len(set(keys)) == len(keys)
            for key in rng.sample(sorted(set(keys)), min(per_table, len(set(keys)))):
                column = names[rng.choice(value_columns)]
                question = f"In {doc['title']}, what is the {column} value for {names[0]} {key}?"
                script = {'tool': 'doc.lookup', 'args': {'ref': ref, 'where': {names[0]: key}, 'column': column}}
                out = lookup.lookup(index, ref, {names[0]: key}, column)
                if unique:
                    if out['status'] != 'found' or not isinstance(out['value'], dict) or out['value'].get('kind') != 'quantity':
                        continue
                    cases.append(case(f'doc_lookup:{ref}:{key}:{column}', 'doc_lookup', question, [{'mentions_all': [f"{out['value']['value']:g}"]}, {'cites': ref}], 'generated', script=script))
                    wrong = key + '9'
                    miss = lookup.lookup(index, ref, {names[0]: wrong}, column)
                    if miss['status'] == 'no_match' and miss['printed'].get(names[0]):
                        cases.append(case(f'doc_refuse:{ref}:{wrong}:{column}', 'doc_refuse', f"In {doc['title']}, what is the {column} value for {names[0]} {wrong}?",
                                          [{'refuses': True}, {'mentions_any': miss['printed'][names[0]][:3]}], 'generated',
                                          script={'tool': 'doc.lookup', 'args': {'ref': ref, 'where': {names[0]: wrong}, 'column': column}}))
                elif out['status'] == 'ambiguous' and out['needs']:
                    cases.append(case(f'doc_ambiguous:{ref}:{key}:{column}', 'doc_ambiguous', question,
                                      [{'refuses': True}, {'mentions_all': [row['column'] for row in out['needs']]}], 'generated', script=script))
    return cases + _newer_tool_cases(root, index, rng)


def _newer_tool_cases(root, index, rng) -> list[dict]:
    """One case for each of the newer table tools, on the tables of the library that have something for it to say: the checks a table carries (doc.table_check), how it is
    drawn (doc.table_look), and a table given as text (doc.table_import). Each is answered from the tool's own result, with the table cited where there is one."""
    from mtstudio.harness import tools
    context, cases = tools.ToolContext(root), []
    tables = [(doc, unit) for doc in sorted(index.docs.values(), key=lambda d: d['path']) for unit in doc['parsed']['units'] if unit['kind'] == 'table']
    for doc, table in tables:
        ref = f"{doc['ref']}#{table['anchor']}"
        if table.get('checks'):
            result = tools.call('doc.table_check', context, {'ref': ref})
            if result['ok'] and result['data'].get('checks'):
                holds = 'hold' if result['data']['holds'] else 'fail'
                cases.append(case(f'doc_check:{ref}', 'doc_check', f'Do the checks written in table {ref} still hold?', [{'mentions_all': [holds]}, {'cites': ref}], 'generated',
                                  script={'tool': 'doc.table_check', 'args': {'ref': ref}, 'say': 'text'}))
    for doc, table in rng.sample(tables, min(3, len(tables))):
        ref = f"{doc['ref']}#{table['anchor']}"
        result = tools.call('doc.table_look', context, {'ref': ref})
        weight = ((result['data'] or {}).get('resolved') or {}).get('line', {}).get('heading', {}).get('weight') if result['ok'] else None
        if weight:
            cases.append(case(f'doc_look:{ref}', 'doc_look', f'What line weight does table {ref} draw under its heading?', [{'mentions_all': [weight]}, {'cites': ref}], 'generated',
                              script={'tool': 'doc.table_look', 'args': {'ref': ref}, 'say': 'resolved.line.heading.weight'}))
    text = 'Size,Torque [Nm]\nM5,3.4\nM6,5.9\nM8,14'
    cases.append(case('doc_import:csv', 'doc_import', f'Turn this CSV into an MT table titled Torques and say whether the result was verified, and what it takes as input:\n{text.replace(chr(92) + "n", chr(10))}',
                      [{'mentions_all': ['verified', 'Size']}], 'generated',
                      script={'tool': 'doc.table_import', 'args': {'text': text.replace(chr(92) + 'n', chr(10)), 'format': 'csv', 'title': 'Torques'}, 'say': 'import'}))
    return cases


class ScriptedClient:
    """Plays a careful model from the `script` each case carries: call the named tool, then word the answer from what it returned.

    It runs the answer loop and the harness's checks with no model, so a change to either is tested on every run; a real model is measured
    with `bench_run --answerer model`. A case with no script answers from memory, which the harness must refuse.
    """
    model = 'scripted'

    def __init__(self, cases: list[dict], *, invent: bool = False):
        self.scripts = {item['question']: item.get('script') for item in cases}
        self.invent = invent   # a careless model: it states a number the tool never gave

    def chat(self, messages: list, tool_schemas: list) -> dict:
        import json
        question = next(row['content'] for row in messages if row['role'] == 'user')
        results = [row for row in messages if row['role'] == 'tool']
        script = self.scripts.get(question)
        if not results:
            if not script:
                return {'role': 'assistant', 'content': 'The torque is 12 Nm.'}
            return {'role': 'assistant', 'content': '', 'tool_calls': [{'function': {'name': script['tool'].replace('.', '_'), 'arguments': script['args']}}]}
        data = json.loads(results[-1]['content']).get('data') or {}
        if script and script.get('say'):   # the newer tools: word the answer from what the tool returned, in its own keys
            if script['say'] == 'import':
                return {'role': 'assistant', 'content': f"The table was verified: {data.get('verified')}. It takes {', '.join(data.get('inputs') or [])} as input."}
            value = data
            for part in script['say'].split('.'):
                value = value.get(part) if isinstance(value, dict) else None
            return {'role': 'assistant', 'content': f"Per {script['args'].get('ref', 'the tool')}: {value}."}
        if data.get('status') == 'found':
            return {'role': 'assistant', 'content': f"The {data.get('column')} is {data.get('value_text')} ({data.get('receipt')})." + (' It is 7.77 in the older edition.' if self.invent else '')}
        return {'role': 'assistant', 'content': 'The table does not say.'}
