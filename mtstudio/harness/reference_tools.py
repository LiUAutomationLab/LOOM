"""Two tools that keep agents from building blind, in the app and over MCP alike (2026-12-10, after the cloud test of practice 3.1):

- `mt.reference`: one short lookup across everything an agent can use, by topic. Each row points at the one place that thing is written
  (a sketch statement's form in mtstudio/kernel/sketch_grammar.py, a class's signature in the library, a tool's schema, a skill's file)
  and names the tool that opens it whole. It explains nothing twice: a row is the form, a name and a line, never a copied page, so a
  small model's context stays clean and the text cannot drift from its source.
- `part.sources`: the clarification step for a part built from a drawing or a description. Before building, the agent lists every size
  it will use with where it comes from (a written dimension, a view relation such as two edges that are tangent, a note on the sheet, or
  an assumption) and every conflict it sees between the sheet's notes and its dimensions. The volume is never a source: it only checks.
  What is not a written dimension is shown to the person with the proposal (design_agent.check_and_propose), and the declared values
  count as traced numbers.
"""
from __future__ import annotations

import re

from mtstudio.harness.tools import Param, Tool, ToolError, register, result, source

WORD = re.compile(r'[a-z0-9]+')
KINDS = ('mt', 'sketch', 'selector', 'document', 'drawing', 'knowledge', 'class', 'tool', 'skill')   # mt: the model and assembly language's statements (mtstudio/language/mt_grammar.py)
SOURCE_KINDS = ('dimension', 'view', 'note', 'assumption', 'person', 'standard', 'page')


def _words(text: str) -> set[str]:
    return set(WORD.findall(str(text or '').lower()))


def _sketch_rows(words: set[str], limit: int) -> list[dict]:
    from mtstudio.kernel import sketch_grammar as grammar
    scored = []
    for form in grammar.FORMS:
        head_hit = form.head in words
        text_hits = len(words & (_words(form.meaning) | _words(form.pattern.replace(':', ' '))))
        if head_hit or text_hits >= max(1, min(2, len(words))):
            scored.append((3 * head_hit + text_hits, form))
    scored.sort(key=lambda item: -item[0])
    return [{'kind': 'sketch', 'form': form.pattern, 'meaning': form.meaning, 'example': grammar.example(form),
             'open': f'mt_grammar topic="sketch {form.head}"'} for _, form in scored[:limit]]


def _mt_rows(words: set[str], limit: int) -> list[dict]:
    """The model language's statement forms that match the words, each with an example the parser reads (mt_grammar.FORMS)."""
    from mtstudio.language import mt_grammar as grammar
    scored = []
    for form in grammar.FORMS:
        head_hit = form.head.lower() in words or form.section.lower() in words
        text_hits = len(words & (_words(form.meaning) | _words(form.pattern)))
        if head_hit or text_hits >= max(1, min(2, len(words))):
            scored.append((3 * head_hit + text_hits, form))
    scored.sort(key=lambda item: -item[0])
    return [{'kind': 'mt', 'form': form.pattern, 'section': form.section, 'meaning': form.meaning, 'example': form.example,
             **({'open': form.see} if form.see else {})} for _, form in scored[:limit]]


def _selector_rows(words: set[str], limit: int) -> list[dict]:
    """The face and edge selector words (kernel/selector_grammar.py) when the topic is about selecting, naming or picking faces or edges."""
    from mtstudio.kernel import selector_grammar as grammar
    if not words & {'selector', 'selectors', 'select', 'face', 'faces', 'edge', 'edges', 'corner', 'pick', 'picks', 'words'}:
        return []
    rows = []
    for kind in ('face', 'edge'):
        if kind in words or kind + 's' in words or not words & {'face', 'faces', 'edge', 'edges'}:
            rows.append({'kind': 'selector', 'form': f'{kind} selector: word {{, word}}', 'meaning': f'the {kind}s any word names; `at` points then pick the nearest',
                         'words': {row.word: row.meaning for row in grammar.KINDS[kind]}})
    rows += [{'kind': 'selector', 'form': row.word, 'meaning': row.meaning} for row in grammar.PICK_FORMS]
    return rows[:max(limit, 2)]


