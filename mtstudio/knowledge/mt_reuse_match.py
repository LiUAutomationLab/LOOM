"""Read-only exact line-group matching against the scoped SQL graph."""
from collections import defaultdict

from mtstudio.language.mt_descriptor_compile import identifier

from mtstudio.knowledge.mt_knowledge import KnowledgeIndex
from mtstudio.studio.studio_library_workspace import library_workspace


def match_line_group(index: KnowledgeIndex, project, source_path, template_path, source=None):
    model = index.graph(project, source_path, source_override=source)
    template = index.graph(project, template_path)
    if template['class']['project_id'] != project or model['class']['project_id'] != project:
        raise ValueError('Reusable user groups and candidate models must belong to the active project')
    if template['revision']['index_status'] != 'Complete':
        raise ValueError('Template has incomplete indexed facts')
    tnodes = {n['element_id']: n for n in template['nodes']}
    nodes = {n['element_id']: n for n in model['nodes']}
    tbindings = defaultdict(dict); bindings = defaultdict(dict)
    for graph, target in [(template,tbindings), (model,bindings)]:
        for binding in graph['bindings']:
            if binding['parent_binding_id'] is None and binding['resolution_status']=='Resolved':
                target[binding['target_element_id']][binding['target_slot']] = binding
    line_class = 'Geometry.Curves.TwoPointLine'
    lines = [n for n in template['nodes'] if n['construction_name']==line_class]
    if not lines: raise ValueError('Template does not contain explicit TwoPointLine constructions')
    if any(n['kind']=='Constraint' for n in template['nodes']):
        raise ValueError('Constrained templates require a richer matcher; no approximate matches were attempted')
    ports = [n for n in template['nodes'] if n['section']=='methodSignature' and n['direction']=='Input']
    if any(n['mt_type']!='Point' or n['cardinality_min']!=1 or n['cardinality_max']!=1 for n in ports):
        raise ValueError('This matcher requires single-point boundary inputs')
    if any(n['direction']=='ValueInput' for n in template['nodes']):
        raise ValueError('Value-parameterized templates require expression unification')
    # A nonidentity template frame changes line geometry and cannot be ignored.
    for n in template['nodes']:
        path=n['symbol_path']
        if n['kind']=='Field' and any(key in path for key in ('.translation[','.rotation[','.scale[')):
            expected=1 if '.scale[' in path or '.rotation[3]' in path else 0
            if n['value_number'] != expected:
                raise ValueError('Transformed template frames require explicit transformation matching')
    line_inputs=[]
    for line in lines:
        args=tbindings[line['element_id']]
        if set(args) & {'startPoint','endPoint'} != {'startPoint','endPoint'}:
            raise ValueError('Template line is missing endpoint bindings')
        line_inputs.append((line,args['startPoint'],args['endPoint']))
    boundary={b['source_element_id'] for _,a,z in line_inputs for b in (a,z)}
    formal={n['symbol_path'].removeprefix('methodSignature.') for n in ports}
    if {tnodes[k]['symbol_path'].removeprefix('geometry.') for k in boundary} != formal:
        raise ValueError('Every boundary input must correspond exactly to a template point input')
    primary=[n for n in template['nodes'] if n['section']=='methodSignature' and n['direction']=='Output'
             and not n['symbol_path'].startswith('methodSignature.expose.')]
    if len(primary)!=1:raise ValueError('Template must have one primary output')
    root=next((n for n in template['nodes'] if n['symbol_path']=='geometry.'+primary[0]['symbol_path'].split('.')[-1]),None)
    line_ids={n['element_id'] for n in lines}
    members={b['source_element_id'] for b in template['bindings'] if root and b['target_element_id']==root['element_id'] and b['kind']=='Membership'}
    if members != line_ids:raise ValueError('The primary group must contain exactly the matched lines')
    permitted=boundary|line_ids|{root['element_id']}
    if any(n['kind']=='GeometryObject' and n['element_id'] not in permitted for n in template['nodes']):
        raise ValueError('Template contains additional geometry beyond its line group')
    if any(n['construction_name'] and n['construction_name']!=line_class for n in template['nodes']):
        raise ValueError('Nested or additional constructions require a richer matcher')
    workspace = library_workspace(index.root, source_path, source_override=model['revision']['source_text'],
                                  allowed_paths=index.allowed_paths(project))
    if workspace.get('compilation_error') or workspace['definition_only']:
        raise ValueError(workspace.get('compilation_error') or 'Candidate model has no compiled construction graph')
    anchors=[n for n in model['nodes'] if n['construction_name']==template['class']['qualified_name']]
    if not anchors: raise ValueError('An existing instance is needed to establish provider/member roles')
    patterns=[]; existing_instance_providers=[]
    for anchor in anchors:
        instance=bindings[anchor['element_id']]; pattern=[]; owners=set()
        for line,start,end in line_inputs:
            try:
                start_port=tnodes[start['source_element_id']]['symbol_path'].removeprefix('geometry.')
                end_port=tnodes[end['source_element_id']]['symbol_path'].removeprefix('geometry.')
                a,b=instance[start_port],instance[end_port]
                pa,pb=nodes[a['source_element_id']],nodes[b['source_element_id']]
            except KeyError as exc: raise ValueError('Incomplete template boundary correspondence') from exc
            owners.add((pa['element_id'],pb['element_id']))
            pattern.append({'line':line,'start_port':start_port,'end_port':end_port,
                            'start_member':a['source_path'],'end_member':b['source_path'],
                            'start_class':pa['construction_name'],'end_class':pb['construction_name']})
        if len(owners)!=1: raise ValueError('Template context is not a single pair of providers')
        existing_instance_providers.append({'instance':anchor['symbol_path'],
                                            'providers':[nodes[k]['symbol_path'] for k in next(iter(owners))]})
        patterns.append(pattern)
    pattern=patterns[0]
    signature=lambda p:[(r['start_port'],r['end_port'],r['start_member'],r['end_member'],r['start_class'],r['end_class']) for r in p]
    if any(signature(p)!=signature(pattern) for p in patterns[1:]):
        raise ValueError('Existing instances imply different matching contexts')
    exports={}
    for n in template['nodes']:
        if n['symbol_path'].startswith('methodSignature.expose.'):
            bound=tbindings[n['element_id']].get('member')
            if bound:exports[bound['source_element_id']]=n['symbol_path'].removeprefix('methodSignature.expose.')
    if any(line['element_id'] not in exports for line in lines):
        raise ValueError('Every matched line must have an exposed template output')
    # Candidate grouping uses actual provider identities, not rail numbers or coordinates.
    groups=defaultdict(lambda:defaultdict(list))
    for line in model['nodes']:
        if line['construction_name']!=line_class:continue
        args=bindings[line['element_id']]
        a,b=args.get('startPoint'),args.get('endPoint')
        if not a or not b:continue
        pa,pb=nodes[a['source_element_id']],nodes[b['source_element_id']]
        role=(pa['construction_name'],pb['construction_name'],a['source_path'],b['source_path'])
        groups[(pa['element_id'],pb['element_id'])][role].append((line,a,b))
    candidates=[]; ambiguous=[]
    occupied={n['symbol_path'].removeprefix('geometry.') for n in model['nodes']}
    canonical_occupied={identifier(name) for name in occupied}
    for providers,roles in sorted(groups.items(),key=lambda item:tuple(nodes[k]['symbol_path'] for k in item[0])):
        matched=[]
        for expected in pattern:
            role=(expected['start_class'],expected['end_class'],expected['start_member'],expected['end_member'])
            options=roles.get(role,[])
            if len(options)!=1:break
            matched.append((expected,*options[0]))
        if len(matched)!=len(pattern):
            if any(len(v)>1 for v in roles.values()):ambiguous.append([nodes[k]['symbol_path'] for k in providers])
            continue
        selected={line['element_id'] for _,line,_,_ in matched}
        if len(selected)!=len(pattern):continue
        ordinal=len(candidates)+1
        alias=f'{template["class"]["display_name"]}_reuse_{ordinal}'
        while alias in occupied or identifier(alias) in canonical_occupied:
            ordinal+=1
            alias=f'{template["class"]["display_name"]}_reuse_{ordinal}'
        occupied.add(alias); canonical_occupied.add(identifier(alias)); input_map={}; output_map=[]
        for expected,line,a,b in matched:
            input_map[expected['start_port']]=a['expression_text']
            input_map[expected['end_port']]=b['expression_text']
            consumers=[{'binding_id':r['binding_id'],'target':nodes[r['target_element_id']]['symbol_path'],
                        'slot':r['target_slot'],'position':r['position'],'source_path':r['source_path']}
                       for r in model['bindings'] if r['source_element_id']==line['element_id']]
            output_map.append({'template_output':exports[expected['line']['element_id']],
                               'old_element_id':line['element_id'],'old_symbol':line['symbol_path'],
                               'replacement_reference':'geometry.'+alias+'.'+exports[expected['line']['element_id']],
                               'consumers':consumers})
        candidates.append({'candidate_id':alias,'providers':[nodes[k]['symbol_path'] for k in providers],
                           'input_map':input_map,'output_map':output_map,'status':'ExactConstructionMatch',
                           'evidence':['Same directed TwoPointLine operation','Same corresponding provider-member roles',
                                       'Boundary point references preserved; no coordinates copied','All indexed consumers enumerated']})
    if index.source_set_hash(project,source_path,source) != model['revision']['source_set_hash']:
        raise ValueError('Library changed during matching; retry against a fresh snapshot')
    return {'project_id':project,'source_path':source_path,'template_path':template_path,
            'source_hash':model['revision']['source_hash'],'template_hash':template['revision']['source_hash'],
            'source_set_hash':model['revision']['source_set_hash'],'revision_kind':model['revision']['revision_kind'],
            'candidate_count':len(candidates),'matched_line_count':sum(len(c['output_map']) for c in candidates),
            'candidates':candidates,'ambiguous_provider_pairs':ambiguous,
            'existing_instances':[n['symbol_path'] for n in anchors],
            'existing_instance_providers':existing_instance_providers,
            'preview_counts':{'points':len(workspace.get('wireframe',{}).get('points',[])),
                              'lines':len(workspace.get('wireframe',{}).get('edges',[]))},
            'read_only':True,'limitations':['Exact explicit line groups only; no approximate geometry matching. Replacement requires a verified preview plan.']}
