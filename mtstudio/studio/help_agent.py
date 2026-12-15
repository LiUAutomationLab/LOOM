"""The help bot's step loop: a light model does small, checkable steps, and the lookups the app already has do the knowing.

The corner helper answers questions about LOOM and the MT language (where is it, how do I, what is, which one): read only, and quick. Building or
changing the open model is the Chat panel's job (a big model with the design tools); the helper hands those over. So the helper is not a model that
answers from memory: it is a loop that

  1. looks things up:   the feature records by meaning and by words (every ribbon button, setting, behaviour, command and class, with where it is,
                        its steps, what it is for), and the written help (FAQ, tutorials, solved reports); the question's earlier turn when it is a
                        follow-up ("and how do I make it bigger?");
  2. lets the model judge which of the facts it found answer the question (a small model does that well: it picks numbers, it does not write);
  3. looks again with other words when none does (the model says what to look for), at most twice, instead of giving up after one try;
  4. writes the answer from the chosen facts (their own words, the place in the ribbon, the key, what to use instead), so nothing in it is invented;
  5. says "I could not find it" only when the lookups are used up.

Every answer names the records it rests on (`sources`, ids), so the page can link them and a wrong one can be traced. No model, or any failure:
`answer` returns None and the caller carries on with the search alone, as before.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

ROUNDS = 3              # look, then look again at most twice
FACTS = 8               # facts shown to the model in one round
SECONDS = 12.0          # the whole loop's budget (a warm 3B model takes well under 1 s a step)
FOR_PEOPLE = ('ribbon', 'setting', 'behaviour', 'class')   # what a person can use; 'command' and 'tool' records are the agents' command layer (parameter.add)
CORE_TABS = ('Solid', 'Sketch', 'Surface', 'Reference', 'Insert', 'Assemble')   # a button on one of these is the general one (Shell, not the Plastic tab's Shell)
MT_WORDS = re.compile(r'\b(mt|class|classes|module|modules|method|methods|parameter|parameters|type|types|loop|list|lists|syntax|code|declare|configuration|methodsignature|algorithm|outputs|steps|binding|expression|collection)\b', re.I)
JUDGE = ('You pick the facts that answer a question about LOOM, a CAD program. You get the question and numbered facts (buttons, settings, '
         'classes, help passages). Reply with JSON only: {"pick": [the numbers of the facts that answer it, best first, at most 2], "search": "<3 to 6 '
         'other words to look for, only when no fact answers it>"}. Pick a fact only when it says how to do what is asked, where it is, or what the '
         'thing asked about is. A fact about something else that shares a word is not an answer. Do not answer the question yourself.')


def _ollama(helper: dict, system: str, prompt: str, tokens: int = 120, seconds: float = 20.0) -> dict:
    """One JSON reply from the helper's model through Ollama's own API (context 4096, thinking off). {} on any failure or anything that is not JSON."""
    body = {'model': helper['model'], 'stream': False, 'think': False, 'format': 'json', 'keep_alive': '30m',
            'options': {'temperature': 0, 'num_predict': tokens, 'num_ctx': 4096},
            'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}]}
    try:   # (the request too: a malformed address raises while it is built)
        request = urllib.request.Request(helper['base_url'].rstrip('/').removesuffix('/v1') + '/api/chat', data=json.dumps(body).encode('utf-8'),
                                         headers={'Content-Type': 'application/json'}, method='POST')
        with urllib.request.urlopen(request, timeout=seconds) as response:
            text = (json.loads(response.read().decode('utf-8')).get('message') or {}).get('content') or ''
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except Exception:   # the model is optional: never let it break help
        return {}


# --- facts ------------------------------------------------------------------------------------------------------------------------------------

def _record_fact(row: dict) -> dict:
    from mtstudio.studio import feature_registry
    detail = row.get('detail') or {}
    if isinstance(detail, str):   # (an older registry kept it as text)
        detail = {}
    return {'id': row['id'], 'kind': row['kind'], 'name': row['name'], 'where': feature_registry.where(row), 'summary': (row.get('summary') or '').strip(),
            'use_when': (detail.get('use_when') or '').strip(), 'class': detail.get('class') or '', 'status': row.get('status') or 'built', 'keys': row.get('keys') or ''}


def _ribbon_record(passage: dict) -> dict | None:
    """The feature record of the button a ribbon passage is about: the passage names only its tab and group, the record its whole place."""
    from mtstudio.studio import feature_registry
    tab = passage['source'][len('Ribbon: '):].strip().lower()
    return next((row for row in feature_registry.load()['features'] if row['kind'] == 'ribbon' and row['name'] == passage['title']
                 and tab in [part.strip().lower() for part in feature_registry.where(row).split(' > ')]), None)


def _passage_fact(row: dict) -> dict:
    record = _ribbon_record(row) if row['source'].startswith('Ribbon: ') else None
    if record:
        return _record_fact(record)
    return {'id': f"help:{row['source']}#{row['title']}", 'kind': 'passage', 'name': row['title'], 'where': row['source'], 'summary': row['text'],
            'source': row['source'], 'passage': row}


def gather(root: Path, query: str, base_url: str) -> list[dict]:
    """The facts for a query, best first: the feature records (by meaning and words) and the written help, merged, copies folded."""
    from mtstudio.studio import studio_help, studio_record_answer
    facts, seen = [], set()
    try:
        records = studio_record_answer.retrieve(base_url, query, limit=FACTS)
    except Exception:
        records = []
    try:
        passages = studio_help.search(root, query, limit=4, relaxed=True, near=True)
    except Exception:
        passages = []
    # a passage written for the question (an FAQ entry whose title covers it) first, then records and passages in turn
    written = [row for row in passages if row['source'].startswith(('FAQ', 'Solved report')) and row.get('title_cover', 0) >= 0.5 and row.get('cover', 0) >= 0.6]
    queue = [('passage', row) for row in written]
    others = [row for row in passages if row not in written]
    for position in range(max(len(records), len(others))):
        if position < len(records):
            queue.append(('record', records[position]))
        if position < len(others):
            queue.append(('passage', others[position]))
    if MT_WORDS.search(query):   # a question about the language: the MT guides and the class catalogue know it, as written
        queue = _language_facts(root, query) + queue
    with_twins = []   # a button found on one tab brings its namesakes on the others (the search found only the Plastic tab's Shell, never the Solid tab's)
    for kind, row in queue:
        with_twins.append((kind, row))
        if kind == 'record' and row['kind'] == 'ribbon':
            with_twins.extend(('record', twin) for twin in _twins(row))
    for kind, row in with_twins:
        if kind == 'record' and row['kind'] not in FOR_PEOPLE:
            continue
        fact = row if kind == 'fact' else _record_fact(row) if kind == 'record' else _passage_fact(row)
        key = (fact['name'].lower(), fact['summary'][:80].lower())
        if key in seen:
            continue
        seen.add(key)
        facts.append(fact)
    # of two buttons with the same name, the one on a main tab first
    order = {id(fact): position for position, fact in enumerate(facts)}
    found = list(facts)   # (a list being sorted is empty to its own key function: rank reads this copy)
    def rank(fact):
        twins = [other for other in found if other['name'].lower() == fact['name'].lower() and other['kind'] == 'ribbon']
        core = fact['kind'] == 'ribbon' and any(f' > {tab} > ' in fact['where'] for tab in CORE_TABS)
        first = min(order[id(other)] for other in twins) if len(twins) > 1 else order[id(fact)]
        return (first, not core, order[id(fact)])
    facts.sort(key=rank)
    return facts[:FACTS + 2]


def _twins(row: dict) -> list:
    from mtstudio.studio import feature_registry
    data = feature_registry.load()
    return [other for other in data['features'] if other['kind'] == 'ribbon' and other['name'] == row['name'] and other['id'] != row['id']][:3]


# Plain ways of saying what a command does: added to what is looked up (the words themselves share nothing with the command's name)
SAYINGS = ((r'\b(twice|half|double|bigger|larger|smaller|shrink|enlarge)\b|\bas big\b', 'scale'),
           (r'\bmany times\b|\bin (a )?(row|line)\b|\bcop(y|ies) .*\b(row|line)\b', 'linear pattern'),
           (r'\b(round|around) (a |the )?(circle|axis|centre|center|middle)\b|\bbolt circle\b', 'circular pattern'),
           (r'\bhollow\b', 'shell'), (r'\bround (off )?(the )?(edges?|corners?)\b', 'fillet'), (r'\bbevel\b', 'chamfer'))
NAMING = re.compile(r'\b(wizard|button|tool|tab|command|feature|mode|panel|menu|setting)\b', re.I)


def _named_words(question: str) -> set:
    """The words that name the thing asked about and that the app never uses: a capitalised name (Fluxor, Turbo, the AI of "AI render"), words before
    "wizard/button/tool/tab", and any word no help, button or class has (quantum, hyperboloid, poem). The answer must contain them, or the thing is not
    in LOOM: the loop gave "Hole wizard" for "the Quantum Mesh Wizard" and "Laser kerf DXF" for "the Laser Etch wizard"."""
    from mtstudio.studio import studio_help
    counts = studio_help._spelling()[0]
    words = re.findall(r"[A-Za-z][A-Za-z0-9-]*", question)
    named = set()
    for position, word in enumerate(words):
        low = word.lower()
        if low in studio_help.STOP or low in GENERIC or len(low) < 2:
            continue
        unknown = low not in counts and not studio_help._canon(low) in counts
        capital = position > 0 and (word[0].isupper() or word.isupper()) and low not in ('mt', 'i')
        before_name = position + 1 < len(words) and NAMING.match(words[position + 1]) and not studio_help._canon(low) in counts
        if unknown or (capital and not any(low in name.split() for name in _app_names_lower())) or before_name:
            named.add(low)
    return named


def _app_names_lower() -> list:
    from mtstudio.studio import studio_help
    return [name for name in studio_help._whole_names()]


GENERIC = frozenset('loom make made use used using how what where which part parts model models thing things way create add get do does file '
                    'design work one new want need show help like'.split())


def _shares_a_word(question: str, fact: dict) -> bool:
    """A sanity check on the model's pick: the fact must share a real word with the question (folded: holes/hole, drawing/draw). A small model picked
    "Edit: edit the document as MT source" for "how do I write a for loop in MT"; nothing in it but the generic MT is about the question."""
    from mtstudio.studio import studio_help
    asked = {word for word in studio_help._words(question) if word not in GENERIC and len(word) > 2}
    if not asked:
        return True
    have = set(studio_help._words(' '.join((fact['name'], fact['summary'][:600], fact.get('use_when', ''), fact.get('class', '')))))   # (not its place: the tab "Write" is no answer to "write a loop")
    return bool(asked & have)


def _language_facts(root: Path, query: str) -> list:
    """For a question about the MT language: the guides' passages on it (mt.grammar) and the classes that do it (mt.find_class), as facts."""
    from mtstudio.harness import tools
    from mtstudio.harness import mt_tools, app_tools  # noqa: F401  (importing registers the tools)
    out = []
    try:
        context = tools.ToolContext(root)
        grammar = tools.call('mt.grammar', context, {'topic': query, 'limit': 3})
        for row in (grammar['data']['passages'] if grammar.get('ok') else [])[:3]:
            out.append(('fact', {'id': f"guide:{row.get('heading', '')}", 'kind': 'passage', 'name': row.get('heading', 'MT guide'), 'where': 'MT guide',
                                 'summary': ' '.join(str(row.get('text', '')).split())[:600], 'source': 'MT guide', 'passage': {'title': row.get('heading', ''), 'source': 'MT guide', 'text': row.get('text', '')}}))
        found = tools.call('mt.find_class', context, {'query': query, 'limit': 2})
        for row in (found['data']['matches'] if found.get('ok') else [])[:2]:
            out.append(('fact', {'id': row['qualified_name'], 'kind': 'class', 'name': row['qualified_name'], 'where': 'library class', 'summary': row.get('summary', ''),
                                 'use_when': '', 'class': row['qualified_name'], 'status': 'built', 'keys': ''}))
    except Exception:
        pass
    return out


