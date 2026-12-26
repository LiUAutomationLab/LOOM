"""/goal <sentence>: one sentence read as a Brief requirement, without a language model.

"keep the mass under 2 kg" -> mass (geometry.mass) < 2 kg; "the plate must be at least 3 mm thick" -> the shortest side (part.shape size_short)
>= 3 mm. The reading is deterministic: a table of quantity words, comparison words and units (harness/units.py). A sentence it cannot read
raises NotUnderstood, which says why; the Chat then opens the Brief's Add requirement form holding the words, as /brief <words> does.

This only proposes: the person accepts the requirement with a click (POST /api/harness/requirement), and only then may a run start whose
goal is that requirement (design_agent stops the run when it passes).
"""
from __future__ import annotations

import re

from mtstudio.harness import brief as briefs
from mtstudio.harness import units

MAX_TEXT = 300


class NotUnderstood(ValueError):
    """The sentence could not be read as one measurable requirement: the message says what was missing."""


# what is measured: (words, evaluator, quantity, family, title). The earliest match in the sentence wins.
QUANTITIES = (
    (r'mass|weight|weighs?|heavy|heavier|lighter|light', 'geometry.mass', 'mass', 'mass', 'Mass'),
    (r'volume', 'geometry.mass', 'volume', 'volume', 'Volume'),
    (r'thick(?:ness)?|thinner|thin', 'part.shape', 'size_short', 'length', 'Thickness (shortest side)'),
    (r'height|tall|taller|high|higher', 'geometry.mass', 'size_z', 'length', 'Height (size along z)'),
    (r'length|long|longer|shorter|short', 'part.shape', 'size_long', 'length', 'Length (longest side)'),
    (r'width|wide|wider|narrower|narrow', 'part.shape', 'size_mid', 'length', 'Width (middle side)'),
    (r'holes?', 'part.shape', 'holes', 'count', 'Holes'),
    (r'bod(?:y|ies)|solids?', 'part.shape', 'bodies', 'count', 'Bodies'),
    (r'(?:material\s+)?cost|price|cheaper', 'cost.material', 'material_cost', 'usd', 'Material cost'),
    (r'safety\s+factor', 'structure.frame', 'safety_factor', 'ratio', 'Safety factor'),
    (r'deflect(?:ion|s)?|sag', 'structure.frame', 'max_deflection', 'length', 'Largest deflection'),
    (r'stress', 'structure.frame', 'max_von_mises', 'pressure', 'Largest von Mises stress'),
    (r'tip(?:ping)?\s+angle', 'geometry.stability', 'tip_angle', 'angle', 'Tip angle'),
)
OUTPUT_UNIT = {'count': 'count', 'ratio': 'ratio', 'usd': 'usd'}   # a family with nothing to write: the evaluator's own unit
# yes/no goals and "no X" goals, read when the sentence has no number
CLAIMS = (
    (r'\b(?:no|zero|without(?:\s+any)?)\s+(?:interferences?|clash(?:es)?|overlaps?|collisions?)\b|\bnot?\s+(?:interfere|clash|overlap|collide)', 'geometry.interference', 'interference_count', '<=', 0, 'count', 'No interference'),
    (r'\b(?:builds?|compiles?|must\s+build)\b', 'model.builds', 'builds', 'is_true', None, '', 'The model builds'),
    (r'\b(?:stands?\s+upright|upright|stands?\s+up|(?:does\s*n[o\']?t|not|never|without)\s+tip(?:ping)?(?:\s+over)?)\b', 'geometry.stability', 'upright', 'is_true', None, '', 'Stands upright'),
)
# comparison words before the number, longest first; and after it ("2 kg or less")
BEFORE = (
    (r'no\s+more\s+than|not\s+more\s+than|not\s+(?:to\s+)?exceed|must\s+not\s+exceed|at\s+most|up\s+to|maximum(?:\s+of)?|max(?:imum)?\.?|<=|=<|≤', '<='),
    (r'no\s+less\s+than|not\s+less\s+than|at\s+least|minimum(?:\s+of)?|min(?:imum)?\.?|>=|=>|≥', '>='),
    (r'less\s+than|fewer\s+than|lower\s+than|smaller\s+than|lighter\s+than|thinner\s+than|shorter\s+than|narrower\s+than|cheaper\s+than|under|below|beneath|<', '<'),
    (r'more\s+than|greater\s+than|higher\s+than|larger\s+than|bigger\s+than|heavier\s+than|thicker\s+than|longer\s+than|wider\s+than|taller\s+than|over|above|exceeds?|>', '>'),
    (r'exactly|equal\s+to|equals?|=|is|be|of', '=='),
)
NEGATION = r"(?:\bnot|\bno|\bnever|n't|\bcannot)\s+(?:(?:to|be|get|go|ever)\s+)*$"   # a negation right before the comparison word
FLIP = {'>': '<=', '<': '>=', '>=': '<', '<=': '>'}
AFTER = (
    (r'or\s+less|or\s+lower|or\s+under|or\s+below|or\s+fewer|max(?:imum)?|at\s+most|tops', '<='),
    (r'or\s+more|or\s+higher|or\s+above|or\s+over|or\s+greater|min(?:imum)?|at\s+least', '>='),
)
WORD_UNITS = {
    'kilogram': 'kg', 'kilograms': 'kg', 'kilo': 'kg', 'kilos': 'kg', 'kgs': 'kg', 'gram': 'g', 'grams': 'g', 'tonne': 't', 'tonnes': 't', 'ton': 't', 'tons': 't',
    'pound': 'lb', 'pounds': 'lb', 'lbs': 'lb', 'millimetre': 'mm', 'millimetres': 'mm', 'millimeter': 'mm', 'millimeters': 'mm', 'centimetre': 'cm',
    'centimetres': 'cm', 'centimeter': 'cm', 'centimeters': 'cm', 'metre': 'm', 'metres': 'm', 'meter': 'm', 'meters': 'm', 'inch': 'in', 'inches': 'in',
    '"': 'in', 'foot': 'ft', 'feet': 'ft', 'degree': 'deg', 'degrees': 'deg', 'dollars': 'usd', 'dollar': 'usd', '$': 'usd', 'kronor': 'sek', 'kr': 'sek',
    'euros': 'eur', 'euro': 'eur', '€': 'eur', 'litre': 'l', 'litres': 'l', 'liter': 'l', 'liters': 'l', 'mm^3': 'mm3', 'cm^3': 'cm3',
}
NUMBER = r'(\d+(?:\.\d+)?)'
UNIT_WORD = r'(\$|€|"|°|%|[A-Za-zµμ][A-Za-zµμ/^0-9²³]*)?'
OP_WORDS = {'<=': 'at most', '>=': 'at least', '<': 'less than', '>': 'more than', '==': 'equal to', 'between': 'between', 'is_true': 'true', 'is_false': 'false'}


