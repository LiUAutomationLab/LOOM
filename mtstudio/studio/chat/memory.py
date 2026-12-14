"""What the Chat keeps between conversations: a short title for each conversation, the person's standing instructions
for a project, and the facts they asked it to remember. Pure helpers; chat/service.py stores them in the chat database."""
import re

TITLE_LENGTH = 48
_POLITE = re.compile(r"^(?:(?:hi|hello|hey|ok|okay|so|please|pls)[,!.]?\s+)*(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|please\s+|i\s+(?:want|would like|need)\s+(?:you\s+)?to\s+|i'?d\s+like\s+(?:you\s+)?to\s+)?", re.I)
_REMEMBER = re.compile(r"^\s*(?:please\s+)?(?:remember|note|keep in mind)\s*(?:that|:|,)?\s+(?P<fact>.+)$|^\s*from now on,?\s+(?P<rule>.+)$", re.I | re.S)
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
    if found.group('rule'):
        fact = 'From now on, ' + fact
    if len(fact) < 3 or fact.endswith('?'):
        return None
    return fact[:MAX_FACT]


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
