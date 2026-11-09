"""Continue a pattern of method instances in an algorithm-style MT (read-only plan + verified preview).

The knowledge graph already knows every instance of a class in the current file
and the exact expression bound to each of its inputs. When the last two
instances differ in one number of one binding (for example
``station = -0.2 * halfSpan`` and ``-0.4 * halfSpan``), the next instances
follow the same step. Lists that collect the instances' outputs are extended.
Nothing is written: the preview compiles and evaluates a proposed draft, and
the user decides whether to add it to the MT draft.
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

from mt_duplicate_plan import _advance_expression, _next_name
from mt_source_document import content_hash, mask, sections

WORD_COUNTS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7,
               'eight': 8, 'nine': 9, 'ten': 10, 'another': 1, 'a': 1}
REPEAT_WORDS = re.compile(r'\b(more|another|additional|further|next|continue|repeat|again|after)\b', re.I)
MAX_NEW = 12


def wants_repeat(request: str) -> bool:
    return bool(REPEAT_WORDS.search(request or ''))


def requested_count(request: str) -> int:
    text = (request or '').lower()
    match = re.search(r'\b(\d+|' + '|'.join(WORD_COUNTS) + r')\s+(?:more|new|additional|further|extra)\b', text)
    if not match:
        match = re.search(r'\badd\s+(\d+|' + '|'.join(k for k in WORD_COUNTS if k != 'a') + r')\b', text)
    if not match:
        return 1
    word = match.group(1)
    value = int(word) if word.isdigit() else WORD_COUNTS[word]
    return max(1, min(MAX_NEW, value))


def _algorithm(source):
    block = next((item for item in sections(source) if item['name'] == 'algorithm'), None)
    if block is None:
        raise ValueError('This workflow requires an algorithm section')
    return block


def _ports(method):
    signature = method['signature']
    return [port['name'] for port in signature['value_inputs'] + signature['geometry_inputs']]


def find_instances(graph, method, source):
    """Top-level instances of the method in source order, with their input bindings from the KG."""
    name = method['qualified_name']
    ports = set(_ports(method))
    nodes = [n for n in graph['nodes'] if n['kind'] == 'Module' and n['construction_name'] == name
             and re.fullmatch(r'algorithm\.[A-Za-z_]\w*', n['symbol_path'])]
    body = mask(source)
    def position(node):
        alias = node['symbol_path'].removeprefix('algorithm.')
        found = re.search(r'\bmodule\s+' + re.escape(name) + r'\s+' + re.escape(alias) + r'\s*;', body)
        return found.start() if found else 10 ** 9
    nodes.sort(key=position)
    instances = []
    for node in nodes:
        bindings = {b['target_slot']: b['expression_text'] for b in graph['bindings']
                    if b['target_element_id'] == node['element_id'] and not b['parent_binding_id']
                    and b['kind'] == 'Assignment' and b['target_slot'] in ports}
        instances.append({'symbol': node['symbol_path'], 'alias': node['symbol_path'].removeprefix('algorithm.'),
                          'bindings': bindings})
    return instances


def _collections(source, aliases):
    """`let List<…> x = [a.p, b.p];` statements that list one output of every existing instance in order."""
    found = []
    for match in re.finditer(r'\blet\s+List<[^;=]+>\s+([A-Za-z_]\w*)\s*=\s*\[([^\]]*)\]\s*;', mask(source)):
        items = [item.strip() for item in match.group(2).split(',') if item.strip()]
        refs = [re.fullmatch(r'([A-Za-z_]\w*)\.([A-Za-z_]\w*)', item) for item in items]
        tail = [ref for ref in refs if ref and ref.group(1) in aliases]
        if len(tail) == len(aliases) and [ref.group(1) for ref in tail] == aliases and len({r.group(2) for r in tail}) == 1:
            found.append({'name': match.group(1), 'port': tail[0].group(2)})
    return found


def suggest_repeat(context, method, request):
    """Read-only: the pattern the existing instances follow, and the next instances it implies."""
    instances = find_instances(context['graph'], method, context['source'])
    if not instances:
        return None
    count = requested_count(request)
    ports = [p for p in _ports(method) if p in instances[-1]['bindings']]
    last = instances[-1]['bindings']
    previous = instances[-2]['bindings'] if len(instances) > 1 else None
    varying, unresolved = {}, []
    if previous:
        for port in ports:
            if previous.get(port) != last[port]:
                if _advance_expression(previous.get(port, ''), last[port]) is None:
                    unresolved.append(port)
                else:
                    varying[port] = [previous[port], last[port]]
    used = {n['symbol_path'].split('.')[-1] for n in context['graph']['nodes']}
    used.update(re.findall(r'\b(?:module\s+[\w.<> ,]+|let\s+[\w.<> ,]+)\s+(\w+)\s*[;=]', mask(_algorithm(context['source'])['body'])))
    proposed, alias, chain = [], instances[-1]['alias'], {p: list(v) for p, v in varying.items()}
    for _ in range(count):
        alias = _next_name(alias, used)
        used.add(alias)
        bindings = {}
        for port in ports:
            if port in chain:
                nxt = _advance_expression(*chain[port][-2:])
                chain[port].append(nxt)
                bindings[port] = nxt
            else:
                bindings[port] = last[port]
        proposed.append({'alias': alias, 'bindings': bindings})
    aliases = [item['alias'] for item in instances]
    return {
        'method': method['qualified_name'], 'method_path': method.get('source_path'),
        'instances': instances, 'ports': ports, 'count': count,
        'varying': {port: {'values': values, 'next': chain[port][2:]} for port, values in varying.items()},
        'unresolved': unresolved, 'copied': [p for p in ports if p not in varying],
        'proposed': proposed, 'collections': _collections(context['source'], aliases),
        'source_hash': context['source_hash'], 'source_set_hash': context['source_set_hash'],
        'limitation': ('Only a single numeric step between the last two instances is continued; any other '
                       'difference is copied from the last instance and must be reviewed. Only the preview, '
                       'which compiles and evaluates the draft, shows that the new instances are valid.'),
    }


def render_repeat(source, method_name, instances, proposed, collections):
    """Insert the new module blocks after the last instance and extend the collecting lists."""
    newline = '\r\n' if '\r\n' in source else '\n'
    block = _algorithm(source)
    body_start = block['open'] + 1
    clean = mask(source)
    last = instances[-1]['alias']
    end = None
    for match in re.finditer(r'(?m)^[ \t]*(?:module\s+' + re.escape(method_name) + r'\s+' + re.escape(last) +
                             r'\s*;|' + re.escape(last) + r'\.[A-Za-z_]\w*\s*=[^;]*;)[^\n]*', clean[body_start:block['end']]):
        end = body_start + match.end()
    if end is None:
        raise ValueError('The last instance is not declared in the algorithm')
    indent = re.search(r'(?m)^([ \t]*)module\s+' + re.escape(method_name) + r'\s+' + re.escape(last), source).group(1)
    lines = []
    for item in proposed:
        lines += ['', f'{indent}module {method_name} {item["alias"]};']
        lines += [f'{indent}{item["alias"]}.{port} = {value};' for port, value in item['bindings'].items()]
    addition = newline.join(lines)
    text = source[:end] + newline + addition + source[end:]
    for collection in collections:
        pattern = re.compile(r'(\blet\s+List<[^;=]+>\s+' + re.escape(collection['name']) + r'\s*=\s*\[)([^\]]*)(\])')
        found = pattern.search(mask(text))
        if not found:
            raise ValueError(f'The list {collection["name"]} cannot be extended')
        extra = ', '.join(f'{item["alias"]}.{collection["port"]}' for item in proposed)
        insert = found.end(2)
        text = text[:insert] + (', ' if text[found.start(2):insert].strip() else '') + extra + text[insert:]
    return text, addition.strip('\r\n')


def preview_repeat(root, index, payload):
    """Validate the snapshot, build the draft, compile and evaluate it with the normal runtime."""
    from studio_chat import ChatService
    from studio_library_workspace import library_workspace
    from mt_solid_composition import _expression, _identifier
    root = Path(root).resolve()
    chat = ChatService(root, index=index, model_factory=lambda: None)
    context = chat.context(payload)
    path, source = context['source_path'], context['source']
    if not path.startswith(f'User Library/{context["project"]}/'):
        raise ValueError('Only an MT in the active user project can receive new instances')
    if (payload.get('source_hash') != context['source_hash'] or
            payload.get('source_set_hash') != context['source_set_hash']):
        raise ValueError('The source or library changed; request a new plan')
    method_name = payload.get('method')
    templates = {t['source_path']: t for t in context['catalog']['templates'] if t.get('method_signature')}
    from mt_descriptor import qualified_name
    method = next(({'qualified_name': method_name, 'source_path': p, 'signature': t['method_signature']}
                   for p, t in templates.items() if qualified_name(root, root / p) == method_name), None)
    if method is None:
        raise ValueError('The method is not available in this project scope')
    instances = find_instances(context['graph'], method, source)
    if not instances:
        raise ValueError('There is no existing instance to continue')
    ports = [p for p in _ports(method) if p in instances[-1]['bindings']]
    proposed = payload.get('proposed')
    if not isinstance(proposed, list) or not 1 <= len(proposed) <= MAX_NEW:
        raise ValueError(f'Propose between 1 and {MAX_NEW} new instances')
    used = {n['symbol_path'].split('.')[-1] for n in context['graph']['nodes']}
    used.update(re.findall(r'\b(?:module\s+[\w.<> ,]+|let\s+[\w.<> ,]+)\s+(\w+)\s*[;=]', mask(_algorithm(source)['body'])))
    clean = []
    for item in proposed:
        alias = _identifier(item.get('alias') if isinstance(item, dict) else None)
        if alias in used:
            raise ValueError(f'The name {alias} is already in use')
        used.add(alias)
        bindings = item.get('bindings')
        if not isinstance(bindings, dict) or set(bindings) != set(ports):
            raise ValueError('Provide exactly the bindings the existing instances use')
        clean.append({'alias': alias, 'bindings': {p: _expression(bindings[p]) for p in ports}})
    collections = _collections(source, [i['alias'] for i in instances])
    proposed_source, block = render_repeat(source, method_name, instances, clean, collections)
    allowed = index.allowed_paths(context['project'])
    before = library_workspace(root, path, source_override=source, allowed_paths=allowed)
    after = library_workspace(root, path, source_override=proposed_source, allowed_paths=allowed)
    problem = after.get('compilation_error') or after.get('evaluation_error') or '; '.join(after.get('warnings') or [])
    if problem:
        raise ValueError('The new instances do not evaluate: ' + problem)
    old = {m['id']: m for m in (before.get('wireframe') or {}).get('meshes', [])}
    new = {m['id']: m for m in (after.get('wireframe') or {}).get('meshes', [])}
    for mesh_id, mesh in old.items():
        moved = new.get(mesh_id)
        if moved is None or abs((moved.get('volume') or 0) - (mesh.get('volume') or 0)) > 1e-9 * max(1, abs(mesh.get('volume') or 0)):
            raise ValueError(f'The draft changes the existing result {mesh_id}')
    added = [{'id': str(m['id']).replace('geometry_mt_outputs.', ''), 'closed': bool(m.get('closed')),
              'volume': m.get('volume'), 'face_count': m.get('face_count')}
             for mesh_id, m in new.items() if mesh_id not in old]
    if any(m['closed'] and not (m['volume'] or 0) > 0 for m in added):
        raise ValueError('A new solid has no positive volume')
    graph = index.graph(context['project'], path, source_override=proposed_source)
    if graph['revision']['index_status'] != 'Complete':
        raise ValueError('The draft has incomplete indexed facts: ' + graph['revision']['diagnostic_text'])
    symbols = {n['symbol_path'] for n in graph['nodes']}
    if any('algorithm.' + item['alias'] not in symbols for item in clean):
        raise ValueError('A new instance is missing from the indexed draft')
    chat._source_is_unchanged(context)
    return {
        'method': method_name, 'label': ', '.join(item['alias'] for item in clean),
        'source_path': path, 'source_hash': context['source_hash'],
        'proposed_source': proposed_source, 'proposed_hash': content_hash(proposed_source), 'block': block,
        'diff': ''.join(difflib.unified_diff(source.splitlines(True), proposed_source.splitlines(True),
                                          fromfile=path, tofile=path + ' (draft)')),
        'verification': {'compiled': True, 'indexed': True, 'existing_results_preserved': len(old),
                         'new_results': added, 'collections_extended': [c['name'] for c in collections],
                         'lines_added': proposed_source.count('\n') - source.count('\n')},
        'source_changed': False,
    }
