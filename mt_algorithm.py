"""Unified MT bodies: declarative component bindings and ordered procedures.

This module binds/schedules language constructs. It contains no modelling laws,
geometry factories, class-name dispatch, or canvas-owned definitions.
"""
from mt_descriptor import DescriptorError
from mt_component_sections import RESERVED


def finish_algorithm(result):
    """Attach lexical input bindings while preserving their exact source spans."""
    global_symbols={row['id']:row.get('scope','algorithm') for row in result['body'] if 'id' in row and row['kind'] in {'module','let'}}
    root_span=result['algorithm_span']
    objects={obj['id'] for obj in result['objects']}

    def qualify(value,shadow=frozenset()):
        if isinstance(value,list):
            for child in value:qualify(child,shadow)
        elif isinstance(value,dict):
            if value.get('kind')=='ref':
                path=value['path']
                if path[0] in global_symbols and path[0] not in shadow:value['path']=[global_symbols[path[0]],*path]
                return
            if value.get('kind')=='comprehension':
                qualify(value['sequence'],shadow);qualify(value['body'],shadow|{value['variable']});return
            for child in value.values():qualify(child,shadow)

    def region(rows,span,scope='algorithm',shadow=frozenset(),root=False):
        names={};modules={}
        for row in rows:
            if row['kind'] in {'module','let'}:
                name=row['id']
                if name in names or name in RESERVED:raise DescriptorError('Duplicate or reserved algorithm symbol '+name)
                names[name]=row
                if row['kind']=='module':modules[name]=row
        local_shadow=shadow | (set(names) if not root else set())
        for row in rows:
            if row['kind']!='binding':continue
            path=list(row['target']);namespace=None
            if path[0] in {'components','algorithm','declarations'}:namespace=path.pop(0)
            from mt_visibility import PROPERTIES
            if path[-1] in PROPERTIES:
                producer=names.get(path[0])
                if not producer or namespace and namespace!=producer.get('scope',scope):
                    raise DescriptorError('Visibility must target a declared local geometry value or MT instance')
                settings=producer.setdefault('visibility',[])
                target=path[1:-1]
                if any(s['path']==target and s.get('property','visibility')==path[-1] for s in settings):raise DescriptorError('Duplicate geometry presentation setting')
                settings.append({**row,'path':target,'property':path[-1]})
                continue
            if len(path)!=2:raise DescriptorError('A binding must target one declared component input or data field')
            name,port=path
            if root and name in objects and namespace in {None,'declarations'}:
                result['bindings'].append({'target':'.'.join(path),'expression':row['expression']});continue
            module=modules.get(name)
            if not module or namespace and namespace!=module.get('scope',scope):
                raise DescriptorError('Binding must target a component declared in the same lexical scope: '+'.'.join(row['target']))
            if port in module['bindings']:raise DescriptorError('Duplicate component input binding '+name+'.'+port)
            module['bindings'][port]=row['expression']
            module['binding_spans'][port]=row['expression_span']
            module.setdefault('binding_statement_spans',{})[port]=row['span']
        clean=[]
        for row in rows:
            kind=row['kind']
            if kind=='binding':continue
            if kind=='module':
                row.setdefault('binding_section_span',span)
                row['declarative_group']=span[0]
                qualify(row['bindings'],local_shadow)
            elif kind=='forEach':
                qualify(row['sequence'],local_shadow)
                row['body']=region(row['body'],row['body_span'],row.get('scope',scope),local_shadow|{row['variable']})
            elif kind=='if':
                qualify(row['condition'],local_shadow)
                for branch in ['then','else']:
                    row[branch]=region(row[branch],row.get(branch+'_span',span),row.get('scope',scope),local_shadow)
            elif kind in {'let','check','append'}:qualify(row['expression'],local_shadow)
            else:raise DescriptorError('Unsupported statement in a unified algorithm: '+kind)
            qualify(row.get('visibility',[]),local_shadow)
            clean.append(row)
        return clean
    result['body']=region(result['body'],root_span,root=True)
    for row in result.get('output_visibility',[]):qualify(row['expression'])
    if objects:
        # Reuse the existing declared-geometry adapter for data records.
        from mt_component_sections import finish_components
        finish_components(result)
    result['unified_algorithm']=True