def _card(number: int, fact: dict) -> str:
    """A fact as the model sees it: short, with what it is, where it is and what it does."""
    what = {'ribbon': 'button', 'setting': 'setting', 'class': 'library class', 'behaviour': 'how the app behaves', 'command': 'command',
            'passage': 'help'}.get(fact['kind'], fact['kind'])
    text = f"[{number}] {fact['name']} ({what}; {fact['where']}): {fact['summary'][:260]}"
    if fact.get('use_when'):
        text += f" Use when: {fact['use_when'][:140]}"
    if fact.get('status') not in ('', 'built', None) and fact['kind'] != 'passage':
        text += f" Status: {fact['status']}"
    return text


# --- the loop ---------------------------------------------------------------------------------------------------------------------------------

def _follow_up(question: str, history: list) -> str:
    """A follow-up leans on the turn before ("and how do I make it bigger?"): the query gets that turn's subject."""
    from mtstudio.studio import studio_help
    if not history:
        return question
    leans = studio_help._FOLLOW_UP.match(question.strip()) or (studio_help._LEANS_ON.search(question) and len(studio_help._content_words(question)) <= 4)
    if not leans:
        return question
    last = history[-1] or {}
    subject = str(last.get('title') or last.get('question') or '').strip()
    return f'{question} ({subject})' if subject else question


