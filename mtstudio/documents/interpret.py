"""Level 3: proposals read out of translated text (docs/architecture/MT_DOCUMENTS.md §14.6, §14.7).

A sentence that says shall, must or should becomes a *proposed requirement*. In a message, a sentence that says someone accepts,
agrees, approves or confirms becomes a *proposed decision*. Either may carry a `limit` when the sentence bounds a quantity in a unit
the harness knows ("up to 32 kg", "Ra <= 3,2 µm"). Nothing here decides what a sentence means: a proposal has no check, confidence 0.5
and review state `extracted`, and it quotes the sentence it came from word for word, so `verify` can confirm it.

The rules are a stand-in with a fixed interface: a model-based interpreter can replace `propose` later and its output still has to
pass the same quote check. Nothing here calls a model.
"""
from __future__ import annotations

import re

from mtstudio.harness import units

SENTENCE = re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9"(ÅÄÖ])')
MODAL = re.compile(r'\b(shall|must|should)\b', re.I)
DECISION = re.compile(r"\b(we|i|they|you)\s+(?:can\s+|could\s+|will\s+|would\s+|hereby\s+)?(accept|agree|approve|confirm|allow|waive|reject|decline|decided?)\b"
                      r"|\b(?:is|are|was|were)\s+(?:hereby\s+)?(?:approved|accepted|agreed|confirmed|rejected|declined)\b|\bgo ahead\b|\bapproved\b", re.I)
NATIVE_ID = re.compile(r'^\s*\(?([A-Z]{1,6}-?\d+(?:\.\d+)*)\)?[:.)\s]\s*')
NUMBER = re.compile(r'(?<![\w.,])(\d+(?:[.,]\d+)?)\s*([A-Za-zµμ°%][A-Za-z0-9µμ°%/²³]*)')
OPERATORS = (   # (what the sentence says before the number, the symbols that mean the same, the operator)
    (r'no\s+more\s+than|not\s+(?:to\s+)?exceed(?:ing)?|up\s+to|at\s+most|maximum(?:\s+of)?|max\.?', r'≤|<=', '<='),
    (r'less\s+than|lower\s+than|under|below', r'<', '<'),
    (r'no\s+less\s+than|at\s+least|minimum(?:\s+of)?|min\.?', r'≥|>=', '>='),
    (r'more\s+than|greater\s+than|higher\s+than|over|above', r'>', '>'),
    (r'exactly|equal\s+to|equals?', r'=', '=='),
)
OPERATOR_BEFORE = [(re.compile(rf'(?:(?<![A-Za-z])(?:{words})|{symbols})\s*(?:of\s+)?$', re.I), op) for words, symbols, op in OPERATORS]


DEFAULT = re.compile(r"\b(?:if\s+not\s+(?:stated|specified|otherwise)|if\s+not,|unless\s+otherwise\s+(?:stated|specified|noted|agreed)|by\s+default|otherwise,?\s[^.]{0,60}\bshall\s+apply)", re.I)


def quantity_limit(sentence: str) -> dict | None:
    """The first bound a sentence states, as {op, value, unit}: 'up to 32 kg' gives <= 32 kg. None when it states none."""
    for match in NUMBER.finditer(sentence):
        unit = match.group(2)
        if not units.known(unit):
            continue
        before = sentence[max(0, match.start() - 30):match.start()].rstrip()
        for pattern, operator in OPERATOR_BEFORE:
            if pattern.search(before):
                return {'op': operator, 'value': float(match.group(1).replace(',', '.')), 'unit': units.label(unit)}
    return None


def sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE.split(' '.join(text.split())) if part.strip()]


def propose(text: str, locator: dict, *, conversation: bool = False) -> list[dict]:
    """Proposed blocks for the sentences of one paragraph. Each carries `quote`, the sentence word for word."""
    found = []
    for sentence in sentences(text):
        modal = MODAL.search(sentence)
        native = NATIVE_ID.match(sentence)
        limit = quantity_limit(sentence)
        base = {'statement': sentence, 'quote': sentence, 'limit': limit, 'locator': dict(locator), 'confidence': 0.5, 'review': 'extracted', 'default': bool(DEFAULT.search(sentence))}
        if modal:
            word = modal.group(1).lower()
            title = sentence[native.end():] if native else sentence
            found.append({**base, 'kind': 'requirement', 'modality': 'shall' if word in {'shall', 'must'} else 'should',
                          'title': title if len(title) <= 100 else title[:97].rstrip() + '...', 'native': native.group(1) if native else None})
        elif conversation and DECISION.search(sentence):
            found.append({**base, 'kind': 'decision', 'text': sentence, 'quotes': True})
    return found


def apply(blocks: list, *, conversation: bool = False) -> int:
    """Add proposals after each paragraph of an outline (in place). Returns how many were added."""
    count = 0
    index = 0
    while index < len(blocks):
        block = blocks[index]
        inside = conversation or block['kind'] == 'message'
        if block['kind'] in {'section', 'message', 'list'}:
            count += apply(block['children'], conversation=inside)
        elif block['kind'] == 'paragraph':
            added = propose(block['text'], block.get('locator', {}), conversation=conversation)
            blocks[index + 1:index + 1] = added
            index += len(added)
            count += len(added)
        index += 1
    return count