def ordered_algorithm(rows,scope='algorithm'):
    """Plan calls by dependency, with source-order barriers between procedures.

Component reads of an accumulated list depend on its final writer in this
lexical region. Procedural reads see the version available at that statement.
Loops/branches are atomic to their parent; their own bodies are planned locally.
"""
    from mt_dataflow import references
    planned=[];producers={};writers={};procedures=[]
    for index,original in enumerate(rows):
        row={**original,'source_ordinal':index};namespace=row.get('scope',scope)
        if row['kind']=='forEach':row['body']=ordered_algorithm(row['body'],namespace)
        if row['kind']=='if':
            row['then']=ordered_algorithm(row['then'],namespace);row['else']=ordered_algorithm(row['else'],namespace)
        planned.append(row)
        if row['kind'] in {'module','let'}:
            key=namespace,row['id']
            if key in producers:raise DescriptorError('Duplicate algorithm producer '+'.'.join(key))
            producers[key]=index
        if row['kind']!='module':procedures.append(index)

    def mutations(statements,namespace,hidden=frozenset()):
        locals_=hidden|{r['id'] for r in statements if r['kind'] in {'module','let'}}
        result=set()
        for row in statements:
            current=row.get('scope',namespace)
            if row['kind']=='append':
                path=row['target']['path']
                if len(path)==1 and path[0] not in locals_:result.add((current,path[0]))
            elif row['kind']=='forEach':result|=mutations(row['body'],current,locals_|{row['variable']})
            elif row['kind']=='if':result|=mutations(row['then'],current,locals_)|mutations(row['else'],current,locals_)
        return result

    def free_reads(statements,namespace,bound=frozenset()):
        locals_=bound|{r['id'] for r in statements if r['kind'] in {'module','let'}}
        result=set()
        for row in statements:
            current=row.get('scope',namespace);kind=row['kind']
            if kind=='forEach':
                result|=references(row['sequence'],current,locals_)
                result|=free_reads(row['body'],current,locals_|{row['variable']})
            elif kind=='if':
                result|=references(row['condition'],current,locals_)
                result|=free_reads(row['then'],current,locals_)|free_reads(row['else'],current,locals_)
            else:result|=references(row.get('expression',list(row.get('bindings',{}).values())),current,locals_)
            if kind=='append':result|=references(row['target'],current,locals_)
        return result

    dependencies={i:set() for i in range(len(planned))}
    for previous,current in zip(procedures,procedures[1:]):dependencies[current].add(previous)
    for index,row in enumerate(planned):
        namespace=row.get('scope',scope);kind=row['kind']
        changed=mutations(row['body'],namespace,{row['variable']}) if kind=='forEach' else (
            mutations(row['then'],namespace)|mutations(row['else'],namespace) if kind=='if' else
            {(namespace,row['target']['path'][0])} if kind=='append' and len(row['target']['path'])==1 else set())
        for key in changed:writers.setdefault(key,[]).append(index)
    for index,row in enumerate(planned):
        namespace=row.get('scope',scope);kind=row['kind']
        if kind=='forEach':refs=references(row['sequence'],namespace)|free_reads(row['body'],namespace,{row['variable']})
        elif kind=='if':refs=references(row['condition'],namespace)|free_reads(row['then'],namespace)|free_reads(row['else'],namespace)
        else:refs=references(row.get('expression',list(row.get('bindings',{}).values())),namespace)
        refs|=references([v['expression'] for v in row.get('visibility',[])],namespace)
        if kind=='append':refs|=references(row['target'],namespace)
        for key in refs:
            candidates=writers.get(key,[]) if kind=='module' else [v for v in writers.get(key,[]) if v<index]
            producer=candidates[-1] if candidates else producers.get(key)
            if producer is not None:dependencies[index].add(producer)
    done=set();result=[]
    while len(done)<len(planned):
        ready=[i for i in range(len(planned)) if i not in done and dependencies[i]<=done]
        if not ready:
            names=[planned[i].get('id',planned[i]['kind']) for i in range(len(planned)) if i not in done]
            raise DescriptorError('Cyclic component dependencies or procedural read before its value is available: '+', '.join(names))
        for index in ready:done.add(index);result.append(planned[index])
    return result
