"""What the Chat keeps between conversations: a short title for each conversation, the person's standing instructions
for a project, and the facts they asked it to remember. Pure helpers; chat/service.py stores them in the chat database."""
import re

TITLE_LENGTH = 48
_POLITE = re.compile(r"^(?:(?:hi|hello|hey|ok|okay|so|please|pls)[,!.]?\s+)*(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|please\s+|i\s+(?:want|would like|need)\s+(?:you\s+)?to\s+|i'?d\s+like\s+(?:you\s+)?to\s+)?", re.I)
# "note" alone starts as many requests as facts ("Note the hole on the left is too small, move it ..."): only "note that" and "note:" keep one
# (audit CS-013)
_REMEMBER = re.compile(r"^\s*(?:please\s+)?(?:(?:remember|keep in mind)\s*(?:that|:|,)?|note\s*(?:that|:))\s+(?P<fact>.+)$|^\s*from now on,?\s+(?P<rule>.+)$", re.I | re.S)
# where a remembered fact ends and a request begins: the next sentence, or a clause that starts with a request ("..., now make the holes
# 8 mm", "...; move it 10 mm right"), which is the turn's own work, not a fact to keep in every later prompt
_REQUEST_CLAUSE = re.compile(r"(?:(?<=[.!?])\s+\S|\s*[,;:]\s*(?:and\s+)?(?:then\s+|now\s+|so\s+|please\s+)*(?:make|move|change|set|add|remove|"
                             r"delete|put|use|increase|decrease|reduce|drill|cut|fillet|chamfer|round|extend|shorten|widen|build|create|"
                             r"insert|replace|rename|give|show|tell|look|check|measure|now|then)\b|\s+(?:and\s+)?(?:then|now)\s+(?:make|move|"
                             r"change|set|add|remove|delete|put|use|drill|cut|build|create)\b)", re.I)
MAX_FACTS = 40
MAX_FACT = 300
MAX_INSTRUCTIONS = 4000


