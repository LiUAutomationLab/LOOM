"""Writing a list of a module again with only its changed entries touched (sketcher audit, 2026-12-24).

The sketch editor hands back every statement of a sketch. Written from scratch, the list lost each `// comment` inside it and its line layout, also when
nothing had changed. `merged_list` keeps the text of the old list: an entry that stays keeps its line and its comment, a changed one its comment, a
removed one takes its own comment with it. A comment above several entries is a heading of the rest too, and stays (as `_line_cut` does for modules).
"""
from __future__ import annotations

import json
import re

from mtstudio.language.mt_source_document import mask, quoted_text

NUMBERED = re.compile(r'(?<![\w.])([-+]?[#@%])(\d+)')      # an entry of the dimensions (#), angles (@) or counts (%) list
DRAWN = frozenset('point line arc circle ellipse spline bspline conic axis rect rectangle slot polygon text fillet chamfer'.split())


def entries(text: str) -> tuple[list[dict], str] | None:
    """([{lead, text, trail}], tail) of a list literal: what stands before each entry, the entry, and the comment behind it on its line; `tail` is what is
    left before the closing bracket. None when the text is not a plain list."""
    masked = mask(text)
    if not text.startswith('[') or not text.endswith(']') or len(text) < 2:
        return None
    # a string is blank in the mask: an entry's text is found from the commas outside brackets, then trimmed of the comments round it
    commas, depth = [], 0
    for at, char in enumerate(masked[1:-1], 1):
        if char in '([{':
            depth += 1
        elif char in ')]}':
            depth -= 1
            if depth < 0:
                return None
        elif char == ',' and depth == 0:
            commas.append(at)
    bounds = [0, *commas, len(text) - 1]
    out, tail = [], ''
    for index, (left, right) in enumerate(zip(bounds, bounds[1:])):
        piece = text[left + 1:right]
        start, end = _core(piece)
        if start == end:
            if index != len(bounds) - 2:
                return None      # two commas in a row
            tail = piece      # nothing after the last comma, or an empty list
            break
        out.append({'lead': piece[:start], 'text': piece[start:end], 'trail': piece[end:]})
    if out and not tail:
        out[-1]['trail'], tail = _own_line(out[-1]['trail'])
    for before, row in zip(out, out[1:]):      # the comment behind the comma, on the same line, is the entry's before it
        behind, row['lead'] = _own_line(row['lead'])
        before['trail'] += behind
    if tail and out and not out[-1]['trail'].strip():
        behind, tail = _own_line(tail)
        out[-1]['trail'] += behind
    for row in out:
        row['trail'] = row['trail'].rstrip()
    return out, tail


def _core(piece: str) -> tuple[int, int]:
    """Where the entry itself starts and ends in the text between two commas: without the space and the comments round it."""
    start, end, at = None, 0, 0
    while at < len(piece):
        if piece.startswith('//', at):
            stop = piece.find('\n', at)
            at = len(piece) if stop < 0 else stop
        elif piece.startswith('/*', at):
            stop = piece.find('*/', at)
            at = len(piece) if stop < 0 else stop + 2
        elif piece[at].isspace():
            at += 1
        else:
            start = at if start is None else start
            if piece[at] == '"':
                at += 1
                while at < len(piece) and piece[at] != '"':
                    at += 2 if piece[at] == '\\' else 1
            at += 1
            end = at
    return (0, 0) if start is None else (start, end)


def _own_line(gap: str) -> tuple[str, str]:
    """(a comment that ends the line, the rest) of the text between two entries. With no comment there, everything is the rest."""
    line = re.match(r'[^\n]*', gap)[0].rstrip('\r')
    words = line.strip()
    if words.startswith('//') or words.startswith('/*') and words.endswith('*/') and len(line) < len(gap):
        return line, gap[len(line):]
    return '', gap


def _value(text: str) -> str:
    """An entry as compared: a statement without its quotes, an expression without its spaces."""
    text = text.strip()
    return quoted_text(text[1:-1]) if len(text) > 1 and text[0] == text[-1] == '"' else re.sub(r'\s+', '', text)


