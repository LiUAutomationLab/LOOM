"""Typed scalar/ordered-list execution, shared with the existing geometry evaluator."""
import math
import re
from mtstudio.language.mt_port_types import dimension, compatible
from mtstudio.language.point_line_evaluator import Quantity, EvaluationError, method_operation

from mtstudio.language.mt_collection_components import SCALAR_OPERATIONS
from mtstudio.kernel.geometry_kernel import OPERATION_NAMES as KERNEL_OPERATIONS
OPERATIONS = {'scaleLength', 'mtCompute', 'loftSurface', 'closedPolygonProfile','extrudeClosedProfile','polyline','sphere','cylinder', 'collectionMap', 'collectionCount', 'formalInput', 'planarSurface','bilinearSurface','surfacePointNormal','interpolatedCurve', *SCALAR_OPERATIONS, *KERNEL_OPERATIONS}


def validate_value(value, kind):
    if kind.startswith('List<'):
        if not isinstance(value, list) or len(value) > 4096:
            raise EvaluationError(f'{kind}: result must be a bounded ordered list')
        for item in value:
            validate_value(item, kind[5:-1])
    elif kind in {'Boolean','String'}:
        if type(value) is not (bool if kind=='Boolean' else str):raise EvaluationError(kind+': invalid result type')
    elif dimension(kind):
        if type(value) not in {int, float} or not math.isfinite(value) or kind == 'Integer' and int(value) != value:
            raise EvaluationError(f'{kind}: result must be a finite typed number')
    elif kind == 'Station':
        if not isinstance(value, dict) or not {'index', 'position', 'radius', 'normal'} <= value.keys():
            raise EvaluationError('Station result needs index, position, radius and normal')
        validate_value(value['index'], 'Integer')
        validate_value(value['position'], 'Length')
        validate_value(value['radius'], 'Length')
        if value['radius'] <= 1e-7 or len(value['normal']) != 3 or any(type(x) not in {int, float} or not math.isfinite(x) for x in value['normal']) or sum(x*x for x in value['normal']) < 1e-20:
            raise EvaluationError('Station needs positive radius and a nonzero normal')
    elif kind == 'Profile':
        if not isinstance(value, dict) or not {'center', 'normal', 'radius'} <= value.keys():
            raise EvaluationError('Profile needs center, normal and radius')
        if len(value['center']) != 3 or len(value['normal']) != 3 or value['radius'] <= 1e-7 or any(
                type(x) not in {int, float} or not math.isfinite(x) for x in [*value['center'], *value['normal'], value['radius']]):
            raise EvaluationError('Profile needs finite circular geometry')
    elif kind in {'Surface','Solid'}:
        if not isinstance(value, dict) or value.get('status') != 'valid' or not value.get('backend'):
            raise EvaluationError(kind+' needs a successful geometry-backend result')
        if kind=='Solid' and (not value.get('closed') or value.get('volume',0)<=0):
            raise EvaluationError('Solid needs a closed positive-volume native result')
    elif kind in {'Point', 'Plane','Line','ClosedProfile','Curve','Port','Route','Cursor'}:
        from mtstudio.language.mt_compute import cast, wrap
        cast(wrap(value, kind), kind)
        if kind=='Curve' and (value.get('status')!='valid' or not value.get('backend')):
            raise EvaluationError('Curve needs a successful native geometry result')
    else:
        raise EvaluationError(f'{kind}: typed result validation is unsupported')


NO_OWNER = frozenset({'vertices', 'triangles', 'build', 'face_ends', 'samples'})   # keys whose values never hold a plane's or sketch's owner
LOOP_STEP=re.compile(r'each_\w+\[\d+\]')   # a loop's step in an instance path (make_output.each_i[3].piece)
NUMBERS = frozenset({int, float, bool, type(None), str})