def _language_rows(words: set[str], limit: int) -> list[dict]:
    """The 3D sketch statements (sketch_grammar.FORMS_3D) and the document and drawing statements (document_grammar) the words ask about."""
    from mtstudio.kernel import sketch_grammar
    from mtstudio.language import document_grammar as documents
    rows = []
    if words & {'3d', 'sketch3d', 'space', 'path', 'spatial'}:
        rows += [{'kind': 'sketch', 'language': 'Sketch3D', 'form': form.pattern, 'meaning': form.meaning, 'example': sketch_grammar.example(form)}
                 for form in sketch_grammar.FORMS_3D if form.head in words or not words & set(sketch_grammar.BY_HEAD_3D)]
    row = lambda kind, form: {'kind': kind, 'place': form.place, 'form': form.pattern, 'meaning': form.meaning, 'example': form.example}
    if words & {'drawing', 'view', 'views', 'section', 'detail', 'auxiliary', 'broken', 'sheet', 'notes'}:
        heads = {form.head for form in documents.DRAWING_FORMS}
        rows += [row('drawing', form) for form in documents.DRAWING_FORMS if form.head in words or not words & heads]
    if words & {'document', 'documents', 'requirement', 'requirements', 'table', 'tables', 'clause', 'paragraph', 'decision', 'message',
                'assumption', 'value', 'identity', 'attachment', 'descriptor', 'axis', 'cell', 'grid', 'standard', 'spec'} and 'drawing' not in words:
        named = [form for form in documents.FORMS if form.head in words or documents.PART_OF.get(form.head) in words]
        rows += [row('document', form) for form in (named or [form for form in documents.FORMS if form.place in ('file', 'document')])]
    if words & {'knowledge', 'note', 'notes', 'flag', 'definition', 'rationale', 'warning', 'fact', 'facts', 'returns', 'effects',
                'notfor', 'aliases', 'needs', 'shows', 'usewhen'}:
        from mtstudio.language import knowledge_grammar as knowledge
        facts = bool(words & {'fact', 'facts', 'returns', 'effects', 'notfor', 'aliases', 'needs', 'shows', 'usewhen', 'class'})
        for form in (knowledge.CLASS_FACTS if facts else knowledge.FORMS):
            if form.head.lower() in words or not words & {f.head.lower() for f in knowledge.FORMS + knowledge.CLASS_FACTS}:
                rows.append({'kind': 'knowledge', 'language': 'class facts' if facts else 'knowledge section', 'form': form.pattern,
                             'meaning': form.meaning, 'example': form.example})
    return rows[:max(limit, 6)]


def _mt_index() -> list[dict]:
    from mtstudio.language import mt_grammar as grammar
    return [{'kind': 'mt', 'section': form.section, 'form': form.pattern} for form in grammar.FORMS]


def _sketch_index() -> list[dict]:
    from mtstudio.kernel import sketch_grammar as grammar
    seen, rows = set(), []
    for form in grammar.FORMS:
        if form.head not in seen:
            seen.add(form.head)
            rows.append({'kind': 'sketch', 'statement': form.head, 'meaning': form.meaning})
    return rows


def _first_sentence(text: str, cap: int = 140) -> str:
    text = ' '.join(str(text or '').split())
    cut = re.split(r'(?<=[.!?])\s', text, maxsplit=1)[0]
    return cut if len(cut) <= cap else cut[:cap].rsplit(' ', 1)[0] + '...'


