"""The overall sizes a request states in words ("a soft pad 120 mm long and 20 mm thick"), against the part that was built.

A pad 90 mm long came back as "Ready for a person to review" for a request of 120 mm (2026-12-23). Read with no model, and only what is
clear: the sizes in the words that name the part, before its features ("with four 6 mm holes") begin. A size said to be about right, a
section (SHS 40x40x3), a distance between centres, several parts or a tilted part is not judged; what was left out is said."""
from __future__ import annotations

import re
from itertools import permutations

NUMBER = r'(?<![\w.,/=-])(\d+(?:\.\d+)?)'
UNIT = r'\s*(mm|cm|m|inches|inch|in(?!\s+(?:outside |outer )?(?:dia|length|width|height|depth|thickness)))?\b'
IN_MM = {'mm': 1.0, 'cm': 10.0, 'm': 1000.0, 'in': 25.4, 'inch': 25.4, 'inches': 25.4}
WAY = r'(long|wide|high|tall|deep|thick|across)\b|in (length|width|height|depth|thickness)\b'
# features begin here: what follows describes a hole, a wall or a second piece, not the whole part
BREAK = re.compile(r'[:;(]|\b(?:with|without|its|having|whose|that|which|where|from|to|for|on|of which|made|bent|carrying|joined|plus|then|centred|centered|standing|seated)\b'
                   r'|\band (?:a|an|one|two|three|four|five|six|eight|the)\b|, (?:a|an|one|two|three|four|five|six|eight|the)\b', re.I)
SEVERAL = re.compile(r'\b(?:assembly|assemblies|two|three|four|five|six|pair|set|parts|pieces|product)\b', re.I)
LOOSE = re.compile(r'\b(?:about|around|approximately|approx\.?|roughly|circa|ca\.?|some|at least|at most|up to|max(?:imum)?|min(?:imum)?|under|over|less than|more than|between|or)\s*$|~\s*$', re.I)
OTHER_SIZE = re.compile(r'\b(?:inside|inner|internal|centre lines?|center lines?|centres|centers|pitch|pattern|spacing|apart|mean|flat pattern|unfolded|developed|bore|hole|slot|pocket)\b', re.I)
TILTED = re.compile(r'\b(?:tilt\w*|inclin\w*|slant\w*|lean\w*|sloping|diagonal\w*|rotated|turned by)\b', re.I)
SECTION = re.compile(r'\b(?:SHS|RHS|CHS|tube|pipe|channel|angle|profile|beam|extrusion|bar|section|frame)\b', re.I)
PLATE = re.compile(r'\b(?:plate|pad|sheet|board|slab|disc|disk|washer|spacer|gasket|block|tile|panel|lid|cover|knob)\b', re.I)
# a part of which more is described than its body may be larger than the sizes of the body
ADDS = re.compile(r'\b(?:lugs?|boss(?:es)?|ribs?|flanges?|(?<!mm )walls?|uprights?|legs?|posts?|handles?|hubs?|arms?|tabs?|ears?|head|shoulders?|collar|stem|foot|feet|rails?|bars?|hooks?|spouts?|clips?|pegs?|pins?|studs?|'
                  r'bolt|screw|rivet|cylinder|cone|neck|spigot|flaps?|brackets?|plinth|base|step(?:s|ped)?|on top|below|under it|up to|above|sticks? out|standing|protrud\w*|rais\w*|project\w*)\b', re.I)
AXES = re.compile(r'^\s*(?:axes?|origin|the origin|sizes|create this)\b', re.I)
SAID = re.compile(rf'{NUMBER}(?:\s*(?:mm)?\s*(?:x|×|by)\s*\d+(?:\.\d+)?)*\s*(?:mm|cm|m|inch(?:es)?|in)\b|\bR\s?\d+(?:\.\d+)?\b')
NEAR = 0.2      # mm, and a thousandth: the box of a curved skin is measured a little wide


def _task(text: str) -> str:
    """The request without the lines a bench puts round it ("Create this in the empty model Part.mt (...).")."""
    text = re.sub(r'\bCreate this in the empty model\b[^.]*\.mt\b[^.]*\.', ' ', str(text or ''))
    return ' '.join(re.sub(r'\([^()]*\)', ' ', text).split()).replace(' ,', ',').replace(' .', '.')      # "50 mm long (X), 30 mm deep (Y)"