def pairs(old: list[str], new: list[str]) -> dict[int, int]:
    """{number of a new entry: number of the old entry it is}: the same statement first (whatever number its size has now), then the same shape or
    point moved."""
    plain = lambda text: NUMBERED.sub(r'\1', text)
    out, left = {}, {}
    for index, text in enumerate(old):
        left.setdefault(text, []).append(index)
    for index, text in enumerate(new):
        if left.get(text):
            out[index] = left[text].pop(0)
    for key in (plain, _drawn, _size):
        rest, taken = {}, set(out.values())
        for index, text in enumerate(old):
            if index not in taken and key(text):
                rest.setdefault(key(text), []).append(index)
        for index, text in enumerate(new):
            if index not in out and key(text) and rest.get(key(text)):
                out[index] = rest[key(text)].pop(0)
    return out


def _drawn(text: str) -> str:
    words = text.split()
    return ' '.join(words[:2]) if len(words) > 2 and words[0] in DRAWN else ''


def _size(text: str) -> str:
    named = re.match(r'(\w+)=(?!=)', text)      # a named size, `width=80mm`: another value is still that size
    return named[1] if named else ''


def number_pairs(old: list[str], new: list[str], sign: str) -> dict[int, int]:
    """The same for the list behind `sign` (# dimensions, @ angles, % counts): the entry a statement pointed at is the one it points at now."""
    named = lambda text: [int(number) for mark, number in NUMBERED.findall(text) if mark[-1] == sign]
    out = {}
    for index, was in pairs(old, new).items():
        for now, before in zip(named(new[index]), named(old[was])):
            out.setdefault(now, before)
    return out


def merged_list(old: str | None, items: list[str], fresh: str, match=None) -> str:
    """The list `items` (each as it is written in MT) in the text of the `old` list, or `fresh` (written from scratch) where there is no old one to
    keep. `match` says which old entry each new one is ({new: old}); without it the entries' own text does."""
    old = (old or '').strip()
    try:
        read = entries(old)
    except ValueError:
        read = None
    if read is None or not items:
        return fresh
    rows, tail = read
    was, now = [_value(row['text']) for row in rows], [_value(item) for item in items]
    if was == now:
        return old
    if '\n' not in old:
        return fresh
    found = pairs(was, now) if match is None else {new: before for new, before in match.items() if new < len(items) and before < len(rows)}
    if match is not None:      # an entry no statement speaks for: the same value at the same place
        found |= {index: index for index in range(min(len(was), len(now))) if index not in found and index not in found.values() and was[index] == now[index]}
    line = '\r\n' if '\r\n' in old else '\n'
    first = next((row['lead'] for row in rows if '\n' in row['lead']), '\n      ')
    plain = line + first[first.rfind('\n') + 1:][:len(first[first.rfind('\n') + 1:]) - len(first[first.rfind('\n') + 1:].lstrip())]
    kept = set(found.values())
    leads = [row['lead'] for row in rows]
    for index, row in enumerate(rows):      # a heading of several entries outlives the first of them
        note = row['lead'].strip()
        if index in kept or not note:
            continue
        after = index + 1
        while after < len(rows) and after not in kept and not leads[after].strip() and leads[after].count('\n') < 2:
            after += 1
        if after < len(rows) and after in kept and not leads[after].strip() and leads[after].count('\n') < 2:
            leads[after] = leads[index]
    out, before = '[', None
    for index, item in enumerate(items):
        here = found.get(index)
        same = here is not None and was[here] == now[index]
        lead = plain if here is None else leads[here]
        if '\n' not in lead and (index == 0 and here != 0 or index and (before is None or here != before + 1 or '//' in rows[before]['trail'])):
            lead = plain + lead.lstrip()
        out += lead + (rows[here]['text'] if same else item) + (',' if index < len(items) - 1 else '')
        out += rows[here]['trail'] if here is not None else ''
        before = here
    if '\n' not in tail:
        tail = plain[:-2] if plain.endswith('  ') else plain
    return out + tail + ']'


def quoted(rows: list[str]) -> list[str]:
    return [json.dumps(row, ensure_ascii=False) for row in rows]


def values(text: str | None) -> list[str]:
    """The entries of a list as compared, or [] when it is not a plain list."""
    try:
        read = entries((text or '').strip())
    except ValueError:
        read = None
    return [_value(row['text']) for row in read[0]] if read else []
