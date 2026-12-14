"""Dependency plan for explicitly declarative MT bodies, independent of model names."""
from mtstudio.language.mt_descriptor import DescriptorError


def is_dataflow(definition):return definition.get('execution_mode')=='Dataflow'


def references(node,scope,bound=frozenset()):
    if isinstance(node,list):return set().union(*(references(n,scope,bound) for n in node)) if node else set()
    if not isinstance(node,dict):return set()
    if node.get('kind')=='ref':
        path=node['path']
        if path[0] in bound or path[0] in {'inputs','configuration'}:return set()
        if path[0] in {'collections','geometry','geometryObjects','components','expressions','algorithm'}:
            return {('geometry' if path[0]=='geometryObjects' else path[0],path[1])}
        return {(scope,path[0])}
    if node.get('kind')=='comprehension':
        return references(node['sequence'],scope,bound)|references(node['body'],scope,bound|{node['variable']})
    return set().union(*(references(v,scope,bound) for v in node.values()))


def ordered_body(definition):
    rows=definition.get('mt_body',[])
    if definition.get('execution_mode')=='Unified':
        from mtstudio.language.mt_algorithm import ordered_algorithm
        return ordered_algorithm(rows)
    if not is_dataflow(definition):return rows
    producers={};prepared=[]
    for index,row in enumerate(rows):
        if row['kind'] not in {'module','let','check'}:
            raise DescriptorError('Dataflow top level supports module, immutable let and check; put ordered control flow in a called MT')
        item={**row,'source_ordinal':index};prepared.append(item)
        if row['kind']!='check':
            key=row.get('scope','geometry'),row['id']
            if key in producers:raise DescriptorError('Duplicate Dataflow producer '+'.'.join(key))
            producers[key]=index
    dependencies={}
    for index,row in enumerate(prepared):
        scope=row.get('scope','geometry')
        expr=row.get('expression',list(row.get('bindings',{}).values()))
        # Class names passed as Method values are resolved by the ordinary type checker.
        dependencies[index]={producers[key] for key in references(expr,scope) if key in producers}
    result=[];done=set()
    while len(done)<len(prepared):
        ready=[i for i in range(len(prepared)) if i not in done and dependencies[i]<=done]
        if not ready:
            names=[prepared[i].get('id','check') for i in range(len(prepared)) if i not in done]
            raise DescriptorError('Cyclic MT Dataflow dependencies: '+', '.join(names))
        for i in ready:result.append(prepared[i]);done.add(i)
    return result