def _class_rows(context, topic: str, limit: int) -> list[dict]:
    try:
        found = context.get('library').search(topic, limit=limit)
    except Exception:   # noqa: BLE001  (a lookup never fails on one source)
        return []
    return [{'kind': 'class', 'name': item.qualified_name, 'what': _first_sentence(item.summary), 'open': f'mt_describe_class name="{item.qualified_name}"'}
            for item, _ in found]


BOOLEAN_WORDS = {'union', 'join', 'fuse', 'combine', 'merge', 'boolean', 'subtract', 'difference', 'cut', 'intersect', 'intersection', 'add', 'remove'}


def _input_rows(context, words: set[str]) -> list[dict]:
    """Where an operation is an input, not a class: the classes whose `operation` input takes join/cut/intersect, read from their signatures
    (an agent looking for Union or Subtract classes finds none; cloud test 3.1, 2026-12-10)."""
    if not words & BOOLEAN_WORDS:
        return []
    try:
        classes = context.get('library').classes()
    except Exception:   # noqa: BLE001
        return []
    found = []
    for item in (classes.values() if isinstance(classes, dict) else classes):
        inputs = {row['name']: row for row in getattr(item, 'inputs', []) or []}
        domain = str((inputs.get('operation') or {}).get('domain') or '')
        if 'join' in domain and 'targets' in inputs and getattr(item, 'scope', '') == 'standard':
            found.append(item.qualified_name)
    if not found:
        return []
    shown = ', '.join(name.rsplit('.', 1)[-1] for name in sorted(found)[:8])
    return [{'kind': 'input', 'name': 'operation + targets',
             'what': f'Join, cut and intersect are inputs of a feature, not classes: set operation ("join", "cut" or "intersect") and targets '
                     f'(the solids it works on) on any of {len(found)} classes, such as {shown}. With the part tools: part_join, part_cut.',
             'open': 'mt_describe_class name="<one of them>"'}]


def _tool_rows(words: set[str], limit: int, offered=None) -> list[dict]:
    from mtstudio.harness import tools as registry
    scored = []
    for key, tool in registry.REGISTRY.items():
        if offered is not None and key not in offered:
            continue
        hits = len(words & (_words(key.replace('.', ' ').replace('_', ' ')) | _words(tool.label))) * 2 + len(words & _words(tool.description))
        if hits >= 2:
            scored.append((hits, key, tool))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [{'kind': 'tool', 'name': key.replace('.', '_'), 'what': _first_sentence(tool.description)} for _, key, tool in scored[:limit]]


def _skill_rows(context, topic: str, limit: int) -> list[dict]:
    from mtstudio.harness import skills
    try:
        found, _ = skills.discover(context.root, context.state.get('project') or getattr(context, 'project', None))
    except OSError:
        return []
    return [{'kind': 'skill', 'name': skill.name, 'what': _first_sentence(skill.description), 'open': f'skill_read name="{skill.name}"'}
            for skill, _ in skills.match(topic, found, limit=limit)]


