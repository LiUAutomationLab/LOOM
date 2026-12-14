"""Statements about the same quantity that disagree (docs/architecture/MT_DOCUMENTS.md §9, tool `doc.compare`).

"32 kg in the mail, 30 kg in the specification" is the kind of thing an engineer wants flagged before it reaches a drawing. This module
collects every statement that bounds or fixes a quantity in a unit the harness knows:

  - a requirement with a check (`PaperPlane.mass <= 6 g`) or with a `limit` (a proposed one read from a sentence);
  - a decision with a `limit` ("we can accept up to 32 kg");
  - a cited value bound to a model parameter (`value ... 5.5 mm ... binds PaperPlane.holeD`);

and compares the ones that are about the same thing: the same name, or the same *kind* of quantity (mass, length, pressure) when one
side has no name, which is then marked "possible". Two bounds that cannot both hold are a *conflict*; two bounds of the same direction
with different numbers *differ*. Authority orders the report (standard, then a released specification, then a draft, a report, mail),
but the tool never decides which is right: that is a person's call, and the statements are returned with their review state.
"""
from __future__ import annotations

import math

from mtstudio.documents import applicability, links
from mtstudio.harness import search as words_of
from mtstudio.harness import units

AMBIGUOUS = {'length', 'angle', 'time', 'ratio', 'count', 'area', 'volume'}   # kinds so common that a statement without a name needs a shared word to be compared
AUTHORITY = {5: 'standard', 4: 'released specification', 3: 'draft specification', 2: 'report', 1: 'correspondence', 0: 'other'}
UPPER, LOWER = {'<=', '<'}, {'>=', '>'}


def authority(doc: dict) -> int:
    descriptor = doc['parsed']['descriptor']
    if descriptor.get('profile') == 'norm':
        if descriptor.get('origin') == 'external':
            return 5
        return 4 if descriptor.get('status') == 'released' else 3
    return {'narr': 2, 'conv': 1}.get(descriptor.get('profile') or '', 0)


def interval(op: str, value: float) -> tuple[float, float, bool, bool]:
    """(low, high, low is inclusive, high is inclusive) of what a bound allows."""
    return {'<=': (-math.inf, value, False, True), '<': (-math.inf, value, False, False), '>=': (value, math.inf, True, False), '>': (value, math.inf, False, False),
            '==': (value, value, True, True)}[op]


def contains(span: tuple, point: float) -> bool:
    low, high, low_in, high_in = span
    return (low < point or (low == point and low_in)) and (point < high or (point == high and high_in))


def intersects(a: tuple, b: tuple) -> bool:
    """Can one value satisfy both bounds? Two bounds that only touch at a point agree when both include it."""
    low, high = max(a[0], b[0]), min(a[1], b[1])
    if low != high:
        return low < high
    return contains(a, low) and contains(b, low)


def statements(index: links.Index) -> list[dict]:
    rows = []
    for doc in index.docs.values():
        for unit in doc['parsed']['units']:
            if unit.get('review') == 'rejected':
                continue
            bound = None
            name = ''
            check = unit.get('check')
            if check and check['op'] in UPPER | LOWER | {'=='} and check['unit'] is not None:
                bound, name = {'op': check['op'], 'value': check['limit'], 'unit': check['unit']}, str(check['quantity'])
            elif unit.get('limit'):
                bound = unit['limit']
                name = index.element(doc, str(unit['binds']).split('.'))[1] if unit.get('binds') else ''
            elif unit.get('quantity') and unit.get('binds'):
                bound, name = {'op': '==', 'value': unit['quantity']['value'], 'unit': unit['quantity']['unit']}, index.element(doc, str(unit['binds']).split('.'))[1]
            if not bound or not bound['unit'] or not units.known(bound['unit']):
                continue
            family = units.family(bound['unit'])
            si = units.convert(bound['value'], bound['unit'], next(iter(units.FAMILIES[family])))
            applies = applicability.judge(index.root, index, doc, unit)['applies'] if applicability.conditions_of(doc['parsed'], unit) else True   # a statement under a condition that fails here holds nowhere here
            rows.append({'applies': applies, 'ref': links.ref_text(doc['ref'], unit['anchor']), 'path': doc['path'], 'anchor': unit['anchor'], 'doc': doc['ref'], 'doc_title': doc['title'], 'kind': unit['kind'],
                         'title': unit.get('title') or unit.get('text', '')[:80], 'op': bound['op'], 'value': bound['value'], 'unit': bound['unit'], 'family': family, 'name': name,
                         'default': bool(unit.get('default')), 'text': unit.get('statement') or unit.get('text') or '', 'si': si, 'authority': authority(doc), 'authority_name': AUTHORITY[authority(doc)], 'review': unit.get('review') or 'written', 'origin': doc['parsed']['descriptor'].get('origin') or ''})
    return rows


