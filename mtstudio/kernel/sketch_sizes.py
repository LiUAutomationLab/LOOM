"""Sketch sizes by name (choice 2A, 2026-12-13).

    plate.sizes = [width = 80 mm, height = inputs.depth / 2, corner = 6 mm];
    plate.entities = ["rectangle r O width height", "fillet f1 r.p1 corner"];

A name stands where #0, @0 or %0 stands in a statement (`corner*0.5` too). The solver goes on with numbered entries: spread() puts the named sizes after the
numbered ones and writes the numbers in the statements, and spoken() puts the names back in what is said. A name nothing stands for is refused by name.

The words of a text can hold one in braces, "M{size} x {depth}" (audit SK-026): it is written with its unit. A size can be words too (`part = inputs.number`),
for a text only.
"""
from __future__ import annotations

import math
import re
from contextlib import contextmanager
from itertools import combinations, product

LISTS = {'Length': ('dimensions', '#'), 'Angle': ('angles', '@'), 'Integer': ('counts', '%')}
WORD = re.compile(r'[A-Za-z_]\w*')
SCALED = re.compile(r'([-+]?)([A-Za-z_]\w*)(\*[-+]?[\d.]+)?')
SAID = {'#': 'a length', '@': 'an angle', '%': 'a whole number'}


def keywords():
    """The words a statement can hold beside its sizes (cw, fixed, round, region ...): no size can be called one. The measures of dim (radius, corner) can:
    they stand in a place of their own."""
    global _WORDS
    if _WORDS is None:
        from mtstudio.kernel.sketch_grammar import FORMS
        found = {'O', 'H', 'V', *OPTIONS.split()}
        for form in FORMS:
            if form.head in COPIES:      # their place, turn and scale are never sizes, so `turn` and `scale` stay free as names
                continue
            words = re.sub(r'\w+:[\w{}.]+', ' ', form.pattern).split()[2 if form.head in ('dim', 'ref') else 1:]
            found |= set(WORD.findall(' '.join(words)))
        _WORDS = frozenset(found)
    return _WORDS


_WORDS = None
# Words the parser takes after a statement's slots (a text's font, an offset's `symmetric`, how a dimension is drawn), which the table's `...` stands for
OPTIONS = ('align angle at bold both bottom canvas caparc capline closed count flip font handle hidden infinite italic linegap linespacing middle oneway opacity ordinate outline path quadrant reverse spacing symmetric top valign')


def spread(raw):
    """(the sketch's inputs with every size numbered, {'#3': 'width'}). Unchanged, and {}, for a sketch without named sizes."""
    from mtstudio.kernel.sketch import SketchError, _split
    entities = [str(text) for text in raw.get('entities') or []]
    sizes = raw.get('sizes') or []
    rows = [_split(text) for text in entities]
    if not sizes:
        _missing(rows, entities, {})
        return raw, {}
    out = {**raw, **{key: list(raw.get(key) or []) for key, _ in LISTS.values()}}
    made, tokens, texts = {}, {}, {}
    from mtstudio.kernel import sketch_blocks
    parts = [sketch_blocks.inside(row) if row[:1] == ['block'] else [row] for row in rows]      # a block holds statements of its own
    drawn = {row[1] for whole in [rows, *parts] for row in whole if len(row) > 1 and row[0] not in RULES}
    _refuse_words([str(size['name']) for size in sizes], drawn)
    for size in sizes:
        name = str(size['name'])
        if name in texts:
            raise SketchError(f'Two sizes are called {name}. Give each its own name')
        if name in drawn:
            raise SketchError(f'A size and a shape are both called {name}. Give one of them another name')
        texts[name] = in_words(size['kind'], size['value'])
        if size['kind'] == 'String':      # words, for a text
            continue
        key, sign = LISTS[size['kind']]
        tokens[name] = f'{sign}{len(out[key])}'
        made[tokens[name]] = name
        out[key].append(size['value'])
    out['entities'] = []
    for row, own, text in zip(rows, parts, entities):
        changed = False
        for part in own:
            if part[0] in COPIES:
                _plain_place(part, tokens)
                continue
            if part[0] == 'text' and len(part) > 4 and '{' in part[4]:
                part[4], changed = _filled(part[4], texts), True
            for at in range(2, len(part)):      # the word after the first names the shape, or says what is measured
                found = SCALED.fullmatch(part[at])
                if found and found[2] in tokens:
                    part[at], changed = found[1] + tokens[found[2]] + (found[3] or ''), True
        if changed and row[0] == 'block':
            row[3:] = ' ; '.join(' '.join(part) for part in own).split(' ')
        out['entities'].append(' '.join(row) if changed else text)
    _missing(rows, entities, tokens)
    return out, made


def _refuse_words(names, drawn):
    """Every size called by a word of the sketch language, in one answer, each with a name that is free: told one at a time they cost a failed build each (2027-01-02)."""
    from mtstudio.kernel.sketch import SketchError
    wrong = [name for name in dict.fromkeys(names) if name in keywords()]
    if wrong:
        free = lambda name: next(other for other in (f'{name}_size', *(f'{name}_size{number}' for number in range(2, 99))) if other not in names and other not in drawn)
        one = len(wrong) == 1
        raise SketchError(f'A size cannot be called {" or ".join(wrong)}: the sketch language uses {"that word" if one else "those words"}. Call {"it" if one else "them"} {", ".join(free(name) for name in wrong)}, in sizes and in the statements')


