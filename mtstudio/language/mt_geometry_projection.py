"""Project nested typed geometry to preview leaves without changing its structure."""


def geometry_leaves(value,kind,path=()):
    if kind.startswith('List<'):
        for index,item in enumerate(value):yield from geometry_leaves(item,kind[5:-1],(*path,index))
    else:yield value,kind,path


def nested_addresses(signature,values):
    result={}
    for port in signature['outputs']:
        if port['name'] not in values or not port['type'].startswith('List<List<'):continue
        for leaf,kind,path in geometry_leaves(values[port['name']],port['type']):
            if isinstance(leaf,dict) and leaf.get('geometry_id'):
                result.setdefault(leaf['geometry_id'],(port['name'],path))
    return result


def project_nested(evaluator,signature,values,instance):
    from mtstudio.language.mt_value_evaluator import validate_value
    supported={'Point','Profile','Line','Curve','Solid','Surface'}
    # A second public view of the same geometry is an alias, not a new object.
    flat={leaf.get('geometry_id'):leaf for port in signature['outputs'] if port['name'] in values and not port['type'].startswith('List<List<')
          for leaf,kind,_ in geometry_leaves(values[port['name']],port['type'])
          if kind in supported and isinstance(leaf,dict) and leaf.get('geometry_id')}
    seen=set(flat)
    for port in signature['outputs']:
        if port['name'] not in values or not port['type'].startswith('List<List<'):continue
        for index,(leaf,kind,path) in enumerate(geometry_leaves(values[port['name']],port['type'])):
            if kind not in supported:continue
            validate_value(leaf,kind)
            identity=leaf.get('geometry_id')
            if identity and identity in seen:
                if identity in flat and flat[identity].get('id'):leaf['id']=flat[identity]['id']
                if kind in {'Surface','Solid'}:leaf.pop('vertices',None);leaf.pop('triangles',None)
                continue
            if identity:seen.add(identity)
            identifier=instance['output_object_id']+'.'+port['name']+''.join(f'[{i}]' for i in path)
            provenance={key:leaf[key] for key in ['authored_at','mt_call_chain','geometry_id','source_item','source_item_type','instance_path'] if key in leaf}
            provenance.update(producer_method_instance_id=instance['id'],output_port=port['name'],
                              element_type=kind,generated_index=index,collection_path=list(path))
            leaf['id']=identifier
            if identity:flat[identity]=leaf
            # a body in a list is labelled by its Name property when it has one (a weldment's 'Down tube', a fastener's 'Stem bolt 1'), else by
            # the output and its place in the list; the id stays the output path either way (RoadBike build, finding F17)
            named=str((leaf.get('properties') or {}).get('Name') or '').strip() if path and kind in {'Surface','Solid'} else ''
            row={**leaf,'id':identifier,'label':named or port['name']+''.join(f'[{i}]' for i in path),'provenance':provenance}
            if kind in {'Surface','Solid'}:
                if leaf.get('points'):provenance['source_points']=leaf['points']
                evaluator.meshes.append(row);leaf.pop('vertices',None);leaf.pop('triangles',None)
            elif kind=='Curve':
                provenance['source_points']=leaf['points']
                evaluator.curves.append({**row,'points':leaf.get('samples') or [p['coordinates'] for p in leaf['points']],
                    'representation':leaf['kind'],'point_order':[p.get('geometry_id') for p in leaf['points']]})
            elif kind=='Point':
                evaluator.points.append({**row,'coordinates':leaf['coordinates']})
            elif kind=='Profile':
                from mtstudio.kernel.geometry_primitives import circle_samples
                evaluator.points.append({**row,'coordinates':leaf['center']})
                evaluator.curves.append({**row,'points':circle_samples(leaf)})
            elif kind=='Line':
                endpoints=[]
                for name in ['startPoint','endPoint']:
                    point_id=identifier+'.'+name;endpoints.append(point_id)
                    evaluator.points.append({'id':point_id,'coordinates':leaf[name]['coordinates'],'label':name,'provenance':provenance})
                evaluator.edges.append({**row,'source':endpoints[0],'target':endpoints[1],
                    'points':[leaf['startPoint']['coordinates'],leaf['endPoint']['coordinates']],'representation':'line'})
