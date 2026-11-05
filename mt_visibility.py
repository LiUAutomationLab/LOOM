"""Source-authored geometry presentation properties; no effect on native modelling."""
from copy import deepcopy

GEOMETRY_TYPES={'Point','Line','Curve','SplineCurve','Profile','ClosedProfile','Plane','Surface','Solid'}


def geometric_type(kind):
    if isinstance(kind,dict):return any(geometric_type(child) for child in kind.values())
    if isinstance(kind,str) and kind.startswith('List<'):return geometric_type(kind[5:-1])
    return kind in GEOMETRY_TYPES if isinstance(kind,str) else False


def extract_output_visibility(result,rows):
    """Class output settings are applied after output aliases are resolved."""
    remaining=[];seen=set()
    for row in rows:
        path=row.get('target',[])
        if row['kind']=='binding' and len(path)==3 and path[0]=='outputs' and path[-1]=='visibility':
            if path[1] in seen:raise ValueError('Duplicate output visibility setting '+path[1])
            seen.add(path[1]);result.setdefault('output_visibility',[]).append({**row,'port':path[1]})
        else:remaining.append(row)
    return remaining


def set_visibility(value,visible):
    """Copy presentation metadata so aliases, inputs and cached calls stay immutable."""
    from mt_compute import Datum
    if type(visible) is not bool:raise ValueError('Geometry visibility requires Boolean true or false')
    value=deepcopy(value);found=False
    def visit(item):
        nonlocal found
        if item.type.startswith('List<'):
            for child in item.value:visit(child)
            found=found or geometric_type(item.type)
        elif item.type in GEOMETRY_TYPES:
            item.value['visibility']=visible;found=True
        elif item.type=='Record':
            for child in item.value.values():
                if isinstance(child,Datum):visit(child)
    visit(value)
    if not found:raise ValueError('Visibility can only target geometry or an MT instance with geometry outputs')
    return value


def apply_settings(runtime,value,settings,env):
    from mt_compute import cast
    for setting in settings:
        visible=cast(runtime.expression(setting['expression'],env),'Boolean').value
        path=setting.get('path',[])
        if not path:value=set_visibility(value,visible);continue
        value=deepcopy(value);parent=value
        for field in path[:-1]:parent=parent.value[field]
        parent.value[path[-1]]=set_visibility(parent.value[path[-1]],visible)
    return value


def apply_outputs(runtime,definition,results,env):
    from mt_compute import cast
    for row in definition.get('output_visibility',[]):
        if row['port'] not in results:raise ValueError('Unknown geometry output '+row['port'])
        results[row['port']]=set_visibility(results[row['port']],cast(runtime.expression(row['expression'],env),'Boolean').value)


def validate_settings(kind,settings,env):
    from mt_iteration import infer,field_of
    for row in settings:
        target=kind
        for field in row.get('path',[]):target=field_of(target,field)
        if not geometric_type(target):raise ValueError('Visibility can only target geometry or an MT instance with geometry outputs')
        if infer(row['expression'],env)!='Boolean':raise ValueError('Geometry visibility requires Boolean true or false')


def legacy_preview_visibility(wireframe,recipe,definitions,port_value):
    """Carry properties across older point/line preview adapters too."""
    from mt_compute import ComputeRuntime,Datum,cast,wrap
    from mt_port_types import dimension
    from mt_value_evaluator import OPERATIONS
    runtime=ComputeRuntime({'methods':list(definitions.values()),'source_root':''})
    rows=[r for kind in ['points','edges','curves','meshes'] for r in wireframe.get(kind,[])]
    for instance in recipe.get('methods',[]):
        definition=definitions[instance['method_id']]
        if definition['operation'] in OPERATIONS:continue
        signature=definition.get('method_signature') or {}
        ports=signature.get('outputs',[])
        if len(ports)!=1 or not geometric_type(ports[0]['type']):continue
        port=ports[0]['name']
        setting=next((r for r in definition.get('output_visibility',[]) if r['port']==port),None)
        visible=True
        if setting:
            inputs={}
            for spec in signature.get('value_inputs',[]):
                if dimension(spec['type']):inputs[spec['name']]=wrap(port_value(instance,spec['name'],dimension(spec['type'])),spec['type'])
                elif spec['type']=='Boolean' and spec['name'] in instance.get('values',{}):
                    value=instance['values'][spec['name']]
                    inputs[spec['name']]=wrap(value if type(value) is bool else value=='true','Boolean')
            configured={}
            for p in definition.get('configuration',[]):
                spec=next((s for s in signature.get('value_inputs',[]) if s.get('source')=='configuration.'+p['id'] and s['name'] in inputs),None)
                if spec:configured[p['id']]=inputs[spec['name']]
                elif p.get('default') is not None:configured[p['id']]=runtime.argument(p['default'],p['type'],{'configuration':Datum('Record',configured)})
            visible=cast(runtime.expression(setting['expression'],{'inputs':Datum('Record',inputs),'configuration':Datum('Record',configured)}),'Boolean').value
        for row in rows:
            if row['id']!=instance['output_object_id']:continue
            row['visibility']=visible
            row.setdefault('provenance',{}).update(producer_method_instance_id=instance['id'],output_port=port)
            row['provenance'].setdefault('generated_index',0)