def in_words(kind, value):
    """A size as a text writes it: 80 mm, 30\u00b0, 4, or the words as they are."""
    if kind == 'String':
        return str(value)
    shown = f'{float(value) * 1000 if kind == "Length" else math.degrees(value) if kind == "Angle" else float(value):.4f}'.rstrip('0').rstrip('.')
    return ('0' if shown == '-0' else shown) + {'Length': ' mm', 'Angle': '\u00b0'}.get(kind, '')


def _filled(words, texts):
    """The words of a text with each {name} as its size."""
    from mtstudio.kernel.sketch import SketchError

    def put(match):
        if match[1] not in texts:
            raise SketchError(f'{words}: there is no size called {match[1]}. The sizes here are {", ".join(texts)}')
        return texts[match[1]].replace('\\', '\\\\').replace('"', '\\"')
    return IN_WORDS.sub(put, words)


IN_WORDS = re.compile(r'\{([A-Za-z_]\w*)\}')
COPIES = ('insert', 'derived')


def _plain_place(row, tokens):
    """Refuse a size where a copy of a block is placed."""
    from mtstudio.kernel.sketch import SketchError
    used = [word for at, word in enumerate(row) if word.lstrip('+-').split('*')[0] in tokens and (at in (3, 4) or at > 4 and row[at - 1] in ('turn', 'scale'))]
    if used:
        raise SketchError(f'"{" ".join(row)}": the place, turn and scale of a copy are plain numbers, not the size {used[0]}. To hold its place with a size, write a dim on '
                          f'its points, such as dim dx O {row[1]}.O {used[0]}')


RULES = ('dim', 'ref', 'tangent', 'equal', 'parallel', 'perpendicular', 'horizontal', 'vertical', 'construction', 'fix', 'region', 'coincident')


def _missing(rows, entities, tokens, inside=''):
    """Refuse a word that stands where a size goes and is the name of none, and a size of the wrong sort."""
    from mtstudio.kernel import sketch_blocks, sketch_grammar
    from mtstudio.kernel.sketch import SketchError
    names = {token: name for name, token in tokens.items()}
    for number, (row, text) in enumerate(zip(rows, entities), 1):
        if row and row[0] == 'dim':      # its place on the drawing and its notes come after the value
            row = row[:next((at for at, word in enumerate(row) if word == 'at' or ':' in word), len(row))]
        if not row or row[0] not in sketch_grammar.BY_HEAD:
            continue
        if row[0] == 'block' and len(row) > 3:      # each of its own statements
            own = sketch_blocks.inside(row)
            _missing(own, [' '.join(part) for part in own], tokens, f'Block {row[1]}: ')
            continue
        where = f'Sketch statement {number} ("{text}")' if not inside else f'{inside}"{text}"'
        form = sketch_grammar.fits(row)
        if form:
            for slot, word in (sketch_grammar._assign(form.slots, row[1:]) if names else None) or []:
                word = word.lstrip('+-')
                name = names.get(word.split('*')[0])
                wanted = {'length': '#', 'angle': '@', 'int': '%'}.get(slot.type)
                if name and wanted and not word.startswith(wanted):
                    raise SketchError(f'{where}: {name} is {SAID[word[0]]}, and {SAID[wanted]} goes there')
            continue
        row = [word.lstrip('+-') for word in row]
        places = [at for at in range(2, len(row)) if row[at].split('*')[0] in names
                  or ((found := SCALED.fullmatch(row[at])) and found[2] not in keywords())]
        for at, sign in _would_fit(row, places, sketch_grammar.fits):
            word = row[at].split('*')[0]
            if word in names:
                if sign != word[0]:
                    raise SketchError(f'{where}: {names[word]} is {SAID[word[0]]}, and {SAID[sign]} goes there')
                continue
            known = f'The sizes here are {", ".join(tokens)}' if tokens else f'This sketch has no named sizes: add it as sizes = [{word} = 80 mm]'
            raise SketchError(f'{where}: there is no size called {word}. {known}')


def _would_fit(row, places, fits):
    """[(place, sign)] of the fewest words that, as sizes, make the statement one the language knows; [] when no choice does."""
    for many in range(1, min(len(places), 4) + 1):
        for chosen in combinations(places, many):
            for signs in product('#%', repeat=many):
                trial = list(row)
                for at, sign in zip(chosen, signs):
                    trial[at] = sign + '0' + (row[at][row[at].index('*'):] if '*' in row[at] and sign == '#' else '')
                if fits(trial):
                    return list(zip(chosen, signs))
    return []


def spoken(value, made):
    """What is said about the sketch, with the names in the place of the numbers."""
    if not made:
        return value
    if isinstance(value, str):
        return re.sub(r'[#@%]\d+', lambda match: made.get(match[0], match[0]), value)
    if isinstance(value, list):
        return [spoken(item, made) for item in value]
    return value


def told(made, names):
    """The sketch's outputs with the names in their warnings."""
    if names:
        for value in made.values():
            if isinstance(value, dict) and value.get('warnings'):
                value['warnings'] = spoken(value['warnings'], names)
    return made


@contextmanager
def named(made):
    """Faults inside are told with the names of the sizes."""
    from mtstudio.kernel.sketch import SketchError
    try:
        yield
    except SketchError as failure:
        raise SketchError(spoken(str(failure), made)) from None
    except ValueError as failure:
        raise ValueError(spoken(str(failure), made)) from None
