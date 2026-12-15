"""Rewrite the MT forms the parser no longer reads into the current `algorithm` form, as a file is read.

No library file uses these forms; an older project or a saved draft may. Reading it upgrades the text, so the file opens, and saving
it writes the current form. What changes:

  primitive { operation x; arguments { ... } }         ->  algorithm { operation x; arguments { ... } }
  collections { ... }                                  ->  algorithm { ... }      (references collections.a become algorithm.a)
  components { module C a; } expressions { a.p = v; }  ->  algorithm { module C a; a.p = v; }
  geometry { compute { s; } }                          ->  geometry { s; }
  algorithm { components { ... } expressions { ... } } ->  the same statements, in place
  module C a { p = v; q = w; };                        ->  module C a; a.p = v; a.q = w;   (inside the upgraded bodies)

`map C a over s as x { ... };` has no direct counterpart (write a `for each` loop); it is left as written and the parser says so.
"""
from __future__ import annotations

import re

from mtstudio.language.mt_words import own_names
from mtstudio.language.mt_source_document import closing, mask, sections, statements

_WORDS = ('collections', 'components', 'expressions', 'primitive', 'compute')
_OLD = re.compile(r'\b(?:collections|components|expressions|primitive|compute)\s*\{')
_MODULE_BLOCK = re.compile(r'\bmodule\s+([A-Za-z_][\w.]*(?:\s*<[^<>{};]*>)?)\s+([A-Za-z_]\w*)\s*\{')


def needs_upgrade(source: str) -> bool:
    # every file read passes here: substring tests first (a regex over a large STEP-made file costs far more), then the regex,
    # and only a file that still matches is masked
    if not any(word in source for word in _WORDS) or not _OLD.search(source):
        return False
    try:
        return bool(_OLD.search(mask(source)))
    except ValueError:   # an unclosed string or comment: the parser reports it
        return False


def _flatten_modules(body: str) -> str:
    """`module C a { p = v; };` -> `module C a; a.p = v;` (repeatedly, so a body's nested blocks are reached too)."""
    while True:
        clean = mask(body)
        found = _MODULE_BLOCK.search(clean)
        if not found:
            return body
        opened = found.end() - 1
        end = closing(clean, opened)
        tail = end + 1
        while tail < len(clean) and clean[tail] in ' \t':
            tail += 1
        if tail < len(clean) and clean[tail] == ';':
            tail += 1
        name = found[2]
        parts = [f'module {body[found.start(1):found.end(1)]} {name};']
        for statement in statements(body[opened + 1:end]):
            text = statement.strip()
            if text:
                parts.append(f'{name}.{text}' + ('' if text.endswith(';') else ';'))
        body = body[:found.start()] + ' '.join(parts) + body[tail:]


def _unwrap(body: str, word: str) -> str:
    """Replace every `word { ... }` block in `body` with its content."""
    while True:
        clean = mask(body)
        found = re.search(r'\b' + word + r'\s*\{', clean)
        if not found:
            return body
        opened = found.end() - 1
        end = closing(clean, opened)
        body = body[:found.start()] + body[opened + 1:end] + body[end + 1:]


def upgrade_source(source: str) -> str:
    if not needs_upgrade(source):
        return source
    try:
        return _upgrade(source)
    except ValueError:   # a malformed file: left as written, so the parser reports the mistake where it is
        return source


def _local_groups(body: str) -> str:
    """compute { } and algorithm-local components { } / expressions { } groups: their statements, in place."""
    return _unwrap(_unwrap(_unwrap(body, 'compute'), 'components'), 'expressions')


def _upgrade(source: str) -> str:
    rows = sections(source)
    by_name = {row['name']: row for row in rows}
    names = set(by_name)
    steps = 'algorithm' if own_names(mask(source)) else 'steps'      # in an older file a step may be called `steps`: there the older word stays
    new_body = {}       # section name -> its new body (header kept)
    renamed = {}        # section name -> new header word
    removed = set()     # sections dropped (their statements moved)
    declared = '\n'.join(_flatten_modules(by_name[name]['body']).strip('\n') for name in ('components', 'expressions') if name in names)
    if 'algorithm' in names:
        body = _local_groups(by_name['algorithm']['body'])
        if declared:   # declarations and expressions beside an algorithm join its start
            body = '\n' + declared + '\n' + body
            removed |= {'components', 'expressions'} & names
        new_body['algorithm'] = _flatten_modules(body)
    elif declared:
        first = next(row['name'] for row in rows if row['name'] in {'components', 'expressions'})
        renamed[first], new_body[first] = steps, '\n' + declared + '\n  '
        removed |= ({'components', 'expressions'} & names) - {first}
    if 'collections' in names and 'algorithm' not in names and not declared:
        if 'geometry' in names:   # beside an older geometry block, the statements join that block (it reads the same statements)
            removed.add('collections')
            # at the start: the collections section was worked out before the geometry that reads it
            new_body['geometry'] = '\n' + by_name['collections']['body'].strip('\n') + '\n' + _local_groups(by_name['geometry']['body'])
        else:
            renamed['collections'], new_body['collections'] = steps, _flatten_modules(by_name['collections']['body'])
    if 'geometry' in names and 'geometry' not in new_body:
        body = _local_groups(by_name['geometry']['body'])
        if body != by_name['geometry']['body']:
            new_body['geometry'] = body
    if 'primitive' in names and 'algorithm' not in names:
        renamed['primitive'] = steps
    if (declared or steps in renamed.values()) and 'descriptor' in names:
        # an algorithm is always ordered by what depends on what: `execution Dataflow` is implied, and refused
        cleaned = re.sub(r'\s*\bexecution\s+Dataflow\s*;', '', by_name['descriptor']['body'])
        if cleaned != by_name['descriptor']['body']:
            new_body['descriptor'] = cleaned
    result = source
    for row in sorted(rows, key=lambda item: item['start'], reverse=True):
        name = row['name']
        if name in removed:
            result = result[:row['start']] + result[row['end']:]
            continue
        if name in new_body:
            result = result[:row['open'] + 1] + new_body[name] + result[row['end'] - 1:]
        if name in renamed:
            result = result[:row['start']] + renamed[name] + ' ' + result[row['open']:]
    targets = {'components': steps + '.', 'expressions': steps + '.',
               'collections': 'geometry.' if 'geometry' in names and 'algorithm' not in names else steps + '.'}
    for word, target in targets.items():
        if word in names:   # components.first.product -> algorithm.first.product
            clean = mask(result)
            for found in reversed(list(re.finditer(r'(?<![\w.])' + word + r'\.', clean))):
                result = result[:found.start()] + target + result[found.end():]
    return result
