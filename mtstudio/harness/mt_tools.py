"""Knowledge tools about the MT language and the app, all deterministic and all reading the real sources.

    find_class        which classes do this?                       (library search)
    describe_class    exactly what does this class take and give?  (its own declaration)
    find_usage        show me real code that uses it               (the library's own models)
    grammar           how does the language do X?                  (the language guides and the Standard skills)
    check_mt          is this MT valid? are these names real?      (the parser, the structure contract, the catalog)
    where_in_ribbon   where is this command in the app?            (the command map)

None of them calls a model, so they are tested and benchmarked on their own. A model loop offers them as tools and builds answers
from their results; an answer's sources are exactly what these tools read. Importing the module registers them.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from mtstudio.harness import mtlib, ribbon, search, skills
from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, provider, register, result, source
from mtstudio.language.mt_words import input_now

REPO = Path(__file__).resolve().parents[2]
DOCS = ('docs/architecture/ARCHITECTURE_AND_MT_GUIDE.md', 'docs/architecture/MT_GRAMMAR.md',
        'docs/architecture/MT_DOCUMENT_GRAMMAR.md', 'docs/architecture/MT_HARDWARE.md', 'docs/architecture/MT_SKETCH_LANGUAGE.md')   # and the Standard skills (skills/*/SKILL.md and their examples), see _doc_passages
INSTANCE_USE = re.compile(r'\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)\b')
BINDING = re.compile(r'^[ \t]*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*=\s*([^;]*);', re.M)


@provider('library')
def _library(context: ToolContext) -> mtlib.MtLibrary:
    return mtlib.MtLibrary(context.root)


@lru_cache(maxsize=1)
def _ribbon_rows() -> tuple:
    return tuple(ribbon.read_commands())


@provider('ribbon')
def _ribbon(context: ToolContext) -> tuple:
    return _ribbon_rows()


@lru_cache(maxsize=1)
def _doc_passages() -> tuple:
    rows = []
    for relative in DOCS:
        path = REPO / relative
        if not path.is_file():
            continue
        for chunk in re.split(r'\n(?=#{1,3} )', path.read_text(encoding='utf-8', errors='replace')):
            heading = chunk.split('\n', 1)[0].lstrip('# ').strip()
            body = re.sub(r'\s+', ' ', chunk).strip()
            if len(body) > 120:
                rows.append({'ref': f'{relative}#{heading}', 'heading': heading, 'text': body[:1800]})
    rows.extend(skills.passages())   # how to model a part, read a drawing, ...: the skills are guides too, so grammar finds their sections and examples
    return tuple(rows)


@provider('docs')
def _docs(context: ToolContext) -> tuple:
    return _doc_passages()


# ---- find_class -------------------------------------------------------------------------------------------------------------------

def _find_class(context, query, limit, scope):
    library = context.get('library')
    found = library.search(query, limit=limit, scope=scope)
    matches = [{**item.brief(), 'score': score} for item, score in found]
    return result({'query': query, 'matches': matches, 'note': '' if matches else 'No class matches most of those words. Try other words, or ask the user.'},
                  [source('class', item.qualified_name, item.summary[:80], path=item.source_path) for item, _ in found])


# ---- describe_class ---------------------------------------------------------------------------------------------------------------

def _describe_class(context, name):
    library = context.get('library')
    item, candidates = library.resolve(name)
    if item is None and candidates:
        raise ToolError(f'{name!r} is ambiguous: it names {len(candidates)} classes.', hint='Use the full name.', suggestions=[c.qualified_name for c in candidates])
    if item is None:
        suggestions = library.suggest(name)
        raise ToolError(f'There is no class called {name!r} in the library.', hint='Do not guess a name: use find_class, or one of the suggestions.' if suggestions else 'Use find_class to look for it.', suggestions=suggestions)
    return result(item.full(), [source('class', item.qualified_name, item.summary[:80], path=item.source_path)])


# ---- find_usage -------------------------------------------------------------------------------------------------------------------

def _find_usage(context, name, limit):
    library = context.get('library')
    item, candidates = library.resolve(name)
    if item is None:
        raise ToolError(f'There is no class called {name!r} in the library.', hint='Use find_class first.', suggestions=[c.qualified_name for c in candidates] or library.suggest(name))
    uses = library.usages(item.qualified_name, limit)
    return result({'class': item.qualified_name, 'examples': uses, 'note': '' if uses else 'No model in the library uses this class directly.'},
                  [source('class', item.qualified_name, item.summary[:80], path=item.source_path)] + [source('model', use['source_path'], use['in_class']) for use in uses])


# ---- grammar ----------------------------------------------------------------------------------------------------------------------

def _grammar(context, topic, limit):
    passages = context.get('docs')
    documents = [(index, [(row['heading'], 4.0), (row['text'], 1.0)]) for index, row in enumerate(passages)]
    ranked = search.rank(topic, documents, limit=limit * 3, coverage=0.5, minimum=2.0)
    terms = set(search.words(topic))
    if len(terms) == 1:   # one word alone must be what the passage is about, or it is only mentioned in passing
        ranked = [(index, score) for index, score in ranked if terms & set(search.words(passages[index]['heading']))]
    ranked = ranked[:limit]
    rows = [{'heading': passages[index]['heading'], 'ref': passages[index]['ref'], 'text': passages[index]['text'], 'score': score} for index, score in ranked]
    return result({'topic': topic, 'passages': rows, 'note': '' if rows else 'The language guides do not cover that.'},
                  [source('doc', row['ref'], row['heading']) for row in rows])


# ---- check_mt ---------------------------------------------------------------------------------------------------------------------

LINE_COLUMN = re.compile(r'\b[Ll]ine (\d+)\b(?:.*?\bcolumn (\d+)\b)?')


def quote_line(message: str, source: str) -> str:
    """A parse error with the line it is about, and a caret under the column: "Line 6: Expected an identifier (column 40)" alone left
    a model guessing for three tries (qwen3-coder copied `steps.<module>.solid` from a prompt and never saw why it failed)."""
    found = LINE_COLUMN.search(message or '')
    if not found:
        return message
    rows = (source or '').replace('\r\n', '\n').split('\n')
    number = int(found.group(1))
    if not 1 <= number <= len(rows):
        return message
    text = rows[number - 1].rstrip()
    quoted = f'{message}\n  line {number}: {text.strip()}'
    if found.group(2):
        column = int(found.group(2))
        lead = len(text) - len(text.lstrip())
        if lead < column <= len(text) + 1:   # columns are 1-based; the caret goes under the stripped text
            quoted += '\n' + ' ' * (len(f'  line {number}: ') + column - 1 - lead) + '^'
    return quoted


def _problem(level, message, line=0, suggestions=None):
    return {'level': level, 'message': message, 'line': line, 'suggestions': suggestions or []}


def check_fragment(library: mtlib.MtLibrary, text: str) -> dict:
    """Check statements such as `module X y; y.port = value;` against the real catalog: do the classes and ports exist?

    Not a compile: it cannot know whether values fit. It does catch what a model invents most often: classes that do not exist,
    inputs that do not exist, and references to outputs that are not there.
    """
    clean = mtlib.LINE_COMMENT.sub('', re.sub(r'/\*.*?\*/', '', text, flags=re.S))
    problems, instances, checked = [], {}, []
    for match in mtlib.MODULE_LINE.finditer(clean):
        reference, instance = match.group(1), match.group(2)
        line = clean.count('\n', 0, match.start()) + 1
        item, candidates = library.resolve(reference)
        if item is None:
            problems.append(_problem('error', f'There is no class {reference!r}.' if not candidates else f'{reference!r} is ambiguous.', line,
                                     [c.qualified_name for c in candidates] or library.suggest(reference)))
            continue
        instances[instance] = item
        checked.append(item.qualified_name)
    bound = {instance: set() for instance in instances}
    for match in BINDING.finditer(clean):
        instance, port, value = match.groups()
        line = clean.count('\n', 0, match.start()) + 1
        if instance in instances:
            item = instances[instance]
            port = input_now(item.qualified_name, port)
            if port not in {row['name'] for row in item.inputs}:
                from mtstudio.language import mt_place   # placeDx ... placeAngle on a module that makes a solid (audit AS-014)
                if mt_place.is_place_port(port) and mt_place.placeable({'outputs': item.outputs}):
                    continue
                problems.append(_problem('error', mt_place.refusal(instance, item.qualified_name, port) if mt_place.is_place_port(port) else
                                         f'{item.name} has no input called {port!r}.', line, [row['name'] for row in item.inputs]))
            else:
                bound[instance].add(port)
        for other, member in INSTANCE_USE.findall(value):   # references on the right-hand side, such as base.solid
            if other in instances and member not in {row['name'] for row in instances[other].inputs} | {row['name'] for row in instances[other].outputs}:
                problems.append(_problem('error', f'{instances[other].name} has no input or output called {member!r}.', line, [row['name'] for row in instances[other].outputs]))
    for instance, item in instances.items():
        missing = [row['name'] for row in item.inputs if row['required'] and row['name'] not in bound[instance]]
        if missing:
            problems.append(_problem('warning', f'{instance} ({item.name}) does not set: {", ".join(missing)}.'))
    return {'valid': not any(row['level'] == 'error' for row in problems), 'mode': 'fragment', 'compiled': False, 'problems': problems, 'classes': checked,
            'note': 'Checked against the library: class names, input names and output references. Not compiled; values are not checked.'}


def _check_mt(context, code, mode):
    source_text = code
    library = context.get('library')
    if len(source_text) > 200_000:
        raise ToolError('That is too long to check; send the part in question.')
    whole = bool(re.search(r'\bMT\s+[A-Za-z_]\w*\s*(<[^>]*>)?(?:\s+extends\s+[A-Za-z_][\w.]*)?\s*\{', source_text))
    if mode == 'auto':
        mode = 'file' if whole else 'fragment'
    if mode == 'fragment':
        outcome = check_fragment(library, source_text)
        from mtstudio.language import mt_grammar   # the statements must also read as MT: the parser says, the table says what to write
        written = mt_grammar.check(source_text, 'algorithm')
        if not written['ok']:
            outcome = {**outcome, 'valid': False, 'problems': [_problem('error', written['error'], 0, [f'{row["pattern"]}  e.g. {row["example"]}' for row in written['forms'][:3]])] + outcome['problems']}
        return result(outcome, [source('class', name) for name in outcome['classes']])
    problems, details = [], {}
    try:
        from mtstudio.language.mt_structure_contract import validate_structure
        details = validate_structure(source_text) or {}
    except Exception as error:   # the parser and the contract raise for anything they cannot accept: that is the finding
        from mtstudio.language import mt_grammar
        problems.append(_problem('error', quote_line(str(error), source_text), 0, [mt_grammar.explain(source_text, str(error))] if mt_grammar.explain(source_text, str(error)) else None))
    part = check_fragment(library, source_text)
    problems += part['problems']
    return result({'valid': not any(row['level'] == 'error' for row in problems), 'mode': 'file', 'compiled': False, 'problems': problems, 'classes': part['classes'],
                   'name': details.get('name'), 'role': details.get('role'), 'inputs': details.get('inputs'), 'outputs': details.get('outputs'),
                   'note': 'Parsed and checked against the MT structure contract and the library. Building the geometry is a separate step (the model.builds evaluator).'},
                  [source('class', name) for name in part['classes']])


# ---- where_in_ribbon --------------------------------------------------------------------------------------------------------------

def _where(context, query, limit):
    rows = list(context.get('ribbon'))
    library = context.get('library')
    item, _ = library.resolve(query) if re.match(r'^[A-Za-z_][\w.]*$', query.strip()) else (None, [])
    if item is not None:
        hits = [row for row in rows if row['class'] == item.qualified_name]
    else:
        documents = [(index, [(row['label'], 4.0), (row['tab'] + ' ' + row['panel'], 1.0), (row['tip'], 1.5), (row['class'].rsplit('.', 1)[-1] if row['class'] else '', 3.0)]) for index, row in enumerate(rows)]
        hits = [rows[index] for index, _ in search.rank(query, documents, limit=limit * 2, coverage=0.5)]
    named = [row for row in rows if row['label'].lower() == query.strip().lower()]      # a button of exactly that name first: "Section" and "Ball" are words many others share
    seen, picked = set(), []
    for row in [*named, *hits]:
        key = (row['workspace'], row['tab'], row['panel'], row['label'])
        if key not in seen:
            seen.add(key)
            picked.append({k: row[k] for k in ('workspace', 'tab', 'panel', 'label', 'class', 'action', 'key', 'tip', 'button')})
    picked = picked[:limit]
    return result({'query': query, 'locations': picked, 'note': '' if picked else 'No ribbon command matches. The class may be reachable only from the Code view or the command palette (Ctrl+K).'},
                  [source('command', f'{row["workspace"]}/{row["tab"]}/{row["panel"]}/{row["label"]}', row['label']) for row in picked])


def _feature(context, query, kind, limit):
    from mtstudio.studio import feature_registry
    kinds = None if kind in {'', 'any'} else (('gap', 'todo') if kind == 'open' else (kind,))   # parity: SolidCraft's commands and how LOOM answers each
    rows = feature_registry.search(query, kinds=kinds, limit=limit)
    return result({'query': query, 'matches': rows, 'note': '' if rows else 'Nothing in the feature registry matches. Try other words, or kind any.'},
                  [source('feature', row['id'], row['name']) for row in rows])


def register_tools():
    register(Tool('mt.find_class', 'Find a class', 'Search the MT library for classes by what they do. Use this when you do not know the exact class name. Returns the best matches with their summaries and input names.',
                  (Param('query', 'string', 'What the class should do, in a few words'), Param('limit', 'integer', 'How many matches to return', False, default=5),
                   Param('scope', 'string', 'standard, user, or all', False, enum=('all', 'standard', 'user'), default='all')),
                  _find_class, returns='{matches: [{qualified_name, summary, kind, inputs, outputs}]}', example='mt_find_class(query="spur gear", limit=5)'))
    register(Tool('mt.describe_class', 'Describe a class', 'Get the exact declaration of one MT class: its summary, every input with type, unit, default and allowed range, and its outputs. Always use this before stating what a class takes or gives. Fails with suggestions if the name is not a real class.',
                  (Param('name', 'string', 'The class name, such as Geometry.Solids.Box or Box'),), _describe_class,
                  returns='{qualified_name, summary, kind, inputs: [{name, type, unit, default, domain, required}], outputs}', example='mt_describe_class(name="Geometry.Solids.Box")'))
    register(Tool('mt.find_usage', 'Show real usage', 'Get real MT code from the library that uses a class: the module line and the lines that set its inputs. Use this to show a correct example instead of writing one from memory.',
                  (Param('name', 'string', 'The class name'), Param('limit', 'integer', 'How many examples', False, default=3)), _find_usage,
                  returns='{class, examples: [{source_path, instance, snippet}]}', example='mt_find_usage(name="Geometry.Solids.Box")'))
    register(Tool('mt.grammar', 'Look up the language', 'Search the MT language guides for how the language does something (modules, bindings, collections, algorithms, documents). Use this for questions about syntax and meaning, not about a particular class.',
                  (Param('topic', 'string', 'The construct or idea, in a few words'), Param('limit', 'integer', 'How many passages', False, default=3)), _grammar,
                  returns='{passages: [{heading, ref, text}]}', example='mt_grammar(topic="sketch linear pattern")'))
    register(Tool('mt.check', 'Check MT code', 'Check MT code before showing it to anyone. A whole class file is parsed and checked against the structure contract; a fragment of statements is checked against the library (do the classes, inputs and outputs exist?). Always check any MT you wrote.',
                  (Param('code', 'string', 'The MT text: a whole class file or a few statements'), Param('mode', 'string', 'auto, file or fragment', False, enum=('auto', 'file', 'fragment'), default='auto')),
                  _check_mt, returns='{valid, mode, problems: [{level, message, line, suggestions}], classes}', example='mt_check(code="module Geometry.Points.PointXYZ p;", mode="fragment")'))
    register(Tool('app.where_in_ribbon', 'Find a command', 'Find where a command or class is in the app: workspace, tab, panel and button, and its keyboard shortcut. Use this for "where do I find X" and "how do I do X in the app".',
                  (Param('query', 'string', 'A command name, a class name, or what it does'), Param('limit', 'integer', 'How many locations', False, default=3)), _where,
                  returns='{locations: [{workspace, tab, panel, label, class, key, button}]}', example='app_where_in_ribbon(query="extrude")'))

    register(Tool('app.feature', 'Find a feature', 'Look a feature of LOOM up in the feature registry: a ribbon button, a setting, a key or gesture, a command, an agent tool, a library class, or what is still open (kind open). Gives where to find it, its keys and how far it is built. Use this for "does LOOM have X", "how do I do X with the keyboard" and "what is missing".',
                  (Param('query', 'string', 'What the feature does or is called, in a few words'),
                   Param('kind', 'string', 'any, ribbon, setting, behaviour, command, tool, class, open (the plans), or parity (a SolidCraft command and how LOOM does it)', False, enum=('any', 'ribbon', 'setting', 'behaviour', 'command', 'tool', 'class', 'open', 'parity'), default='any'),
                   Param('limit', 'integer', 'How many matches', False, default=5)), _feature,
                  returns='{matches: [{id, kind, name, where, keys, status, summary}]}', example='app_feature(query="hole wizard")'))


register_tools()
