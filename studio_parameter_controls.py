"""Source-derived parameter controls. These records are projections, never persisted models."""
import copy
from mt_descriptor import Parser, DescriptorError
from mt_collection_components import expression_source

NUMERIC={'Integer','Real','Ratio','Length','Angle'}


def value_control(kind, expression, domain=None):
    from mt_descriptor_compile import Compiler
    from mt_compute import SCHEMAS
    bound_method=expression and expression.get('kind')=='call' and expression.get('name')=='bind'
    control={'type':kind,'editor':'method' if kind.startswith('Method<') and not bound_method else 'expression'}
    if kind=='Boolean' and expression and expression['kind']=='boolean':
        control.update(editor='boolean',boolean=expression['value'])
    if kind in NUMERIC:
        control['editor']='number'
        if expression is not None:
            try:
                value,unit=Compiler.parameter_default(expression,kind)
                control.update(number=value,unit=unit)
            except DescriptorError: pass
        if domain and domain.get('kind')=='list' and len(domain['items'])==2:
            control['minimum']=Compiler.parameter_default(domain['items'][0],kind)[0]
            control['maximum']=Compiler.parameter_default(domain['items'][1],kind)[0]
    element=kind[5:-1] if kind.startswith('List<') else kind
    if element in SCHEMAS and expression and expression['kind'] in {'record','list'}:
        control.update(editor='records' if kind.startswith('List<') else 'record',
                       fields=[{'name':name,'type':t} for name,t in SCHEMAS[element].items()])
        records=expression['items'] if expression['kind']=='list' else [expression]
        if all(row['kind']=='record' for row in records):
            control['rows']=[{k:expression_source(v) for k,v in row['fields'].items()} for row in records]
            control['driven_fields']=[[k for k,v in row['fields'].items() if any_refs(v)
                and not (SCHEMAS[element].get(k,'').startswith('Method<') and v['kind']=='ref')] for row in records]
        else:control['editor']='expression'
    return control


class SpannedParser(Parser):
    def __init__(self,source):
        super().__init__(source); self.spans={}
    def expression(self,minimum=0):
        start=self.tokens[self.index][2]
        result=super().expression(minimum)
        token=self.tokens[self.index-1]
        self.spans[id(result)]=(start,token[2]+len(token[1]))
        return result


def replace_value_path(source,path,text,action=None,*,reference_values=()):
    """Patch a literal field/row while preserving unrelated units and comments."""
    parser=SpannedParser(source); root=parser.expression()
    if parser.peek():raise ValueError('Expected one structured expression')
    node=root
    for key in path:
        if isinstance(key,int) and node['kind']=='list' and 0<=key<len(node['items']):node=node['items'][key]
        elif isinstance(key,str) and node['kind']=='record' and key in node['fields']:node=node['fields'][key]
        else:raise ValueError('Structured field no longer exists in the authored literal')
    if not action:
        if any_refs(node) and expression_source(node) not in reference_values:
            raise ValueError('This field is driven by an expression; edit its upstream source or the advanced MT expression')
        check=Parser(text);check.expression()
        if check.peek():raise ValueError('Expected one field expression')
        start,end=parser.spans[id(node)]
        return source[:start]+text+source[end:]
    # Row operations are deliberate structural changes. Move exact authored rows,
    # preserving their internal comments; trivia between rows is not rewritten.
    if root['kind']!='list' or len(path)>1:raise ValueError('Row operations require a literal ordered list')
    if action=='append':
        check=Parser(text); added=check.expression()
        if added['kind']!='record' or check.peek():raise ValueError('Append requires one record')
        if root['items']:
            end=parser.spans[id(root['items'][-1])][1]
            return source[:end]+',\n      '+text+source[end:]
        return source[:-1]+text+']'
    if not path:raise ValueError('Choose one row')
    index=path[0];rows=root['items'];start,end=parser.spans[id(rows[index])]
    if action in {'up','down'}:
        other=index+(-1 if action=='up' else 1)
        if not 0<=other<len(rows):raise ValueError('Row cannot move beyond the list boundary')
        a,b=sorted((index,other));sa,ea=parser.spans[id(rows[a])];sb,eb=parser.spans[id(rows[b])]
        return source[:sa]+source[sb:eb]+source[ea:sb]+source[sa:ea]+source[eb:]
    if action=='remove':
        if len(rows)==1:
            comma=next((t[2] for t in parser.tokens if t[1]==',' and t[2]>=end),None)
            if comma is not None:return source[:start]+source[end:comma]+source[comma+1:]
            return source[:start]+source[end:]
        if index<len(rows)-1:
            comma=next(t[2] for t in parser.tokens if t[1]==',' and end<=t[2]<parser.spans[id(rows[index+1])][0])
            return source[:start]+source[comma+1:]
        previous=parser.spans[id(rows[index-1])][1];comma=next(t[2] for t in parser.tokens if t[1]==',' and previous<=t[2]<start)
        return source[:comma]+source[comma+1:start]+source[end:]
    raise ValueError('Unsupported row operation')