class ValueEvaluator:
    def __init__(self, recipe, catalog, numeric, composite_input):
        self.catalog_root = catalog['source_root']
        self.methods = {m['id']: m for m in recipe['methods']}
        self.definitions = {m['id']: m for m in catalog['methods']}
        self.groups = {g['method_instance_id']: g for g in recipe.get('composites', [])}
        self.numeric, self.composite_input = numeric, composite_input
        self.results, self.visiting = {}, set()
        self.points, self.edges, self.curves, self.meshes = [], [], [], []
        self.planes = []
        self.program_trace = []
        self.evaluation_stats=[]
        self.partial_failure=None      # the error of an assembly whose other parts were built all the same (mt_partial_build)
        self.module_reused={}    # the ones an earlier build answered: ms each took when it was built (step_times.py)
        self.module_timings={}   # the model's own modules: seconds each took (mt_compute ComputeRuntime.module_timings)

    def expression(self, expression, kind):
        if isinstance(expression, str):
            match = re.fullmatch(r'result\((\w+)\.(\w+)\)', expression)
            if match:
                source = self.spec(*match.groups())
                if not compatible(source['type'], kind):
                    raise EvaluationError(f"{source['type']} cannot produce {kind} (strict matching)")
                return self.output(*match.groups())
            match = re.fullmatch(r'input\((\w+)\.(\w+)\)', expression)
            if match and kind.startswith('List<'):
                return self.input(*match.groups())
        if kind.startswith('List<'):
            if not isinstance(expression, list) or len(expression) > 4096:
                raise EvaluationError(f'{kind} requires an explicit ordered list')
            return [self.expression(value, kind[5:-1]) for value in expression]
        if kind=='Boolean':
            if type(expression) is bool:return expression
            if isinstance(expression,str) and expression in {'true','false'}:return expression=='true'
            raise EvaluationError('Boolean requires true or false or a typed Boolean connection')
        value = self.numeric(expression, dimension(kind))
        if kind == 'Integer' and int(value) != value:
            raise EvaluationError('Integer port requires an integer')
        return int(value) if kind == 'Integer' else value

    def input(self, identifier, port):
        instance = self.methods[identifier]
        spec = next(row for row in self.definitions[instance['method_id']]['method_signature']['value_inputs'] if row['name'] == port)
        endpoint = instance.get('value_port_bindings', {}).get(port)
        if endpoint:
            source = self.spec(endpoint['instance_id'], endpoint['port_id'])
            if not compatible(source['type'], spec['type']):
                raise EvaluationError(f'{identifier}.{port}: incompatible typed value connection')
            return self.output(endpoint['instance_id'], endpoint['port_id'])
        if port not in instance.get('values', {}):
            raise EvaluationError(f'{identifier}.{port}: unresolved value input')
        return self.expression(instance['values'][port], spec['type'])

    def spec(self, identifier, port):
        from mtstudio.language.mt_method_ports import public_outputs
        instance = self.methods.get(identifier, {})
        spec = next((row for row in public_outputs(self.definitions.get(instance.get('method_id'), {}).get('method_signature', {'output': {}}))
                     if row.get('name') == port), None)
        if not spec:
            raise EvaluationError(f'Unknown public output {identifier}.{port}')
        return spec

    def scalar(self, identifier, port):
        spec = self.spec(identifier, port)
        if spec['type'].startswith('List<') or dimension(spec['type']) is None:
            raise EvaluationError('Numeric expression requires a scalar output')
        return Quantity(self.output(identifier, port), dimension(spec['type']))

    def output(self, identifier, port):
        self.spec(identifier, port)
        self.evaluate(identifier)
        if port not in self.results[identifier]:
            raise EvaluationError(f'{identifier}.{port}: output was not evaluated')
        return self.results[identifier][port]

    def project_datums(self, trace, identifier, instance):
        """Reference planes and sketches are drawn from the call trace, since nothing has to output them. Once another module reads one it
        stops being drawn, as in a CAD tree: the plane has done its job when a sketch sits on it, and the sketch when a solid is made from it."""
        from mtstudio.kernel.geometry_kernel import PLANE_DISPLAY_SIZE as size, PLANE_OPERATIONS
        from mtstudio.kernel.sketch import plane_basis
        datums=[entry for entry in trace if entry.get('operation') in PLANE_OPERATIONS or entry.get('operation')=='createSketch']
        if not datums:return
        def owners(value):
            # a mesh, a build spec and lists of numbers or points hold no owner: they are most of what the inputs hold (two million visits
            # in a road bike)
            if isinstance(value,dict):
                if 'owner' in value:yield value['owner']
                else:
                    for key,item in value.items():
                        if key not in NO_OWNER and isinstance(item,(dict,list)):yield from owners(item)
            elif isinstance(value,list) and value:
                first=value[0]
                if type(first) in NUMBERS or type(first) is list and (not first or type(first[0]) in NUMBERS):return
                for item in value:yield from owners(item)
        used=set()
        for entry in trace:
            used.update(owner for owner in owners(entry.get('inputs') or {}) if owner!=entry.get('instance_path'))
        for entry in datums:
            path=entry['instance_path'];outputs=entry.get('outputs') or {}
            label=path.rsplit('.',1)[-1];row={'producer_method_instance_id':identifier,'instance_path':path,'datum':True}   # datum: drawn for the step itself, no output of the file (previewOutputs.js)
            if not outputs:      # a step that failed made nothing to draw (SK-124)
                continue
            # only the open model's own planes and sketches are drawn: a part's unused plane (ChessSet's board part had one) is the part's
            # business, and it showed in the assembly's Bodies as 'plane'. A loop step (each_i[3]) is not a level of its own.
            own=len([part for part in path.split('.') if not LOOP_STEP.fullmatch(part)])<=2
            if entry['operation']=='createSketch':
                if path not in used and own:
                    for index,loop in enumerate(outputs['profile']['samples']):
                        self.curves.append({'id':f"{instance['output_object_id']}.{label}"+('' if index==0 else f'.hole{index}'),'label':label,'points':loop,'provenance':{**row,'output_port':'profile','element_type':'ClosedProfile','generated_index':index}})
                continue
            # a plane with a count (AutoPlane's planes, Round 3 PF-037): each drawn, the first under the module's own id as before
            for number,plane in enumerate([outputs['plane'],*(outputs.get('planes') or [])[1:]]):
                key=f"{instance['output_object_id']}.{label}"+('' if number==0 else f'.plane{number + 1}')
                self.planes.append({'id':key,'module':label,'origin':plane['origin'],'normal':plane['normal']})
                if path not in used and own:
                    u,v,_=plane_basis(plane['normal'],plane.get('xDirection'))
                    corners=[[plane['origin'][i]+a*size*u[i]+b*size*v[i] for i in range(3)] for a,b in ((-1,-1),(1,-1),(1,1),(-1,1),(-1,-1))]
                    self.curves.append({'id':key,'label':label,'points':corners,'provenance':{**row,'output_port':'plane' if number==0 else 'planes','element_type':'Plane','generated_index':number}})

    def evaluate(self, identifier):
        if identifier in self.results:
            return
        if identifier in self.visiting:
            raise EvaluationError(f'Cyclic value dependency at {identifier}')
        self.visiting.add(identifier)
        try:
            instance = self.methods[identifier]
            definition = self.definitions[instance['method_id']]
            operation = method_operation(definition)
            get = lambda port: self.input(identifier, port)
            if operation == 'formalInput':
                raise EvaluationError('Template input is unbound; connect it when calling this MT class')
            if operation == 'compositePointLine':
                group = self.groups[identifier]
                values = {port: self.expression(expression, self.spec(identifier, port)['type'])
                          for port, expression in group.get('output_values', {}).items()}
                for port, value in values.items():
                    if self.spec(identifier, port)['type'] in {'List<Profile>', 'List<Point>', 'List<Plane>'}:
                        for item in value:
                            item.setdefault('mt_call_chain', []).append({'source_path': definition['source_path'],
                                'instance_path': identifier, 'output_port': port})
            elif operation == 'scaleLength':
                values = {'scaled': get('length') * get('factor')}
            elif operation in {'mtCompute','closedPolygonProfile','extrudeClosedProfile','polyline','sphere','cylinder', 'collectionMap', 'collectionCount','planarSurface','bilinearSurface','surfacePointNormal','interpolatedCurve', *SCALAR_OPERATIONS, *KERNEL_OPERATIONS}:
                from mtstudio.language.mt_compute import ComputeRuntime, wrap, plain
                runtime = ComputeRuntime({'methods': list(self.definitions.values()), 'source_root': self.catalog_root})
                inputs = {port['name']: wrap(get(port['name']), port['type'])
                          for port in definition['method_signature']['value_inputs']
                          if port['name'] in instance.get('values',{}) or port['name'] in instance.get('value_port_bindings',{})
                          or not (port.get('source') or '').startswith('configuration.')}
                from mtstudio.kernel import weld_prefetch
                prefetched = dict(weld_prefetch.COUNTS)
                from mtstudio.language.mt_partial_build import carried
                try:
                    values = plain(runtime.call(definition, inputs, identifier))
                except EvaluationError as error:
                    made = carried(error, 'partial_results')
                    if not made:
                        raise
                    self.partial_failure, values = error, plain(made)      # an assembly with a bad mate or part: the rest is drawn (mt_partial_build)
                    signature = definition['method_signature']
                    definition = {**definition, 'method_signature': {**signature, 'outputs': [
                        *(row for row in signature['outputs'] if row['name'] in values),
                        *({**next(row for row in signature['outputs'] if row['name'] == of), 'name': name} for name, of in getattr(error, 'partial_extra', None) or [])]}}
                prefetch = {k: v - prefetched.get(k, 0) for k, v in weld_prefetch.COUNTS.items() if v != prefetched.get(k, 0)}
                if prefetch:      # what the weld prefetch did in this build (APP_GAPS_FROM_BIKE_WORK_2026-11-29.md, gap 8)
                    runtime.reuse.stats['weld_prefetch'] = prefetch
                    import logging
                    logging.getLogger('mtstudio.weld_prefetch').info('weld prefetch in %s: %s', identifier, prefetch)
                from mtstudio.language import step_times
                stats = runtime.reuse.stats
                timings, reused = step_times.note(definition.get('source_path') or identifier, runtime.module_timings, runtime.module_reused,
                                                  whole=bool(stats['reused_calls']) and not stats['executed_calls'])
                self.module_timings.update(timings)
                self.module_reused.update(reused)
                self.program_trace.extend(runtime.trace)
                if runtime.reuse.enabled:self.evaluation_stats.append(runtime.reuse.stats)
                from mtstudio.language.mt_geometry_projection import nested_addresses
                addresses=nested_addresses(definition['method_signature'],values)
                def structured_id(value,fallback):
                    address=addresses.get(value.get('geometry_id'))
                    return instance['output_object_id']+'.'+address[0]+''.join(f'[{i}]' for i in address[1]) if address else fallback
                def structured_path(value):
                    address=addresses.get(value.get('geometry_id'))
                    return {'collection_path':list(address[1])} if address else {}
                for port in definition['method_signature']['outputs']:
                    if port['type'] not in {'Solid','List<Solid>','Surface','List<Surface>'}:continue
                    is_list=port['type'].startswith('List<')
                    for index,solid in enumerate(values[port['name']] if is_list else [values[port['name']]]):
                        element_type=port['type'][5:-1] if is_list else port['type']
                        validate_value(solid,element_type)
                        primary=definition['method_signature']['output']
                        mesh_id=(instance['output_object_id'] if not is_list and not primary.get('internal') and primary['name']==port['name'] else
                                 instance['output_object_id']+'.'+port['name']+(f'[{index}]' if is_list else ''))
                        mesh_id=structured_id(solid,mesh_id)
                        provenance={key:solid[key] for key in ('authored_at','mt_call_chain','geometry_id','source_item','source_item_type','instance_path') if key in solid}
                        if solid.get('points'):provenance['source_points']=solid['points']
                        provenance.update(producer_method_instance_id=identifier,output_port=port['name'],element_type=element_type,generated_index=index)
                        provenance.update(structured_path(solid))
                        address=structured_path(solid).get('collection_path')
                        label=port['name']+(''.join(f'[{i}]' for i in address) if address else f' {index}' if is_list else '')
                        named=str((solid.get('properties') or {}).get('Name') or '').strip() if is_list else ''
                        label=named or label   # a body in a list is labelled by its Name property (a weldment's 'Down tube'); its id stays the output path
                        mesh={**solid,'id':mesh_id,'label':label,
                              'producer_method_instance_id':identifier,'output_port':port['name'],'provenance':provenance}
                        self.meshes.append(mesh)
                        solid['id']=mesh_id
                        # The public solid references its derived preview by ID;
                        # native triangles are transmitted once in meshes.
                        solid.pop('vertices',None);solid.pop('triangles',None)
                for port in definition['method_signature']['outputs']:
                    if port['type'] not in {'Curve','List<Curve>'}:continue
                    is_list=port['type'].startswith('List<')
                    for index,curve in enumerate(values[port['name']] if is_list else [values[port['name']]]):
                        validate_value(curve,'Curve')
                        primary=definition['method_signature']['output']
                        curve_id=(instance['output_object_id'] if not is_list and not primary.get('internal') and primary['name']==port['name'] else
                                  instance['output_object_id']+'.'+port['name']+(f'[{index}]' if is_list else ''))
                        curve_id=structured_id(curve,curve_id)
                        provenance={key:curve[key] for key in ('authored_at','mt_call_chain','geometry_id','source_item','source_item_type','instance_path') if key in curve}
                        provenance['source_points']=curve['points']
                        provenance.update(producer_method_instance_id=identifier,output_port=port['name'],element_type='Curve',generated_index=index)
                        provenance.update(structured_path(curve))
                        vertices=curve.get('samples') or [p['coordinates'] for p in curve['points']]
                        address=structured_path(curve).get('collection_path')
                        label=port['name']+(''.join(f'[{i}]' for i in address) if address else f' {index}' if is_list else '')
                        self.curves.append({'id':curve_id,'label':label,
                                            'points':vertices,'provenance':provenance,'representation':curve['kind'],
                                            'point_order':[p.get('geometry_id') for p in curve['points']],
                                            'backend':curve['backend'],'length':curve['length'],'segment_count':curve['segment_count'],
                                            **{key:curve[key] for key in ['degree','interpolation_error'] if key in curve}})
                        curve['id']=curve_id
                self.project_datums(runtime.trace,identifier,instance)
                for port in definition['method_signature']['outputs']:
                    if port['type']!='ClosedProfile':continue
                    profile=values[port['name']];primary=definition['method_signature']['output']
                    profile_id=instance['output_object_id'] if not primary.get('internal') and primary['name']==port['name'] else instance['output_object_id']+'.'+port['name']
                    provenance={key:profile[key] for key in ('authored_at','mt_call_chain','geometry_id') if key in profile}
                    provenance.update(producer_method_instance_id=identifier,output_port=port['name'],element_type='ClosedProfile',generated_index=0)
                    profile['id']=profile_id
                    if profile.get('representation')=='sketch':continue   # drawn by project_datums
                    vertices=[p['coordinates'] for p in profile['points']]
                    if not vertices:continue   # a sketch of points only (still being drawn) has no outline to show
                    self.curves.append({'id':profile_id,'label':port['name'],'points':[*vertices,vertices[0]],'provenance':provenance})
                # Straight edges retain their actual MT-created endpoints and IDs.
                # There is no frame/rectangle algorithm in this display projection.
                point_ids={p['id'] for p in self.points};edge_ids={e['id'] for e in self.edges}
                def point(value,fallback,provenance):
                    identifier=value.get('geometry_id',fallback)
                    if identifier not in point_ids:
                        self.points.append({'id':identifier,'label':identifier.rsplit('.',2)[-2],
                            'coordinates':value['coordinates'],'provenance':{
                                'producer_method_instance_id':provenance['producer_method_instance_id'],
                                'output_port':provenance['output_port'],**value,'generated_index':len(point_ids),'element_type':'Point'}})
                        point_ids.add(identifier)
                    return identifier
                for port in definition['method_signature']['outputs']:
                    if port['type'] not in {'Line','List<Line>'}:continue
                    for index,line in enumerate(values[port['name']] if port['type'].startswith('List<') else [values[port['name']]]):
                        if line.get('construction'):continue   # a sketch's centre line feeds a revolve; it is not an edge of the model
                        line_id=line.get('geometry_id',instance['output_object_id']+f'.{port["name"]}[{index}]')
                        line.update(id=line_id,producer_method_instance_id=instance['id'],output_port=port['name'],generated_index=index,element_type='Line')
                        provenance={**line,'producer_method_instance_id':instance['id'],
                                    'output_port':port['name'],'generated_index':index,'element_type':'Line'}
                        start=point(line['startPoint'],line_id+'.start',provenance)
                        end=point(line['endPoint'],line_id+'.end',provenance)
                        if line_id not in edge_ids:
                            self.edges.append({'id':line_id,'source':start,'target':end,
                                'points':[line['startPoint']['coordinates'],line['endPoint']['coordinates']],
                                'provenance':provenance,'representation':'line'})
                            edge_ids.add(line_id)
                # Public list geometry is projected from evaluated MT results. This
                # translator chooses only display sampling, never centers/radii/count.
                for port in definition['method_signature']['outputs']:
                    if port['type'] not in {'List<Profile>', 'List<Point>', 'Profile', 'Point'}: continue
                    is_list = port['type'].startswith('List<')
                    element_type = port['type'][5:-1] if is_list else port['type']
                    profiles = []
                    for index, result in enumerate(values[port['name']] if is_list else [values[port['name']]]):
                        profile_id = instance['output_object_id'] + f'.{port["name"]}[{index}]'
                        profile = {**result, 'id': profile_id, 'producer_method_instance_id': identifier,
                                   'output_port': port['name'], 'generated_index': index, 'element_type': element_type}
                        profiles.append(profile)
                        self.points.append({'id': profile_id, 'label': f'{port["name"]} {index}',
                                            'coordinates': profile['center'] if element_type == 'Profile' else profile['coordinates'], 'provenance': profile})
                        if element_type == 'Profile':
                            from mtstudio.kernel.geometry_primitives import circle_samples
                            self.curves.append({'id': profile_id, 'source': profile_id, 'target': profile_id,
                                                'points': circle_samples(profile), 'provenance': profile})
                    values[port['name']] = profiles if is_list else profiles[0]
            elif operation == 'loftSurface':
                from mtstudio.kernel.geometry_backend import loft_circles
                profiles = get('profiles')
                mesh = {**loft_circles(profiles, **definition['geometry_options']), 'id': instance['output_object_id'],
                        'producer_method_instance_id': identifier, 'output_port': 'surface',
                        'profile_order': [p['id'] for p in profiles]}
                self.meshes.append(mesh)
                values = {'surface': {'id': mesh['id'], 'backend': mesh['backend'], 'status': mesh['status']}}
            else:
                raise EvaluationError(f'{operation}: typed evaluation is unsupported')
            if operation!='loftSurface':
                from mtstudio.language.mt_geometry_projection import project_nested
                project_nested(self,definition['method_signature'],values,instance)
                # A native loft can be nested inside an MT call. Resolve its
                # ordered profile provenance to public preview IDs when those
                # profiles are also exported, without inventing geometry.
                profile_ids = {p['provenance'].get('instance_path'): p['id'] for p in self.points
                               if p.get('provenance', {}).get('element_type') == 'Profile'}
                for mesh in self.meshes:
                    if 'profile_order' in mesh:
                        mesh['profile_order'] = [profile_ids.get(key, key) for key in mesh['profile_order']]
            # Public runtime results obey the declaration as well as the receiving input.
            # A library author cannot change a result type by relabelling its signature.
            from mtstudio.language.mt_port_types import is_value_type
            from mtstudio.language.mt_method_ports import public_outputs
            for spec in public_outputs(definition['method_signature']):
                if is_value_type(spec['type']) or spec['type'] in {'Solid','ClosedProfile','Curve'} or spec['type']=='Surface' and operation not in {'compositePointLine','composite'} or operation == 'loftSurface':
                    if spec['name'] not in values:
                        raise EvaluationError(f"{identifier}.{spec['name']}: declared result was not produced")
                    validate_value(values[spec['name']], spec['type'])
            self.results[identifier] = values
        finally:
            self.visiting.remove(identifier)