def _reference(context, topic='', kind='', limit=6):
    topic = ' '.join(str(topic or '').split())
    kind = str(kind or '').strip().lower()
    if kind and kind not in KINDS:
        raise ToolError(f'kind is one of {", ".join(KINDS)} (or leave it out for all).', hint='mt_reference(topic="chamfer", kind="sketch")')
    limit = max(1, min(int(limit or 6), 20))
    if not topic:
        if kind == 'mt':   # the model language's statements, one line each
            return result({'topic': '', 'rows': _mt_index(), 'note': 'Every MT statement form, by section. mt_reference(topic="<word>", kind="mt") gives one with its meaning and an example.'},
                          [source('doc', 'mtstudio/language/mt_grammar.py', 'The MT statement table')])
        if kind in ('', 'sketch'):   # the sketch language's statements, one line each: the index a skill points to
            return result({'topic': '', 'rows': _sketch_index(), 'note': 'Every sketch statement, one line each. mt_reference(topic="<statement>") gives its forms with an example.'},
                          [source('doc', 'mtstudio/kernel/sketch_grammar.py', 'The sketch grammar')])
        raise ToolError('Give a topic, such as "chamfer", "linear pattern", "hole" or "mate".', hint='mt_reference(topic="linear pattern")')
    words = _words(topic)
    rows = []
    if kind in ('', 'mt'):
        rows += _mt_rows(words, limit if kind else min(limit, 3))
    if kind in ('', 'selector'):
        rows += _selector_rows(words, limit)
    if kind in ('', 'sketch', 'document', 'drawing', 'knowledge'):
        rows += [row for row in _language_rows(words, limit) if not kind or row['kind'] == kind]
    if kind in ('', 'sketch'):
        rows += _sketch_rows(words, limit)
    if kind in ('', 'class'):
        rows += _input_rows(context, words)
        rows += _class_rows(context, topic, limit if kind else min(limit, 5))
    if kind in ('', 'tool'):
        rows += _tool_rows(words, limit if kind else min(limit, 4))
    if kind in ('', 'skill'):
        rows += _skill_rows(context, topic, limit if kind else 2)
    note = ('Each row is the short form; `open` names the tool that gives it whole. Sketch forms are the exact statements the parser accepts.'
            if rows else 'Nothing matches those words. Try a CAD word (extrude, hole, fillet, pattern, mate, flange) or kind="sketch".')
    return result({'topic': topic, 'rows': rows, 'note': note}, [source('doc', 'mt.reference', f'Reference for {topic}')])


# ---- the clarification step -----------------------------------------------------------------------------------------------------
LINE = re.compile(r'^\s*(?P<name>[^=|]+?)\s*=\s*(?P<value>[^|]+?)\s*\|\s*(?P<kind>[a-z]+)\s*(?::\s*(?P<why>.*))?$', re.I)
NUMBER = re.compile(r'[-+]?\d+(?:\.\d+)?')


def parse_sources(sizes) -> list[dict]:
    rows = []
    for raw in sizes or []:
        text = str(raw or '').strip()
        found = LINE.match(text)
        if not found:
            raise ToolError(f'Write each size as "name = value | source: why", not {text[:80]!r}.',
                            hint='part_sources(sizes=["rack depth = 16 mm | view: top view, the rack sides are tangent to the Ø16 bosses", "hole centres = 164 mm | dimension"])')
        kind = found['kind'].lower()
        why = (found['why'] or '').strip()
        if kind not in SOURCE_KINDS:
            raise ToolError(f'{found["name"].strip()}: the source is one of {", ".join(SOURCE_KINDS)}, not {kind!r}.',
                            hint='dimension: written on the drawing; view: what a view shows (tangent, aligned, same size); note: the sheet\'s words; person: they said it; '
                                 'standard: a project document, standard or library part; page: a web page you opened; assumption: your choice')
        if 'volume' in (kind + ' ' + why).lower() and kind != 'dimension':
            raise ToolError(f'{found["name"].strip()}: a size is never taken from the volume; the volume only checks the finished part.',
                            hint='Read it from a view (an edge tangent to another, two sizes the same), or say it is an assumption a person must confirm.')
        rows.append({'name': found['name'].strip(), 'value': found['value'].strip(), 'source': kind, 'why': why[:300]})
    return rows


SETTLED = ('dimension', 'person', 'standard')   # what a person need not confirm: they wrote it, said it, or it is their standard


def _same_page(why: str, url: str) -> bool:
    plain = lambda text: re.sub(r'^https?://(www\.)?', '', str(text or '').strip().lower()).rstrip('/')   # noqa: E731
    return plain(url).split('?')[0] in plain(why) or (len(plain(why)) > 12 and plain(why).split(' ')[0].split('?')[0].rstrip('/') == plain(url).split('?')[0])