def _unit(word: str) -> str | None:
    """The unit a word names, spelled as units.py keys it; None when the word is not a unit (as `thick` in "3 thick")."""
    if not word:
        return None
    key = WORD_UNITS.get(word.lower(), word)
    return units.normal(key) if units.known(key) else None


def _quantity(text: str, parameters: dict, unit: str = '') -> dict | None:
    """What the sentence measures: a parameter it names (model.parameter) whose unit fits the number's, else the earliest quantity word."""
    for name, written in (parameters or {}).items():
        if len(name) < 3 or not re.search(rf'(?<![\w.]){re.escape(name)}(?![\w])', text):   # a one- or two-letter name would match ordinary words
            continue
        family = units.family(written) if written and units.known(written) else None
        if unit and family and units.family(unit) != family:
            continue
        return {'evaluator': 'model.parameter', 'quantity': 'value', 'family': family, 'title': f'Parameter {name}', 'args': {'name': name}, 'at': 0}
    found = []
    for words, evaluator, quantity, family, title in QUANTITIES:
        hit = re.search(rf'\b(?:{words})\b', text, re.I)
        if hit:
            found.append({'evaluator': evaluator, 'quantity': quantity, 'family': family, 'title': title, 'args': {}, 'at': hit.start()})
    return min(found, key=lambda row: row['at']) if found else None


def _numbers(text: str) -> list[dict]:
    """Each number in the sentence with the unit written after it, if that word is a unit."""
    rows = []
    for hit in re.finditer(rf'(?<![\w.]){NUMBER}\s*{UNIT_WORD}', text):
        rows.append({'value': float(hit[1]), 'unit': _unit(hit[2] or ''), 'start': hit.start(), 'end': hit.end() if _unit(hit[2] or '') else hit.end(1)})
    return rows