def auto_title(question):
    """A conversation's title from its first question: the polite opening dropped, cut at a word, capitalised."""
    text = ' '.join(str(question or '').split())
    text = _POLITE.sub('', text).strip(' ?.!') or text.strip(' ?.!')
    if len(text) > TITLE_LENGTH:
        cut = text[:TITLE_LENGTH + 1].rsplit(' ', 1)[0]
        text = (cut if len(cut) > TITLE_LENGTH // 2 else text[:TITLE_LENGTH]).rstrip(',;:-') + '…'
    return text[:1].upper() + text[1:] if text else 'New chat'


# The welcome suggestions and other openings that say nothing about what a conversation becomes: of 60 real conversations, the
# titled ones were mostly "How heavy is it" (three times) and "What is this"
_GENERIC = re.compile(r"^(?:how (?:heavy|big|much does it weigh)|what(?:'s| is| does) (?:this|it)|which (?:parts|parameters|sizes)|look at it|"
                      r"what are you|hi|hello|hey|help)\b", re.I)


def generic_question(question):
    """True for an opening that would make a poor title: a welcome suggestion, a greeting, or three words or fewer."""
    text = _POLITE.sub('', ' '.join(str(question or '').split())).strip(' ?.!')
    return bool(_GENERIC.match(text)) or len(text.split()) <= 3


def remembered_fact(question):
    """The fact in "remember that ...", "note: ..." or "from now on ..."; None for any other message."""
    found = _REMEMBER.match(_POLITE.sub('', str(question or '').strip()))   # "Could you please remember that ..." too
    if not found:
        return None
    fact = ' '.join((found.group('fact') or found.group('rule') or '').split()).rstrip()
    cut = _REQUEST_CLAUSE.search(fact)
    if cut:   # keep the fact, not the request that follows it in the same message
        fact = fact[:cut.start()].rstrip(' ,;:-')
    if found.group('rule'):
        fact = 'From now on, ' + fact
    if len(fact) < 3 or fact.endswith('?'):
        return None
    return fact[:MAX_FACT]


# "forget that ...", "stop remembering ...": the strong forms are always about memory; a bare "forget ..." ("forget the fillet, make it
# thicker") is about memory only when it names a remembered fact, so chat/service.py runs the turn as usual when nothing matches
_FORGET = re.compile(r"^\s*(?:please\s+)?(?:(?P<strong>forget\s+(?:that|the\s+fact(?:\s+that)?|:)|stop\s+remembering|(?:don'?t|do\s+not)\s+remember|unremember)"
                     r"|forget(?:\s+about)?)[\s:,]+(?:(?:that|about)\s+)?(?P<fact>.+)$", re.I | re.S)
_WORDS = re.compile(r'[^0-9a-z]+')
_KEYED = re.compile(r'^\s*(?:the\s+)?(?P<subject>[^=:]{1,60}?)\s*(?:\b(?:is|are|should\s+be|must\s+be|equals)\b|=|:)\s*(?P<value>\S.*)$', re.I | re.S)
_NOT_SUBJECTS = {'this', 'it', 'that', 'there', 'he', 'she', 'they', 'we', 'what', 'which', 'who', 'here'}
_SMALL = {'the', 'a', 'an', 'is', 'are', 'be', 'of', 'in', 'on', 'to', 'and', 'or', 'for', 'with', 'that', 'this', 'it', 'we', 'our', 'mm', 'about'}
FORGET_SHOWN = 5   # the oldest unused facts the Project memory page suggests forgetting when the project is at MAX_FACTS


def normal(text):
    """The form two facts are compared in: lower case, punctuation and spacing ignored (as harness/fact_proposals.py key)."""
    return _WORDS.sub(' ', str(text or '').lower()).strip()


def fact_key(text):
    """What a fact is about, when it says "<subject> is <value>": 'sizeX is 20 mm' and 'The sizeX = 30' are both 'sizex'. None for a
    fact without one ("we use M6 screws everywhere", "From now on, ..."), so it is only ever a duplicate of the same text."""
    found = _KEYED.match(' '.join(str(text or '').split()))
    if not found or str(text).lower().startswith('from now on'):
        return None
    subject = normal(found.group('subject'))
    subject = re.sub(r'^(?:the|a|an|our)\s+', '', subject)
    words = subject.split()
    if not words or len(words) > 6 or subject in _NOT_SUBJECTS:
        return None
    return subject


def forget_request(question):
    """(what to forget, strong) for "forget that ...", "stop remembering ...", "forget ..."; None for any other message. A strong form is
    answered even when nothing matches; a bare "forget ..." only when it names a remembered fact."""
    found = _FORGET.match(_POLITE.sub('', str(question or '').strip()))
    if not found:
        return None
    text = ' '.join(found.group('fact').split()).strip(' .!"“”\'')
    if len(text) < 2 or text.endswith('?'):
        return None
    return text, bool(found.group('strong'))


def _content(text):
    return {word for word in normal(text).split() if word not in _SMALL}


def best_match(memory, query):
    """The remembered fact `query` names: (fact, others) where `fact` is None when none matches well enough, or when several match as well
    (then `others` lists them, so the Chat asks which). Exact text first, then the same subject, then most of the query's words."""
    query_norm, query_key, words = normal(query), fact_key(query), _content(query)
    scored = []
    for item in memory:
        text = item.get('text') or ''
        if normal(text) == query_norm:
            score = 3.0
        elif query_key and fact_key(text) == query_key and normal(text).endswith(normal(_KEYED.match(query).group('value'))):
            score = 2.5   # "the sizeX is 20" for "sizeX is 20 mm" written differently
        elif fact_key(text) and fact_key(text) in (query_norm, query_key):
            score = 2.0   # "forget sizeX": the fact about sizeX
        else:
            score = len(words & _content(text)) / len(words) if words else 0.0
            if score < 0.6:
                continue
        scored.append((score, item))
    if not scored:
        return None, []
    top = max(score for score, _ in scored)
    best = [item for score, item in scored if score == top]
    if len({normal(item.get('text')) for item in best}) == 1:   # the same fact kept twice in other spellings: the older one goes
        return best[0], []
    return None, best


def duplicate_groups(memory):
    """Facts that look like the same thing said twice: the same text in another spelling, or the same subject ("sizeX is 20 mm", later
    "sizeX is 30 mm"). Each group {key, keep, drop}: the newest (last in the list) is kept, the older ones would go on Merge."""
    groups = {}
    for index, item in enumerate(memory):
        text = item.get('text') or ''
        key = fact_key(text) or 'text:' + normal(text)
        groups.setdefault(key, []).append(item)
    return [{'key': key, 'keep': items[-1], 'drop': items[:-1]} for key, items in groups.items() if len(items) > 1]


def forget_suggestions(memory, limit=FORGET_SHOWN):
    """The oldest unused facts, for when the project is at MAX_FACTS: never used first, then the longest unused, then the oldest added."""
    order = sorted(enumerate(memory), key=lambda pair: (pair[1].get('used') or '', pair[1].get('at') or '', pair[0]))
    return [item for _, item in order[:limit]]


def facts_used(memory, *texts):
    """The ids of the facts a turn used: its question or reply names the fact's subject, or at least two of its words (of four letters or
    more). Every fact is in every prompt, so being in the prompt says nothing; being talked about does."""
    said = ' ' + normal(' '.join(str(text or '') for text in texts)) + ' '
    found = []
    for item in memory:
        key = fact_key(item.get('text'))
        words = [word for word in _content(item.get('text')) if len(word) >= 4]
        if (key and f' {key} ' in said) or sum(f' {word} ' in said for word in words) >= min(2, len(words) or 2):
            found.append(item.get('id'))
    return [fact_id for fact_id in found if fact_id]


def notes_prompt(notes):
    """The block added to the model's instructions: the project's standing instructions, then the remembered facts."""
    if not notes:
        return ''
    text = ''
    instructions = (notes.get('instructions') or '').strip()
    if instructions:
        text += ('\n\nThe person\'s standing instructions for this project. Follow them unless the message asks otherwise '
                 '(they never override the rules above about the MT source or the tools):\n' + instructions[:MAX_INSTRUCTIONS])
    facts = [row['text'] for row in notes.get('memory') or [] if row.get('text')]
    if facts:
        text += '\n\nFacts the person asked you to remember (use them when they apply):\n' + '\n'.join(f'- {fact}' for fact in facts[:MAX_FACTS])
    return text


def snippet(text, query, width=90):
    """The part of a long text around the first match of the query, for the search results."""
    text = ' '.join(str(text or '').split())
    at = text.lower().find(query.lower())
    if at < 0:
        return text[:width] + ('…' if len(text) > width else '')
    start = max(0, at - width // 3)
    end = min(len(text), start + width)
    return ('…' if start else '') + text[start:end] + ('…' if end < len(text) else '')
