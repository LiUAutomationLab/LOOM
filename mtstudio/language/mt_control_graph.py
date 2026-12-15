"""Typed source projection of ordered MT control flow; never an executable canvas.

Language blocks retain their source spans. Module nodes are actual MT instances.
List updates are versioned in execution order so a consumer sees the final list.
"""
from mtstudio.language.mt_words import word
from mtstudio.language.mt_collection_components import expression_source
from mtstudio.language.mt_composites import method_class
from mtstudio.language.mt_iteration import infer, element_of


def statement_paths(rows, scope='geometry', prefix=''):
    for index, row in enumerate(rows):
        namespace=row.get('scope',scope)
        path=prefix+row.get('id',row['kind']+'_'+str(row.get('source_ordinal',index)))
        key='body:'+namespace+'.'+path
        yield key,namespace,row
        if row['kind']=='forEach':yield from statement_paths(row['body'],namespace,path+'/')
        if row['kind']=='if':
            yield from statement_paths(row['then'],namespace,path+'/then/')
            yield from statement_paths(row['else'],namespace,path+'/else/')


def control_graph(definition,catalog):
    signature=definition['method_signature']
    inputs={p['name']:p for p in [*signature['geometry_inputs'],*signature['value_inputs']]}
    configuration={p.get('source','').removeprefix('configuration.'):name for name,p in inputs.items() if p.get('source')}

    def endpoint(node,port,kind,expression=None):return {'node':node,'port':port,'type':kind,'expression':expression}

    class Builder:
        def __init__(self,prefix='root'):
            self.nodes=[];self.edges=[];self.prefix=prefix

        def add(self,key,label,kind,ports=None,statement=None,**extra):
            row={'id':key,'label':label,'kind':kind,'inputs':[], 'outputs':ports or [],
                 'class_source_path':None,'scope':'geometry',**extra}
            if statement:
                row.update(line=statement['line'],source_span=statement.get('span'),statement_kind=statement['kind'],
                           source_order=getattr(self,'order',None))
            self.nodes.append(row);return row

        def edge(self,source,target,port):
            edge={'source':source['node'],'source_port':source['port'],'target':target['id'],'target_port':port}
            if edge not in self.edges:self.edges.append(edge)

        def resolve(self,node,scope,state):
            if node.get('kind')!='ref':return None
            path=node['path'];namespace=scope
            if path[0] in {'geometry','geometryObjects','collections','components','expressions','algorithm','inputs','configuration'}:
                namespace='geometry' if path[0]=='geometryObjects' else path[0];path=path[1:]
            value=state.get((namespace,path[0]))
            if value and len(path)==1 and 'node' in value:return value
            if value and len(path)==2 and 'node' not in value:return value.get(path[1])
            return None

        def refs(self,node,scope,state):
            if isinstance(node,list):return [v for n in node for v in self.refs(n,scope,state)]
            if not isinstance(node,dict):return []
            if node.get('kind')=='ref':
                value=self.resolve(node,scope,state)
                return [value] if value else []
            return [v for child in node.values() for v in self.refs(child,scope,state)]

        def dependencies(self,row,expressions,scope,state):
            unique={}
            for source in self.refs(expressions,scope,state):unique[source['node'],source['port']]=source
            for index,source in enumerate(unique.values()):
                name='dependency'+str(index+1)
                row['inputs'].append({'name':name,'label':source.get('expression') or source['port'],'type':source['type']})
                self.edge(source,row,name)

        def env(self,state):
            namespaces={n:{} for n in ['inputs','configuration','geometry','collections','components','expressions','algorithm']}
            local={}
            for (scope,name),value in state.items():
                kind=value['type'] if 'node' in value else {p:v['type'] for p,v in value.items()}
                namespaces.setdefault(scope,{})[name]=kind
                if scope in {'geometry','collections','components','expressions','algorithm'}:local[name]=kind
            return {**local,**namespaces,'geometryObjects':namespaces['geometry'],'@catalog':catalog}

        def expression(self,key,label,node,kind,scope,state,statement,edit=None):
            direct=self.resolve(node,scope,state)
            if direct:return direct
            row=self.add(key,label,'Expression',[{'name':'value','type':kind}],statement,
                         expression=expression_source(node),editable=bool(edit),edit_target=edit)
            self.dependencies(row,node,scope,state)
            return endpoint(key,'value',kind)

        def export(self,key,values,declared=False):
            row=self.add(key,'Declared class outputs' if declared else 'Updated lists','LanguageOutputs',
                boundary_kind='class_outputs' if declared else 'scope_updates',
                source_description='These ports are declared by output statements in outputs; this boundary is not an MT module instance.' if declared else
                    'This boundary shows existing local lists after the loop or branch updates them. It does not declare additional class outputs or instantiate an MT.')
            for name,value in values.items():
                row['inputs'].append({'name':name,'type':value['type']});self.edge(value,row,name)

        def region(self,key,statement,scope,state):
            loop=statement['kind']=='forEach'
            expr=statement['sequence'] if loop else statement['condition']
            sequence_type=infer(expr,self.env(state))
            row=self.add(key,'For each '+statement['variable'] if loop else 'If / else',
                         'Loop' if loop else 'Conditional',statement=statement,scope=scope,
                         expression=expression_source(expr),editable=True,
                         edit_target={'node_id':key,'field':'sequence' if loop else 'condition'})
            source=self.expression(key+'/control','Ordered sequence' if loop else 'Condition',expr,sequence_type,
                                   scope,state,statement,{'node_id':key,'field':'sequence' if loop else 'condition'})
            row['inputs'].append({'name':'sequence' if loop else 'condition','type':sequence_type})
            self.edge(source,row,row['inputs'][0]['name'])
            # A list becomes a region result only if the region appends to an existing local list.
            affected={}
            bodies=[('body',statement['body'])] if loop else [('then',statement['then']),('else',statement['else'])]
            def writes(body,visible):
                for s in body:
                    if s['kind'] in {'let','module','map'}:visible=visible-{s['id']}
                    elif s['kind']=='append':
                        name=s['target']['path'][0]
                        if name in visible:affected[name]=state[scope,name]
                    elif s['kind']=='forEach':writes(s['body'],visible-{s['variable']})
                    elif s['kind']=='if':
                        writes(s['then'],set(visible));writes(s['else'],set(visible))
            visible={name for (ns,name),v in state.items() if ns==scope and 'node' in v and v['type'].startswith('List<')}
            for _,body in bodies:writes(body,set(visible))
            captures={}
            # Capture actual referenced upstream values plus the initial accumulated lists.
            for source in [*self.refs([body for _,body in bodies],scope,state),*affected.values()]:
                captures[source['node'],source['port']]=source
            for index,source in enumerate(captures.values()):
                name='capture'+str(index+1)
                row['inputs'].append({'name':name,'label':source.get('expression') or source['port'],'type':source['type']})
                self.edge(source,row,name)
            row['regions']={}
            for branch,body in bodies:
                child=Builder(key+'/'+branch)
                boundary=child.add(key+'/'+branch+'/@inputs','Iteration inputs' if loop else 'Branch inputs','LanguageInputs')
                imported={}
                # Import endpoints with unique typed pins. There is no implicit list-to-item cast.
                def mapped(value):
                    if 'node' not in value:return {p:mapped(v) for p,v in value.items()}
                    identity=value['node'],value['port']
                    if identity not in imported:
                        pin='capture'+str(len(imported)+1)
                        boundary['outputs'].append({'name':pin,'label':value.get('expression') or value['port'],
                                                    'type':value['type'],'expression':value.get('expression')})
                        imported[identity]=endpoint(boundary['id'],pin,value['type'],value.get('expression'))
                    return imported[identity]
                child_state={k:mapped(v) for k,v in state.items()}
                if loop:
                    item_type=element_of(sequence_type)
                    boundary['outputs'].append({'name':statement['variable'],'type':item_type,'expression':statement['variable']})
                    child_state[scope,statement['variable']]=endpoint(boundary['id'],statement['variable'],item_type,statement['variable'])
                    row['iteration']={'sequence_type':sequence_type,'item_type':item_type,'variable':statement['variable'],
                                      'sequence':expression_source(expr)}
                prefix=key.removeprefix('body:'+scope+'.')+('/' if loop else '/'+branch+'/')
                child.walk(body,child_state,scope,prefix)
                child.export(key+'/'+branch+'/@outputs',{n:child_state[scope,n] for n in affected})
                row['regions'][branch]=child.finish()
                row['regions'][branch]['region_info']={'owner':key,'branch':branch,
                    'can_insert':branch+'_span' in statement}
            for name,value in affected.items():
                row['outputs'].append({'name':name,'type':value['type'],'expression':name if '/' in key else scope+'.'+name})
                state[scope,name]=endpoint(key,name,value['type'],scope+'.'+name)

        def walk(self,rows,state,scope='geometry',prefix=''):
            for key,namespace,s in statement_paths(rows,scope,prefix):
                # statement_paths recurses for consumers such as source maps; this walker owns recursion.
                expected_prefix='body:'+namespace+'.'+prefix
                if '/' in key.removeprefix(expected_prefix):continue
                self.order=s.get('source_ordinal',rows.index(s))+1
                kind=s['kind'];name=s.get('id',kind)
                if kind in {'forEach','if'}:
                    self.region(key,s,namespace,state);continue
                if kind=='let':
                    row=self.add(key,name,'Expression',[{'name':'value','type':s['type']}],s,scope=namespace,
                                 expression=expression_source(s['expression']),editable=True,edit_target={'node_id':key,'field':'expression'})
                    self.dependencies(row,s['expression'],namespace,state)
                    row['outputs'][0]['expression']=name if prefix else namespace+'.'+name
                    state[namespace,name]=endpoint(key,'value',s['type'],namespace+'.'+name)
                elif kind=='append':
                    target=s['target']['path'][0];previous=state[namespace,target]
                    row=self.add(key,'Append to '+target,'Append',[{'name':'list','type':previous['type']}],s,
                                 scope=namespace,expression=expression_source(s['expression']),editable=True,
                                 edit_target={'node_id':key,'field':'expression'})
                    row['inputs']=[{'name':'previous','type':previous['type']}];self.edge(previous,row,'previous')
                    value=self.expression(key+'/value','Append item',s['expression'],element_of(previous['type']),namespace,state,s,
                                          {'node_id':key,'field':'expression'})
                    row['inputs'].append({'name':'item','type':element_of(previous['type'])});self.edge(value,row,'item')
                    state[namespace,target]=endpoint(key,'list',previous['type'],namespace+'.'+target)
                    row['outputs'][0]['expression']=target if prefix else namespace+'.'+target
                elif kind=='check':
                    row=self.add(key,'Check','Constraint',statement=s,scope=namespace,expression=expression_source(s['expression']),
                                 editable=True,edit_target={'node_id':key,'field':'expression'})
                    self.dependencies(row,s['expression'],namespace,state)
                elif kind=='module':
                    try:called=method_class(catalog,s['class'],definition.get('type_parameters',[]))
                    except ValueError as exc:
                        if str(exc).startswith('Unavailable or ambiguous'):raise type(exc)(f"{definition['source_path']}:{s['line']}: {exc}") from exc
                        raise
                    contract=called['method_signature']
                    from mtstudio.language.mt_composites import check_binding_ports
                    check_binding_ports(s,s['class'],{p['name'] for p in [*contract['geometry_inputs'],*contract['value_inputs']]},contract)
                    from mtstudio.language.mt_assembly_parts import call_outputs   # with a sub-assembly's `parts` port (HA-07)
                    from mtstudio.language.mt_place import ORDER as PLACE_ORDER, PORTS as PLACE_PORTS
                    # a place binding written on the module (placeDx ..., audit AS-014) is one more input of its node, never an edge of its own
                    placed=[{'name':p,'type':PLACE_PORTS[p],'optional':True,'place':True} for p in PLACE_ORDER if p in s['bindings']]
                    row=self.add(key,name,'Module',[{'name':p['name'],'type':p['type']} for p in call_outputs(contract)],s,
                        scope=namespace,instance_symbol=name,class_name=s['class'],class_source_path=called['source_path'],
                        declarative_group=s.get('declarative_group'),
                        method_id=called['id'],bindings={p:expression_source(v) for p,v in s['bindings'].items()},
                        inputs=[*({**p} for p in [*contract['geometry_inputs'],*contract['value_inputs']]),*placed],source_node_id=key)
                    specs={p['name']:p['type'] for p in row['inputs']}
                    for port,expr in s['bindings'].items():
                        # Literals and closed expressions remain inline on the actual MT port.
                        if not self.refs(expr,namespace,state):continue
                        value=self.expression(key+'/binding/'+port,port+' expression',expr,specs[port],namespace,state,s,
                                              {'node_id':key,'field':'binding','port':port})
                        self.edge(value,row,port)
                    state[namespace,name]={p['name']:endpoint(key,p['name'],p['type'],namespace+'.'+name+'.'+p['name']) for p in call_outputs(contract)}
                    for p in row['outputs']:p['expression']=(name if prefix else namespace+'.'+name)+'.'+p['name']
                else:
                    raise ValueError('Control graph does not support statement '+kind)

        def finish(self):
            levels={};counts={}
            sources_of={};used_ports={}
            for e in self.edges:   # indexed once: scanning every edge for every node was cubic in the size of the graph
                sources_of.setdefault(e['target'],[]).append(e['source'])
                used_ports.setdefault(e['source'],set()).add(e['source_port'])
            for n in self.nodes:
                if n['kind']=='LanguageInputs' and n['id']!='body:@inputs':
                    used=used_ports.get(n['id'],())
                    n['outputs']=[p for p in n['outputs'] if p['name'] in used]
            # Some expression adapters are inserted after their consumer; resolve levels iteratively, stopping once nothing moves.
            for _ in range(len(self.nodes)):
                changed=False
                for n in self.nodes:
                    level=max([levels.get(source,0)+1 for source in sources_of.get(n['id'],())],default=0)
                    if levels.get(n['id'])!=level:levels[n['id']]=level;changed=True
                if not changed:break
            for n in self.nodes:
                level=levels[n['id']];n['position']={'x':level*340,'y':counts.get(level,0)*300};counts[level]=counts.get(level,0)+1
            return {'nodes':self.nodes,'edges':self.edges,'basis':'MT source control flow','editing':'expressions',
                    'source_path':definition['source_path'],'sections':definition['execution_sections'],'implementations':[]}

    graph=Builder();state={}
    boundary=graph.add('body:@inputs','Declared class inputs','LanguageInputs',
                       [{'name':name,'type':p['type'],'expression':'inputs.'+name} for name,p in inputs.items()])
    for name,p in inputs.items():state['inputs',name]=endpoint(boundary['id'],name,p['type'],'inputs.'+name)
    for name,formal in configuration.items():state['configuration',name]=state['inputs',formal]
    from mtstudio.language.mt_dataflow import ordered_body
    graph.walk(ordered_body(definition),state)
    inside={}      # a module made inside a loop or a branch cannot be an output by its name (MT review E6)
    def look(rows,block):
        for row in rows:
            if block and 'id' in row:inside.setdefault(row['id'],block)
            for part in ('body','then','else'):look(row.get(part) or [],'a loop'if row['kind']=='forEach' else 'an if')
    look(definition.get('mt_body') or [],'')
    exports={}
    for p in signature['outputs']:
        expr={'kind':'ref','path':[p.get('source_namespace','geometry'),*p['source'].split('.')]}
        value=graph.resolve(expr,'geometry',state)
        made=str(p['source']).split('.')[0]
        if not value and made in inside:
            raise ValueError(f"Missing source producer for {p['name']}: {made} is made inside {inside[made]}, so an output cannot read it. Collect it: "
                             f"let {p['type'] if p['type'].startswith('List<') else 'List<'+p['type']+'>'} {made}List = []; above, append {p['source']} to {made}List; inside, and output steps.{made}List")
        if not value:raise ValueError('Missing source producer for '+p['name']+(": the output reads "+word(str(p.get('source_namespace','geometry')))+'.'+str(p['source'])+", which is not there (the module was deleted or renamed?). Remove that output line, or point it at a module that exists." if p.get('source') else ''))
        exports[p['name']]=value
    graph.export('body:@outputs',exports,declared=True)
    result=graph.finish();result['execution_mode']=definition.get('execution_mode','Ordered')
    result['contract']={'inputs':list(inputs.values()),'outputs':signature['outputs']}
    return result