def answer(root: Path, question: str, helper: dict | None, history: list | None = None, seconds: float = SECONDS) -> dict | None:
    """The loop's reply, or None (no model, nothing found, or out of time): see the module's docstring."""
    if not helper or not question.strip():
        return None
    started = time.monotonic()
    base_url = helper['base_url']
    from mtstudio.studio import studio_help
    question = studio_help.respell(question)[0]   # the lookups and the model see the app's own words (meassure: measure); the page shows the reading
    query = _follow_up(question, history or [])
    query += ''.join(f' ({term})' for pattern, term in SAYINGS if re.search(pattern, question, re.I) and term not in question.lower())
    named = _named_words(question)
    asked, tried = [query], []
    for round_number in range(ROUNDS):
        facts = [fact for fact in gather(root, query, base_url) if fact['id'] not in {f['id'] for f in tried}] or []
        if facts:
            prompt = f"Question: {question}\n" + (f"(It follows on from: {query[len(question):].strip(' ()')})\n" if query != question else '') + \
                     'Facts:\n' + '\n'.join(_card(number, fact) for number, fact in enumerate(facts[:FACTS], 1))
            verdict = _ollama(helper, JUDGE, prompt, seconds=max(3.0, seconds - (time.monotonic() - started)))
            picked = [fact for fact in (facts[number - 1] for number in _numbers(verdict.get('pick'), len(facts[:FACTS]))) if _shares_a_word(question, fact)]
            if picked and named and not _names(picked[0], named):
                return _not_in_app(question, named, picked[0])   # the thing asked for by name is not this one
            if picked:
                return _reply(question, picked, facts, asked)
            tried.extend(facts[:FACTS])
            again = ' '.join(str(verdict.get('search') or '').split())[:80]
        else:
            again = ''
        if time.monotonic() - started > seconds or round_number == ROUNDS - 1:
            break
        query = again if again and again.lower() not in {q.lower() for q in asked} else None
        if not query:
            break
        asked.append(query)
    return None


