"""LOOM as a knowledge graph the helper's model walks (Preferences > Assistant > Helper answers: "Model + knowledge graph").

The other designs either look the answer up for the model and let it pick (the normal helper, help_agent.py) or hand it everything at once (help_manual.py).
Here the model is given a map of what LOOM has (workspaces, tabs and groups, Preferences pages, tutorials, the class library's families, the MT
language) and tools to move through it:

    search(words)   the pages that match, by meaning and by words
    open(page)      one page: what it is, where it is, and its links (the group it is in, the buttons beside it, the class it inserts, the tutorial steps
                    and FAQ answers that use it; for a class, its inputs, outputs and a real use from the library)

and it answers from the pages it opened. Every page is built from what the app already knows about itself (the feature registry, the class library, the
tutorials, the FAQ, the MT grammar), so the graph is always the app as it is. The one check on the answer: every place it names (a tab, a group, a
button) is a real one; when it is not, the model is told which, once, and asked again.
"""
from __future__ import annotations

import json
import math
import re
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

STEPS = 8            # tool calls before the model must answer
SECONDS = 60.0       # the whole walk
CONTEXT = 16384      # the map (~4K tokens), the pages opened and the talk
WORD = re.compile(r'[a-z0-9]+')
STOP = frozenset('a an and are as at be by can do does for from how i in is it me my of on or the this to what when where which with you your'.split())


def _words(text: str) -> list[str]:
    split = re.sub(r'([a-z])(\d)', r'\1 \2', str(text))      # a name's number apart: extrude12 is extrude and 12 (M6 and 3D stay whole)
    return [word for word in WORD.findall(split.lower()) if word not in STOP]


