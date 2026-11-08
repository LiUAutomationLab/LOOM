"""Read-only planning for a requested MT method instance.

This module identifies a method and nearby existing objects. It does not write
MT source; the UI's separate preview and approval flow handles actual edits.
"""

from __future__ import annotations

import re
from pathlib import Path

from mt_descriptor import qualified_name
from mt_duplicate_plan import inspect_instances, suggest_duplicate, suggest_group_between


def _mentioned_methods(root: Path, catalog: dict, request: str):
    """Find library methods named in the request, preserving ambiguity."""
    available = [item for item in catalog['templates'] if item.get('method_signature')]
    named = [item for item in available
             if re.search(r'\b' + re.escape(item['name']) + r'\b', request, re.I)]
    methods = [
        {
            'qualified_name': qualified_name(root, root / item['source_path']),
            'source_path': item['source_path'],
            'summary': item['summary'],
            'signature': item['method_signature'],
        }
        for item in named
    ]

    # A short name can occur in two namespaces. A fully qualified mention wins.
    if len(methods) > 1:
        qualified = [item for item in methods
                     if re.search(r'(?<!\w)' + re.escape(item['qualified_name']) + r'(?!\w)', request, re.I)]
        if len(qualified) == 1:
            methods = qualified
    return methods, {item['name'].lower() for item in named}


def _geometry_objects(graph: dict):
    return [node for node in graph['nodes']
            if node['kind'] in {'GeometryObject', 'Module', 'Method'}
            and node['symbol_path'].startswith('geometry.')]


def _public_targets(nodes: list[dict]):
    return [
        {key: node.get(key) for key in ('symbol_path', 'display_name', 'construction_name', 'mt_type')}
        for node in nodes
    ]


def _resolve_top_level_object(objects: list[dict], name: str):
    """Resolve a rib label or symbol, without silently choosing a child point."""
    folded = re.sub(r'\s+', ' ', name).casefold()
    return [
        node for node in objects
        if '.' not in node['symbol_path'].removeprefix('geometry.')
        and folded in {
            re.sub(r'\s+', ' ', node['display_name'] or '').casefold(),
            node['symbol_path'].removeprefix('geometry.').casefold(),
            node['symbol_path'].casefold(),
        }
    ]


def _between_plan(graph: dict, method: dict, objects: list[dict], request: str):
    span = re.search(r'\bbetween\s+(.+?)\s+and\s+(.+?)(?:[?.!,]|$)', request, re.I)
    if not span or not method['signature']['geometry_inputs']:
        return None

    names = [part.strip() for part in span.groups()]
    matches = [_resolve_top_level_object(objects, name) for name in names]
    missing = [name for name, found in zip(names, matches) if not found]
    ambiguous = [name for name, found in zip(names, matches) if len(found) > 1]
    providers = [found[0]['symbol_path'] for found in matches if len(found) == 1]

    suggestion = None
    error = ''
    if not missing and not ambiguous and len(set(providers)) == 2:
        try:
            suggestion = suggest_group_between(graph, method, *providers)
        except ValueError as problem:
            error = str(problem)
    elif len(providers) == 2 and len(set(providers)) == 1:
        error = 'The two names resolve to the same rib; choose distinct endpoints'

    return {
        'methods': [method],
        'targets': _public_targets([node for found in matches for node in found]),
        'group_between': {
            'requested': names,
            'providers': providers,
            'missing': missing,
            'ambiguous': ambiguous,
            'suggestion': suggestion,
            'error': error,
        },
        'method_ambiguous': False,
        'target_ambiguous': bool(missing or ambiguous),
        'instances': [],
        'suggestion': None,
        'executable_plan': False,
        'source_changed': False,
    }


def _mentioned_targets(objects: list[dict], request: str, method_names: set[str], selection: str):
    targets = [
        node for node in objects
        if any(
            re.search(r'\b' + re.escape(label) + r'\b', request, re.I)
            for label in {node['display_name'], node['symbol_path'].removeprefix('geometry.')}
            if label and label.lower() not in method_names
        )
    ]
    if targets:
        # A composite can expose child symbols; prefer the most specific label.
        longest = max(len(node['display_name'] or '') for node in targets)
        return [node for node in targets if len(node['display_name'] or '') == longest]
    if selection:
        return [node for node in objects if node['symbol_path'] == selection]
    return []


def plan_construction(root: Path, context: dict, request: str):
    """Return method, target, and copy-pattern evidence for one request."""
    if not isinstance(request, str) or not request.strip() or len(request) > 8_000:
        raise ValueError('Provide a construction request')

    methods, method_names = _mentioned_methods(root, context['catalog'], request)
    if re.search(r'\bsolid\b', request, re.I):
        producers = [m for m in methods if any(p['type'] == 'Surface' for p in m['signature'].get('outputs', []))]
        if len(producers) == 1:
            from mt_solid_composition import suggest_composition
            composition = suggest_composition(root, context, producers[0]['source_path'], request)
            return {'methods': producers, 'targets': [], 'composition': composition,
                    'method_ambiguous': False, 'target_ambiguous': False,
                    'executable_plan': False, 'source_changed': False}
    graph = context['graph']
    if len(methods) == 1:
        from mt_repeat_plan import suggest_repeat, wants_repeat
        if wants_repeat(request):
            repeat = suggest_repeat(context, methods[0], request)
            if repeat is not None:
                return {'methods': methods, 'targets': [], 'repeat': repeat,
                        'method_ambiguous': False, 'target_ambiguous': False,
                        'executable_plan': False, 'source_changed': False}
    objects = _geometry_objects(graph)

    if len(methods) == 1:
        between = _between_plan(graph, methods[0], objects, request)
        if between is not None:
            return between

    targets = _mentioned_targets(objects, request, method_names, context['selected_symbol'])
    instances = inspect_instances(graph, methods[0]) if len(methods) == 1 else []
    suggestion = suggest_duplicate(instances, targets[0]['symbol_path']) if len(targets) == 1 else None

    return {
        'methods': methods,
        'targets': _public_targets(targets),
        'instances': instances,
        'suggestion': suggestion,
        'method_ambiguous': len(methods) != 1,
        'target_ambiguous': len(targets) != 1,
        'placement_phrase': next(
            (phrase for phrase in ('in front of', 'before', 'after', 'behind', 'next to')
             if phrase in request.lower()),
            '',
        ),
        'executable_plan': False,
        'source_changed': False,
    }