def _names(fact: dict, named: set) -> bool:
    from mtstudio.studio import studio_help
    have = {word.lower() for word in re.findall(r'[A-Za-z][A-Za-z0-9-]*', ' '.join((fact['name'], fact['summary'][:400], fact.get('class', ''))))}
    have |= {studio_help._canon(word) for word in have}
    return all(word in have or studio_help._canon(word) in have for word in named)


def _not_in_app(question: str, named: set, nearest: dict) -> dict:
    """LOOM has no such thing: say so, with the nearest real one (not as the answer)."""
    asked = re.search(r'(?:the |a |an )?((?:[A-Za-z0-9-]+ ){0,3}(?:%s)(?: [A-Za-z0-9-]+)?)' % '|'.join(re.escape(word) for word in sorted(named, key=len, reverse=True)), question, re.I)
    thing = asked.group(1).strip() if asked else ' '.join(sorted(named))
    where = '' if nearest['kind'] == 'passage' else f' ({nearest["where"]})'
    return {'mood': 'confused', 'kind': 'gap', 'title': 'There is no such thing in LOOM', 'answer': f'LOOM has no {thing}. The nearest it has: {nearest["name"]}{where}.',
            'sources': [{'kind': 'feature' if nearest['kind'] != 'passage' else 'help', 'ref': nearest['id'], 'title': nearest['name']}], 'question': question,
            'confidence': 'none', 'can_reword': False, 'by_agent': True}


