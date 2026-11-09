"""Reviewed MT module composition. Geometry is evaluated by the normal MT runtime.

This first construction workflow connects selected Surface outputs of a reusable
MT to ClosedSurfaceSolid. It neither constructs faces in Python nor saves source.
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

from kg2_methods import parse_mt
from mt_collection_components import expression_source
from mt_descriptor import Parser, qualified_name
from mt_source_document import content_hash, mask, sections


SOLID_METHOD = 'Geometry.Solids.ClosedSurfaceSolid'


def _templates(root, context):
    return {qualified_name(root, root / row['source_path']): row
            for row in context['catalog']['templates'] if row.get('method_signature')}


def composition_contract(root, context, producer_path):
    """Resolve actual scoped signatures, preserving declared output order."""
    templates = _templates(root, context)
    producer = next((row for row in templates.values() if row['source_path'] == producer_path), None)
    consumer = templates.get(SOLID_METHOD)
    if not producer or not consumer:
        raise ValueError('Choose an available scoped Surface producer and ClosedSurfaceSolid')
    if producer_path == context['source_path']:
        raise ValueError('An MT cannot instantiate itself')
    ports = [p['name'] for p in producer['method_signature'].get('outputs', []) if p['type'] == 'Surface']
    if not ports:
        raise ValueError('The selected method has no individually declared Surface outputs')
    signature = consumer['method_signature']
    if not any(p['name'] == 'surfaces' and p['type'] == 'List<Surface>'
               for p in signature['value_inputs'] + signature['geometry_inputs']):
        raise ValueError('ClosedSurfaceSolid has no compatible surfaces input')
    if not any(p['name'] == 'solid' and p['type'] == 'Solid' for p in signature.get('outputs', [])):
        raise ValueError('ClosedSurfaceSolid has no declared solid output')
    return producer, consumer, ports


def suggest_composition(root, context, producer_path, request):
    """Provide editable bindings from actual instances, inputs or MT defaults."""
    root = Path(root)
    producer, consumer, ports = composition_contract(root, context, producer_path)
    name = qualified_name(root, root / producer_path)
    graph = context['graph']
    instances = [n for n in graph['nodes'] if n['kind'] == 'Module'
                 and n['construction_name'] == name and re.fullmatch(r'algorithm\.\w+', n['symbol_path'])]
    selected = next((n for n in instances if n['symbol_path'] == context['selected_symbol']), None)
    seed = selected or (instances[0] if len(instances) == 1 else None)
    copied = {b['target_slot']: b['expression_text'] for b in graph['bindings']
              if seed and b['target_element_id'] == seed['element_id'] and not b['parent_binding_id']}
    record = parse_mt(root / producer_path, root)
    configuration = {p['id']: p for p in record['methods'][0].get('configuration', [])}
    host_inputs = {port['name']: port['type'] for template in context['catalog']['templates']
                   if template['source_path'] == context['source_path']
                   for port in template['method_signature']['value_inputs']}
    bindings = {}
    inputs = producer['method_signature']['value_inputs'] + producer['method_signature']['geometry_inputs']
    for port in inputs:
        parameter = configuration.get((port.get('source') or '').removeprefix('configuration.'), {})
        default = parameter.get('default')
        bindings[port['name']] = (copied.get(port['name']) or
                                  ('inputs.' + port['name'] if host_inputs.get(port['name']) == port['type'] else
                                   expression_source(default) if default is not None else ''))
    # Direction is an explicit user decision, never a hidden runtime convention.
    if 'side' in bindings and re.search(r'\bleft\b', request, re.I):
        bindings['side'] = '-1'
    elif 'side' in bindings and re.search(r'\bright\b', request, re.I):
        bindings['side'] = '1'
    occupied = {n['symbol_path'].split('.')[-1] for n in graph['nodes']}
    def unused(base):
        name = base; count = 2
        while name in occupied:
            name = base + str(count); count += 1
        occupied.add(name)
        return name
    return {
        'producer_path': producer_path, 'producer_class': name,
        'consumer_path': consumer['source_path'], 'consumer_class': SOLID_METHOD,
        'surface_ports': ports, 'inputs': [{'name': p['name'], 'type': p['type']} for p in inputs],
        'bindings': bindings, 'producer_alias': unused('chatWing'),
        'solid_alias': unused('chatVolume'), 'output_name': unused('chatSolid'),
        'existing_instances': [n['symbol_path'] for n in instances],
        'source_hash': context['source_hash'], 'source_set_hash': context['source_set_hash'],
        'limitation': 'Selected faces must form exactly one closed shell. Only a successful native geometry preview proves this.',
    }


def _identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z_]\w{0,63}', value) or value in {
            'inputs', 'outputs', 'algorithm', 'configuration', 'module', 'let', 'check', 'for', 'if'}:
        raise ValueError('Use a non-reserved MT identifier of at most 64 characters')
    return value


def _expression(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ValueError('Provide a short MT expression for every input')
    parser = Parser(value)
    parser.expression()
    if parser.peek() or any(s in value for s in (';', '{', '}', '//', '/*')):
        raise ValueError('Input bindings must contain one MT expression, not statements')
    return value.strip()


def preview_composition(root, index, payload):
    """Validate a snapshot, insert MT statements losslessly, and run the CAD backend."""
    # Local import keeps the read-only chat skills independent of the edit endpoint.
    from studio_chat import ChatService
    from studio_library_workspace import library_workspace
    root = Path(root).resolve()
    chat = ChatService(root, index=index, model_factory=lambda: None)
    context = chat.context(payload)
    path, source = context['source_path'], context['source']
    if not path.startswith(f'User Library/{context["project"]}/'):
        raise ValueError('Only an MT in the active user project can receive a composition')
    if (payload.get('source_hash') != context['source_hash'] or
            payload.get('source_set_hash') != context['source_set_hash']):
        raise ValueError('The source or library changed; request a new construction plan')
    producer_path = payload.get('producer_path')
    producer, _, available_ports = composition_contract(root, context, producer_path)
    chosen = payload.get('surface_ports')
    if not isinstance(chosen, list) or not chosen or any(not isinstance(p, str) for p in chosen) or len(chosen) != len(set(chosen)) or any(
            p not in available_ports for p in chosen):
        raise ValueError('Select distinct declared Surface output ports')
    blocks = {s['name']: s for s in sections(source)}
    if 'algorithm' not in blocks or 'methodSignature' not in blocks:
        raise ValueError('This workflow requires methodSignature and algorithm sections')
    used = set(re.findall(r'\b(?:module\s+[\w.<> ,]+|let\s+[\w.<> ,]+)\s+(\w+)\s*[;=]', mask(blocks['algorithm']['body'])))
    used.update(n['symbol_path'].removeprefix('algorithm.') for n in context['graph']['nodes']
                if n['symbol_path'].startswith('algorithm.'))
    public = {port['name'] for template in context['catalog']['templates'] if template['source_path'] == path
              for port in [*template['method_signature']['value_inputs'], *template['method_signature']['geometry_inputs'],
                           *template['method_signature'].get('outputs', [])]}
    solid_alias = _identifier(payload.get('solid_alias'))
    output_name = _identifier(payload.get('output_name'))
    if solid_alias in used or output_name in public:
        raise ValueError('The solid instance or output name is already in use')
    reuse = payload.get('reuse_symbol') or ''
    lines = []
    if reuse:
        candidates = suggest_composition(root, context, producer_path, '')['existing_instances']
        if reuse not in candidates:
            raise ValueError('Choose an existing top-level instance of this Surface producer')
        alias = reuse.removeprefix('algorithm.')
    else:
        alias = _identifier(payload.get('producer_alias'))
        if alias in used or alias == solid_alias:
            raise ValueError('The new Surface producer name is already in use')
        specs = producer['method_signature']['value_inputs'] + producer['method_signature']['geometry_inputs']
        bindings = payload.get('bindings')
        if not isinstance(bindings, dict) or set(bindings) != {p['name'] for p in specs}:
            raise ValueError('Provide exactly the declared producer input bindings')
        name = qualified_name(root, root / producer_path)
        lines.append(f'module {name} {alias};')
        lines.extend(f'{alias}.{p["name"]} = {_expression(bindings[p["name"]])};' for p in specs)
    lines += [f'module {SOLID_METHOD} {solid_alias};',
              f'{solid_alias}.surfaces = [' + ', '.join(alias + '.' + p for p in chosen) + '];']
    newline = '\r\n' if '\r\n' in source else '\n'
    algorithm = newline.join('    ' + line for line in lines)
    declaration = f'    output Solid {output_name} source algorithm.{solid_alias}.solid;'
    proposed = source
    for section, addition in sorted([(blocks['algorithm'], algorithm), (blocks['methodSignature'], declaration)],
                                    key=lambda pair: pair[0]['end'], reverse=True):
        insert = section['end'] - 1
        line_start = proposed.rfind('\n', 0, insert) + 1
        if not proposed[line_start:insert].strip():
            insert = line_start
        proposed = proposed[:insert] + addition + newline + proposed[insert:]
    # The normal compiler checks types, scope, cycles, arguments and checks.
    workspace = library_workspace(root, path, source_override=proposed, allowed_paths=index.allowed_paths(context['project']))
    if workspace.get('compilation_error') or workspace.get('evaluation_error') or workspace.get('warnings'):
        raise ValueError('Composition verification failed: ' + (workspace.get('compilation_error') or
                         workspace.get('evaluation_error') or '; '.join(workspace['warnings'])))
    result = workspace.get('wireframe', {}).get('port_results', {}).get('make_output', {}).get(output_name)
    if not isinstance(result, dict) or not result.get('valid') or not result.get('closed') or result.get('volume', 0) <= 0:
        raise ValueError('Composition did not produce a valid closed positive-volume solid')
    mesh = next((m for m in workspace['wireframe'].get('meshes', []) if m['id'] == result.get('id')), {})
    if not mesh.get('vertices') or not mesh.get('triangles'):
        raise ValueError('The native solid has no 3D preview mesh')
    graph = index.graph(context['project'], path, source_override=proposed)
    if graph['revision']['index_status'] != 'Complete':
        raise ValueError('The proposed composition has incomplete indexed facts: ' + graph['revision']['diagnostic_text'])
    chat._source_is_unchanged(context)
    return {
        'label': output_name, 'source_path': path, 'source_hash': context['source_hash'],
        'source_set_hash': context['source_set_hash'], 'proposed_source': proposed,
        'proposed_hash': content_hash(proposed), 'block': declaration + newline + algorithm,
        'diff': ''.join(difflib.unified_diff(source.splitlines(True), proposed.splitlines(True),
                                          fromfile=path, tofile=path + ' (draft)')),
        'verification': {k: result.get(k) for k in ('valid', 'closed', 'volume', 'area', 'bounds', 'face_count', 'backend')},
        'preview_triangles': len(mesh['triangles']), 'reused_instance': reuse,
        'source_changed': False,
    }