def _sources(context, sizes, conflicts=None):
    if not isinstance(sizes, list) or not sizes:
        raise ToolError('List the sizes you will use, each "name = value | source: why".', hint='part_sources(sizes=["width = 60 mm | dimension", "depth = 16 mm | view: tangent to the Ø16 boss"])')
    rows = parse_sources(sizes)
    pages = [str(page['url']) for page in (context.state.get('web') or {}).get('pages', [])]
    for row in rows:   # a size "from a page" names a page this run really opened
        if row['source'] == 'page' and not any(_same_page(row['why'], url) for url in pages):
            raise ToolError(f"{row['name']}: you have not opened that page in this run.",
                            hint='page: the address of a page you read with web_open' + (f' ({"; ".join(pages[:4])})' if pages else '') + '. A size from memory is an assumption.')
    conflicts = [' '.join(str(item).split())[:300] for item in (conflicts or []) if str(item).strip()]
    earlier = context.state.get('size_sources') or {}      # a later call adds to the list, and a size named again takes its new value: each call
    new = {row['name'] for row in rows}                    # replaced the whole list, so 14 calls of one size each kept only the last (tic-tac-toe, 2026-12-22)
    rows = [row for row in earlier.get('sizes', []) if row['name'] not in new] + rows
    conflicts = list(dict.fromkeys([*earlier.get('conflicts', []), *conflicts]))
    context.state['size_sources'] = {'sizes': rows, 'conflicts': conflicts}
    confirm = [row for row in rows if row['source'] not in SETTLED]
    return result({'recorded': len(rows), **({'note': 'Next time give every size in this one call: each call costs a step.'} if len(new) == 1 and earlier.get('sizes') else {}), 'written_dimensions': sum(row['source'] == 'dimension' for row in rows),
                   'to_confirm': [f"{row['name']} = {row['value']} ({row['source']}: {row['why']})" for row in confirm] + [f'conflict: {item}' for item in conflicts],
                   'next': ('Build with these sizes. The ones to confirm are shown to the person with your proposal; '
                            'if one would change the part a lot and you can ask (the Chat), ask before building.') if confirm or conflicts else 'Every size has its source: build.'},
                  [source('doc', 'part.sources', 'Where each size comes from')])


def declared_numbers(state) -> list[float]:
    """The values the agent declared with their sources: numbers it may quote in its summary (the drawing's own numbers are not made up)."""
    out = []
    for row in ((state or {}).get('size_sources') or {}).get('sizes', []):
        out += [float(number) for number in NUMBER.findall(str(row.get('value', '')))]
    return out


def source_guards(state, drawn: bool) -> list[dict]:
    """The hand-in's word on the sizes: what a person must confirm, or that a part built from a drawing never said where its sizes came from."""
    declared = (state or {}).get('size_sources')
    if not declared:
        return [{'level': 'warn', 'code': 'sizes-undeclared', 'message': 'The agent did not say where its sizes came from (part_sources). '
                 'Check each size against the drawing, especially any that is not written on it.'}] if drawn else []
    confirm = [row for row in declared['sizes'] if row['source'] not in SETTLED]
    items = [f"{row['name']} = {row['value']} ({row['source']}: {row['why']})" for row in confirm] + [f'conflict: {item}' for item in declared['conflicts']]
    if not items:
        return [{'level': 'info', 'code': 'sizes-declared', 'message': f"All {len(declared['sizes'])} sizes are given: on the drawing, by the person or in a standard."}]
    return [{'level': 'warn', 'code': 'sizes-to-confirm', 'message': 'Confirm these sizes, they were read, looked up or assumed: ' + '; '.join(items[:8])
             + (f' (and {len(items) - 8} more)' if len(items) > 8 else '')}]