def asked(task: str) -> dict:
    """{'sizes': [{said, mm, sides}], 'grows': the part may be larger than them, 'why': why nothing is judged, 'rest': sizes said and not judged}.
    sides is how many sides of the box a size takes: a diameter takes two."""
    text = _task(task)
    every = [' '.join(found[0].split()) for found in SAID.finditer(text)]
    out = {'sizes': [], 'grows': False, 'why': '', 'rest': list(dict.fromkeys(every))}
    sentence = next((row for row in re.split(r'(?<=[a-z)\d])\.\s+(?=[A-Z\d])', text) if re.search(r'\d', row) and not AXES.match(row)), '')
    start = BREAK.search(sentence)
    head = sentence[:start.start()] if start else sentence
    if SEVERAL.search(head) or re.search(r'\bassembly\b|\bin one file\b', text, re.I):
        return {**out, 'why': 'the request is for more than one part'}
    if TILTED.search(text):
        return {**out, 'why': 'the part does not stand square to the axes'}
    unit = next((found[1] for found in re.finditer(r'\d\s*(mm|cm|inches|inch)\b', text)), 'mm' if re.search(r'\bmillimet(?:re|er)s?\b|\bin mm\b', text, re.I) else '')
    sizes, taken = [], []

    def add(said: str, at: int, end: int, number: str, its_unit: str, sides: int = 1) -> None:
        length = float(number) * IN_MM.get(its_unit or unit, 0.0)
        if length <= 0 or LOOSE.search(head[:at]) or OTHER_SIZE.search(head[end:end + 24].split(',')[0]) or any(a < end and at < b for a, b in taken):
            return
        taken.append((at, end))
        sizes.append({'said': ' '.join(said.split()), 'mm': length, 'sides': sides})
    if not SECTION.search(head):      # 40x40x3 of a tube is its section, and no side of the part
        for found in re.finditer(rf'{NUMBER}{UNIT}\s*(?:x|×|by)\s*(\d+(?:\.\d+)?){UNIT}(?:\s*(?:x|×|by)\s*(\d+(?:\.\d+)?){UNIT})?', head):
            shared = found[6] or found[4] or found[2]
            if LOOSE.search(head[:found.start()]) or OTHER_SIZE.search(head[found.end():found.end() + 24].split(',')[0]) or not (shared or unit):
                continue
            taken.append((found.start(), found.end()))
            sizes += [{'said': ' '.join(found[0].split()), 'mm': float(number) * IN_MM[own or shared or unit], 'sides': 1}
                      for number, own in ((found[1], found[2]), (found[3], found[4]), (found[5], found[6])) if number]
    for found in re.finditer(rf'{NUMBER}{UNIT}\s*(?:{WAY}|along [xyz]\b)', head, re.I):
        if 'thick' in found[0].lower() and not PLATE.search(head):      # the wall of a bracket or a bowl
            continue
        add(found[0], found.start(), found.end(), found[1], found[2])
    for found in re.finditer(rf'\b(?:length|width|height|depth)\s+(?:of\s+)?{NUMBER}{UNIT}', head, re.I):
        add(found[0], found.start(), found.end(), found[1], found[2])
    for found in re.finditer(rf'(?:{NUMBER}{UNIT}\s*(?:in |outside |outer )*(?:diameter|dia)\b)|(?:\b(?:diameter|dia)\s+(?:of\s+)?|[Øø⌀]\s*)(\d+(?:\.\d+)?){UNIT}', head, re.I):
        add(found[0], found.start(), found.end(), found[1] or found[3], found[2] or found[4], 2)
    if not sizes:
        return {**out, 'why': 'the request gives no clear overall size'}
    if sum(row['sides'] for row in sizes) > 3:
        return {**out, 'why': 'the request gives more overall sizes than a part has'}
    said = ' '.join(row['said'] for row in sizes)
    return {'sizes': sizes, 'grows': bool(ADDS.search(text)), 'why': '', 'rest': [row for row in out['rest'] if row not in said]}


def compare(task: str, box_mm, solids: int = 1) -> dict:
    """The request's overall sizes against the sides of the part's box: {'ok': True, False or None when not judged, 'checked', 'wrong', 'rest', 'why', 'box'}."""
    found = asked(task)
    sides = [round(float(value), 2) for value in box_mm]
    out = {'ok': None, 'checked': [], 'wrong': [], 'rest': found['rest'], 'why': found['why'], 'grows': found['grows'], 'box': sides}
    if not found['why'] and solids != 1:
        out['why'] = f'the model has {solids} bodies'
    if out['why']:
        return out
    needs = [row for row in found['sizes'] for _ in range(row['sides'])]

    def fits(need: dict, side: float) -> bool:
        near = NEAR + need['mm'] / 1000
        return side >= need['mm'] - near and (found['grows'] or side <= need['mm'] + near)
    order = max(permutations(range(3), len(needs)), key=lambda way: (sum(fits(need, sides[at]) for need, at in zip(needs, way)),
                                                                   -sum(abs(sides[at] - need['mm']) for need, at in zip(needs, way))))
    said = lambda rows: list(dict.fromkeys(row['said'] for row in rows))
    out['wrong'] = said([need for need, at in zip(needs, order) if not fits(need, sides[at])])
    out['checked'] = said(needs)
    out['ok'] = not out['wrong']
    return out


def of_draft(run: dict, draft) -> dict | None:
    """compare() for a run's draft as it builds now; None when it gives no solid, or cannot be built (other checks say that)."""
    from mtstudio.harness import part_grade
    if draft is None or getattr(draft, 'kind', 'model') != 'model' or not draft.script:
        return None
    found = part_grade.measure(draft.root, draft.source_path, draft.source)
    if not found.get('builds') or not found.get('bodies'):
        return None
    low, high = found['box_mm'][:3], found['box_mm'][3:]
    return compare(run.get('task') or '', [b - a for a, b in zip(low, high)], found['bodies'])


def fault(row: dict) -> str:
    """What is wrong with the size, as a person reads it."""
    return f'The request says {", ".join(row["wrong"])}, and the part measures {" x ".join(f"{side:g}" for side in row["box"])} mm.'


def told(row: dict) -> str:
    """One line for the end of the answer: what was compared, and what was not."""
    if row['why']:
        return f'The size was not checked against the request: {row["why"]}.'
    rest = f' Not checked: {", ".join(row["rest"][:8])}{" and more" if len(row["rest"]) > 8 else ""}.' if row['rest'] else ''
    return f'Overall size checked against the request: {", ".join(row["checked"])}{" (at least)" if row["grows"] else ""}.{rest}'