def input_controls(definition,catalog,parameters):
    """Follow explicit input/configuration bindings; connected/computed values stay driven."""
    from mt_composites import method_class
    by_name={p['name']:p for p in parameters};signature=definition['method_signature']
    formals={p['name']:p for p in signature['value_inputs']}
    result={}
    for statement in definition.get('mt_body',[]):
        if statement['kind']!='module':continue
        called=method_class(catalog,statement['class'],definition.get('type_parameters',[]),allow_unbound=True)
        if not called.get('parameter_input'):continue
        expression=statement['bindings'].get('value')
        if expression is None:continue
        kind=called['method_signature']['value_inputs'][0]['type'];parameter=None
        if expression['kind']=='ref':
            path=expression['path']
            if len(path)==2 and path[0]=='inputs':
                binding=(formals.get(path[1],{}).get('source') or '').split('.')
                if len(binding)==2 and binding[0]=='configuration':parameter=by_name.get(binding[1])
            if len(path)==2 and path[0]=='configuration':parameter=by_name.get(path[1])
        if parameter:
            control=copy.deepcopy(parameter)
            control['binding_label']='configuration.'+parameter['name']
        else:
            literal=not any_refs(expression)
            control={**value_control(kind,expression),'name':statement['id'],'expression':expression_source(expression),
                     'target':{'scope':statement.get('scope','geometry'),'symbol':statement['id'],'port':'value'},
                     'binding_label':expression_source(expression),'readonly':not literal,'required':False,'options':[]}
        result['body:'+statement.get('scope','geometry')+'.'+statement['id']]=control
    return result


def any_refs(node):
    if isinstance(node,list):return any(any_refs(v) for v in node)
    if not isinstance(node,dict):return False
    return node.get('kind') in {'ref','call','comprehension'} or any(any_refs(v) for v in node.values())


def edit_input_control(root,payload):
    """Resolve node controls afresh so a driven expression cannot be overwritten by a stale UI."""
    from studio_source_editing import authored_workspace
    from studio_body_editing import edit_module
    from studio_configuration import edit_configuration
    workspace=authored_workspace(root,payload['source_path'],payload['source'])
    node=next((n for n in workspace.get('body_graph',{}).get('nodes',[]) if n['id']==payload.get('node_id')),None)
    control=node and node.get('parameter_control')
    if not control or control.get('readonly') or control.get('symbolic'):raise ValueError('This input is driven; edit its declared upstream source')
    if 'parameter' in control['target']:
        return edit_configuration(root,{**payload,**control['target']})
    expression=payload['expression']
    if 'path' in payload:expression=replace_value_path(control['expression'],payload['path'],expression,payload.get('action'))
    return edit_module(root,{**payload,**control['target'],'bindings':{**node['bindings'],'value':expression}})


def generated_parameter_origins(workspace,result):
    """Locate authored record rows from actual invocation provenance, never by list position."""
    from mt_compute import ComputeRuntime, plain, SCHEMAS
    definition=next((m for m in workspace['catalog']['methods'] if m['source_path']==workspace['entry']['source_path'] and not m.get('type_definition_id')),None)
    if not definition or not definition.get('mt_body'):return
    formals={p['name']:(p.get('source') or '').removeprefix('configuration.') for p in definition['method_signature']['value_inputs']}
    symbols={};names={p['name'] for p in workspace['configuration_parameters']}
    def deps(node,scope,local=None):
        local=local or {}
        if isinstance(node,list):return set().union(*(deps(v,scope,local) for v in node)) if node else set()
        if not isinstance(node,dict):return set()
        if node.get('kind')=='ref':
            path=node['path']
            if path[0]=='inputs':return {formals.get(path[1])}&names
            if path[0]=='configuration':return {path[1]}&names
            if path[0] in {'geometry','geometryObjects','collections','components','expressions','algorithm'}:
                return symbols.get(('geometry' if path[0]=='geometryObjects' else path[0],path[1]),set())
            return local.get(path[0],symbols.get((scope,path[0]),set()))
        return set().union(*(deps(v,scope,local) for v in node.values()))
    def walk(rows,current_scope=None,local=None):
        for row in rows:
            scope=row.get('scope',current_scope or 'geometry')
            if row['kind']=='check':continue
            if row['kind']=='forEach':
                walk(row['body'],scope,{**(local or {}),row['variable']:deps(row['sequence'],scope,local)})
            elif row['kind']=='if':
                walk(row['then'],scope,dict(local or {}));walk(row['else'],scope,dict(local or {}))
            elif row['kind']=='append':
                target=row['target']['path'][0];value=deps(row['expression'],scope,local)
                if local is not None and target in local:local[target]|=value
                else:symbols[scope,target]=symbols.get((scope,target),set())|value
            else:
                value=deps(row.get('expression',list(row.get('bindings',{}).values())),scope,local)
                if local is not None:local[row['id']]=value
                else:symbols[scope,row['id']]=value
    from mt_dataflow import ordered_body
    walk(ordered_body(definition))
    outputs={p['name']:deps({'kind':'ref','path':[p.get('source_namespace','geometry'),*p.get('source','').split('.')]},'geometry') for p in definition['method_signature']['outputs']}
    candidates={};runtime=ComputeRuntime(workspace['catalog'])
    for p in definition.get('configuration',[]):
        default=p.get('default') or {}
        if p['type'].startswith('List<') and default.get('kind')=='list' and p['type'][5:-1] in SCHEMAS:
            try:candidates[p['id']]=plain(runtime.argument(default,p['type'],{}))
            except ValueError:continue
    wire=result.get('wireframe',{})
    for point in [*wire.get('points',[]),*wire.get('edges',[]),*wire.get('curves',[]),*wire.get('meshes',[])]:
        provenance=point.get('provenance',{});dependencies=outputs.get(provenance.get('output_port'),set())
        provenance['configuration_dependencies']=sorted(dependencies)
        item=provenance.get('source_item');matches=[]
        for name,rows in candidates.items():
            if name in dependencies:matches.extend({'parameter':name,'row':i} for i,row in enumerate(rows) if row==item)
        if len(matches)==1:provenance['parameter_origin']=matches[0]