def _operator(text: str, number: dict) -> str | None:
    """The comparison that governs the number: a word after it ("2 kg or less"), else the nearest comparison before it (the longest on a tie)."""
    before, after = text[:number['start']], text[number['end']:]
    for words, op in AFTER:
        if re.match(rf'\s*(?:{words})(?![A-Za-z])', after, re.I):
            return op
    hits = [(hit.end(), -hit.start(), op) for words, op in BEFORE for hit in re.finditer(rf'(?:(?<![A-Za-z])|(?=[<>=≤≥]))(?:{words})(?![A-Za-z])', before, re.I)]
    if not hits:
        return None
    end, start, op = max(hits)   # the comparison nearest the number; of those ending there the longest ("no more than", not "more than": HB-004)
    if re.search(NEGATION, before[:-start], re.I):   # "no wider than", "must not be heavier than", "never under": the limit is the other side
        if op not in FLIP:
            raise NotUnderstood('A "not" before "equal" is not a limit a check can hold: write the limit itself, such as /goal width at most 40 mm.')
        op = FLIP[op]
    if op == '==' and re.search(r'\b(?:lighter|heavier|thinner|thicker|shorter|longer|narrower|wider|cheaper|taller)\b', before, re.I):
        return None   # "lighter" with no "than": a direction, not a limit
    return op


def parse(text, parameters: dict | None = None) -> dict:
    """{requirement, understood}: the requirement as a Brief row without an id (status agreed: the person accepts it with a click),
    and how it was read, in words. Raises NotUnderstood."""
    sentence = ' '.join(str(text or '').split())
    if not sentence:
        raise NotUnderstood('Write the goal in words after /goal, such as /goal keep the mass under 2 kg.')
    if len(sentence) > MAX_TEXT:
        raise NotUnderstood(f'The goal is longer than {MAX_TEXT} characters: write one requirement.')
    plain = re.sub(r'(\d),(\d)', r'\1.\2', sentence)
    plain = re.sub(r'(\d)\s*(?:±|\+/-|\+-)\s*(\d)', r'\1 ± \2', plain)
    plain = re.sub(r'([$€])\s*(\d+(?:\.\d+)?)', lambda hit: f'{hit[2]} {WORD_UNITS[hit[1]]}', plain)   # $5 is 5 usd
    if re.search(r'\d\s*%\s*(?:lighter|heavier|smaller|larger|bigger|thinner|thicker|shorter|longer|less|more|cheaper)\b|\bby\s+\d+(?:\.\d+)?\s*%', plain, re.I):
        raise NotUnderstood('A change by a share ("20% lighter") is not a limit a check can pass: write the limit itself (/goal mass under 2 kg), or hand the task to /proposal.')
    numbers = _numbers(plain)
    quantity = _quantity(plain, parameters or {}, (numbers[0]['unit'] or '') if numbers else '')
    priority = 'should' if re.search(r'\b(?:ideally|preferably|nice\s+to\s+have|if\s+possible)\b', plain, re.I) else 'must'
    if not numbers:
        for pattern, evaluator, name, op, limit, unit, title in CLAIMS:
            if re.search(pattern, plain, re.I):
                row = {'title': title, 'quantity': name, 'op': op, 'unit': unit, 'check': {'evaluator': evaluator, 'quantity': name}}
                if limit is not None:
                    row['limit'] = limit
                return _finish(row, sentence, priority, title)
        raise NotUnderstood('There is no number to check against. Write the limit with its unit, such as /goal keep the mass under 2 kg.')
    between = re.search(rf'\b(?:between|from)\s+{NUMBER}\s*{UNIT_WORD}\s+(?:and|to)\s+{NUMBER}\s*{UNIT_WORD}', plain, re.I)
    tolerance = re.search(rf'{NUMBER}\s*{UNIT_WORD}\s*±\s*{NUMBER}\s*{UNIT_WORD}', plain)
    if between:
        low, high = float(between[1]), float(between[3])
        unit = _unit(between[4] or '') or _unit(between[2] or '')
        op, limit, extra = 'between', min(low, high), {'limit_high': max(low, high)}
    elif tolerance:
        unit = _unit(tolerance[2] or '') or _unit(tolerance[4] or '')
        op, limit, extra = '==', float(tolerance[1]), {'tolerance': float(tolerance[3])}
    else:
        number = numbers[0]
        op = _operator(plain, number)
        if op is None:
            raise NotUnderstood(f'It is not clear how {number["value"]:g} is a limit: say under, at most, at least, over or between, such as /goal mass under 2 kg.')
        unit, limit, extra = number['unit'], number['value'], {}
        if op == '==':
            extra = {'tolerance': round(abs(limit) * 0.01, 12)}   # "must be 3 mm": within 1 %, said on the card; the Brief can change it
    unit = unit or ''
    if quantity is None:
        family = units.family(unit) if unit else None
        guess = {'mass': ('geometry.mass', 'mass', 'Mass'), 'volume': ('geometry.mass', 'volume', 'Volume'), 'usd': ('cost.material', 'material_cost', 'Material cost')}.get(family)
        if not guess:
            raise NotUnderstood('Say what is measured, such as mass, thickness, length, width, height, volume, holes or a parameter name.'
                                + (f' {units.label(unit)} is a {family}: which one?' if family == 'length' else ''))
        quantity = {'evaluator': guess[0], 'quantity': guess[1], 'family': family, 'title': guess[2], 'args': {}}
    family = quantity['family']
    if family in OUTPUT_UNIT:
        if unit and units.family(unit) != family:
            raise NotUnderstood(f'{quantity["title"]} is a {family}; {units.label(unit)} is a {units.family(unit)}.')
        unit = unit or OUTPUT_UNIT[family]
    elif family:
        if not unit:
            raise NotUnderstood(f'Write the unit with the number: {quantity["title"].lower()} is a {family}, such as {limit:g} {_example(family)}.')
        if units.family(unit) != family:
            raise NotUnderstood(f'{quantity["title"]} is a {family}; {units.label(unit)} is a {units.family(unit)}.')
    title = f'{quantity["title"]} {OP_WORDS[op]} {_limit_text(op, limit, extra, unit)}'
    row = {'title': title[:120], 'quantity': quantity['quantity'] if quantity['evaluator'] != 'model.parameter' else quantity['args']['name'],
           'op': op, 'limit': limit, 'unit': unit, **extra,
           'check': {'evaluator': quantity['evaluator'], 'quantity': quantity['quantity'], **({'args': quantity['args']} if quantity['args'] else {})}}
    return _finish(row, sentence, priority, title)