def sketch_guards(context) -> list[dict]:
    """The hand-in's word on the sketches (2026-12-10: every 3.1 build left typed coordinates with free degrees, and nothing said so):
    a sketch that does not solve or does not close fails; one with free degrees is a warning naming what still moves."""
    from mtstudio.harness import evaluators, model_lints  # noqa: F401  (model_lints registers sketch.validity)
    try:
        rows = {row['quantity']: row for row in evaluators.run('sketch.validity', context, {})}
    except Exception:   # noqa: BLE001  (no sketches, or a model that does not build: other guards speak to that)
        return []
    guards = []
    for quantity, code, text in (('unsolved_sketches', 'sketch-unsolved', 'do not solve'), ('open_profiles', 'sketch-open', 'do not close')):
        row = rows.get(quantity) or {}
        if (row.get('value') or 0) > 0:
            guards.append({'level': 'fail', 'code': code, 'message': f'{row["value"]:g} sketch(es) {text}: {row.get("note") or ""}'.rstrip(': ')})
    free = rows.get('free_degrees') or {}
    if (free.get('value') or 0) > 0:
        guards.append({'level': 'warn', 'code': 'sketch-under-defined', 'message': f'The sketches are not fully defined ({free["value"]:g} free degrees): '
                       f'{free.get("note") or ""}. Tie what still moves to the datum, a relation or a named parameter (skill sketching).'})
    unchecked = (rows.get('unchecked_sketches') or {}).get('value') or 0
    if unchecked:
        guards.append({'level': 'info', 'code': 'sketch-unchecked', 'message': f'{unchecked:g} sketch(es) have dimensions written as expressions, which the check cannot solve from the text: flex them.'})
    return guards


def register_all() -> None:
    register(Tool('mt.reference', 'Look anything up, briefly', 'One short lookup by topic across the MT model and assembly language and the sketch language '
                  '(the exact statement forms the parser accepts, with an example), the library classes, the harness tools and the skills. Each row is a line and names the tool that opens '
                  'it whole (mt_describe_class, skill_read, mt_grammar). With no topic: every sketch statement, one line each (kind="mt": every MT statement form). Use it before guessing a name.',
                  (Param('topic', 'string', 'What you want, in a few words: "chamfer", "linear pattern", "hole", "mate", "sheet flange"', False, default=''),
                   Param('kind', 'string', 'Only one kind: mt (model and assembly statements), sketch (2D and 3D), selector (face and edge words), document (blocks of a document), drawing (the blocks and view statements of a drawing), knowledge (product knowledge and class facts), class, tool or skill (optional)', False, enum=('',) + KINDS, default=''),
                   Param('limit', 'integer', 'Rows per kind (default 6)', False, default=6)),
                  _reference, returns='{topic, rows: [{kind, form|name, meaning|what, example?, open?}], note}',
                  example='mt_reference(topic="linear pattern")'))
    register(Tool('part.sources', 'Say where each size comes from', 'The clarification step for a part built from a drawing or a description, before the '
                  'first feature: every size you will use as "name = value | source: why", source being dimension (written on the drawing), view (what a '
                  'view shows: tangent, aligned, the same size), note (the sheet\'s words), person (they said it), standard (a project document or a library part), '
                  'page (the address of a web page you opened) or assumption (your choice), and every conflict you see between the '
                  'sheet\'s notes and its dimensions. Never take a size from the volume: it only checks. What is not a written dimension goes to the person '
                  'with your proposal. Give all the sizes in one call (a later call adds to them).',
                  (Param('sizes', 'array', 'Each "name = value | source: why", such as "rack depth = 16 mm | view: top view, sides tangent to the Ø16 bosses"'),
                   Param('conflicts', 'array', 'Conflicts you see, such as "the sheet says symmetric, but detail A puts the last tooth 18 from the boss edge" (optional)', False, default=[])),
                  _sources, access='propose', returns='{recorded, written_dimensions, to_confirm, next}',
                  example='part_sources(sizes=["hole centres = 164 mm | dimension", "rack depth = 16 mm | view: sides tangent to the Ø16 bosses", '
                          '"plate thickness = 8 mm | person: they said 8", "corner radius = 5 mm | assumption: soft corners"])'))


register_all()
