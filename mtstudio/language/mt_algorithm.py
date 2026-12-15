"""Unified MT bodies: declarative component bindings and ordered procedures.

This module binds/schedules language constructs. It contains no modelling laws,
geometry factories, class-name dispatch, or canvas-owned definitions.
"""
from mtstudio.language.mt_descriptor import DescriptorError
from mtstudio.language.mt_component_sections import RESERVED
from mtstudio.language.mt_words import input_now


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

    made=[]      # every module and value of the algorithm, whatever loop or branch it is in, for the messages
    def collect(rows):
        for row in rows:
            if row['kind'] in {'module','let'}:made.append(row['id'])
            for part in ('body','then','else'):collect(row.get(part) or [])
    collect(result['body'])

    def region(rows,span,scope='algorithm',shadow=frozenset(),root=False):
        names={};modules={}
        for row in rows:
            if row['kind'] in {'module','let'}:
                name=row['id']
                if name in names or name in RESERVED:raise DescriptorError('Duplicate or reserved name in steps: '+name)
                names[name]=row
                if row['kind']=='module':modules[name]=row
        local_shadow=shadow | (set(names) if not root else set())
        for row in rows:
            if row['kind']=='append' and len(row['target']['path'])==1:
                name=row['target']['path'][0]
                if name not in names and name not in shadow and name not in global_symbols and name not in RESERVED and name not in objects:
                    raise DescriptorError(f"Line {row['line']}: There is no list called {name} here. Make it first, above the loop that fills it: let List<Solid> {name} = [];")
        for row in rows:
            if row['kind']!='binding':continue
            path=list(row['target']);namespace=None
            if path[0] in {'components','algorithm','declarations'}:namespace=path.pop(0)
            if len(path)!=2:raise DescriptorError('A binding must target one declared component input or data field (module.input = value): '+'.'.join(row['target'])+' has '+str(len(path))+' parts')
            name,port=path
            if root and name in objects and namespace in {None,'declarations'}:
                result['bindings'].append({'target':'.'.join(path),'expression':row['expression']});continue
            module=modules.get(name)
            if not module or namespace and namespace!=module.get('scope',scope):
                where=f"Line {row['line']}: "if row.get('line') else ''
                if module:raise DescriptorError(where+'Binding must target a component declared in the same lexical scope: '+'.'.join(row['target']))
                if names.get(name,{}).get('kind')=='let':raise DescriptorError(where+f"{name} is a let value, not a module, so it has no input {port}")
                if name in made:raise DescriptorError(where+f"{name}.{port} is given outside the block that makes {name}: write an input in the same loop, branch or block as the module line of {name}")
                import difflib
                near=difflib.get_close_matches(name,sorted(modules),1)
                raise DescriptorError(where+f"There is no module called {name} ({name}.{port} = ...)."+(f" Did you mean {near[0]}?" if near else f" Make it first: module <Class> {name};"))
            written,port=port,input_now(module['class'],port)      # an input that had another name before 2026-12-14
            if port!=written:
                if port in module['bindings']:continue      # an older cable has `color` and `colour`: what is drawn is `colour`
                module.setdefault('older_names',[]).append(port)
            elif port in module.get('older_names',()):module['older_names'].remove(port);del module['bindings'][port]
            if port in module['bindings']:raise DescriptorError('Duplicate component input binding '+name+'.'+port)
            module['bindings'][port]=row['expression']
            module['binding_spans'][port]=row['expression_span']
            module.setdefault('binding_statement_spans',{})[port]=row['span']
            module.setdefault('binding_lines',{})[port]=row.get('line')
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
            else:raise DescriptorError('Unsupported statement in steps: '+kind)
            clean.append(row)
        return clean
    result['body']=region(result['body'],root_span,root=True)
    if objects:
        # Reuse the existing declared-geometry adapter for data records.
        from mtstudio.language.mt_component_sections import finish_components
        finish_components(result)
    result['unified_algorithm']=True


def _leads_to(reads,start,goal):
    seen,queue={start},[start]
    while queue:
        for needed in reads[queue.pop()]:
            if needed==goal:return True
            if needed not in seen:seen.add(needed);queue.append(needed)
    return False


def _read_too_early(planned,reads,done,procedures):
    """`let p = q * 2; let q = 3 mm;`: let, append, check, for each and if run in the order written, so q is not made yet. There is no cycle (MT review C6)."""
    for first in sorted(procedures-done):
        through={first:None};queue=[first]
        while queue:
            here=queue.pop(0)
            for needed in sorted(reads[here]-done):
                if needed in through:continue
                through[needed]=here
                if needed in procedures:
                    if needed<=first or planned[needed]['kind']!='let' or _leads_to(reads,needed,first):continue      # a true cycle is said as one
                    row,late=planned[first],planned[needed];reader=row.get('id') if row['kind']=='let' else f"the {dict(forEach='for each').get(row['kind'],row['kind'])} line"
                    via=f" (through {planned[here]['id']})" if here!=first else ''
                    return (f"Line {row['line']}: {late['id']} is used before it is made: {reader} reads it{via}, and it is made on line {late['line']}. "
                            f"let, append, check, for each and if lines run in the order they are written; move let {late['id']} above")
                queue.append(needed)
    return ''


def ordered_algorithm(rows,scope='algorithm'):
    """Plan calls by dependency, with source-order barriers between procedures.

Component reads of an accumulated list depend on its final writer in this
lexical region. Procedural reads see the version available at that statement.
Loops/branches are atomic to their parent; their own bodies are planned locally.
"""
    from mtstudio.language.mt_dataflow import references
    planned=[];producers={};writers={};procedures=[]
    for index,original in enumerate(rows):
        row={**original,'source_ordinal':index};namespace=row.get('scope',scope)
        if row['kind']=='forEach':row['body']=ordered_algorithm(row['body'],namespace)
        if row['kind']=='if':
            row['then']=ordered_algorithm(row['then'],namespace);row['else']=ordered_algorithm(row['else'],namespace)
        planned.append(row)
        if row['kind'] in {'module','let'}:
            key=namespace,row['id']
            if key in producers:raise DescriptorError('Given twice in steps: '+'.'.join(key))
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

    dependencies={i:set() for i in range(len(planned))};reads={i:set() for i in range(len(planned))}      # reads: without the order of the lines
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
        if kind=='append':refs|=references(row['target'],namespace)
        for key in refs:
            candidates=writers.get(key,[]) if kind=='module' else [v for v in writers.get(key,[]) if v<index]
            producer=candidates[-1] if candidates else producers.get(key)
            if producer is not None:dependencies[index].add(producer);reads[index].add(producer)
    done=set();result=[]
    while len(done)<len(planned):
        ready=[i for i in range(len(planned)) if i not in done and dependencies[i]<=done]
        if not ready:
            early=_read_too_early(planned,reads,done,set(procedures))
            if early:raise DescriptorError(early)
            names=[planned[i].get('id',planned[i]['kind']) for i in range(len(planned)) if i not in done]
            raise DescriptorError('Cyclic component dependencies or procedural read before its value is available: '+', '.join(names))
        for index in ready:done.add(index);result.append(planned[index])
    return result