def _example(family: str) -> str:
    return {'length': 'mm', 'mass': 'kg', 'angle': 'deg', 'pressure': 'MPa', 'volume': 'cm3'}.get(family, 'its unit')


def _limit_text(op: str, limit, extra: dict, unit: str) -> str:
    shown = '' if units.family(unit) == 'count' or unit == 'ratio' else f' {units.label(unit)}'
    if op == 'between':
        return f'{limit:g} and {extra["limit_high"]:g}{shown}'
    if op == '==':
        return f'{limit:g}{shown} (± {extra["tolerance"]:g})'
    return f'{limit:g}{shown}'


def _finish(row: dict, sentence: str, priority: str, understood: str) -> dict:
    row = {**row, 'statement': sentence, 'priority': priority, 'status': 'agreed', 'source': {'kind': 'person', 'reference': 'Chat /goal'}}
    try:
        tidy = briefs.clean_requirement(row, identifier='R1')   # the Brief's own check: what is proposed is what it would save
    except ValueError as error:
        raise NotUnderstood(str(error).replace('Requirement R1: ', '')) from error
    tidy.pop('id')
    return {'requirement': tidy, 'understood': understood}


def same(a: dict, b: dict) -> bool:
    """Two requirements that check the same thing the same way (an existing one is offered instead of a copy)."""
    keys = ('op', 'unit')
    if any(units.normal(a.get(key)) != units.normal(b.get(key)) for key in keys):
        return False
    if (a.get('check') or {}).get('evaluator') != (b.get('check') or {}).get('evaluator') or (a.get('check') or {}).get('quantity') != (b.get('check') or {}).get('quantity'):
        return False
    if ((a.get('check') or {}).get('args') or {}) != ((b.get('check') or {}).get('args') or {}):
        return False
    close = lambda x, y: (x is None and y is None) or (x is not None and y is not None and abs(float(x) - float(y)) <= 1e-9 * max(1.0, abs(float(x))))
    return close(a.get('limit'), b.get('limit')) and close(a.get('limit_high'), b.get('limit_high'))
