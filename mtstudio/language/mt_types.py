"""MT type expressions and explicit type-argument substitution."""
import copy
import hashlib
import re


def split_type(text):
    text = re.sub(r'\s+', '', text)
    match = re.match(r'^([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)(?:<(.*)>)?$', text)
    if not match: raise ValueError('Invalid MT type/class expression: ' + text)
    args, depth, start = [], 0, 0
    body = match[2]
    if body is not None:
        for i, char in enumerate(body + ','):
            if char == '<': depth += 1
            elif char == '>': depth -= 1
            elif char == ',' and depth == 0:
                item = body[start:i]
                if not item: raise ValueError('Missing MT type argument')
                split_type(item); args.append(item); start = i + 1
            if depth < 0: raise ValueError('Unbalanced MT type arguments')
        if depth: raise ValueError('Unbalanced MT type arguments')
    return match[1], args


def substitute_type(text, bindings):
    return re.sub(r'\b[A-Za-z_]\w*\b', lambda m: bindings.get(m[0], m[0]), text)


def instantiate(base, arguments, *, symbolic=()):
    from mtstudio.language.mt_port_types import port_type
    from mtstudio.language.mt_port_types import ELEMENTS
    parameters = base.get('type_parameters', [])
    if len(parameters) != len(arguments): raise ValueError(f"{base['mt_name']} requires {len(parameters)} explicit type arguments")
    for arg in arguments:
        name, nested = split_type(arg)
        if not nested and name not in ELEMENTS | set(symbolic) | {'Record','Boolean','String','Text'}:
            raise ValueError('Unknown MT type argument ' + name)
        port_type(arg, type_parameters=symbolic)
    bindings = dict(zip(parameters, arguments))
    def visit(value, key=''):
        if isinstance(value, list): return [visit(v, key) for v in value]
        if isinstance(value, dict): return {k: visit(v, k) for k, v in value.items()}
        if isinstance(value, str) and key in {'type', 'class', 'element_type'}:
            return substitute_type(value, bindings)
        return value
    result = visit(copy.deepcopy(base))
    for category in ('value_inputs','outputs'):
        for port in result['method_signature'][category]:
            port.update(port_type(port['type'],type_parameters=symbolic))
    name = base['qualified_class'] + '<' + ','.join(arguments) + '>'
    result.update(id=base['id'] + '_types_' + hashlib.sha256(name.encode()).hexdigest()[:16],
                  qualified_class=name, specialized_class=name, selectable=True,
                  type_arguments=arguments, type_bindings=bindings, type_definition_id=base['id'],
                  type_parameters=[p for p in symbolic if any(re.search(r'\b'+re.escape(p)+r'\b', a) for a in arguments)])
    return result


def callable_type(definition):
    signature = definition['method_signature']
    inputs = [*signature['value_inputs'], *signature['geometry_inputs']]
    outputs = signature['outputs']
    # a setting of the class itself (the material of AssignMaterialItem) keeps its default over the list; only item and context are handed in
    defaults={p['name'] for p in definition.get('parameters', []) if p.get('default') is not None}
    by_name={p['name']:p['type'] for p in inputs if p['name'] in ('item','context') or p['name'] not in defaults}
    if set(by_name) not in ({'item'},{'item','context'}) or len(outputs) != 1 or outputs[0]['name'] != 'result':
        raise ValueError('A typed method requires input item, optional context, and exactly output result; use an MT adapter')
    types=[by_name['item']]+([by_name['context']] if 'context' in by_name else [])+[outputs[0]['type']]
    return 'Method<' + ','.join(types) + '>'