def _topic(a: dict, b: dict) -> bool:
    """Do two statements, at least one without a name, share a word about what they bound (a name, a title, the sentence)?"""
    def bag(row):
        return set(words_of.words(' '.join([row['name'], row['title'], row['text']])))
    return bool(bag(a) & bag(b))


def _phrase(row: dict) -> str:
    return f"{row['ref']} ({row['authority_name']}, {row['review']}) says {row['op']} {row['value']:g} {row['unit']}"


def conflicts(index: links.Index, *, ref: str | None = None, name: str | None = None) -> dict:
    """Disagreeing statements. `ref` limits the report to statements of one document (or one unit of it); `name` to one quantity name or family."""
    rows = statements(index)
    found = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if a['family'] != b['family'] or (a['path'] == b['path'] and (not a['name'] or a['name'] != b['name'])):
                continue
            if a['applies'] is False or b['applies'] is False:   # one of them does not apply to this model, so they cannot clash here
                continue
            if a['default'] != b['default']:   # a default holds only where nothing is stated: the explicit statement overrides it, which is not a conflict (doc.effective says which holds)
                continue
            same_name = bool(a['name']) and a['name'] == b['name']
            if a['name'] and b['name'] and not same_name:
                continue
            if not same_name and a['family'] in AMBIGUOUS and not _topic(a, b):
                continue
            first, second = interval(a['op'], a['si']), interval(b['op'], b['si'])
            if not intersects(first, second):
                kind = 'conflict'
            elif ((a['op'] in UPPER and b['op'] in UPPER) or (a['op'] in LOWER and b['op'] in LOWER)) and not math.isclose(a['si'], b['si'], rel_tol=1e-9):
                kind = 'differs'
            else:
                continue
            ordered = sorted((a, b), key=lambda row: -row['authority'])
            quantity = a['name'] or b['name'] or a['family']
            found.append({'kind': kind, 'possible': not same_name, 'quantity': quantity, 'a': ordered[0], 'b': ordered[1],
                          'message': f"{'Possible c' if not same_name else 'C'}onflict on {quantity}: {_phrase(ordered[0])}; {_phrase(ordered[1])}." if kind == 'conflict' else
                                     f"{'Possible d' if not same_name else 'D'}ifference on {quantity}: {_phrase(ordered[0])}; {_phrase(ordered[1])}."})
    if ref:
        parsed = links.parse_ref(ref)
        found = [row for row in found if any(side['ref'] == ref or (side['doc'].split('@')[0].casefold() == parsed['id'].casefold() and not parsed['anchor'])
                                             or side['ref'].casefold() == ref.casefold() for side in (row['a'], row['b']))]
    if name:
        found = [row for row in found if name.casefold() in {row['quantity'].casefold(), row['a']['family'], row['a']['name'].casefold(), row['b']['name'].casefold()}]
    found.sort(key=lambda row: (row['kind'] != 'conflict', row['possible'], -(row['a']['authority'] - row['b']['authority'])))
    return {'statements': len(rows), 'conflicts': found}
