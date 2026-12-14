"""Stage 2 of the pipeline (docs/harness/23 section 3): the product tree, closest library part first.

From a checked request record (request_record.py): when the request names something to start from ("like the table", "the CUP
model"), code searches the user library for it. The library is small, so it is never searched on a guess: with nothing named, every
node is new (decided by the user, 2026-12-05). The model then answers one schema-forced call: the tree's part and assembly
nodes, each with a source from `vocabulary.NODE_SOURCES` and, for `library` or `variant`, one of the candidates by name (an enum of the
real names, so it cannot make one up). Code then checks and corrects the tree, with no model:

  * one root; every parent exists; ids are unique;
  * an assembly has two or more part or assembly children, else it is a part; a part has none, else it is an assembly;
  * `library` and `variant` name a candidate; `new` and `imported` name none; `imported` needs an attached cad file;
  * the root agrees with the record: an assembly request has an assembly root, a part request a part root;
  * document nodes are made by code from the record's document kinds, attached to the root;
  * a `source` question is asked when the person named something and the library has it more than once, or the model did not
    pick it (questions first).

A record whose deliverables are only `change` or `question` has no tree: it goes to the edit route or the helper.

    candidates(root, record)            the library parts that could be the start, best first
    propose(client, root, record)       the checked tree ({'nodes', 'candidates', 'questions', 'issues', 'telemetry'}), or None
    check(tree, record, candidates)     the same corrections on any tree (no model); returns (tree, issues)
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from mtstudio.harness import vocabulary as vocab
from mtstudio.harness.request_record import parse

# Projects never offered as a start: the bench's gold models (an answer key) and the step agent's scratch builds.
EXCLUDED_PROJECTS = ('PracticeProblems', '_StepBuild')
STOP = set('a an the of for with and or to in on at by from into like make me my our some this that it its new build create design model '
           'please can could would you i we want need one two three four five six kg mm cm m'.split())
MAX_CANDIDATES = 6
MAX_NODES = 16


def _queries(record: dict) -> list[str]:
    """What to search for: the named thing first, then the subject without numbers and small words, then its longest words alone."""
    words = [word for word in re.findall(r'[a-z]+', (record.get('subject') or '').lower()) if word not in STOP and len(word) > 2]
    out = [record.get('like') or '', ' '.join(words), *sorted(words, key=len, reverse=True)[:3]]
    return [query.strip() for query in dict.fromkeys(out) if query.strip()]


def wants_start(record: dict) -> bool:
    """The request itself says whether to start from something that exists: the person named it ("like the table", "the CUP model").
    The library is small, so it is never searched on a guess (decided by the user, 2026-12-05): no name, a new build."""
    return bool((record.get('like') or '').strip())


def candidates(root, record: dict, limit: int = MAX_CANDIDATES) -> list[dict]:
    """Library parts and assemblies (user library, composed classes) that could be the start, best first, each once. Empty unless the
    request names something to start from (wants_start)."""
    from mtstudio.harness import mtlib
    if not wants_start(record):
        return []
    library, best = mtlib.library(Path(root)), {}
    for rank, query in enumerate(_queries(record)):
        for item, score in library.search(query, limit=8, scope='user'):
            if item.kind != 'composed' or item.project in EXCLUDED_PROJECTS or item.name.startswith('_'):
                continue
            weight = score * (1.5 if rank == 0 and record.get('like') else 1.0)   # the thing the person named counts most
            if weight > best.get(item.qualified_name, (0, None))[0]:
                best[item.qualified_name] = (weight, item)
    ranked = sorted(best.values(), key=lambda pair: -pair[0])[:limit]
    return [{'name': item.qualified_name, 'short': item.name, 'project': item.project, 'summary': (item.summary or '')[:160],
             'score': round(weight, 2)} for weight, item in ranked]


def schema(names: list[str]) -> dict:
    node = {'type': 'object', 'required': ['id', 'kind', 'name', 'parent', 'source', 'library'], 'additionalProperties': False, 'properties': {
        'id': {'type': 'string', 'description': 'short, unique: base, leg, frame'},
        'kind': {'type': 'string', 'enum': ['assembly', 'part'], 'description': vocab.card('node kind')},
        'name': {'type': 'string', 'description': 'what it is, a few words'},
        'parent': {'type': 'string', 'description': 'the id of the assembly it belongs to; "" for the top node'},
        'source': vocab.enum_schema('node source'),
        'library': {'type': 'string', 'enum': ['', *names], 'description': 'for library or variant: the library part it is; else ""'},
        'count': {'type': 'integer', 'minimum': 1, 'maximum': 100, 'description': 'how many of it the parent holds'}}}
    node['required'].append('count')
    return {'type': 'object', 'required': ['nodes'], 'additionalProperties': False,
            'properties': {'nodes': {'type': 'array', 'minItems': 1, 'maxItems': MAX_NODES, 'items': node}}}


SYSTEM = """You split what a person asked for into a product tree: the top node, and for an assembly its parts and sub-assemblies.
You do not design the parts yet. Answer with the JSON only.

