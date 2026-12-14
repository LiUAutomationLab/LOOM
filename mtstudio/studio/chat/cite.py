"""Citations in the Chat's answers: each tool result the model reads is numbered ("[Source 2: Measure the model]"), the model puts
[2] after a claim that rests on it, and the panel turns [2] into a link that opens that result. Module names in backticks are
links too (the panel finds them in the file), so a claim about the source points at its line without numbers.

A number the turn never gave out is removed from the answer, so a citation in the panel always opens something real."""
import re

PROMPT = """
Citations: every tool result above starts with [Source N: what it is]. When a sentence states a number, a name or a
finding taken from a tool result, end the sentence with its marker, e.g. "It weighs 2.4 kg [2]." or "[1][3]" for two.
Cite only numbers that appear in a Source line of this turn; never invent one. The MT source in these instructions is not a
numbered result: for a fact read there, write the module or parameter name in backticks (`basePlate`) instead of a citation, so
the person can click through to it. Do not add a list of sources at the end."""

# [3] or [1, 2] or [1][2]; not a markdown link "[1](...)", not an index "x[1]"; "[1][3]" is two, at most two digits
CITE = re.compile(r'(?<![\w`])\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\](?!\()')
_FENCE = re.compile(r'^\s*```')
_SPACED = re.compile(r'([ \t]*)' + CITE.pattern)
# a citation of the source text itself ("[MT-SOURCE]", "[source]"): not a numbered result, so nothing to open (seen with qwen3.8, 2026-12-07)
_NAMED = re.compile(r'[ \t]*\[(?:mt[- ]?source|source(?: text| code)?|the source)\](?!\()', re.I)


def _keep(match, count):
    valid = [n for n in _numbers(match.group(2)) if 1 <= n <= count]
    return f"{match.group(1)}[{', '.join(map(str, valid))}]" if valid else ''


def marker(number, label):
    """The line in front of a tool result that the model cites it by."""
    return f'[Source {number}: {label}]\n'


def _numbers(group):
    return [int(part) for part in group.split(',')]


def clean_citations(reply, count):
    """The reply with every citation of a source the turn does not have taken out (and the space before it), code blocks left as they are."""
    if not reply or '[' not in str(reply):
        return reply
    out, fenced = [], False
    for line in str(reply).split('\n'):
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            line = _NAMED.sub('', _SPACED.sub(lambda match: _keep(match, count), line))
        out.append(line)
    return '\n'.join(out)


def cited(reply):
    """The source numbers a reply cites, in the order first cited."""
    seen = []
    fenced = False
    for line in str(reply or '').split('\n'):
        if _FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        for match in CITE.finditer(line):
            for number in _numbers(match.group(1)):
                if number not in seen:
                    seen.append(number)
    return seen


def without_marker(content):
    """A tool message's result without its [Source N: ...] line (for code and tests that read the result itself)."""
    text = str(content or '')
    return text.split('\n', 1)[1] if text.startswith('[Source ') and '\n' in text else text
