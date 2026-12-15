"""Component declarations and expression bindings, lowered to the shared MT body.

This is syntax/type plumbing, not a model-specific implementation. Original source
spans survive lowering so graphical wiring edits change the authored expression.
"""
from mtstudio.language.mt_descriptor import DescriptorError
from mtstudio.language.mt_words import input_now

BODY_SCOPES = ('geometry', 'collections', 'components', 'expressions', 'algorithm')
RESERVED = {'inputs', 'configuration', 'geometryObjects', *BODY_SCOPES}


def finish_components(result, *, qualify_references=True):
    rows = result['body']
    objects = {row['id'] for row in result.get('objects',[])}
    symbols = {}
    for row in rows:
        if row.get('scope') in {'components', 'expressions'} and 'id' in row:
            if row['id'] in symbols or row['id'] in RESERVED:
                raise DescriptorError('Duplicate or reserved model symbol ' + row['id'])
            symbols[row['id']] = row['scope']
    modules = {row['id']: row for row in rows if row.get('scope') == 'components'}
    for binding in result.pop('component_bindings', []):
        path = binding['target']
        if path[0]=='declarations':path=path[1:]
        if path[0] in objects:
            result['bindings'].append({'target':'.'.join(path),'expression':binding['expression']})
            continue
        if path[0] == 'components': path = path[1:]
        if len(path) != 2 or path[0] not in modules:
            raise DescriptorError('Expression binding must target a declared component input')
        module = modules[path[0]]
        port = input_now(module['class'], path[1])
        if port in module['bindings']:
            raise DescriptorError('Duplicate component input binding ' + '.'.join(path))
        module['bindings'][port] = binding['expression']
        module['binding_spans'][port] = binding['expression_span']
        module.setdefault('binding_statement_spans', {})[port] = binding['span']

    if not qualify_references:return

    def qualify(node, bound=frozenset()):
        if isinstance(node, list):
            for item in node: qualify(item, bound)
        elif isinstance(node, dict):
            if node.get('kind') == 'ref':
                path = node['path']
                if path[0] in symbols and path[0] not in bound:
                    node['path'] = [symbols[path[0]], *path]
                return
            if node.get('kind') == 'comprehension':
                qualify(node['sequence'], bound)
                qualify(node['body'], bound | {node['variable']})
                return
            for item in node.values(): qualify(item, bound)

    for row in rows:
        if row.get('scope') in {'components', 'expressions'}:
            qualify(row)
    if objects:
        # Declarative geometry records use the existing composite compiler.
        # This lowering transports authored values/calls; it computes no shape.
        if any(row['kind']!='module' for row in rows):
            raise DescriptorError('Declared-object compositions use property equations and component input bindings')
        def lower(value):
            if isinstance(value,list):return [lower(item) for item in value]
            if not isinstance(value,dict):return value
            if value.get('kind')=='ref' and value['path'][0] in {'components','algorithm','declarations'}:
                return {**value,'path':['geometryObjects',*value['path'][1:]]}
            return {key:lower(item) for key,item in value.items()}
        result['bindings']=lower(result['bindings'])
        for obj in result['objects']:obj['properties']=lower(obj['properties'])
        result['constraints']=lower(result.get('constraints',[]))
        for row in rows:
            identifier='realize_'+row['id'].replace('.','__')
            target='geometryObjects.'+row['id']
            result['objects'].append({'type':'MethodOutput','id':row['id'],'properties':{},'source_kind':'method_output'})
            result['methods'].append({'id':identifier,'class':row['class'],'target':target,'anonymous':True})
            result['realizations'].append({'target':target,'method':identifier})
            result['method_bindings'].extend({'target':identifier+'.'+port,'expression':lower(value)} for port,value in row['bindings'].items())