Node kinds: assembly (parts placed and joined: bolted, welded, hinged, resting on each other; a welded frame of several pieces is an
assembly), part (one solid piece made by one set of features). A part has no children.
Sources: {sources}
Start from a library part only when the person named it and it is among the candidates: variant when it is to be changed, library
when it is used as it is. With no candidates, every node is new. Pick library parts only from the candidates given, by their exact name. Give each kind of part once, with its count
(four equal legs: one node, count 4). Keep the tree small: the pieces a person would draw as separate parts, at most {max_nodes} nodes.

Example. "A small side table, 450 high, with four legs and a square top" with the candidate Table.TableAssembly:
{{"nodes": [{{"id": "table", "kind": "assembly", "name": "side table", "parent": "", "source": "variant", "library": "Table.TableAssembly", "count": 1}},
            {{"id": "top", "kind": "part", "name": "square top", "parent": "table", "source": "new", "library": "", "count": 1}},
            {{"id": "leg", "kind": "part", "name": "leg", "parent": "table", "source": "new", "library": "", "count": 4}}]}}"""


def messages_for(record: dict, found: list[dict]) -> list[dict]:
    sizes = '; '.join(f"{row['name']} {row['value']:g} {row['unit']} ({row['status']})" for row in record.get('sizes') or []) or 'none'
    listed = '\n'.join(f"- {row['name']}: {row['summary'] or row['short']}" for row in found) or '- none'
    user = (f"Asked for: {', '.join(record.get('deliverables') or [])}\nSubject: {record.get('subject')}\n"
            + (f"The person names: {record['like']}\n" if record.get('like') else '') + f"Sizes: {sizes}\n"
            + ''.join(f"Answered: {joint['about']} is {joint['kind']}\n" for joint in record.get('joints') or [])
            + f"Library candidates:\n{listed}")
    return [{'role': 'system', 'content': SYSTEM.format(sources=vocab.card('node source'), max_nodes=MAX_NODES)}, {'role': 'user', 'content': user}]


def _slug(text: str, taken: set) -> str:
    base = re.sub(r'[^a-z0-9]+', '_', str(text).lower()).strip('_')[:24] or 'node'
    name, number = base, 2
    while name in taken:
        name, number = f'{base}_{number}', number + 1
    return name


def check(tree: dict, record: dict, found: list[dict], context: dict | None = None) -> tuple[dict, list[str]]:
    """The tree corrected by rules, and what was corrected."""
    context, issues, names = context or {}, [], {row['name'] for row in found}
    nodes, ids = [], set()
    for row in (tree.get('nodes') or [])[:MAX_NODES]:
        if not isinstance(row, dict) or row.get('kind') not in ('assembly', 'part'):
            continue
        node_id = _slug(row.get('id') or row.get('name'), ids)
        if node_id != (row.get('id') or ''):
            issues.append(f'node id {row.get("id")!r} made unique: {node_id}')
        ids.add(node_id)
        nodes.append({'id': node_id, 'given_id': row.get('id') or '', 'kind': row['kind'], 'name': str(row.get('name') or node_id)[:80],
                      'parent': str(row.get('parent') or ''), 'source': row.get('source') if row.get('source') in vocab.NODE_SOURCES else 'new',
                      'library': str(row.get('library') or ''), 'count': max(1, min(100, int(row.get('count') or 1))) if str(row.get('count') or 1).isdigit() else 1,
                      'status': 'planned'})
    if not nodes:
        kind = 'assembly' if 'assembly' in record.get('deliverables', []) else 'part'
        nodes = [{'id': 'root', 'given_id': '', 'kind': kind, 'name': record.get('subject') or kind, 'parent': '', 'source': 'new',
                  'library': '', 'count': 1, 'status': 'planned'}]
        issues.append('no nodes came back: one new node made from the record')
    by_given = {node['given_id']: node['id'] for node in nodes if node['given_id']}
    for node in nodes:   # parents by the model's ids, then by ours
        parent = by_given.get(node['parent'], node['parent'])
        if parent and parent not in {other['id'] for other in nodes if other is not node}:
            issues.append(f'{node["id"]}: parent {node["parent"]!r} does not exist: put under the top node')
            parent = '?'
        node['parent'] = parent
    roots = [node for node in nodes if not node['parent']]
    if not roots:
        roots = [nodes[0]]
        nodes[0]['parent'] = ''
        issues.append('no top node: the first node made the top')
    root = roots[0]
    for extra in roots[1:]:
        extra['parent'] = root['id']
        issues.append(f'{extra["id"]}: a second top node: put under {root["id"]}')
    for node in nodes:
        if node['parent'] == '?':
            node['parent'] = root['id']
        if node['parent'] == node['id']:
            node['parent'] = root['id'] if node is not root else ''
    # a part with children is an assembly; an assembly needs two or more pieces (counting counts)
    for node in nodes:
        children = [child for child in nodes if child['parent'] == node['id']]
        if node['kind'] == 'part' and children:
            node['kind'] = 'assembly'
            issues.append(f'{node["id"]}: a part with parts in it: made an assembly')
        elif node['kind'] == 'assembly' and children and sum(child['count'] for child in children) < 2:
            node['kind'] = 'part'
            issues.append(f'{node["id"]}: an assembly of one piece: made a part')
    wants = record.get('deliverables') or []
    if 'assembly' in wants and root['kind'] == 'part' and not any(node['parent'] == root['id'] for node in nodes) and root['source'] == 'new':
        issues.append('an assembly was asked for, but the tree has one part: kept as a part (one piece)')
    split = 'part' in wants and 'assembly' not in wants and root['kind'] == 'assembly' and root['source'] == 'new'
    if split:   # the record and the tree disagree: the person decides (questions first), nothing is merged or split silently
        issues.append('a part was asked for, but the tree is an assembly: asked which')
    for node in nodes:
        if node['source'] in ('library', 'variant') and node['library'] not in names:
            issues.append(f'{node["id"]}: {node["source"]} names no candidate ({node["library"] or "none"}): made new')
            node['source'], node['library'] = 'new', ''
        elif node['source'] in ('new', 'imported') and node['library']:
            node['library'] = ''
        if node['source'] == 'imported' and 'cad file' not in (context.get('attachments') or []):
            node['source'] = 'new'
            issues.append(f'{node["id"]}: imported, but no cad file is attached: made new')
    # documents: made by code from the record, attached to the top node
    for kind in record.get('documents') or []:
        nodes.append({'id': _slug(kind, {node['id'] for node in nodes}), 'given_id': '', 'kind': 'document', 'name': kind, 'parent': root['id'],
                      'source': 'new', 'library': '', 'count': 1, 'status': 'planned', 'document': kind})
    # questions first: the person named something to start from, and the library has it more than once or not clearly
    questions, named = [], (record.get('like') or '').lower()
    if split:
        pieces = [node['name'] for node in nodes if node['parent'] == root['id'] and node['kind'] != 'document']
        questions.append({'topic': 'deliverable', 'about': root['id'], 'words': f'Make the {root["name"]} as one part, or as an assembly of '
                          f'{", ".join(pieces[:4])}{" and more" if len(pieces) > 4 else ""}?', 'options': ['one part', 'assembly']})
    starts = [node for node in nodes if node['source'] in ('library', 'variant')]
    if named and found and not starts:
        options = [row['name'] for row in found[:3]] + ['new']
        questions.append({'topic': 'source', 'about': root['id'], 'words': f'You named "{record["like"]}": start from one of these, or make it new?',
                          'options': options})
    elif named and not found:
        issues.append(f'"{record["like"]}" is not in the library: made new')
    used = {node['library'] for node in starts}
    for node in starts:   # a candidate another node starts from is that node's, not a rival for this one
        close = [row for row in found if row['name'] not in used and row['score'] >= 0.8 * next(
            (r['score'] for r in found if r['name'] == node['library']), 0)]
        if close:   # two library parts fit the name about as well: the person picks
            questions.append({'topic': 'source', 'about': node['id'], 'words': f'Start the {node["name"]} from which?',
                              'options': [node['library'], *[row['name'] for row in close][:2], 'new']})
    for node in nodes:
        node.pop('given_id', None)
    return {'nodes': nodes, 'questions': questions[:3]}, issues


def propose(client, root, record: dict, context: dict | None = None) -> dict | None:
    """The checked tree, or None when nothing is to be made (a change or a question)."""
    if not ({'part', 'assembly', 'document'} & set(record.get('deliverables') or [])):
        return None
    started, found = time.monotonic(), candidates(root, record)
    if record.get('deliverables') == ['document'] and (context or {}).get('open_model'):   # a document of the open model: the tree is the model
        tree = {'nodes': [{'id': 'model', 'kind': 'part', 'name': context['open_model'], 'parent': '', 'source': 'library',
                           'library': context['open_model'], 'count': 1}]}
        found = [{'name': context['open_model'], 'short': context['open_model'].split('.')[-1], 'project': '', 'summary': 'the open model', 'score': 0}]
        raw = tree
    else:
        reply = client.answer(messages_for(record, found), schema([row['name'] for row in found]))
        try:
            raw = parse(reply.get('content') or '')
        except (ValueError, json.JSONDecodeError):
            raw = {'nodes': []}
    tree, issues = check(raw, record, found, context)
    tree.update(candidates=found, issues=issues,
                telemetry={'model': getattr(client, 'model', ''), 'seconds': round(time.monotonic() - started, 1), 'raw': raw,
                           'sources': [node['source'] for node in tree['nodes'] if node['kind'] != 'document']})
    return tree