def _numbers(value, count: int) -> list[int]:
    out = []
    for item in value if isinstance(value, list) else [value]:
        try:
            number = int(item)
        except (TypeError, ValueError):
            continue
        if 1 <= number <= count and number not in out:
            out.append(number)
    return out[:2]


# --- the answer, from the facts' own words -----------------------------------------------------------------------------------------------------

def _say(fact: dict) -> str:
    name, where, summary = fact['name'], fact['where'], fact['summary'].strip()
    if fact['kind'] == 'passage':
        text = summary if fact['source'].startswith(('FAQ', 'Solved report')) or len(summary) < 420 else summary[:420].rsplit(' ', 1)[0] + '…'
        return re.sub(r'\s*Also asked as:[^.]*\.', '', text).strip()
    if fact.get('status') not in ('', 'built', None):
        lead = str(fact['status']).split(':', 1)[0].lower()
        if lead.startswith(('planned', 'gap', 'open', 'todo')):
            return f'{name} is not in LOOM yet ({fact["status"]}).'
    if fact['kind'] == 'ribbon':
        text = f'Use **{name}**: {where}. {summary}'
    elif fact['kind'] == 'setting':
        text = f'**{name}** is a setting: {where}. {summary}'
    elif fact['kind'] == 'class':
        text = f'**{name}** is a library class: {summary}'
    else:
        text = f'**{name}** ({where}): {summary}'
    if fact.get('use_when'):
        text += f' Use it when {fact["use_when"][0].lower() + fact["use_when"][1:]}'
    return text.strip()


def _reply(question: str, picked: list, facts: list, asked: list) -> dict:
    from mtstudio.studio import studio_help
    best = picked[0]
    text = _say(best)
    if len(picked) > 1 and picked[1]['name'] != best['name']:
        other = picked[1]
        text += f'\n\nAlso: **{other["name"]}**' + (f' ({other["where"]})' if other['kind'] != 'passage' else f': {_say(other)[:200]}')
    sources = [{'kind': 'feature' if fact['kind'] != 'passage' else 'help', 'ref': fact['id'], 'title': fact['name']} for fact in picked]
    reply = {'mood': 'happy', 'kind': 'answer', 'title': best['name'], 'answer': text, 'read': ', '.join(fact['where'] if fact['kind'] == 'passage' else fact['id'] for fact in picked),
             'sources': sources, 'question': question, 'confidence': 'medium', 'can_reword': False, 'by_agent': True, 'looked_for': asked}
    if best['kind'] == 'passage':
        reply['tutorial'] = studio_help._tutorial_of(best['passage'])
        if best['source'].startswith(('FAQ', 'Solved report')):
            reply['confidence'] = 'high'
    return reply