def _slug(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', str(text).lower()).strip('-')


@lru_cache(maxsize=1)
def graph() -> dict:
    """{id: page}: every page with its kind, title, place, text and links [(relation, id)]. Built once per server from the app's own knowledge."""
    from mtstudio.studio import feature_registry, studio_help
    pages: dict = {}

    def page(pid, kind, title, text='', place='', **extra):
        pages.setdefault(pid, {'id': pid, 'kind': kind, 'title': title, 'text': text, 'place': place, 'links': [], **extra})
        return pages[pid]

    seen: set = set()

    def link(a, relation, b, back):
        if a in pages and b in pages and a != b and (a, relation, b) not in seen:
            seen.add((a, relation, b))
            pages[a]['links'].append((relation, b))
            pages[b]['links'].append((back, a))

    registry = feature_registry.load()['features']
    # the ribbon: workspace > tab > group > button
    for row in registry:
        if row.get('kind') != 'ribbon' or (row.get('status') or 'built') != 'built':
            continue
        workspace, tab, block = row.get('workspace') or 'Design', row.get('tab') or '', row.get('block') or ''
        ws, tb, gr = f'workspace:{_slug(workspace)}', f'tab:{_slug(workspace)}/{_slug(tab)}', f'group:{_slug(workspace)}/{_slug(tab)}/{_slug(block)}'
        page(ws, 'workspace', workspace, f'The {workspace} workspace.', workspace)
        page(tb, 'tab', tab, f'The {tab} tab of the {workspace} workspace.', f'{workspace} > {tab}')
        page(gr, 'group', block, f'The {block} group on the {tab} tab.', f'{workspace} > {tab} > {block}')
        link(ws, 'has tab', tb, 'in workspace'); link(tb, 'has group', gr, 'on tab')
        detail = row.get('detail') if isinstance(row.get('detail'), dict) else {}
        text = re.sub(r'\s+', ' ', str(row.get('summary') or '')).strip()
        use = str(detail.get('use_when') or '').strip()
        page(row['id'], 'button', row['name'], text + (f' Use it when: {use}' if use and use not in text else ''), feature_registry.where(row),
             keys=row.get('keys') or '', inserts=detail.get('class') or '')
        link(gr, 'has button', row['id'], 'in group')
    # Preferences: page > group > setting
    for row in registry:
        if row.get('kind') != 'setting':
            continue
        tab, block = row.get('tab') or 'General', row.get('block') or ''
        pp = f'prefs:{_slug(tab)}'
        page('prefs', 'preferences', 'Preferences', 'Preferences (the gear at the top right, or File > Preferences): every setting of LOOM.', 'Preferences')
        page(pp, 'preferences page', tab, f'The {tab} page of Preferences.', f'Preferences > {tab}')
        link('prefs', 'has page', pp, 'in')
        page(row['id'], 'setting', row['name'], re.sub(r'\s+', ' ', str(row.get('summary') or '')), f'Preferences > {tab} > {block} > {row["name"]}')
        link(pp, 'has setting', row['id'], 'on page')
    for row in registry:   # how the app behaves (autosave, undo, picking...)
        if row.get('kind') == 'behaviour':
            page(row['id'], 'behaviour', row['name'], re.sub(r'\s+', ' ', str(row.get('summary') or '')), feature_registry.where(row))
    # the class library: family > class (a button that inserts a class links to it)
    for row in registry:
        if row.get('kind') != 'class':
            continue
        family = '.'.join(row['name'].split('.')[:2]) if row['name'].count('.') >= 2 else row['name'].split('.')[0]
        fid = f'family:{_slug(family)}'
        page('library', 'library', 'Class library', 'The MT classes you can use in a model (Library panel, or by name in the code).', 'Library')
        page(fid, 'class family', family, f'MT library classes under {family}.', f'Library > {family}')
        link('library', 'has family', fid, 'in')
        detail = row.get('detail') if isinstance(row.get('detail'), dict) else {}
        use = str(detail.get('use_when') or '').strip()
        page(row['id'], 'class', row['name'], re.sub(r'\s+', ' ', str(row.get('summary') or '')) + (f' Use it when: {use}' if use else ''),
             f'Library > {family} > {row["name"]}', qualified=row['name'], detail=detail,
             words=' '.join(re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', row['name'].rsplit('.', 1)[-1]).split()))   # HoleSolid -> "Hole Solid"
        link(fid, 'has class', row['id'], 'in family')
    by_class = {p['qualified']: pid for pid, p in pages.items() if p['kind'] == 'class'}
    # the user's own models (linked to the classes they use: "which of my parts use EdgeFlange?"), and what the agents can call: the
    # harness tools and the app's commands (docs/harness/19: they were in the registry and not in the graph)
    from mtstudio.harness import class_facts as _class_facts
    library_root = Path(__file__).resolve().parents[2] / 'model_library'
    for row in registry:
        if row.get('kind') == 'model':
            mid = row['id']
            page('models', 'models', 'Your models', 'The models in the User Library (File > Open, or the Library panel).', 'Library > User Library')
            page(mid, 'model', row['name'], re.sub(r'\s+', ' ', str(row.get('summary') or '')), f"User Library > {row.get('source') or row['name']}")
            link('models', 'has model', mid, 'in')
            try:
                text = (library_root / str(row.get('source') or '')).read_text(encoding='utf-8', errors='replace')
            except OSError:
                continue
            for kind in dict.fromkeys(kind for kind, _ in _class_facts.MODULE.findall(text)):
                link(mid, 'uses class', f'class:{kind}', 'used in model')
        elif row.get('kind') in ('tool', 'command'):
            page('agent tools', 'agent tools', 'What the agents can call', 'The tools and commands the Chat, the step agent and outside agents (MCP) can call.', 'Agents')
            page(row['id'], row['kind'], row['name'], re.sub(r'\s+', ' ', str(row.get('summary') or '')), f"Agents > {row['kind']}s > {row['name']}")
            link('agent tools', 'has', row['id'], 'in')
    for row in registry:      # the geometry types (Solid, Plane, ClosedProfile...): what makes one and what takes one (docs/harness/19)
        if row.get('kind') == 'type':
            page(row['id'], 'type', row['name'], row.get('summary') or '', f'Library > types > {row["name"]}')
    for row in feature_registry.load().get('relations') or []:    # how classes are used together in the library (docs/harness/18)
        if row.get('kind') == 'feeds':
            link(row['from'], 'output goes to', row['to'], 'takes the output of')
        elif row.get('kind') == 'makes':
            link(row['from'], 'makes', row['to'], 'made by')
        elif row.get('kind') == 'takes':
            link(row['from'], 'goes into', row['to'], 'takes a')
    for pid, p in list(pages.items()):
        if p['kind'] == 'button' and p.get('inserts') in by_class:
            link(pid, 'inserts class', by_class[p['inserts']], 'inserted by button')
    _class_parts_and_concepts(registry, pages, by_class, link, page, library_root)
    # tutorials (lesson > step), the FAQ and the MT language, linked to the buttons they name
    names = sorted(((p['title'], pid) for pid, p in pages.items() if p['kind'] in ('button', 'setting') and len(p['title']) >= 4), key=lambda item: -len(item[0]))
    shorts: dict = {}   # a class by its short name, as tutorials and answers write it ("HoleSolid"): only names no other class shares
    for pid, p in pages.items():
        if p['kind'] == 'class' and re.fullmatch(r'[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+', p['qualified'].rsplit('.', 1)[-1]):
            shorts.setdefault(p['qualified'].rsplit('.', 1)[-1], []).append(pid)
    names += [(short, ids[0]) for short, ids in shorts.items() if len(ids) == 1]
    lessons: dict = {}
    for number, (title, text, source) in enumerate(studio_help._static_corpus()):
        if source.startswith('Tutorial') or source.startswith('Learn'):
            lesson = source.split(':')[0].strip()
            lid = f'tutorial:{_slug(lesson)}'
            page('tutorials', 'tutorials', 'Tutorials', 'The lessons in the Learn panel (Learn workspace, or the book icon).', 'Learn')
            page(lid, 'tutorial', source, f'{source} in the Learn panel.', f'Learn > {source}')
            link('tutorials', 'has lesson', lid, 'in')
            sid = f'{lid}#{len(lessons.setdefault(lid, []))}'
            lessons[lid].append(sid)
            page(sid, 'tutorial step', title, text, f'Learn > {source} > {title}')
            link(lid, 'has step', sid, 'step of')
        elif source.startswith('FAQ'):
            sid = f'faq:{number}'
            page(sid, 'faq', title, text, 'FAQ')
        elif source.startswith(('MT grammar', 'MT guide', 'Sketch language')):
            sid = f'mt:{_slug(title)[:60]}'
            page('mt', 'mt language', 'The MT language', 'How MT files are written: sections, statements, types, units, classes.', 'MT language')
            page(sid, 'mt language', title, text, f'MT language > {title}')
            link('mt', 'has section', sid, 'in')
        else:
            continue
        mentioned = {'class': 0, 'other': 0}     # up to 6 buttons and settings, and up to 4 classes, each
        for name, target in names:
            group = 'class' if pages[target]['kind'] == 'class' else 'other'
            if mentioned[group] < (4 if group == 'class' else 6) and re.search(rf'\b{re.escape(name)}\b', text):
                link(sid, 'mentions', target, 'mentioned in')
                mentioned[group] += 1
    places = _place_names(pages)
    for pid, p in list(pages.items()):      # how the app behaves: the buttons and classes its text names, as a tutorial step's are
        if p['kind'] == 'faq':
            _answer_links(pid, p['title'], p['text'], pages, link, places)
        if p['kind'] != 'behaviour':
            continue
        mentioned = {'class': 0, 'other': 0}
        for name, target in names:
            group = 'class' if pages[target]['kind'] == 'class' else 'other'
            if mentioned[group] < (4 if group == 'class' else 6) and re.search(rf'\b{re.escape(name)}\b', p['text']):
                link(pid, 'mentions', target, 'mentioned in')
                mentioned[group] += 1
        _answer_links(pid, p['title'], p['text'], pages, link, places)
    same: dict = {}       # a question asked as a behaviour and as a FAQ answer: the two pages are one answer
    for pid, p in pages.items():
        if p['kind'] in ('behaviour', 'faq'):
            same.setdefault(p['title'].strip().lower(), []).append(pid)
    for ids in same.values():
        for other in ids[1:]:
            link(ids[0], 'same question as', other, 'same question as')
    return pages


# A behaviour or FAQ answer names its places in words: "File > New MT file", "Preferences, Sketch editing", "press Ctrl+K", "Agentic, Versions",
# "Dimension (D)". Each is linked to the page it names (KNOWLEDGE_COVERAGE.md, 2026-12-21: 77 such pages had no link).
_KEY = re.compile(r'\b((?:(?:Ctrl|Alt|Shift|Cmd)\+)+(?:[A-Z0-9]|F\d{1,2}|Enter|Esc|PageUp|PageDown|Home|Delete))\b')
_AREAS = {'learn': 'tutorials', 'model library': 'library', 'library panel': 'library', 'user library': 'models', 'agents': 'agent tools'}
_PLACE_KINDS = ('workspace', 'tab', 'group', 'preferences page', 'setting', 'button', 'tutorials', 'library', 'models', 'mt language', 'preferences')


def _place_names(pages: dict) -> tuple:
    """({title in lower case: page ids}, {key in lower case: page ids}) of the places an answer can name."""
    titles: dict = {}
    for other, p in pages.items():
        if p['kind'] in _PLACE_KINDS and len(p['title']) >= 3:
            titles.setdefault(p['title'].lower(), []).append(other)
    keys: dict = {}
    for other, p in pages.items():
        for key in re.split(r'\s*[,/]\s*', str(p.get('keys') or '')):
            if key:
                keys.setdefault(key.lower(), []).append(other)
    for alias, target in _AREAS.items():        # the app's areas outside the ribbon that are pages under another title
        if target in pages:
            titles.setdefault(alias, []).append(target)
    return titles, keys


def _answer_links(pid: str, title: str, text: str, pages: dict, link, places: tuple) -> None:
    """Link an answer page to the places, keys and buttons it names, beyond the mention of a button by its exact title."""
    titles, keys = places
    found = []
    for place in re.findall(r'([A-Z][\w ]+(?:\s*(?:>|,)\s*[A-Z][\w ]+)+)', text):     # File > New MT file; Preferences, Sketch editing
        parts = [part.strip() for part in re.split(r'\s*(?:>|,)\s*', place) if part.strip()]
        for part in parts:
            words = part.split()
            runs = sorted(((a, b) for a in range(len(words)) for b in range(a + 1, len(words) + 1)), key=lambda run: run[0] - run[1])
            for a, b in runs:          # the longest run of words that names a page ("Choose File", "New MT file inside it")
                ids = titles.get(' '.join(words[a:b]).lower())
                if ids and (b - a > 1 or len(ids) <= 3) and words[a][:1].isupper():
                    found += ids[:3]
                    break
    for name in re.findall(r'\b(Learn|Model Library|User Library|Preferences)\b', text):     # an area named anywhere, not only in a path
        found += titles.get(name.lower(), [])[:1]
    for name in re.findall(r'\b([A-Z]\w*(?:\.[A-Z]\w*){2,})\b', text):                     # a class by its full name: Geometry.Solids.Box
        if f'class:{name}' in pages:
            found.append(f'class:{name}')
    for key in _KEY.findall(text):
        found += keys.get(key.lower(), [])[:2]
    for word in re.findall(r'\b(?:a|an|the)\s+([a-z][a-z ]{2,30}?)\?', title.lower()):    # "What is a fillet?": the button of that name
        found += [other for other in titles.get(word.strip(), []) if pages[other]['kind'] == 'button'][:2]
    linked = {target for _, target in pages[pid]['links']}
    for target in dict.fromkeys(found):
        if target not in linked:       # a button the answer already mentions by its name is not linked twice
            link(pid, 'names place', target, 'named in answer')


def _class_parts_and_concepts(registry: list, pages: dict, by_class: dict, link, page, library_root: Path) -> None:
    """A class page linked to the classes it is built of (`module Simulation.Interfaces.AnalysisResult result;`) and to its concepts (`concepts {
    Interfaces.AnalysisInterface; }`): a concept that is a class or a geometry type links to that page; one that is neither (SPS.Core.Profile,
    Documents.Type) gets a concept page, so the classes that share it link to each other. The 220 interfaces, Documents types and Analysis declarations
    take and make no geometry type, so without this they linked only to their family (KNOWLEDGE_COVERAGE.md, 2026-12-21)."""
    from mtstudio.harness import class_facts as _class_facts
    by_end: dict = {}
    for qualified in by_class:
        parts = qualified.split('.')
        for cut in range(1, len(parts)):
            by_end.setdefault('.'.join(parts[cut:]), []).append(qualified)
    types = {p['title']: pid for pid, p in pages.items() if p['kind'] == 'type'}

    def resolve(name: str, home: str) -> str | None:
        if name in by_class:
            return by_class[name]
        ends = by_end.get(name) or []
        near = [q for q in ends if q.split('.')[0] == home] or ends
        if len(near) == 1:
            return by_class[near[0]]
        short = name.rsplit('.', 1)[-1]
        return types.get(short)

    for row in registry:
        if row.get('kind') != 'class' or row['id'] not in pages:
            continue
        try:
            text = (library_root / str(row.get('source') or '')).read_text(encoding='utf-8-sig', errors='replace')
        except OSError:
            continue
        home = row['name'].split('.')[0]
        for kind in dict.fromkeys(kind for kind, _ in _class_facts.MODULE.findall(text)):
            target = resolve(kind, home)
            if target:
                link(row['id'], 'has part', target, 'part of')
        for block in re.findall(r'\bconcepts\s*\{([^}]*)\}', text):
            for name in dict.fromkeys(re.findall(r'([A-Za-z_][\w.]*)\s*;', block)):
                target = resolve(name, home)
                if not target:
                    target = f'concept:{name}'
                    page(target, 'concept', name, f'The concept {name}: the classes that are a kind of it.', f'Library > concepts > {name}')
                link(row['id'], 'is a', target, 'has kind')


def _class_words(p: dict) -> set:
    """A page's title words; a class page also by its short name in words ("Geometry.Operations.HoleSolid": hole, solid)."""
    return set(_words(p['title'])) | set(_words(p.get('words') or ''))


def _with_synonyms(query: str) -> set:
    """The query's words with the words the classes use for them (join: union, round: fillet), the step agent's table."""
    from mtstudio.harness.step_agent import SYNONYMS
    asked = set(_words(query))
    return asked | {word for asked_word in asked if asked_word in SYNONYMS for word in _words(SYNONYMS[asked_word])}


def scope() -> str:
    """The map the model starts from: what LOOM has, by place, with the page ids to open (~4K tokens)."""
    pages = graph()
    lines = ['LOOM MAP (open a page by its id; search finds pages by words)']
    for ws in sorted((p for p in pages.values() if p['kind'] == 'workspace'), key=lambda p: p['title']):
        lines.append(f"\n{ws['title']} workspace [{ws['id']}]")
        for tab in sorted((pages[t] for rel, t in ws['links'] if rel == 'has tab'), key=lambda page: page['title']):
            groups = [f"{pages[g]['title']} [{g}]" for rel, g in tab['links'] if rel == 'has group']
            lines.append(f"  {tab['title']} tab: " + ', '.join(groups))
    prefs = [f"{pages[p]['title']} [{p}]" for rel, p in pages.get('prefs', {}).get('links', []) if rel == 'has page']
    lines.append('\nPreferences pages: ' + ', '.join(prefs))
    lessons = [f"{pages[t]['title']} [{t}]" for rel, t in pages.get('tutorials', {}).get('links', []) if rel == 'has lesson']
    lines.append('Tutorials: ' + ', '.join(lessons))
    families = [pages[f]['title'] for rel, f in pages.get('library', {}).get('links', []) if rel == 'has family']
    lines.append('Class library families: ' + ', '.join(families))
    lines.append('Also: the MT language [mt], the FAQ (search finds its answers), how the app behaves (search).')
    return '\n'.join(lines)


@lru_cache(maxsize=1)
def _spread() -> dict:
    """{word: the share of the searchable pages that have it}"""
    rows = [p for p in graph().values() if p['kind'] in ('button', 'setting', 'class', 'tutorial step', 'faq', 'mt language', 'behaviour', 'group', 'tab', 'type')]
    counts: dict = {}
    for p in rows:
        for word in set(_words(p['title'])) | set(_words(p['text'][:600])):
            counts[word] = counts.get(word, 0) + 1
    return {word: count / len(rows) for word, count in counts.items()}


def search(query: str, base_url: str = '', limit: int = 8) -> list[dict]:
    """The pages closest to the words: by meaning (the embedding model, when there is one) and by words, merged."""
    pages = graph()
    rows = [p for p in pages.values() if p['kind'] in ('button', 'setting', 'class', 'tutorial step', 'faq', 'mt language', 'behaviour', 'group', 'tab', 'type')]
    asked = _with_synonyms(query)
    common = {word for word in asked if _spread().get(word, 0) > 0.15}   # a word on most pages ("mt", "studio", "use") does not tell them apart
    asked = asked - common if asked - common else asked
    spread = _spread()
    weight = {word: min(2.0, max(0.5, math.log(1 / max(spread.get(word, 0.0005), 0.0005)) / 4)) for word in asked}   # 0.5 for a word on a third of the pages, 1 for one on 2%, 2 for one on a few
    ranks: dict = {}
    scored = []
    prior = {'button': 1.0, 'setting': 0.6, 'faq': 0.6, 'class': 0.3, 'behaviour': 0.3, 'mt language': 0.3, 'tutorial step': 0.0, 'group': 0.2, 'tab': 0.2, 'type': 0.2}
    for p in rows:   # a page named by the words beats one that only mentions them; a short page beats a long one that happens to share them
        title, body = _class_words(p), set(_words(p['text'][:600]))
        hits = len(asked & title)
        if not hits and not asked & body:
            continue
        rare = lambda words: sum(weight.get(word, 1.0) for word in words)   # a rare word ("comment") counts for more than a common one ("mt", "code")
        score = (4 / max(1, len(title)) + 2) * rare(asked & title) + 0.6 * rare(asked & body - title) + prior.get(p['kind'], 0) + (4 if p['title'].lower() in query.lower() else 0)
        scored.append((score, p['id']))
    for position, (_, pid) in enumerate(sorted(scored, reverse=True)[:limit * 3]):
        ranks[pid] = ranks.get(pid, 0) + 1 / (10 + position)
    from mtstudio.harness import class_finder
    if class_finder.ready():     # the classes the step agent would use for these words, ranked as it ranks them (docs/harness/19, item 6)
        for position, name in enumerate(class_finder.find(query, limit=3)):
            if f'class:{name}' in pages:
                ranks[f'class:{name}'] = ranks.get(f'class:{name}', 0) + 1.5 / (10 + position)
                for relation, button in pages[f'class:{name}']['links']:   # a person uses the button: it comes before the class page
                    if relation == 'inserted by button':
                        ranks[button] = ranks.get(button, 0) + 1.6 / (10 + position)
    else:
        class_finder.warm()
    if base_url:
        try:
            from mtstudio.studio import studio_help_embed
            passages = [(p['title'], f"{p['title']}. {p['text'][:300]}", p['id']) for p in rows]
            for position, (index, value) in enumerate(studio_help_embed.similar(base_url, query, passages, limit=limit * 3)):
                if value >= 0.35:
                    ranks[rows[index]['id']] = ranks.get(rows[index]['id'], 0) + 1 / (10 + position)
        except Exception:
            pass
    best = sorted(ranks, key=ranks.get, reverse=True)[:limit]
    return [{'id': pid, 'kind': pages[pid]['kind'], 'title': pages[pid]['title'], 'place': pages[pid]['place']} for pid in best]


def _input_line(entry: dict) -> str:
    """'diameter: Length = 6 mm, 0.1 to 100000 mm (optional)': one input as the contract reads it."""
    unit = f" {entry['unit']}" if entry.get('unit') else ''
    text = f"{entry['name']}: {entry['type']}"
    if entry.get('default') not in (None, '', []):
        text += f" = {entry['default']:g}{unit}" if isinstance(entry['default'], (int, float)) and not isinstance(entry['default'], bool) else f" = {entry['default']}"
    if entry.get('range'):
        text += f", {entry['range'][0]:g} to {entry['range'][1]:g}{unit}"
    if entry.get('choices'):
        text += ', one of ' + ' / '.join(map(str, entry['choices']))
    return text + ('' if entry.get('required') else ' (optional)')


def open_page(pid: str, root: Path | None = None) -> dict:
    """One page with its links; a class page also has its inputs, outputs and one real use from the library."""
    pages = graph()
    p = pages.get(pid) or next((q for q in pages.values() if q['title'].lower() == str(pid).lower()), None)
    if not p:
        return {'error': f'No page {pid!r}. Use an id from the map or from search.'}
    out = {'id': p['id'], 'kind': p['kind'], 'title': p['title'], 'place': p['place'], 'text': p['text'][:1500]}
    if p.get('keys'):
        out['key'] = p['keys']
    links: dict = {}
    for relation, target in p['links']:
        links.setdefault(relation, [])
        if len(links[relation]) < (60 if p['kind'] == 'type' else 25):
            links[relation].append(f"{pages[target]['title']} [{target}]")
    out['links'] = links
    if p['kind'] == 'class':
        # what it returns, which way it works and what it is not for (docs/harness/18, phase 1): the same facts the step agent reads
        from mtstudio.harness import class_facts
        found = class_facts.of(p.get('qualified') or '')
        if found:
            out['facts'] = found
    detail = p.get('detail') or {}
    if p['kind'] == 'class' and 'requires' in detail:    # the contract's own reading (the registry builds it from class_schema: one reader)
        out['inputs'] = [_input_line(entry) for entry in detail.get('inputs') or []]
        out['outputs'] = [f"{entry['name']}: {entry['type']}" for entry in detail.get('outputs') or []]
        if detail['requires']:
            out['rules'] = [rule['why'] for rule in detail['requires']]
        if detail.get('examples'):
            out['example'] = detail['examples'][0]['text'][:600]
    elif p['kind'] == 'class' and root is not None:
        try:
            from mtstudio.studio.chat.edit import find_class
            found = find_class(root, p['qualified'], limit=1)['classes'][0]
            out.update(inputs=found['inputs'], outputs=found['outputs'], example=found['example'][:600])
        except Exception:
            pass
    return out


TOOLS = [
    {'type': 'function', 'function': {'name': 'search', 'description': 'Find pages of the LOOM knowledge graph by words or meaning (buttons, settings, classes, tutorial steps, FAQ answers, MT language).',
                                      'parameters': {'type': 'object', 'properties': {'words': {'type': 'string', 'description': 'what to look for'}}, 'required': ['words']}}},
    {'type': 'function', 'function': {'name': 'open', 'description': 'Read one page: what it is, where it is in the app, and its links (group, buttons beside it, class it inserts, tutorial steps and FAQ that use it).',
                                      'parameters': {'type': 'object', 'properties': {'page': {'type': 'string', 'description': 'a page id from the map or from search'}}, 'required': ['page']}}},
]
SYSTEM = ('You are the helper inside LOOM, a parametric CAD application where every feature is a line of MT code. You answer questions about using '
          'LOOM and writing MT. You know LOOM only through its knowledge graph: start from the map below, use search and open to find the pages '
          'that answer the question (open the page itself, not just its name in a list), then answer from what you read. Name the real button and its '
          'place exactly as the page gives it (workspace > tab > group > button, and its key), and the steps the page describes. If the pages do not cover '
          'the question, say that LOOM does not have it or that you do not know, and name the nearest thing you found. A question that is not about '
          'LOOM or MT: say it is outside what you help with, without searching. Keep the answer short: a sentence or a few steps. Never invent menus, '
          'dialogs, fields or steps.\n\n')


def _chat(helper: dict, messages: list, seconds: float, tools: list | None = None) -> dict:
    body = {'model': helper['model'], 'stream': False, 'think': False, 'keep_alive': '30m', 'messages': messages, **({'tools': TOOLS if tools is None else tools} if tools != [] else {}),
            'options': {'temperature': 0.1, 'num_predict': 500, 'num_ctx': CONTEXT}}
    request = urllib.request.Request(helper['base_url'].rstrip('/').removesuffix('/v1') + '/api/chat', data=json.dumps(body).encode('utf-8'),
                                     headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(request, timeout=max(5.0, seconds)) as response:
        return json.loads(response.read().decode('utf-8')).get('message') or {}


def _places_named(text: str) -> list[str]:
    """The "A > B > C" places an answer names."""
    def tidy(place):   # ("(Design > Solid > Change / Fillet)": the closing bracket is not part of the place)
        place = place.strip(' *.`,;:')
        while place.endswith(')') and place.count(')') > place.count('('):
            place = place[:-1].rstrip(' *.`')
        return place
    return [tidy(m) for m in re.findall(r'((?:\*\*)?[A-Z][\w &/()-]*(?:\*\*)?(?:\s*>\s*(?:\*\*)?[A-Z][\w &/()-]*(?:\*\*)?)+)', text)]


def _unknown_places(text: str) -> list[str]:
    """Places in the answer that are not in the graph (every part of a path must be a real workspace, tab, group, button or setting name)."""
    known = {p['title'].lower() for p in graph().values()} | {'file', 'preferences', 'learn', 'library', 'inspect', 'view', 'edit', 'help'}
    bad = []
    for place in _places_named(text):
        parts = [re.sub(r'\(key \w+\)|\*', '', part).strip().lower() for part in place.split('>')]
        missing = [part for part in parts if part and part not in known and not all(piece.strip() in known for piece in part.split('/'))]
        if missing:
            bad.append(place)
    return bad


_MENUS = ('file', 'edit', 'view', 'help', 'inspect', 'insert')   # the menus and panels outside the ribbon, not pages of the graph


@lru_cache(maxsize=1)
def _real_paths() -> dict:
    """{name: [place, ...]}: every page's place as its parts ("design", "solid", "modify / fillet", "fillet"), found by any name in it (a group called
    "Modify / Fillet" by "modify" and by "fillet" too)."""
    index: dict = {}
    for p in graph().values():
        parts = tuple(re.sub(r'\(key [^)]*\)', '', part).strip().lower() for part in str(p['place']).split(' > ') if part.strip())
        for part in set(parts):
            for name in {part, *(piece.strip() for piece in part.split('/'))}:
                index.setdefault(name, []).append(parts)
    return index


def _same(said: str, real: str) -> bool:
    return said == real or said in (piece.strip() for piece in real.split('/')) or said.replace(' > ', ' / ') == real


def _inside(said: list, real: tuple) -> bool:
    """The places said, in order, within the real place (a level may be left out: "Review > Manage > Preferences")."""
    at = 0
    for part in said:
        while at < len(real) and not _same(part, real[at]):
            at += 1
        if at == len(real):
            return False
        at += 1
    return True


def wrong_paths(text: str) -> list[str]:
    """The "A > B > C" places an answer names that are not where it says in the app: each part a real name AND inside the one before it (the Exchange
    group is not on the Insert tab). The words around a place ("the Exchange group on the Insert tab (Design", "Fillet) to round corners") are left off
    before it is checked."""
    index, bad = _real_paths(), []
    for place in re.findall(r'((?:\*\*)?[A-Z][\w &/().-]*(?:\*\*)?(?:\s*>\s*(?:\*\*)?[\w][\w &/().-]*(?:\*\*)?)+)', text):
        parts = [re.sub(r'\(key [^)]*\)|\*|`', '', part).strip(' .,;:()').lower() for part in place.split('>')]
        parts = [part for part in parts if part]
        if len(parts) < 2 or (parts[0].split()[-1] in _MENUS and len(parts[0].split()) <= 3):
            continue
        heads = [' '.join(parts[0].split()[cut:]).strip(' (.,') for cut in range(len(parts[0].split()))]
        tails = [' '.join(parts[-1].split()[:cut]).strip(' ).,') for cut in range(len(parts[-1].split()), 0, -1)]
        if not any(_inside([head, *parts[1:-1], tail], real) for tail in tails for real in index.get(tail, ()) for head in heads):
            bad.append(place.strip(' *.`,;:'))
    return bad


def answer(root: Path, question: str, helper: dict | None, history: list | None = None, seconds: float = SECONDS) -> dict:
    """The model's walk through the graph and its answer; the reply lists the pages it read (`visited`) and cites the buttons it named as sources (so the
    page offers Show me)."""
    if not helper:
        return {'mood': 'confused', 'kind': 'gap', 'answer': 'No helper model is available (Preferences > Assistant > Helper model, and is Ollama running?).', 'sources': [], 'confidence': 'none', 'mode': 'graph'}
    started = time.monotonic()
    base_url = helper['base_url']
    messages = [{'role': 'system', 'content': SYSTEM + scope()}]
    for turn in (history or [])[-3:]:
        if isinstance(turn, dict) and turn.get('question') and turn.get('answer'):
            messages += [{'role': 'user', 'content': str(turn['question'])[:600]}, {'role': 'assistant', 'content': str(turn['answer'])[:1200]}]
    messages.append({'role': 'user', 'content': question})
    visited, trail, content, checked = [], [], '', False
    for _ in range(STEPS + 2):
        left = seconds - (time.monotonic() - started)
        if left <= 0:
            break
        try:
            message = _chat(helper, messages, left)
        except Exception as failure:
            return {'mood': 'confused', 'kind': 'failed', 'answer': f'The model did not answer: {failure}', 'sources': [], 'confidence': 'none', 'mode': 'graph', 'model': helper['model']}
        calls = message.get('tool_calls') or []
        messages.append({'role': 'assistant', 'content': message.get('content') or '', **({'tool_calls': calls} if calls else {})})
        if calls and len(trail) < STEPS:
            for call in calls[:3]:
                name = (call.get('function') or {}).get('name')
                args = (call.get('function') or {}).get('arguments') or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except ValueError:
                        args = {}
                if name == 'search':
                    result = search(str(args.get('words') or question), base_url)
                    trail.append(f"search: {args.get('words')}")
                elif name == 'open':
                    result = open_page(str(args.get('page') or ''), root)
                    if 'id' in result:
                        visited.append(result['id'])
                    trail.append(f"open: {args.get('page')}")
                else:
                    result = {'error': f'No tool {name!r}: use search or open.'}
                messages.append({'role': 'tool', 'content': json.dumps(result, ensure_ascii=False)[:4000]})
            continue
        content = re.sub(r'<think>.*?</think>', '', message.get('content') or '', flags=re.S).strip()
        bad = _unknown_places(content)
        if bad and not checked:   # once: say which places are not in LOOM and let it look again
            checked = True
            messages.append({'role': 'user', 'content': f"These places are not in LOOM: {'; '.join(bad)}. Use only places from pages you opened (search and open again if needed), then answer."})
            continue
        break
    pages = graph()
    named = [pid for pid in dict.fromkeys(visited) if pages[pid]['kind'] == 'button' and pages[pid]['title'].lower() in content.lower()]
    sources = [{'ref': pid, 'title': pages[pid]['title'], 'source': pages[pid]['place']} for pid in named]
    declined = bool(re.search(r"\b(do not know|don't know|not sure|does not have|doesn't have|outside what|no such)\b", content, re.I))
    return {'mood': 'happy' if content and not declined else 'confused', 'kind': 'answer' if content and not declined else 'gap', 'title': '', 'answer': content or 'The model gave no answer in time.',
            'worded_by_model': True,   # (its own words: the page's "I am not sure…" wrapper is for looked-up passages)
            'sources': sources, 'confidence': 'medium' if content and not declined and not _unknown_places(content) else 'low' if content else 'none', 'mode': 'graph', 'model': helper['model'],
            'by_model_only': True, 'by_graph': True, 'visited': list(dict.fromkeys(visited)), 'trail': trail, 'seconds': round(time.monotonic() - started, 1)}
